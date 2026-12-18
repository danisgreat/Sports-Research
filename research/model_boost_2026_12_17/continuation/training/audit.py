"""Independently verify two selections against immutable zero-based exam row IDs.

Run with python -m research.model_boost_2026_12_17.continuation.training.audit.
Differences use new minus old. Percentile intervals resample whole recorded
calendar days with replacement, sharing the same draws for both selectors.
They describe retrospective variation, not future or prospective coverage.
"""

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "either_pairs.csv"
NEW = HERE / "predictions.csv"
BOOK = HERE.parents[1] / "book_lines" / "BOOK_LINES.csv"
LATE = "2026-11-01"
DRAWS = 50_000
SEED = 20261218
FLAGS = ("settled", "decided", "either", "both")
PROBS = ("p_either", "p_both", "calibrated_either", "calibrated_both")


def read(path):
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(pairs, book):
    """Validate the supplied labels, then return results recomputed from the exam."""
    require(not pairs.empty, "Empty pair ledger")
    require(
        pairs.game_key.is_unique and pairs.card.is_unique, "Duplicate fixture or card"
    )
    out = []
    for row in pairs.to_dict("records"):
        key = row["game_key"]
        require(bool(key and row["card"] and row["sport"]), "Empty identity")
        dt = date.fromisoformat(row["date"])
        require(
            dt.isoformat() == row["date"] and dt <= date(2026, 12, 15),
            f"Invalid date {key}",
        )
        if "last_known" in row:
            require(
                date.fromisoformat(row["last_known"]) <= dt,
                f"Unavailable history {key}",
            )
        if "fit_date" in row or "trained_through" in row:
            fit = date.fromisoformat(row.get("fit_date", ""))
            last = date.fromisoformat(row.get("trained_through", ""))
            require(
                fit <= min(dt, date(2026, 11, 1)), f"Fit after game or freeze {key}"
            )
            require((fit - last).days >= 21, f"Training embargo breached {key}")
        indices = []
        grades = []
        for label in ("first", "second"):
            text = str(row[label])
            require(
                text.isascii() and text.isdigit() and int(text) < len(book),
                f"Invalid index {key}",
            )
            i = int(text)
            side = book.iloc[i]
            require(
                (key, row["card"], row["sport"], row["date"])
                == (side.game_key, side.card_id, side.sport, side.date),
                f"Wrong fixture {key}",
            )
            require(str(side.synthetic_side) == "0", f"Synthetic side {key}")
            require(
                row[label + "_contract"] == side.contract and bool(side.contract),
                f"Wrong contract {key}",
            )
            require(
                side.result in ("WIN", "LOSS", "PUSH", "VOID")
                and row[label + "_grade"] == side.result,
                f"Wrong grade {key}",
            )
            indices.append(i)
            grades.append(side.result)
        require(indices[0] != indices[1], "Repeated selection " + key)
        settled = "VOID" not in grades
        wins = grades.count("WIN")
        expected = (settled, settled and "PUSH" not in grades, wins >= 1, wins == 2)
        for name, value in zip(FLAGS, expected, strict=True):
            require(
                str(row[name]).lower() in (str(value).lower(), str(int(value))),
                f"Wrong {name} flag {key}",
            )
            row[name] = int(value)
        for name in PROBS:
            row[name] = float(row[name])
            require(0 <= row[name] <= 1, f"Invalid {name} {key}")
        for prefix in ("p_", "calibrated_"):
            require(
                row[prefix + "both"] <= row[prefix + "either"] + 1e-12,
                f"Incoherent mass {key}",
            )
        row.update(pair=tuple(sorted(indices)), neither=int(wins == 0))
        out.append(row)
    return pd.DataFrame(out).set_index("game_key").sort_index()


