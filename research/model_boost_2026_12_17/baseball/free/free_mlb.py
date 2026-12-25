"""MLB pre-game run factor without any bookmaker number: the 18 Dec branch's Poisson GLM (improve_model), re-housed so that no
market, edge or best module is imported. Inputs: starters (with uncertainty and layoff), bullpen quality, park, weather, first weeks.
Files: params/mlb_glm.json, params/mlb_state_<date>.json.gz (copied from improve_model/params), params/mlb_climate.json."""
from __future__ import annotations

import gzip
import json
import math
from datetime import date
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
DAY0 = date(2000, 1, 1).toordinal()
SP = ("sp_v1", "sp_kbb", "sp_hr", "sp_bb", "sp_few", "sp_v1_x_few", "sp_long")


@lru_cache(maxsize=1)
def glm():
    return json.loads((HERE / "params/mlb_glm.json").read_text(encoding="utf8"))


@lru_cache(maxsize=1)
def climate():
    return json.loads((HERE / "params/mlb_climate.json").read_text(encoding="utf8"))


@lru_cache(maxsize=4)
def state(tag):
    with gzip.open(HERE / f"params/mlb_state_{tag}.json.gz", "rt", encoding="utf8") as fp:
        return json.load(fp)


def _rates(table, season):
    ok = sorted(int(y) for y in table if int(y) <= season - 1) or sorted(int(y) for y in table)
    return table[str(ok[-1])]


def starter(S, pid, rating, gd, season, stale, last_start):
    """Features of a named fielding starter; sp_long is None when his last start is not known."""
    G = glm()
    rec, L = S["pitchers"].get(pid), _rates(S["league_sp"], season)
    day = gd.toordinal() - DAY0
    if rec is None:
        k = bb = hr = bf = outs = nw = 0.0
        n, long_ = 0, 0.0
    else:
        k, bb, hr, bf, outs, nw, last, _, _, n, ns, se = rec
        f = math.exp(-max(day - last, 0) / G["sp_tau"])
        k, bb, hr, bf, outs, nw = (v * f for v in (k, bb, hr, bf, outs, nw))
        long_ = float(8 <= day - last < 30 and se == season and ns > 0)
    if last_start is not None:
        long_ = float(8 <= (gd - last_start).days < 30)
    elif stale:
        long_ = None
    pb = G["sp_prior_bf"]
    kbb = (k - bb + L["kbb"] * pb) / (bf + pb) - L["kbb"]
    hrr = (hr + L["hrr"] * pb) / (bf + pb) - L["hrr"]
    bbr = (bb + L["bbr"] * pb) / (bf + pb) - L["bbr"]
    depth = (outs + L["depth"] * 3) / (nw + 3) - L["depth"]
    few = 1 / math.sqrt(1 + n / 5)
    return {"sp_v1": rating * 10, "sp_kbb": kbb * 10, "sp_hr": hrr * 100, "sp_bb": bbr * 10, "sp_few": few,
            "sp_v1_x_few": rating * 10 * few, "sp_long": long_}, depth


def bullpen(S, code, season):
    rec = S["bullpen"].get(code) if code else None
    if rec is None:
        return None
    w, L = rec[:6], _rates(S["league_pen"], season)
    kbb, hr, ra = (L["k"] - L["bb"]) / L["bf"], L["hr"] / L["bf"], L["r"] / L["outs"] * 27
    pb = glm()["pen_prior_bf"]
    po = pb * L["outs"] / L["bf"]
    return {"kbb": (w[3] - w[4] + kbb * pb) / (w[1] + pb) - kbb, "hr": (w[5] + hr * pb) / (w[1] + pb) - hr,
            "ra": (w[2] * 27 + ra * po) / (w[0] + po) - ra}


def park(S, site, season):
    rec = S["park"].get(site) if site else None
    if not rec:
        return 0.0
    k, sw = glm()["park"]["k"], glm()["park"]["season_w"]
    num = den = ng = 0.0
    for se, (y, m, n) in rec.items():
        if int(se) <= season:
            w = 1.0 if int(se) == season else sw ** (season - int(se))
            num, den, ng = num + w * y, den + w * m, ng + w * n
    if ng <= 0:
        return 0.0
    return math.log((num + k * den / ng) / (den + k * den / ng))


def factors(tag, cs, h, a, gd, neutral, pit, weather, stale, last_start):
    """(multiplier on home runs, on away runs, notes, missing). pit: {'home': (id, rating) | None, 'away': ...}."""
    G, S = glm(), state(tag)
    fit = G["fits"][str(int(tag[:4]) + 1)]
    b, mean = fit["b"], dict(zip(G["feats"], fit["means"]))
    season, notes, missing = gd.year, [], []
    site = S["team_site"].get(h) if h and not neutral else None
    x0 = {}
    if weather.get("roof_closed"):
        x0.update(temp=0.0, wind_out=0.0, wind_in=0.0)
    else:
        if weather.get("temp_f") is not None:
            x0["temp"] = (weather["temp_f"] - 72) / 10
        else:
            c = climate()
            v = c["site_month"].get(f"{site}|{gd.month}") if site else None
            v = c["month"].get(str(gd.month)) if v is None else v
            x0["temp"] = mean["temp"] if v is None else v
            missing.append("temperature at first pitch (usual value for the park and month used)")
        if weather.get("wind_out_mph") is not None or weather.get("wind_in_mph") is not None:
            x0["wind_out"], x0["wind_in"] = (weather.get("wind_out_mph") or 0.0) / 10, (weather.get("wind_in_mph") or 0.0) / 10
        else:
            x0["wind_out"], x0["wind_in"] = mean["wind_out"], mean["wind_in"]
            missing.append("wind")
    v1park = 0.0 if neutral else (cs["teams"].get(h, {}) if h else {}).get("park", 0.0)
    od = S["opening_day"].get(str(season))
    od = date.fromisoformat(od) if od else date(season, 3, 26)
    x0.update(v1park=v1park * 10, park_alt=0.0 if neutral or not h else park(S, site, season) * 10,
              early=float(0 <= (gd - od).days < 21))
    out = {}
    for bat, field, ft in (("home", "away", a), ("away", "home", h)):
        x, depth = dict(x0), 0.0
        if pit[field] is not None:
            sx, depth = starter(S, pit[field][0], pit[field][1], gd, season, stale, last_start[field])
            if sx["sp_long"] is None:
                sx["sp_long"] = mean["sp_long"]
                missing.append(f"{field}_starter_last_start (usual rest assumed)")
            x.update(sx)
        else:
            x.update({f: mean[f] for f in SP})
        pen = bullpen(S, S["team_code"].get(ft) if ft else None, season)
        if pen is None:
            pen = {"kbb": 0.0, "hr": 0.0, "ra": 0.0}
        x.update(pen_kbb=pen["kbb"] * 10, pen_hr=pen["hr"] * 100, pen_ra=max(-2.0, min(2.0, pen["ra"])),
                 pen_kbb_x_depth=pen["kbb"] * 10 * (-max(-6.0, min(6.0, depth)) / 3))
        out[bat] = math.exp(b[0] + sum(q * x[f] for q, f in zip(b[1:], G["feats"])))
    notes.append(f"MLB factor home x{out['home']:.3f} away x{out['away']:.3f}")
    return out["home"], out["away"], notes, missing
