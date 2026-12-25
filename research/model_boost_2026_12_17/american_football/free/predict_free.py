"""American football (NFL, NFL preseason, college, CFL) without any bookmaker number.

    rows = predict(game, contracts, as_of=None)      p, p_push, basis, info_missing, mean, sd per contract
    dist = joint(game, as_of=None)                   weighted final scores (home, away), overtime included

Score model: main's `predict.py` (ratings plus ridge and tree corrections), the edge round's price-free quarterback, weather, roof and travel effects for the
NFL, the starting-quarterback effect for the top college division (FBS), and the spread of results refitted in this round where past seasons supported it
(REPORT_FREE.md). The contract line is used only as the threshold. Prices, odds, openers, closers, book names and notes are never read.

All of it was refitted on 23 Dec 2026 on every game that had finished by the training cutoff, 22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00Z
(params/retrain_20261223.json, written by swarm_20261223/retrain.py final), except the college margin and total tables and the college quarterback table, which end on 15 Dec 2026.

Optional game keys: neutral, home_last_played, away_last_played (dates of each side's last game), home_qb, away_qb, and info lines QB ("Chiefs = name; ..."),
Out ("Chiefs: name, name"), Weather, Venue.
A side is matched only to a team of its own kind and name (no junior-varsity or women's sides, no school that only shares a place name); a college with fewer
than three stored games is refused."""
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
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import free_lib as L  # noqa: E402


def _module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


V2 = _module("af_free_v2", os.path.join(SPORT, "edge", "predict_v2.py"))
V1 = V2.V1
MR, TR = V1.MR, V1.TR
EPOCH = V1.EPOCH.toordinal()                      # V1 counts days from 1970, dates here are ordinals
SAVED_THROUGH = "15 Dec 2026"                    # the release's files, still used by ../predict.py and older studies
DIVISION = {t: i for i, d in enumerate(("BUF MIA NE NYJ", "BAL CIN CLE PIT", "HOU IND JAX TEN", "DEN KC LAC LV", "DAL NYG PHI WAS", "CHI DET GB MIN", "ATL CAR NO TB", "ARI LA SEA SF"))
            for t in d.split()}                    # the corrections were fitted with a division-game flag; main's predict.py sends 0 for every NFL game
_C = {}


def _json(name, *path):
    if name not in _C:
        with open(os.path.join(*path), encoding="utf8") as f:
            _C[name] = json.load(f)
    return _C[name]


def _par():
    return _json("free", HERE, "params", "free_params.json")


def use_retrain(on=True):
    """Put the refit of 23 Dec 2026 over the release's parameters and ratings (the state every forecast uses), or go back to the release for a comparison."""
    C, E = V1._load(), V2._load()
    if "saved" not in _C:
        _C["saved"] = ({k: C[k] for k in ("teams", "pools", "stage1", "stage2", "hgb", "stage3")}, dict(E))
    C.update(_C["saved"][0])
    E.update(_C["saved"][1])
    _C["through"] = SAVED_THROUGH
    if on:
        r = _json("retrain", HERE, "params", "retrain_20261223.json")
        C["teams"] = {p: {k: dict(t, **r["teams"].get(p, {}).get(k, {})) for k, t in x.items()} for p, x in C["teams"].items()}
        C["pools"], C["stage1"] = dict(C["pools"], **r["pools"]), dict(C["stage1"], state_day=dt.date.fromisoformat(r["state_date"]).toordinal() - EPOCH)
        for k in ("stage2", "hgb", "stage3"):
            C[k] = dict(C[k], **{"2027": r[k]})
        E["s4"] = dict(E["s4"], coefs=dict(E["s4"]["coefs"], **{"2027": r["stage4"]}))
        st, n = E["st"], r["nfl"]
        E["st"] = dict(st, qbs=n["qbs"], teams={k: dict(t, **n["teams"].get(k, {})) for k, t in st["teams"].items()}, climate=dict(st["climate"], **n["climate"]))
        _C["through"] = f"{r['cutoff']['aedt']} ({r['cutoff']['utc']})"
    for k in [k for k in _C if isinstance(k, int)]:            # drop cached replays of past days
        del _C[k]


