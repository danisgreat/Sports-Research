"""Rugby league predictions for the owner's request format (model boost, 17 Dec 2026).

    from research.model_boost_2026_12_17.rugby_league.predict import predict
    rows = predict(game, contracts)          # game, contracts = ml.one_chat_ops.parse_message / contracts_for

Committed inputs only (params/): params.json (per-year walk-forward selections, blend weights, distribution settings,
score-lump weights, Elo league terms), state_elo.csv, state_massey.csv, state_engine.json (team state after the last
result before 15 Dec 2026), teams.csv (names for matching). Needs numpy only.

Model: blend of (1) online team ratings (margin strength + scoring pace, three best settings averaged), (2) time-decayed
least-squares ratings, (3) the repository's engine ridge projection; then a discrete distribution for the score
difference and the total (normal kernel x observed score "lumps", e.g. 2, 4, 6, 12 points). Scores include golden
point extra time. Every contract row is returned with "p" (probability the side wins outright), "p_push" (exact line,
whole-number lines and draws) and "basis".

as_of: None or a date on/after the state date uses the committed state. An earlier date rebuilds the state from the
private results table using only games dated before as_of, with the settings selected for that year (needs the
repository's model code and ~/sports_private_data/model_boost_2026_12_17/rugby_league/tables/GAMES.csv).
"""
from __future__ import annotations

import csv
import datetime as dt
import difflib
import json
import math
import os
import re

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PDIR = os.path.join(HERE, "params")
MGRID = np.arange(-130, 131)
TGRID = np.arange(0, 181)

POOL_RULES = [  # (regex on the request's competition text, pool, group)
    (r"(women|womens|women's|\bw\b|nrlw).*origin|origin.*(women|womens|women's|\(w\))", "W_ORIGIN", "W_ORIGIN"),
    (r"origin", "ORIGIN", "ORIGIN"),
    (r"nrlw|nrl women|nrl women's|telstra women", "NRLW", "NRLW"),
    (r"women.*super league|super league.*women|\bwsl\b", "W_SL", "W_SL"),
    (r"(nswrl|qrl|bmd|harvey norman).*women|women.*(nswrl|qrl|premiership)", "W_STATE", "W_STATE"),
    (r"women.*(world cup|test|international|pacific|ashes|nations)|(world cup|test|international|pacific).*women",
     "W_INTL", "W_INTL"),
    (r"world club", "CROSS", "CROSS"),
    (r"world cup|\btest\b|international|pacific|ashes|four nations|tri-?nations|anzac|baskerville|european championship"
     r"|nations cup", "INTL", "INTL"),
    (r"challenge cup|1895", "UK", "UK_CUP"),
    (r"super league|magic weekend", "UK", "SL"),
    (r"nsw cup|knock-?on effect|canterbury cup|new south wales cup", "NSW_CUP", "NSW_CUP"),
    (r"qld cup|queensland cup|hostplus|intrust", "QLD_CUP", "QLD_CUP"),
    (r"league one|league 1|\bl1\b", "UK", "L1"),
    (r"championship", "UK", "CHAMP"),
    (r"\bnrl\b|national rugby league|telstra premiership|rugby league", "NRL", "NRL"),
]
WOMEN = {"NRLW", "W_SL", "W_STATE", "W_INTL", "W_ORIGIN"}
SYN = {"queensland": "qld", "north": "north", "st": "st", "saint": "st", "sydney": "sydney", "nz": "new zealand",
       "png": "papua new guinea", "kiwis": "new zealand", "kangaroos": "australia", "lions": "england",
       "maroons": "qld", "blues": "nsw", "new south wales": "nsw", "usa": "usa", "kumuls": "papua new guinea",
       "bati": "fiji", "mate maa": "tonga", "toa samoa": "samoa", "wolfhounds": "ireland", "dragonhearts": "wales",
       "bravehearts": "scotland", "cedars": "lebanon", "chanticleers": "france", "hull kr": "hull kingston rovers"}
