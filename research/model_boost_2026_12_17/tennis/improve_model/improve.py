"""Tennis improvement round (18 December 2026), MODEL agent: a walk-forward correction layer ("v3") on top of the
best model's base (full_ixcal refitted with the round-label fix), replacing the frozen 2016-2022 v2 layer.

Run order (private outputs in ~/sports_private_data/model_boost_2026_12_17/tennis/improve_model/; one process,
OMP_NUM_THREADS=1):
  python3 -I improve.py build     # frame: base_qf fold predictions + v2 schedule features + stage-1 features
  python3 -I improve.py dev       # development: walk-forward 2018-2022 (each year fitted on 2016..y-1), first variants
  python3 -I improve.py dev2      # the rank variant added later (counted)
  python3 -I improve.py datafeat  # the DATA agent's per-match facts for every frame row
  python3 -I improve.py dev3      # the variant using them (counted)
  python3 -I improve.py freeze    # selection rule (fixed in choose() before dev was run) -> results/improve_frozen.json
  python3 -I improve.py test      # test years 2023-01-01..2026-12-15 touched once: v3 vs best (validate_best's scoring)
  python3 -I improve.py live      # the live fit (all rows known by 15 Dec 2026) -> params_improved.json, ranks_2026.csv.gz, recent_log.csv.gz

What the layer is: one logistic correction per market on (match, threshold) rows, logit(p_base) as offset, as in
../edge but
  * refitted every 1 January on all earlier held-out base predictions (2016..y-1, results known by 1 January),
    instead of frozen on 2016-2022;
  * slopes by tour x tier (8 groups) and a curvature term per tier (calibration near the line by tier);
  * rating-uncertainty interactions: the base logit is shrunk or stretched by how much each player's ratings rest on
    (matches overall, on this surface, with serve statistics; time since the last known result; surface unknown);
  * match-length shape for totals: an intercept for every (tier, best-of, threshold) and the distance of the
    threshold from the base mean total; for margins only odd functions of (threshold - mean margin), so the
    correction stays antisymmetric in the two players;
  * optionally lagged stage-1 rating features the base already uses (residual check).
Selection on development years only; the test years are scored once with validate_best's own entries and scoring.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from datetime import date
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
TENNIS = HERE.parent
for _p in (str(TENNIS), str(TENNIS / "edge"), str(TENNIS / "best")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

ORIG = Path.home() / "sports_private_data/model_boost_2026_12_17/tennis"
PRIV = ORIG / "improve_model"
RES = HERE / "results"
DEV_YEARS = [2018, 2019, 2020, 2021, 2022]
TEST_YEARS = [2023, 2024, 2025, 2026]
TEST_END = date(2026, 12, 15).toordinal()
MGRID = [k + 0.5 for k in range(-7, 7)]
TGRID = {3: [k + 0.5 for k in range(17, 27)], 5: [k + 0.5 for k in range(31, 45)]}
GROUPS = ["ITF/UTR", "Challenger/125", "Tour", "Slam main"]
S1 = ["elo_diff", "gelo_diff", "elo_all_diff", "sr_diff", "sr_sum", "gps_sum", "tbr_sum", "ln_n_a", "ln_n_b",
      "ln_nst_a", "ln_nst_b", "ln_ns_a", "ln_ns_b", "rest_a", "rest_b", "ctx_sv", "ctx_gps", "ctx_tbr"]
SCHED = ["g_prev", "tb_prev", "dec_prev", "g7", "n7", "n14", "lnrest", "layoff", "ret60", "unk_win", "unk_gs", "n_unk",
         "sv_dev", "rt_dev"]
SCALE = {"g_prev": 10.0, "tb_prev": 1.0, "dec_prev": 1.0, "g7": 30.0, "n7": 2.0, "n14": 3.0, "lnrest": 1.0,
         "layoff": 1.0, "ret60": 1.0, "unk_win": 1.0, "unk_gs": 0.2, "n_unk": 2.0, "sv_dev": 0.2, "rt_dev": 0.2}
CLIP = {"g_prev": 70, "g7": 150, "n7": 7, "n14": 10, "n_unk": 10, "unk_win": 4, "unk_gs": 2}

# Variants tried (every one is counted in the report). v2wf = the edge round's cal_all layer refitted walk-forward.
VARIANTS = {
    "v2wf": dict(tx=False, nl=False, unc=False, pos=False, s1=False),
    "unc": dict(tx=False, nl=False, unc=True, pos=False, s1=False),
    "shape": dict(tx=False, nl=True, unc=False, pos=True, s1=False),
    "tier": dict(tx=True, nl=False, unc=False, pos=False, s1=False),
    "all": dict(tx=True, nl=True, unc=True, pos=True, s1=False),
    "all_s1": dict(tx=True, nl=True, unc=True, pos=True, s1=True),
}
# Added after the first development pass had started (counted in the report): official ranking at the tournament
# start (published before the event; Sackmann / TennisMyLife rows), log-rank gap with missing indicators.
VARIANTS_R2 = {
    "all_s1_rank": dict(tx=True, nl=True, unc=True, pos=True, s1=True, rank=True),
}
VARIANTS.update(VARIANTS_R2)
# Added once the DATA agent's features.py appeared (../improve_data; counted): its new per-match facts (retirement /
# walkover signals, surface and indoor switches, consecutive weeks played, minutes in the last 7 days, indoor/carpet).
VARIANTS_R3 = {
    "all_s1_rank_data": dict(tx=True, nl=True, unc=True, pos=True, s1=True, rank=True, data=True),
}
VARIANTS.update(VARIANTS_R3)
DATA_NEW = ["ret_prev", "wo_prev", "opp_ret_prev", "ret_recent", "ret365", "surf_switch", "indoor_switch",
            "weeks_streak", "min7"]
DATA_SC = {"ret365": 2.0, "weeks_streak": 4.0, "min7": 120.0}
REFERENCE = "v2wf"
L2 = 1e-4


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def sig(x):
    return 1.0 / (1.0 + np.exp(-x))


# ------------------------------------------------------------------------------------------------ frame
def build():
    t0 = time.time()
    PRIV.mkdir(parents=True, exist_ok=True)
    fx = pd.read_parquet(ORIG / "best/fold_pred_full_ixcal.parquet")
    org = pd.read_parquet(ORIG / "fold_pred_full_ixcal.parquet")
    assert (org.row_id.to_numpy() == fx.row_id.to_numpy()).all()
    ed = pd.read_parquet(ORIG / "edge/frame.parquet")
    assert (ed.row_id.to_numpy() == fx.row_id.to_numpy()).all()
    info = pd.read_parquet(ORIG / "best/scen_info.parquet").set_index("row_id").loc[fx.row_id]
    X = np.load(ORIG / "features.npy")
    rows = pd.read_parquet(ORIG / "features_rows.parquet").row_id.to_numpy()
    pos = pd.Series(np.arange(len(rows)), index=rows).loc[fx.row_id].to_numpy()
    fr = pd.DataFrame({"row_id": fx.row_id.to_numpy(), "year": fx.year.to_numpy()})
    for c in fx.columns:
        if c.startswith("full_ixcal_"):
            fr["b_" + c[len("full_ixcal_"):]] = fx[c].to_numpy()      # base_qf (what best uses)
            fr["o_" + c[len("full_ixcal_"):]] = org[c].to_numpy()     # committed base (validate_best's entry band)
    for c in ["tour", "surface", "best_of", "ga", "gb", "day_ord", "known_ord", "lg"] + \
             [f"{s}_{c}" for s in "ab" for c in SCHED]:
        fr[c if c != "lg" else "lg_orig"] = ed[c].to_numpy()
    import model as M
    fr["lg"] = info.level_fixed.map(M.LEVEL_GROUP).fillna(1).astype(int).to_numpy()
    fr["qual"] = info.qual.to_numpy()
    s1 = pd.DataFrame({"s1_" + k: X[pos, i] for i, k in enumerate(M.FEATURES)})
    tb = pd.read_parquet(ORIG / "table.parquet", columns=["row_id", "a_rank", "b_rank"]).set_index("row_id")
    tb = tb.loc[fx.row_id]
    rk = pd.DataFrame({"a_rank": tb.a_rank.to_numpy(float), "b_rank": tb.b_rank.to_numpy(float)})
    fr = pd.concat([fr, s1, rk], axis=1)
    fr.to_parquet(PRIV / "frame.parquet")
    print("frame", fr.shape, round(time.time() - t0, 1), "s", flush=True)


def load_frame():
    fr = pd.read_parquet(PRIV / "frame.parquet")
    f = PRIV / "data_features.parquet"
    if f.exists():
        d = pd.read_parquet(f)
        assert (d.row_id.to_numpy() == fr.row_id.to_numpy()).all()
        fr = pd.concat([fr, d.drop(columns="row_id")], axis=1)
    return fr


# ------------------------------------------------------------------------------------------------ features
def uncertainty(fr):
    """Per-match rating-uncertainty covariates (symmetric in the two players), roughly unit scale."""
    na, nb = fr["s1_ln_n_a"].to_numpy(), fr["s1_ln_n_b"].to_numpy()
    nsa, nsb = fr["s1_ln_ns_a"].to_numpy(), fr["s1_ln_ns_b"].to_numpy()
    sta, stb = fr["s1_ln_nst_a"].to_numpy(), fr["s1_ln_nst_b"].to_numpy()
    ra, rb = fr["s1_rest_a"].to_numpy(), fr["s1_rest_b"].to_numpy()
    surf_unknown = ~fr["surface"].isin(["Hard", "Clay", "Grass", "Carpet"]).to_numpy()
    inexp = 1.0 / (1.0 + np.minimum(np.expm1(na), np.expm1(nb)))
    cols = {
        "u_inexp": inexp * 10,                                       # 1/(1+min matches), x10
        "u_nmin": (np.minimum(na, nb) - 4.0) / 2.0,                  # log matches of the less-known player
        "u_nsmin": np.where(surf_unknown, 0.0, (np.minimum(nsa, nsb) - 3.0) / 2.0),  # log matches on this surface
        "u_nstmin": (np.minimum(sta, stb) - 2.0) / 2.0,              # log matches with serve statistics
        "u_stale": (np.log1p(np.maximum(ra, rb)) - 3.0) / 1.5,       # log days since the staler player's last known result
        "u_surf_unknown": surf_unknown.astype(float),
    }
    return cols


def sched_cols(fr, market):
    cols = {}
    for c in SCHED:
        lim = CLIP.get(c, np.inf)
        a = np.clip(fr[f"a_{c}"].to_numpy(float), -lim, lim) / SCALE[c]
        b = np.clip(fr[f"b_{c}"].to_numpy(float), -lim, lim) / SCALE[c]
        if market == "m":
            cols[f"d_{c}"] = a - b
        elif c in ("unk_win", "unk_gs"):
            cols[f"absd_{c}"] = np.abs(a - b)
        elif c == "sv_dev":
            cols["s_sv_dev"] = a + b
        elif c == "rt_dev":
            cols["s_rtneg_dev"] = -(a + b)
        else:
            cols[f"s_{c}"] = a + b
    return cols


def s1_cols(fr, market):
    g = lambda k: fr["s1_" + k].to_numpy(float)  # noqa: E731
    if market == "m":
        return {"x_elo": g("elo_diff") / 200, "x_gelo": g("gelo_diff") / 200, "x_eloall": g("elo_all_diff") / 200,
                "x_sr": g("sr_diff") / 0.3, "x_n": g("ln_n_a") - g("ln_n_b"), "x_ns": g("ln_ns_a") - g("ln_ns_b"),
                "x_rest": np.log1p(g("rest_a")) - np.log1p(g("rest_b"))}
    return {"x_srsum": g("sr_sum") / 0.3, "x_gps": g("gps_sum"), "x_tbr": g("tbr_sum") / 0.1,
            "x_absgelo": np.abs(g("gelo_diff")) / 200, "x_abselo": np.abs(g("elo_diff")) / 200,
            "x_nsum": (g("ln_n_a") + g("ln_n_b") - 8) / 2}


def datafeat():
    """The DATA agent's per-match facts (../improve_data/features.py) for every frame row, from its refreshed table."""
    sys.path.insert(0, str(TENNIS / "improve_data"))
    import features as FT
    t = FT.load_table(improved=True)
    mf = FT.match_features(t)
    for s_ in ("a", "b"):
        mf[f"{s_}_ret_recent"] = np.exp(-mf[f"{s_}_ret_days"] / 30.0)
    keep = ["row_id", "indoor", "indoor_known", "carpet"] + [f"{s_}_{c}" for s_ in "ab" for c in DATA_NEW]
    mf = mf[keep]
    fr = pd.read_parquet(PRIV / "frame.parquet", columns=["row_id"])
    out = fr.merge(mf, on="row_id", how="left")
    print("data features: frame rows without a match", int(out.a_ret_prev.isna().sum()), flush=True)
    out.add_prefix("df_").rename(columns={"df_row_id": "row_id"}).to_parquet(PRIV / "data_features.parquet")


