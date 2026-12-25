"""Improvement round (18 Dec 2026), baseball DATA agent: weather table, park bearings and the measured value of the
new data (walk-forward, out of time).

python3 evaluate_data.py weather     -> private weather_pregame.parquet + results/park_bearings.csv (+ features.PARK_BEARING)
python3 evaluate_data.py value       -> results/data_value_deviance.csv (walk-forward Poisson GLM on the 17 Dec model's
                                        out-of-time run means, exactly as edge/edge.py fits its pre-game factors)
python3 evaluate_data.py probables   -> results/probables_vs_actual.csv

The value test: log E[runs] = log(v1 out-of-time mean x exposure) + b0 + b'x, refitted each 1 January on 2016..Y-1
(2020 left out of fitting), scored on Y. Development years 2018-2022, test years 2023-2026 (2026 to 15 Dec).
Differences in deviance per team-game with a 95% game-level bootstrap interval (2,000 resamples).
"""
from __future__ import annotations

import io
import json
import math
import re
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "edge"))
from fetch_improve import RAW, OUT  # noqa: E402
import features as FX  # noqa: E402

PRIV0 = Path.home() / "sports_private_data/model_boost_2026_12_17/baseball"
RES = HERE / "results"
RES.mkdir(exist_ok=True)
REL_ANGLE = {"tocf": 0.0, "torf": 45.0, "tolf": -45.0, "fromcf": 180.0, "fromrf": -135.0, "fromlf": 135.0,
             "ltor": 90.0, "rtol": -90.0}


def log(*a):
    import time
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def retro_gameinfo(y0=2016):
    rows = []
    for z in sorted((PRIV0 / "raw/retrosheet").glob("*csvs.zip")):
        y = int(z.name[:4])
        if y < y0:
            continue
        with zipfile.ZipFile(z) as f:
            gi = pd.read_csv(io.BytesIO(f.read(f"{y}gameinfo.csv")), low_memory=False)
        rows.append(gi[["gid", "site", "date", "starttime", "daynight", "sky", "temp", "winddir", "windspeed"]]
                    .assign(season=y))
    G = pd.concat(rows)
    G["gid"] = "rs:" + G.gid
    tt = pd.to_datetime(G.starttime.astype(str).str.strip(), format="%I:%M%p", errors="coerce")
    G["hour"] = (tt.dt.hour + (tt.dt.minute >= 30)).fillna(19).astype(int).clip(0, 23)
    d = G.date.astype(str)
    G["date"] = d.str[:4] + "-" + d.str[4:6] + "-" + d.str[6:8]
    G["fc_key"] = G.date + "T" + G.hour.map(lambda h: f"{h:02d}:00")
    return G


def jma_table() -> pd.DataFrame:
    fs = sorted((RAW / "openmeteo_wind").glob("jma_*_*.json"))
    out = []
    for f in fs:
        site = f.name.split("_")[1]
        h = json.loads(f.read_text())["hourly"]
        out.append(pd.DataFrame({"site": site, "fc_key": h["time"],
                                 "wspd_fc": h["wind_speed_10m_previous_day1"],
                                 "wdir_fc": h["wind_direction_10m_previous_day1"],
                                 "temp_fc": h["temperature_2m_previous_day1"]}))
    return pd.concat(out, ignore_index=True).drop_duplicates(["site", "fc_key"])


