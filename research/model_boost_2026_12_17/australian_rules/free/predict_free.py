"""Australian rules (AFL, AFLW) without any bookmaker number.

    rows = predict(game, contracts, as_of=None)      p, p_push, basis, info_missing, mean, sd per contract
    dist = joint(game, as_of=None)                   weighted final scores (home, away)

Score model: main's `predict.py` (rating, ridge and tree means), plus three things that lowered the error on past seasons (REPORT_FREE.md): AFLW-tuned ratings
for AFLW margins, a weather effect on totals measured against that place's and month's normal weather, and a refitted spread of totals. The contract line is
used only as the threshold. Prices, odds, openers, closers, book names and notes are never read. Optional game keys: neutral, venue, venue_state, stage, final,
home_last_played, away_last_played (dates of each side's last game), and info lines Venue and Weather.
The model file is the full refit of 23 Dec 2026 (params/model_cutoff_20261222.json, written by swarm_20261223/retrain.py final) on every game that had finished by the
training cutoff, 22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00Z; the last ones are the AFL Grand Final of 26 September and the AFLW Grand Final of 27 November 2026.
Women's sides only meet AFLW results; under-age and second sides, and clubs without results in the competition, are refused.
The state leagues VFL, SANFL and WAFL (added 24 Dec 2026) have their own ratings, scoring level and spread (params/state_leagues_20261222.json, written by
swarm_20261223/state_leagues.py final) and share nothing with the AFL: "Port Adelaide" in the SANFL is the club's reserve side. Other state leagues are refused."""
import datetime as dt
import importlib.util
import json
import math
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
for _p in (SPORT, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import free_lib as L  # noqa: E402


def _module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


P = _module("afl_free_base", os.path.join(SPORT, "predict.py"))
MR, TR = np.arange(-220, 221), np.arange(0, 361)
STATE_DAY = dt.date(2026, 12, 21).toordinal()          # games of this Australian date were over by the training cutoff
CUTOFF = "22 December 2026, 12:00 AM AEDT (2026-12-21T13:00Z)"
_C = {}


def _json(name, path):
    if name not in _C:
        with open(path, encoding="utf8") as f:
            _C[name] = json.load(f)
    return _C[name]


def _par():
    return _json("free", os.path.join(HERE, "params", "free_params.json"))


def _aflw_shift(fit, home, away, day, asof):
    """AFLW-tuned rating margin minus main's rating margin, one third (as fitted in the improvement round)."""
    imp = _json("imp", os.path.join(SPORT, "improve_model", "params", "improve_params.json"))["score"]
    if asof is None:
        st = _json("aflw", os.path.join(SPORT, "improve_model", "params", "aflw_rating_state_2026_12_15.json"))
    else:
        key = ("aflw", asof)
        if key not in _C:
            import pandas as pd
            h = pd.read_csv(P.PRIVATE_GAMES)
            h = h[(h.comp == "AFLW") & (h.date.astype(str) < asof)]
            if len(h) < 20:
                return 0.0
            old = dict(json.load(open(os.path.join(SPORT, "params", "rating.json"), encoding="utf8"))["best"])
            new = dict(old, **imp["aflw_params"])
            d = P.M.prep(h)
            so, sn = P.M.rate(d, old, return_state=True)[1], P.M.rate(d, new, return_state=True)[1]
            _C[key] = dict(teams={t: dict(A_old=A, D_old=so["D"][(c, t)], A_new=sn["A"][(c, t)], D_new=sn["D"][(c, t)], last=int(so["last"][(c, t)]))
                                  for (c, t), A in so["A"].items()}, regress_old=old["regress"], regress_new=new["regress"], gap=old["gap"])
        st = _C[key]

    def s(t, w):
        r = st["teams"].get(t)
        return 0.0 if r is None else (r[f"A_{w}"] + r[f"D_{w}"]) * (st[f"regress_{w}"] if day - r["last"] > st["gap"] else 1.0)

    sc = fit["comps"]["AFLW"]["L"] * P.M.length_factor("AFLW", dt.date.fromordinal(day).isoformat()) / 90.0
    return imp["aflw_swap_weight"] * sc * ((s(home, "new") - s(away, "new")) - (s(home, "old") - s(away, "old")))


def _venue(game, inf, fit, comp):
    """(venue, state, neutral, roofed)"""
    neutral, venue, state = game.get("neutral") is True or str(game.get("neutral")).lower() == "true", game.get("venue"), game.get("venue_state")
    text = " ".join(inf.get("venue", [])) or (str(venue) if venue else "")
    neutral = neutral or bool(re.search(r"\bneutral\b", text, re.I))
    name = re.sub(r"\(.*?\)|\bneutral\b(?:\s+(?:venue|ground))?", "", text, flags=re.I).strip(" ,;-")
    if name:
        known = {k for t in fit["comps"][comp]["familiarity"].values() for k in t}
        venue, where = P.ground(name, known)
        state = where or state
    return venue, state, neutral, venue in _par()["roofed"]


def _weather(inf, state, month, roofed, mu_t):
    """Change of the total against the normal weather of that state and month; None if no weather is given."""
    if roofed:
        return 0.0, "roofed ground"
    text, x = " ".join(inf.get("weather", [])), L.weather(inf.get("weather", []))
    if not text:
        return None, ""
    if x.get("roof"):
        return 0.0, "roof closed"
    q = _par()
    rain0, wind0, cold0 = q["normals"].get(f"{state}|{month}") or q["normals_month"].get(str(month)) or np.mean(list(q["normals_month"].values()), axis=0)
    low = text.lower()
    rain = x.get("rain_mm")
    if rain is None and x.get("wet"):
        rain = 5.0 if re.search(r"heavy|storm|downpour", low) else 1.5
    elif rain is None and re.search(r"\b(no rain|dry|fine|sunny|clear)\b", low):
        rain = 0.0
    d = [0.0 if rain is None else math.log1p(min(max(rain, 0), 40)) - rain0, min(x["wind_kmh"], 80) / 10 - wind0 if "wind_kmh" in x else 0.0,
         min(max(12 - x["temp_c"], 0), 15) / 10 - cold0 if "temp_c" in x else 0.0]
    if rain is None and "wind_kmh" not in x and "temp_c" not in x:
        return None, ""
    c = q["weather"]
    return mu_t / 100 * (c["rain"] * d[0] + c["wind"] * d[1] + c["cold"] * d[2]), "weather given"


def _margin_pmf(res, mu_m, mu_t, final):
    """Main's resampled residuals as an exact distribution over whole-point margins; finals cannot end level."""
    sm = max(res["cm"][0] + res["cm"][1] * mu_t, 0.15 * mu_t)
    z, h = np.sort(np.asarray(res["z"], float)[:, 0]), res["jitter"]
    step = 0.01
    grid = np.arange(z[0] - 5 * h, z[-1] + 5 * h + step, step)
    f = np.histogram(z, np.r_[grid - step / 2, grid[-1] + step / 2])[0].astype(float)
    k = np.arange(-int(5 * h / step), int(5 * h / step) + 1) * step
    f = np.convolve(f, np.exp(-0.5 * (k / h) ** 2), mode="same")
    cdf = np.cumsum(f) / f.sum()
    c = np.interp(((MR[:-1] + 0.5) - mu_m) / sm, grid + step / 2, cdf, left=0.0, right=1.0)
    p = np.maximum(np.diff(np.r_[0.0, c, 1.0]), 0)
    if final:                                          # extra time: main's own rule (7% of the game's scoring a side)
        i0, lam = 220, [max(0.07 * (mu_t + s * mu_m) / 2, 0.5) / 3.7 for s in (1, -1)]
        side = []
        for v in lam:
            g = np.array([math.exp(-.53 * v) * (.53 * v) ** i / math.factorial(i) for i in range(9)])
            b = np.array([math.exp(-.47 * v) * (.47 * v) ** i / math.factorial(i) for i in range(12)])
            s = np.zeros(61)
            for i in range(9):
                s[6 * i:6 * i + 12] += g[i] * b[:61 - 6 * i]
            side.append(s)
        et = np.convolve(side[0], side[1][::-1])       # index 60 = level again
        et[60] = 0
        lvl, p[i0] = p[i0], 0.0
        p[i0 - 60:i0 + 61] += lvl * et / et.sum()
    return p / p.sum()


STATE_LEAGUES = {"VFL": r"\bvfl\b|\bvictorian football league\b", "SANFL": r"\bsanfl\b|\bsouth australian national football league\b", "WAFL": r"\bwafl\b|\bwest(?:ern)? australian football league\b"}
STATE_ALIAS = {
    "VFL": {"box hill hawks": "Box Hill", "casey demons": "Casey", "footscray bulldogs": "Footscray", "western bulldogs": "Footscray", "brisbane lions": "Brisbane", "gws": "Greater Western Sydney",
            "gws giants": "Greater Western Sydney", "gold coast suns": "Gold Coast", "sydney swans": "Sydney", "werribee tigers": "Werribee", "frankston dolphins": "Frankston", "coburg lions": "Coburg",
            "williamstown seagulls": "Williamstown", "southport sharks": "Southport", "geelong cats": "Geelong", "sandringham zebras": "Sandringham", "port melbourne borough": "Port Melbourne",
            "preston": "Northern Bullants", "preston bullants": "Northern Bullants", "collingwood magpies": "Collingwood", "carlton blues": "Carlton", "essendon bombers": "Essendon",
            "richmond tigers": "Richmond", "north melbourne kangaroos": "North Melbourne", "tasmania devils": "Tasmania", "st kilda saints": "St Kilda"},
    "SANFL": {"eagles": "Woodville-West Torrens", "woodville west torrens eagles": "Woodville-West Torrens", "wwt eagles": "Woodville-West Torrens", "adelaide crows": "Adelaide",
              "port adelaide magpies": "Port Adelaide", "port adelaide power": "Port Adelaide", "central district bulldogs": "Central District", "glenelg tigers": "Glenelg", "norwood redlegs": "Norwood",
              "sturt double blues": "Sturt", "north adelaide roosters": "North Adelaide", "south adelaide panthers": "South Adelaide", "west adelaide bloods": "West Adelaide"},
    "WAFL": {"west coast eagles": "West Coast", "claremont tigers": "Claremont", "peel": "Peel Thunder", "perth demons": "Perth", "subiaco lions": "Subiaco", "east perth royals": "East Perth",
             "west perth falcons": "West Perth", "south fremantle bulldogs": "South Fremantle", "east fremantle sharks": "East Fremantle", "swans": "Swan Districts", "swan districts swans": "Swan Districts"}}
LOWER = r"\b(vflw?|sanflw?|waflw?|qaflw?|neafl|tslw?|ntfl|tac cup|nab league|coates|talent league|amateurs?|country|state league)\b"


def _comp(game):
    """AFL, AFLW or OTHER, from the competition and the sides' names: "AFL: Collingwood W" is the women's league, state leagues and under-age or second sides are refused."""
    text, raw = str(game.get("competition") or ""), [str(game.get(s) or "") for s in ("home", "away")]
    state = next((c for c, w in STATE_LEAGUES.items() if re.search(w, L.plain(text))), None)
    if re.search(LOWER, L.plain(text)) and not state:
        return "OTHER"
    kinds = [L.kind(n, text) for n in raw]
    women = any("women" in k for k in kinds)
    for n, k in zip(raw, kinds):
        k = k.replace("women", "").strip()
        if k and k != "men":
            raise L.no_history(n, ("women " if women else "") + k)
    if state:
        return "OTHER" if women else state
    comp = P.competition(text)
    return "AFLW" if women and comp == "AFL" else comp


def _side(raw, teams, day):
    """Club name; every word must belong to the club ("Box Hill Hawks" is not Hawthorn), and the club must have played in this competition in the last three years."""
    t = P.team_name(raw)
    if t is not None:
        own = L.plain(" ".join([t, *(k for k, v in P.ALIAS.items() if v == t)])).split() + ["w", "women", "womens", "aflw", "fc", "football", "club", "the", "(w)", "(aflw)", "(women)"]
        if set(L.plain(raw).split()) - set(own):
            t = None
    if t is None or t not in teams or day - teams[t][2] > _par()["few"]["days"]:
        raise L.no_history(raw, "men", 0, _par()["few"]["min_games"])
    return t


def _state_side(raw, comp, c, day):
    """Club of a state league, by its full name or a listed other name; it needs results there in the last three years."""
    x, few = L.plain(raw), _par()["few"]
    t = next((t for t in c["teams"] if L.plain(t) == x), None) or STATE_ALIAS[comp].get(x)
    n = 0 if t not in c["teams"] else sum(day - v <= few["days"] for ds in c["familiarity"].get(t, {}).values() for v in ds)
    if n < few["min_games"]:
        raise L.Refuse(f"{raw!r} is not a side of the stored {comp} results or has too few games there ({n} in the last three years, {few['min_games']} needed)", [f"results of {raw} in the {comp}"])
    return t


def _state_dist(game, inf, comp, day, cut, through):
    """VFL, SANFL, WAFL: mean of the league's own rating and ridge, spread from the league's own out-of-time errors."""
    if cut is not None:
        raise L.Refuse(f"a {comp} game that started before {CUTOFF} cannot be forecast: only the final ratings are stored", [f"{comp} ratings before the game"])
    fit = _json("state", os.path.join(HERE, "params", "state_leagues_20261222.json"))
    c, p = fit["comps"][comp], fit["params"]
    last, notes, missing = L.last_played(game, day, through, _par()["typical_rest"])
    home, away = (_state_side(str(game.get(s) or ""), comp, c, day) for s in ("home", "away"))
    if home == away:
        raise L.Refuse(f"both sides read as {home}")
    neutral, venue, state = game.get("neutral") is True or str(game.get("neutral")).lower() == "true", game.get("venue"), game.get("venue_state")
    text = " ".join(inf.get("venue", [])) or (str(venue) if venue else "")
    neutral = neutral or bool(re.search(r"\bneutral\b", text, re.I))
    name = re.sub(r"\(.*?\)|\bneutral\b(?:\s+(?:venue|ground))?", "", text, flags=re.I).strip(" ,;-")
    final = bool(game.get("final")) or "final" in f"{game.get('competition', '')} {game.get('stage', '')} {' '.join(inf.get('round', []))}".lower()
    row = P._features(fit, comp, home, away, day, final, True, None, None, [])
    if neutral:
        notes.append("neutral venue: no travel or ground-familiarity edge")
    else:
        known = {L.plain(v): v for v in c["venue_state"]}
        venue = known.get(L.plain(name.split(",")[0]), name) if name else c["home_venue"].get(home, [None])[0]
        if not name:
            missing.append("venue (home ground assumed)")
        hs, aw = c["team_state"][home], c["team_state"][away]
        where = state or c["venue_state"].get(venue) or (P.ground(name, ())[1] if name else None) or hs
        fam = [sum(day - 3 * 365 <= v < day for v in c["familiarity"].get(t, {}).get(venue, [])) for t in (home, away)]
        row.update(inter_diff=float(aw != where) - float(hs != where), km_diff=(P.M.km(aw, where) - P.M.km(hs, where)) / 1000, fam_diff=float(np.log1p(fam[0]) - np.log1p(fam[1])))
        row["hga"] = row["L"] / 90 * (p["h0"] + p["h_inter"] * row["inter_diff"] + p["h_km"] * row["km_diff"] + p["h_fam"] * row["fam_diff"])
        row["m_rate"] += row["hga"]
        notes.append(f"venue {'' if name else 'assumed '}{venue} ({where})")
    rest = [float(np.clip(day - (last[s] if last[s] is not None else c["teams"][t][2]), 4, 14)) for s, t in (("HOME", home), ("AWAY", away))]
    row["rest_diff"] = rest[0] - rest[1]
    mu_m, mu_t = (float(v) for v in P.project(fit, comp, row))
    res = fit["residual"][comp]
    pm = _margin_pmf(res, mu_m, mu_t, final)
    st = max(res["ct"][0] + res["ct"][1] * mu_t, 0.08 * mu_t)
    u = ((TR[:-1] + 0.5) - mu_t) / st
    pt = np.maximum(np.diff(np.r_[0.0, _kernel_cdf(np.asarray(res["z"], float)[:, 1], res["jitter"], u), 1.0]), 0)
    if inf.get("weather"):
        notes.append("the weather is not used: no effect was measured for state leagues")
    for s, t in (("home", home), ("away", away)):
        if day - c["teams"][t][2] > 100:
            notes.append(f"{s} rating is of {dt.date.fromordinal(c['teams'][t][2])}, pulled back for a new season")
    basis = (f"{comp} score model with its own ratings (nothing shared with the AFL), no bookmaker number used; results known by {CUTOFF}; expected margin {mu_m:+.1f} (home), total {mu_t:.1f}; "
             f"{'final, extra time included' if final else 'a draw stands'}" + "".join("; " + n for n in dict.fromkeys(notes)))
    return dict(pm=pm, pt=pt / pt.sum(), basis=basis, missing=missing, mu=(mu_m, mu_t))


def _kernel_cdf(z, h, u):
    """P(Z + h x normal noise <= u) for the stored errors z, as in _margin_pmf."""
    step = 0.01
    grid = np.arange(z.min() - 5 * h, z.max() + 5 * h + step, step)
    f = np.histogram(z, np.r_[grid - step / 2, grid[-1] + step / 2])[0].astype(float)
    k = np.arange(-int(5 * h / step), int(5 * h / step) + 1) * step
    cdf = np.cumsum(np.convolve(f, np.exp(-0.5 * (k / h) ** 2), mode="same"))
    return np.interp(u, grid + step / 2, cdf / cdf[-1], left=0.0, right=1.0)


def _dist(game, as_of):
    q, inf = _par(), L.info(game)
    comp = _comp(game)
    if comp == "OTHER":
        raise L.Refuse(f"competition {game.get('competition')!r} is not modelled (AFL, AFLW, VFL, SANFL and WAFL are)", [f"results of {game.get('competition')!r}"])
    day, cut, through = L.when(game, as_of, STATE_DAY)
    if comp in STATE_LEAGUES:
        return _state_dist(game, inf, comp, day, cut, through)
    last, notes, missing = L.last_played(game, day, through, q["typical_rest"])
    asof = None if cut is None else dt.date.fromordinal(cut).isoformat()
    try:
        fit = _json("fit", os.path.join(HERE, "params", "model_cutoff_20261222.json")) if asof is None else P._fit_for(asof)[0]
    except (FileNotFoundError, ValueError) as e:
        raise L.Refuse(f"a game that started before {CUTOFF} needs the private results table: {e}") from None
    if comp not in fit["comps"]:
        raise L.Refuse(f"no {comp} results before {asof}")
    home, away = (_side(str(game.get(s) or ""), fit["comps"][comp]["teams"], day) for s in ("home", "away"))
    if home == away:
        raise L.Refuse(f"both sides read as {home}")
    venue, state, neutral, roofed = _venue(game, inf, fit, comp)
    final = bool(game.get("final")) or "final" in f"{game.get('competition', '')} {game.get('stage', '')} {' '.join(inf.get('round', []))}".lower()
    vn = []
    row = P._features(fit, comp, home, away, day, final, neutral, venue, state, vn)
    teams = fit["comps"][comp]["teams"]
    clip = lambda x: float(np.clip(x, 4, 14))  # noqa: E731
    rest = [clip(day - (last[s] if last[s] is not None else teams[t][2] if t in teams else day - q["typical_rest"])) for s, t in (("HOME", home), ("AWAY", away))]
    row["rest_diff"] = rest[0] - rest[1]
    mu_m, mu_t = (float(v) for v in P.project(fit, comp, row))
    if comp == "AFLW":
        mu_m += _aflw_shift(fit, home, away, day, asof)
    vstate = state or (fit["comps"][comp]["home_venue"].get(home) or [None, "VIC"])[1]
    wx, how = _weather(inf, vstate, dt.date.fromordinal(day).month, roofed, mu_t)
    t0 = mu_t
    if wx is None:
        missing.append("weather")
    else:
        mu_t += wx
        notes.append(f"{how}: total {wx:+.1f} points")
    if not (venue or neutral):
        missing.append("venue (home ground assumed)")
    w = float(comp == "AFLW")
    mon = dt.date.fromordinal(day).month
    x = np.array([1, w, (1 - w) * (mu_t / 170 - 1) * 5, w * (mu_t / 80 - 1) * 5, min(abs(mu_m), 60) / 20, float(mon <= 3 if not w else mon == 8), float(final)])
    pm = _margin_pmf(fit["residual"][comp], mu_m, t0, final)
    pt = L.pmf(mu_t, math.exp(float(x @ np.array(q["spread"]))), q["nu"], 1.0, TR)
    basis = (f"{comp} score model, no bookmaker number used; {'results known by ' + CUTOFF if asof is None else 'state before ' + asof}; expected margin {mu_m:+.1f} (home), "
             f"total {mu_t:.1f}; {'final, extra time included' if final else 'a draw stands'}" + "".join("; " + n for n in dict.fromkeys(notes + vn)))
    return dict(pm=pm, pt=pt, basis=basis, missing=missing, mu=(mu_m, mu_t))


def predict(game, contracts, as_of=None):
    try:
        d = _dist(game, as_of)
    except L.Refuse as e:
        return L.refused(contracts, str(e), e.missing)
    return L.rows(contracts, d["pm"], MR, d["pt"], TR, d["basis"], d["missing"])


def joint(game, as_of=None):
    try:
        d = _dist(game, as_of)
    except L.Refuse:
        return None
    c, k = _par()["tilt"], _par()["tilt_margin_scale"]
    mt, st = L.moments(d["pt"], TR)

    def seed(h, a):
        zm, zt = (h - a - d["mu"][0]) / (k * math.sqrt(mt)), (h + a - mt) / st
        return np.exp(np.clip(c[0] * np.abs(zm) * zt + c[1] * zm * zt, -12, 12))

    h, a, w = L.couple(d["pm"], MR, d["pt"], TR, seed)
    return L.joint_dict(h, a, w, d["basis"], "Margin and total follow predict(); big wins go with higher totals as in 2008-2026 results. Finals totals leave out extra time.")