LOG_COLS = ["tour", "level", "pa", "pb", "day", "round", "ga", "gb", "a_won", "status", "surface", "indoor", "minutes",
            "exact_day", "date_kind", "row_id"]


def export_datalog(since="2025-12-01", until="2026-12-17"):
    """Committed match log for the DATA agent's per-match facts at request time (predict_improved.data_terms): one row
    per match played from 1 Dec 2025 (365 days of history are needed) to the data end, from its refreshed table, plus
    each tour x level group's last day. Derived features only are computed from it; no prices."""
    sys.path.insert(0, str(TENNIS / "improve_data"))
    import features as FT
    t = FT.load_table(improved=True)
    cov = FT.coverage_end(t)
    t = t[(t.day >= since) & (t.day <= until)]
    lg_ = t.level.map(FT.LEVEL_GROUP).fillna(1).astype(int)
    log = t[LOG_COLS].copy()
    log["day"] = pd.to_datetime(log["day"]).dt.strftime("%Y-%m-%d")
    log["exact_day"] = log["exact_day"].astype("string")
    log.to_csv(HERE / "recent_log.csv.gz", index=False, compression="gzip")
    print("recent_log", len(log), (HERE / "recent_log.csv.gz").stat().st_size, "bytes", flush=True)
    del lg_
    return cov