def fit_bearings(W: pd.DataFrame) -> pd.DataFrame:
    """Per park: bearing (home plate -> CF) = circular mean of (met 'toward' direction - Retrosheet park-relative
    angle), over outdoor games with Retrosheet wind >= 6 mph and forecast wind >= 5 mph, fitted on 2016-2022 only."""
    d = W[W.winddir.isin(REL_ANGLE) & (pd.to_numeric(W.windspeed, errors="coerce") >= 6) & (W.wspd_fc >= 5)
          & W.sky.ne("dome")].copy()
    # geometry only (wind observations, never runs): 2016-2022 for parks used then; parks first used later
    # (Sacramento 2025-, Tampa's Steinbrenner Field 2025) use their own seasons
    old_parks = set(d.loc[d.season.le(2022), "site"])
    d = d[d.season.le(2022) | ~d.site.isin(old_parks)]
    d["toward"] = (d.wdir_fc + 180) % 360
    d["theta"] = np.radians((d.toward - d.winddir.map(REL_ANGLE)) % 360)
    rows = []
    for site, g in d.groupby("site"):
        C, S = np.cos(g.theta).mean(), np.sin(g.theta).mean()
        rows.append({"site": site, "n": len(g), "bearing_deg": round(math.degrees(math.atan2(S, C)) % 360, 1),
                     "resultant_R": round(math.hypot(C, S), 3)})
    return pd.DataFrame(rows)


def weather() -> pd.DataFrame:
    G = retro_gameinfo()
    J = jma_table()
    W = G.merge(J, on=["site", "fc_key"], how="left")
    B = fit_bearings(W)
    B.to_csv(RES / "park_bearings.csv", index=False)
    log("bearings", len(B), "parks; median R", B.resultant_R.median())
    good = B[(B.n >= 30) & (B.resultant_R >= 0.25)]
    bear = dict(zip(good.site, good.bearing_deg))
    # write the fitted bearings into features.py (portable constant used at prediction time)
    fp = HERE / "features.py"
    src = fp.read_text()
    lit = "PARK_BEARING: dict[str, float] = {" + ", ".join(f'"{k}": {v}' for k, v in sorted(bear.items())) + "}"
    src = re.sub(r"PARK_BEARING: dict\[str, float\] = \{[^}]*\}", lit, src)
    fp.write_text(src)
    dome = W.sky.eq("dome")
    comp = np.array([FX.wind_components(s, d_, bear.get(site)) if pd.notna(s) and pd.notna(d_) else (np.nan,) * 3
                     for s, d_, site in zip(W.wspd_fc, W.wdir_fc, W.site)])
    W["wind_out_fc_d1"] = np.where(dome, 0.0, comp[:, 0])
    W["wind_in_fc_d1"] = np.where(dome, 0.0, comp[:, 1])
    W["wind_cross_fc_d1"] = np.where(dome, 0.0, comp[:, 2])
    W["wind_mph_fc_d1"] = np.where(dome, 0.0, W.wspd_fc)
    W["temp_fc_d1"] = np.where(dome, 72.0, W.temp_fc)
    W["fc_model"] = np.where(W.wspd_fc.notna(), "jma_seamless previous_day1", None)
    # game-day reading: statsapi first feed state (same timestamp as the probables)
    P = pd.read_parquet(OUT / "probables.parquet", columns=["gid", "feed_ts_utc", "feed_lead_h", "feed_condition",
                                                            "feed_temp", "feed_wind"])
    W = W.merge(P, on="gid", how="left")
    sp = [FX.statsapi_wind(t) for t in W.feed_wind]
    rc = [FX.retro_wind(c, s) for s, c in sp]
    roof = W.feed_condition.fillna("").str.contains("Roof Closed|Dome", case=False)
    W["roof_closed_gd"] = np.where(W.feed_condition.notna(), roof, None)
    W["temp_gd"] = np.where(roof, 72.0, pd.to_numeric(W.feed_temp, errors="coerce"))
    W["wind_mph_gd"] = np.where(roof, 0.0, [s for s, _ in sp])
    W["wind_out_gd"] = np.where(roof, 0.0, [r[0] for r in rc])
    W["wind_in_gd"] = np.where(roof, 0.0, [r[1] for r in rc])
    W["wind_cross_gd"] = np.where(roof, 0.0, [r[2] for r in rc])
    W.loc[W.feed_wind.isna(), ["wind_mph_gd", "wind_out_gd", "wind_in_gd", "wind_cross_gd"]] = np.nan
    W["gd_ts_utc"], W["gd_lead_h"] = W.feed_ts_utc, W.feed_lead_h
    keep = FX.WX_COLS + ["site", "season", "date", "hour"]
    W[keep].to_parquet(OUT / "weather_pregame.parquet", index=False)
    # agreement with first-pitch Retrosheet readings (outdoor games)
    o = W[~dome & W.temp_fc_d1.notna() & pd.to_numeric(W.temp, errors="coerce").gt(0)]
    rt = pd.to_numeric(o.temp, errors="coerce")
    rs = pd.to_numeric(o.windspeed, errors="coerce")
    rcomp = np.array([FX.retro_wind(c, s) for c, s in zip(o.winddir, rs)])
    q = {"games_with_forecast": int(W.temp_fc_d1.notna().sum()), "outdoor": len(o),
         "temp_corr": float(np.corrcoef(o.temp_fc_d1, rt)[0, 1]), "temp_mae_F": float((o.temp_fc_d1 - rt).abs().mean()),
         "wind_speed_corr": float(pd.Series(o.wind_mph_fc_d1.to_numpy()).corr(pd.Series(rs.to_numpy()))),
         "wind_out_minus_in_corr": float(pd.Series((o.wind_out_fc_d1 - o.wind_in_fc_d1).to_numpy())
                                         .corr(pd.Series(rcomp[:, 0] - rcomp[:, 1])))}
    g = W[W.temp_gd.notna() & ~dome & pd.to_numeric(W.temp, errors="coerce").gt(0)]
    if len(g):
        rt2 = pd.to_numeric(g.temp, errors="coerce")
        q.update({"gameday_games": len(g), "gameday_temp_equal_share": float((g.temp_gd == rt2).mean()),
                  "gameday_temp_mae_F": float((g.temp_gd - rt2).abs().mean())})
    pd.DataFrame([q]).to_csv(RES / "weather_forecast_quality.csv", index=False)
    log("weather", q)
    return W


