"""Coordinate-descent tuning of the stage-1 rating parameters on seasons before 2016 only.

    python tune.py NCAA|NFL|CFL|NFLPRE   -> results/tuning_<pool>.csv and params/stage1_<pool>.json
Objective: mean squared error of the rating's margin plus total on the tuning seasons (warm-up seasons excluded).
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import model as M  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
WINDOWS = {"NFL": (2004, 2015), "NCAA": (2012, 2015), "CFL": (2013, 2015), "NFLPRE": (2011, 2015)}
GRID = {
    "sig2": [0.6, 0.8, 1.25, 1.6], "q_day": [0, 0.5, 2.0, 4.0], "q_season": [0.5, 0.75, 1.5, 2.0],
    "P0": [0.6, 0.8, 1.25, 1.6], "rho": [-0.1, -0.05, 0.05, 0.1], "w_prog": [-0.15, -0.08, 0.08, 0.15],
    "clip": [0.7, 0.85, 1.2, 1.5], "h": [-1.0, -0.5, 0.5, 1.0], "mu_a": [0.5, 0.7, 1.4, 2.0],
}
ADD = {"rho", "w_prog", "h"}


def main(pool):
    d = M.load()
    if pool == "NFLPRE":
        d = d[d.rpool.isin(["NFL", "NFLPRE"])].reset_index(drop=True)
        base = {"NFL": json.load(open(os.path.join(HERE, "params/stage1_NFL.json")))}
    else:
        d = d[d.rpool.eq(pool)].reset_index(drop=True)
        base = {}
    lo, hi = WINDOWS[pool]
    k = (d.season.between(lo, hi) & d.rpool.eq(pool)).to_numpy()
    m = (d.hs - d.as_).to_numpy()[k]
    t = (d.hs + d.as_).to_numpy()[k]
    cur = dict(M.DEFAULTS[pool])
    log = []

    def score(p):
        F = M.rate(d, {**base, pool: p})
        e1 = m - F.r_margin.to_numpy()[k]
        e2 = t - F.r_total.to_numpy()[k]
        return float((e1 ** 2).mean() + (e2 ** 2).mean()), float(np.abs(e1).mean()), float(np.abs(e2).mean())

    best = score(cur)
    log.append(dict(cur, obj=best[0], mae_m=best[1], mae_t=best[2], step="start"))
    print(pool, "start", best, flush=True)
    for rnd in range(3):
        improved = False
        for name, moves in GRID.items():
            for mv in moves:
                trial = dict(cur)
                if name in ADD:
                    trial[name] = cur[name] + mv
                elif name == "q_day" and cur[name] == 0:
                    trial[name] = 0.005 * mv
                else:
                    trial[name] = cur[name] * mv
                if name in ("rho", "w_prog") and not 0 <= trial[name] <= 1:
                    continue
                if name == "q_day" and mv == 0:
                    trial[name] = 0.0
                s = score(trial)
                log.append(dict(trial, obj=s[0], mae_m=s[1], mae_t=s[2], step=f"r{rnd}:{name}"))
                if s[0] < best[0] - 1e-4:
                    best, cur, improved = s, trial, True
                    print(pool, rnd, name, round(trial[name], 4), best, flush=True)
        if not improved:
            break
        GRID.update({k_: [1 + (v - 1) / 2 if k_ not in ADD else v / 2 for v in vs] for k_, vs in GRID.items()
                     if k_ not in ("q_day",)})
    os.makedirs(os.path.join(HERE, "params"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    json.dump(cur, open(os.path.join(HERE, f"params/stage1_{pool}.json"), "w"), indent=1)
    import pandas as pd
    pd.DataFrame(log).to_csv(os.path.join(HERE, f"results/tuning_{pool}.csv"), index=False)
    print(pool, "final", cur, best)


if __name__ == "__main__":
    main(sys.argv[1])