def paired_intervals(dates, changes, draws):
    """Resample paired daily sums and counts, then divide by games in each replicate."""
    totals = changes.assign(n=1).groupby(dates, sort=True).sum().to_numpy(float)
    n = len(totals)
    if n < 2:
        return {}
    rng = np.random.default_rng(SEED)
    blocks = []
    for start in range(0, draws, 1024):
        ix = rng.integers(0, n, size=(min(1024, draws - start), n))
        samples = totals[ix].sum(axis=1)
        blocks.append(samples[:, :-1] / samples[:, [-1]])
    low, high = np.quantile(np.concatenate(blocks), [0.025, 0.975], axis=0)
    return {
        metric + "_" + suffix: value
        for suffix, values in (("low", low), ("high", high))
        for metric, value in zip(changes.columns, values, strict=True)
    }


def summary(scope, q, draws):
    s = q.loc[q.old_settled.eq(1) & q.new_settled.eq(1)]
    result = {
        "scope": scope,
        "candidates": len(q),
        "matched": len(s),
        "void_omitted": len(q) - len(s),
        "days": s.date.nunique(),
        "changed": int(s.changed.sum()),
        "decided": int((s.old_decided & s.new_decided).sum()),
    }
    if s.empty:
        return result
    changes = {}
    for label in ("old", "new"):
        result[label + "_push_pairs"] = len(s) - int(s[label + "_decided"].sum())
        result[label + "_one_win"] = int(
            (s[label + "_either"] - s[label + "_both"]).sum()
        )
    for event in ("either", "both", "neither"):
        for label in ("old", "new"):
            data = s[label + "_" + event]
            result[
                label + "_" + event + "_wins"
                if event != "neither"
                else label + "_neither"
            ] = int(data.sum())
            result[label + "_" + event + "_rate"] = data.mean()
        diff = s["new_" + event] - s["old_" + event]
        changes[event] = diff
        result[event + "_gain"] = int(diff.gt(0).sum())
        result[event + "_loss"] = int(diff.lt(0).sum())
    for name in PROBS:
        event = name.split("_")[-1]
        errors = {}
        for label in ("old", "new"):
            prob = s[label + "_" + name]
            errors[label] = (prob - s[label + "_" + event]) ** 2
            result[label + "_" + name] = prob.mean()
            result[label + "_" + name + "_brier"] = errors[label].mean()
        changes[name + "_brier"] = errors["new"] - errors["old"]
    result.update({k + "_delta": v.mean() for k, v in changes.items()})
    result.update(paired_intervals(s.date, pd.DataFrame(changes), draws))
    return result


def audit(old, new, book, draws=DRAWS):
    left, right = (verify(x, book) for x in (old, new))
    require(left.index.equals(right.index), "Different game sets")
    ids = ["card", "date", "sport"]
    require(left[ids].equals(right[ids]), "Changed card, date or sport")
    cols = [
        "pair",
        "first",
        "second",
        "first_grade",
        "second_grade",
        "first_contract",
        "second_contract",
        *PROBS,
        *FLAGS,
        "neither",
    ]
    both = (
        left[ids]
        .join(left[cols].add_prefix("old_"))
        .join(right[cols].add_prefix("new_"))
    )
    both["changed"] = both.old_pair.ne(both.new_pair)
    rows = []
    for scope, q in [("ALL", both), *both.groupby("sport", sort=True)]:
        rows.append(summary(scope, q, draws))
        late = "NOVEMBER_ONWARD" if scope == "ALL" else "NOVEMBER_ONWARD/" + scope
        rows.append(summary(late, q[q.date >= LATE], draws))
    missed = both.loc[
        both.old_settled.eq(1) & both.new_settled.eq(1) & both.new_neither.eq(1)
    ]
    return pd.DataFrame(rows), missed.drop(
        columns=["old_pair", "new_pair"]
    ).reset_index()


def main():
    report, misses = audit(read(OLD), read(NEW), read(BOOK))
    report.to_csv(HERE / "audit.csv", index=False, lineterminator="\n")
    misses.to_csv(HERE / "misses.csv", index=False, lineterminator="\n")
    print(
        report[
            [
                "scope",
                "matched",
                "old_either_wins",
                "new_either_wins",
                "new_both_wins",
                "new_neither",
                "changed",
            ]
        ].to_string(index=False)
    )


if __name__ == "__main__":
    main()