# ------------------------------------------------------------------------------------------------ value test
def value(n_boot: int = 2000):
    import edge as E
    g = E.base_table()
    W = pd.read_parquet(OUT / "weather_pregame.parquet")
    g = g.merge(W.drop(columns=["season", "date"]), on="gid", how="left")
    g = g[g.season.ge(2016)].reset_index(drop=True)
    has_fc = g.temp_fc_d1.notna() & g.wind_out_fc_d1.notna()
    log("base rows", len(g), "with JMA forecast", int(has_fc.sum()))
    g = g[has_fc].reset_index(drop=True)
    F = dict(E.FEATS)
    F["temp_fc"] = lambda t, s: (t.temp_fc_d1.to_numpy() - 72) / 10
    F["wind_out_fc"] = lambda t, s: t.wind_out_fc_d1.to_numpy() / 10
    F["wind_in_fc"] = lambda t, s: t.wind_in_fc_d1.to_numpy() / 10
    F["temp_gd"] = lambda t, s: (t.temp_gd.fillna(t.temp_fc_d1).to_numpy() - 72) / 10
    F["wind_out_gd"] = lambda t, s: t.wind_out_gd.fillna(t.wind_out_fc_d1).to_numpy() / 10
    F["wind_in_gd"] = lambda t, s: t.wind_in_gd.fillna(t.wind_in_fc_d1).to_numpy() / 10
    pre = ["dome", "night", "ump", "opp_pen3", "opp_pen1", "opp_b2b"]
    specs = {
        "A_dayahead_temp": ["temp_fc"] + pre,
        "B_dayahead_temp_wind": ["temp_fc", "wind_out_fc", "wind_in_fc"] + pre,
        "C_firstpitch_weather_upper_bound": ["temp", "wind_out", "wind_in"] + pre,
        "D_gameday_feed_weather": ["temp_gd", "wind_out_gd", "wind_in_gd"] + pre,
        "N_no_weather": pre,
    }
    yh, ya = g.yh.to_numpy(float), g.ya.to_numpy(float)
    m0h, m0a = (g.lam_h * g.exp_h).to_numpy(), (g.lam_a * g.exp_a).to_numpy()
    seas = g.season.to_numpy()
    n = len(g)
    dev = {}
    coefs = []
    for name, feats in specs.items():
        X = np.vstack([np.column_stack([F[f](g, s) for f in feats]) for s in ("h", "a")])
        y = np.r_[yh, ya]
        mu = np.r_[m0h, m0a]
        s2 = np.r_[seas, seas]
        mult = np.full(2 * n, np.nan)
        for Y in range(2018, 2027):
            tr = (s2 >= 2016) & (s2 < Y) & (s2 != 2020)
            te = s2 == Y
            b, se = E.poisson_offset_fit(X[tr], y[tr], mu[tr])
            mult[te] = np.exp(b[0] + X[te] @ b[1:])
            if Y in (2023, 2026):
                coefs += [{"spec": name, "fit_through": Y - 1, "term": t, "coef": c, "se": s_}
                          for t, c, s_ in zip(["intercept"] + feats, b, se)]
        d = E.pdev(y, mu * mult)
        dev[name] = d[:n] + d[n:]  # per game (two team-games)
    dev["v1"] = (E.pdev(yh, m0h) + E.pdev(ya, m0a))
    rng = np.random.default_rng(20261218)
    rows = []
    for period, sel in (("dev 2018-2022", (seas >= 2018) & (seas <= 2022)), ("test 2023-2026", seas >= 2023)):
        idx = np.flatnonzero(sel)
        r = {"period": period, "games": len(idx)}
        for k, v in dev.items():
            r[k] = v[idx].mean() / 2
        rows.append(r)
        boots = rng.integers(0, len(idx), size=(n_boot, len(idx)))
        for a, b in (("B_dayahead_temp_wind", "A_dayahead_temp"), ("A_dayahead_temp", "N_no_weather"),
                     ("B_dayahead_temp_wind", "N_no_weather"), ("C_firstpitch_weather_upper_bound", "B_dayahead_temp_wind"),
                     ("D_gameday_feed_weather", "B_dayahead_temp_wind")):
            diff = (dev[a][idx] - dev[b][idx]) / 2
            bs = np.array([diff[bb].mean() for bb in boots])
            rows.append({"period": period, "games": len(idx), "comparison": f"{a} minus {b}",
                         "diff": diff.mean(), "lo95": np.percentile(bs, 2.5), "hi95": np.percentile(bs, 97.5)})
    D = pd.DataFrame(rows)
    D.to_csv(RES / "data_value_deviance.csv", index=False)
    pd.DataFrame(coefs).to_csv(RES / "data_value_coefficients.csv", index=False)
    print(D.to_string())
    return D


