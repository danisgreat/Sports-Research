"""Basketball beat-the-book round (18 Dec 2026).  Re-runnable:

    python edge.py features      # player-availability features (lagged, injury-report, oracle)   -> private
    python edge.py injuries      # parse NBA official injury-report PDFs                          -> private
    python edge.py lines         # opening + closing lines (SBR archive, ESPN core odds)          -> private
    python edge.py dev           # every choice on games <= 2022-12-31; writes results/edge_dev_*.csv
    python edge.py test          # frozen rule, test years 2023-01-01 .. 2026-12-15, ONCE        -> results/edge_test_*.csv

Owner rule: bookmaker lines/prices are used ONLY to evaluate (which side a rule bets, what it would have returned,
CLV).  They never enter a model input, prior, feature, fit target or the calibration map.
"""
import bisect
import json
import sys
from math import erf, sqrt
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import players as P  # noqa: E402

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball"
EP = PRIV / "edge"
RES = HERE / "results"
DEV_END, TEST_START, TEST_END = "2022-12-31", "2023-01-01", "2026-12-15"
SEED = 20261218
NBA = "Basketball/NBA"


# ------------------------------------------------------------------------------------------------ games
def nba_games(comp=NBA, start="2008-10-01"):
    o = pd.read_parquet(PRIV / "tables/oot_ext.parquet")
    o = o.loc[o.competition.eq(comp) & o.ok & o.gbm_m.notna() & (o.date >= start) & (o.date <= TEST_END)].copy()
    o = o.loc[~o.stage.isin(["PRESEASON"])].reset_index(drop=True)
    o["margin"] = o.hs - o.as_
    o["tot"] = o.hs + o.as_
    o["dev"] = o.date <= DEV_END
    o["test"] = (o.date >= TEST_START) & (o.date <= TEST_END)
    if comp != NBA:
        return o
    b = pd.read_parquet(EP / "box_index.parquet")
    h = b.loc[b.home_away.eq("home")].rename(columns={"team_id": "tid_h"})[["game_id", "tid_h", "t"]]
    a = b.loc[b.home_away.eq("away")].rename(columns={"team_id": "tid_a"})[["game_id", "tid_a"]]
    o = o.merge(h, on="game_id", how="left").merge(a, on="game_id", how="left")
    o["margin"] = o.hs - o.as_
    o["tot"] = o.hs + o.as_
    o["dev"] = o.date <= DEV_END
    o["test"] = (o.date >= TEST_START) & (o.date <= TEST_END)
    return o


def build_features(sets=("lag", "orc"), rep=None):
    d = P.load_boxes("nba")
    d.groupby(["game_id", "team_id"]).agg(home_away=("home_away", "first"), t=("t", "first")).reset_index() \
        .to_parquet(EP / "box_index.parquet", index=False)
    fns = {"lag": lambda row, tm, roster, now, last: {a: (1.0 if a in last else 0.0) for a in roster},
           "orc": lambda row, tm, roster, now, last: {a: (1.0 if a in now else 0.0) for a in roster}}
    if rep is not None:
        fns.update(rep)
    f = P.team_features(d, {k: fns[k] for k in sets})
    return f


# ------------------------------------------------------------------------------------------------ adjustment model
KEYS = ("min", "gs", "pm", "pts")


def attach(o, f, suf):
    """home-minus-away and home-plus-away availability deltas for one information set"""
    cols = [f"D{k}_{suf}" for k in KEYS]
    fh = f[["game_id", "team_id"] + cols].rename(columns={"team_id": "tid_h", **{c: c + "_h" for c in cols}})
    fa = f[["game_id", "team_id"] + cols].rename(columns={"team_id": "tid_a", **{c: c + "_a" for c in cols}})
    x = o[["game_id", "tid_h", "tid_a"]].merge(fh, on=["game_id", "tid_h"], how="left").merge(fa, on=["game_id", "tid_a"], how="left")
    X = {}
    for k in KEYS:
        h, a = x[f"D{k}_{suf}_h"].fillna(0).to_numpy(), x[f"D{k}_{suf}_a"].fillna(0).to_numpy()
        X[f"m_{k}"] = (h - a) / 10.0
        X[f"t_{k}"] = (h + a) / 10.0
    return pd.DataFrame(X, index=o.index)


def ridge(X, y, lam=1.0):
    X = np.asarray(X, float)
    A = X.T @ X + lam * np.eye(X.shape[1])
    return np.linalg.solve(A, X.T @ y)


