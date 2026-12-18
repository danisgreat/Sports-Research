#!/usr/bin/env python3
"""Coordinate-descent tuning of the rating engine on PRE-TEST seasons only (AFL 2000-2015; AFLW 2017-2020 for the
AFLW-only multipliers). Test years 2016-2026 are never seen here. Writes results/tuning_log.csv and params/rating.json."""
import json
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import model as M  # noqa: E402

PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/australian_rules")
SPACE = dict(
    k=[0.04, 0.05, 0.06, 0.07, 0.075, 0.08, 0.09, 0.1, 0.12],
    k_t=[0.02, 0.03, 0.04, 0.05, 0.06, 0.075, 0.09, 0.11],
    k_early=[1.0, 1.3, 1.6, 2.0, 2.5],
    early_n=[2, 4, 6, 8],
    k_L=[0.001, 0.002, 0.004, 0.008, 0.012, 0.02],
    w_pts=[0.0, 0.2, 0.3, 0.45, 0.6, 0.8, 1.0],
    regress=[0.4, 0.5, 0.55, 0.62, 0.7, 0.8, 0.9],
    regress_t=[0.2, 0.4, 0.55, 0.7, 0.8, 0.9, 1.0],
    new_team=[-12.0, -20.0, -30.0, -40.0, -55.0],
    h0=[-2.0, -1.0, 0.0, 1.0, 2.5, 4.0],
    h_inter=[0.0, 2.5, 5.0, 7.5, 10.0, 14.0],
    h_km=[0.0, 1.5, 3.0, 5.0],
    h_fam=[0.0, 1.5, 3.0, 4.5, 6.0, 8.0],
    gap=[60, 100],
    final_k=[0.5, 1.0, 1.5],
)


def load():
    g = pd.read_csv(os.path.join(PRIV, "tables/games.csv"))
    g = g[(g.comp == "AFLW") | (g.season >= 1985)]
    return M.prep(g)


def score(d, r, mask):
    pm = r["eh"] - r["ea"]
    pt = r["eh"] + r["ea"]
    return float(np.abs(d.margin.to_numpy() - pm)[mask].mean() + np.abs(d.total.to_numpy() - pt)[mask].mean())


def main():
    d = load()
    mask = ((d.comp == "AFL") & d.year.between(2000, 2015)).to_numpy()
    best = dict(M.DEFAULT)
    bs = score(d, M.rate(d, best), mask)
    log = [dict(best, obj=bs, rnd=0)]
    t0 = time.time()
    for rnd in range(1, 4):
        moved = False
        for key, vals in SPACE.items():
            for v in vals:
                if v == best[key]:
                    continue
                p = dict(best, **{key: v})
                s = score(d, M.rate(d, p), mask)
                log.append(dict(p, obj=s, rnd=rnd))
                if s < bs - 1e-4:
                    best, bs, moved = p, s, True
            print(rnd, key, best[key], round(bs, 4), round(time.time() - t0), flush=True)
        if not moved:
            break
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "params"), exist_ok=True)
    pd.DataFrame(log).to_csv(os.path.join(HERE, "results/tuning_log.csv"), index=False)
    json.dump(dict(best=best, objective="AFL 2000-2015 margin MAE + total MAE", value=bs), open(os.path.join(HERE, "params/rating.json"), "w"), indent=1)
    print(best, bs)


if __name__ == "__main__":
    main()
