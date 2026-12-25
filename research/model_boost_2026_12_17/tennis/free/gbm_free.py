"""Variant C5: boosted trees for the expected game margin and total, one model per calendar year trained on earlier known
results only; their out-of-sample predictions become two more inputs of the chain.   python gbm_free.py [exact]"""
from __future__ import annotations

import sys
import time
from datetime import date

import lightgbm as lgb
import numpy as np
import pandas as pd

from free_trees import columns
from train_free import OUT

PAR = dict(objective="l2", learning_rate=0.05, num_leaves=63, min_child_samples=300, feature_fraction=0.5, bagging_fraction=0.7,
           bagging_freq=1, lambda_l2=20.0, verbose=-1, num_threads=1, seed=3, max_bin=127)
ROUNDS, CAP = 350, 250_000


def train(f, tr, seed_rng):
    """Margin and total models on rows tr. Best-of-five targets are scaled to the best-of-three range."""
    g = f.iloc[tr]
    k5 = np.where(g.bo5 == 1, 0.57, 1.0)
    ym, yt = (g.ga - g.gb).to_numpy(float) * k5, (g.ga + g.gb).to_numpy(float) * k5 - 21.5
    sw = seed_rng.random(len(tr)) < 0.5  # random order, so neither seat is special
    X = np.where(sw[:, None], columns(g, True), columns(g))
    return lgb.train(PAR, lgb.Dataset(X, np.where(sw, -ym, ym)), ROUNDS), lgb.train(PAR, lgb.Dataset(X, yt), ROUNDS)


def rows_before(f, day, rng):
    """Rows of the last seven seasons whose result is known on `day`, at most CAP."""
    y = date.fromordinal(day)
    tr = np.flatnonzero(f.usable.to_numpy() & (f.known_ord.to_numpy() <= day)
                        & (f.day_ord.to_numpy() >= date(max(y.year - 7, 2011), y.month, 1).toordinal()))
    return np.sort(rng.choice(tr, CAP, replace=False)) if len(tr) > CAP else tr


def main(exact=False, first=2013, last=2026):
    tag = "_exact" if exact else ""
    f = pd.read_parquet(OUT / f"feats{tag}.parquet")
    ok, day = f.usable.to_numpy(), f.day_ord.to_numpy()
    k5 = np.where(f.bo5 == 1, 0.57, 1.0)
    ym, yt = (f.ga - f.gb).to_numpy(float) * k5, (f.ga + f.gb).to_numpy(float) * k5 - 21.5
    Z = np.zeros((len(f), 2), np.float32)
    rng = np.random.default_rng(4)
    for y in range(first, last + 1):
        t0 = time.time()
        s, e = date(y, 1, 1).toordinal(), date(y + 1, 1, 1).toordinal()
        tr = rows_before(f, s, rng)
        te = np.flatnonzero((day >= s) & (day < e))
        m, t = train(f, tr, rng)
        h = f.iloc[te]
        A, B = columns(h), columns(h, True)
        Z[te, 0] = (m.predict(A) - m.predict(B)) / 2 / 10
        Z[te, 1] = (t.predict(A) + t.predict(B)) / 2 / 5
        u = ok[te]
        print(y, len(tr), "r margin", round(float(np.corrcoef(Z[te, 0][u], ym[te][u])[0, 1]), 4), "gelo",
              round(float(np.corrcoef(h.gelo_diff[u], ym[te][u])[0, 1]), 4), "r total",
              round(float(np.corrcoef(Z[te, 1][u], yt[te][u])[0, 1]), 4), round(time.time() - t0, 1), "s", flush=True)
    np.savez(OUT / f"gbm{tag}.npz", m=Z[:, 0], t=Z[:, 1])


if __name__ == "__main__":
    main("exact" in sys.argv, *[int(x) for x in sys.argv[1:] if x.isdigit()])  # first year, last year