def probables_summary():
    P = pd.read_parquet(OUT / "probables_clean.parquet")
    P = P[P.season.ge(2008)]
    rows = []
    for (season, src), g in P.groupby(["season", "pre_sp_source"]):
        rows.append({"season": int(season), "pre_sp_source": src, "games": len(g),
                     "home_changed_share": g.home_sp_changed.mean(), "away_changed_share": g.away_sp_changed.mean(),
                     "either_changed": int((g.home_sp_changed | g.away_sp_changed).sum()),
                     "median_lead_h": g.pre_sp_lead_h.median() if src == "feed0" else np.nan})
    D = pd.DataFrame(rows)
    D.to_csv(RES / "probables_vs_actual.csv", index=False)
    print(D.to_string())


def npb_starter_feature(G: pd.DataFrame, L: pd.DataFrame, k_outs: float = 180.0) -> pd.DataFrame:
    """For each NPB game and side: the starter's shrunk prior quality from his starts on EARLIER dates only
    (same-season and previous seasons, older starts down-weighted 0.6 per season), relative to the league:
      sp_ra = shrunk earned runs per 27 outs minus league; sp_fip = shrunk (13 HR + 3 (BB+HBP) - 2 K) per 27 outs minus
      league; sp_len = shrunk outs per start minus league (how deep he goes, i.e. bullpen exposure)."""
    L = L.merge(G[["gid", "date", "season"]], on="gid").sort_values(["date", "gid"]).reset_index(drop=True)
    L["fipx"] = 13 * L.hr.fillna(0) + 3 * (L.bb.fillna(0) + L.hbp.fillna(0)) - 2 * L.k.fillna(0)
    lg = L.groupby("season").agg(o=("outs", "sum"), er=("er", "sum"), f=("fipx", "sum"), n=("gid", "size"))
    lg_ra = (lg.er / lg.o * 27).to_dict()
    lg_f = (lg.f / lg.o * 27).to_dict()
    lg_len = (lg.o / lg.n).to_dict()
    feats = {}
    for sp, h in L.groupby("sp"):
        d = h.date.to_numpy()
        se = h.season.to_numpy()
        o, er, f = h.outs.to_numpy(float), h.er.to_numpy(float), h.fipx.to_numpy(float)
        for i in range(len(h)):
            prev = d < d[i]
            if prev.any():
                w = 0.6 ** (se[i] - se[prev])
                O, ER, FF, N = (w * o[prev]).sum(), (w * er[prev]).sum(), (w * f[prev]).sum(), w.sum()
            else:
                O = ER = FF = N = 0.0
            y = se[i]
            ra0, f0, len0 = lg_ra.get(y - 1, lg_ra[y]), lg_f.get(y - 1, lg_f[y]), lg_len.get(y - 1, lg_len[y])
            feats[(h.gid.iloc[i], h.side.iloc[i])] = (
                (ER + ra0 / 27 * k_outs) / (O + k_outs) * 27 - ra0,
                (FF + f0 / 27 * k_outs) / (O + k_outs) * 27 - f0,
                (O + len0 * 6) / (N + 6) - len0)
    rows = [{"gid": g, "side": s_, "sp_ra": v[0], "sp_fip": v[1], "sp_len": v[2]} for (g, s_), v in feats.items()]
    return pd.DataFrame(rows)