def data_cols(fr, market):
    cols = {}
    for c in DATA_NEW:
        a = np.nan_to_num(fr[f"df_a_{c}"].to_numpy(float)) / DATA_SC.get(c, 1.0)
        b = np.nan_to_num(fr[f"df_b_{c}"].to_numpy(float)) / DATA_SC.get(c, 1.0)
        cols[f"n{'d' if market == 'm' else 's'}_{c}"] = a - b if market == "m" else a + b
    if market == "t":
        ind = np.nan_to_num(fr["df_indoor"].to_numpy(float))
        cols.update(n_indoor=ind, n_outdoor_known=np.nan_to_num(fr["df_indoor_known"].to_numpy(float)) - ind,
                    n_carpet=np.nan_to_num(fr["df_carpet"].to_numpy(float)))
    return cols


def rank_cols(fr, market):
    ra, rb = fr["a_rank"].to_numpy(float), fr["b_rank"].to_numpy(float)
    ma, mb = ~np.isfinite(ra) | (ra <= 0), ~np.isfinite(rb) | (rb <= 0)
    la = np.where(ma, 0.0, np.log(np.where(ma, 1.0, ra)) - 5.0)
    lb = np.where(mb, 0.0, np.log(np.where(mb, 1.0, rb)) - 5.0)
    if market == "m":
        both = ~ma & ~mb
        return {"r_lgap": np.where(both, lb - la, 0.0) / 2, "r_miss": ma.astype(float) - mb.astype(float)}
    return {"r_absgap": np.where(~ma & ~mb, np.abs(la - lb), 0.0) / 2, "r_nmiss": (ma.astype(float) + mb.astype(float)),
            "r_sum": (la + lb) / 4}


