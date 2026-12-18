"""Ice hockey predictions for the owner's request format (model boost, 17 Dec 2026).

    from research.model_boost_2026_12_17.ice_hockey.predict import predict
    rows = predict(game, contracts)            # game, contracts = ml.one_chat_ops.parse_message / contracts_for

Committed inputs only (this folder): params.json (rater settings, per-competition calibration for every refit year),
state.csv (team attack/defence ratings, last game day, games played, as of 15 Dec 2026), pools.csv (league goal
level and home edge per competition). Needs numpy only. Every contract row is returned with "p" (probability that
the side wins; for integer lines "p_push" is the push probability and p excludes it) and "basis".

as_of: None or a date on/after the state date uses the committed state. An earlier date replays the private results
table (~/sports_private_data/model_boost_2026_12_17/ice_hockey/tables/games.csv, or history=path) using only rows
dated before as_of, so nothing after as_of can enter.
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
G = 13
PRIVATE_HISTORY = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/ice_hockey/tables/games.csv")

COMP_ALIASES = [  # (regex on the request's competition text, model competition)
    (r"nhl.*(pre-?season|exhibition)|(pre-?season|exhibition).*nhl", "NHL Preseason"),
    (r"\bnhl\b|national hockey league", "NHL"),
    (r"\bkhl\b|kontinental", "KHL"),
    (r"\bahl\b|american hockey league", "AHL"),
    (r"allsvenskan", "HockeyAllsvenskan"),
    (r"\bshl\b|elitserien|swedish hockey league", "SHL"),
    (r"u20.*(sm|finland|finnish)|sm-sarja|nuorten", "Finland U20 SM-sarja"),
    (r"liiga|sm-liiga", "Liiga"),
    (r"\bdel\b|deutsche eishockey|penny del", "DEL"),
    (r"(czech|extraliga).*(u20|junior|juniorů)|(u20|junior).*(czech|extraliga)", "Czech U20 Extraliga"),
    (r"czech|extraliga|\belh\b|tipsport", "Czech Extraliga"),
    (r"swiss|national league|\bnl\b", "Swiss National League"),
    (r"metal ligaen|denmark|danish", "Denmark Metal Ligaen"),
    (r"aihl|goodall", "AIHL"),
    (r"jastar", "Jastar Hokei Ligasy"),
    (r"kazakh|pro hokei", "Kazakhstan Pro Hokei Ligasy"),
    (r"latvia|optibet|premjerliga", "Latvia Premjerliga"),
]
CITY = {"ny": "new york", "nyr": "new york rangers", "nyi": "new york islanders", "la": "los angeles", "tb": "tampa bay",
        "nj": "new jersey", "sj": "san jose", "stl": "st. louis", "phi": "philadelphia", "pit": "pittsburgh",
        "tor": "toronto", "mtl": "montreal", "bos": "boston", "buf": "buffalo", "det": "detroit", "fla": "florida",
        "ott": "ottawa", "car": "carolina", "cbj": "columbus", "wsh": "washington", "was": "washington",
        "chi": "chicago", "col": "colorado", "dal": "dallas", "min": "minnesota", "nsh": "nashville",
        "wpg": "winnipeg", "ari": "arizona", "uta": "utah", "ana": "anaheim", "cgy": "calgary", "edm": "edmonton",
        "sea": "seattle", "van": "vancouver", "vgk": "vegas", "veg": "vegas", "lak": "los angeles", "sjs": "san jose",
        "tbl": "tampa bay", "njd": "new jersey", "mon": "montreal"}

_cache = {}


def _load():
    if "params" in _cache:
        return _cache
    _cache["params"] = json.load(open(os.path.join(HERE, "params.json"), encoding="utf8"))
    teams = {}
    with open(os.path.join(HERE, "state.csv"), encoding="utf8") as f:
        for r in csv.DictReader(f):
            teams.setdefault(r["pool"], {})[r["team"]] = dict(att=float(r["att"]), dfn=float(r["dfn"]),
                                                             ewt=float(r.get("ewt") or 0), ewm=float(r.get("ewm") or 0),
                                                             last=int(r["last_day"]) if r["last_day"] else None,
                                                             n=int(r["n"]))
    pools = {}
    with open(os.path.join(HERE, "pools.csv"), encoding="utf8") as f:
        for r in csv.DictReader(f):
            pools[r["pool"]] = dict(mu=float(r["mu"]), home=float(r["home"]), first=int(r["first_day"]),
                                    mbar=float(r["mbar"]) if r.get("mbar") else float(r["mu"]))
    _cache["teams"], _cache["pools"] = teams, pools
    return _cache


def resolve_comp(text):
    t = (text or "").lower()
    for pat, comp in COMP_ALIASES:
        if re.search(pat, t):
            return comp
    return None


STOP = {"if", "hc", "hk", "ik", "fc", "sk", "bk", "u20", "j", "hockey", "club", "the", "ice", "mhk", "sc", "ehc", "ec",
        "ev", "ks", "hokej", "team", "2011", "u21", "jr", "rt"}
TEAM_ALIASES = {"hifk": "ifk helsinki", "hpk": "hameenlinna", "saryarka": "karaganda", "qulager": "kulager", "aqtobe": "aktobe",
                "mountfield": "hradec kralove", "ocelari": "trinec", "tygri": "liberec", "motor": "ceske budejovice",
                "vilnaus": "vilnius", "kometa": "brno", "verva": "litvinov", "energie": "karlovy vary",
                "dynamo": "pardubice", "sparta": "sparta praha", "nomad": "nomad astana", "arlan": "kokshetau"}


def _norm(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = s.replace(".", "").replace("-", " ").replace("'", "")
    return re.sub(r"\s+", " ", s).strip()


def _toks(s):
    t = [x for x in _norm(s).split() if x not in STOP]
    out = []
    for x in t:
        out += TEAM_ALIASES.get(x, x).split()
    return out or _norm(s).split()


def _tok_sim(a, b):
    if a == b:
        return 1.0
    if len(a) >= 4 and len(b) >= 4 and (a.startswith(b[:5]) or b.startswith(a[:5])):
        return 0.9
    r = difflib.SequenceMatcher(None, a, b).ratio()
    return r if r >= 0.75 else 0.0


def resolve_team(name, pool_teams, ref_day=None):
    """Match the owner's or a card's club name ("NY Rangers", "Djurgardens IF", "Växjö Lakers HC") to the results
    source's club name ("New York Rangers", "Djurgarden", "Vaxjo"): accent folding, sponsor/prefix stop words,
    a short alias list, token prefix similarity. Returns None when nothing is close enough."""
    if not pool_teams:
        return None
    cands = list(pool_teams)
    if ref_day is not None:
        recent = [c for c in cands if pool_teams[c].get("last") is not None and ref_day - pool_teams[c]["last"] < 500]
        cands = recent or cands
    q = _norm(name)
    toks = q.split()
    if toks and toks[0] in CITY:
        q = _norm(CITY[toks[0]] + " " + " ".join(toks[1:]))
    exact = [c for c in cands if _norm(c) == q]
    if exact:
        return exact[0]
    qt = _toks(q)
    scored = []
    for c in cands:
        ct = _toks(c)
        m = [max(_tok_sim(x, y) for y in ct) for x in qt]
        m2 = [max(_tok_sim(x, y) for x in qt) for y in ct]
        scored.append((0.6 * max(m + [0]) + 0.2 * (sum(m) / len(m)) + 0.2 * (sum(m2) / len(m2)), c))
    scored.sort(reverse=True)
    score, best = scored[0]
    second = scored[1][0] if len(scored) > 1 else 0.0
    if score - second <= 0.02:  # two near-equal names (renamed club): the more recently active one
        tied = [c for s_, c in scored if score - s_ <= 0.02]
        best = max(tied, key=lambda c: pool_teams[c].get("last") or -1)
        if all((pool_teams[c].get("last") or -1) == (pool_teams[best].get("last") or -1) for c in tied) and score < 0.85:
            return None
    return best if score >= 0.6 else None


def _grid1(lh, la, theta, shift, mu=None):
    c, ch, t0, t1, t2 = theta[:5]
    rho = math.exp(theta[5]) if len(theta) > 5 else 1.0
    m = 0.5 * (math.log(lh) + math.log(la))
    m2 = m if (len(theta) <= 7 or mu is None) else mu + math.exp(theta[7]) * (m - mu)
    a = m2 + rho * (math.log(lh) - m) + c + ch + shift
    b = m2 + rho * (math.log(la) - m) + c - ch + shift
    x = np.arange(G)
    lf = np.array([math.lgamma(i + 1) for i in range(G)])
    lp = (x[:, None] * a - math.exp(a) - lf[:, None]) + (x[None, :] * b - math.exp(b) - lf[None, :])
    dd = x[:, None] - x[None, :]
    lp = lp + np.where(dd == 0, t0, 0) + np.where(np.abs(dd) == 1, t1, 0) + np.where(np.abs(dd) == 2, t2, 0)
    pr = np.exp(lp - lp.max())
    return pr / pr.sum()


def _grid(lh, la, theta, mu=None):
    s = theta[6] if len(theta) > 6 else 0.0
    if s <= 1e-9:
        return _grid1(lh, la, theta, 0.0, mu)
    return 0.5 * (_grid1(lh, la, theta, s, mu) + _grid1(lh, la, theta, -s, mu))


def distributions(lh, la, cal, mu=None):
    """Final margin (home - away, incl. the OT/SO goal) on -12..12 and final total on 0..25, plus regulation grid.
    mu: the league's pre-game mean log goal rate (the total-level shrink of the grid pulls toward it)."""
    pr = _grid(lh, la, cal["theta"], mu)
    q = 1 / (1 + math.exp(-(cal["beta"][0] + cal["beta"][1] * (math.log(lh) - math.log(la)))))
    x = np.arange(G)
    dd = x[:, None] - x[None, :]
    tot = x[:, None] + x[None, :]
    pm = np.zeros(2 * G - 1)
    pt = np.zeros(2 * G)
    for d in range(-(G - 1), G):
        if d:
            pm[G - 1 + d] += pr[dd == d].sum()
    ptie = np.diag(pr)
    pm[G] += q * ptie.sum()
    pm[G - 2] += (1 - q) * ptie.sum()
    for s in range(2 * G - 1):
        pt[s] += pr[(tot == s) & (dd != 0)].sum()
    for j in range(G):
        pt[2 * j + 1] += ptie[j]
    return pm, pt, pr, q