MARGIN_X = {"min_gs": ["m_min", "m_gs"], "min_pm": ["m_min", "m_pm"], "min_gs_pm": ["m_min", "m_gs", "m_pm"],
            "all": ["m_min", "m_gs", "m_pm", "m_pts"]}
TOTAL_X = {"min_pts": ["t_min", "t_pts"], "min_pts_gs": ["t_min", "t_pts", "t_gs"], "all": ["t_min", "t_gs", "t_pm", "t_pts"]}


def walk_forward_adj(o, X, cols, target, base, years, fit_from=2010, lam=10.0, Xpred=None):
    """year-by-year refit (each 1 Jan) of residual = target - base on earlier years' games; returns the adjusted
    forecast for `years` (out of time) and the coefficients by year"""
    yr = o.date.str[:4].astype(int).to_numpy()
    res = (o[target] - o[base]).to_numpy()
    adj = np.full(len(o), np.nan)
    coefs = {}
    for y in years:
        tr = (yr < y) & (yr >= fit_from) & np.isfinite(res)
        b = ridge(X.loc[tr, cols], res[tr], lam)
        coefs[y] = b
        te = yr == y
        adj[te] = (X if Xpred is None else Xpred).loc[te, cols].to_numpy() @ b
    return adj, coefs


# ------------------------------------------------------------------------------------------------ probabilities
def Phi(x):
    x = np.asarray(x, float)
    from scipy.special import ndtr
    return ndtr(x)


def p_over(mu, sd, k, s=1.0):
    """P(X > k | X != k) for an integer-valued X ~ round(N(mu, sd)); s = calibration scale on the z-score.
    Returns (p, p_push)."""
    mu, sd, k = np.asarray(mu, float), np.asarray(sd, float), np.asarray(k, float)
    integer = np.isfinite(k) & (np.floor(k) == k)
    up = 1 - Phi(s * (k + 0.5 - mu) / sd)
    lo = 1 - Phi(s * (k - 0.5 - mu) / sd)
    half = 1 - Phi(s * (k - mu) / sd)
    push = np.where(integer, lo - up, 0.0)
    p = np.where(integer, up / np.maximum(1 - push, 1e-9), half)
    return p, push


def yearly_sd(o, col_pred, col_true, years, back=3):
    yr = o.date.str[:4].astype(int).to_numpy()
    r = (o[col_true] - o[col_pred]).to_numpy()
    sd = np.full(len(o), np.nan)
    for y in years:
        tr = (yr < y) & (yr >= y - back) & np.isfinite(r)
        sd[yr == y] = np.sqrt(np.mean(r[tr] ** 2))
    return sd


def calib_scale(o, mu_col, sd_col, true_col, own_line_col, years, back=4):
    """Scale s on the z-score fitted by log loss on earlier years at the model's OWN reference line (the current
    approach's forecast, rounded to x.5) - no book line involved."""
    yr = o.date.str[:4].astype(int).to_numpy()
    S = {}
    grid = np.arange(0.40, 1.201, 0.01)
    for y in years:
        tr = (yr < y) & (yr >= y - back) & np.isfinite(o[mu_col]) & np.isfinite(o[sd_col])
        t = o.loc[tr]
        if len(t) < 100:
            S[y] = 1.0
            continue
        k = np.floor(t[own_line_col]) + 0.5
        yv = (t[true_col] > k).astype(float).to_numpy()
        best = None
        for s in grid:
            p, _ = p_over(t[mu_col], t[sd_col], k, s)
            p = np.clip(p, 1e-6, 1 - 1e-6)
            ll = -np.mean(yv * np.log(p) + (1 - yv) * np.log(1 - p))
            if best is None or ll < best[0]:
                best = (ll, s)
        S[y] = best[1]
    return S