def stack(fr, market, src="b", band_src="b", near=(0.1, 0.9)):
    """(match index, threshold column, base p, outcome, threshold) for entries whose band_src p is in the band."""
    bo = fr.best_of.to_numpy()
    if market == "m":
        yv = (fr.ga - fr.gb).to_numpy(float)
        P = np.column_stack([fr[f"{src}_pm_{k}"].to_numpy() for k in MGRID])
        Pb = np.column_stack([fr[f"{band_src}_pm_{k}"].to_numpy() for k in MGRID])
        K = np.tile(np.array(MGRID), (len(fr), 1))
    else:
        yv = (fr.ga + fr.gb).to_numpy(float)
        P = np.column_stack([fr[f"{src}_pt_{j}"].to_numpy() for j in range(14)])
        Pb = np.column_stack([fr[f"{band_src}_pt_{j}"].to_numpy() for j in range(14)])
        K = np.full(P.shape, np.nan)
        for b_, grid in TGRID.items():
            r = bo == b_
            K[np.ix_(r, np.arange(len(grid)))] = grid
    ok = np.isfinite(Pb) & (Pb > near[0]) & (Pb < near[1]) & np.isfinite(P)
    mi, kj = np.nonzero(ok)
    return mi, kj, P[mi, kj], (yv[mi] > K[mi, kj]).astype(float), K[mi, kj]


class _F32(list):
    """Column list that stores float32 copies (keeps the peak memory of design() low)."""

    def append(self, x):
        super().append(np.asarray(x, np.float32))

    def __iadd__(self, xs):
        for x in xs:
            self.append(x)
        return self


