"""The repository's current approach reproduced on this table: ml/sport_models/engine.py design (rolling ratings and
form, team pools per competition, window 8 for American football) + refresh/fit.py ridge (alpha 120, two-year recency
half-life) refit each 1 January, and engine.distribution's kernel-weighted archive of earlier (projection, outcome)
pairs of the same competition for probabilities.

    python baseline.py  -> PRIV/folds/baseline.npz (pred margin/total and margin/total pmfs for every test game)
"""
from __future__ import annotations

import os
import sys
from datetime import date

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "../../.."))
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
from ml.sport_models import engine  # noqa: E402
from ml.sport_models.refresh.fit import fit as ridge_fit  # noqa: E402

import model as M  # noqa: E402

FIRST_PROJ = 2006
TEST_YEARS = range(2016, 2027)


def frame(d):
    b = pd.DataFrame({
        "competition": d.comp, "group": d.comp, "a": d.home, "b": d.away, "day": d.day + 719163,  # date.toordinal
        "neutral": d.neutral.astype(bool), "u": (d.hs - d.as_).astype(float), "v": (d.hs + d.as_).astype(float),
        "pf": d.hs.astype(float), "pa": d.as_.astype(float), "game_id": d.index.astype(str), "date": d.date})
    b["known"] = b.day + 1
    b["y"] = np.sign(b.pf - b.pa) * 0.5 + 0.5
    return b


def kernel_pmfs(archive, queries):
    """engine.distribution, vectorised over queries: weights over archive rows -> integer pmfs of margin and total."""
    scale = np.maximum(archive[:, :2].std(axis=0), 0.12 * archive[:, 2:4].std(axis=0)).clip(0.15)
    pm = np.zeros((len(queries), len(M.MR)), np.float32)
    pt = np.zeros((len(queries), len(M.TR)), np.float32)
    mi = np.clip(archive[:, 2].astype(int) - M.MR[0], 0, len(M.MR) - 1)
    ti = np.clip(archive[:, 3].astype(int), 0, len(M.TR) - 1)
    Am = np.zeros((len(archive), len(M.MR)), np.float32)
    Am[np.arange(len(archive)), mi] = 1
    At = np.zeros((len(archive), len(M.TR)), np.float32)
    At[np.arange(len(archive)), ti] = 1
    for s in range(0, len(queries), 500):
        q = queries[s:s + 500]
        dist = (((archive[None, :, :2] - q[:, None, :]) / scale) ** 2).sum(axis=2)
        k = min(39, dist.shape[1] - 1)
        width = np.maximum(0.22, np.partition(dist, k, axis=1)[:, k])
        w = np.exp(-0.5 * (dist - dist.min(axis=1, keepdims=True)) / width[:, None])
        w = 0.95 * w / w.sum(axis=1, keepdims=True) + 0.05 / dist.shape[1]
        pm[s:s + 500] = w @ Am
        pt[s:s + 500] = w @ At
    return pm, pt


def run(d=None, out=None):
    d = M.load() if d is None else d
    b = frame(d)
    x, ok, _ = engine.design("american_football", b, [])
    y = b[["u", "v"]].to_numpy(float)
    known = b.known.to_numpy()
    day = b.day.to_numpy()
    proj = np.full_like(y, np.nan)
    for year in range(FIRST_PROJ, 2027):
        start = date(year, 1, 1).toordinal()
        train = ok & (known <= start)
        held = ok & (day >= start) & (day < date(year + 1, 1, 1).toordinal())
        if train.sum() >= 100 and held.any():
            mdl = ridge_fit("american_football", x[train], y[train], known[train], start)
            proj[held] = engine.predict(mdl, x[held])
    n = len(d)
    pm = np.full((n, len(M.MR)), np.nan, np.float32)
    pt = np.full((n, len(M.TR)), np.nan, np.float32)
    data = np.column_stack([proj, y])
    have = np.isfinite(proj[:, 0])
    for year in TEST_YEARS:
        start = date(year, 1, 1).toordinal()
        for comp, ix in b.groupby("group").indices.items():
            pre = ix[have[ix] & (known[ix] <= start)]
            test = ix[have[ix] & (day[ix] >= start) & (day[ix] < date(year + 1, 1, 1).toordinal())]
            if len(pre) < engine.MIN_ARCHIVE or not len(test):
                continue
            pm[test], pt[test] = kernel_pmfs(data[pre], proj[test])
    if out:
        np.savez_compressed(out, proj=proj, pm=pm, pt=pt, ok=ok)
    return proj, pm, pt, ok


if __name__ == "__main__":
    os.makedirs(os.path.join(M.PRIV, "folds"), exist_ok=True)
    proj, pm, pt, ok = run(out=os.path.join(M.PRIV, "folds/baseline.npz"))
    print("projected", np.isfinite(proj[:, 0]).sum(), "with pmf", np.isfinite(pm[:, 0]).sum())
