"""Independent paired replay against the review model, run as
python -m research.model_boost_2026_12_17.continuation.training.review.specific.validate.

The 66 prior misses are reported after evaluation. They never select or fit a
forecast. Matched metrics exclude voids on either side and count pushes as
nonwins. Changes are specific minus review. Paired percentile intervals resample
calendar days, retaining each game's two selections together. Macro averages
weight represented sports equally within each replicate. The weighted gap is
the mean absolute sport bias weighted by game count, not absolute pooled bias.
Calibration bins are fixed deciles. Sparse bins and leagues are descriptive.
This historical replay cannot establish prospective calibration or skill.
"""

from pathlib import Path

import numpy as np
import pandas as pd

from ...audit import BOOK, DRAWS, LATE, SEED, read, require
from .. import validate as review

HERE = Path(__file__).resolve().parent
IDS = ["card", "date", "sport"]
EVENTS = ("either", "both")
STRATEGIES = ("old", "new")


def transitions(old, new, old_lines, new_lines, book):
    frames = []
    for pairs, lines in [(old, old_lines), (new, new_lines)]:
        q = review.verify(pairs, lines, book)
        q["competition"] = book.iloc[q["first"].astype(int)].competition.to_numpy()
        require(
            q.competition.eq(
                book.iloc[q["second"].astype(int)].competition.to_numpy()
            ).all(),
            "Mixed competitions",
        )
        q["pool"] = (
            lines.set_index("row_id").group.loc[q["first"].astype(str)].to_numpy()
        )
        frames.append(q)
    left, right = frames
    shared = [*IDS, "competition", "pool"]
    require(left[shared].equals(right[shared]), "Changed fixture or competition")
    fields = [
        "pair",
        "first",
        "second",
        "first_contract",
        "second_contract",
        "first_grade",
        "second_grade",
        "axis1",
        "axis2",
        "lane",
        "basis",
        "fit_date",
        "trained_through",
        "last_known",
        "settled",
        "decided",
        "either",
        "both",
        "calibrated_either",
        "calibrated_both",
    ]
    d = (
        left[shared]
        .join(left[fields].add_prefix("old_"))
        .join(right[fields].add_prefix("new_"))
    )
    d["changed"] = d.old_pair.ne(d.new_pair)
    d["matched"] = d.old_settled.eq(1) & d.new_settled.eq(1)
    for event in EVENTS:
        a, b = d["old_" + event], d["new_" + event]
        d[event + "_transition"] = (
            (2 * a + b)
            .map({0: "STILL_MISSED", 1: "RECOVERED", 2: "REGRESSED", 3: "RETAINED"})
            .where(d.matched, "VOID")
        )
        d[event + "_probability_change"] = (
            d["new_calibrated_" + event] - d["old_calibrated_" + event]
        )
    return d.drop(columns=["old_pair", "new_pair"]).reset_index()


def metrics(q, label, event):
    p = q[label + "_calibrated_" + event]
    y = q[label + "_" + event]
    bins = (p * 10).astype(int).clip(upper=9)
    residual = p - y
    return {
        "wins": int(y.sum()),
        "mean_p": p.mean(),
        "rate": y.mean(),
        "bias": residual.mean(),
        "abs_gap": abs(residual.mean()),
        "ece_10": residual.groupby(bins).sum().abs().sum() / len(q),
        "brier": (residual**2).mean(),
        "log_loss": review.losses(p, y).mean(),
    }


def groups(d, scope):
    for cols in (["sport"], ["sport", "competition"]):
        for _, q in d.groupby(cols, sort=True):
            for event in EVENTS:
                record = {
                    "scope": scope,
                    "level": "sport" if len(cols) == 1 else "league",
                    "sport": q.sport.iloc[0],
                    "competition": q.competition.iloc[0] if len(cols) > 1 else "",
                    "event": event,
                    "games": len(q),
                    "days": q.date.nunique(),
                    "changed": int(q.changed.sum()),
                    "gains": int(q[event + "_transition"].eq("RECOVERED").sum()),
                    "regressions": int(q[event + "_transition"].eq("REGRESSED").sum()),
                }
                old, new = (metrics(q, label, event) for label in STRATEGIES)
                for k in old:
                    record["old_" + k] = old[k]
                    record["new_" + k] = new[k]
                    record[k + "_delta"] = new[k] - old[k]
                yield record


