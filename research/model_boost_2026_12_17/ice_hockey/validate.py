#!/usr/bin/env python3
"""Ice hockey model boost: walk-forward validation, model selection, calibration, Monte Carlo and book-line test.

Usage (from the repository root):
  python3 research/model_boost_2026_12_17/ice_hockey/validate.py tune      # rater hyper-parameters on 2012-2015
  python3 research/model_boost_2026_12_17/ice_hockey/validate.py walk      # walk-forward 2014-2026, both models
  python3 research/model_boost_2026_12_17/ice_hockey/validate.py export    # params/state for predict.py
  python3 research/model_boost_2026_12_17/ice_hockey/validate.py mc        # Monte Carlo draws
  python3 research/model_boost_2026_12_17/ice_hockey/validate.py book      # book-line final exam
  python3 research/model_boost_2026_12_17/ice_hockey/validate.py baseline  # (optional) cache the baseline walk
  python3 research/model_boost_2026_12_17/ice_hockey/validate.py blend     # ensemble check on the fold predictions
Private outputs go to ~/sports_private_data/model_boost_2026_12_17/ice_hockey/; small results to ./results/.
"""
import csv
import json
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import model as M  # noqa: E402

PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/ice_hockey")
RES = os.path.join(HERE, "results")
KM = np.array([-2.5, -1.5, -0.5, 0.5, 1.5, 2.5])
KT = np.array([3.5, 4.5, 5.5, 6.5, 7.5])
TEST_YEARS = range(2016, 2027)
SELECT_YEARS = range(2016, 2020)   # model choice is made on these; 2020-2026 is reported as untouched
CAL_YEARS = 4                       # calibration rows: the 4 calendar years before the refit date
MIN_CAL = 1500


def load():
    d = pd.read_csv(os.path.join(PRIV, "tables/games.csv"), low_memory=False)
    d = d.sort_values(["ts", "comp", "home"]).reset_index(drop=True)
    d["year"] = d.date.str[:4].astype(int)
    d["stage"] = d.stage.astype(str)
    return d


