"""The repository's current approach on this data: ml/sport_models/engine.py design (rolling ratings, lagged score
histories, rest) + ridge (alpha 120, refit each 1 January) + the paired empirical kernel distribution over earlier
out-of-sample (projection, outcome) pairs of the same group (engine.distribution), as in ml/sport_models/refresh/fit.py.

Box statistics (tries, goals, field goals, sin bins) are not available for 1998-2020 on the results pages, so the
baseline runs with score histories only (fields = []); everything else follows engine.py.
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))


def frame(g: pd.DataFrame) -> pd.DataFrame:
    d = pd.DataFrame({
        "competition": g.group, "group": g.group, "date": g.date, "day": g.day, "known": g.day + 1,
        "a": g.pool + ":" + g.home, "b": g.pool + ":" + g.away, "game_id": g.match_id,
        "neutral": g.home_flag.le(0), "u": g.margin.astype(float), "v": g.total.astype(float),
    })
    d["pf"], d["pa"] = g.home_score.astype(float), g.away_score.astype(float)
    d["y"] = np.sign(d.pf - d.pa) * 0.5 + 0.5
    return d


def run(g: pd.DataFrame, first_year=2006, last_year=2026):
    """Out-of-sample engine projections (margin, total) for each test year; NaN where the engine is not ready."""
    from ml.sport_models import engine
    d = frame(g)
    x, ok, _ = engine.design("rugby_league", d, [])
    y = d[["u", "v"]].to_numpy(float)
    proj = np.full_like(y, np.nan)
    known, day = d.known.to_numpy(), d.day.to_numpy()
    for year in range(first_year, last_year + 1):
        start = date(year, 1, 1).toordinal()
        train = ok & (known <= start)
        test = ok & (day >= start) & (day < date(year + 1, 1, 1).toordinal())
        if train.sum() < 100 or not test.any():
            continue
        proj[test] = engine.predict(engine.fit("rugby_league", x[train], y[train]), x[test])
    return proj, ok


def kernel_probs(g: pd.DataFrame, proj: np.ndarray, mk: np.ndarray, tk: np.ndarray, test_years, min_archive=80):
    """P(margin > mk_j), P(total > tk_j) per game from engine.distribution over the earlier archive of its group.
    mk, tk: (n, J) thresholds per game. Returns arrays (n, J) with NaN where no archive."""
    from ml.sport_models import engine
    n = len(g)
    pm = np.full(mk.shape, np.nan)
    pt = np.full(tk.shape, np.nan)
    arch = np.column_stack([proj, g.margin.to_numpy(float), g.total.to_numpy(float),
                            (np.sign(g.margin.to_numpy()) * 0.5 + 0.5)])
    known = g.day.to_numpy() + 1
    yr = g.year.to_numpy()
    fin = np.isfinite(proj[:, 0])
    for year in test_years:
        start = date(year, 1, 1).toordinal()
        for grp, ix in g.groupby("group").indices.items():
            old = ix[fin[ix] & (known[ix] <= start)]
            new = ix[fin[ix] & (yr[ix] == year)]
            if len(old) < min_archive or not len(new):
                continue
            A = arch[old]
            for i in new:
                labels, w = engine.distribution("rugby_league", A, proj[i])
                pm[i] = (w[:, None] * (labels[:, 0][:, None] > mk[i][None, :])).sum(0)
                pt[i] = (w[:, None] * (labels[:, 1][:, None] > tk[i][None, :])).sum(0)
    return pm, pt
