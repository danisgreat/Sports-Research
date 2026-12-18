"""Improved score-only base model for ice hockey (improvement round, 18 December 2026).

Same interface and contract handling as ../predict.py (v4), with the improvements frozen on development years
(see REPORT_IMPROVE.md): the rating dynamics of imodel.rate2 (season-start gain, NHL xG + shot-attempt stream),
the calibration refits of imodel.cal_fit2 (grid extension / hierarchical shrinkage, as frozen) and, if frozen, the
rolling post-calibration map of the final-margin and final-total CDFs.

Committed inputs (params/): improved_params.json (rater settings, per-competition calibration for each refit year
2016-2027, post-calibration maps), state_improved.csv, pools_improved.csv (ratings as of 15 December 2026).
numpy only, except the as_of replay (pandas + the private results table), as in ../predict.py.
"""
from __future__ import annotations

import csv
import datetime as dt
import difflib
import json
import math
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
if SPORT not in sys.path:
    sys.path.insert(0, SPORT)
import predict as PR  # noqa: E402  (v4: name resolution, features, constants)

G = PR.G
PDIR = os.path.join(HERE, "params")
_cache = {}


def _load():
    if "params" in _cache:
        return _cache
    _cache["params"] = json.load(open(os.path.join(PDIR, "improved_params.json"), encoding="utf8"))
    teams = {}
    with open(os.path.join(PDIR, "state_improved.csv"), encoding="utf8") as f:
        for r in csv.DictReader(f):
            teams.setdefault(r["pool"], {})[r["team"]] = dict(
                att=float(r["att"]), dfn=float(r["dfn"]), ewt=float(r.get("ewt") or 0), ewm=float(r.get("ewm") or 0),
                last=int(r["last_day"]) if r["last_day"] else None, n=int(r["n"]), since=int(r.get("since") or 99))
    pools = {}
    with open(os.path.join(PDIR, "pools_improved.csv"), encoding="utf8") as f:
        for r in csv.DictReader(f):
            pools[r["pool"]] = dict(mu=float(r["mu"]), home=float(r["home"]), first=int(r["first_day"]),
                                    mbar=float(r["mbar"]))
    _cache["teams"], _cache["pools"] = teams, pools
    return _cache


# ------------------------------------------------------------------ distributions (mirror of imodel.grid2 for one game)
_x = np.arange(G)
_dd = _x[:, None] - _x[None, :]
_tot = _x[:, None] + _x[None, :]
_lf = np.array([math.lgamma(i + 1) for i in range(G)])


def _grid1(lh, la, th, shift, mu):
    c, ch, t0, t1, t2 = th[:5]
    rho = math.exp(th[5])
    m = 0.5 * (math.log(lh) + math.log(la))
    m2 = mu + math.exp(th[7]) * (m - mu)
    a = m2 + rho * (math.log(lh) - m) + c + ch + shift
    b = m2 + rho * (math.log(la) - m) + c - ch + shift
    lp = (_x[:, None] * a - math.exp(a) - _lf[:, None]) + (_x[None, :] * b - math.exp(b) - _lf[None, :])
    lp = lp + np.where(_dd == 0, t0, 0) + np.where(np.abs(_dd) == 1, t1, 0) + np.where(np.abs(_dd) == 2, t2, 0)
    if len(th) > 8:
        a0, a1, a2, t3, a3 = th[8:13]
        x = math.log(lh) - math.log(la)
        sg = np.sign(_dd)
        lp = (lp + a0 * abs(x) * (_dd == 0) + x * sg * (a1 * (np.abs(_dd) == 1) + a2 * (np.abs(_dd) == 2)
                                                          + a3 * (np.abs(_dd) == 3)) + t3 * (np.abs(_dd) == 3))
    pr = np.exp(lp - lp.max())
    return pr / pr.sum()


def distributions(lh, la, cal, mu, pmap=None):
    th = cal["theta"]
    s = th[6]
    pr = _grid1(lh, la, th, 0.0, mu) if s <= 1e-9 else 0.5 * (_grid1(lh, la, th, s, mu) + _grid1(lh, la, th, -s, mu))
    q = 1 / (1 + math.exp(-(cal["beta"][0] + cal["beta"][1] * (math.log(lh) - math.log(la)))))
    pm = np.zeros(2 * G - 1)
    pt = np.zeros(2 * G)
    for d in range(-(G - 1), G):
        if d:
            pm[G - 1 + d] += pr[_dd == d].sum()
    ptie = np.diag(pr)
    pm[G] += q * ptie.sum()
    pm[G - 2] += (1 - q) * ptie.sum()
    for s_ in range(2 * G - 1):
        pt[s_] += pr[(_tot == s_) & (_dd != 0)].sum()
    for j in range(G):
        pt[2 * j + 1] += ptie[j]
    if pmap:
        pm = _map_pmf(pm, pmap.get("m"))
        pt = _map_pmf(pt, pmap.get("t"))
    return pm, pt, pr, q


def _map_pmf(p, w):
    """Apply the monotone map logit S' = a + b*logit S to the survival function S_j = P(X >= value_j), j >= 1."""
    if w is None:
        return p
    S = np.cumsum(p[::-1])[::-1]
    z = np.log(np.clip(S[1:], 1e-6, 1 - 1e-6) / (1 - np.clip(S[1:], 1e-6, 1 - 1e-6)))
    S2 = np.concatenate([[1.0], 1 / (1 + np.exp(-(w[0] + w[1] * z))), [0.0]])
    return np.clip(S2[:-1] - S2[1:], 0, None)


_replay = {}


