"""Improvement round (18 Dec 2026), baseball MODEL agent: research pipeline for predict_improved.py.

    OMP_NUM_THREADS=1 python3 improve.py features   # lagged pitcher / bullpen / park features per MLB game (private)
    OMP_NUM_THREADS=1 python3 improve.py select     # walk-forward GLM candidates, chosen on DEVELOPMENT years only
    OMP_NUM_THREADS=1 python3 improve.py build      # score distributions of the chosen variant(s) on priced games
    OMP_NUM_THREADS=1 python3 improve.py export     # committed params: GLM coefficients + per-snapshot state tables

What is added on top of the best model's score layer (v1 ratings x edge conditions factor), each input known before
the game (results dated before the game day only):
  * Starting pitcher, with uncertainty: shrunk (prior 200 batters faced) exponentially-weighted (365-day) K-BB rate,
    HR rate and walk rate from his previous starts; number of previous starts (a reliability term: the v1 rating of a
    pitcher with few starts is pulled toward the rookie mean); throwing hand.
  * Pitch count / rest: days since his previous start (short rest <= 4 days, long layoff 8-29 days), batters faced in
    the previous start (the free proxy for pitch count: Retrosheet's pitching lines carry no pitch counts), his
    average depth (outs per start, shrunk) which sets how much of the game the bullpen pitches.
  * Bullpen QUALITY (not fatigue): the team's relief K-BB, HR and runs per out over its previous games
    (exponential decay per game, shrunk), weighted by the share of the game the bullpen is expected to pitch.
  * Park factor with shrinkage by season: the park's residual (runs over the out-of-time expectation) from earlier
    games, seasons weighted 1, 0.6, 0.36, ... and shrunk with k games (k chosen on development years).
  * Weather kept as the best model uses it (temperature: day-before forecast where archived; wind at first pitch).
All fits: Poisson GLM on regulation runs with offset log(v1 mean x exposure), refitted every 1 January on 2011..Y-1
(no 2020), ridge on the slopes; choices on 2016-2022 only; test 2023-2026 touched once in validate_improved.py.
Private outputs: ~/sports_private_data/model_boost_2026_12_17/baseball/improve_model/.
"""

from __future__ import annotations