def design(fr, market, v, mi, kj, p, k):
    """-> offset, dense design (float32), names, categorical index (or None) and its size."""
    off = logit(p)
    lg = fr.lg.to_numpy()[mi]
    w = (fr.tour.to_numpy()[mi] == "W").astype(int)
    grp = lg * 2 + w if v["tx"] else lg
    ng = 8 if v["tx"] else 4
    gname = (lambda g: f"{GROUPS[g // 2]}|{'MW'[g % 2]}") if v["tx"] else (lambda g: GROUPS[g])
    cols, names = _F32(), []
    for g in range(ng):
        s = (grp == g)
        cols.append(off * s)
        names.append(f"slope_{gname(g)}")
        if v["nl"]:
            cols.append(off * np.abs(off) * s / 2)
            names.append(f"curv_{gname(g)}")
    cat, ncat = None, 0
    if market == "t":
        bo = fr.best_of.to_numpy()[mi]
        if v["pos"]:
            # an intercept for every (tier, best of, threshold): the match-length shape by tier
            cat = (lg * 2 + (bo == 5)) * 14 + kj
            ncat = 8 * 14
        else:
            for g in range(ng):
                cols.append((grp == g).astype(float))
                names.append(f"icpt_{gname(g)}")
        if v["pos"]:
            d = (k - fr.b_mu_t.to_numpy()[mi]) / 5.0
            for b_ in (3, 5):
                s = bo == b_
                cols += [d * s, d * d * s]
                names += [f"tpos_bo{b_}", f"tpos2_bo{b_}"]
    elif v["pos"]:
        d = (k - fr.b_mu_m.to_numpy()[mi]) / 5.0
        cols += [d, d ** 3, k / 5.0]
        names += ["mpos", "mpos3", "mk"]
    if v["unc"]:
        for nm, u in uncertainty(fr).items():
            cols.append(off * u[mi])
            names.append(f"off_x_{nm}")
            if market == "t":
                cols.append(u[mi])
                names.append(nm)
    for nm, x in sched_cols(fr, market).items():
        cols.append(x[mi])
        names.append(nm)
    if v["s1"]:
        for nm, x in s1_cols(fr, market).items():
            cols.append(x[mi])
            names.append(nm)
    if v.get("data"):
        for nm, x in data_cols(fr, market).items():
            cols.append(x[mi])
            names.append(nm)
    if v.get("rank"):
        for nm, x in rank_cols(fr, market).items():
            cols.append(x[mi])
            names.append(nm)
    D = np.empty((len(mi), len(cols)), np.float32)
    for j in range(len(cols)):
        D[:, j] = cols[j]
        cols[j] = None  # free as we go (memory is shared with other agents)
    return off, D, names, cat, ncat


def fit_logit(off, D, y, cat=None, ncat=0, l2=L2):
    from scipy.optimize import minimize
    n, p = D.shape
    nt = p + ncat

    def f(b):
        z = off + D @ b[:p].astype(np.float32)
        if ncat:
            z = z + b[p:][cat]
        ll = np.logaddexp(0, z) - y * z
        r = (sig(z) - y)
        g = np.empty(nt)
        g[:p] = (D.T @ r.astype(np.float32)) / n
        if ncat:
            g[p:] = np.bincount(cat, weights=r, minlength=ncat) / n
        g += 2 * l2 * b
        return ll.mean() + l2 * b @ b, g

    res = minimize(f, np.zeros(nt), jac=True, method="L-BFGS-B", options={"maxiter": 1000, "gtol": 1e-8})
    return res.x, {"iters": int(res.nit), "ok": bool(res.success), "nll": float(res.fun)}


def apply_beta(off, D, b, cat=None, ncat=0):
    p = D.shape[1]
    z = off + D @ b[:p].astype(np.float32)
    if ncat:
        z = z + b[p:][cat]
    return sig(z)


def train_mask(fr, year):
    """Rows usable to fit the layer applied in `year`: earlier held-out predictions whose results are known by 1 Jan."""
    start = date(year, 1, 1).toordinal()
    return (fr.year.to_numpy() >= 2016) & (fr.year.to_numpy() < year) & (fr.known_ord.to_numpy() <= start)


def fit_variant(fr, mask, market, vname):
    tr = fr[mask].reset_index(drop=True)
    mi, kj, p, y, k = stack(tr, market)
    off, D, names, cat, ncat = design(tr, market, VARIANTS[vname], mi, kj, p, k)
    b, info = fit_logit(off, D, y, cat, ncat)
    return {"names": names, "beta": b, "ncat": ncat, "info": info, "n": int(len(y))}


def predict_variant(fr, market, vname, fit, mi, kj, p, k):
    off, D, names, cat, ncat = design(fr, market, VARIANTS[vname], mi, kj, p, k)
    assert names == fit["names"]
    return apply_beta(off, D, fit["beta"], cat, ncat)


def ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


