"""Resample calendar weeks as blocks for exploratory paired differences."""

import numpy as np
import pandas as pd

from . import read, save


def paired(d):
    rows = []
    rng = np.random.default_rng(631)
    for phase, x in d.groupby("game_type"):
        week = pd.to_datetime(x.day.astype(str)).dt.to_period("W")
        n = week.nunique()
        picks = rng.integers(0, n, (10000, n))
        totals = week.value_counts().sort_index().to_numpy()[picks].sum(1)
        for label, prefix in [("rolling", ""), ("shot", "new_")]:
            for loss in ["crps", "brier"]:
                diff = x[prefix + loss] - x["prior_" + loss]
                draws = diff.groupby(week).sum().to_numpy()[picks].sum(1) / totals
                low, high = np.quantile(draws, [0.025, 0.975])
                rows.append(
                    {
                        "phase": phase,
                        "model": label,
                        "metric": loss,
                        "games": len(x),
                        "weeks": n,
                        "delta": diff.mean(),
                        "low": low,
                        "high": high,
                    }
                )
    return pd.DataFrame(rows)


if __name__ == "__main__":
    d = paired(read("rolling"))
    print(d.to_string(index=False))
    save("paired_intervals", d)
