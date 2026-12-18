"""Backtest both score targets against a same-group expanding average on identical games."""

from datetime import date

import numpy as np
import pandas as pd

from .refit import ROOT, SPORTS, STORE


def compare(lane, d):
    targets = {
        "soccer": ("first_half", "total"),
        "corners": ("corners", "total"),
        "cricket": ("powerplay", "innings"),
    }.get(lane, ("margin", "total"))
    for year in range(2023, 2027):
        cut = date(year, 1, 1).toordinal()
        old = d[d.known.le(cut)]
        # Stop before the log window so the game-line replay is a separate diagnostic.
        current = d[
            d.date.between(f"{year}-01-01", min(f"{year}-12-31", "2026-06-30"))
            & d.known.le(date(2026, 7, 1).toordinal())
        ].dropna(subset=["p", "q"])
        avg = old.groupby("group")[["u", "v"]].mean()
        if lane == "tennis":
            avg["u"] = 0
        sample = current[current.group.isin(avg.index)]
        if sample.empty:
            continue
        baseline = avg.loc[sample.group].to_numpy()
        truth = sample[["u", "v"]].to_numpy()
        forecast = sample[["p", "q"]].to_numpy()
        for i, target in enumerate(targets):
            yield {
                "lane": lane,
                "target": target,
                "year": year,
                "n": len(sample),
                "model_sse": np.square(forecast[:, i] - truth[:, i]).sum(),
                "baseline_sse": np.square(baseline[:, i] - truth[:, i]).sum(),
            }


def main():
    rows = []
    for lane in SPORTS:
        rows.extend(compare(lane, pd.read_parquet(STORE / f"{lane}.parquet")))
    frame = pd.DataFrame(rows)
    frame.to_csv(ROOT / "annual.csv", index=False, lineterminator="\n")
    totals = frame.groupby(["lane", "target"])[["n", "model_sse", "baseline_sse"]].sum()
    for k in ("model", "baseline"):
        totals[k + "_rmse"] = np.sqrt(totals.pop(k + "_sse") / totals.n)
    totals["change"] = totals.model_rmse - totals.baseline_rmse
    totals.to_csv(ROOT / "score_comparison.csv", lineterminator="\n")
    print(totals.to_string())
    print("Lower RMSE:", (totals.change < 0).sum(), "of", len(totals))


if __name__ == "__main__":
    main()