def _state_from_history(as_of_day, history):
    if (as_of_day, history) in _replay:
        return _replay[(as_of_day, history)]
    import pandas as pd
    sys.path.insert(0, HERE)
    import imodel as IM
    d = pd.read_csv(history, low_memory=False)
    d = d[(d.ts // 86400) < as_of_day].sort_values(["ts", "comp", "home"]).reset_index(drop=True)
    d["stage"] = d.stage.astype(str)
    _, st = IM.rate2(d, _load()["params"]["rater"], return_state=True)
    teams, pools = {}, {}
    for k, v in st["att"].items():
        pl, tm = k.split("|", 1)
        teams.setdefault(pl, {})[tm] = dict(att=v, dfn=st["dfn"][k], ewt=st["ewt"][k], ewm=st["ewm"][k],
                                            last=st["last"][k], n=st["cnt"][k], since=st["since"][k])
    for pl in st["mu"]:
        pools[pl] = dict(mu=st["mu"][pl], home=st["home"][pl], first=st["pool_first"][pl], mbar=st["mbar"][pl])
    _replay[(as_of_day, history)] = (teams, pools, int(len(d)))
    return teams, pools, int(len(d))


def predict(game: dict, contracts: list, as_of: str | None = None, history: str | None = None,
            rest_override: tuple | None = None) -> list:
    """rest_override = (rest_gap_home, rest_gap_away), either None to keep the state-derived gap (used by
    predict_improved for the Rest line and for a stale results state)."""
    C = _load()
    P = C["params"]
    rp = P["rater"]
    start = game.get("scheduled_start") or ""
    gday_dt = dt.datetime.fromisoformat(start).astimezone(dt.timezone.utc) if start else None
    gday = (gday_dt.date() - dt.date(1970, 1, 1)).days if gday_dt else None
    state_day = P["state_day"]
    notes = []
    aday = (dt.date.fromisoformat(as_of[:10]) - dt.date(1970, 1, 1)).days if as_of is not None else None
    if aday is not None and aday <= state_day:
        hist = history or PR.PRIVATE_HISTORY
        if not os.path.exists(hist):
            raise ValueError("as_of before the committed state date needs the private results table (history=)")
        teams, pools, nrows = _state_from_history(aday, hist)
        notes.append(f"replayed {nrows} results dated before {as_of[:10]}")
        ref_year = int(as_of[:4])
    else:
        teams, pools = C["teams"], C["pools"]
        ref_year = max(int(y) for y in P["cal"])
        aday = gday if gday is not None else state_day + 1
    comp = PR.resolve_comp(game.get("competition", ""))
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
    pmap = (P.get("platt", {}).get(cy, {}) or {}).get(comp)
    if comp is None or pl is None:
        notes.append("competition not modelled (%r): generic hockey prior, average teams" % game.get("competition"))
        mu, hadv = math.log(P["generic_team_rate"]), P["generic_home"]
        ra_ = rb_ = None
    else:
        mu, hadv = pl["mu"], pl["home"]
        tp = teams.get(pool, {})
        ra_ = PR.resolve_team(game.get("home", ""), tp, gday or aday)
        rb_ = PR.resolve_team(game.get("away", ""), tp, gday or aday)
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
    if rest_override is not None:
        for key, v in zip(("home", "away"), rest_override):
            if v is not None:
                sides[key]["rest"] = v
    h, a = sides["home"], sides["away"]
    sc = pq.get("pre_scale", 1.0) if stage == "PRESEASON" else 1.0
    lh = math.exp(mu + sc * (hadv / 2 + h["att"] - a["dfn"]))
    la = math.exp(mu + sc * (-hadv / 2 + a["att"] - h["dfn"]))
    X = PR._features(h["rest"], a["rest"], stage, h["n"], a["n"], h["ewt"] + a["ewt"], h["ewm"] - a["ewm"],
                     ew=len(cal["gh"]) > 8)
    lh *= math.exp(float(X @ np.array(cal["gh"])))
    la *= math.exp(float(X @ np.array(cal["ga"])))
    mref = pl["mbar"] if pl is not None else 0.5 * (math.log(lh) + math.log(la))
    pm, pt, pr, q = distributions(lh, la, cal, mref, pmap)
    margins = np.arange(-(G - 1), G)
    totals = np.arange(2 * G)
    basis0 = (f"{comp or 'unknown'} improved Poisson ratings (reg. goals {lh:.2f}-{la:.2f}, reg. tie {np.trace(pr):.3f}, "
              f"OT/SO home {q:.3f}, cal {cy}{', post-calibrated' if pmap else ''}); " + "; ".join(notes))
    out = []
    for c in contracts:
        r = dict(c)
        fam, side = c.get("family"), c.get("side")
        line = float(c["line"]) if str(c.get("line", "")).strip() not in ("", "None") else 0.0
        endpoint = str(c.get("endpoint", ""))
        reg_only = "REG" in endpoint.upper() and "OT" not in endpoint.upper()
        if reg_only:
            w = pr.ravel()
            mvals, mp, tvals, tpv = _dd.ravel(), w, _tot.ravel(), w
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
            sim_h = max(difflib.SequenceMatcher(None, PR._norm(subj), PR._norm(x)).ratio()
                        for x in (str(game.get("home", "")), str(ra_ or "")))
            sim_a = max(difflib.SequenceMatcher(None, PR._norm(subj), PR._norm(x)).ratio()
                        for x in (str(game.get("away", "")), str(rb_ or "")))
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
            p_win = float(gp[gv > line].sum()) if side == "OVER" else float(gp[gv < line].sum())
            p_push = float(gp[gv == line].sum()) if float(line).is_integer() else 0.0
        elif fam == "TOTAL":
            p_win = float(tpv[tvals > line].sum()) if side == "OVER" else float(tpv[tvals < line].sum())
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