# ------------------------------------------------------------------------------------------------ travel
ARENA = {  # franchise key -> (lat, lon, utc offset in winter)
    "ATL": (33.757, -84.396, -5), "BOS": (42.366, -71.062, -5), "BKN": (40.683, -73.976, -5), "CHA": (35.225, -80.839, -5),
    "CHI": (41.881, -87.674, -6), "CLE": (41.496, -81.688, -5), "DAL": (32.790, -96.810, -6), "DEN": (39.749, -105.008, -7),
    "DET": (42.341, -83.055, -5), "GSW": (37.768, -122.388, -8), "HOU": (29.751, -95.362, -6), "IND": (39.764, -86.156, -5),
    "LAC": (34.043, -118.267, -8), "LAL": (34.043, -118.267, -8), "MEM": (35.138, -90.051, -6), "MIA": (25.781, -80.188, -5),
    "MIL": (43.045, -87.917, -6), "MIN": (44.979, -93.276, -6), "NOP": (29.949, -90.082, -6), "NYK": (40.751, -73.993, -5),
    "OKC": (35.463, -97.515, -6), "ORL": (28.539, -81.384, -5), "PHI": (39.901, -75.172, -5), "PHX": (33.446, -112.071, -7),
    "POR": (45.532, -122.667, -8), "SAC": (38.580, -121.500, -8), "SAS": (29.427, -98.438, -6), "TOR": (43.643, -79.379, -5),
    "UTA": (40.768, -111.901, -7), "WAS": (38.898, -77.021, -5)}


def travel(o):
    """pre-game schedule features: km travelled since the previous game, time-zone shift, altitude venue.
    Neutral/foreign venues (Mexico City, Paris, London ...) use the home team's arena (unknown venue)."""
    import lines as L
    o = o.copy()
    o["hk"], o["ak"] = o.home.map(L.key), o.away.map(L.key)
    rows = []
    for side in ("h", "a"):
        x = o[["game_id", "date", "t", "hk", "ak"]].copy()
        x["team"] = x["hk"] if side == "h" else x["ak"]
        x["side"] = side
        rows.append(x)
    x = pd.concat(rows).dropna(subset=["team", "hk"]).sort_values(["team", "t", "game_id"])
    loc = x.hk.map(lambda k: ARENA.get(k, (np.nan, np.nan, np.nan)))
    x["lat"], x["lon"], x["tz"] = [loc.str[i] for i in range(3)]
    g = x.groupby("team")
    plat, plon, ptz = g.lat.shift(1), g.lon.shift(1), g.tz.shift(1)
    R = 6371.0
    la1, lo1, la2, lo2 = map(np.radians, (plat, plon, x.lat, x.lon))
    dkm = 2 * R * np.arcsin(np.sqrt(np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2))
    x["km"] = dkm.fillna(0) / 1000.0
    x["tzs"] = (x.tz - ptz).fillna(0)
    out = o[["game_id"]].copy()
    for side in ("h", "a"):
        y = x.loc[x.side.eq(side), ["game_id", "km", "tzs"]].rename(columns={"km": f"km_{side}", "tzs": f"tz_{side}"})
        out = out.merge(y, on="game_id", how="left")
    out = out.fillna(0)
    alt = o.hk.isin(["DEN", "UTA"]).astype(float).to_numpy()
    return pd.DataFrame({"m_km": (out.km_h - out.km_a).to_numpy(), "t_km": (out.km_h + out.km_a).to_numpy(),
                         "m_tz": (out.tz_h.abs() - out.tz_a.abs()).to_numpy(), "t_alt": alt,
                         "m_east": (-out.tz_a).to_numpy()}, index=o.index)


# ------------------------------------------------------------------------------------------------ variants
YEARS = range(2012, 2027)
LOG = []          # development comparison log (multiple-comparison count)


def add_variant(o, name, Xm, Xt, cols_m, cols_t, lam=10.0, Xpred=None):
    am, cm = walk_forward_adj(o, Xm, cols_m, "margin", "gbm_m", YEARS, lam=lam, Xpred=Xpred)
    at, ct = walk_forward_adj(o, Xt, cols_t, "tot", "gbm_t", YEARS, lam=lam, Xpred=Xpred)
    o[f"mu_m_{name}"] = o.gbm_m + am
    o[f"mu_t_{name}"] = o.gbm_t + at
    return cm, ct


def finish_variant(o, name):
    o[f"sd_m_{name}"] = yearly_sd(o, f"mu_m_{name}", "margin", YEARS)
    o[f"sd_t_{name}"] = yearly_sd(o, f"mu_t_{name}", "tot", YEARS)
    sm = calib_scale(o, f"mu_m_{name}", f"sd_m_{name}", "margin", "base_m", YEARS)
    st = calib_scale(o, f"mu_t_{name}", f"sd_t_{name}", "tot", "base_t", YEARS)
    yr = o.date.str[:4].astype(int)
    o[f"s_m_{name}"] = yr.map(sm)
    o[f"s_t_{name}"] = yr.map(st)
    return sm, st


