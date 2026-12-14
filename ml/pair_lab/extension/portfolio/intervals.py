"""Post-hoc 2021 temporal split to assess missing playing-time uncertainty."""

import numpy as np
import pandas as pd

from . import save
from .coverage import read


def widen(train, test):
    if train.date.max() >= test.date.min():
        raise ValueError("calibration date leakage")
    residual = np.maximum(
        0, np.maximum(train.p10 - train.target, train.target - train.p90)
    )

    def quantile(x):
        rank = min(len(x), int(np.ceil(0.8 * (len(x) + 1))))
        return float(np.sort(x)[rank - 1])

    adjustment = {}
    for key, x in residual.groupby(train.bucket):
        if len(x) >= 50:
            adjustment[key] = quantile(x)
    q = test.bucket.map(adjustment).fillna(quantile(residual))
    return test.assign(
        lo=(test.p10 - q).clip(lower=0),
        hi=(test.p90 + q).clip(upper=48),
        adjustment=q,
        calibration_through=train.date.max(),
    )


def main():
    d = read("rotations")
    d["bucket"] = d.status.fillna(
        "unlisted "
        + pd.cut(
            d.sim_mean, [-1, 5, 15, 25, 49], labels=["0-5", "5-15", "15-25", "25+"]
        ).astype(str)
    )
    z = widen(d[d.date < "2021-07-01"], d[d.date >= "2021-07-01"])
    z = z.assign(
        before=z.target.between(z.p10, z.p90),
        after=z.target.between(z.lo, z.hi),
        width=z.hi - z.lo,
        initial_width=z.p90 - z.p10,
    )
    result = (
        z.groupby("bucket")
        .agg(
            n=("pid", "size"),
            padding=("adjustment", "first"),
            initial=("before", "mean"),
            coverage=("after", "mean"),
            mean_width=("width", "mean"),
            initial_width=("initial_width", "mean"),
        )
        .reset_index()
    )
    save("intervals", z, True)
    save("interval_check", result)
    print(len(z), z[["before", "after", "initial_width", "width"]].mean())


if __name__ == "__main__":
    main()
