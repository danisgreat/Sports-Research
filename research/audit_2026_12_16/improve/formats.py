"""Sex- and format-specific empirical first-innings priors. No prices or team adjustments."""

from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

PRIVATE = Path.home() / "sports_private_data"
ROOTS = (
    PRIVATE / "audit_20261216/early/cricket",
    PRIVATE / "history_2015_2021/cricket_tables",
    Path(__file__).resolve().parents[2] / "bulk_history/cricket/v30.1",
)
GROUPS = {
    "Cricket/Men's ODI": "Men_s_ODI",
    "Cricket/Women's ODI": "Women_s_ODI",
    "Cricket/The Hundred Men": "The_Hundred_Men",
    "Cricket/The Hundred Women": "The_Hundred_Women",
}
CUTOFF = date(2026, 12, 14).toordinal()


def season(root):
    def load(name, cols):
        d = pd.read_csv(root / (name + ".csv"), usecols=cols.split(), low_memory=False)
        return d[d.competition.isin(GROUPS)]

    key = "competition match_id start_date"
    m = load("MATCHES", key + " end_date scheduled_overs result method balls_per_over")
    m = m[
        m.start_date.eq(m.end_date)
        & m.start_date.between("2011-12-16", "2026-12-14")
        & m.result.isin(["win", "tie"])
        & m.method.isna()
    ]
    i = load(
        "INNINGS",
        key
        + " innings super_over p1_runs p1_legal_balls legal_balls all_out runs batting_team",
    )
    i = i[i.innings.eq(1) & i.super_over.eq("N")]
    d = m.merge(i, on=key.split(), validate="1:1")
    odi = d.competition.str.endswith("ODI")
    d = d[
        d.scheduled_overs.eq(np.where(odi, 50, 20))
        & d.balls_per_over.eq(np.where(odi, 6, 5))
        & d.p1_legal_balls.eq(np.where(odi, 60, 25))
        & (
            d.legal_balls.eq(np.where(odi, 300, 100))
            | (d.all_out.eq("Y") & d.legal_balls.lt(np.where(odi, 300, 100)))
        )
    ].copy()
    files = (
        ["OVERS"]
        if (root / "OVERS.csv").exists()
        else ["OVERS_" + suffix for suffix in GROUPS.values()]
    )
    o = pd.concat(
        [
            load(f, key + " innings batting_team over runs legal_balls score_end")
            for f in files
        ],
        ignore_index=True,
    )
    o = o[o.innings.eq(1) & o.over.between(1, 10)].sort_values(["match_id", "over"])
    groups = o.groupby("match_id")
    o["balls"] = groups.legal_balls.cumsum()
    o["check"] = groups.runs.cumsum()
    for n in [5, 10]:
        col = "FIVE" if n == 5 else "EARLY"
        subset = o[
            o.over.eq(n)
            & o.balls.eq(n * np.where(o.competition.str.endswith("ODI"), 6, 5))
            & o.check.eq(o.score_end)
        ]
        join = [*key.split(), "batting_team"]
        d = d.merge(
            subset[join + ["score_end"]].rename(columns={"score_end": col}),
            on=join,
            how="left",
            validate="1:1",
        )
    d["EARLY"] = d.EARLY.where(d.competition.str.endswith("ODI"), d.FIVE)
    d = d[d.EARLY.eq(d.p1_runs) & d.FIVE.le(d.EARLY) & d.EARLY.le(d.runs)]
    return d.rename(columns={"runs": "TOTAL"})[
        ["competition", "start_date", "match_id", "FIVE", "EARLY", "TOTAL"]
    ]


@lru_cache(1)
def history():
    d = pd.concat([season(r) for r in ROOTS], ignore_index=True).drop_duplicates()
    if d.match_id.duplicated().any():
        raise ValueError("Conflicting match IDs")
    d["day"] = d.start_date.map(lambda x: date.fromisoformat(x).toordinal())
    return d.sort_values(["day", "match_id"])


def paths(comp, day):
    if comp not in GROUPS:
        return None
    d = history()
    sample = d[d.competition.eq(comp) & d.day.lt(day) & d.day.le(CUTOFF)]
    if sample.empty:
        return None
    cols = ["EARLY", "TOTAL"]
    if comp.endswith("ODI"):
        cols.append("FIVE")
    w = np.exp2((sample.day.to_numpy(float) - sample.day.max()) / 365.25)
    return "FORMAT_PRIOR", {k: sample[k].to_numpy(float) for k in cols}, w / w.sum()


if __name__ == "__main__":
    d = history()
    audit = d.groupby("competition").agg(
        matches=("match_id", "size"),
        earliest=("start_date", "min"),
        latest=("start_date", "max"),
    )
    print(audit)
    audit.to_csv(Path(__file__).with_name("format_counts.csv"))
