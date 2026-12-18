"""American football predictions for the owner's request format (model boost, 17 Dec 2026).

    from research.model_boost_2026_12_17.american_football.predict import predict
    rows = predict(game, contracts)       # game, contracts = ml.one_chat_ops.parse_message / contracts_for

Committed inputs only (params/ in this folder; numpy needed, nothing else):
  stage1.json   rating parameters per pool (NFL, NFL preseason, NCAA all divisions, CFL)
  state.csv     team offence/defence ratings, variance, programme means, last game day, as of 15 Dec 2026
  pools.json    pool scoring levels as of 15 Dec 2026
  stage2.json   ridge corrections per refit year (fitted on games before 1 January of that year; key "2027" = all
                games through 15 Dec 2026)
  stage3.json   margin/total distribution scale and key-number weights per refit year and group
Every contract row comes back with "p" (probability that the side wins; for integer lines p excludes the push and
"p_push" holds it) and "basis". Families: HANDICAP, WINNER, TOTAL, final score including overtime.

as_of: None, or a date on/after the state date, uses the committed state. An earlier date replays the private results
table (~/sports_private_data/model_boost_2026_12_17/american_football/tables/games.csv, or history=path) using only
games dated before as_of, with the stage-2/3 fits of that year, so nothing on or after as_of can enter.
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
PAR = os.path.join(HERE, "params")
PRIVATE_HISTORY = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/american_football/tables/games.csv")
EPOCH = dt.date(1970, 1, 1)
MR = np.arange(-120, 121)
TR = np.arange(0, 181)
COMPS = ["NFL", "NFL Preseason", "NCAA FBS", "NCAA FCS", "NCAA D2/D3", "CFL"]
DIVS = ["fbs", "fcs", "ii", "iii", "na", "NFL", "CFL"]
SCALE_GROUP = {"NFL": "NFL", "NFL Preseason": "PRE", "NCAA FBS": "NCAA", "NCAA FCS": "NCAA", "NCAA D2/D3": "NCAA",
               "CFL": "CFL"}
COMP_ALIASES = [
    (r"(nfl|national football league).*(pre-?season|exhibition|hall of fame)|(pre-?season|exhibition).*nfl", "NFL Preseason"),
    (r"\bnfl\b|national football league", "NFL"),
    (r"\bcfl\b|canadian football", "CFL"),
    (r"ncaa|ncaaf|college|\bfbs\b|\bfcs\b|meac|swac|bowl|cfp|playoff", "NCAA"),
]
NFL_SHORT = {"ARI": "Arizona Cardinals", "ATL": "Atlanta Falcons", "BAL": "Baltimore Ravens", "BUF": "Buffalo Bills",
             "CAR": "Carolina Panthers", "CHI": "Chicago Bears", "CIN": "Cincinnati Bengals", "CLE": "Cleveland Browns",
             "DAL": "Dallas Cowboys", "DEN": "Denver Broncos", "DET": "Detroit Lions", "GB": "Green Bay Packers",
             "HOU": "Houston Texans", "IND": "Indianapolis Colts", "JAX": "Jacksonville Jaguars",
             "KC": "Kansas City Chiefs", "LA": "Los Angeles Rams", "LAC": "Los Angeles Chargers",
             "LV": "Las Vegas Raiders", "MIA": "Miami Dolphins", "MIN": "Minnesota Vikings",
             "NE": "New England Patriots", "NO": "New Orleans Saints", "NYG": "New York Giants", "NYJ": "New York Jets",
             "PHI": "Philadelphia Eagles", "PIT": "Pittsburgh Steelers", "SEA": "Seattle Seahawks",
             "SF": "San Francisco 49ers", "TB": "Tampa Bay Buccaneers", "TEN": "Tennessee Titans",
             "WAS": "Washington Commanders"}
NFL_ALIAS = {"lar": "LA", "rams": "LA", "chargers": "LAC", "raiders": "LV", "oakland raiders": "LV", "st louis rams": "LA",
             "san diego chargers": "LAC", "washington": "WAS", "commanders": "WAS", "redskins": "WAS",
             "niners": "SF", "49ers": "SF", "ny giants": "NYG", "ny jets": "NYJ", "jags": "JAX", "bucs": "TB",
             "pats": "NE", "wsh": "WAS", "jac": "JAX", "gnb": "GB", "kan": "KC", "nwe": "NE", "nor": "NO",
             "sfo": "SF", "tam": "TB"}
CFL_ALIAS = {"bc": "BC Lions", "lions": "BC Lions", "calgary": "Calgary Stampeders", "stampeders": "Calgary Stampeders",
             "edmonton": "Edmonton Elks", "elks": "Edmonton Elks", "eskimos": "Edmonton Elks",
             "hamilton": "Hamilton Tiger-Cats", "tiger cats": "Hamilton Tiger-Cats", "ticats": "Hamilton Tiger-Cats",
             "montreal": "Montreal Alouettes", "alouettes": "Montreal Alouettes", "als": "Montreal Alouettes",
             "ottawa": "Ottawa Redblacks", "redblacks": "Ottawa Redblacks", "saskatchewan": "Saskatchewan Roughriders",
             "roughriders": "Saskatchewan Roughriders", "riders": "Saskatchewan Roughriders",
             "toronto": "Toronto Argonauts", "argonauts": "Toronto Argonauts", "argos": "Toronto Argonauts",
             "winnipeg": "Winnipeg Blue Bombers", "blue bombers": "Winnipeg Blue Bombers", "bombers": "Winnipeg Blue Bombers"}

_cache = {}


# ----------------------------------------------------------------------------------------------------------------------
# committed state
# ----------------------------------------------------------------------------------------------------------------------
def _load():
    if _cache:
        return _cache
    _cache["stage1"] = json.load(open(os.path.join(PAR, "stage1.json"), encoding="utf8"))
    _cache["stage2"] = json.load(open(os.path.join(PAR, "stage2.json"), encoding="utf8"))
    _cache["hgb"] = json.load(open(os.path.join(PAR, "stage2_hgb.json"), encoding="utf8"))
    _cache["stage3"] = json.load(open(os.path.join(PAR, "stage3.json"), encoding="utf8"))
    pools = json.load(open(os.path.join(PAR, "pools.json"), encoding="utf8"))
    teams = {}
    with open(os.path.join(PAR, "state.csv"), encoding="utf8") as f:
        for r in csv.DictReader(f):
            t = {k: (float(r[k]) if r[k] not in ("",) else None) for k in
                 ("O", "D", "P", "pO", "pD", "prevS", "n", "games", "season", "last")}
            t.update(div=r["div"], conf=r.get("conf", ""), names=[x for x in r["names"].split("|") if x], key=r["team"])
            teams.setdefault(r["pool"], {})[r["team"]] = t
    _cache["teams"], _cache["pools"] = teams, pools
    return _cache


def _norm(s):
    s = str(s).lower().replace("&", " and ").replace("'", "").replace(".", "").replace("-", " ")
    s = re.sub(r"\buniversity\b|\buniv\b", " ", s)
    s = re.sub(r"\bst\b", "state", s)
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", s)).strip()


def resolve_comp(text):
    t = (text or "").lower()
    for pat, comp in COMP_ALIASES:
        if re.search(pat, t):
            return comp
    return None


def resolve_team(name, pool, teams, ref_day=None):
    """Owner's short or full name -> team key of the pool, or None."""
    q = _norm(name)
    if pool in ("NFL", "NFLPRE"):
        up = name.strip().upper()
        if up in NFL_SHORT:
            return up
        if q in NFL_ALIAS:
            return NFL_ALIAS[q]
        best, score = None, 0.0
        for k, full in NFL_SHORT.items():
            f = _norm(full)
            nick = f.split()[-1]
            s = 1.0 if q == f else (0.9 if q.split()[-1] == nick else difflib.SequenceMatcher(None, q, f).ratio() * 0.8)
            if s > score:
                best, score = k, s
        return best if score >= 0.6 else None
    if pool == "CFL":
        if q in CFL_ALIAS:
            return CFL_ALIAS[q]
        for k, v in CFL_ALIAS.items():
            if q.split() and q.split()[-1] == k.split()[-1] and len(k) > 2:
                return v
        for v in set(CFL_ALIAS.values()):
            if _norm(v) == q:
                return v
        return None
    # NCAA: exact match on any committed name, then the location prefix, then fuzzy
    cands = teams.get(pool, {})
    if ref_day is not None:
        recent = {k: t for k, t in cands.items() if t["last"] is not None and ref_day - t["last"] < 800}
        cands = recent or cands
    exact = [k for k, t in cands.items() if any(_norm(n) == q for n in t["names"])]
    if exact:
        return max(exact, key=lambda k: cands[k]["games"] or 0)
    pref = [k for k, t in cands.items() for n in t["names"] if q.startswith(_norm(n) + " ") and len(_norm(n)) >= 4]
    if pref:
        return max(pref, key=lambda k: max(len(_norm(n)) for n in cands[k]["names"]))
    best, score = None, 0.0
    for k, t in cands.items():
        for n in t["names"]:
            s = difflib.SequenceMatcher(None, q, _norm(n)).ratio()
            if s > score:
                best, score = k, s
    return best if score >= 0.85 else None