def mae_dev(o, name):
    d = o.loc[o.dev & (o.date >= "2012-01-01")]
    return float((d.margin - d[f"mu_m_{name}"]).abs().mean()), float((d.tot - d[f"mu_t_{name}"]).abs().mean())


# ------------------------------------------------------------------------------------------------ betting evaluation
def wilson(k, n, z=1.96):
    if n == 0:
        return np.nan, np.nan
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def bets_frame(g, name, when, calibrated=True):
    """one row per (game, family) where the line exists: model side vs the `when` line (open/close), outcome, price,
    and the line at the other time for CLV"""
    rows = []
    sm = g[f"s_m_{name}"].to_numpy() if calibrated else np.ones(len(g))
    st = g[f"s_t_{name}"].to_numpy() if calibrated else np.ones(len(g))
    sp = g[f"sp_{when}"].to_numpy(float)
    ph, push = p_over(g[f"mu_m_{name}"], g[f"sd_m_{name}"], -sp, sm)     # home covers: margin > -sp
    side_h = ph >= 0.5
    pr = np.where(side_h, ph, 1 - ph)
    res = np.sign(g.margin.to_numpy() + sp)                               # +1 home covers, -1 away, 0 push
    win = np.where(res == 0, np.nan, np.where(side_h, res > 0, res < 0).astype(float))
    dec = np.where(side_h, g[f"dec_h_{when}"], g[f"dec_a_{when}"])
    other = "close" if when == "open" else "open"
    spo = g[f"sp_{other}"].to_numpy(float)
    # CLV in points for the side bet at `when` vs the closing line: home side gets sp; better if sp_open > sp_close
    clv = np.where(side_h, sp - g.sp_close.to_numpy(float), g.sp_close.to_numpy(float) - sp) if when == "open" else np.nan
    rows.append(pd.DataFrame({"game_id": g.game_id, "date": g.date, "family": "HANDICAP", "p": pr, "push_p": push,
                              "win": win, "dec": dec, "clv": clv, "line": sp, "ok": np.isfinite(sp)}))
    tl = g[f"to_{when}"].to_numpy(float)
    po, pu = p_over(g[f"mu_t_{name}"], g[f"sd_t_{name}"], tl, st)
    side_o = po >= 0.5
    pr = np.where(side_o, po, 1 - po)
    res = np.sign(g.tot.to_numpy() - tl)
    win = np.where(res == 0, np.nan, np.where(side_o, res > 0, res < 0).astype(float))
    dec = np.where(side_o, g[f"dec_o_{when}"], g[f"dec_u_{when}"])
    clv = np.where(side_o, g.to_close.to_numpy(float) - tl, tl - g.to_close.to_numpy(float)) if when == "open" else np.nan
    rows.append(pd.DataFrame({"game_id": g.game_id, "date": g.date, "family": "TOTAL", "p": pr, "push_p": pu,
                              "win": win, "dec": dec, "clv": clv, "line": tl, "ok": np.isfinite(tl)}))
    b = pd.concat(rows, ignore_index=True)
    return b.loc[b.ok & np.isfinite(b.p)].drop(columns="ok")


def summarize(b, tau, B=2000, seed=SEED, label=""):
    x = b.loc[b.p - 0.5 >= tau]
    dec = x.loc[x.win.notna()]
    n, k = len(dec), int(dec.win.sum())
    ret = np.where(x.win.isna(), 0.0, np.where(x.win == 1, x.dec - 1, -1.0))
    lo, hi = wilson(k, n)
    # game bootstrap of the mean return per bet
    rng = np.random.default_rng(seed)
    if len(x):
        gid = pd.factorize(x.game_id)[0]
        G = gid.max() + 1
        sums = np.bincount(gid, weights=ret, minlength=G)
        cnts = np.bincount(gid, minlength=G)
        bs = []
        for _ in range(B):
            w = np.bincount(rng.integers(0, G, G), minlength=G)
            bs.append((w * sums).sum() / max((w * cnts).sum(), 1))
        rlo, rhi = np.percentile(bs, [2.5, 97.5])
    else:
        rlo = rhi = np.nan
    clv = x.clv.dropna()
    return {"label": label, "tau": tau, "bets": len(x), "decided": n, "wins": k, "hit": k / n if n else np.nan,
            "wilson_lo": lo, "wilson_hi": hi, "roi": ret.mean() if len(x) else np.nan, "roi_lo": rlo, "roi_hi": rhi,
            "clv_n": len(clv), "clv_pos": (clv > 0).mean() if len(clv) else np.nan,
            "clv_neg": (clv < 0).mean() if len(clv) else np.nan, "clv_mean_pts": clv.mean() if len(clv) else np.nan}


