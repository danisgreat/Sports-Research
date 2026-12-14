"""Exploratory rolling comparison. Include only prior calendar dates, never same-day results."""

import numpy as np
import pandas as pd

from ..recovery.simulation import crps
from . import save
from .replay import COHORT, load, series


def distribution(scores, a, b, ages, home, away):
    if not len(scores) or np.min(ages) <= 0:
        raise ValueError("date boundary")
    w = np.exp2(-ages / 180.0)
    center = np.average(scores, axis=0, weights=w)
    # Remove the first/second listing effect before estimating attack and points allowed.
    centered = scores - center

    def effect(team):
        u = w * (a == team)
        v = w * (b == team)
        return (u @ centered + (v @ centered)[::-1]) / (u.sum() + v.sum() + 12)

    shift = effect(home) + effect(away)[::-1]
    # Add a ridge term to handle nearly constant or strongly correlated scores.
    cov = (centered.T * w) @ centered / w.sum()
    ridge = np.maximum(1.0, np.diag(cov) * 0.20)
    tilt = centered @ np.linalg.solve(cov + np.diag(ridge), shift)
    p = w * np.exp(np.clip(tilt, -2, 2))
    return 0.9 * p / p.sum() + 0.1 / len(p), w / w.sum()


def evaluate(d):
    for _, q in series(d).groupby(COHORT):
        q = q.sort_values("date", kind="stable")
        dates = q.date.to_numpy(dtype="datetime64[D]")
        scores = q[["score_a", "score_b"]].to_numpy(dtype=int)
        a, b = q.a.to_numpy(), q.b.to_numpy()
        if sum(q.year < 2021) < 80 or sum(q.year == 2021) < 10:
            continue
        for i in np.where(q.year == 2021)[0]:
            n = int(dates.searchsorted(dates[i]))
            age = (dates[i] - dates[:n]).astype(int)
            p, base = distribution(scores[:n], a[:n], b[:n], age, a[i], b[i])
            totals = scores[:n].sum(axis=1)
            wins = scores[:n, 0] > scores[:n, 1]
            actual = scores[i, 0] > scores[i, 1]
            total = int(scores[i].sum())
            yield {
                "sample": q.index[i],
                "league": q.league.iloc[i],
                "date": str(dates[i]),
                "through": str(dates[n - 1]),
                "n": n,
                "p_win": p @ wins,
                "p_tie": p @ (scores[:n, 0] == scores[:n, 1]),
                "mean": p @ totals,
                "brier": (p @ wins - actual) ** 2,
                "rolling_prior_brier": (base @ wins - actual) ** 2,
                "crps": crps(totals, p, total),
                "rolling_prior_crps": crps(totals, base, total),
            }


if __name__ == "__main__":
    from . import BASE

    paths = pd.DataFrame(evaluate(load()))
    old = pd.read_csv(BASE / "paths.csv.gz")[
        ["sample", "league", "date", "brier", "crps"]
    ]
    paths = paths.merge(
        old,
        how="outer",
        on=["sample", "league", "date"],
        validate="1:1",
        suffixes=("", "_frozen"),
    )
    if paths.isna().any().any() or not (paths.date > paths.through).all():
        raise ValueError("chronology")
    s = (
        paths.groupby("league")
        .agg(
            games=("sample", "size"),
            win=("brier", "mean"),
            rolling_win=("rolling_prior_brier", "mean"),
            frozen_win=("brier_frozen", "mean"),
            total=("crps", "mean"),
            rolling_total=("rolling_prior_crps", "mean"),
            frozen_total=("crps_frozen", "mean"),
        )
        .reset_index()
    )
    print(
        len(paths),
        sum(s.win < s.rolling_win),
        sum(s.total < s.rolling_total),
        sum(s.win < s.frozen_win),
        sum(s.total < s.frozen_total),
    )
    save("recent_paths", paths, True)
    save("recent_checks", s)