# ----------------------------------------------------------------------------------------------------------------------
# replay (research machines only)
# ----------------------------------------------------------------------------------------------------------------------
def _replay(as_day, history):
    import sys
    sys.path.insert(0, HERE)
    import model as M  # noqa: E402
    d = M.load(history)
    d = d[d.day < as_day].reset_index(drop=True)
    _, R = M.rate(d, {k: v for k, v in _load()["stage1"].items() if isinstance(v, dict)}, return_state=True)
    teams = {}
    names, confs = {}, {}
    committed = {k: t["names"] for pool in _load()["teams"].values() for k, t in pool.items()}
    for r in d.itertuples():
        for key, nm, cf in ((r.home, r.home_name, r.conf_home), (r.away, r.away_name, r.conf_away)):
            if isinstance(nm, str):
                names.setdefault(key, set()).add(nm)
            names.setdefault(key, set()).update(committed.get(key, []))
            confs[key] = cf if isinstance(cf, str) else ""
    for (pool, key), t in R.teams.items():
        teams.setdefault(pool, {})[key] = dict(O=t.O, D=t.D, P=t.P, pO=t.pO, pD=t.pD, prevS=t.prevS, n=t.n,
                                               games=t.games, season=t.season, last=t.last, div=t._div,
                                               conf=confs.get(key, ""),
                                               names=sorted(names.get(key, {key})) + [key], key=key)
    pools = {p: dict(mu=v) for p, v in R.mu.items()}
    return teams, pools, len(d)


