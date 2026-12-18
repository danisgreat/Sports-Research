"""The repository's current approach reproduced on this lane's data (for a like-for-like comparison).

Features: ml.sport_models.engine.design (rolling ratings, rest, lagged try and penalty-goal histories, competition-pooled
teams); fit: ml.sport_models.refresh.fit.fit (Ridge alpha=120, two-year half-life weights), refitted each 1 January;
probabilities: ml.sport_models.engine.distribution (kernel over the earlier archive of projected and actual scores in the
same competition, archive frozen at 1 January of the test year), exactly as engine.train_sport does.
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from ml.sport_models import engine  # noqa: E402
from ml.sport_models.refresh.fit import fit as rfit  # noqa: E402

FIELDS = ["tries", "penalty_goals"]


def frame(g: pd.DataFrame) -> pd.DataFrame:
    d = pd.DataFrame({
        "competition": g.lane + "/" + g.competition, "game_id": g.source_ref.astype(str), "date": g.date,
        "a": g.home, "b": g.away, "neutral": g.neutral.astype(bool),
        "u": g.margin.astype(float), "v": g.total.astype(float),
        "a_tries": g.get("tries_home", np.nan), "b_tries": g.get("tries_away", np.nan),
        "a_penalty_goals": g.get("pens_home", np.nan), "b_penalty_goals": g.get("pens_away", np.nan),
    })
    d["group"] = d.competition
    d["day"] = g.day.to_numpy()
    d["known"] = d.day + 1
    d["pf"], d["pa"] = (d.v + d.u) / 2, (d.v - d.u) / 2
    d["y"] = np.sign(d.u) * 0.5 + 0.5
    return d.reset_index(drop=True)


def run(g: pd.DataFrame, years=range(2016, 2027)):
    """Walk-forward predictions of margin and total, plus the kernel archive needed for probabilities."""
    d = frame(g)
    x, ok, _ = engine.design("rugby_union", d, FIELDS)
    y = d[["u", "v"]].to_numpy(float)
    known, day = d.known.to_numpy(), d.day.to_numpy()
    pred = np.full_like(y, np.nan)
    first = min(years) - 4
    for year in range(first, max(years) + 1):
        start = date(year, 1, 1).toordinal()
        train = ok & (known <= start)
        held = ok & (day >= start) & (day < date(year + 1, 1, 1).toordinal())
        if train.sum() >= 100 and held.any():
            model = rfit("rugby_union", x[train], y[train], known[train], start)
            pred[held] = engine.predict(model, x[held])
    return d, pred, ok


def probabilities(d, pred, test_mask, margin_lines, total_lines, year_of):
    """Kernel probabilities P(margin > k), P(total > k) per test game and per supplied per-game line arrays.

    margin_lines / total_lines: arrays of shape (n_games, L) of thresholds. Returns (pm, pt) arrays of same shape,
    NaN where the group archive has fewer than engine.MIN_ARCHIVE games."""
    n = len(d)
    pm = np.full(margin_lines.shape, np.nan)
    pt = np.full(total_lines.shape, np.nan)
    data = np.column_stack([pred, d[["u", "v"]].to_numpy(float)])
    elig = np.isfinite(pred[:, 0])
    known, day = d.known.to_numpy(), d.day.to_numpy()
    for grp, ix in d.groupby("group").indices.items():
        for yr in np.unique(year_of[ix]):
            start = date(int(yr), 1, 1).toordinal()
            arch = ix[elig[ix] & (known[ix] <= start)]
            tst = ix[test_mask[ix] & elig[ix] & (year_of[ix] == yr)]
            if len(arch) < engine.MIN_ARCHIVE or not len(tst):
                continue
            old = data[arch]
            for i in tst:
                lab, w = engine.distribution("rugby_union", old, data[i, :2])
                pm[i] = (w[:, None] * (lab[:, 0][:, None] > margin_lines[i][None, :])).sum(0)
                pt[i] = (w[:, None] * (lab[:, 1][:, None] > total_lines[i][None, :])).sum(0)
    return pm, pt
