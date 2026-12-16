from collections import Counter

import pandas as pd

from .projection import HERE, OUT, read


def audit():
    ledger = read(HERE / "history_coverage.csv")
    by = {r["card"]: r for r in ledger}
    frames = {}
    grades = {r["row_id"]: r["grade"] for r in read(HERE / "history/lines.csv")}
    bad = []
    for r in read(HERE / "history_forecasts.csv"):
        s = r["lane"]
        if s not in frames:
            frames[s] = (
                pd.read_parquet(
                    OUT / f"{s}_observations.parquet",
                    columns=[
                        "group",
                        "game_id",
                        "a",
                        "b",
                        "date",
                        "pf",
                        "pa",
                        "u",
                        "v",
                        "y",
                    ],
                )
                .set_index(["group", "game_id"])
                .to_dict("index")
            )
        g = frames[s][r["group"], by[r["card"]]["game_id"]]
        assert (r["a"], r["b"], r["date"]) == (g["a"], g["b"], g["date"])
        metric = r["metric"]
        side = r["side"]
        line = float(r["line"])
        val = (
            g["v"]
            if metric == "TOTAL"
            else g["u"]
            if metric == "HALF"
            else g["pf"] - g["pa"]
        )
        d = val * (1 if side in {"HOME", "OVER"} else -1) + line * (
            -1 if side == "OVER" else 1
        )
        grade = "WIN" if d > 0 else "LOSS" if d < 0 else "PUSH"
        if grade != grades[r["label"]]:
            bad.append(
                dict(**r, observed=val, calculated=grade, recorded=grades[r["label"]])
            )
    print(len(ledger), Counter(r["reason"] for r in ledger), len(bad))
    pd.DataFrame(bad).to_csv(HERE / "review.csv", index=False)
    for r in bad[:27]:
        print(
            r["card"],
            r["contract"][:36],
            r["a"],
            r["b"],
            r["line"],
            r["observed"],
            r["recorded"],
        )


if __name__ == "__main__":
    audit()