# ----------------------------------------------------------------------------------------------------------------------
# model pieces (mirrors model.py / experiments.py)
# ----------------------------------------------------------------------------------------------------------------------
def _season_of(pool, day):
    d = EPOCH + dt.timedelta(days=int(day))
    if pool == "CFL":
        return d.year
    return d.year if d.month >= 3 else d.year - 1


def _roll(t, prm, season, day):
    """State of a team for a game in `season` on `day` (programme regression at a new season, drift in season)."""
    t = dict(t)
    if t["season"] is not None and int(t["season"]) != season:
        w = prm["w_prog"]
        pO = t["pO"] + w * (t["O"] - t["pO"])
        pD = t["pD"] + w * (t["D"] - t["pD"])
        t["prevS"] = t["O"] + t["D"]
        t["O"] = pO + prm["rho"] * (t["O"] - pO)
        t["D"] = pD + prm["rho"] * (t["D"] - pD)
        t["pO"], t["pD"] = pO, pD
        t["P"] = min(t["P"] + prm["q_season"], prm["P0"] * 2)
        t["n"] = 0
    elif t["last"] is not None:
        t["P"] = t["P"] + prm["q_day"] * min(day - t["last"], 60)
    return t


def _prior_team(pool, div, teams, prm, day):
    vals = [(t["O"], t["D"]) for t in teams.get(pool, {}).values()
            if t["div"] == div and t["last"] is not None and day - t["last"] < 400]
    if len(vals) >= 5:
        a = np.array(vals)
        O, D = float(a[:, 0].mean()), float(a[:, 1].mean())
    else:
        O = D = 0.0
    return dict(O=O, D=D, P=prm["P0"], pO=O, pD=D, prevS=O + D, n=0, games=0, season=None, last=None, div=div,
                names=[], key=None)