# ------------------------------------------------------------------------------------------------ injury-report sets
def rep_maps(a, d):
    """a: parsed injury reports; d: player boxes.  Returns {kind: {(date, team_id): {athlete_id: w_avail}}} and a
    match-rate table.  Names are matched within the listed team's players of that season (normalized names)."""
    import injury as I
    d = d.copy()
    d["nname"] = d.athlete_display_name.map(I.norm_name)
    d["tname"] = d.team_display_name.astype(str)
    season_of = d.groupby("date").season.first()
    # team name -> team_id (most frequent pairing)
    tmap = d.groupby("tname").team_id.agg(lambda s: s.value_counts().index[0]).to_dict()
    tmap.update({"LA Clippers": tmap.get("LA Clippers", tmap.get("Los Angeles Clippers"))})
    names = d.groupby(["season", "team_id", "nname"]).athlete_id.first()
    names_any = d.groupby(["season", "nname"]).athlete_id.agg(lambda s: s.iloc[-1])
    tip = d.groupby(["date", "team_id"]).t.first()
    out = {"eve": {}, "day": {}}
    listed = {}
    stats = []
    for kind in ("eve", "day"):
        x = a.loc[a.kind.eq(kind)]
        hit = miss = late = 0
        for r in x.itertuples(index=False):
            tid = tmap.get(r.team)
            se = season_of.get(r.date)
            if tid is None or se is None:
                miss += 1
                continue
            if kind == "day":
                tt = tip.get((r.date, tid))
                if tt is not None and pd.notna(tt):
                    issued_utc = pd.Timestamp(r.issued).tz_localize("America/New_York").tz_convert("UTC")
                    if issued_utc >= tt:
                        late += 1
                        continue
            aid = names.get((se, tid, r.nname))
            if aid is None:
                aid = names_any.get((se, r.nname))
            if aid is None:
                miss += 1
                continue
            hit += 1
            out[kind].setdefault((r.date, tid), {})[aid] = r.w_avail
            listed.setdefault(aid, set()).add(r.date)
        stats.append({"kind": kind, "matched": hit, "unmatched": miss, "dropped_after_tip": late})
    out["listed"] = {k: sorted(v) for k, v in listed.items()}
    return out, pd.DataFrame(stats)


def rep_fns(maps, lagfn):
    def mk(kind):
        def fn(row, tm, roster, now, last):
            m = maps[kind].get((row.date, tm))
            if m is None and kind == "day":
                m = maps["eve"].get((row.date, tm))
            if m is None:
                return lagfn(row, tm, roster, now, last)          # team absent from the snapshot: lagged rule
            out = {}
            for p in roster:
                if p in m:
                    out[p] = m[p]
                elif p in last:
                    out[p] = 1.0                                  # played last game, not on the report
                else:
                    # missed the last game and is not on today's report: back from a listed injury (listed on an
                    # earlier report within 10 days) -> available; otherwise (coach's decision, waived, gone) -> not
                    ds = maps["listed"].get(p, [])
                    i = bisect.bisect_left(ds, row.date)
                    out[p] = 1.0 if i > 0 and (pd.Timestamp(row.date) - pd.Timestamp(ds[i - 1])).days <= 10 else 0.0
            return out
        return fn
    return {"rep_eve": mk("eve"), "rep_day": mk("day")}


# ------------------------------------------------------------------------------------------------ pipeline
REP_START = "2021-10-19"          # first official injury-report snapshots fetched
TAUS = (0.0, 0.03, 0.05, 0.08, 0.10)
VARIANTS = ("base", "lag", "rep_eve", "rep_day")
BETTABLE_AT = {"base": ("open", "close"), "lag": ("open", "close"),
               # the 8:30 PM ET eve report is issued around when openers appear; the 5:30 PM game-day report is
               # issued after the open, so it is tested against the CLOSING line only
               "rep_eve": ("open", "close"), "rep_day": ("close",)}


