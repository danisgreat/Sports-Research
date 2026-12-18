"""Model search record for the rugby union lane (walk-forward only; no line enters anything).

Run (repository root): OMP_NUM_THREADS=2 python3 research/model_boost_2026_12_17/rugby_union/experiments.py
Compares, on the same 15s games of 2016-2026 (each year predicted by models refitted on 1 January from earlier games):
  engines_only      Kalman attack/defence engines (margin engine + total engine), no second stage
  current_approach  the repository's ridge on rolling ratings (baseline.py)
  ridge_stage       engines + current-approach design rows -> ridge (the committed winner)
  gbm_direct        HistGradientBoosting on the same features
  gbm_residual      ridge + HistGradientBoosting fitted to the ridge's out-of-time residuals (residuals of earlier years)
  blend_ridge_gbm   0.5 ridge + 0.5 gbm_direct
Selection rule (fixed before looking at 2021-2026): choose on 2016-2020 margin+total RMSE, confirm on 2021-2026.
Writes results/experiments_models.csv.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2]))
import model as M  # noqa: E402
import baseline as B  # noqa: E402


def main():
    t0 = time.time()
    P = json.loads((HERE / "params/config.json").read_text())
    d = M.load_games()
    om, ot = M.engines(d, P)
    x = M.design_x(d)
    XM, XT, km, kt = M.feature_blocks(d, om, ot, x, P["comps"])
    y = d.date.str[:4].astype(int).to_numpy()
    known = d.day.to_numpy() + 1
    lane = d.lane.eq("15s").to_numpy()
    m, t = d.margin.to_numpy(float), d.total.to_numpy(float)
    _, bpred, _ = B.run(d, years=range(2008, 2027))
    preds = {k: (np.full(len(d), np.nan), np.full(len(d), np.nan)) for k in
             ("engines_only", "ridge_stage", "gbm_direct", "gbm_residual", "blend_ridge_gbm")}
    preds["engines_only"] = (km.copy(), kt.copy())
    preds["current_approach"] = (bpred[:, 0], bpred[:, 1])
    gb = dict(max_iter=300, learning_rate=0.04, max_leaf_nodes=15, min_samples_leaf=80, l2_regularization=1.0,
              random_state=0)
    ridge_oot_m, ridge_oot_t = np.full(len(d), np.nan), np.full(len(d), np.nan)
    for yr in range(2010, 2027):
        start = date(yr, 1, 1).toordinal()
        tr = lane & (known <= start) & (y >= P["train_from"])
        te = lane & (y == yr)
        if tr.sum() < 1000 or not te.any():
            continue
        rm = M.ridge_apply(M.ridge_fit(XM[tr], m[tr], P["alpha_m"]), XM[te])
        rt = M.ridge_apply(M.ridge_fit(XT[tr], t[tr], P["alpha_t"]), XT[te])
        ridge_oot_m[te], ridge_oot_t[te] = rm, rt
        if yr < 2016:
            continue
        preds["ridge_stage"][0][te], preds["ridge_stage"][1][te] = rm, rt
        gm = HistGradientBoostingRegressor(**gb).fit(XT[tr], m[tr]).predict(XT[te])
        gt = HistGradientBoostingRegressor(**gb).fit(XT[tr], t[tr]).predict(XT[te])
        preds["gbm_direct"][0][te], preds["gbm_direct"][1][te] = gm, gt
        preds["blend_ridge_gbm"][0][te], preds["blend_ridge_gbm"][1][te] = (rm + gm) / 2, (rt + gt) / 2
        # residual stage on out-of-time ridge residuals of earlier years only
        rr = tr & np.isfinite(ridge_oot_m)
        if rr.sum() > 2000:
            g2 = dict(gb, max_iter=150, learning_rate=0.03)
            em = HistGradientBoostingRegressor(**g2).fit(XT[rr], m[rr] - ridge_oot_m[rr]).predict(XT[te])
            et = HistGradientBoostingRegressor(**g2).fit(XT[rr], t[rr] - ridge_oot_t[rr]).predict(XT[te])
            preds["gbm_residual"][0][te], preds["gbm_residual"][1][te] = rm + em, rt + et
        print(yr, round(time.time() - t0, 1), flush=True)
    common = lane & (y >= 2016) & np.all([np.isfinite(v[0]) & np.isfinite(v[1]) for v in preds.values()], axis=0)
    rows = []
    for name, (a, b) in preds.items():
        for per, lo, hi in (("2016-2020 selection", 2016, 2020), ("2021-2026 confirmation", 2021, 2026),
                            ("2016-2026 all", 2016, 2026)):
            k = common & (y >= lo) & (y <= hi)
            rows.append(dict(model=name, period=per, games=int(k.sum()),
                             margin_mae=np.abs(a - m)[k].mean(), margin_rmse=np.sqrt(((a - m) ** 2)[k].mean()),
                             total_mae=np.abs(b - t)[k].mean(), total_rmse=np.sqrt(((b - t) ** 2)[k].mean())))
    r = pd.DataFrame(rows)
    r["sum_rmse"] = r.margin_rmse + r.total_rmse
    r.round(4).to_csv(HERE / "results/experiments_models.csv", index=False)
    print(r.round(3).to_string())
    print("seconds", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