STOP = {"w", "women", "womens", "rlfc", "rl", "fc", "the", "rugby", "league", "club", "team", "nrlw"}

_cache: dict = {}


# ------------------------------------------------------------------ loading
def _load_committed():
    if "committed" in _cache:
        return _cache["committed"]
    par = json.load(open(os.path.join(PDIR, "params.json"), encoding="utf8"))
    elo = {}
    with open(os.path.join(PDIR, "state_elo.csv"), encoding="utf8") as f:
        for r in csv.DictReader(f):
            e = elo.setdefault(int(r["cfg"]), dict(S={}, T={}, N={}, LAST={}, TIER={}))
            k = r["key"]
            e["S"][k], e["T"][k] = float(r["S"]), float(r["T"])
            e["N"][k], e["LAST"][k] = int(r["N"]), int(r["last_day"])
            if r["tier"]:
                e["TIER"][k] = r["tier"]
    for cid, gs in par["elo_group_state"].items():
        if int(cid) in elo:
            elo[int(cid)].update(gs)
    mas = {}
    with open(os.path.join(PDIR, "state_massey.csv"), encoding="utf8") as f:
        for r in csv.DictReader(f):
            m = mas.setdefault(r["cfg"], {}).setdefault(r["pool"], dict(s={}, t={}, h={}, mu={}, w={}))
            v = float(r["value"])
            if r["kind"] == "team":
                m["s"][r["name"]] = v
                m["w"][r["name"]] = float(r["weight"])
            elif r["kind"] == "team_total":
                m["t"][r["name"]] = v
            elif r["kind"] == "group_home":
                m["h"][r["name"]] = v
            else:
                m["mu"][r["name"]] = v
    eng = json.load(open(os.path.join(PDIR, "state_engine.json"), encoding="utf8"))
    teams = {}
    with open(os.path.join(PDIR, "teams.csv"), encoding="utf8") as f:
        for r in csv.DictReader(f):
            teams.setdefault(r["pool"], []).append((r["key"], r["names"].split("|"), int(r["last_day"])))
    st = dict(par=par, elo=elo, massey=mas, engine_state=eng, engine_model=eng["model"], teams=teams,
              year=2027, last_day=par["state_last_result_day"])
    _cache["committed"] = st
    return st


def _replay(as_of: dt.date, pool: str | None = None):
    """State from private results strictly before as_of, with the settings selected for as_of's year."""
    key = ("replay", as_of.isoformat(), pool)
    if key in _cache:
        return _cache[key]
    import sys
    sys.path.insert(0, HERE)
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
    import export
    import model
    base = _load_committed()
    g = model.load_table()
    rows = g[g.date < as_of.isoformat()]
    year = min(max(as_of.year, 2016), 2027)
    st = export.build_state(rows, base["par"], year, pools=[pool] if pool else None)
    eng = st["engine_state"]
    out = dict(par=base["par"], elo={int(k): v for k, v in st["elo"].items()}, engine_state=eng,
               engine_model=st["engine_model"], teams=base["teams"], year=year, last_day=st["last_day"],
               massey={cfg: {pool: dict(s=dict(zip(s["teams"], s["s"])), t=dict(zip(s["teams"], s["t"])),
                                          h=dict(zip(s["groups"], s["h"])), mu=dict(zip(s["groups"], s["mu"])),
                                          w=dict(zip(s["teams"], s["weight"])))
                                  for pool, s in states.items()} for cfg, states in st["massey"].items()},
               rows_used=len(rows), max_row_date=str(rows.date.max()))
    _cache[key] = out
    return out


# ------------------------------------------------------------------ matching
def resolve_pool(comp: str):
    c = (comp or "").lower()
    for rx, pool, grp in POOL_RULES:
        if re.search(rx, c):
            return pool, grp, False
    return "NRL", "NRL", True


