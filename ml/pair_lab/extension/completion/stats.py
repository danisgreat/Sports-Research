"""Internal player lines and source-specific seasonal benchmarks."""

import json
import re

import pandas as pd

from . import save
from .aggregate import read


def players(d):
    for g in d[d.sport == "Australian rules"].itertuples():
        if not g.player_stats:
            continue
        for r in json.loads(g.player_stats):
            team = [g.a, g.b][r["side"]]
            stats = {
                name: int(r[code]) if r.get(code, "").isdigit() else None
                for name, code in [
                    ("kicks", "KI"),
                    ("handballs", "HB"),
                    ("disposals", "DI"),
                    ("marks", "MA"),
                    ("tackles", "TA"),
                    ("hitouts", "HO"),
                    ("frees_for", "FF"),
                    ("frees_against", "FA"),
                ]
            }
            gb = re.fullmatch(r"(\d+)\.(\d+)", r.get("G.B", ""))
            if gb:
                stats.update(
                    goals=int(gb[1]),
                    behinds=int(gb[2]),
                    points=int(gb[1]) * 6 + int(gb[2]),
                )
            yield {
                "league": g.league,
                "team": team,
                "profile": r["profile"],
                "sample": g.Index,
                "date": g.date,
                "year": g.year,
                **stats,
            }


def main():
    d = read("samples")
    p = pd.DataFrame(players(d))
    if not (p.kicks + p.handballs == p.disposals).all():
        raise ValueError("disposal mismatch")
    dup = p.duplicated(["profile", "sample"], keep=False)
    save("player_exceptions", p[dup], True)
    p = p[~dup].copy()
    p["shots"] = p.goals + p.behinds
    p["conversion"] = p.goals / p.shots.where(p.shots > 0)
    save("player_lines", p, True)
    sums = (
        p.groupby(["league", "year", "profile"])
        .agg(
            games=("sample", "nunique"),
            disposals=("disposals", "sum"),
            tackles=("tackles", "sum"),
            goals=("goals", "sum"),
            scoring_shots=("shots", "sum"),
            scoring_rows=("shots", "count"),
            tackle_rows=("tackles", "count"),
        )
        .reset_index()
    )
    sums["disposals_per_game"] = sums.disposals / sums.games
    sums["conversion"] = sums.goals / sums.scoring_shots.where(sums.scoring_shots > 0)
    save("player_years", sums, True)
    group = ["league", "year"]
    top = []
    for col in ["goals", "tackles", "disposals"]:
        z = sums.copy()
        if col != "disposals":
            z = z[z["scoring_rows" if col == "goals" else "tackle_rows"] == z.games]
        v = z[z[col] == z.groupby(group)[col].transform("max")]
        top.append(
            v[group + ["profile", "games", col]]
            .rename(columns={col: "value"})
            .assign(metric=col)
        )
    save("player_leaders", pd.concat(top), True)
    save(
        "player_summary",
        p.groupby(group)
        .agg(
            rows=("date", "size"),
            games=("sample", "nunique"),
            profiles=("profile", "nunique"),
            mean_disposals=("disposals", "mean"),
            mean_tackles=("tackles", "mean"),
            max_disposals=("disposals", "max"),
            max_goals=("goals", "max"),
        )
        .reset_index(),
    )
    print("players", len(p), p.profile.nunique(), p["sample"].nunique(), int(dup.sum()))
    t = pd.concat(
        [
            d.assign(team=d.a, scored=d.score_a, allowed=d.score_b),
            d.assign(team=d.b, scored=d.score_b, allowed=d.score_a),
        ]
    )
    t = t[~t.sport.isin(["Cricket", "Tennis"])]
    t["margin"] = t.scored - t.allowed
    t["score_win"] = t.margin.gt(0)
    season = (
        t.groupby(["sport", "league", "feed", "year", "score_basis", "team"])
        .agg(
            games=("date", "size"),
            scored=("scored", "mean"),
            allowed=("allowed", "mean"),
            margin=("margin", "mean"),
            higher_score_share=("score_win", "mean"),
        )
        .reset_index()
    )
    save("team_years", season, True)
    g = d[d.feed == "top_league"]
    print(
        "japan",
        len(g),
        g.detail_match.astype(str).eq("True").sum(),
        g.scoring_log_ok.astype(str).eq("True").sum(),
    )
    save(
        "japan_conditions",
        g.groupby(["year", "weather", "surface"], dropna=False)
        .agg(games=("date", "size"), venues=("venue", "nunique"))
        .reset_index(),
    )


if __name__ == "__main__":
    main()
