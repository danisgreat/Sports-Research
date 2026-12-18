"""Walk-forward model search (private outputs). Run: python search.py grid   (rating-pass grid, 2 processes)

The rating pass for one parameter set gives, for every game, expectations that use only earlier days' results.
Choosing a parameter set for test year Y uses only errors on games before 1 January Y, so the selected predictions
are out of time. Results are cached in ~/sports_private_data/model_boost_2026_12_17/rugby_league/search/.
"""
from __future__ import annotations

import json
import sys
from dataclasses import asdict
from multiprocessing import Pool
from pathlib import Path

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model  # noqa: E402

OUT = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_league/search"
RANGES = dict(k_m=(0.03, 0.30), k_t=(0.01, 0.15), k_h=(0.0005, 0.012), k_mu=(0.0005, 0.012), k_off=(0.01, 0.2),
              boost=(0.0, 4.0), carry_m=(0.2, 0.98), carry_t=(0.1, 0.95), clip=(15.0, 70.0), new_k=(0.05, 0.6),
              final_h=(0.0, 1.0))


def configs(n=120, seed=7):
    rng = np.random.default_rng(seed)
    out = [model.Params()]
    for _ in range(n - 1):
        kw = {}
        for k, (lo, hi) in RANGES.items():
            if k in ("k_m", "k_t", "k_h", "k_mu", "k_off"):
                kw[k] = float(np.exp(rng.uniform(np.log(lo), np.log(hi))))
            else:
                kw[k] = float(rng.uniform(lo, hi))
        out.append(model.Params(**kw))
    return out


_G = None


def _init():
    global _G
    _G = model.load_table()


def _run(p):
    r = model.rating_pass(_G, p)
    return r["em"].astype(np.float32), r["et"].astype(np.float32)


def grid(n=120, procs=2):
    OUT.mkdir(parents=True, exist_ok=True)
    cs = configs(n)
    with Pool(procs, initializer=_init) as pool:
        res = pool.map(_run, cs, chunksize=4)
    EM = np.stack([r[0] for r in res])
    ET = np.stack([r[1] for r in res])
    np.savez_compressed(OUT / "grid.npz", EM=EM, ET=ET)
    (OUT / "grid_configs.json").write_text(json.dumps([asdict(c) for c in cs], indent=0))
    return cs, EM, ET


def load_grid():
    z = np.load(OUT / "grid.npz")
    cs = [model.Params(**c) for c in json.loads((OUT / "grid_configs.json").read_text())]
    return cs, z["EM"], z["ET"]




MASSEY = [(tau, lam) for tau in (120, 200, 320, 500, 800) for lam in (0.3, 1.0, 3.0, 8.0)]


def _run_massey(c):
    tau, lam = c
    em, et = model.massey_pass(_G, tau, lam, tau, lam)
    return em.astype(np.float32), et.astype(np.float32)


def massey_grid(procs=2):
    with Pool(procs, initializer=_init) as pool:
        res = pool.map(_run_massey, MASSEY, chunksize=2)
    np.savez_compressed(OUT / "massey.npz", EM=np.stack([r[0] for r in res]), ET=np.stack([r[1] for r in res]))
    (OUT / "massey_configs.json").write_text(json.dumps(MASSEY))


def load_massey():
    z = np.load(OUT / "massey.npz")
    return json.loads((OUT / "massey_configs.json").read_text()), z["EM"], z["ET"]


if __name__ == "__main__":
    if sys.argv[1] == "massey":
        massey_grid()
    elif sys.argv[1] == "grid":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 120
        grid(n)