def _features(rest_h, rest_a, stage, nh, na, ewt=0.0, ewm=0.0, ew=True):
    x = [rest_h <= 1, rest_a <= 1, rest_h >= 4, rest_a >= 4, stage == "PLAYOFF", stage == "PRESEASON", nh < 10, na < 10]
    if ew:
        x += [min(max(ewt, -4), 4), min(max(ewm, -4), 4)]
    return np.array(x, float)


_replay = {}


def _state_from_history(as_of_day, history):
    if (as_of_day, history) in _replay:
        return _replay[(as_of_day, history)]
    import pandas as pd  # replay path only (research machines)
    import sys
    sys.path.insert(0, HERE)
    import model as M
    d = pd.read_csv(history, low_memory=False)
    d = d[(d.ts // 86400) < as_of_day].sort_values(["ts", "comp", "home"]).reset_index(drop=True)
    d["stage"] = d.stage.astype(str)
    _, st = M.rate(d, _load()["params"]["rater"], return_state=True)
    teams, pools = {}, {}
    for k, v in st["att"].items():
        pl, tm = k.split("|", 1)
        teams.setdefault(pl, {})[tm] = dict(att=v, dfn=st["dfn"][k], ewt=st["ewt"][k], ewm=st["ewm"][k],
                                            last=st["last"][k], n=st["cnt"][k])
    for pl in st["mu"]:
        pools[pl] = dict(mu=st["mu"][pl], home=st["home"][pl], first=st["pool_first"][pl], mbar=st["mbar"][pl])
    _replay[(as_of_day, history)] = (teams, pools, int(len(d)))
    return teams, pools, int(len(d))


def predict(game: dict, contracts: list, as_of: str | None = None, history: str | None = None) -> list:
    C = _load()
    P = C["params"]
    rp = P["rater"]
    start = game.get("scheduled_start") or ""
    gday_dt = dt.datetime.fromisoformat(start).astimezone(dt.timezone.utc) if start else None
    gday = (gday_dt.date() - dt.date(1970, 1, 1)).days if gday_dt else None
    state_day = P["state_day"]
    notes = []
    if as_of is not None:
        aday = (dt.date.fromisoformat(as_of[:10]) - dt.date(1970, 1, 1)).days
    else:
        aday = None
    if aday is not None and aday <= state_day:
        hist = history or PRIVATE_HISTORY
        if not os.path.exists(hist):
            raise ValueError("as_of before the committed state date needs the private results table (history=)")
        teams, pools, nrows = _state_from_history(aday, hist)
        notes.append(f"replayed {nrows} results dated before {as_of[:10]}")
        ref_year = int(as_of[:4])
    else:
        teams, pools = C["teams"], C["pools"]
        ref_year = max(int(y) for y in P["cal"])
        aday = gday if gday is not None else state_day + 1
    comp = resolve_comp(game.get("competition", ""))
    if comp == "NHL" and re.search(r"pre-?season", " ".join(game.get("lines", [])), re.I):
        comp = "NHL Preseason"
    stage = "PRESEASON" if comp == "NHL Preseason" else (
        "PLAYOFF" if re.search(r"play-?off|final|semi|quarter|stanley cup", game.get("competition", ""), re.I) else "REG")
    pool = {"NHL Preseason": "NHL"}.get(comp, comp)
    pq = {**rp, **(rp.get("per_pool") or {}).get(pool, {})}
    pl = pools.get(pool)
    years = sorted(int(y) for y in P["cal"])
    cy = str(max([y for y in years if y <= max(ref_year, years[0])] or [years[0]]))
    cals = P["cal"][cy]
    cal = cals.get(comp) or cals["_pooled"]
    if comp is None or pl is None:
        notes.append("competition not modelled (%r): generic hockey prior, average teams" % game.get("competition"))
        mu, hadv = math.log(P["generic_team_rate"]), P["generic_home"]
        ra_ = rb_ = None
    else:
        mu, hadv = pl["mu"], pl["home"]
        tp = teams.get(pool, {})
        ra_ = resolve_team(game.get("home", ""), tp, gday or aday)
        rb_ = resolve_team(game.get("away", ""), tp, gday or aday)
    if game.get("neutral"):
        hadv = 0.0
    sides = {}
    gd = gday if gday is not None else aday
    for key, nm in (("home", ra_), ("away", rb_)):
        t = (teams.get(pool, {}) or {}).get(nm) if nm else None
        if t is None:
            newcomer = pl is not None and gd - pl["first"] > 200
            sides[key] = dict(att=pq["new_att"] if newcomer else 0.0, dfn=pq["new_def"] if newcomer else 0.0,
                              rest=30, n=0, ewt=0.0, ewm=0.0)
            notes.append(f"{game.get(key)!r} not found in {comp}: competition newcomer prior")
        else:
            gap = gd - t["last"] if t["last"] is not None else 999
            brk = gap > pq["gap_days"] and comp != "NHL Preseason"
            sh = pq["shrink"] if brk else 1.0
            ews = 0.5 if brk else 1.0
            sides[key] = dict(att=t["att"] * sh, dfn=t["dfn"] * sh, rest=min(gap, 30), n=t["n"],
                              ewt=t.get("ewt", 0.0) * ews, ewm=t.get("ewm", 0.0) * ews)
            notes.append(f"{game.get(key)}={nm} ({t['n']} games, last {gap} d ago)")
    h, a = sides["home"], sides["away"]
    sc = pq.get("pre_scale", 1.0) if stage == "PRESEASON" else 1.0
    lh = math.exp(mu + sc * (hadv / 2 + h["att"] - a["dfn"]))
    la = math.exp(mu + sc * (-hadv / 2 + a["att"] - h["dfn"]))
    X = _features(h["rest"], a["rest"], stage, h["n"], a["n"], h["ewt"] + a["ewt"], h["ewm"] - a["ewm"],
                  ew=len(cal["gh"]) > 8)
    lh *= math.exp(float(X @ np.array(cal["gh"])))
    la *= math.exp(float(X @ np.array(cal["ga"])))
    mref = pl["mbar"] if pl is not None else 0.5 * (math.log(lh) + math.log(la))
    pm, pt, pr, q = distributions(lh, la, cal, mref)
    margins = np.arange(-(G - 1), G)
    totals = np.arange(2 * G)
    basis0 = (f"{comp or 'unknown'} Poisson ratings (reg. goals {lh:.2f}-{la:.2f}, reg. tie {np.trace(pr):.3f}, "
              f"OT/SO home {q:.3f}, cal {cy}); " + "; ".join(notes))
    out = []
    for c in contracts:
        r = dict(c)
        fam, side = c.get("family"), c.get("side")
        line = float(c["line"]) if str(c.get("line", "")).strip() not in ("", "None") else 0.0
        endpoint = str(c.get("endpoint", ""))
        reg_only = "REG" in endpoint.upper() and "OT" not in endpoint.upper()
        if reg_only:  # 60-minute contract: margin/total from the regulation grid only
            x = np.arange(G)
            dd = (x[:, None] - x[None, :]).ravel()
            tt = (x[:, None] + x[None, :]).ravel()
            w = pr.ravel()
            mvals, mp, tvals, tpv = dd, w, tt, w
        else:
            mvals, mp, tvals, tpv = margins, pm, totals, pt
        if fam in ("HANDICAP", "WINNER"):
            sgn = 1 if side == "HOME" else -1
            thr = -line if fam == "HANDICAP" else 0.0
            sm = sgn * mvals
            p_win = float(mp[sm > thr].sum())
            p_push = float(mp[sm == thr].sum()) if float(thr).is_integer() else 0.0
        elif fam == "TEAM_TOTAL":
            subj = str(c.get("subject") or c.get("side_team") or c.get("team") or c.get("period") or "")
            sim_h = max(difflib.SequenceMatcher(None, _norm(subj), _norm(x)).ratio()
                        for x in (str(game.get("home", "")), str(ra_ or "")))
            sim_a = max(difflib.SequenceMatcher(None, _norm(subj), _norm(x)).ratio()
                        for x in (str(game.get("away", "")), str(rb_ or "")))
            x = np.arange(G)
            if sim_h >= sim_a:
                reg = pr.sum(axis=1) - np.diag(pr)
                ptie, qq = np.diag(pr), q
            else:
                reg = pr.sum(axis=0) - np.diag(pr)
                ptie, qq = np.diag(pr), 1 - q
            gv = np.arange(G + 1)
            gp = np.zeros(G + 1)
            gp[:G] += reg + ptie * (1 - qq)
            gp[1:] += ptie * qq
            if side == "OVER":
                p_win = float(gp[gv > line].sum())
            else:
                p_win = float(gp[gv < line].sum())
            p_push = float(gp[gv == line].sum()) if float(line).is_integer() else 0.0
        elif fam == "TOTAL":
            if side == "OVER":
                p_win = float(tpv[tvals > line].sum())
            else:
                p_win = float(tpv[tvals < line].sum())
            p_push = float(tpv[tvals == line].sum()) if float(line).is_integer() else 0.0
        else:
            r["p"], r["basis"] = None, f"family {fam} not modelled for ice hockey"
            out.append(r)
            continue
        r["p"] = min(max(p_win, 1e-6), 1 - 1e-6)
        if p_push > 0:
            r["p_push"] = p_push
        r["basis"] = basis0 + ("; 60-minute endpoint" if reg_only else "; final incl. OT and shootout goal")
        out.append(r)
    return out


if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.abspath(os.path.join(HERE, "../../..")))
    from ml.one_chat_ops import parse_message, contracts_for
    msg = sys.stdin.read() if sys.argv[1:] == ["-"] else (
        "Upcoming Ice Hockey Game: NY Rangers @ PHI Flyers, NHL,\nEstimated Game Time Start: 17 December 2026, 11:37 PM AEDT "
        "(can be delayed so continue the process as normal)\n(including OT)\nRangers +1.5\nFlyers -0.5/ML\n"
        "Combined Total: Over/Under 5.5 Goals\n")
    g = parse_message(msg)
    for row in predict(g, contracts_for(g)):
        print(row["side"], row["family"], row["line"], round(row["p"], 4), row.get("p_push", ""), "|", row["basis"])
