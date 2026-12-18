"""Walk-forward validation, model selection, calibration, Monte Carlo and the final fit (research only).

    python research/model_boost_2026_12_17/cricket/data.py        # private tables from Cricsheet
    python research/model_boost_2026_12_17/cricket/validate.py    # everything below, ~15 CPU minutes

1. Features: model.build_table (strictly lagged; results enter the day after they happen).
2. Mean models per target, refitted every 1 January 2012..2026 on all earlier rows, predicting that year only:
   ridge / ridge on target relative to the competition level / gradient boosting on the residual of the
   multiplicative naive estimate / their averages. The winner per target is chosen on 2012-2017 only.
3. Predictive distribution: residuals of earlier years' out-of-time predictions, scaled by sd = a + b*mu and kept
   as an empirical (smoothed) shape. Integer lines push.
4. Metrics on 2016-2026 and on 2018-2026 (never used for any choice) against the repository's current approach
   (baseline.py) on the same innings: MAE/RMSE, Brier and log loss of P(Y > k) on a grid of lines around each
   competition's lagged typical score, calibration deciles.
5. Monte Carlo: joint (early overs, full innings) draws for every test innings; chase simulation for a named side
   that bats second; bootstrap of the book-line test.
6. Final fit through 15 Dec 2026 -> params/model_params.json and params/state.json (committed, small).
No bookmaker price or line enters any fit, feature or selection.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import baseline as B  # noqa: E402
import model as M  # noqa: E402

PRIV = Path(os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/cricket"))
RES = HERE / "results"
PAR = HERE / "params"
CUTOFF = "2026-12-15"
YEARS = range(2012, 2027)
DEV = (2012, 2017)
TEST = (2016, 2026)
CLEAN = (2018, 2026)
KINDS = ("ridge", "ridge_rel", "gbm", "ens", "ens_rel")
PERIOD_COLS = M.FEATURES + ["inns2"]
# key: (fmt group, y column rule, innings used in fitting, naive column, level column, candidate kinds)
TARGETS = {
    "T20_total": ("T20", "total", (1,), "naive_tot", "lvl_tot", KINDS),
    "T20_p": ("T20", "pmain", (1, 2), "naive_p", "lvl_p", KINDS),
    "ODI_total": ("ODI", "total", (1,), "naive_tot", "lvl_tot", KINDS),
    "ODI_o10": ("ODI", "o10", (1, 2), "naive_p", "lvl_p", KINDS),
    "ODI_o5": ("ODI", "o5", (1, 2), "naive_p", "lvl_p", KINDS),
}
for _k in (4, 5, 8, 10, 12, 15):
    TARGETS[f"T20_o{_k}"] = ("T20only", f"o{_k}", (1, 2), "naive_p", "lvl_p", ("ridge_rel",))
for _k in (15, 20, 25, 30, 35, 40):
    TARGETS[f"ODI_o{_k}"] = ("ODI", f"o{_k}", (1, 2), "naive_p", "lvl_p", ("ridge_rel",))
TYPICAL_SD = {"total": {"T20": 32.0, "ODI": 62.0}, "p": {"T20": 11.0, "ODI": 10.0}}


# ------------------------------------------------------------------------------------------------ data
def load_table(rebuild=False):
    path = PRIV / "features.parquet"
    if path.exists() and not rebuild:
        return pd.read_parquet(path)
    inn = pd.read_parquet(PRIV / "innings.parquet")
    pl = pd.read_parquet(PRIV / "players.parquet")
    X, state, inn2 = M.build_table(inn, pl)
    t = pd.concat([inn2.drop(columns=["cum_runs", "cum_wkts", "xi_bat", "xi_bowl"]),
                   pd.DataFrame(X, columns=M.FEATURES)], axis=1)
    t.to_parquet(path)
    return t


def prepare(t):
    t = t.copy()
    t["year"] = t.date.dt.year
    t["inns2"] = (t.inns == 2).astype(float)
    t["y_pmain"] = np.select([t.fmt.eq("ODI"), t.fmt.eq("HUN")], [t.y_o10, t.y_o5], t.y_o6)
    t["valid_pmain"] = np.select([t.fmt.eq("ODI"), t.fmt.eq("HUN")], [t.valid_o10, t.valid_o5],
                                 t.valid_o6).astype(bool)
    return t.reset_index(drop=True)


def target_arrays(t, key):
    grp, rule, inns, naive, level, kinds = TARGETS[key]
    if grp == "T20":
        gm = t.fmt.ne("ODI")
    elif grp == "T20only":
        gm = t.fmt.eq("T20")
    else:
        gm = t.fmt.eq("ODI")
    if rule == "total":
        y, v = t.y_total.to_numpy(float), t.valid_total.to_numpy(bool)
    elif rule == "pmain":
        y, v = t.y_pmain.to_numpy(float), t.valid_pmain.to_numpy(bool)
    else:
        y, v = t[f"y_{rule}"].to_numpy(float), t[f"valid_{rule}"].to_numpy(bool)
    ok = gm.to_numpy() & v & np.isfinite(y) & t.inns.isin(inns).to_numpy() & np.isfinite(t[level].to_numpy(float))
    cols = M.FEATURES if inns == (1,) else PERIOD_COLS
    return y, ok, cols, naive, level, kinds


# ------------------------------------------------------------------------------------------------ fitting
def fit_kind(X, y, cols, naive, level, kind):
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xz = M.impute(X, med)
    mu, sd = Xz.mean(0), Xz.std(0) + 1e-9
    rel = kind.endswith("_rel")
    lv = Xz[:, cols.index(level)] if rel else np.ones(len(Xz))
    m = {"cols": list(cols), "med": med.tolist(), "mu": mu.tolist(), "sd": sd.tolist(), "rel": rel,
         "naive": naive, "level": level, "kind": kind, "ridge": None, "gbm": None}
    if kind.startswith(("ridge", "ens")):
        r = Ridge(alpha=10).fit((Xz - mu) / sd, y / lv)
        m["ridge"] = {"coef": r.coef_.tolist(), "b": float(r.intercept_)}
    if kind.startswith(("gbm", "ens")):
        base = Xz[:, cols.index(naive)]
        args = (dict(max_iter=150, learning_rate=0.04, max_leaf_nodes=8, min_samples_leaf=100) if rel else
                dict(max_iter=250, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=50))
        g = HistGradientBoostingRegressor(l2_regularization=1.0, random_state=0, **args).fit(Xz, (y - base) / lv)
        m["gbm"] = M.export_trees(g)
    return m


def walk_forward(args):
    """OOS predictions of every candidate for one target; also saves the per-year models (private)."""
    key, t = args
    y, ok, cols, naive, level, kinds = target_arrays(t, key)
    X = t[cols].to_numpy(float)
    year = t.year.to_numpy()
    oos = {k: np.full(len(t), np.nan) for k in kinds}
    store = PRIV / "wf_models"
    store.mkdir(exist_ok=True)
    with threadpool_limits(1):
        for Y in YEARS:
            tr = ok & (year < Y) & (year >= 2003)
            te = ok & (year == Y)
            if tr.sum() < 300 or not te.any():
                continue
            fitted = {}
            for k in kinds:
                m = fit_kind(X[tr], y[tr], cols, naive, level, k)
                oos[k][te] = M.predict_mean(m, X[te])
                fitted[k] = m
            (store / f"{key}_{Y}.json").write_text(json.dumps(fitted))
    return key, oos


# ------------------------------------------------------------------------------------------------ distributions
def make_dist(resid, mu, bw=0.12):
    resid, mu = np.asarray(resid, float), np.asarray(mu, float)
    A = np.column_stack([np.ones_like(mu), mu])
    a, b = np.linalg.lstsq(A, np.abs(resid) * math.sqrt(math.pi / 2), rcond=None)[0]
    d = {"sd_a": float(a), "sd_b": float(b), "sd_min": 3.0, "bw": bw}
    z = resid / M.sd_of(d, mu)
    d["zq"] = np.round(np.quantile(z, np.linspace(0.0005, 0.9995, 1000)), 5).tolist()
    d["n"] = int(len(z))
    return d


def lines_for(t, y, ok, key, test_mask):
    """Grid of lines per test row: the competition's mean of the target over its last 100 earlier rows (lagged),
    rounded to .5, plus offsets of 0.5 and 1 typical sd either way."""
    grp = TARGETS[key][0]
    rule = TARGETS[key][1]
    fam = "total" if rule == "total" else "p"
    sd = TYPICAL_SD[fam]["ODI" if grp == "ODI" else "T20"]
    if fam == "p" and rule not in ("pmain", "o10", "o5"):
        sd = sd * (int(rule[1:]) / (10 if grp == "ODI" else 6)) ** 0.6
    base = np.full(len(t), np.nan)
    comp = t.comp.to_numpy()
    day = t.day.to_numpy()
    hist = {}
    order = np.argsort(day, kind="stable")
    i = 0
    while i < len(order):
        j = i
        while j < len(order) and day[order[j]] == day[order[i]]:
            j += 1
        for q in order[i:j]:
            h = hist.get(comp[q])
            if h:
                base[q] = np.mean(h[-100:])
        for q in order[i:j]:
            if ok[q] and t.inns.iat[q] == 1:
                hist.setdefault(comp[q], []).append(y[q])
        i = j
    offs = np.array([-1, -0.5, 0, 0.5, 1]) * sd
    L = np.floor(base[:, None] + offs[None, :]) + 0.5
    L[~test_mask] = np.nan
    return L


# ------------------------------------------------------------------------------------------------ metrics
def prob_metrics(p, hit):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return float(np.mean((p - hit) ** 2)), float(-np.mean(hit * np.log(p) + (1 - hit) * np.log(1 - p)))


def baseline_oos(t, pcol):
    """Current approach: OOS projected (period, total) pairs for innings-1 rows and kernel P at given lines."""
    i1 = t.inns.eq(1).to_numpy()
    recs = t.loc[i1, ["day", "comp", "bat", "bowl", "y_total", "valid_total"]].assign(
        y_p=t.loc[i1, pcol].to_numpy(float)).to_dict("records")
    X, ok = B.design(recs)
    sub = t[i1].reset_index(drop=True)
    proj = np.full((len(sub), 2), np.nan)
    yv = np.column_stack([sub[pcol].to_numpy(float), sub.y_total.to_numpy(float)])
    for grp in ("T20", "ODI"):
        gm = (sub.fmt.ne("ODI") if grp == "T20" else sub.fmt.eq("ODI")).to_numpy()
        okv = ok & gm & sub.valid_total.to_numpy() & np.isfinite(yv).all(1)
        for Y in YEARS:
            tr = okv & (sub.year.to_numpy() < Y)
            te = ok & gm & (sub.year.to_numpy() == Y)
            if tr.sum() < 100 or not te.any():
                continue
            proj[te] = B.predict(B.fit(X[tr], yv[tr]), X[te])
    full = np.full((len(t), 2), np.nan)
    full[np.where(i1)[0]] = proj
    return full, yv


def baseline_probs(t, proj, ycol_idx, L, rows, pcol):
    """engine.distribution kernel archive per competition (earlier years only), P(Y > line)."""
    out = np.full(L.shape, np.nan)
    push = np.full(L.shape, np.nan)
    yv = np.column_stack([t[pcol].to_numpy(float), t.y_total.to_numpy(float)])
    good = np.isfinite(proj).all(1) & np.isfinite(yv).all(1) & t.valid_total.to_numpy() & t.inns.eq(1).to_numpy()
    year = t.year.to_numpy()
    comp = t.comp.to_numpy()
    fmtg = np.where(t.fmt.eq("ODI"), "ODI", "T20")
    for Y in YEARS:
        rows_y = rows & (year == Y)
        for c in np.unique(comp[rows_y]):
            arch = good & (year < Y) & (comp == c)
            if arch.sum() < B.MIN_TEAM * 20:
                arch = good & (year < Y) & (fmtg == fmtg[np.where(rows_y & (comp == c))[0][0]])
            if arch.sum() < 80:
                continue
            for q in np.where(rows_y & (comp == c))[0]:
                th = np.array([(ycol_idx, l) for l in L[q]])
                out[q], push[q] = B.kernel_probs(proj[arch], yv[arch], proj[q], th)
    return out, push


def main():
    t0 = time.time()
    RES.mkdir(exist_ok=True)
    PAR.mkdir(exist_ok=True)
    t = prepare(load_table(rebuild="--rebuild" in sys.argv))
    t = t[t.date <= pd.Timestamp("2026-12-16")].reset_index(drop=True)
    t["day"] = t.date.map(lambda d: d.toordinal())
    # ---- 2. walk-forward for every target (2 processes)
    cache = PRIV / "oos.npz"
    if cache.exists() and "--refit" not in sys.argv:
        z = np.load(cache, allow_pickle=True)
        oos = z["oos"].item()
    else:
        oos = {}
        with ProcessPoolExecutor(2) as ex:
            for key, o in ex.map(walk_forward, [(k, t) for k in TARGETS]):
                oos[key] = o
                print("wf", key, round(time.time() - t0), flush=True)
        np.savez(cache, oos=np.array(oos, dtype=object))
    year = t.year.to_numpy()
    i1 = t.inns.eq(1).to_numpy()
    # ---- selection on 2012-2017
    sel_rows, chosen = [], {}
    for key in TARGETS:
        y, ok, *_ = target_arrays(t, key)
        dev = ok & i1 & (year >= DEV[0]) & (year <= DEV[1])
        best = None
        for k, p in oos[key].items():
            m = dev & np.isfinite(p)
            mae = float(np.abs(p[m] - y[m]).mean()) if m.any() else np.nan
            sel_rows.append(dict(target=key, kind=k, dev_n=int(m.sum()), dev_mae=round(mae, 4)))
            if best is None or mae < best[1]:
                best = (k, mae)
        chosen[key] = best[0]
    pd.DataFrame(sel_rows).to_csv(RES / "selection.csv", index=False)
    print("chosen", chosen, flush=True)
    # ---- 3. distributions from earlier years' OOS residuals; P on the line grid
    metrics, calib, by_comp = [], [], []
    dist_final = {}
    wf_dists = {}
    pmodel_store = {}
    base_cache = {}
    for key in TARGETS:
        y, ok, *_ = target_arrays(t, key)
        mu = oos[key][chosen[key]]
        have = ok & np.isfinite(mu)
        rule = TARGETS[key][1]
        testm = have & i1 & (year >= TEST[0])
        L = lines_for(t, y, ok, key, testm)
        P = np.full(L.shape, np.nan)
        for Y in range(TEST[0], 2027):
            pool = have & (year < Y) & (year >= Y - 6) & (i1 if rule == "total" else True)
            d = make_dist(y[pool] - mu[pool], mu[pool])
            wf_dists.setdefault(key, {})[str(Y)] = d
            rows = testm & (year == Y)
            if rows.any():
                for j in range(L.shape[1]):
                    sdv = M.sd_of(d, mu[rows])
                    P[rows, j] = 1 - M.cdf(d, (L[rows, j] - mu[rows]) / sdv)
        pool = have & (year >= 2020) & (i1 if rule == "total" else True)
        dist_final[key] = make_dist(y[pool] - mu[pool], mu[pool])
        pmodel_store[key] = (P, L)
        # baseline on the same innings (main targets only)
        bcol = {"T20_total": ("y_pmain", 1), "T20_p": ("y_pmain", 0), "ODI_total": ("y_o10", 1),
                "ODI_o10": ("y_o10", 0), "ODI_o5": ("y_o5", 0)}.get(key)
        PB = None
        if bcol:
            pcol, idx = bcol
            if pcol not in base_cache:
                base_cache[pcol] = baseline_oos(t, pcol)
            proj, _ = base_cache[pcol]
            same = testm & np.isfinite(proj).all(1)
            PB, _ = baseline_probs(t, proj, idx, L, same, pcol)
        hit = (y[:, None] > L).astype(float)
        for per, (a, b) in (("2016-2026", TEST), ("2018-2026", CLEAN)):
            rows = testm & (year >= a) & (year <= b)
            if PB is not None:
                rows = rows & np.isfinite(PB).all(1)
            m = rows[:, None] & np.isfinite(P)
            for name, pp, mm in (("model", P, oos[key][chosen[key]]), ("baseline", PB, None)):
                if pp is None:
                    continue
                if name == "baseline":
                    proj = base_cache[bcol[0]][0]
                    mm = proj[:, bcol[1]]
                br, ll = prob_metrics(pp[m], hit[m])
                metrics.append(dict(target=key, model=name if name == "baseline" else chosen[key], period=per,
                                    innings=int(rows.sum()), mae=round(float(np.abs(mm[rows] - y[rows]).mean()), 3),
                                    rmse=round(float(np.sqrt(((mm[rows] - y[rows]) ** 2).mean())), 3),
                                    bias=round(float((y[rows] - mm[rows]).mean()), 3),
                                    brier=round(br, 5), logloss=round(ll, 5), pairs=int(m.sum())))
            # flat reference: competition base rate of the same lines from earlier rows is ~ the 0.5 line;
            if per == "2016-2026":
                pm = P[m]
                hm = hit[m]
                dec = np.clip((pm * 10).astype(int), 0, 9)
                for k in range(10):
                    s = dec == k
                    if s.any():
                        calib.append(dict(target=key, decile=k, n=int(s.sum()), mean_p=round(float(pm[s].mean()), 4),
                                          observed=round(float(hm[s].mean()), 4)))
                comps = t.comp.to_numpy()
                for c in pd.unique(comps[rows]):
                    cm = rows & (comps == c)
                    if cm.sum() < 30:
                        continue
                    mc = cm[:, None] & np.isfinite(P)
                    br, ll = prob_metrics(P[mc], hit[mc])
                    row = dict(target=key, comp=c, innings=int(cm.sum()),
                               mae=round(float(np.abs(mu[cm] - y[cm]).mean()), 3), brier=round(br, 5))
                    if PB is not None:
                        brb, _ = prob_metrics(PB[mc], hit[mc])
                        row.update(base_mae=round(float(np.abs(base_cache[bcol[0]][0][cm, bcol[1]] - y[cm]).mean()), 3),
                                   base_brier=round(brb, 5))
                    by_comp.append(row)
        print("metrics", key, round(time.time() - t0), flush=True)
    (PRIV / "wf_dists.json").write_text(json.dumps(wf_dists))
    pd.DataFrame(metrics).to_csv(RES / "metrics.csv", index=False)
    pd.DataFrame(calib).to_csv(RES / "calibration.csv", index=False)
    pd.DataFrame(by_comp).to_csv(RES / "by_competition.csv", index=False)
    np.savez(PRIV / "oos_probs.npz", **{k + "_P": v[0] for k, v in pmodel_store.items()},
             **{k + "_L": v[1] for k, v in pmodel_store.items()})
    # ---- chase model and Monte Carlo
    import simulate as S
    chase = S.fit_chase(t, oos, chosen, dist_final)
    draws = S.monte_carlo(t, oos, chosen, RES)
    draws += chase.get("draws", 0)
    # ---- 6. final fit through the cutoff
    final = {}
    cut = t.date <= pd.Timestamp(CUTOFF)
    for key in TARGETS:
        y, ok, cols, naive, level, _ = target_arrays(t, key)
        okc = ok & cut.to_numpy()
        with threadpool_limits(2):
            final[key] = fit_kind(t[cols].to_numpy(float)[okc], y[okc], cols, naive, level, chosen[key])
        final[key]["dist"] = dist_final[key]
        final[key]["rows"] = int(okc.sum())
    blob = {"cutoff": CUTOFF, "params": M.P, "targets": final, "chase": {k: v for k, v in chase.items() if k != "draws"},
            "source": "Cricsheet all_json.zip 2026-12-16 (ODC-BY)", "chosen": chosen}
    (PAR / "model_params.json").write_text(json.dumps(blob, separators=(",", ":")))
    inn = pd.read_parquet(PRIV / "innings.parquet")
    pl = pd.read_parquet(PRIV / "players.parquet")
    _, state, _ = M.build_table(inn, pl, until=CUTOFF)
    (PAR / "state.json").write_text(json.dumps(compact_state(state), separators=(",", ":")))
    sim = {"draws_joint_monte_carlo": int(draws - chase.get("draws", 0)), "draws_chase": int(chase.get("draws", 0)),
           "draws_validate": int(draws), "draws": int(draws), "seed": S.SEED}
    (RES / "simulation.json").write_text(json.dumps(sim, indent=1))
    print("done", round(time.time() - t0), flush=True)


def compact_state(state):
    """Keep what features() reads: drop player records no current team sheet uses; round floats."""
    keep = {p for xi in state["sheet"].values() for p in xi}

    def rnd(x):
        if isinstance(x, float):
            return round(x, 5)
        if isinstance(x, list):
            return [rnd(v) for v in x]
        if isinstance(x, dict):
            return {k: rnd(v) for k, v in x.items()}
        return x

    s = dict(state)
    s["bat"] = {k: v for k, v in state["bat"].items() if k.split("|")[0] in keep}
    s["bowl"] = {k: v for k, v in state["bowl"].items() if k.split("|")[0] in keep}
    return rnd(s)


if __name__ == "__main__":
    main()