def _tokens(s: str) -> list[str]:
    s = s.lower().replace("(w)", " ").replace("’", "'")
    s = re.sub(r"[^a-z0-9 ]+", " ", s.replace("-", " "))
    for a, b in SYN.items():
        s = re.sub(rf"\b{a}\b", b, s)
    return [t for t in s.split() if t not in STOP]


def resolve_team(name: str, pool: str, teams: dict):
    """Best team key in the pool for a request name, or None. Prefers whole-token matches and recent teams."""
    q = _tokens(name)
    if not q:
        return None, 0.0
    best, score = None, 0.0
    qs = " ".join(q)
    for key, names, last in teams.get(pool, []):
        cands = [" ".join(_tokens(n)) for n in names if n]
        tok = set(" ".join(cands).split())
        sub = all(t in tok for t in q)
        r = max([difflib.SequenceMatcher(None, qs, c).ratio() for c in cands] + [0.0])
        s = r + (0.6 if sub else 0.0) + 1e-9 * last
        if s > score:
            best, score = key, s
    return (best, score) if score >= 0.75 else (None, score)


# ------------------------------------------------------------------ the three forecasters
def _elo(st, pool, grp, kh, ka, home_flag, final, day):
    """Online ratings: mean of the selected settings (margin and total chosen separately)."""
    par = st["par"]
    sel = par["years"][str(st["year"])][pool]
    ms, ts = [], []
    for which, ids in (("m", sel["elo_m"]), ("t", sel["elo_t"])):
        for cid in ids:
            c = par["elo_configs"][str(cid)]
            e = st["elo"][int(cid)]

            def team(k):
                key = f"{pool}:{k}" if k else "?"
                if key not in e["S"]:
                    return e["NEWS"].get(pool, 0.0), e["NEWT"].get(pool, 0.0), None
                gap = day - e["LAST"][key]
                s, t = e["S"][key], e["T"][key]
                if gap > 30:
                    s *= c["carry_m"] ** (gap / 365.0)
                    t *= c["carry_t"] ** (gap / 365.0)
                return s, t, e["TIER"].get(key)
            s1, p1, tier1 = team(kh)
            s2, p2, tier2 = team(ka)
            if which == "m":
                r1 = grp if grp in ("SL", "CHAMP", "L1") else (tier1 or grp)
                r2 = grp if grp in ("SL", "CHAMP", "L1") else (tier2 or grp)
                off = e["OFF"].get(r1, 0.0) - e["OFF"].get(r2, 0.0) if r1 != r2 else 0.0
                h = e["H"].get(grp, c["h0"]) * home_flag * (c["final_h"] if final else 1.0)
                ms.append(h + s1 - s2 + off)
            else:
                ts.append(e["MU"].get(grp, 40.0 if pool not in WOMEN else 32.0) + p1 + p2)
    return float(np.mean(ms)), float(np.mean(ts))


def _massey(st, pool, grp, kh, ka, home_flag, final):
    sel = st["par"]["years"][str(st["year"])][pool]
    fh = st["par"].get("massey_final_h", 0.5)
    out = []
    for which, cfg in (("m", sel["massey_m"]), ("t", sel["massey_t"])):
        m = st["massey"].get(f"{cfg[0]}|{cfg[1]}", {}).get(pool)
        if m is None:
            out.append(None)
            continue
        if which == "m":
            h = m["h"].get(grp, 4.0) * home_flag * (fh if final else 1.0)
            out.append(h + m["s"].get(kh, 0.0) - m["s"].get(ka, 0.0))
        else:
            mu = m["mu"].get(grp, np.mean(list(m["mu"].values())) if m["mu"] else 40.0)
            out.append(mu + m["t"].get(kh, 0.0) + m["t"].get(ka, 0.0))
    return out