def cmd_features():
    import injury as I
    d = P.load_boxes("nba")
    d.groupby(["game_id", "team_id"]).agg(home_away=("home_away", "first"), t=("t", "first")).reset_index() \
        .to_parquet(EP / "box_index.parquet", index=False)
    a = pd.read_parquet(EP / "injury_reports.parquet")
    maps, st = rep_maps(a, d)
    st.to_csv(RES / "edge_injury_match.csv", index=False)
    lagfn = lambda row, tm, roster, now, last: {x: (1.0 if x in last else 0.0) for x in roster}
    fns = {"lag": lagfn, "orc": lambda row, tm, roster, now, last: {x: (1.0 if x in now else 0.0) for x in roster}}
    fns.update(rep_fns(maps, lagfn))
    f = P.team_features(d, fns)
    f.to_parquet(EP / "team_features.parquet", index=False)
    return f, st


def assemble():
    o = nba_games()
    f = pd.read_parquet(EP / "team_features.parquet")
    X = {s: attach(o, f, s) for s in ("lag", "orc", "rep_eve", "rep_day")}
    early = (o.date < REP_START).to_numpy()
    o["mu_m_base"], o["mu_t_base"] = o.gbm_m, o.gbm_t
    cm, ct = {}, {}
    cm["lag"], ct["lag"] = add_variant(o, "lag", X["lag"], X["lag"], MCOLS, TCOLS)
    for s in ("rep_eve", "rep_day"):
        # coefficients: learned from ACTUAL availability before the reports exist, from the report afterwards;
        # applied to the report-based availability (each refit uses earlier years only)
        Xf = X[s].copy()
        Xf.loc[early] = X["orc"].loc[early].to_numpy()
        # predictions always use the report-based set (before the reports exist it falls back to the lagged rule)
        cm[s], ct[s] = add_variant(o, s, Xf, Xf, MCOLS, TCOLS, Xpred=X[s])
    cm["orc"], ct["orc"] = add_variant(o, "orc", X["orc"], X["orc"], MCOLS, TCOLS)
    for v in VARIANTS + ("orc",):
        finish_variant(o, v)
    coef = pd.DataFrame([{"variant": v, "year": y, "family": fam, **dict(zip(cols, b))}
                         for v in cm for fam, C, cols in (("margin", cm, MCOLS), ("total", ct, TCOLS))
                         for y, b in C[v].items()])
    o.to_parquet(EP / "games_variants.parquet", index=False)
    return o, coef


MCOLS = ["m_min", "m_gs"]                 # chosen on development years (players.py docstring, REPORT_EDGE.md)
TCOLS = ["t_min", "t_pts", "t_gs"]


def point_metrics(o, mask, label):
    rows = []
    d = o.loc[mask]
    for v in VARIANTS + ("orc",):
        rows.append({"period": label, "variant": v, "games": len(d),
                     "margin_mae": (d.margin - d[f"mu_m_{v}"]).abs().mean(),
                     "total_mae": (d.tot - d[f"mu_t_{v}"]).abs().mean()})
    return rows


def lines_for(o, period):
    import lines as L
    out = []
    s = L.parse_sbr()
    J = L.join_sbr(o, s)
    J["src"] = "SBR"
    out.append(J)
    e = L.parse_espn()
    if len(e):
        c = L.consensus(e)
        c = c.loc[c.league.eq("nba")].drop(columns=["league", "event"])
        out.append(c)
    J = pd.concat(out, ignore_index=True)
    # one source per game: SBR (original archive) first where both exist
    J = J.sort_values("src", key=lambda s: s.map({"SBR": 0, "ESPN": 1})).drop_duplicates("game_id")
    # data-quality rule (set on development years): an opener 10+ points from the close on the total, or 8+ on the
    # spread, is treated as a recording error and dropped (SBR holds typos such as a 1763-point move)
    bad_t = (J.to_open - J.to_close).abs() >= 10
    bad_s = (J.sp_open - J.sp_close).abs() >= 8
    J.loc[bad_t, "to_open"] = np.nan
    J.loc[bad_s, "sp_open"] = np.nan
    g = o.merge(J, on="game_id")
    if period == "dev":
        return g.loc[g.dev & (g.date >= "2012-01-01")]
    return g.loc[g.test]


def rule_grid(g, label, B=1000):
    rows = []
    for v in VARIANTS:
        for when in BETTABLE_AT[v]:
            gg = g.loc[g[f"sp_{when}"].notna() | g[f"to_{when}"].notna()]
            if v.startswith("rep"):
                gg = gg.loc[gg.date >= REP_START]
            if not len(gg):
                continue
            b = bets_frame(gg, v, when)
            for fam in ("HANDICAP", "TOTAL"):
                for tau in TAUS:
                    r = summarize(b.loc[b.family.eq(fam)], tau, B=B, label=label)
                    rows.append({"variant": v, "price": when, "family": fam, **r})
    return pd.DataFrame(rows)