def _college_qb(keys, qb):
    """Points added to the home margin by the starting quarterbacks (FBS), or None when a team is not in the table."""
    q = _json("cfb", SPORT, "improve_model", "params", "cfb_qb_state.json")
    x, how = [], []
    for side, key in zip(("HOME", "AWAY"), keys):
        t = q["teams"].get(key or "")
        if t is None:
            return None, ""
        qid, txt = t["last"], "usual quarterback assumed"
        if qb.get(side):
            n = V2._norm(qb[side])
            hit = [k for k, v in q["qbs"].items() if V2._norm(v["name"]) == n]
            qid = t["last"] if t["last"] in hit else max(hit, key=lambda k: q["qbs"][k]["n"]) if hit else None
            txt = f"{qb[side]} starts" + ("" if hit else " (no college start in the data: new starter)")
        v = q["qbs"].get(qid)
        val = (v["ay"] + q["k_prior"] * q["league_mean"]) / (v["db"] + q["k_prior"]) - q["league_mean"] if v else 0.0
        x.append([float(qid != t["last"]), float((v["n"] if v else 0) < 3), val - t["recent"], val])
        how.append(f"{side.lower()} {txt}")
    return float(np.array(q["coef"]) @ (np.array(x[0]) - np.array(x[1]))), "; ".join(how)


def _starters(game, inf, keys, comp):
    """Named quarterbacks per side; an Out line naming the usual starter means an unknown replacement."""
    qb = {}
    for k in ("qb", "qbs", "starters"):
        qb.update(L.team_map(inf.get(k, []), game))
    for s, k in (("HOME", "home_qb"), ("AWAY", "away_qb")):
        if game.get(k):
            qb[s] = str(game[k])
    st = V2._load()["st"] if comp == "NFL" else _json("cfb", SPORT, "improve_model", "params", "cfb_qb_state.json")
    for s, names in {**L.people(inf.get("injuries", []), game), **L.people(inf.get("out", []), game)}.items():
        t = st["teams"].get(keys[0 if s == "HOME" else 1] or "")
        usual = st["qbs"].get(t["last"], {}).get("name") if t else None
        if usual and not qb.get(s) and any(V2._norm(n) in (V2._norm(usual), V2._norm(usual.split()[-1])) for n in names):
            qb[s] = "unknown replacement"
    return qb


SCHOOL = set("wesleyan tech state college university baptist christian western eastern northern southern central valley international methodist lutheran nazarene catholic maritime coastal "
             "poly institute mines city west east north south behrend duluth lynchburg memorial saint st".split())


def _side(raw, comp, pool, teams, day):
    """(team key, whether main's own name search finds it too). "Montana Tech" is not Montana, "Navy JV" is not Navy, "New York" alone is nobody."""
    need, span = _par()["few"]["min_games"], _par()["few"]["days"]
    what, tm, n = L.kind(raw, comp), teams.get(pool, {}), V1._norm(raw)
    if what != "men":
        raise L.no_history(raw, what)
    ago = f"in the last {span} days"
    unknown = L.no_history(raw, "men", 0, need, ago)
    key = main = V1.resolve_team(raw, pool, teams, day - EPOCH)
    if pool in ("NFL", "NFLPRE") and raw.strip().upper() not in V1.NFL_SHORT:
        city = [k for k, full in V1.NFL_SHORT.items() if V1._norm(full).startswith(n + " ")]
        if len(city) > 1:
            raise L.Refuse(f"{raw!r} is the city of two teams", [f"full name of the team called {raw!r}"])
        key = city[0] if city else key
    if pool == "NCAA" and not (key and n in [V1._norm(x) for x in tm[key]["names"]]):
        now = {k: [V1._norm(x) for x in t["names"]] for k, t in tm.items() if t["last"] is not None and day - EPOCH - t["last"] < span}
        exact = max(((t["last"], k) for k, t in tm.items() if t["last"] is not None and n in [V1._norm(x) for x in t["names"]]), default=None)
        place = [(len(x), k, x) for k, names in now.items() for x in names if len(x) >= 4 and n.startswith(x + " ")]
        if exact:                                          # "Montana Western" is stored itself; main reads it as Montana
            key = exact[1]
        elif place:                                        # words after the place name: the team's own nickname is fine, another school's name is not
            _, key, base = max(place)
            rest, own = set(n[len(base):].split()) - {"university", "football", "team"}, {w for x in now[key] for w in x.split()} - SCHOOL
            nick = any(x.startswith(base + " ") for x in now[key])       # is the nickname stored?
            if rest and not rest & own and (nick or rest & (SCHOOL - {"college"})):
                raise unknown
        elif key and any(min(len(x), len(n)) >= 4 and abs(len(x) - len(n)) >= 2 and (x.startswith(n) or n.startswith(x)) for x in now.get(key, ())):
            raise unknown                                  # "Concordia" is not Concord
    if key is None or key not in tm:
        raise unknown
    if pool == "NCAA" and (tm[key]["games"] < need or day - EPOCH - (tm[key]["last"] or 0) > span):
        raise L.no_history(raw, "men", int(tm[key]["games"]) if tm[key]["games"] < need else 0, need, ago)
    return key, key == main