import json
import os
import sys
import time
import zipfile
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BB = HERE.parent
for _p in (BB, BB / "edge", BB / "market", BB / "best"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
PRIV0 = Path.home() / "sports_private_data/model_boost_2026_12_17/baseball"
PRIV = PRIV0 / "improve_model"
RAWRS = PRIV0 / "raw/retrosheet"
RES = HERE / "results"
DEV = (2016, 2022)
TEST = (2023, 2026)
TEST_END = "2026-12-15"
LG_SP = {"kbb": 0.12, "hr": 0.030, "bb": 0.080}  # starting points only; league means are re-estimated online
SP_PRIOR_BF = 200.0
PEN_DECAY = 0.985  # per team game (half-life ~46 games)
PEN_PRIOR_BF = 300.0
SP_TAU = 365.0


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def _read(z, y, name):
    with zipfile.ZipFile(z) as zz:
        nm = [n for n in zz.namelist() if n.endswith(f"{name}.csv")][0]
        with zz.open(nm) as fp:
            return pd.read_csv(fp, low_memory=False)


# ============================================================================================ features
def _starter_hist(st, d):
    """Per (gid, side) of each MLB start: lagged shrunk skill and workload of that starter (earlier dates only)."""
    s = st.merge(d[["gid", "date", "season"]], on="gid", how="inner")
    s["day"] = (pd.to_datetime(s.date) - pd.Timestamp("2000-01-01")).dt.days
    s = s.sort_values(["sp", "day", "gid"]).reset_index(drop=True)
    for c in ("outs", "bf", "k", "bb", "hr", "r"):
        s[c] = pd.to_numeric(s[c], errors="coerce").fillna(0.0)
    # league means by season (earlier season for the prior: no same-season leakage)
    lg = s.groupby("season").agg(k=("k", "sum"), bb=("bb", "sum"), hr=("hr", "sum"), bf=("bf", "sum"),
                                 outs=("outs", "sum"), n=("gid", "size"))
    lg["kbb"] = (lg.k - lg.bb) / lg.bf
    lg["hrr"] = lg.hr / lg.bf
    lg["bbr"] = lg.bb / lg.bf
    lg["depth"] = lg.outs / lg.n
    lgp = lg.shift(1).bfill()  # previous season's league rates
    out = {c: np.full(len(s), np.nan) for c in ("sp_n", "sp_rest", "sp_prev_bf", "sp_prev_outs", "sp_kbb", "sp_hr",
                                                  "sp_bbr", "sp_depth", "sp_bf_hist", "sp_n_season")}
    ids = s.sp.to_numpy()
    day = s.day.to_numpy(float)
    season = s.season.to_numpy()
    K, BBv, HR, BF, OUTS = (s[c].to_numpy(float) for c in ("k", "bb", "hr", "bf", "outs"))
    starts = np.r_[0, np.flatnonzero(ids[1:] != ids[:-1]) + 1, len(ids)]
    for a, b in zip(starts[:-1], starts[1:]):
        wk = wbb = whr = wbf = wout = wn = 0.0
        last_day, last_bf, last_out, n = None, np.nan, np.nan, 0
        n_season, cur_season = 0, None
        i = a
        while i < b:
            j = i
            while j < b and day[j] == day[i]:
                j += 1
            for t in range(i, j):
                L = lgp.loc[season[t]]
                if last_day is not None:
                    f = np.exp(-(day[t] - last_day) / SP_TAU)
                else:
                    f = 1.0
                ek, ebb, ehr, ebf, eout, en = wk * f, wbb * f, whr * f, wbf * f, wout * f, wn * f
                out["sp_n"][t] = n
                out["sp_n_season"][t] = n_season if cur_season == season[t] else 0
                out["sp_rest"][t] = min(30.0, day[t] - last_day) if last_day is not None else 30.0
                out["sp_prev_bf"][t] = last_bf if last_day is not None and day[t] - last_day < 15 else np.nan
                out["sp_prev_outs"][t] = last_out if last_day is not None and day[t] - last_day < 15 else np.nan
                out["sp_kbb"][t] = (ek - ebb + L.kbb * SP_PRIOR_BF) / (ebf + SP_PRIOR_BF) - L.kbb
                out["sp_hr"][t] = (ehr + L.hrr * SP_PRIOR_BF) / (ebf + SP_PRIOR_BF) - L.hrr
                out["sp_bbr"][t] = (ebb + L.bbr * SP_PRIOR_BF) / (ebf + SP_PRIOR_BF) - L.bbr
                out["sp_depth"][t] = (eout + L.depth * 3) / (en + 3) - L.depth
                out["sp_bf_hist"][t] = ebf
            # update after the day's starts
            for t in range(i, j):
                f = np.exp(-(day[t] - last_day) / SP_TAU) if last_day is not None else 1.0
                wk, wbb, whr, wbf, wout, wn = (wk * f + K[t], wbb * f + BBv[t], whr * f + HR[t], wbf * f + BF[t],
                                               wout * f + OUTS[t], wn * f + 1)
                last_day, last_bf, last_out = day[t], BF[t], OUTS[t]
                n += 1
                n_season = (n_season + 1) if cur_season == season[t] else 1
                cur_season = season[t]
            i = j
    for c, v in out.items():
        s[c] = v
    return s[["gid", "side"] + list(out)]


def _bullpen_hist(years):
    """Per (Retrosheet gid, team): lagged shrunk relief quality of the team (earlier games only)."""
    rows = []
    for z in sorted(RAWRS.glob("*csvs.zip")):
        y = int(z.name[:4])
        if y not in years:
            continue
        pi = _read(z, y, "pitching")
        gi = _read(z, y, "gameinfo")[["gid", "gametype"]]
        pi = pi.loc[pi.gid.isin(gi.gid[gi.gametype.isin({"regular", "wildcard", "divisionseries", "lcs",
                                                           "worldseries"})])]
        if "stattype" in pi:
            pi = pi.loc[pi.stattype.eq("value")]
        rel = pi.loc[pi.p_gs.ne(1)]
        g = rel.groupby(["gid", "team"], as_index=False).agg(
            outs=("p_ipouts", "sum"), bf=("p_bfp", "sum"), r=("p_r", "sum"), k=("p_k", "sum"), bb=("p_w", "sum"),
            hr=("p_hr", "sum"), date=("date", "first"), number=("number", "first"))
        allg = pi.groupby(["gid", "team"], as_index=False).agg(date=("date", "first"), number=("number", "first"))
        g = allg.merge(g.drop(columns=["date", "number"]), on=["gid", "team"], how="left").fillna(0.0)
        g["season"] = y
        rows.append(g)
        log("bullpen read", y, len(g))
    B = pd.concat(rows, ignore_index=True)
    B["date"] = B.date.astype(int)
    B = B.sort_values(["team", "date", "number", "gid"]).reset_index(drop=True)
    lg = B.groupby("season")[["outs", "bf", "r", "k", "bb", "hr"]].sum()
    lgp = lg.shift(1).bfill()
    res = {c: np.full(len(B), np.nan) for c in ("pen_kbb", "pen_hr", "pen_ra", "pen_bf_hist")}
    tm = B.team.to_numpy()
    starts = np.r_[0, np.flatnonzero(tm[1:] != tm[:-1]) + 1, len(tm)]
    V = B[["outs", "bf", "r", "k", "bb", "hr"]].to_numpy(float)
    se = B.season.to_numpy()
    dt = B.date.to_numpy()
    for a, b in zip(starts[:-1], starts[1:]):
        w = np.zeros(6)
        cur = None
        i = a
        while i < b:
            j = i
            while j < b and dt[j] == dt[i]:
                j += 1
            for t in range(i, j):
                if cur is not None and se[t] != cur:
                    pass
                L = lgp.loc[se[t]]
                kbb_l, hr_l, ra_l = (L.k - L.bb) / L.bf, L.hr / L.bf, L.r / L.outs * 27
                pbf = PEN_PRIOR_BF
                res["pen_kbb"][t] = (w[3] - w[4] + kbb_l * pbf) / (w[1] + pbf) - kbb_l
                res["pen_hr"][t] = (w[5] + hr_l * pbf) / (w[1] + pbf) - hr_l
                pouts = pbf * L.outs / L.bf
                res["pen_ra"][t] = (w[2] * 27 + ra_l * pouts) / (w[0] + pouts) - ra_l
                res["pen_bf_hist"][t] = w[1]
            for t in range(i, j):
                if cur is not None and se[t] != cur:
                    w *= 0.5  # new season: roster turnover
                cur = se[t]
                w = w * PEN_DECAY + V[t]
            i = j
    for c, v in res.items():
        B[c] = v
    return B[["gid", "team"] + list(res)]


def features():
    import validate as V
    d, st = V.load()
    m = d.loc[d.comp.eq("MLB")].copy()
    S = _starter_hist(st, m)
    log("starters", len(S))
    hand = []
    for z in sorted(RAWRS.glob("*csvs.zip")):
        y = int(z.name[:4])
        ap = _read(z, y, "allplayers")
        hand.append(ap[["id", "throw"]])
    H = pd.concat(hand).drop_duplicates("id")
    H["sp"] = "rs:" + H.id
    st2 = st.merge(H[["sp", "throw"]], on="sp", how="left")
    S = S.merge(st2[["gid", "side", "throw"]], on=["gid", "side"], how="left")
    B = _bullpen_hist(set(range(2006, 2027)))
    log("bullpen", len(B))
    gi = []
    for z in sorted(RAWRS.glob("*csvs.zip")):
        y = int(z.name[:4])
        g = _read(z, y, "gameinfo")[["gid", "visteam", "hometeam", "site"]]
        gi.append(g)
    GI = pd.concat(gi, ignore_index=True)
    GI["gid"] = "rs:" + GI.gid
    out = m[["gid", "season", "date"]].merge(GI, on="gid", how="left")
    for side, code in (("h", "hometeam"), ("a", "visteam")):
        sd = "home" if side == "h" else "away"
        x = S.loc[S.side.eq(sd)].drop(columns="side")
        x = x.rename(columns={c: f"{side}_{c}" for c in x.columns if c != "gid"})
        out = out.merge(x, on="gid", how="left")
        b = B.rename(columns={"team": code, **{c: f"{side}_{c}" for c in B.columns if c.startswith("pen_")}})
        b["gid"] = "rs:" + b.gid
        out = out.merge(b, on=["gid", code], how="left")
    PRIV.mkdir(parents=True, exist_ok=True)
    out.to_parquet(PRIV / "features.parquet", index=False)
    log("features", out.shape)
    print(out.describe().T.to_string())


# ============================================================================================ GLM table
def table():
    """MLB games 2011-2026: edge base table (v1 walk-forward means, weather, umpire...) + features + forecast temp."""
    p = PRIV / "table.parquet"
    if p.exists():
        return pd.read_parquet(p)
    import edge as E
    g = E.base_table()
    fc = pd.read_parquet(PRIV0 / "edge/forecast_temp.parquet")
    g = g.merge(fc, on="gid", how="left")
    g["temp_used"] = np.where(g.temp_fc.notna(), g.temp_fc, g.temp_f)
    F = pd.read_parquet(PRIV / "features.parquet").drop(columns=["season", "date"])
    F = F.drop(columns=[c for c in F.columns if c != "gid" and c in g.columns])
    g = g.merge(F, on="gid", how="left")
    g = g.loc[g.season.ge(2011)].reset_index(drop=True)
    keep = [c for c in g.columns if not c.startswith("Unnamed")]
    g = g[keep]
    g.to_parquet(p, index=False)
    return g


def park_resid(g, k=150.0, season_w=0.6, offset=None):
    """Shrunk park residual log-ratio from EARLIER dates: seasons weighted season_w^(age), k pseudo-games."""
    mu = offset if offset is not None else (g.lam_h * g.exp_h + g.lam_a * g.exp_a).to_numpy()
    y = (g.yh + g.ya).to_numpy(float)
    out = np.zeros(len(g))
    dates = g.date.to_numpy()
    seas = g.season.to_numpy()
    for site, h in g.groupby("site"):
        ix = h.index.to_numpy()
        ix = ix[np.lexsort((dates[ix],))]
        dd, ss, Y, M = dates[ix], seas[ix], y[ix], mu[ix]
        uniq = np.unique(ss)
        tot = {s_: (Y[ss == s_].sum(), M[ss == s_].sum(), float((ss == s_).sum())) for s_ in uniq}
        first = np.searchsorted(dd, dd, side="left")  # games strictly before this date
        cy, cm = np.r_[0, np.cumsum(Y)], np.r_[0, np.cumsum(M)]
        sstart = {s_: int(np.flatnonzero(ss == s_)[0]) for s_ in uniq}
        for n_ in range(len(ix)):
            s_now, f = ss[n_], first[n_]
            a = sstart[s_now]
            num, den, ng = cy[f] - cy[a], cm[f] - cm[a], float(f - a)
            for s_ in uniq:
                if s_ < s_now:
                    w = season_w ** (s_now - s_)
                    num += w * tot[s_][0]
                    den += w * tot[s_][1]
                    ng += w * tot[s_][2]
            if ng > 0:
                mbar = den / ng
                out[ix[n_]] = np.log((num + k * mbar) / (den + k * mbar))
    return out



def v1_components():
    """v1 starter ratings per game (sp_h = home starter's rating, applied to the away batting side), cached."""
    p = PRIV / "v1_components.parquet"
    if p.exists():
        return pd.read_parquet(p)
    import model
    import validate as V
    d, st = V.load()
    F, _ = model.run_ratings(d, st, V.params())
    C = pd.DataFrame({"gid": d.gid, "sp_h": F.sp_h, "sp_a": F.sp_a, "esp_h": F.esp_h, "esp_a": F.esp_a,
                      "v1pen_h": F.pen_h, "v1pen_a": F.pen_a, "spn_h": F.spn_h, "spn_a": F.spn_a,
                      "v1park": F.park})
    C = C.loc[d.comp.eq("MLB").to_numpy()]
    C.to_parquet(p, index=False)
    return C


def _nz(x, v=0.0):
    x = np.asarray(x, float)
    return np.where(np.isfinite(x), x, v)


def feat(g, s, name, temp_col="temp_f"):
    """Feature `name` for batting side s ('h' home batting, 'a' away batting); o = the fielding side."""
    o = "a" if s == "h" else "h"
    dome = g.dome.to_numpy(float)
    if name == "temp":
        return np.where(dome == 1, 0.0, (_nz(g[temp_col], 72.0) - 72) / 10)
    if name == "wind_out":
        return np.where(dome == 1, 0.0, g.wind_out.to_numpy(float) / 10)
    if name == "wind_in":
        return np.where(dome == 1, 0.0, g.wind_in.to_numpy(float) / 10)
    if name == "sp_kbb":
        return _nz(g[o + "_sp_kbb"]) * 10
    if name == "sp_hr":
        return _nz(g[o + "_sp_hr"]) * 100
    if name == "sp_bb":
        return _nz(g[o + "_sp_bbr"]) * 10
    if name == "sp_few":  # few previous starts (reliability of the v1 rating)
        return 1 / np.sqrt(1 + _nz(g[o + "_sp_n"], 0.0) / 5)
    if name == "sp_v1_x_few":  # v1 rating of the fielding starter x few starts: shrink unproven ratings
        return _nz(g["sp_" + o]) * 10 * (1 / np.sqrt(1 + _nz(g[o + "_sp_n"], 0.0) / 5))
    if name == "sp_short":
        return ((_nz(g[o + "_sp_rest"], 30) <= 4) & (_nz(g[o + "_sp_n_season"], 0) > 0)).astype(float)
    if name == "sp_long":
        r = _nz(g[o + "_sp_rest"], 30)
        return ((r >= 8) & (r < 30) & (_nz(g[o + "_sp_n_season"], 0) > 0)).astype(float)
    if name == "sp_prev_bf":
        return np.clip(_nz(g[o + "_sp_prev_bf"], 24.0) - 24.0, -12, 12) / 5
    if name == "sp_depth":
        return np.clip(_nz(g[o + "_sp_depth"]), -6, 6) / 3
    if name == "sp_L":
        return (g[o + "_throw"].astype(str) == "L").to_numpy(float)
    if name == "pen_kbb":
        return _nz(g[o + "_pen_kbb"]) * 10
    if name == "pen_hr":
        return _nz(g[o + "_pen_hr"]) * 100
    if name == "pen_ra":
        return np.clip(_nz(g[o + "_pen_ra"]), -2, 2)
    if name == "pen_v1":
        return _nz(g["v1pen_" + o]) * 10
    if name == "pen_kbb_x_depth":  # bullpen quality matters more when the starter goes short
        return _nz(g[o + "_pen_kbb"]) * 10 * (-np.clip(_nz(g[o + "_sp_depth"]), -6, 6) / 3)
    if name == "park":
        return g["park_res"].to_numpy(float) * 10
    if name == "park_alt":  # shrunk multi-season park factor from residuals of v1 WITHOUT its online park term
        return g["park_alt"].to_numpy(float) * 10
    if name == "v1park":
        return g["v1park"].to_numpy(float) * 10
    if name == "sp_v1":
        return _nz(g["sp_" + o]) * 10
    if name == "early":
        return g["early"].to_numpy(float)
    raise KeyError(name)


SETS = {
    "B0": ["temp", "wind_out", "wind_in"],
    "B0+sp": ["temp", "wind_out", "wind_in", "sp_kbb", "sp_hr", "sp_bb"],
    "B0+sprel": ["temp", "wind_out", "wind_in", "sp_few", "sp_v1_x_few"],
    "B0+sprest": ["temp", "wind_out", "wind_in", "sp_short", "sp_long", "sp_prev_bf", "sp_depth"],
    "B0+pen": ["temp", "wind_out", "wind_in", "pen_kbb", "pen_hr", "pen_ra"],
    "B0+penv1": ["temp", "wind_out", "wind_in", "pen_v1"],
    "B0+park": ["temp", "wind_out", "wind_in", "park"],
    "B0+early": ["temp", "wind_out", "wind_in", "early"],
    "B0+L": ["temp", "wind_out", "wind_in", "sp_L"],
    "B0+parkalt": ["temp", "wind_out", "wind_in", "v1park", "park_alt"],
    "B0+spv1": ["temp", "wind_out", "wind_in", "sp_v1", "sp_kbb", "sp_hr", "sp_bb"],
    "ALL2": ["temp", "wind_out", "wind_in", "sp_v1", "sp_kbb", "sp_hr", "sp_bb", "sp_few", "sp_v1_x_few", "sp_long",
             "pen_kbb", "pen_hr", "pen_ra", "pen_kbb_x_depth", "v1park", "park_alt", "early"],
    "ALL3": ["temp", "wind_out", "wind_in", "sp_kbb", "sp_hr", "sp_bb", "sp_few", "sp_v1_x_few", "sp_long",
             "pen_kbb", "pen_hr", "pen_ra", "pen_kbb_x_depth", "park", "early"],
    "ALL": ["temp", "wind_out", "wind_in", "sp_kbb", "sp_hr", "sp_bb", "sp_few", "sp_v1_x_few", "sp_short",
            "sp_long", "sp_prev_bf", "sp_depth", "pen_kbb", "pen_hr", "pen_ra", "pen_kbb_x_depth", "park", "early"],
}


def prepared(park_k=150.0, season_w=0.6):
    g = table()
    C = v1_components()
    g = g.merge(C, on="gid", how="left")
    g["park_res"] = park_resid(g, park_k, season_w)
    nopark = (g.lam_h * g.exp_h + g.lam_a * g.exp_a).to_numpy() * np.exp(-g.v1park.to_numpy())
    g["park_alt"] = park_resid(g, park_k, season_w, offset=nopark)
    d0 = g.groupby("season").date.transform("min")
    g["early"] = ((pd.to_datetime(g.date) - pd.to_datetime(d0)).dt.days < 21).astype(float)
    return g


def long_xy(g, feats, temp_col):
    X = np.vstack([np.column_stack([feat(g, s, f, temp_col) for f in feats]) for s in ("h", "a")])
    y = np.concatenate([g.yh.to_numpy(float), g.ya.to_numpy(float)])
    mu = np.concatenate([(g.lam_h * g.exp_h).to_numpy(float), (g.lam_a * g.exp_a).to_numpy(float)])
    return X, y, mu


def walk_forward(g, feats, l2=1.0, years=range(2014, 2027)):
    """Multipliers (home batting, away batting) for each game of seasons in `years`, fitted on 2011..Y-1 (no 2020)
    with first-pitch temperature, predicted with temp_used (day-before forecast where archived)."""
    import edge as E
    Xf, y, mu = long_xy(g, feats, "temp_f")
    Xp, _, _ = long_xy(g, feats, "temp_used")
    n = len(g)
    s2 = np.concatenate([g.season.to_numpy()] * 2)
    mh, ma = np.full(n, np.nan), np.full(n, np.nan)
    coefs = {}
    for Y in years:
        tr = (s2 >= 2011) & (s2 < Y) & (s2 != 2020)
        b, se = E.poisson_offset_fit(Xf[tr], y[tr], mu[tr], l2=l2)
        coefs[Y] = (b, se)
        te = g.season.to_numpy() == Y
        m = np.exp(b[0] + Xp @ b[1:])
        mh[te], ma[te] = m[:n][te], m[n:][te]
    return mh, ma, coefs


def select():
    """Development-years choice of feature set, ridge and park shrinkage (runs deviance per team-game)."""
    import edge as E
    rows = []
    Vt = pd.read_parquet(PRIV0 / "best/variants.parquet", columns=["gid", "final|mh", "final|ma"])
    for park_k, sw in ((150.0, 0.6), (50.0, 0.6), (400.0, 0.6), (150.0, 0.85), (150.0, 0.35)):
        g = prepared(park_k, sw)
        g = g.merge(Vt, on="gid", how="left")
        dv = g.season.between(*DEV).to_numpy() & np.isfinite(g["final|mh"]).to_numpy()
        yh, ya = g.yh.to_numpy(float), g.ya.to_numpy(float)
        base = (E.pdev(yh, (g.lam_h * g.exp_h * g["final|mh"]).to_numpy()) +
                E.pdev(ya, (g.lam_a * g.exp_a * g["final|ma"]).to_numpy())) / 2
        sets = SETS if (park_k, sw) == (150.0, 0.6) else {k_: SETS[k_] for k_ in ("B0+park", "B0+parkalt", "ALL", "ALL2", "ALL3")}
        for name, feats in sets.items():
            for l2 in ((1.0, 30.0, 100.0) if name.startswith("ALL") else (1.0,)):
                mh, ma, coefs = walk_forward(g, feats, l2, years=range(2016, 2023))
                dev_ = (E.pdev(yh, (g.lam_h * g.exp_h).to_numpy() * mh) + E.pdev(ya, (g.lam_a * g.exp_a).to_numpy() * ma)) / 2
                diff = dev_[dv] - base[dv]
                b, se = coefs[2022]
                rows.append({"set": name, "l2": l2, "park_k": park_k, "season_w": sw, "n": int(dv.sum()),
                             "dev": float(dev_[dv].mean()), "final": float(base[dv].mean()),
                             "minus_final": float(diff.mean()), "se": float(diff.std() / np.sqrt(dv.sum())),
                             "coef_2022": json.dumps({f: [round(float(b[i + 1]), 4), round(float(se[i + 1]), 4)]
                                                      for i, f in enumerate(feats)})})
                log(rows[-1]["set"], l2, park_k, sw, round(rows[-1]["minus_final"], 5), round(rows[-1]["se"], 5))
    R = pd.DataFrame(rows)
    R.to_csv(RES / "improve_dev_selection.csv", index=False)
    print(R.drop(columns="coef_2022").to_string())



# ============================================================================================ chosen configuration
# Chosen on development years 2016-2022 only (results/improve_dev_selection.csv): best runs deviance.
CHOSEN = {"set": "ALL2", "l2": 30.0, "park_k": 150.0, "season_w": 0.85}
OPEN_MEAN = ("wind_out", "wind_in")  # not known at the opener (no wind-forecast archive): take the training mean


def multipliers(g, feats, l2, mean_feats=(), years=range(2014, 2027)):
    """Walk-forward multipliers with some features replaced by their training means (an input that is missing)."""
    import edge as E
    Xf, y, mu = long_xy(g, feats, "temp_f")
    Xp, _, _ = long_xy(g, feats, "temp_used")
    n = len(g)
    s2 = np.concatenate([g.season.to_numpy()] * 2)
    mh, ma = np.full(n, np.nan), np.full(n, np.nan)
    coefs = {}
    for Y in years:
        tr = (s2 >= 2011) & (s2 < Y) & (s2 != 2020)
        b, se = E.poisson_offset_fit(Xf[tr], y[tr], mu[tr], l2=l2)
        means = Xf[tr].mean(0)
        coefs[Y] = {"b": b.tolist(), "se": se.tolist(), "means": means.tolist()}
        Xq = Xp.copy()
        for f in mean_feats:
            Xq[:, feats.index(f)] = means[feats.index(f)]
        te = g.season.to_numpy() == Y
        m = np.exp(b[0] + Xq @ b[1:])
        mh[te], ma[te] = m[:n][te], m[n:][te]
    return mh, ma, coefs


def dists(out, lh, la, d, F, tag, size_c=0.0):
    """Score distributions (validate_best.build's code) for priced games; size_c scales the NB size with the
    game's expected total: size * (mean_total / 8.8) ** size_c (totals distribution by park and weather)."""
    import model
    import validate as V
    k = np.arange(model.GRID)
    marg = k[:, None] - k[None, :]
    tot = (k[:, None] + k[None, :])
    priced = (out.total.notna() | out.total_o.notna()).to_numpy()
    res = {c: np.full(len(out), np.nan) for c in ("p_home", "po_c", "pp_c", "po_o", "pp_o", "mt", "prl", "pprl")}
    for Y in sorted(out.season.unique()):
        sel = np.flatnonzero((out.season.to_numpy() == Y) & priced)
        dp = V.dist_params(d, F, int(Y), ["MLB"])["MLB"]
        for a in range(0, len(sel), 1500):
            s = sel[a:a + 1500]
            if size_c != 0.0:
                P = np.zeros((len(s), model.GRID, model.GRID))
                scale = ((lh[s] + la[s]) / 8.8) ** size_c
                # group by rounded scale to reuse the scalar-size code path
                q = np.round(np.log(scale) * 20) / 20
                for u in np.unique(q):
                    w = q == u
                    dp2 = model.DistParams(**{**dp.__dict__, "size": dp.size * float(np.exp(u))})
                    P[w] = model.joint_final(lh[s][w], la[s][w], dp2, out.sched_inn.to_numpy()[s][w])
            else:
                P = model.joint_final(lh[s], la[s], dp, out.sched_inn.to_numpy()[s])
            pt = (P * (marg == 0)).sum((1, 2))
            res["p_home"][s] = (P * (marg > 0)).sum((1, 2)) / np.clip(1 - pt, 1e-9, None)
            res["mt"][s] = (P * tot).sum((1, 2))
            for sfx, col in (("c", "total"), ("o", "total_o")):
                L = out[col].to_numpy()[s]
                Lz = np.nan_to_num(L, nan=-1)[:, None, None]
                po = (P * (tot[None] > Lz)).sum((1, 2))
                pp = (P * (tot[None] == Lz)).sum((1, 2))
                res["po_" + sfx][s] = np.where(np.isfinite(L), po / np.clip(1 - pp, 1e-9, None), np.nan)
                res["pp_" + sfx][s] = np.where(np.isfinite(L), pp, np.nan)
            rl = np.nan_to_num(out.rl_home.to_numpy()[s], nan=0.0)[:, None, None]
            cov = (P * ((marg[None] + rl) > 0)).sum((1, 2))
            pu = (P * ((marg[None] + rl) == 0)).sum((1, 2))
            res["prl"][s] = cov / np.clip(1 - pu, 1e-9, None)
            res["pprl"][s] = pu
    for c, arr in res.items():
        out[f"{tag}|{c}"] = arr
    log("dist", tag)


def build():
    import model
    import validate as V
    d, st = V.load()
    F, _ = model.run_ratings(d, st, V.params())
    log("ratings")
    g = prepared(CHOSEN["park_k"], CHOSEN["season_w"])
    feats = SETS[CHOSEN["set"]]
    T = pd.read_parquet(PRIV0 / "market/table.parquet", columns=["gid", "total", "total_o", "rl_home"])
    g = g.drop(columns=[c for c in ("total", "total_o", "rl_home") if c in g.columns]).merge(T, on="gid", how="left")
    keep = g.season.ge(2014).to_numpy() & g.date.le(TEST_END).to_numpy()
    out = g.loc[keep, ["gid", "season", "date", "yh", "ya", "lam_h", "lam_a", "exp_h", "exp_a", "sched_inn", "total",
                       "total_o", "rl_home", "site", "park_res", "park_alt"]].reset_index(drop=True)
    allc = {}
    for tag, miss in (("imp", ()), ("imp_open", OPEN_MEAN), ("imp_nosp", ("sp_v1", "sp_kbb", "sp_hr", "sp_bb", "sp_few",
                                                                          "sp_v1_x_few", "sp_long"))):
        mh, ma, coefs = multipliers(g, feats, CHOSEN["l2"], miss)
        allc[tag] = coefs
        out[f"{tag}|mh"], out[f"{tag}|ma"] = mh[keep], ma[keep]
        lh = (out.lam_h * out[f"{tag}|mh"]).to_numpy()
        la = (out.lam_a * out[f"{tag}|ma"]).to_numpy()
        dists(out, lh, la, d, F, tag)
        if tag == "imp":
            for c in (-0.5, 0.5, 1.0):
                dists(out, lh, la, d, F, f"imp_size{c:+.1f}", size_c=c)
    out.to_parquet(PRIV / "imp_variants.parquet", index=False)
    json.dump({"chosen": CHOSEN, "feats": feats, "coefs": {t: {str(k): v for k, v in c.items()} for t, c in allc.items()}},
              open(PRIV / "imp_coefs.json", "w"))
    log("saved", out.shape)



def extra_sizes(cs="-1.0,-1.5", tags="imp"):
    """Add more NB-size variants (development-years choice of the totals dispersion slope)."""
    import model
    import validate as V
    d, st = V.load()
    F, _ = model.run_ratings(d, st, V.params())
    out = pd.read_parquet(PRIV / "imp_variants.parquet")
    for tag in tags.split(","):
        lh = (out.lam_h * out[f"{tag}|mh"]).to_numpy()
        la = (out.lam_a * out[f"{tag}|ma"]).to_numpy()
        for c in [float(x) for x in cs.split(",")]:
            nm = f"{tag}_size{c:+.1f}" if tag == "imp" else f"{tag}|size{c:+.1f}".replace("|", "_")
            out = out.drop(columns=[x for x in out.columns if x.startswith(nm + "|")])
            dists(out, lh, la, d, F, nm, size_c=c)
    out.to_parquet(PRIV / "imp_variants.parquet", index=False)



# ============================================================================================ export (committed params)
TAGS = ("2023-12-31", "2024-12-31", "2025-12-31", "2026-12-15")


def _pitcher_state(st, d, cutoff):
    """Final accumulators of _starter_hist over starts dated before `cutoff` (same update rule)."""
    s = st.merge(d[["gid", "date", "season"]], on="gid", how="inner")
    s = s.loc[s.date < cutoff]
    s["day"] = (pd.to_datetime(s.date) - pd.Timestamp("2000-01-01")).dt.days
    s = s.sort_values(["sp", "day", "gid"])
    for c in ("outs", "bf", "k", "bb", "hr"):
        s[c] = pd.to_numeric(s[c], errors="coerce").fillna(0.0)
    out = {}
    for sp, h in s.groupby("sp", sort=False):
        w = np.zeros(6)
        last = None
        n, n_season, cur = 0, 0, None
        for day, K, BBv, HR, BF, OUTS, se in h[["day", "k", "bb", "hr", "bf", "outs", "season"]].itertuples(index=False):
            f = np.exp(-(day - last) / SP_TAU) if last is not None else 1.0
            w = w * f + np.array([K, BBv, HR, BF, OUTS, 1.0])
            last, lbf, lout = day, BF, OUTS
            n += 1
            n_season = (n_season + 1) if cur == se else 1
            cur = se
        out[sp] = [round(float(x), 4) for x in w] + [int(last), float(lbf), float(lout), n, n_season, int(cur)]
    lg = s.groupby("season").agg(k=("k", "sum"), bb=("bb", "sum"), hr=("hr", "sum"), bf=("bf", "sum"),
                                 outs=("outs", "sum"), n=("gid", "size"))
    lgr = {int(y): {"kbb": float((r.k - r.bb) / r.bf), "hrr": float(r.hr / r.bf), "bbr": float(r.bb / r.bf),
                    "depth": float(r.outs / r.n)} for y, r in lg.iterrows()}
    return out, lgr


def _bullpen_state(cutoff):
    rows = []
    for z in sorted(RAWRS.glob("*csvs.zip")):
        y = int(z.name[:4])
        if y < 2006 or f"{y}" > cutoff[:4]:
            continue
        pi = _read(z, y, "pitching")
        gi = _read(z, y, "gameinfo")[["gid", "gametype"]]
        pi = pi.loc[pi.gid.isin(gi.gid[gi.gametype.isin({"regular", "wildcard", "divisionseries", "lcs",
                                                           "worldseries"})])]
        if "stattype" in pi:
            pi = pi.loc[pi.stattype.eq("value")]
        rel = pi.loc[pi.p_gs.ne(1)]
        g = rel.groupby(["gid", "team"], as_index=False).agg(
            outs=("p_ipouts", "sum"), bf=("p_bfp", "sum"), r=("p_r", "sum"), k=("p_k", "sum"), bb=("p_w", "sum"),
            hr=("p_hr", "sum"))
        allg = pi.groupby(["gid", "team"], as_index=False).agg(date=("date", "first"), number=("number", "first"))
        g = allg.merge(g, on=["gid", "team"], how="left").fillna(0.0)
        g["season"] = y
        rows.append(g)
    B = pd.concat(rows, ignore_index=True)
    B["date"] = B.date.astype(int)
    cut = int(cutoff.replace("-", ""))
    B = B.loc[B.date < cut].sort_values(["team", "date", "number", "gid"])
    lg = B.groupby("season")[["outs", "bf", "r", "k", "bb", "hr"]].sum()
    lgr = {int(y): {k_: float(v) for k_, v in r.items()} for y, r in lg.iterrows()}
    out = {}
    for tm, h in B.groupby("team", sort=False):
        w = np.zeros(6)
        cur = None
        for vals in h[["outs", "bf", "r", "k", "bb", "hr", "season"]].itertuples(index=False):
            se = vals[-1]
            if cur is not None and se != cur:
                w *= 0.5
            cur = se
            w = w * PEN_DECAY + np.array(vals[:6], float)
        out[tm] = [round(float(x), 4) for x in w] + [int(cur)]
    return out, lgr


def export():
    """params/imp_glm.json (GLM fits by season + training means) and params/imp_state_<tag>.json.gz."""
    import gzip
    import validate as V
    d, st = V.load()
    m = d.loc[d.comp.eq("MLB")]
    g = prepared(CHOSEN["park_k"], CHOSEN["season_w"])
    feats = SETS[CHOSEN["set"]]
    _, _, coefs = multipliers(g, feats, CHOSEN["l2"], (), years=range(2024, 2028))
    (HERE / "params").mkdir(exist_ok=True)
    json.dump({"note": "Poisson GLM on MLB regulation runs, offset log(v1 mean x exposure), fitted on 2011..Y-1 "
                       "(no 2020); feature order = feats; means = training means (used for a missing input)",
               "chosen": CHOSEN, "feats": feats, "fits": {str(k): v for k, v in coefs.items()},
               "park": {"k": CHOSEN["park_k"], "season_w": CHOSEN["season_w"]}, "sp_prior_bf": SP_PRIOR_BF,
               "sp_tau": SP_TAU, "pen_decay": PEN_DECAY, "pen_prior_bf": PEN_PRIOR_BF},
              open(HERE / "params/imp_glm.json", "w"), indent=1)
    # team code / site maps from games (home code = Retrosheet gid letters 3-6)
    mm = m.assign(code=m.gid.str[3:6])
    hand = []
    for z in sorted(RAWRS.glob("*csvs.zip")):
        ap = _read(z, int(z.name[:4]), "allplayers")
        hand.append(ap[["id", "throw"]])
    H = pd.concat(hand).drop_duplicates("id", keep="last")
    throws = {"rs:" + i: t for i, t in zip(H.id, H.throw) if isinstance(t, str)}
    opening = {int(y): str(v) for y, v in g.groupby("season").date.min().items()}
    for tag in TAGS:
        pre = mm.loc[mm.date < tag]
        last = pre.loc[pre.season.eq(pre.season.max())]
        code_of = last.groupby("home").code.agg(lambda s: s.value_counts().index[0]).to_dict()
        gt = g.loc[g.date < tag]
        site_of = gt.loc[gt.season.eq(gt.season.max()) & ~gt.neutral.astype(bool)].groupby("home").site.agg(
            lambda s: s.value_counts().index[0]).to_dict()
        P, lgp = _pitcher_state(st, m, tag)
        B, lgb = _bullpen_state(tag)
        nopark = (gt.lam_h * gt.exp_h + gt.lam_a * gt.exp_a).to_numpy() * np.exp(-gt.v1park.to_numpy())
        pk = pd.DataFrame({"site": gt.site, "season": gt.season, "y": (gt.yh + gt.ya).to_numpy(float), "m": nopark})
        park = {}
        for (site, se), h in pk.groupby(["site", "season"]):
            park.setdefault(site, {})[int(se)] = [round(float(h.y.sum()), 3), round(float(h.m.sum()), 3), int(len(h))]
        S = {"through": tag, "rule": "games dated before 'through' only", "pitchers": P, "league_sp": lgp,
             "bullpen": B, "league_pen": lgb, "park": park, "team_code": code_of, "team_site": site_of,
             "throws": {p: throws.get(p) for p in P if throws.get(p)}, "opening_day": opening,
             "pitcher_fields": ["k", "bb", "hr", "bf", "outs", "n_w", "last_day", "last_bf", "last_outs", "n",
                                "n_season", "season"],
             "bullpen_fields": ["outs", "bf", "r", "k", "bb", "hr", "season"]}
        with gzip.open(HERE / f"params/imp_state_{tag}.json.gz", "wt", encoding="utf8") as fp:
            json.dump(S, fp, separators=(",", ":"))
        log("state", tag, len(P), len(B), len(park))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "features"
    if cmd == "extra_sizes":
        extra_sizes(*sys.argv[2:])
        sys.exit()
    {"features": features, "table": table, "select": select, "build": build, "export": export}[cmd]()