def market_vs_model(g, v="lag"):
    """Brier of P(home wins): the market's de-vigged closing moneyline vs the model, same games"""
    ok = g.ml_h_close.notna() & g.ml_a_close.notna() & (g.ml_h_close > 1) & (g.ml_a_close > 1)
    x = g.loc[ok]
    qh, qa = 1 / x.ml_h_close, 1 / x.ml_a_close
    pm = qh / (qh + qa)
    p, _ = p_over(x[f"mu_m_{v}"], x[f"sd_m_{v}"], np.zeros(len(x)), x[f"s_m_{v}"])
    y = (x.margin > 0).astype(float)
    return {"games": int(ok.sum()), "brier_market_close_ml": float(((pm - y) ** 2).mean()),
            "brier_model": float(((p - y) ** 2).mean()),
            "spread_mae_close": float((x.margin + x.sp_close).abs().mean()),
            "spread_mae_open": float((x.margin + x.sp_open).abs().mean()) if x.sp_open.notna().any() else np.nan,
            "model_margin_mae": float((x.margin - x[f"mu_m_{v}"]).abs().mean())}


# ------------------------------------------------------------------------------------------------ NBL / WNBA
LG = {"Basketball/NBL": "nbl", "Basketball/WNBA": "wnba"}


def minor(comp):
    """base model only (no player data for the NBL; WNBA player features not built this round).  Lines: ESPN core
    open/close (the NBL carries ESPN BET only).  No development-year lines worth the name exist (NBL: Oct-Dec
    2022), so the rule is fixed in advance as the NBA's frozen threshold, both families, open and close."""
    import lines as L
    o = nba_games(comp, start="2005-01-01")
    yrs = range(2012, 2027)
    o["mu_m_base"], o["mu_t_base"] = o.gbm_m, o.gbm_t
    o["sd_m_base"] = yearly_sd(o, "mu_m_base", "margin", yrs, back=6)
    o["sd_t_base"] = yearly_sd(o, "mu_t_base", "tot", yrs, back=6)
    sm = calib_scale(o, "mu_m_base", "sd_m_base", "margin", "base_m", yrs, back=6)
    st = calib_scale(o, "mu_t_base", "sd_t_base", "tot", "base_t", yrs, back=6)
    yr = o.date.str[:4].astype(int)
    o["s_m_base"], o["s_t_base"] = yr.map(sm), yr.map(st)
    e = L.parse_espn()
    c = L.consensus(e.loc[e.league.eq(LG[comp])]).drop(columns=["league", "event"])
    g = o.merge(c, on="game_id")
    bad_t = (g.to_open - g.to_close).abs() >= 10
    bad_s = (g.sp_open - g.sp_close).abs() >= 8
    g.loc[bad_t, "to_open"] = np.nan
    g.loc[bad_s, "sp_open"] = np.nan
    return o, g


# ------------------------------------------------------------------------------------------------ commands
FROZEN = RES / "edge_frozen_rule.json"


def cmd_dev():
    o, coef = assemble()
    RES.mkdir(exist_ok=True)
    coef.to_csv(RES / "edge_coefficients.csv", index=False)
    pm = pd.DataFrame(point_metrics(o, o.dev & (o.date >= "2012-01-01"), "dev_2012_2022")
                      + point_metrics(o, o.dev & (o.date >= REP_START), "dev_since_reports"))
    pm.to_csv(RES / "edge_dev_point_metrics.csv", index=False)
    g = lines_for(o, "dev")
    R = rule_grid(g, "dev", B=1000)
    R.to_csv(RES / "edge_dev_rules.csv", index=False)
    mk = market_vs_model(g, "lag")
    json.dump(mk, open(RES / "edge_dev_market.json", "w"), indent=1)
    print(pm.round(4).to_string())
    print(R[["variant", "price", "family", "tau", "bets", "hit", "wilson_lo", "roi", "roi_lo", "roi_hi", "clv_pos",
             "clv_neg", "clv_mean_pts"]].round(4).to_string())
    print(mk)
    return o, g, R