def _dist(game, as_of):
    if "through" not in _C:
        use_retrain()
    q, inf = _par(), L.info(game)
    comp = V1.resolve_comp(str(game.get("competition") or ""))
    if comp is None:
        raise L.Refuse(f"competition {game.get('competition')!r} is not modelled (NFL, NFL preseason, college and CFL are)", [f"results of {game.get('competition')!r}"])
    state = V1._load()["stage1"]["state_day"] + EPOCH
    day, cut, through = L.when(game, as_of, state, offset_h=-5)
    pool = {"NFL": "NFL", "NFL Preseason": "NFLPRE", "CFL": "CFL"}.get(comp, "NCAA")
    teams, pools, year = V1._load()["teams"], V1._load()["pools"], None
    if cut is not None:
        if cut not in _C:
            if not os.path.exists(V1.PRIVATE_HISTORY):
                raise L.Refuse(f"a game that started before {_C['through']} needs the private results table")
            _C[cut] = V1._replay(cut - EPOCH, V1.PRIVATE_HISTORY)
        teams, pools = _C[cut][:2]
        y, ys = dt.date.fromordinal(cut).year, sorted(int(k) for k in V1._load()["stage2"])
        year = str(min(max(y, ys[0]), ys[-1]))
    names = [str(game.get(k) or "").strip() for k in ("home", "away")]
    if not all(names):
        raise L.Refuse("a team name is missing")
    keys, plainly = zip(*(_side(n, str(game.get("competition") or ""), pool, teams, day) for n in names))
    if keys[0] == keys[1]:
        raise L.Refuse(f"both sides read as {keys[0]}")
    post = V1._stage_of(pool, day - EPOCH) == "POST"
    typical = q["typical_rest"].get(f"{pool}|{'POST' if post else 'REG'}", 7)
    if pool == "NCAA" and not any(k in teams["NCAA"] and teams["NCAA"][k]["div"] == "fbs" for k in keys):
        typical = 7                                    # lower-division play-offs are weekly; only bowl teams wait about four weeks
    last, notes, missing = L.last_played(game, day, through, typical)
    tm = dict(teams.get(pool, {}))
    for k, s in zip(keys, ("HOME", "AWAY")):
        if k in tm and last[s] is not None:
            tm[k] = dict(tm[k], last=float(last[s] - EPOCH))
    for i, k in enumerate(keys):
        if not plainly[i]:                             # main's search would take another team: hand it the key itself as a name
            names[i] = k
            if pool == "NCAA":
                tm[k] = dict(tm[k], names=[*tm[k]["names"], k])
    neutral = str(game.get("neutral")).lower() in ("true", "1") or any(re.search(r"\bneutral\b", v, re.I) for v in inf.get("venue", []))
    division = int(DIVISION.get(keys[0], -1) == DIVISION.get(keys[1], -2)) if comp == "NFL" else None
    _, _, d = V1.game_distribution(comp, names[0], names[1], day - EPOCH, neutral, conf_game=division, teams=dict(teams, **{pool: tm}), pools=pools, year_key=year)
    comp, mu_m, mu_t = d["comp"], d["mu_m"], d["mu_t"]
    if comp in ("NFL", "NCAA FBS"):
        qb = _starters(game, inf, keys, comp) if cut is None else {}
        if len(qb) < 2:
            missing.append("starting quarterbacks")
    if comp == "NFL":
        wx = L.weather(inf.get("weather", []))
        g = {k: v for k, v in dict(scheduled_start=game.get("scheduled_start"), home_qb=qb.get("HOME"), away_qb=qb.get("AWAY"), roof=wx.get("roof")).items() if v}
        if any(re.search(r"\b(dome|indoors?|roof closed)\b", v, re.I) for v in inf.get("venue", [])):
            g["roof"] = "dome"
        if "wind_kmh" in wx:
            g["wind_mph"] = wx["wind_kmh"] / 1.609
        if "temp_c" in wx:
            g["temp_f"] = wx["temp_c"] * 1.8 + 32
        if not wx and "roof" not in g:
            missing.append("weather")
        am, at, n2 = V2.nfl_adjustment(g, keys[0], keys[1], day - EPOCH, year or 2027, use_qb=cut is None)
        mu_m, mu_t = mu_m + am, mu_t + at
        notes += [f"quarterbacks, weather and travel {am:+.1f} margin, {at:+.1f} total"] + [n.replace("v2: ", "") for n in n2]
    elif comp == "NCAA FBS" and cut is None:
        s, how = _college_qb(keys, qb)
        if s is not None:
            mu_m += s
            notes.append(f"quarterbacks {s:+.1f} margin ({how})")
    th, ta = (V1._roll(tm[k], V1._load()["stage1"][pool], V1._season_of(pool, day - EPOCH), day - EPOCH) if k in tm else dict(P=V1._load()["stage1"][pool]["P0"], n=0) for k in keys)
    pm, pt = _spread(comp, mu_m, mu_t, th["P"] + ta["P"], float(min(th["n"], ta["n"]) < 3), year)
    if post or comp.startswith("NCAA"):                # no ties
        pm = np.where(MR == 0, 0.0, pm)
        pm /= pm.sum()
    basis = (f"{comp} score model, no bookmaker number used; {'results known by ' + _C['through'] if cut is None else 'state before ' + str(dt.date.fromordinal(cut))}; expected margin "
             f"{mu_m:+.1f} (home), total {mu_t:.1f}, overtime included" + "".join("; " + n for n in notes))
    return dict(pm=pm, pt=pt, basis=basis, missing=missing, mu=(mu_m, mu_t), grp=V1.SCALE_GROUP[comp])