# ------------------------------------------------------------------ tuning (2012-2015 only)
TUNE_YEARS = (2012, 2015)
MIN_POOL_TUNE = 1500
SPACE = dict(k=[0.002, 0.003, 0.004, 0.005, 0.006, 0.008, 0.01, 0.013, 0.016, 0.02, 0.025, 0.03, 0.04],
             k_mu=[0.0005, 0.001, 0.002, 0.004, 0.008, 0.016],
             k_home=[0.0002, 0.0005, 0.001, 0.002, 0.004, 0.008], shrink=[0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
             new_att=[0.0, -0.03, -0.06, -0.1, -0.15, -0.2], new_def=[0.0, -0.03, -0.06, -0.1, -0.15, -0.2, -0.3],
             k_pre=[0.0, 0.25, 0.5, 1.0], k_po=[0.5, 1.0, 1.5], gap_days=[45, 60, 90], wx=[0.0, 0.25, 0.5, 0.75, 1.0],
             pre_scale=[0.25, 0.5, 0.75, 1.0])
PER_POOL_KEYS = ["k", "shrink", "new_att", "new_def", "k_po", "wx", "k_mu", "k_home"]


def tune(d):
    """Stage 1: global coordinate descent on the mean Poisson log-likelihood of regulation goals, games of
    2012-2015. Stage 2: pools never interact, so one pass with a value applied to every pool gives each pool's
    own score; pools with >= 1500 tuning games keep their best value per parameter (2 coordinate rounds)."""
    mask = ((d.year >= TUNE_YEARS[0]) & (d.year <= TUNE_YEARS[1])).to_numpy()
    rh, ra = d.reg_h.to_numpy(float), d.reg_a.to_numpy(float)
    pools = np.array([M.pool_of(c) for c in d.comp.to_numpy()])

    def lls(p):
        f = M.rate(d, p)
        return M.pois_loglik(f["lh"], f["la"], rh, ra)

    best = dict(M.DEFAULT)
    bs = float(lls(best)[mask].mean())
    log = [dict(best, ll=bs, stage=1)]
    t0 = time.time()
    for rnd in range(3):
        moved = False
        for key, vals in SPACE.items():
            for v in vals:
                if v == best[key]:
                    continue
                p = dict(best, **{key: v})
                s_ = float(lls(p)[mask].mean())
                log.append(dict(p, ll=s_, stage=1))
                if s_ > bs + 1e-6:
                    best, bs, moved = p, s_, True
        print("stage1 round", rnd, round(bs, 5), best, round(time.time() - t0), "s", flush=True)
        if not moved:
            break
    tp, cnts = np.unique(pools[mask], return_counts=True)
    big = [pl for pl, c in zip(tp, cnts) if c >= MIN_POOL_TUNE]
    per = {pl: {} for pl in big}

    def pool_scores(p_all):
        v = lls(p_all)
        return {pl: float(v[mask & (pools == pl)].mean()) for pl in big}

    cur = pool_scores(dict(best, per_pool=per))
    for rnd in range(2):
        for key in PER_POOL_KEYS:
            for v in SPACE[key]:
                trial = {pl: dict(per[pl], **{key: v}) for pl in big}
                sc = pool_scores(dict(best, per_pool=trial))
                for pl in big:
                    if sc[pl] > cur[pl] + 1e-6:
                        per[pl][key] = v
                        cur[pl] = sc[pl]
        # re-evaluate jointly (pools are independent, so this only confirms)
        cur = pool_scores(dict(best, per_pool=per))
        print("stage2 round", rnd, {pl: round(x, 5) for pl, x in cur.items()}, round(time.time() - t0), "s", flush=True)
    best["per_pool"] = per
    final = float(lls(best)[mask].mean())
    log.append(dict({k: v for k, v in best.items() if k != "per_pool"}, ll=final, stage=2))
    print("final tuning ll", round(final, 5), json.dumps(per), flush=True)
    os.makedirs(RES, exist_ok=True)
    pd.DataFrame(log).to_csv(os.path.join(RES, "tuning_log.csv"), index=False)
    json.dump(best, open(os.path.join(PRIV, "rater_params.json"), "w"), indent=1)
    return best


# ------------------------------------------------------------------ calibration fits for one refit date
def cal_fit(d, f, X, year, comp_rows_needed=MIN_CAL):
    """Fit per-competition (or pooled) GLM rest adjustments, regulation grid weights and OT model on rows
    dated in [year-CAL_YEARS, year)."""
    win = (d.year >= year - CAL_YEARS) & (d.year < year)
    if win.sum() < 500:
        win = d.year < year
    w = win.to_numpy()
    lh, la = f["lh"], f["la"]
    rh, ra = d.reg_h.to_numpy(float), d.reg_a.to_numpy(float)
    out = {}
    gh, ga = M.fit_glm(X[w], lh[w], la[w], rh[w], ra[w])
    lh2 = lh * np.exp(X @ gh)
    la2 = la * np.exp(X @ ga)
    tie = (rh == ra)
    home_won = (d.hg.to_numpy() > d.ag.to_numpy()).astype(float)
    mu = f["mu"]
    th_all = M.fit_grid(lh2[w], la2[w], rh[w], ra[w], mu=mu[w])
    be_all = M.fit_ot(lh2[w & tie], la2[w & tie], home_won[w & tie])
    out["_pooled"] = dict(gh=gh, ga=ga, theta=th_all, beta=be_all, n=int(w.sum()))
    comps = d.comp.to_numpy()
    for c in np.unique(comps[w]):
        wc = w & (comps == c)
        if wc.sum() < comp_rows_needed:
            continue
        ghc, gac = M.fit_glm(X[wc], lh[wc], la[wc], rh[wc], ra[wc], ridge=20.0)
        l1, l2 = lh * np.exp(X @ ghc), la * np.exp(X @ gac)
        th = M.fit_grid(l1[wc], l2[wc], rh[wc], ra[wc], mu=mu[wc])
        wt = wc & tie
        be = M.fit_ot(l1[wt], l2[wt], home_won[wt]) if wt.sum() >= 200 else be_all
        out[c] = dict(gh=ghc, ga=gac, theta=th, beta=be, n=int(wc.sum()))
    return out


def apply_cal(cal, comps, lh, la, X, mu=None):
    n = len(lh)
    pm = np.zeros((n, 2 * M.G - 1))
    pt = np.zeros((n, 2 * M.G))
    used = np.empty(n, object)
    for c in np.unique(comps):
        ix = np.where(comps == c)[0]
        k = c if c in cal else "_pooled"
        cc = cal[k]
        l1 = lh[ix] * np.exp(X[ix] @ cc["gh"])
        l2 = la[ix] * np.exp(X[ix] @ cc["ga"])
        pm[ix], pt[ix], _ = M.final_dists(l1, l2, cc["theta"], cc["beta"], None if mu is None else mu[ix])
        used[ix] = k
    return pm, pt, used


# ------------------------------------------------------------------ walk-forward
_SHARED = {}
N_PROC = 2  # the machine is shared: at most 2 processes


def _cal_worker(y):
    d, f, X = _SHARED["dfx"]
    return y, cal_fit(d, f, X, y)


def _parallel_cals(d, f, X, ys):
    """Calibration refits for several 1 January dates, 2 forked worker processes (each refit only reads rows
    dated before its own year)."""
    _SHARED["dfx"] = (d, f, X)
    if N_PROC <= 1 or len(ys) < 2:
        return dict(_cal_worker(y) for y in ys)
    import multiprocessing as mp
    with mp.get_context("fork").Pool(N_PROC) as pool:
        return dict(pool.map(_cal_worker, ys))
def boost_walk(d, params, years=range(2013, 2027)):
    f = M.rate(d, params)
    X = M.rest_features(f, d.stage.to_numpy())
    comps = d.comp.to_numpy()
    n = len(d)
    PM = np.full((n, len(KM)), np.nan)
    PT = np.full((n, len(KT)), np.nan)
    EM = np.full(n, np.nan)
    ET = np.full(n, np.nan)
    PTIE = np.full(n, np.nan)
    cals = {}
    ys = [y for y in years if (d.year.to_numpy() == y).any()]
    fitted = _parallel_cals(d, f, X, ys)
    for y in ys:
        ix = np.where(d.year.to_numpy() == y)[0]
        cal = fitted[y]
        cals[y] = cal
        pm, pt, _ = apply_cal(cal, comps[ix], f["lh"][ix], f["la"][ix], X[ix], f["mu"][ix])
        PM[ix] = np.column_stack([M.p_margin_gt(pm, k) for k in KM])
        PT[ix] = np.column_stack([M.p_total_gt(pt, k) for k in KT])
        EM[ix] = pm @ M.MARGINS
        ET[ix] = pt @ M.TOTALS
        PTIE[ix] = pm[:, M.G - 1 + 1] + pm[:, M.G - 1 - 1] - 0  # placeholder (|margin|=1 incl. OT)
    return dict(PM=PM, PT=PT, EM=EM, ET=ET, f=f, X=X, cals=cals)


def baseline_walk(d, years=range(2012, 2027)):
    X, ok = M.baseline_features(d)
    u = (d.hg - d.ag).to_numpy(float)
    v = (d.hg + d.ag).to_numpy(float)
    day = (d.ts.to_numpy() // 86400)
    proj = np.full((len(d), 2), np.nan)
    for y in years:
        start = pd.Timestamp(f"{y}-01-01", tz="UTC").timestamp() // 86400
        tr = ok & (day + 1 <= start)
        te = ok & (d.year.to_numpy() == y)
        if tr.sum() < 100 or not te.any():
            continue
        m = M.ridge_fit(X[tr], np.column_stack([u[tr], v[tr]]))
        proj[te] = M.ridge_predict(m, X[te])
    n = len(d)
    PM = np.full((n, len(KM)), np.nan)
    PT = np.full((n, len(KT)), np.nan)
    EM = np.full(n, np.nan)
    ET = np.full(n, np.nan)
    comps = d.comp.to_numpy()
    yr = d.year.to_numpy()
    have = np.isfinite(proj[:, 0])
    arch = np.column_stack([proj, u, v])
    for c in np.unique(comps):
        for y in TEST_YEARS:
            te = np.where(have & (comps == c) & (yr == y))[0]
            pre = np.where(have & (comps == c) & (yr < y))[0]
            if len(te) == 0 or len(pre) < 80:
                continue
            a, b, eu, ev = M.kernel_probs(arch[pre], proj[te], KM, KT)
            PM[te], PT[te], EM[te], ET[te] = a, b, eu, ev
    return dict(PM=PM, PT=PT, EM=EM, ET=ET, proj=proj)


def ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def metrics(d, R, mask, name):
    u = (d.hg - d.ag).to_numpy(float)
    v = (d.hg + d.ag).to_numpy(float)
    m = mask & np.isfinite(R["PM"][:, 0]) & np.isfinite(R["PT"][:, 0])
    out = dict(model=name, games=int(m.sum()),
               margin_mae=float(np.abs(R["EM"][m] - u[m]).mean()), margin_rmse=float(np.sqrt(((R["EM"][m] - u[m]) ** 2).mean())),
               total_mae=float(np.abs(R["ET"][m] - v[m]).mean()), total_rmse=float(np.sqrt(((R["ET"][m] - v[m]) ** 2).mean())))
    for j, k in enumerate(KM):
        y = (u[m] > k).astype(float)
        out[f"ll_margin_gt_{k}"] = float(ll(R["PM"][m, j], y).mean())
        out[f"brier_margin_gt_{k}"] = float(((R["PM"][m, j] - y) ** 2).mean())
    for j, k in enumerate(KT):
        y = (v[m] > k).astype(float)
        out[f"ll_total_gt_{k}"] = float(ll(R["PT"][m, j], y).mean())
        out[f"brier_total_gt_{k}"] = float(((R["PT"][m, j] - y) ** 2).mean())
    out["ll_mean_all_events"] = float(np.mean([out[c] for c in out if c.startswith("ll_")]))
    out["brier_mean_all_events"] = float(np.mean([out[c] for c in out if c.startswith("brier_")]))
    return out


def walk(d, params):
    t0 = time.time()
    B = boost_walk(d, params)
    print("boost done", round(time.time() - t0), "s", flush=True)
    import pickle
    zp = os.path.join(PRIV, "baseline_walk.pkl")
    zkey = str(len(d)) + "|" + str(int(d.ts.sum())) + "|" + str(int(d.hg.sum()))
    zc = pickle.load(open(zp, "rb")) if os.path.exists(zp) else {}
    if zc.get("key") == zkey:
        Z = zc["Z"]
    else:
        Z = baseline_walk(d)
        pickle.dump(dict(key=zkey, Z=Z), open(zp, "wb"))
    print("baseline done", round(time.time() - t0), "s", flush=True)
    return B, Z


STATE_DATE = "2026-12-15"


def calib_table(d, R, mask, name):
    """Decile calibration of every event probability (pooled over the threshold grid)."""
    u = (d.hg - d.ag).to_numpy(float)
    v = (d.hg + d.ag).to_numpy(float)
    m = mask & np.isfinite(R["PM"][:, 0]) & np.isfinite(R["PT"][:, 0])
    rows = []
    for fam, P, K, tgt in (("margin", R["PM"], KM, u), ("total", R["PT"], KT, v)):
        p = P[m].ravel()
        y = (tgt[m][:, None] > K[None, :]).astype(float).ravel()
        bins = np.minimum((p * 10).astype(int), 9)
        for b in range(10):
            s = bins == b
            if s.sum():
                rows.append(dict(model=name, family=fam, bin=f"{b/10:.1f}-{(b+1)/10:.1f}", n=int(s.sum()),
                                 mean_p=float(p[s].mean()), observed=float(y[s].mean())))
    return rows


def _cal_cache_key(d, params):
    import hashlib
    return hashlib.sha256((json.dumps(params, sort_keys=True) + str(len(d)) + str(d.ts.sum()) + str(M.EW_FEATURES)
                           + str(M.GRID_FIT_MAX) + str(M.TOTAL_SHRINK) + "mbar-ewma").encode()).hexdigest()[:16]


def cmd_walk(d, params):
    B, Z = walk(d, params)
    import pickle
    pickle.dump(dict(key=_cal_cache_key(d, params), cals=B["cals"]), open(os.path.join(PRIV, "walk_cals.pkl"), "wb"))
    yr = d.year.to_numpy()
    comps = d.comp.to_numpy()
    both = np.isfinite(B["PM"][:, 0]) & np.isfinite(Z["PM"][:, 0])
    rows, cal = [], []
    for label, ys in (("2016-2026", TEST_YEARS), ("select 2016-2019", SELECT_YEARS), ("untouched 2020-2026", range(2020, 2027))):
        base = both & np.isin(yr, list(ys))
        for c in [None] + sorted(np.unique(comps[base])):
            m = base & (True if c is None else comps == c)
            if m.sum() < 100:
                continue
            for name, R in (("boost", B), ("baseline_current", Z)):
                rows.append(dict(period=label, comp=c or "ALL", **metrics(d, R, m, name)))
        if label == "2016-2026":
            cal += calib_table(d, B, base, "boost") + calib_table(d, Z, base, "baseline_current")
    os.makedirs(RES, exist_ok=True)
    met = pd.DataFrame(rows)
    met.to_csv(os.path.join(RES, "walkforward_metrics.csv"), index=False)
    pd.DataFrame(cal).to_csv(os.path.join(RES, "calibration.csv"), index=False)
    # fold predictions (private)
    fp = d[["date", "comp", "home", "away", "hg", "ag", "reg_h", "reg_a", "decided"]].copy()
    for j, k in enumerate(KM):
        fp[f"b_m{k}"] = B["PM"][:, j]
        fp[f"z_m{k}"] = Z["PM"][:, j]
    for j, k in enumerate(KT):
        fp[f"b_t{k}"] = B["PT"][:, j]
        fp[f"z_t{k}"] = Z["PT"][:, j]
    fp["b_em"], fp["b_et"], fp["z_em"], fp["z_et"] = B["EM"], B["ET"], Z["EM"], Z["ET"]
    fp["lh"], fp["la"] = B["f"]["lh"], B["f"]["la"]
    fp.to_csv(os.path.join(PRIV, "fold_predictions.csv.gz"), index=False)
    show = met[met.comp.eq("ALL")][["period", "model", "games", "margin_mae", "total_mae", "ll_mean_all_events",
                                     "brier_mean_all_events"]]
    print(show.to_string())
    return B, Z


def _cal_json(cal):
    return {c: dict(gh=[round(float(x), 6) for x in v["gh"]], ga=[round(float(x), 6) for x in v["ga"]],
                    theta=[round(float(x), 6) for x in v["theta"]], beta=[round(float(x), 6) for x in v["beta"]],
                    n=v["n"]) for c, v in cal.items()}


def cmd_export(d, params):
    """Committed params/state: ratings from every result dated up to 15 Dec 2026 (UTC date), calibration refits
    for 2016..2027 (2027 = fitted on 2023-01-01..2026-12-15)."""
    dd = d[d.date <= STATE_DATE].reset_index(drop=True)
    f, st = M.rate(dd, params, return_state=True)
    X = M.rest_features(f, dd.stage.to_numpy())
    cals = {}
    import pickle
    cp = os.path.join(PRIV, "walk_cals.pkl")
    cached = pickle.load(open(cp, "rb")) if os.path.exists(cp) else {}
    # refits for years <= 2026 use rows dated before 1 January of that year only, so the walk-forward fits on the
    # full table are identical to fits on the table cut at the state date: reuse them when the cache matches
    use = cached.get("key") == _cal_cache_key(d, params)
    need = [y for y in range(2016, 2028) if not (use and y in cached["cals"])]
    fresh = _parallel_cals(dd, f, X, need) if need else {}
    for y in range(2016, 2028):
        cals[str(y)] = _cal_json(fresh[y] if y in fresh else cached["cals"][y])
    state_day = int(pd.Timestamp(STATE_DATE).timestamp() // 86400)
    m = dd.year >= 2020
    P = dict(version="ice_hockey boost 2026-12-17", state_date=STATE_DATE, state_day=state_day,
             rater={k: v for k, v in params.items()}, cal=cals, ew_features=bool(M.EW_FEATURES),
             generic_team_rate=float(np.exp(np.mean(np.log((dd.reg_h[m] + dd.reg_a[m]).clip(lower=0.5) / 2)))),
             generic_home=float(np.median(list(st["home"].values()))),
             km=KM.tolist(), kt=KT.tolist(), rows_used=int(len(dd)), last_result_date=str(dd.date.max()))
    json.dump(P, open(os.path.join(HERE, "params.json"), "w"), indent=0)
    with open(os.path.join(HERE, "state.csv"), "w", newline="", encoding="utf8") as fh:
        w = csv.writer(fh)
        w.writerow(["pool", "team", "att", "dfn", "ewt", "ewm", "last_day", "last_date", "n"])
        for k in sorted(st["att"]):
            pl, tm = k.split("|", 1)
            if st["last"][k] is not None and state_day - st["last"][k] > 3 * 365:
                continue  # clubs idle for 3+ years are dropped (a returning club gets the newcomer prior)
            ld = st["last"][k]
            w.writerow([pl, tm, round(st["att"][k], 5), round(st["dfn"][k], 5), round(st["ewt"][k], 4),
                        round(st["ewm"][k], 4), ld,
                        str(pd.Timestamp(ld * 86400, unit="s").date()) if ld is not None else "", st["cnt"][k]])
    with open(os.path.join(HERE, "pools.csv"), "w", newline="", encoding="utf8") as fh:
        w = csv.writer(fh)
        w.writerow(["pool", "mu", "home", "first_day", "games", "mbar"])
        for pl in sorted(st["mu"]):
            w.writerow([pl, round(st["mu"][pl], 6), round(st["home"][pl], 6), st["pool_first"][pl], st["npl"][pl],
                        round(st["mbar"][pl], 6)])
    print("exported", len(dd), "rows; last", dd.date.max())


# ------------------------------------------------------------------ Monte Carlo
def sample_grid(pr, draws, rng):
    """Draw regulation scores from per-game grids pr (n, G, G): returns (n, draws) cell indices."""
    n = pr.shape[0]
    cdf = np.cumsum(pr.reshape(n, -1), axis=1)
    cdf[:, -1] = 1.0
    u = rng.random((n, draws))
    off = np.arange(n)[:, None]
    flat = (cdf + off).ravel()
    idx = np.searchsorted(flat, (u + off).ravel(), side="right").reshape(n, draws) - off * cdf.shape[1]
    return np.minimum(idx, cdf.shape[1] - 1)


def cmd_mc(d, params, draws_per_game=1500, seed=20261217):
    """Simulate every walk-forward test game (2016-2026) draws_per_game times from its pre-game distribution:
    regulation score from the calibrated grid, OT/SO winner from the logistic model. Compares simulated with
    analytic event probabilities (simulation error) and simulated league frequencies with what happened."""
    rng = np.random.default_rng(seed)
    f = M.rate(d, params)
    X = M.rest_features(f, d.stage.to_numpy())
    comps = d.comp.to_numpy()
    yr = d.year.to_numpy()
    hg, ag = d.hg.to_numpy(), d.ag.to_numpy()
    total = 0
    agg = {}
    maxerr = 0.0
    t0 = time.time()
    import pickle
    cp = os.path.join(PRIV, "walk_cals.pkl")
    cached = pickle.load(open(cp, "rb")) if os.path.exists(cp) else {}
    if cached.get("key") != _cal_cache_key(d, params):
        cached = {"cals": {}}
    for y in TEST_YEARS:
        cal = cached["cals"].get(y) or cal_fit(d, f, X, y)
        for c in np.unique(comps[yr == y]):
            ix = np.where((yr == y) & (comps == c))[0]
            cc = cal.get(c, cal["_pooled"])
            for s0 in range(0, len(ix), 400):
                jx = ix[s0:s0 + 400]
                l1 = f["lh"][jx] * np.exp(X[jx] @ cc["gh"])
                l2 = f["la"][jx] * np.exp(X[jx] @ cc["ga"])
                pm, pt, pr = M.final_dists(l1, l2, cc["theta"], cc["beta"], f["mu"][jx])
                cell = sample_grid(pr, draws_per_game, rng)
                x, z = cell // M.G, cell % M.G
                q = 1 / (1 + np.exp(-(cc["beta"][0] + cc["beta"][1] * (np.log(l1) - np.log(l2)))))
                tie = x == z
                otw = rng.random(x.shape) < q[:, None]
                fx = x + (tie & otw)
                fz = z + (tie & ~otw)
                mg, tt = fx - fz, fx + fz
                total += mg.size
                sim = dict(home_win=(mg > 0).mean(), home_m15=(mg > 1.5).mean(), away_p15=(mg < 1.5).mean(),
                           over55=(tt > 5.5).mean(), reg_tie=tie.mean())
                act = dict(home_win=(hg[jx] > ag[jx]).mean(), home_m15=((hg[jx] - ag[jx]) > 1.5).mean(),
                           away_p15=((hg[jx] - ag[jx]) < 1.5).mean(), over55=((hg[jx] + ag[jx]) > 5.5).mean(),
                           reg_tie=(d.reg_h.to_numpy()[jx] == d.reg_a.to_numpy()[jx]).mean())
                an = M.p_margin_gt(pm, 0.5)
                maxerr = max(maxerr, float(np.abs((mg > 0).mean(axis=1) - an).mean()))
                a = agg.setdefault(c, dict(games=0, **{k + "_sim": 0.0 for k in sim}, **{k + "_act": 0.0 for k in act}))
                a["games"] += len(jx)
                for k in sim:
                    a[k + "_sim"] += sim[k] * len(jx)
                    a[k + "_act"] += act[k] * len(jx)
        print("mc year", y, total, "draws", round(time.time() - t0), "s", flush=True)
    rows = []
    for c, a in agg.items():
        g = a.pop("games")
        rows.append(dict(comp=c, games=g, **{k: round(v / g, 4) for k, v in a.items()}))
    pd.DataFrame(rows).sort_values("games", ascending=False).to_csv(os.path.join(RES, "simulation_checks.csv"), index=False)
    simj = os.path.join(RES, "simulation.json")
    old = json.load(open(simj)) if os.path.exists(simj) else {}
    old.update(dict(draws=int(total + old.get("book_bootstrap_draws", 0)), game_draws=int(total),
                    draws_per_game=draws_per_game, worst_chunk_mean_abs_sim_minus_analytic_p_home_win=maxerr, seed=seed))
    json.dump(old, open(simj, "w"), indent=1)
    print("draws", total, "mean |sim-analytic| per game", maxerr)


# ------------------------------------------------------------------ book-line final exam
BOOK = "/tmp/claude-0/s/040641852826/scratchpad/book_lines/BOOK_LINES.csv"


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)


def _teams(r):
    if "home" in r and isinstance(r.get("home"), str) and r.get("home"):
        return r["home"], r.get("away", "")
    t = str(r.get("teams", ""))
    if " @ " in t:
        a, h = t.split(" @ ", 1)
        return h.strip(), a.strip()
    for sep in (" vs ", " v ", " - "):
        if sep in t:
            h, a = t.split(sep, 1)
            return h.strip(), a.strip()
    return t, ""


def match_games(b, d):
    """Find each card's game in the results table: same competition, both clubs (either orientation), UTC date
    within [date-2, date+1] for audited local dates and [date-10, date] for reporting-date upper bounds."""
    import predict as PR
    day = (d.ts.to_numpy() // 86400)
    comps = d.comp.to_numpy()
    out = []
    cache = {}
    for _, r in b.iterrows():
        comp = PR.resolve_comp(str(r["competition"]))
        pool_c = [comp] + (["NHL Preseason", "NHL"] if comp in ("NHL", "NHL Preseason") else [])
        dday = int(pd.Timestamp(str(r["date"])[:10]).timestamp() // 86400)
        lo, hi = (dday - 10, dday) if "UPPER" in str(r.get("date_basis", "")) else (dday - 2, dday + 1)
        m = np.isin(comps, pool_c) & (day >= lo) & (day <= hi)
        ix = np.where(m)[0]
        key = (comp, str(r["home"]), str(r["away"]))
        if key not in cache:
            sub = d.loc[np.isin(comps, pool_c) & (day < dday + 2)]
            lastd = pd.concat([sub[["home", "ts"]].set_axis(["n", "ts"], axis=1),
                               sub[["away", "ts"]].set_axis(["n", "ts"], axis=1)]).groupby("n").ts.max() // 86400
            names = {n: dict(last=int(v)) for n, v in lastd.items()}
            cache[key] = (PR.resolve_team(str(r["home"]), names, dday), PR.resolve_team(str(r["away"]), names, dday))
        h, a = cache[key]
        hit = [i for i in ix if {d.home.iat[i], d.away.iat[i]} == {h, a}]
        if hit:
            i = min(hit, key=lambda j: abs(day[j] - dday))
            out.append(dict(idx=i, mdate=d.date.iat[i], swapped=d.home.iat[i] != h, mh=h, ma=a, cands=tuple(hit)))
        else:
            out.append(dict(idx=-1, mdate=None, swapped=False, mh=h, ma=a, cands=()))
    m = pd.DataFrame(out, index=b.index)
    # series (same two clubs on consecutive days): the logged grades identify which game the card was about. Each
    # card's game is the candidate whose final score reproduces the most logged grades (ties: nearest date, then
    # the earlier game). The score is used only to identify the game, never in a prediction.
    for _, grp in b.groupby(["card_id", "home", "away"]).groups.items():
        cands = m.loc[grp[0], "cands"]
        if len(cands) < 2:
            continue
        dday = int(pd.Timestamp(str(b.loc[grp[0], "date"])[:10]).timestamp() // 86400)
        h = m.loc[grp[0], "mh"]
        best = None
        for i in cands:
            sw = d.home.iat[i] != h
            g = d.iloc[i]
            sc = 0
            for j in grp:
                r = b.loc[j]
                res = str(r["result"]).upper()
                if res not in ("WIN", "LOSS", "PUSH") or str(r["family"]).upper() not in ("HANDICAP", "WINNER", "TOTAL"):
                    continue
                sc += _actual(dict(swapped=sw, family=str(r["family"]).upper(), side=str(r["side"]).upper(),
                                   line="" if pd.isna(r["line"]) else str(r["line"])), g) == res
            key = (sc, -abs(day[i] - dday), -day[i])
            if best is None or key > best[0]:
                best = (key, i, sw)
        for j in grp:
            m.loc[j, ["idx", "mdate", "swapped"]] = [best[1], d.date.iat[best[1]], best[2]]
    m["idx"] = m["idx"].astype(int)
    return m.drop(columns="cands")


def repair_book_rows(b):
    """BOOK_LINES rows whose line is 20.0 on a goals TOTAL/TEAM_TOTAL are team handicaps that the builder mis-parsed
    (contract text "Liberec U20 +1.5 goals", "complement of: MHK Aktobe U20 +4.5"). Rebuild them as HANDICAP rows
    on the named club with the signed line from the text (complements: the other club, line negated). The logged
    result and synthetic flag are kept."""
    import re as _re
    import difflib as _dl
    b = b.copy()
    b["repaired"] = 0
    bad = b.family.isin(["TOTAL", "TEAM_TOTAL"]) & (pd.to_numeric(b.line, errors="coerce") >= 15)
    for j in b.index[bad]:
        txt = str(b.at[j, "contract"])
        comp = txt.startswith("complement of:")
        body = txt.split(":", 1)[1].strip() if comp else txt
        mm = _re.search(r"^(.*?)\s([+-]\d+(?:\.\d+)?)\b", body)
        if not mm:
            b.at[j, "repaired"] = -1
            continue
        team, ln = mm.group(1).strip(), float(mm.group(2))
        sim = lambda x: _dl.SequenceMatcher(None, team.lower(), str(x).lower()).ratio()  # noqa: E731
        side = "HOME" if sim(b.at[j, "home"]) >= sim(b.at[j, "away"]) else "AWAY"
        if comp:
            side, ln = ("AWAY" if side == "HOME" else "HOME"), -ln
        b.loc[j, ["family", "side", "line", "repaired"]] = ["HANDICAP", side, ln, 1]
    return b


def _actual(row, g):
    """Grade a book row from our own results row (for an agreement check only)."""
    hg, ag = (g.ag, g.hg) if row["swapped"] else (g.hg, g.ag)
    fam, side = row["family"], row["side"]
    line = float(row["line"]) if str(row["line"]) not in ("", "nan") else 0.0
    if fam in ("HANDICAP", "WINNER"):
        m = (hg - ag) if side == "HOME" else (ag - hg)
        v = m + (line if fam == "HANDICAP" else 0.0)
    elif fam == "TOTAL":
        v = (hg + ag - line) * (1 if side == "OVER" else -1)
    else:
        return None
    return "WIN" if v > 0 else "LOSS" if v < 0 else "PUSH"


def cmd_book(path=BOOK, seed=7, n_boot=200000):
    import predict as PR
    if not os.path.exists(path):
        print("BOOK_LINES.csv not present:", path)
        return None
    b = pd.read_csv(path)
    b = b[b["sport"].astype(str).str.contains("hockey", case=False)].copy()
    b = repair_book_rows(b)
    d = load()
    mt = match_games(b, d)
    b = b.join(mt)
    out = []
    for _, r in b.iterrows():
        r = r.to_dict()
        date = str(r["date"])[:10]
        upper = "UPPER" in str(r.get("date_basis", ""))
        if r["idx"] >= 0:
            as_of = r["mdate"]  # results dated before the game's own UTC date only
            when = "matched game date"
        elif not upper:
            as_of = str((pd.Timestamp(date) - pd.Timedelta(days=1)).date())
            when = "card date - 1"
        else:  # the game was on `date` or up to 4 days earlier: results dated >= 4 days before `date` only
            as_of = str((pd.Timestamp(date) - pd.Timedelta(days=4)).date())
            when = "unmatched upper-bound date: state as of date - 4"
        g_row = d.iloc[int(r["idx"])] if r["idx"] >= 0 else None
        line = r.get("line", "")
        con = dict(family=str(r["family"]).upper(), side=str(r["side"]).upper(),
                   line="" if pd.isna(line) else str(line), endpoint=str(r.get("endpoint", "FULL_GAME_INCL_OT_SO")),
                   subject=r.get("subject") if isinstance(r.get("subject"), str) else r.get("side_team"))
        p, pp, basis = np.nan, 0.0, when
        if as_of is not None:
            game = dict(sport="Ice Hockey", competition=str(r["competition"]), home=str(r["home"]), away=str(r["away"]),
                        scheduled_start=(as_of if r["idx"] >= 0 else date) + "T12:00:00+00:00",
                        neutral=str(r.get("neutral")) in ("1", "True", "1.0"), lines=[])
            try:
                res = PR.predict(game, [con], as_of=as_of)[0]
                p, pp, basis = res["p"], res.get("p_push", 0.0), when + "; " + res["basis"]
            except Exception as e:  # noqa: BLE001
                basis = "ERROR " + str(e)[:100]
        resv = str(r.get("result", "")).upper()
        y = 1.0 if resv == "WIN" else 0.0 if resv == "LOSS" else np.nan
        pdec = p / (1 - pp) if np.isfinite(p) and pp < 1 else np.nan
        own = _actual(dict(r, family=con["family"], side=con["side"], line=con["line"]), g_row) if g_row is not None else None
        out.append(dict(card=r["card_id"], date=date, date_basis=r.get("date_basis"), competition=r["competition"],
                        home=r["home"], away=r["away"], family=con["family"], side=con["side"], line=con["line"],
                        result=resv, own_grade=own, y=y, repaired=int(r.get("repaired", 0)), p=pdec, p_push=pp, matched=r["idx"] >= 0, as_of=as_of,
                        basis=basis))
    o = pd.DataFrame(out)
    o["synthetic_side"] = b["synthetic_side"].fillna(0).astype(int).to_numpy()
    o["game_key"] = b["game_key"].astype(str).to_numpy()
    o.to_csv(os.path.join(PRIV, "book_line_predictions.csv"), index=False)
    ok = o[np.isfinite(o.p) & np.isfinite(o.y)].copy()
    ok["pick_p"] = np.where(ok.p >= 0.5, ok.p, 1 - ok.p)
    ok["pick_y"] = np.where(ok.p >= 0.5, ok.y, 1 - ok.y)
    agree = o[o.own_grade.notna() & o.result.isin(["WIN", "LOSS", "PUSH"])]
    res = dict(rows_in_file=int(len(b)), rows_matched_to_results=int(o.matched.sum()), rows_covered=int(len(ok)),
               logged_rows_covered=int((ok.synthetic_side == 0).sum()), games_covered=int(ok.game_key.nunique()),
               rows_repaired_misparsed_handicap=int((o.repaired == 1).sum()),
               unmatched_upper_bound_rows=int(((~o.matched) & o.date_basis.astype(str).str.contains("UPPER")).sum()),
               result_agreement_with_own_results=float((agree.own_grade == agree.result).mean()) if len(agree) else None,
               brier_rows=float(((ok.p - ok.y) ** 2).mean()), brier_coinflip=0.25,
               logloss_rows=float(ll(ok.p.to_numpy(), ok.y.to_numpy()).mean()), logloss_coinflip=float(np.log(2)))
    rng = np.random.default_rng(seed)
    n_gb = 20000
    tiers = []
    # set A "logged": each logged side (synthetic_side=0); the model backs it when p >= 0.5, else its complement.
    # set B "all_rows": every row (logged and complement sides) whose own p > 0.5 (+ margin).
    # set C "logged_unique": logged sides with the same game, family, side and line counted once (several cards
    # and views carry the same bet)
    # sets "logged_<FAMILY>": the logged set split by family. Only TOTAL (and roughly HANDICAP) lines are priced near
    # even money; WINNER (moneyline) sides and +-1.5 puck lines usually are not, so 52.38% is not their break-even.
    fams = sorted(ok.family.unique())
    for setname in ["logged", "logged_unique", "all_rows", "logged_excl_WINNER"] + ["logged_" + f for f in fams]:
        for thr in (0.0, 0.03, 0.05, 0.08):
            if setname.startswith("logged"):
                s_ = ok[(ok.synthetic_side == 0) & ((ok.pick_p - 0.5) >= thr)]
                if setname[7:] in fams:
                    s_ = s_[s_.family == setname[7:]]
                if setname == "logged_excl_WINNER":
                    s_ = s_[s_.family != "WINNER"]
                if setname == "logged_unique":
                    s_ = s_.drop_duplicates(["game_key", "family", "side", "line"])
                hits = s_.pick_y.to_numpy()
            else:
                s_ = ok[(ok.p - 0.5) >= max(thr, 1e-12)]
                hits = s_.y.to_numpy()
            k, n = int(hits.sum()), int(len(hits))
            lo, hi = wilson(k, n)
            if n:
                gk = pd.factorize(s_.game_key)[0]
                ng = gk.max() + 1
                hs = np.bincount(gk, weights=hits, minlength=ng)
                ns = np.bincount(gk, minlength=ng).astype(float)
                bi = rng.integers(0, ng, size=(n_gb, ng))
                boot = hs[bi].sum(axis=1) / ns[bi].sum(axis=1)
                perm = float((rng.binomial(n, 0.5238, size=n_boot) >= k).mean())
            else:
                boot, perm, ng = np.array([np.nan]), np.nan, 0
            tiers.append(dict(set=setname, edge_at_least=thr, n=n, games=int(ng), hits=k, boot_draws=int(n_gb * ng),
                              hit_rate=k / n if n else np.nan, wilson_lo=lo, wilson_hi=hi,
                              game_boot_lo=float(np.nanpercentile(boot, 2.5)), game_boot_hi=float(np.nanpercentile(boot, 97.5)),
                              p_value_vs_breakeven=perm,
                              beats_breakeven_with_interval=bool(n and lo > 0.5238 and np.nanpercentile(boot, 2.5) > 0.5238)))
    pd.DataFrame(tiers).to_csv(os.path.join(RES, "book_line_test.csv"), index=False)
    lg_ = ok[ok.synthetic_side == 0]
    by = lg_.groupby("family").agg(n=("pick_y", "size"), hit=("pick_y", "mean"), mean_pick_p=("pick_p", "mean"),
                                   brier=("p", lambda x: float(((x - lg_.loc[x.index, "y"]) ** 2).mean()))).reset_index()
    by.to_csv(os.path.join(RES, "book_line_by_family.csv"), index=False)
    byc = lg_.groupby("competition").agg(n=("pick_y", "size"), hit=("pick_y", "mean")).reset_index()
    byc.to_csv(os.path.join(RES, "book_line_by_competition.csv"), index=False)
    simj = os.path.join(RES, "simulation.json")
    old = json.load(open(simj)) if os.path.exists(simj) else {}
    old["book_bootstrap_draws"] = int(sum(t["boot_draws"] for t in tiers) + n_boot * len(tiers))
    old["draws"] = int(old.get("game_draws", 0) + old["book_bootstrap_draws"])
    json.dump(old, open(simj, "w"), indent=1)
    json.dump(res, open(os.path.join(RES, "book_line_summary.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))
    print(pd.DataFrame(tiers).to_string())
    print(by.to_string())
    print(byc.to_string())
    return res


def cmd_blend():
    """Ensemble check on the private fold predictions: logit blend w*boost + (1-w)*baseline for every event column,
    w chosen on the selection years 2016-2019 only (one w for margin events, one for total events), then reported
    on the untouched 2020-2026 games."""
    fp = pd.read_csv(os.path.join(PRIV, "fold_predictions.csv.gz"))
    fp["year"] = fp.date.str[:4].astype(int)
    u = (fp.hg - fp.ag).to_numpy(float)
    v = (fp.hg + fp.ag).to_numpy(float)
    ok = fp[[f"b_m{k}" for k in KM] + [f"z_m{k}" for k in KM]].notna().all(axis=1).to_numpy()
    lg = lambda p: np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))  # noqa: E731
    rows = []
    for fam, ks, tgt, pre in (("margin", KM, u, "m"), ("total", KT, v, "t")):
        B = np.column_stack([fp[f"b_{pre}{k}"] for k in ks])
        Z = np.column_stack([fp[f"z_{pre}{k}"] for k in ks])
        Y = (tgt[:, None] > ks[None, :]).astype(float)
        sel = ok & fp.year.between(2016, 2019).to_numpy()
        unt = ok & fp.year.between(2020, 2026).to_numpy()

        def score(w, m):
            p = 1 / (1 + np.exp(-(w * lg(B[m]) + (1 - w) * lg(Z[m]))))
            return float(ll(p, Y[m]).mean())
        grid_w = np.round(np.arange(0, 1.0001, 0.05), 2)
        ss = [score(w, sel) for w in grid_w]
        wb = float(grid_w[int(np.argmin(ss))])
        rows.append(dict(family=fam, w_boost_chosen_2016_2019=wb, ll_select_boost=score(1.0, sel),
                         ll_select_blend=min(ss), ll_untouched_boost=score(1.0, unt),
                         ll_untouched_baseline=score(0.0, unt), ll_untouched_blend=score(wb, unt),
                         untouched_games=int(unt.sum())))
    r = pd.DataFrame(rows)
    r.to_csv(os.path.join(RES, "ensemble_check.csv"), index=False)
    print(r.to_string())
    return r


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "walk"
    if cmd == "blend":
        cmd_blend()
        sys.exit(0)
    if cmd == "baseline":
        import pickle
        d = load()
        Z = baseline_walk(d)
        zkey = str(len(d)) + "|" + str(int(d.ts.sum())) + "|" + str(int(d.hg.sum()))
        pickle.dump(dict(key=zkey, Z=Z), open(os.path.join(PRIV, "baseline_walk.pkl"), "wb"))
        print("baseline cached")
        sys.exit(0)
    d = load()
    print(len(d), "games", flush=True)
    pfile = os.path.join(PRIV, "rater_params.json")
    if cmd == "tune":
        tune(d)
    elif cmd == "walk":
        cmd_walk(d, json.load(open(pfile)))
    elif cmd == "export":
        cmd_export(d, json.load(open(pfile)))
    elif cmd == "mc":
        cmd_mc(d, json.load(open(pfile)))
    elif cmd == "book":
        cmd_book()
