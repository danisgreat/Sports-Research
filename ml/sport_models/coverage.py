"""Offline census of local result sources and actual model inputs, aggregated only."""

from pathlib import Path

import numpy as np
import pandas as pd

from . import cricket, data, engine

REPORT = Path(__file__).resolve().parents[2] / "research/sport_models/validation_2026_12_12"


def source(s):
    """One source row per fixture, including undated results and unused competitions."""
    if s == "tennis":
        d = pd.concat([data.csv(p) for p in data.source_files(s)])
        return d[d.outcome.eq("COMPLETED")].copy(), "match_date", ["games_w", "games_l"]
    if s == "cricket":
        d = data.csv(cricket.DIR / "INNINGS.csv")
        return (
            d[d.format.eq("T20") & d.innings.eq(1) & d.super_over.eq("N")],
            "start_date",
            ["p1_runs", "runs"],
        )
    if s == "afl":
        d = data.csv(data.source_files(s)[0])
        return d[d.is_home.eq(1)], "date", ["result_for", "result_against"]
    if s == "soccer":
        d = data.csv(data.source_files(s)[0])
        return d[d.status.eq("PLAYED")], "date", ["ft_home", "ft_away"]
    if s == "corners":
        d = data.csv(data.source_files(s)[0])
        d["competition"] = "Soccer/Brasileirao Serie A"
        return d, "date", ["home_ft", "away_ft"]
    scores = ["home_pts", "away_pts"] if s == "basketball" else ["home_score", "away_score"]
    return data.csv(data.BULK / s / "v30.1/GAMES.csv"), "date", scores


def census(s, d, ok, fields):
    raw, clock, scores = source(s)
    raw = raw.dropna(subset=scores)
    rows, stats = [], []
    for comp in sorted(set(raw.competition.dropna()) | set(d.competition)):
        r = raw[raw.competition == comp]
        issue, count = "", None
        if s == "soccer":
            issue, count = (
                "missing_half_time",
                r[["ht_home", "ht_away"]].isna().any(axis=1).sum(),
            )
        elif s == "rugby_union":
            issue, count = "imprecise_date", r.date_precision.notna().sum()
        elif s == "ice_hockey":
            issue, count = (
                "missing_regulation",
                r[["home_reg", "away_reg"]].isna().any(axis=1).sum(),
            )
        elif s == "baseball":
            issue, count = "score_conflict", r.score_conflict.eq(1).sum()
        elif s == "tennis":
            issue, count = (
                "missing_player_link",
                r[["winner_wiki", "loser_wiki"]].isna().any(axis=1).sum(),
            )
        ix = d.competition.eq(comp).to_numpy()
        games = d[ix]
        rows.append(
            {
                "sport": s,
                "competition": comp,
                "scored": len(r),
                "missing_date": r[clock].isna().sum(),
                "history": len(games),
                "ready": int(ok[ix].sum()),
                "latest": games.date.max(),
                "history_2026": games.date.str.startswith("2026").sum(),
                "issue": issue,
                "affected": count,
            }
        )
        for f in fields:
            both = np.isfinite(games[["a_" + f, "b_" + f]].to_numpy(float)).all(axis=1)
            stats.append(
                {
                    "sport": s,
                    "competition": comp,
                    "field": f,
                    "history": len(games),
                    "both_present": both.sum(),
                    "missing_either": (~both).sum(),
                }
            )
    return rows, stats


def history(s):
    if s == "cricket":
        d, x, ok, _, y = cricket.observations(data.CUTOFF)
        fields = ["early_wickets", "boundary_runs", "dots"]
    else:
        d, fields = data.load(s)
        x, ok, _ = engine.design(s, d, fields)
        y = d[["u", "v"]].to_numpy(float)
    return d, x, ok, y, fields


def audit(out=REPORT):
    out.mkdir(parents=True, exist_ok=True)
    coverage, fields = [], []
    for s in data.SPORTS:
        d, _, ok, _, names = history(s)
        rows, stats = census(s, d, ok, names)
        coverage.extend(rows)
        fields.extend(stats)
        print(s, len(d), int(ok.sum()), flush=True)
    frame = pd.DataFrame(coverage)
    frame["affected"] = frame.affected.astype("Int64")
    frame.to_csv(out / "coverage.csv", index=False)
    pd.DataFrame(fields).to_csv(out / "fields.csv", index=False)


if __name__ == "__main__":
    audit()