def _spread(comp, mu_m, mu_t, P, early, year):
    """Margin and total distributions. NFL, preseason and CFL: main's fitted spread. College: margin spread refitted with rating uncertainty and early season,
    totals from a table of final scores with learned weights for common scores and common margins (both lowered the error on 2017-2022 and held up after)."""
    s3 = V1._load()["stage3"]
    pm, pt = V1._pmfs(mu_m, mu_t, s3[year or max(s3, key=int)][V1.SCALE_GROUP[comp]])
    if not comp.startswith("NCAA"):
        return pm, pt
    q = _par()["college"]
    q = q[year or "2027"] if (year or "2027") in q else q[min(q, key=int)]
    xm, xt = [1, min(abs(mu_m), 45) / 10, P / 50 - 1, early], [1, min(max(mu_t, 20), 75) / 10 - 4.5, P / 50 - 1, early]
    f, g = q["m"], q["t"]
    pm = L.pmf(mu_m, math.exp(np.dot(f["b"], xm)), f["nu"], np.asarray(f["w"])[np.abs(MR)], MR)
    ws, wd = np.asarray(g["ws"]), np.asarray(g["wd"])
    h, a = (x.ravel() for x in np.indices((len(ws), len(ws))))
    m, t = h - a, h + a
    w = ws[h] * ws[a] * wd[np.minimum(np.abs(m), len(wd) - 1)]
    sm, st, lm, lt = math.exp(np.dot(g["bm"], xm)) * g["c"][0], math.exp(np.dot(g["bt"], xt)) * g["c"][1], mu_m, mu_t
    for i in range(3):                                 # two corrections keep the table's mean on the expected margin and total
        p = L.tpdf((m - lm) / sm, g["num"]) * L.tpdf((t - lt) / st, g["nut"]) * w
        p /= p.sum()
        lm, lt = lm + mu_m - p @ m, lt + mu_t - p @ t
    pt = np.bincount(t, p, len(TR))[:len(TR)]
    return pm, pt / pt.sum()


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
    f = _par()["joint"][d["grp"]]
    ws, c = np.asarray(f["score"]), f["tilt"]
    (mm, sm), (mt, st) = L.moments(d["pm"], MR), L.moments(d["pt"], TR)

    def seed(h, a):
        zm, zt = (h - a - mm) / sm, (h + a - mt) / st
        return ws[np.minimum(h, len(ws) - 1)] * ws[np.minimum(a, len(ws) - 1)] * np.exp(np.clip(c[0] * np.abs(zm) * zt + c[1] * zm * zt, -12, 12))

    h, a, w = L.couple(d["pm"], MR, d["pt"], TR, seed)
    return L.joint_dict(h, a, w, d["basis"], "Margin and total follow predict(); team scores carry the learned weights of common football scores (17, 20, 24, 27 ...).")