def _engine(st, pool, grp, kh, ka, neutral, day):
    """ml/sport_models/engine.py row() + ridge, from the saved engine state (numpy only)."""
    mdl = st["engine_model"]
    es = st["engine_state"]
    teams = es["teams"].get(grp, {})
    a = teams.get(f"{pool}:{kh}")
    b = teams.get(f"{pool}:{ka}")
    lg = es["groups"].get(grp)
    if mdl is None or a is None or b is None or lg is None or lg["n"] < 50 or min(a["n"], b["n"]) < 4:
        return None

    def side(t):
        age = max(day - t["last"], 0) if t["last"] else 30
        decay = 0.5 ** (max(age - 45, 0) / 220)
        return [t["rating"] * decay, t["surface"].get(grp, 0.0) * decay, math.log1p(min(100, t["n"])),
                math.log1p(min(age, 30)), sum(day - d0 <= 7 for d0 in t["recent"]), float(age > 45),
                *[np.nan if v is None else v for v in t["history"]]]
    L, R = side(a), side(b)
    x = np.array([float(not neutral), *lg["history"], abs(L[0] - R[0]), *[v - w for v, w in zip(L, R)],
                  *[v + w for v, w in zip(L, R)]], float)
    z = np.nan_to_num((x - np.asarray(mdl["avg"])) / np.asarray(mdl["scale"])).clip(-5, 5)
    y = z @ np.asarray(mdl["coef"]).T + np.asarray(mdl["offset"])
    return float(y[0]), float(y[1])


# ------------------------------------------------------------------ distribution
def _pmf(mu, sd, grid, lumps):
    z = (grid - mu) / sd
    p = np.exp(-0.5 * z * z) * lumps
    return p / p.sum()


def _ndtr(x):
    """Standard normal CDF, numpy only (Abramowitz-Stegun 7.1.26 erf, |error| < 1.5e-7)."""
    z = np.asarray(x, float) / math.sqrt(2.0)
    s = np.sign(z)
    a = np.abs(z)
    t = 1.0 / (1.0 + 0.3275911 * a)
    y = 1.0 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * \
        np.exp(-a * a)
    return 0.5 * (1.0 + s * y)


def _total_given_margin(Pm, mu_t, beta, sdc):
    keep = Pm > 1e-7
    m = MGRID[keep]
    pm = Pm[keep] / Pm[keep].sum()
    a = np.abs(m)
    ea = float((np.abs(MGRID) * Pm).sum())
    c = mu_t + beta * (a - ea)
    t = TGRID[None, :]
    par_ok = (t - a[:, None]) % 2 == 0
    P = np.where(par_ok, _ndtr((t + 1 - c[:, None]) / sdc) - _ndtr((t - 1 - c[:, None]) / sdc), 0.0)
    P[np.arange(len(a)), a.clip(0, TGRID[-1])] += _ndtr((a - 1 - c) / sdc)
    P[t < a[:, None]] = 0.0
    P /= P.sum(1, keepdims=True)
    return pm @ P


def distribution(st, pool, mu_m, mu_t):
    par = st["par"]
    ys = par["years"][str(st["year"])]
    d = ys[pool]["dist"]
    sex = "W" if pool in WOMEN else "M"
    lm, lt = (np.asarray(x) for x in par["lumps"][str(st["year"])][sex])
    sdm = d["sdm"] * (1 + d["bm"] * (abs(mu_m) - d["mean_abs_m"]))
    sdt = d["sdt"] * (1 + d["bt"] * (mu_t - d["mean_t"]))
    sdm = min(max(sdm, 0.5 * d["sdm"]), 2 * d["sdm"])
    sdt = min(max(sdt, 0.5 * d["sdt"]), 2 * d["sdt"])
    Pm = _pmf(mu_m, sdm, MGRID, lm)
    # total: implied by the margin distribution (blow-outs score more; whole-number scores), see validate.py
    Pt = _total_given_margin(Pm, mu_t, d["beta_abs"], d["sdt_cond"] * (sdt / d["sdt"])) if "beta_abs" in d else \
        _pmf(mu_t, sdt, TGRID, lt)
    return Pm, Pt, sdm, sdt