def npb_value(n_boot: int = 2000):
    """Does the NPB starting pitcher (from the new npb.jp box scores) improve the 17 Dec model's out-of-time run means?
    Same walk-forward Poisson GLM as value(): offset = v1 NPB fold mean x exposure (the v1 model had no NPB
    starters), features = the OPPOSING starter's prior quality. Fit on seasons < Y, score Y."""
    import validate as V
    import edge as E
    d, _ = V.load()
    g = d[d.comp.eq("NPB")]
    f = pd.read_parquet(PRIV0 / "work/folds_final.parquet", columns=["gid", "lam_h", "lam_a"])
    g = g.merge(f, on="gid", how="inner")
    L = pd.read_parquet(OUT / "asia_starter_lines.parquet")
    Fz = npb_starter_feature(g, L)
    for side, opp in (("home", "away"), ("away", "home")):
        x = Fz[Fz.side.eq(opp)].drop(columns="side").rename(columns=lambda c: c if c == "gid" else f"{side}_opp_{c}")
        g = g.merge(x, on="gid", how="left")
    have = g[[c for c in g.columns if "_opp_sp_" in c]].notna().all(axis=1)
    g = g[have].sort_values(["date", "gid"]).reset_index(drop=True)
    seasons = sorted(g.season.unique())
    log("NPB games with both starters' prior features", len(g), "seasons", seasons)
    yh, ya = g.yh.to_numpy(float), g.ya.to_numpy(float)
    m0h, m0a = (g.lam_h * g.exp_h).to_numpy(), (g.lam_a * g.exp_a).to_numpy()
    seas = g.season.to_numpy()
    n = len(g)
    specs = {"S0_level_only": [], "S1_starter_ra": ["sp_ra"], "S2_starter_ra_fip": ["sp_ra", "sp_fip"],
             "S3_starter_ra_fip_len": ["sp_ra", "sp_fip", "sp_len"]}
    first = seasons[0] + 1
    dev = {}
    coefs = []
    for name, fs in specs.items():
        if fs:
            X = np.vstack([np.column_stack([g[f"{s}_opp_{c}"].to_numpy() for c in fs]) for s in ("home", "away")])
        else:
            X = np.zeros((2 * n, 0))
        y, mu, s2 = np.r_[yh, ya], np.r_[m0h, m0a], np.r_[seas, seas]
        mult = np.full(2 * n, np.nan)
        for Y in range(first, 2027):
            tr = s2 < Y  # NPB 2020 was a normal (120-game) season: kept in fitting
            te = s2 == Y
            if not te.any() or not tr.any():
                continue
            b, se = E.poisson_offset_fit(X[tr], y[tr], mu[tr]) if X.shape[1] else (
                np.array([np.log(y[tr].sum() / mu[tr].sum())]), np.array([np.nan]))
            mult[te] = np.exp(b[0] + (X[te] @ b[1:] if X.shape[1] else 0))
            if Y in (2023, 2026):
                coefs += [{"spec": name, "fit_through": Y - 1, "term": t, "coef": c, "se": s_}
                          for t, c, s_ in zip(["intercept"] + fs, b, se)]
        dd = E.pdev(y, mu * mult)
        dev[name] = dd[:n] + dd[n:]
    dev["v1"] = E.pdev(yh, m0h) + E.pdev(ya, m0a)
    rng = np.random.default_rng(7)
    rows = []
    d0 = max(first + 1, 2018)  # at least two seasons of starter history and of fitting before a scored season
    for period, sel in ((f"dev {d0}-2022", (seas >= d0) & (seas <= 2022)), ("test 2023-2026", seas >= 2023)):
        idx = np.flatnonzero(sel & np.isfinite(dev["S0_level_only"]))
        if not len(idx):
            continue
        r = {"period": period, "games": len(idx)}
        for k, v in dev.items():
            r[k] = v[idx].mean() / 2
        rows.append(r)
        boots = rng.integers(0, len(idx), size=(n_boot, len(idx)))
        for a in ("S1_starter_ra", "S2_starter_ra_fip", "S3_starter_ra_fip_len"):
            diff = (dev[a][idx] - dev["S0_level_only"][idx]) / 2
            bs = np.array([diff[bb].mean() for bb in boots])
            rows.append({"period": period, "games": len(idx), "comparison": f"{a} minus S0_level_only",
                         "diff": diff.mean(), "lo95": np.percentile(bs, 2.5), "hi95": np.percentile(bs, 97.5)})
    D = pd.DataFrame(rows)
    D.to_csv(RES / "npb_starter_value_deviance.csv", index=False)
    pd.DataFrame(coefs).to_csv(RES / "npb_starter_value_coefficients.csv", index=False)
    print(D.to_string())
    return D


def compare():
    """One table of the measured value of each new data item (dev and test, with intervals)."""
    rows = []
    D = pd.read_csv(RES / "data_value_deviance.csv")
    for _, r in D[D.comparison.notna()].iterrows():
        rows.append({"item": "MLB weather known the day before (JMA previous-day run, park bearings)", "metric":
                     "Poisson deviance per team-game, runs", "comparison": r.comparison, "period": r.period,
                     "games": r.games, "diff": r["diff"], "lo95": r.lo95, "hi95": r.hi95})
    N = pd.read_csv(RES / "npb_starter_value_deviance.csv")
    for _, r in N[N.comparison.notna()].iterrows():
        rows.append({"item": "NPB starting pitchers (npb.jp box scores)", "metric": "Poisson deviance per team-game, runs",
                     "comparison": r.comparison, "period": r.period, "games": r.games, "diff": r["diff"],
                     "lo95": r.lo95, "hi95": r.hi95})
    out = pd.DataFrame(rows)
    out.to_csv(RES / "improve_data_compare.csv", index=False)
    print(out.round(5).to_string())


if __name__ == "__main__":
    {"weather": weather, "value": value, "probables": probables_summary, "npb": npb_value, "compare": compare}[sys.argv[1]]()
