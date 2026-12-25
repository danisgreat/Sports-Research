"""American football predictions, version 2 (edge round, 18 Dec 2026). Same signature as ../predict.py.

    from research.model_boost_2026_12_17.american_football.edge.predict_v2 import predict
    rows = predict(game, contracts, as_of=None)

v2 = the committed v1 model (../predict.py, ../params) plus, for the NFL only, a stage-4 ridge adjustment of the mean
margin and total built from information that is known at kick-off (when the closing line is set):
  - starting quarterbacks: optional game keys "home_qb" / "away_qb" (player names). Without them each team is assumed
    to start its most recent starter (as of 15 Dec 2026). A name not in the committed table counts as a new starter.
  - kick-off weather: optional "wind_mph", "temp_f" and "roof" ("dome", "closed", "open", "outdoors").
    Without them the home stadium's usual roof and its average weather for the month (2012-2026) are used.
  - travel: distance and time-zone shift of the away team to the home team's stadium (neutral sites are not located;
    the home stadium is used).
College, preseason and CFL games are returned exactly as v1 (the college travel term changed development-year MAE by
less than 0.001 point, so it is left out; preseason and CFL had no new information features).
Committed inputs: ../params (v1) and params_v2/stage4.json, params_v2/nfl_state.json.

as_of earlier than the state date: the v1 replay is used and only the travel and weather parts of the adjustment are
applied (with the coefficients fitted before 1 January of that year); the QB table is as of 15 Dec 2026 and would leak,
so QB effects are switched off and the basis says so.
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import math
import os
import re

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("af_predict_v1", os.path.join(os.path.dirname(HERE), "predict.py"))
V1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(V1)
_P = {}


def _load():
    if not _P:
        _P["s4"] = json.load(open(os.path.join(HERE, "params_v2", "stage4.json")))
        _P["st"] = json.load(open(os.path.join(HERE, "params_v2", "nfl_state.json")))
    return _P


def _norm(s):
    return re.sub(r"[^a-z]", "", str(s).lower())


def _hav(lat1, lon1, lat2, lon2):
    r = math.pi / 180
    a = math.sin((lat2 - lat1) * r / 2) ** 2 + math.cos(lat1 * r) * math.cos(lat2 * r) * math.sin((lon2 - lon1) * r / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(min(max(a, 0.0), 1.0)))


def _qb_lookup(name, qbs):
    n = _norm(name)
    hits = [q for q, v in qbs.items() if _norm(v["name"]) == n]
    if not hits:  # "J.Allen" style names in nflverse: match surname + first initial
        parts = str(name).replace(".", " ").split()
        if len(parts) >= 2:
            hits = [q for q, v in qbs.items() if _norm(v["name"]).endswith(_norm(parts[-1]))
                    and _norm(v["name"])[:1] == _norm(parts[0])[:1]]
    return max(hits, key=lambda q: qbs[q]["last"]) if hits else None


def nfl_adjustment(game, home_key, away_key, day, year_key, use_qb=True):
    P = _load()
    st = P["st"]
    coefs = P["s4"]["coefs"].get(str(year_key)) or P["s4"]["coefs"][max(P["s4"]["coefs"], key=int)]
    qbs, teams = st["qbs"], st["teams"]
    th, ta = teams.get(home_key), teams.get(away_key)
    notes = []
    feats = {}
    if th is None or ta is None:
        return 0.0, 0.0, ["v2: team not in the NFL state table, no adjustment"]

    def val(q):
        return qbs[q]["value"] if q in qbs else 0.0

    qbf = {}
    for side, t, key in (("h", th, "home_qb"), ("a", ta, "away_qb")):
        base = float(np.mean([val(q) for q in t["recent"] if q])) if any(t["recent"]) else 0.0
        q = t["last"]
        change = new = 0.0
        if game.get(key):
            qq = _qb_lookup(game[key], qbs)
            if qq is None:
                notes.append(f"v2: QB '{game[key]}' not in the table: treated as a new starter")
                change, new, dlt = 1.0, 1.0, 0.0 - base
                qbf[side] = (change, new, dlt)
                continue
            change = float(qq != t["last"])
            q = qq
        new = float(qbs.get(q, {}).get("starts", 0) < 3)
        qbf[side] = (change, new, val(q) - base)
    if not use_qb:
        qbf = {"h": (0.0, 0.0, 0.0), "a": (0.0, 0.0, 0.0)}
        notes.append("v2: QB effects off (as_of before the state date)")
    elif not (game.get("home_qb") or game.get("away_qb")):
        notes.append("v2: no QBs given, each team's most recent starter assumed")
    S = st["stadium"]
    lat, lon = S[th["stadium"]]
    km_a = _hav(ta["lat"], ta["lon"], lat, lon) / 1000.0
    tz_a = abs((lon - ta["lon"]) / 15.0)
    start = game.get("scheduled_start") or ""
    hh_et = 13
    if start:
        t0 = dt.datetime.fromisoformat(start).astimezone(dt.timezone.utc) - dt.timedelta(hours=5)
        hh_et = t0.hour
    w2e = float(ta["lon"] < -110 and lon > -95 and hh_et <= 13)
    feats["m"] = dict(trv_a=km_a, tz_a=tz_a, w2e=w2e, intl=0.0, qd=qbf["h"][2] - qbf["a"][2], qn=qbf["h"][1] - qbf["a"][1],
                      qch=qbf["h"][0], qca=qbf["a"][0])
    roof = (game.get("roof") or th["roof"] or "outdoors").lower()
    indoor = float(roof in ("dome", "closed"))
    month = (V1.EPOCH + dt.timedelta(days=int(day))).month
    if indoor:
        wind = cold = 0.0
    elif game.get("wind_mph") is not None or game.get("temp_f") is not None:
        wind = min(max(float(game.get("wind_mph") or 0.0) - 8.0, 0.0), 20.0)
        cold = max(45.0 - float(game.get("temp_f") if game.get("temp_f") is not None else 60.0), 0.0) / 10.0
    else:
        c = st["climate"].get(f"{th['stadium']}|{month}")
        wind, cold = (c["wind"], c["cold"]) if c else (0.0, 0.0)
        notes.append("v2: no weather given, stadium-month average used")
    feats["t"] = dict(qs=qbf["h"][2] + qbf["a"][2], qns=qbf["h"][1] + qbf["a"][1], wind=wind, cold=cold,
                      indoor=indoor, outdoor=1.0 - indoor)
    adj = {}
    for k in ("m", "t"):
        cf = coefs.get(k, {})
        adj[k] = float(sum(cf.get(n, 0.0) * v for n, v in feats[k].items()))
    return adj["m"], adj["t"], notes


def predict(game: dict, contracts: list, as_of: str | None = None, history: str | None = None) -> list:
    C = V1._load()
    start = game.get("scheduled_start") or ""
    local = ((dt.datetime.fromisoformat(start).astimezone(dt.timezone.utc) - dt.timedelta(hours=5)).date()
             if start else dt.date.today())
    day = (local - V1.EPOCH).days
    comp = V1.resolve_comp(game.get("competition", "")) or "NCAA"
    notes, teams, pools, year_key, use_qb = [], None, None, None, True
    if as_of is not None:
        aday = (dt.date.fromisoformat(as_of[:10]) - V1.EPOCH).days
        if aday <= C["stage1"]["state_day"]:
            hist = history or V1.PRIVATE_HISTORY
            if not os.path.exists(hist):
                raise ValueError("as_of before the committed state date needs the private results table (history=)")
            teams, pools, nrows = V1._replay(aday, hist)
            notes.append(f"replayed {nrows} results dated before {as_of[:10]}")
            yk = str(int(as_of[:4]))
            year_key = yk if yk in C["stage2"] else min(C["stage2"], key=int)
            use_qb = False
    pm, pt, info = V1.game_distribution(comp, game.get("home", ""), game.get("away", ""), day, bool(game.get("neutral")),
                                        teams=teams, pools=pools, year_key=year_key)
    notes += info["notes"]
    mu_m, mu_t = info["mu_m"], info["mu_t"]
    if info["comp"] == "NFL":
        am, at, n2 = nfl_adjustment(game, info["keys"][0], info["keys"][1], day,
                                    year_key or 2027, use_qb=use_qb)
        notes += n2
        mu_m, mu_t = mu_m + am, mu_t + at
        yk = year_key or max(C["stage2"], key=int)
        pm, pt = V1._pmfs(mu_m, mu_t, C["stage3"][yk]["NFL"])
        notes.append(f"v2 NFL adjustment {am:+.2f} margin, {at:+.2f} total")
    basis = (f"{info['comp']}: v2 = v1 ratings + corrections" + (" + NFL QB/weather/travel stage 4" if info["comp"] == "NFL"
             else " (v1 unchanged)") + f"; mean home margin {mu_m:+.1f}, mean total {mu_t:.1f}; t-distribution with "
             "key-number weights (incl. OT)")
    if notes:
        basis += "; " + "; ".join(notes)
    out = []
    for c in contracts:
        row = dict(c)
        pw, pp = V1.contract_prob(c, pm, pt)
        if pw is None:
            row["p"], row["basis"] = None, "family not modelled for American football"
        else:
            row["p"] = pw
            if pp > 1e-12:
                row["p_push"] = pp
            row["basis"] = basis
        out.append(row)
    return out