# ------------------------------------------------------------------ public API
def forecast(pool, grp, home, away, day, home_flag=1.0, final=False, st=None):
    st = st or _load_committed()
    if pool not in st["par"]["years"][str(st["year"])]:
        raise ValueError("no model for pool " + pool)
    kh, sh = resolve_team(home, pool, st["teams"])
    ka, sa = resolve_team(away, pool, st["teams"])
    notes = []
    for nm, k in ((home, kh), (away, ka)):
        if k is None:
            notes.append(f"unknown team '{nm}': competition newcomer prior")
    em, et = _elo(st, pool, grp, kh, ka, home_flag, final, day)
    qm, qt = _massey(st, pool, grp, kh, ka, home_flag, final)
    eng = _engine(st, pool, grp, kh, ka, home_flag <= 0, day)
    w = st["par"]["years"][str(st["year"])][pool]
    comps_m = [em, em if qm is None else qm, em if eng is None else eng[0]]
    comps_t = [et, et if qt is None else qt, et if eng is None else eng[1]]
    if eng is None:
        notes.append("engine component not ready (few games): replaced by ratings")
    mu_m = float(np.dot(w["w_m"], comps_m))
    mu_t = float(np.dot(w["w_t"], comps_t))
    return dict(mu_m=mu_m, mu_t=mu_t, keys=(kh, ka), notes=notes, comps_m=comps_m, comps_t=comps_t)


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    comp = game.get("competition", "")
    pool, grp, guessed = resolve_pool(comp)
    start = game.get("scheduled_start") or ""
    try:
        gday = dt.date.fromisoformat(start[:10])
    except ValueError:
        gday = dt.date(2026, 12, 15)
    st = _load_committed()
    asof = dt.date.fromisoformat(as_of[:10]) if as_of else None
    if asof is None and gday.toordinal() <= st["last_day"]:
        asof = gday  # a game inside the saved history is answered from results before it, never from the later state
    if asof is not None and asof.toordinal() <= st["last_day"]:
        st = _replay(asof, pool)
    day = max(gday.toordinal(), (asof.toordinal() if asof else 0))
    final = bool(re.search(r"final|semi|elimination|qualif|grand", comp, re.I))
    home_flag = 0.0 if game.get("neutral") else 1.0
    notes = []
    if guessed:
        notes.append("competition not recognised: NRL model")
    if pool == "CROSS":
        raise ValueError("World Club Challenge (NRL v Super League) is not modelled")
    f = forecast(pool, grp, game.get("home", ""), game.get("away", ""), day, home_flag, final, st)
    Pm, Pt, sdm, sdt = distribution(st, pool, f["mu_m"], f["mu_t"])
    basis0 = (f"{pool}/{grp} blend: exp. margin {f['mu_m']:+.1f} (sd {sdm:.1f}), exp. total {f['mu_t']:.1f} "
              f"(sd {sdt:.1f}); state through {dt.date.fromordinal(st['last_day']).isoformat()}")
    if notes or f["notes"]:
        basis0 += "; " + "; ".join(notes + f["notes"])
    out = []
    for c in contracts:
        r = dict(c)
        fam, side, line = c.get("family"), c.get("side"), _num(c.get("line"))
        if fam in ("HANDICAP", "WINNER"):
            L = 0.0 if (fam == "WINNER" or line is None) else line
            if side == "HOME":
                win, push = MGRID + L > 0, MGRID + L == 0
            else:
                win, push = -MGRID + L > 0, -MGRID + L == 0
            r["p"] = float(Pm[win].sum())
            r["p_push"] = float(Pm[push].sum())
        elif fam == "TOTAL" and line is not None:
            if side == "OVER":
                r["p"] = float(Pt[TGRID > line].sum())
            else:
                r["p"] = float(Pt[TGRID < line].sum())
            r["p_push"] = float(Pt[TGRID == line].sum())
        else:
            r["p"], r["p_push"] = None, None
            r["basis"] = "unsupported contract for rugby league model"
            out.append(r)
            continue
        r["basis"] = basis0
        out.append(r)
    return out