def cmd_test():
    rule = json.load(open(FROZEN))
    o = pd.read_parquet(EP / "games_variants.parquet")
    g = lines_for(o, "test")
    v, when, fam, tau = rule["variant"], rule["price"], rule["family"], rule["tau"]
    b = bets_frame(g, v, when)
    prim = summarize(b.loc[b.family.eq(fam)], tau, B=20000, label="TEST_frozen")
    prim.update({k: rule[k] for k in ("variant", "price", "family")})
    # secondary: the whole grid on test years, descriptive only (never used to choose anything)
    R = rule_grid(g, "test_descriptive", B=2000)
    R.to_csv(RES / "edge_test_rules_descriptive.csv", index=False)
    pd.DataFrame([prim]).to_csv(RES / "edge_test_frozen.csv", index=False)
    mk = market_vs_model(g, v)
    tm = {"games_with_open_total": int(g.to_open.notna().sum()), "games_with_close_total": int(g.to_close.notna().sum()),
          "total_mae_close": float((g.tot - g.to_close).abs().mean()), "total_mae_open": float((g.tot - g.to_open).abs().mean()),
          "model_total_mae_same_games": float((g.loc[g.to_close.notna(), "tot"] - g.loc[g.to_close.notna(), f"mu_t_{v}"]).abs().mean())}
    mk.update(tm)
    json.dump(mk, open(RES / "edge_test_market.json", "w"), indent=1)
    pm = pd.DataFrame(point_metrics(o, o.test, "test_2023_2026"))
    pm.to_csv(RES / "edge_test_point_metrics.csv", index=False)
    print(prim)
    print(mk)
    print(pm.round(4).to_string())
    return g, prim, R


def cmd_minor():
    """NBL and WNBA: rule fixed in advance (NBA frozen threshold 0.05, base model, both families, open and close);
    development rows (to 2022) shown separately, test years once."""
    rule = json.load(open(FROZEN))
    tau = rule["tau"]
    rows = []
    for comp in LG:
        o, g = minor(comp)
        # NBL hint (37 of 47 owner-logged picks) came from July-December 2026 games, so the NBL test years are also
        # reported without them: 2023-01-01..2026-06-30 is untouched by the hint.
        untouched = g.test & (g.date < "2026-07-01")
        hint_era = g.test & (g.date >= "2026-07-01")
        for period, m in (("dev", g.dev), ("test", g.test), ("test_before_2026_07", untouched),
                          ("test_from_2026_07", hint_era)):
            gg = g.loc[m]
            for when in ("open", "close"):
                x = gg.loc[gg[f"sp_{when}"].notna() | gg[f"to_{when}"].notna()]
                if not len(x):
                    continue
                b = bets_frame(x, "base", when)
                for fam in ("HANDICAP", "TOTAL"):
                    r = summarize(b.loc[b.family.eq(fam)], tau, B=20000 if period.startswith("test") else 2000,
                                  label=period)
                    rows.append({"competition": comp, "price": when, "family": fam, "games": len(x), **r})
        t = g.loc[g.test]
        mk = {"competition": comp, "games_with_lines": len(t),
              "spread_mae_close": float((t.margin + t.sp_close).abs().mean()),
              "spread_mae_open": float((t.margin + t.sp_open).abs().mean()),
              "model_margin_mae": float((t.margin - t.mu_m_base).abs().mean()),
              "total_mae_close": float((t.tot - t.to_close).abs().mean()),
              "total_mae_open": float((t.tot - t.to_open).abs().mean()),
              "model_total_mae": float((t.tot - t.mu_t_base).abs().mean())}
        ok = t.ml_h_close.notna() & t.ml_a_close.notna()
        if ok.any():
            x = t.loc[ok]
            qh, qa = 1 / x.ml_h_close, 1 / x.ml_a_close
            p, _ = p_over(x.mu_m_base, x.sd_m_base, np.zeros(len(x)), x.s_m_base)
            y = (x.margin > 0).astype(float)
            mk.update({"ml_games": int(ok.sum()), "brier_market_close_ml": float(((qh / (qh + qa) - y) ** 2).mean()),
                       "brier_model": float(((p - y) ** 2).mean())})
        rows.append({"competition": comp, "label": "market_reference", **mk})
    R = pd.DataFrame(rows)
    R.to_csv(RES / "edge_minor_leagues.csv", index=False)
    print(R.round(4).to_string())
    return R


if __name__ == "__main__":
    import injury as I
    c = sys.argv[1]
    if c == "injuries":
        I.parse_all()
    elif c == "features":
        print(cmd_features()[1])
    elif c == "dev":
        cmd_dev()
    elif c == "test":
        cmd_test()
    elif c == "minor":
        cmd_minor()
