"""Learn shrinkage per score target from past out-of-year errors only."""

import json
from datetime import date

import numpy as np
import pandas as pd

from .refit import CUT, ROOT, SPORTS, STORE


def weights(baseline, predicted, actual):
    # Least squares over convex combinations. Leave the score model alone on sparse folds.
    if len(actual) < 200:
        return np.ones(2)
    delta = predicted - baseline
    numerator = (delta * (actual - baseline)).sum(axis=0)
    denom = (delta**2).sum(axis=0)
    return np.clip(np.divide(numerator, denom, out=np.ones(2), where=denom > 0), 0, 1)


def folds(lane, d):
    held = []
    records = []
    for yr in sorted(d.date.str[:4].astype(int).unique()):
        cut = date(int(yr), 1, 1).toordinal()
        prior = d[d.known <= cut].groupby("group")[["u", "v"]].mean()
        if lane == "tennis":
            prior["u"] = 0
        q = (
            d[d.date.str.startswith(str(yr)) & d.group.isin(prior.index)]
            .dropna(subset=["p", "q"])
            .copy()
        )
        if q.empty:
            continue
        q[["b0", "b1"]] = prior.loc[q.group].to_numpy()
        q["year"] = yr
        held.append(q)
    data = pd.concat(held, ignore_index=True)

    def fit_before(day):
        train = data[data.known <= day]
        return weights(
            train[["b0", "b1"]].to_numpy(),
            train[["p", "q"]].to_numpy(),
            train[["u", "v"]].to_numpy(),
        )

    for yr in range(2023, 2027):
        test = data[(data.year == yr) & (data.known <= date(2026, 7, 1).toordinal())]
        if test.empty:
            continue
        weight = fit_before(date(yr, 1, 1).toordinal())
        for i, (b, p, y) in enumerate([("b0", "p", "u"), ("b1", "q", "v")]):
            blended = test[b] + weight[i] * (test[p] - test[b])
            records.append(
                {
                    "lane": lane,
                    "year": yr,
                    "target": y,
                    "n": len(test),
                    "model_weight": weight[i],
                    "model_sse": ((test[p] - test[y]) ** 2).sum(),
                    "blend_sse": ((blended - test[y]) ** 2).sum(),
                }
            )
    return records, fit_before(CUT.toordinal()).tolist()


def main():
    records = []
    params = {}
    for lane in SPORTS:
        d = pd.read_parquet(STORE / f"{lane}.parquet")
        rows, params[lane] = folds(lane, d)
        records.extend(rows)
    annual = pd.DataFrame(records)
    annual.to_csv(ROOT / "blend_annual.csv", index=False, lineterminator="\n")
    out = annual.groupby(["lane", "target"])[["n", "model_sse", "blend_sse"]].sum()
    for method in ("model", "blend"):
        out[method + "_rmse"] = np.sqrt(out.pop(method + "_sse") / out.n)
    out["delta"] = out.blend_rmse - out.model_rmse
    out.to_csv(ROOT / "blend_comparison.csv", lineterminator="\n")
    (ROOT / "blend.json").write_text(
        json.dumps({"cut": str(CUT), "weights": params}, indent=2) + "\n",
        encoding="utf8",
        newline="\n",
    )
    print(out.to_string())
    print("improved", int((out.delta < 0).sum()), "worse", int((out.delta > 0).sum()))


if __name__ == "__main__":
    main()
