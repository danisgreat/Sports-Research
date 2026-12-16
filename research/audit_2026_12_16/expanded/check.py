"""Check the supplemental snapshot against the baseline and emit source receipts."""

import hashlib
from pathlib import Path

import pandas as pd
from fetch import P

D = Path(__file__).resolve().parent


def read(path):
    return pd.read_csv(path, dtype=str, keep_default_na=False)


scores = read(P / "scores.csv")
audit = read(P / "admission.csv")
assert set(scores.source_url) <= set(
    audit[audit.status.isin(["ALLOWED", "NO_RULES_FILE"])].url
)
audit.groupby(["host", "status"]).size().reset_index(name="paths").to_csv(
    D / "source_decisions.csv", index=False
)

assert (
    scores.source_url.ne("").all()
    and not scores.duplicated(["competition", "game_id"]).any()
)
assert scores.date.gt("2011-12-16").all() and scores.date.lt("2026-12-15").all()
summary = read(D / "summary.csv")
assert summary.rows.astype(int).sum() == len(scores)
base = read(D.parent / "coverage.csv")
assert set(summary.competition) <= set(base.competition)
remaining = []
for entry in base.itertuples():
    y = set(entry.remaining_years_without_evidence.split())
    observed = set(scores.loc[scores.competition == entry.competition, "date"].str[:4])
    remaining.append(
        {
            "competition": entry.competition,
            "previous_blank": int(len(y) == 16),
            "new_years": " ".join(sorted(y & observed)),
            "remaining_years": " ".join(sorted(y - observed)),
        }
    )
pd.DataFrame(remaining).to_csv(D / "remaining.csv", index=False)
print(
    "previously blank",
    sum(x["previous_blank"] for x in remaining),
    "newly represented",
    sum(x["previous_blank"] and bool(x["new_years"]) for x in remaining),
    "competition-year additions",
    sum(len(x["new_years"].split()) for x in remaining),
)
innings = read(P / "innings.csv")
bowling = read(P / "player_match_bowling.csv")
batting = read(P / "player_match_batting.csv")
for table in (innings, bowling, batting):
    assert set(table.match_id) <= set(scores.game_id)
totals = innings.groupby("match_id")[["runs", "legal_balls"]].agg(
    lambda x: x.astype(int).sum()
)
totals["match_rate"] = 6 * totals.runs / totals.legal_balls
bowling["economy"] = (
    6
    * bowling.runs_conceded.astype(float)
    / bowling.legal_balls.astype(float).replace(0, float("nan"))
)
bowling["dot_pct"] = bowling.dots.astype(float) / bowling.legal_balls.astype(
    float
).replace(0, float("nan"))
bowling["economy_minus_match_run_rate"] = bowling.economy - bowling.match_id.map(
    totals.match_rate
)
bowling.to_csv(P / "bowling_rates.csv", index=False)
batting["strike_rate"] = (
    100
    * batting.runs.astype(float)
    / batting.balls.astype(float).replace(0, float("nan"))
)
batting.to_csv(P / "batting_rates.csv", index=False)
receipts = read(P / "downloads.csv")
for row in receipts.itertuples():
    if row.status == "OK":
        assert (
            hashlib.sha256((P / "raw" / row.name).read_bytes()).hexdigest()
            == row.sha256
        )
receipts[receipts.status == "OK"].to_csv(D / "sources.csv", index=False)
pd.DataFrame(
    [
        {
            "file": p.name,
            "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
        }
        for p in sorted(P.glob("*.csv"))
    ]
).to_csv(D / "files.csv", index=False)