# ------------------------------------------------------------------------------------------------ development
def dev(only=None, tag=""):
    only = only or list(VARIANTS)
    fr = load_frame()
    yr = fr.year.to_numpy()
    rows = []
    PRIV.mkdir(parents=True, exist_ok=True)
    done = set()
    fcsv = RES / f"improve_dev_by_year{tag}.csv"
    if fcsv.exists():
        prev = pd.read_csv(fcsv)
        rows = prev.to_dict("records")
        done = set(zip(prev.market, prev.year, prev.variant))
    for market in ("m", "t"):
        for y in DEV_YEARS:
            te = fr[yr == y].reset_index(drop=True)
            mi, kj, p, yy, k = stack(te, market)
            for vname in only:
                if (market, y, vname) in done:
                    continue
                t0 = time.time()
                fit = fit_variant(fr, train_mask(fr, y), market, vname)
                q = predict_variant(te, market, vname, fit, mi, kj, p, k)
                rows.append({"market": market, "variant": vname, "year": y, "entries": len(yy),
                             "matches": int(len(np.unique(mi))), "ll_base": float(ll(p, yy).mean()),
                             "ll": float(ll(q, yy).mean()), "brier_base": float(((p - yy) ** 2).mean()),
                             "brier": float(((q - yy) ** 2).mean()), "iters": fit["info"]["iters"],
                             "ok": fit["info"]["ok"], "n_train": fit["n"]})
                np.save(PRIV / f"dev_{market}_{vname}_{y}.npy", q.astype(np.float32))
                print(market, y, vname, round(rows[-1]["ll"] - rows[-1]["ll_base"], 5), fit["info"],
                      round(time.time() - t0, 1), "s", flush=True)
            np.save(PRIV / f"dev_{market}_y_{y}.npy", np.c_[mi, yy])
            pd.DataFrame(rows).to_csv(RES / f"improve_dev_by_year{tag}.csv", index=False)
    df = pd.DataFrame(rows)
    df.to_csv(RES / f"improve_dev_by_year{tag}.csv", index=False)
    if not tag:
        summarize_dev()


def summarize_dev():
    df = pd.concat([pd.read_csv(f) for f in sorted(RES.glob("improve_dev_by_year*.csv"))], ignore_index=True)
    df = df.drop_duplicates(["market", "variant", "year"], keep="last")
    ref = df[df.variant == REFERENCE].set_index(["market", "year"]).ll
    df["better_than_ref"] = df.apply(lambda r: r.ll < ref.loc[(r.market, r.year)], axis=1)
    agg = df.groupby(["market", "variant"]).apply(
        lambda g: pd.Series({"entries": g.entries.sum(), "ll_base": np.average(g.ll_base, weights=g.entries),
                             "ll": np.average(g.ll, weights=g.entries),
                             "brier_base": np.average(g.brier_base, weights=g.entries),
                             "brier": np.average(g.brier, weights=g.entries),
                             "years_better_than_v2wf": int(g.better_than_ref.sum())}), include_groups=False
    ).reset_index()
    agg["d_ll_vs_base"] = agg.ll - agg.ll_base
    for m in ("m", "t"):
        r0 = agg[(agg.market == m) & (agg.variant == REFERENCE)].ll.iloc[0]
        agg.loc[agg.market == m, "d_ll_vs_v2wf"] = agg.loc[agg.market == m, "ll"] - r0
    agg.to_csv(RES / "improve_dev_summary.csv", index=False)
    print(agg.to_string())
    return agg


def choose():
    """Rule fixed before dev() was run: per market, the lowest pooled development log loss among the variants that
    beat the walk-forward v2 refit (v2wf) in at least 4 of the 5 development years; else v2wf."""
    agg = pd.read_csv(RES / "improve_dev_summary.csv")
    pick = {}
    for m in ("m", "t"):
        a = agg[agg.market == m]
        ok = a[(a.variant == REFERENCE) | (a.years_better_than_v2wf >= 4)].sort_values("ll")
        pick[m] = str(ok.iloc[0].variant)
    return pick