def _t_pmf(support, mu, s, nu, w):
    z = (support - mu) / s
    f = (1 + z * z / nu) ** (-(nu + 1) / 2) * w
    return f / f.sum()


def _pmfs(mu_m, mu_t, fit):
    thm, tht = fit["thm"], fit["tht"]
    sm = min(max(thm[0] + thm[1] * abs(mu_m) / 10, 3.0), 60.0)
    st = min(max(tht[0] + tht[1] * mu_t / 10, 3.0), 60.0)
    wm = np.ones(len(MR))
    am = np.abs(MR)
    wk = np.asarray(fit["wm"])
    wm[am <= 60] = wk[am[am <= 60]]
    return _t_pmf(MR, mu_m, sm, fit["nu_m"], wm), _t_pmf(TR, mu_t, st, fit["nu_t"], np.asarray(fit["wt"]))


def _stage2(feat, s2):
    out = {}
    for tgt in ("m", "t"):
        m = s2[tgt]
        x = np.array([feat.get(n, 0.0) for n in m["names"]])
        z = (x - np.array(m["mean"])) / np.array(m["sd"])
        out[tgt] = float(z @ np.array(m["coef"]) + m["intercept"])
    return out


def _hgb_eval(model, x):
    total = model["base"]
    for t in model["trees"]:
        i = 0
        while not t["leaf"][i]:
            v = x[t["f"][i]]
            if v != v:
                left = bool(t["ml"][i])
            elif t["cat"][i]:
                c = int(v)
                bits = t["bits"][t["bi"][i]]
                left = c >= 0 and (bits[c // 32] >> (c % 32)) & 1 == 1
            else:
                left = v <= t["t"][i]
            i = t["l"][i] if left else t["r"][i]
        total += t["v"][i]
    return total


def _lin_features(F):
    feat = {}
    ci = int(F["comp_i"])
    comp = COMPS[ci]
    for c in COMPS:
        ind = 1.0 if c == comp else 0.0
        for f in ["r_margin", "r_total", "h", "nfl_diff", "nfl_sum", "prog_diff", "prev_diff", "early", "post"]:
            feat[f"{c}:{f}"] = ind * F[f]
        feat[f"{c}:1"] = ind
        feat[f"{c}:home"] = ind * (1 - F["neutral"])
    for f in ["rest_diff", "bye_h", "bye_a", "short_h", "short_a", "conf_game", "Psum"]:
        feat[f] = F[f]
    return feat


def _stage_of(pool, day):
    d = EPOCH + dt.timedelta(days=int(day))
    if pool in ("NFL",) and ((d.month == 1 and d.day >= 9) or d.month == 2):
        return "POST"
    if pool == "NCAA" and ((d.month == 12 and d.day >= 14) or d.month == 1):
        return "POST"
    if pool == "CFL" and d.month >= 11:
        return "POST"
    return "REG"


def game_distribution(comp, home, away, day, neutral, stage=None, conf_game=None, teams=None, pools=None, year_key=None):
    """Margin (home - away) and total pmfs for one game, plus notes."""
    C = _load()
    ld = EPOCH + dt.timedelta(days=int(day))
    local_month, local_dow = ld.month, ld.weekday()
    teams = teams if teams is not None else C["teams"]
    pools = pools if pools is not None else C["pools"]
    notes = []
    pool = {"NFL": "NFL", "NFL Preseason": "NFLPRE", "CFL": "CFL"}.get(comp, "NCAA")
    prm = C["stage1"][pool]
    season = _season_of(pool, day)
    keys = []
    sides = []
    for nm in (home, away):
        k = resolve_team(nm, pool, teams, day)
        t = teams.get(pool, {}).get(k) if k else None
        if t is None:
            div = {"NFL": "NFL", "NFLPRE": "NFL", "CFL": "CFL"}.get(pool, "fcs")
            t = _prior_team(pool, div, teams, prm, day)
            notes.append(f"unknown team '{nm}': competition-level prior ({div} average)")
        keys.append(k)
        sides.append(_roll(t, prm, season, day))
    th, ta = sides
    if stage is None:
        stage = _stage_of(pool, day)
    if conf_game is None:
        ch, ca = th.get("conf") or "", ta.get("conf") or ""
        conf_game = int(pool == "NCAA" and ch != "" and ch == ca and "independent" not in ch.lower())
    if comp == "NCAA":
        comp = "NCAA FBS" if "fbs" in (th["div"], ta["div"]) else ("NCAA FCS" if "fcs" in (th["div"], ta["div"]) else "NCAA D2/D3")
    mu = pools.get(pool, {}).get("mu", {"NFL": 21.5, "NFLPRE": 19.0, "NCAA": 27.0, "CFL": 25.0}[pool])
    h = 0.0 if neutral else prm["h"]
    eh, ea = th["O"] - ta["D"], ta["O"] - th["D"]
    rest_h = min(day - th["last"], 30) if th["last"] is not None else 30
    rest_a = min(day - ta["last"], 30) if ta["last"] is not None else 30
    nfl_diff = nfl_sum = 0.0
    if pool == "NFLPRE":
        p1 = C["stage1"]["NFL"]
        s = []
        for k in keys:
            t = teams.get("NFL", {}).get(k) if k else None
            if t is None:
                s.append(None)
                continue
            if t["season"] is not None and int(t["season"]) == season:
                s.append(t["O"] + t["D"])
            else:  # as model.rate: programme mean plus regressed deviation, read only
                s.append(t["pO"] + t["pD"] + p1["rho"] * (t["O"] + t["D"] - t["pO"] - t["pD"]))
        if None not in s:
            nfl_diff, nfl_sum = s[0] - s[1], s[0] + s[1]
    F = dict(r_margin=eh - ea + h, r_total=2 * mu + eh + ea, eh=eh, ea=ea, Ph=th["P"], Pa=ta["P"], nh=th["n"],
             na=ta["n"], neutral=float(neutral), post=float(stage == "POST"), conf_game=float(conf_game),
             prog_diff=(th["pO"] + th["pD"]) - (ta["pO"] + ta["pD"]), prev_diff=th["prevS"] - ta["prevS"], mu=mu, h=h,
             comp_i=COMPS.index(comp), nfl_diff=nfl_diff, nfl_sum=nfl_sum)
    F["rest_diff"] = rest_h - rest_a
    F["bye_h"], F["bye_a"] = float(rest_h >= 12), float(rest_a >= 12)
    F["short_h"], F["short_a"] = float(rest_h <= 5), float(rest_a <= 5)
    F["early"] = float(min(th["n"], ta["n"]) < 3)
    F["Psum"] = th["P"] + ta["P"]
    F.update(gh=th["games"], ga=ta["games"], rest_h=rest_h, rest_a=rest_a, div_h=DIVS.index(th["div"]) if th["div"] in DIVS else 4,
             div_a=DIVS.index(ta["div"]) if ta["div"] in DIVS else 4, abs_rm=abs(F["r_margin"]),
             month=float(local_month), dow=float(local_dow))
    for i in range(len(COMPS)):
        F[f"comp_{i}"] = float(F["comp_i"] == i)
    yk = year_key or max(C["stage2"], key=int)
    s2 = C["stage2"][yk]
    corr = _stage2(_lin_features(F), s2)
    hg = C["hgb"][yk]
    x = [float(F.get(n, 0.0)) for n in hg["names"]]
    tree_m, tree_t = _hgb_eval(hg["m"], x), _hgb_eval(hg["t"], x)
    # ensemble: mean of the ridge and gradient-boosting corrections to the rating
    mu_m = F["r_margin"] + 0.5 * (corr["m"] + tree_m)
    mu_t = F["r_total"] + 0.5 * (corr["t"] + tree_t)
    fit = C["stage3"][yk][SCALE_GROUP[comp]]
    pm, pt = _pmfs(mu_m, mu_t, fit)
    return pm, pt, dict(comp=comp, mu_m=mu_m, mu_t=mu_t, rating_margin=F["r_margin"], keys=keys, notes=notes)


def contract_prob(c, pm, pt):
    fam = (c.get("family") or "").upper()
    side = (c.get("side") or "").upper()
    line = c.get("line")
    L = float(line) if line not in (None, "") else 0.0
    if fam in ("HANDICAP", "WINNER"):
        if fam == "WINNER":
            L = 0.0
        sgn = 1.0 if side == "HOME" else -1.0
        x = sgn * MR + L
        pw, pp = float(pm[x > 1e-9].sum()), float(pm[np.abs(x) < 1e-9].sum())
    elif fam == "TOTAL":
        if side == "OVER":
            pw = float(pt[TR > L + 1e-9].sum())
        else:
            pw = float(pt[TR < L - 1e-9].sum())
        pp = float(pt[np.abs(TR - L) < 1e-9].sum())
    else:
        return None, None
    return pw, pp


def predict(game: dict, contracts: list, as_of: str | None = None, history: str | None = None) -> list:
    C = _load()
    start = game.get("scheduled_start") or ""
    if start:
        t = dt.datetime.fromisoformat(start)
        # US/Canadian local calendar date of the kickoff (results table dates are North American local dates)
        local = (t.astimezone(dt.timezone.utc) - dt.timedelta(hours=5)).date()
    else:
        local = dt.date.today()
    day = (local - EPOCH).days
    comp = resolve_comp(game.get("competition", "")) or "NCAA"
    notes = []
    teams = pools = None
    year_key = None
    if as_of is not None:
        aday = (dt.date.fromisoformat(as_of[:10]) - EPOCH).days
        if aday <= C["stage1"]["state_day"]:
            hist = history or PRIVATE_HISTORY
            if not os.path.exists(hist):
                raise ValueError("as_of before the committed state date needs the private results table (history=)")
            teams, pools, nrows = _replay(aday, hist)
            notes.append(f"replayed {nrows} results dated before {as_of[:10]}")
            yk = str(int(as_of[:4]))
            year_key = yk if yk in C["stage2"] else min(C["stage2"], key=int)
    pm, pt, info = game_distribution(comp, game.get("home", ""), game.get("away", ""), day,
                                     bool(game.get("neutral")), teams=teams, pools=pools, year_key=year_key)
    notes += info["notes"]
    basis = (f"{info['comp']}: Kalman off/def ratings + ridge/boosted-tree correction; mean home margin {info['mu_m']:+.1f}, "
             f"mean total {info['mu_t']:.1f}; t-distribution with key-number weights (incl. OT)")
    if notes:
        basis += "; " + "; ".join(notes)
    out = []
    for c in contracts:
        row = dict(c)
        pw, pp = contract_prob(c, pm, pt)
        if pw is None:
            row["p"], row["basis"] = None, "family not modelled for American football"
        else:
            row["p"] = pw
            if pp > 1e-12:
                row["p_push"] = pp
            row["basis"] = basis
        out.append(row)
    return out
