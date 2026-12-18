"""Hyper-parameter search for the online rating system on validation seasons 2011-2015 only (walk-forward:
every prediction uses results known before the game day). Objective: mean Poisson deviance of regulation runs per
team-game, averaged over competitions (each competition weighted by sqrt(games)). Test seasons 2016-2026 untouched."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import data  # noqa: E402
import model  # noqa: E402

OUT = data.PRIVATE / "work"


def objective(d, st, prm, years=(2011, 2015)):
    F, _ = model.run_ratings(d, st, prm)
    reg = d.reg_h.notna() & d.reg_a.notna()
    yh = np.where(reg, d.reg_h, d.hs)
    ya = np.where(reg, d.reg_a, d.as_)
    m = d.season.between(*years).to_numpy()
    res = []
    for c, ix in d[m].groupby("comp").indices.items():
        ix = np.flatnonzero(m)[ix]
        lh, la = np.exp(F.eta_h.to_numpy()[ix]), np.exp(F.eta_a.to_numpy()[ix])
        y1, y2 = yh[ix], ya[ix]
        dev = (np.where(y1 > 0, y1 * np.log(np.maximum(y1, 1e-9) / lh), 0) - (y1 - lh)
               + np.where(y2 > 0, y2 * np.log(np.maximum(y2, 1e-9) / la), 0) - (y2 - la))
        res.append((c, len(ix), dev.mean()))
    w = np.array([np.sqrt(n) for _, n, _ in res])
    return float((w * np.array([v for *_, v in res])).sum() / w.sum()), res


def main():
    d = pd.read_parquet(data.PRIVATE / "games.parquet")
    st = pd.read_parquet(data.PRIVATE / "starters.parquet")
    d = d.loc[d.season <= 2015].reset_index(drop=True)
    prm = dict(model.DEFAULT)
    prev = OUT / "tune.json"
    if prev.exists():  # continue from the previous search (rounds 1-2)
        prm.update(json.loads(prev.read_text())["params"])
    best, _ = objective(d, st, prm)
    log = [{"step": 0, "obj": best, **prm}]
    print("start", best, flush=True)
    grid = {
        "k_off": [0.5, 0.7, 1.4, 2.0], "k_def": [0.5, 0.7, 1.4, 2.0], "k_sp": [0.5, 0.7, 1.4, 2.0],
        "k_park": [0.5, 1.5, 2.0], "rho": [-0.1, 0.1], "rho_sp": [-0.1, 0.1], "w_sp": [0.8, 1.25],
        "sp_a": [-0.2, 0.2], "sp_b": [-0.2, 0.2], "k_mu": [0.5, 1.5, 2.0], "k_hfa": [0.5, 2.0], "prior_hfa": [0.5, 1.5],
    }
    for rnd in range(1):
        for k, mults in grid.items():
            for mlt in mults:
                trial = dict(prm)
                if k in ("rho", "rho_sp", "sp_a", "sp_b"):
                    trial[k] = float(np.clip(prm[k] + mlt, 0.0, 1.0))
                    if trial["sp_a"] + trial["sp_b"] > 1:
                        continue
                else:
                    trial[k] = prm[k] * mlt
                v, _ = objective(d, st, trial)
                log.append({"step": len(log), "obj": v, **trial})
                if v < best - 1e-6:
                    best, prm = v, trial
                    print("improve", rnd, k, trial[k], round(v, 6), flush=True)
        (OUT / "tune.json").write_text(json.dumps({"best": best, "params": prm}, indent=1))
        pd.DataFrame(log).to_csv(OUT / "tune_log.csv", index=False)
    _, res = objective(d, st, prm)
    print(prm, best, res, flush=True)


if __name__ == "__main__":
    main()