def freeze():
    pick = choose()
    out = {"rule": choose.__doc__.strip(), "variants_tried": list(VARIANTS), "pick": pick,
           "dev_years": DEV_YEARS, "test_years": TEST_YEARS, "refit": "every 1 January on 2016..y-1 rows known by then",
           "l2": L2, "near": [0.1, 0.9]}
    (RES / "improve_frozen.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


# ------------------------------------------------------------------------------------------------ test (once)
def boot(d, mi, B=2000, seed=11):
    u, inv = np.unique(mi, return_inverse=True)
    ds = np.bincount(inv, weights=d, minlength=len(u))
    cs = np.bincount(inv, minlength=len(u)).astype(float)
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    for b in range(B):
        w = np.bincount(rng.integers(0, len(u), len(u)), minlength=len(u))
        out[b] = (w @ ds) / (w @ cs)
    return float(np.quantile(out, 0.025)), float(np.quantile(out, 0.975)), B * len(u)


def best_and_v3(fr, market, pick, fits=None):
    """Entries exactly as validate_best scores them (band on the committed base p), the best model's p (base_qf +
    frozen v2 via edge.apply_frozen, tiers with the fixed labels) and v3's p (fitted walk-forward per test year)."""
    import edge as E
    js = json.loads((TENNIS / "edge/params_v2.json").read_text())
    te_mask = (fr.year.to_numpy() >= 2023) & (fr.day_ord.to_numpy() <= TEST_END)
    te = fr[te_mask].reset_index(drop=True)
    mi, kj, p, y, k = stack(te, market, src="b", band_src="o")
    po = stack(te, market, src="o", band_src="o")[2]
    ef = te.copy()
    for c in SCHED:
        ef[f"a_{c}"], ef[f"b_{c}"] = te[f"a_{c}"], te[f"b_{c}"]
    p_best = E.apply_frozen(ef, market, js, mi, p)
    p_v2 = E.apply_frozen(ef.assign(lg=te.lg_orig), market, js, mi, po)
    q = np.full(len(y), np.nan)
    yrs = te.year.to_numpy()[mi]
    fits = fits if fits is not None else {}
    for yv in TEST_YEARS:
        s = yrs == yv
        if not s.any():
            continue
        fit = fits.get(yv) or fit_variant(fr, train_mask(fr, yv), market, pick)
        fits[yv] = fit
        q[s] = predict_variant(te, market, pick, fit, mi[s], kj[s], p[s], k[s])
    return te, mi, kj, y, k, {"base": po, "base_qf": p, "v2": p_v2, "best": p_best, "v3": q}, fits


def test():
    js = json.loads((RES / "improve_frozen.json").read_text())
    fr = load_frame()
    rows, draws, cal = [], 0, []
    for market in ("m", "t"):
        pick = js["pick"][market]
        te, mi, kj, y, k, P, fits = best_and_v3(fr, market, pick)
        np.save(PRIV / f"test_{market}.npy", np.c_[mi, kj, y, k, P["base"], P["best"], P["v3"]])
        lg = te.lg.to_numpy()[mi]
        yrs = te.year.to_numpy()[mi]
        bo = te.best_of.to_numpy()[mi]
        dist = np.abs(P["base"] - 0.5)
        o = np.lexsort((dist, mi))
        line = np.zeros(len(mi), bool)
        line[o[np.r_[True, mi[o][1:] != mi[o][:-1]]]] = True
        slices = [("all", np.ones(len(mi), bool))] + [(GROUPS[g], lg == g) for g in range(4)] + \
                 [(str(yv), yrs == yv) for yv in TEST_YEARS] + [("line proxy (base p nearest 0.5)", line)]
        if market == "t":
            slices += [("best of 5", bo == 5)]
        for sl, s in slices:
            for name in ("base", "best", "v3"):
                pp = P[name][s]
                r = {"market": market, "slice": sl, "model": name, "variant": pick if name == "v3" else "",
                     "entries": int(s.sum()), "matches": int(len(np.unique(mi[s]))),
                     "logloss": float(ll(pp, y[s]).mean()), "brier": float(((pp - y[s]) ** 2).mean()),
                     "hit": float(((pp > 0.5) == (y[s] == 1)).mean())}
                if name == "v3":
                    for ref in ("best", "base"):
                        d = ll(pp, y[s]) - ll(P[ref][s], y[s])
                        db = (pp - y[s]) ** 2 - (P[ref][s] - y[s]) ** 2
                        B = 2000 if sl == "all" else 500
                        lo, hi, nd = boot(d, mi[s], B=B)
                        blo, bhi, nd2 = boot(db, mi[s], B=B, seed=12)
                        draws += nd + nd2
                        r.update({f"d_ll_vs_{ref}": float(d.mean()), f"d_ll_vs_{ref}_lo": lo,
                                  f"d_ll_vs_{ref}_hi": hi, f"d_brier_vs_{ref}": float(db.mean()),
                                  f"d_brier_vs_{ref}_lo": blo, f"d_brier_vs_{ref}_hi": bhi})
                rows.append(r)
                print(market, sl, name, round(r["logloss"], 5), round(r.get("d_ll_vs_best", 0), 5),
                      r.get("d_ll_vs_best_lo"), r.get("d_ll_vs_best_hi"), flush=True)
        for name in ("best", "v3"):
            c = pd.DataFrame({"p": P[name], "y": y, "lg": lg})
            c["dec"] = pd.qcut(c.p, 10, labels=False, duplicates="drop")
            for g in [None] + list(range(4)):
                cc = c if g is None else c[c.lg == g]
                agg = cc.groupby("dec").agg(n=("y", "size"), mean_p=("p", "mean"), obs=("y", "mean")).reset_index()
                agg.insert(0, "tier", "all" if g is None else GROUPS[g])
                agg.insert(0, "model", name)
                agg.insert(0, "market", market)
                cal.append(agg)
        json.dump({str(yv): {"names": f["names"], "beta": [float(x) for x in f["beta"]], "ncat": f["ncat"],
                             "info": f["info"], "n": f["n"]} for yv, f in fits.items()},
                  open(PRIV / f"test_fits_{market}.json", "w"))
    df = pd.DataFrame(rows)
    df.to_csv(RES / "improve_test.csv", index=False)
    pd.concat(cal).to_csv(RES / "improve_test_calibration.csv", index=False)
    sim = RES / "simulation.json"
    prev = json.loads(sim.read_text()) if sim.exists() else {}
    prev["test_bootstrap_draws"] = int(draws)
    prev["draws"] = int(sum(v for kk, v in prev.items() if kk.endswith("_draws")))
    sim.write_text(json.dumps(prev, indent=1))


# ------------------------------------------------------------------------------------------------ live fit
def live():
    """Fit the frozen variant on every held-out base prediction 2016-2026 whose result is known by 15 Dec 2026."""
    js = json.loads((RES / "improve_frozen.json").read_text())
    fr = load_frame()
    mask = (fr.year.to_numpy() >= 2016) & (fr.known_ord.to_numpy() <= TEST_END)
    out = {"built": "2026-12-18", "rule": js["rule"], "pick": js["pick"], "l2": L2, "fit_rows_known_by": "2026-12-15",
           "scale": SCALE, "clip": CLIP, "mgrid": MGRID, "tgrid": {str(k): v for k, v in TGRID.items()}}
    for market in ("m", "t"):
        v = js["pick"][market]
        fit = fit_variant(fr, mask, market, v)
        out[f"variant_{market}"] = v
        out[f"flags_{market}"] = VARIANTS[v]
        out[f"names_{market}"] = fit["names"]
        p = len(fit["names"])
        out[f"beta_{market}"] = [float(x) for x in fit["beta"][:p]]
        out[f"cat_{market}"] = [float(x) for x in fit["beta"][p:]]
        out[f"fit_{market}"] = {**fit["info"], "entries": fit["n"]}
        print(market, v, fit["info"], fit["n"], flush=True)
    tr = fr[(fr.year.to_numpy() >= 2016) & (fr.year.to_numpy() <= 2022)]
    out["neutral"] = {k: float(np.mean(v)) for k, v in uncertainty(tr).items()}
    out["rank_rule"] = ("rank of each player from the latest results row whose tournament started on or before the "
                        "playing day and at most 60 days before it (-1 = played unranked); otherwise both players' "
                        "rank terms are neutral (0)")
    (HERE / "params_improved.json").write_text(json.dumps(out, indent=1))
    if any(VARIANTS[js["pick"][m]].get("data") for m in ("m", "t")):
        cov = export_datalog()
        trd = tr.copy()
        out["data_neutral"] = {m: {k: float(np.mean(v)) for k, v in data_cols(trd, m).items()} for m in ("m", "t")}
        out["data_coverage_end"] = cov
        (HERE / "params_improved.json").write_text(json.dumps(out, indent=1))
    if any(VARIANTS[js["pick"][m]].get("rank") for m in ("m", "t")):
        export_ranks()


def export_ranks(since="2026-01-01", until="2026-12-15"):
    """Committed rank log for predict_improved: (player key, tournament start, rank or -1) from every results row
    whose tournament started in 2026 up to 15 Dec 2026, one row per player and tournament start."""
    t = pd.read_parquet(ORIG / "table.parquet", columns=["tour", "pa", "pb", "tdate", "a_rank", "b_rank"])
    t = t[(t.tdate >= since) & (t.tdate <= until)]
    rows = pd.concat([pd.DataFrame({"key": t.tour + "|" + t.pa, "tdate": t.tdate, "rank": t.a_rank}),
                      pd.DataFrame({"key": t.tour + "|" + t.pb, "tdate": t.tdate, "rank": t.b_rank})])
    rows["rank"] = rows["rank"].fillna(-1).astype(int)
    rows = rows.sort_values(["key", "tdate", "rank"]).drop_duplicates(["key", "tdate"], keep="last")
    rows.to_csv(HERE / "ranks_2026.csv.gz", index=False, compression="gzip")
    print("ranks", len(rows), (HERE / "ranks_2026.csv.gz").stat().st_size, "bytes")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "dev2":
        dev(list(VARIANTS_R2), "_r2")
        sys.exit()
    if cmd == "dev3":
        dev(list(VARIANTS_R3), "_r3")
        sys.exit()
    if cmd == "datafeat":
        datafeat()
        sys.exit()
    {"build": build, "dev": dev, "summary": summarize_dev, "freeze": freeze, "test": test, "live": live}[cmd]()