def gap_summary(d, scope, event, draws):
    """Recompute nonlinear calibration gaps in every paired daily resample."""
    day, dates = pd.factorize(d.date, sort=True)
    sport, labels = pd.factorize(d.sport, sort=True)
    n, m = len(dates), len(labels)

    def daily(col, values, width):
        a = np.zeros((n, width))
        np.add.at(a, (day, col), values)
        return a

    counts = daily(sport, 1, m)
    inputs = []
    for strategy in STRATEGIES:
        p = d[strategy + "_calibrated_" + event].to_numpy()
        err = p - d[strategy + "_" + event].to_numpy()
        inputs.append(
            (daily(sport, err, m), daily(np.minimum((10 * p).astype(int), 9), err, 10))
        )

    def scores(weights):
        size = weights @ counts
        present = size > 0
        total = size.sum(axis=1)
        values = []
        for residual, errors in inputs:
            bias = np.abs(weights @ residual)
            values.append(
                np.column_stack(
                    [
                        bias.sum(axis=1) / total,
                        (bias / np.maximum(size, 1)).sum(axis=1) / present.sum(axis=1),
                        np.abs(weights @ errors).sum(axis=1) / total,
                    ]
                )
            )
        return values

    names = ["weighted_abs_sport_gap", "macro_abs_sport_gap", "ece_10"]
    result = {
        "scope": scope,
        "event": event,
        "games": len(d),
        "sports": m,
        "days": n,
        "draws": draws if n >= 2 else 0,
    }
    old, new = scores(np.ones((1, n)))
    for name, x, y in zip(names, old[0], new[0], strict=True):
        result.update({"old_" + name: x, "new_" + name: y, name + "_delta": y - x})
    if n >= 2:
        rng = np.random.default_rng(SEED)
        differences = []
        for start in range(0, draws, 1024):
            w = rng.multinomial(
                n, np.full(n, 1 / n), size=min(1024, draws - start)
            ).astype(float)
            first, second = scores(w)
            differences.append(second - first)
        for name, (low, high) in zip(
            names,
            np.quantile(np.vstack(differences), [0.025, 0.975], axis=0).T,
            strict=True,
        ):
            result[name + "_low"] = low
            result[name + "_high"] = high
    return result


def evaluate(old, new, old_lines, new_lines, book, draws=DRAWS):
    require(draws > 0, "Need positive resample count")
    tables = review.evaluate(old, new, old_lines, new_lines, book, draws)
    d = transitions(old, new, old_lines, new_lines, book)
    misses = d[d.old_settled.eq(1) & d.old_either.eq(0)]
    matched = d[d.matched]
    scopes = [("ALL", matched), ("NOVEMBER_ONWARD", matched[matched.date >= LATE])]
    require(
        set(d[d.changed].game_key) == set(tables["validation_changes"].game_key),
        "Change ledger mismatch",
    )
    for event in EVENTS:
        summary = tables["validation"].iloc[0]
        for change, suffix in [("RECOVERED", "gain"), ("REGRESSED", "loss")]:
            require(
                (d[event + "_transition"] == change).sum()
                == summary[event + "_" + suffix],
                "Transition count mismatch",
            )
    tables["validation_transitions"] = d
    tables["validation_misses"] = misses
    tables["validation_groups"] = pd.DataFrame(
        [row for name, q in scopes for row in groups(q, name)]
    )
    tables["validation_gaps"] = pd.DataFrame(
        [
            gap_summary(q, name, event, draws)
            for name, q in scopes
            if len(q)
            for event in EVENTS
        ]
    )
    return tables


def main():
    out = evaluate(
        read(review.HERE / "predictions.csv"),
        read(HERE / "predictions.csv"),
        read(review.HERE / "lines.csv"),
        read(HERE / "lines.csv"),
        read(BOOK),
    )
    d = out["validation_transitions"]
    require(
        (len(d), d.old_settled.sum(), len(out["validation_misses"])) == (421, 420, 66),
        "Review benchmark drift",
    )
    for name, q in out.items():
        q.to_csv(HERE / (name + ".csv"), index=False, lineterminator="\n")
    print(
        out["validation"][
            [
                "scope",
                "matched",
                "old_either_wins",
                "new_either_wins",
                "either_gain",
                "either_loss",
                "either_low",
                "either_high",
            ]
        ].to_string(index=False)
    )
    print(out["validation_gaps"].to_string(index=False))


if __name__ == "__main__":
    main()
