"""Result reconciliation. Lost shot detail cannot be inferred from final scores."""

import numpy as np
import pandas as pd

from . import REPORT, read, save
from .nhl import periods


def resolve(d):
    d = d.copy()
    # Compute the third-party endpoint with at most one deciding point.
    ot = np.array(periods(d.ot.fillna("0:0"))).T
    so = np.array(periods(d.so.fillna("0:0"))).T
    bonus = ot + so
    r = d[["h_reg", "a_reg"]].to_numpy()
    assert (bonus.sum(axis=1) <= 1).all()
    box = d[["home_mp", "away_mp"]].to_numpy(copy=True)
    shot = d[["home_play", "away_play"]].to_numpy(copy=True)
    other = r + bonus
    for vals in [box, shot]:
        tied = vals[:, 0] == vals[:, 1]
        vals[tied, 0] += d.winner.to_numpy()[tied]
        vals[tied, 1] += 1 - d.winner.to_numpy()[tied]
    nonlevel = other[:, 0] != other[:, 1]
    valid = d.period_ok.eq(True).to_numpy() & nonlevel
    box_ok = (other == box).all(axis=1) & valid
    shot_ok = (other == shot).all(axis=1) & valid
    internal = (box == shot).all(axis=1)
    d["final_basis"] = np.select(
        [box_ok, shot_ok, internal & ~valid],
        ["team and results", "shots and results", "one archive only"],
        default="review",
    )
    pair = np.where((box_ok | shot_ok)[:, None], other, box)
    pair[d.final_basis.eq("review").to_numpy()] = np.nan
    d[["final_home", "final_away"]] = pair
    d["changed"] = d.final_basis.ne("review") & (shot != pair).any(axis=1)
    d["alias_inferred"] = d.alias.eq(True)
    # Keep score-only corrections out of the shot model.
    d["include_events"] = d.training & ~d.changed & d.final_basis.ne("review")
    return d


def main():
    d = resolve(read("schedule"))
    print(d.final_basis.value_counts(), d.changed.sum())
    save("results", d, True)
    save(
        "result_review",
        d[d.changed | d.final_basis.eq("review")][
            [
                "game_id",
                "day",
                "home",
                "away",
                "home_mp",
                "away_mp",
                "home_play",
                "away_play",
                "final_home",
                "final_away",
                "reg",
                "ot",
                "so",
                "source",
                "line",
                "final_basis",
                "alias_inferred",
            ]
        ],
    )
    q = d[d.season.between(2015, 2020) & d.game_type.eq("REG")]
    rows = []
    for side, opp in [("home", "away"), ("away", "home")]:
        g = q["final_" + side]
        c = q["final_" + opp]
        rows.append(
            pd.DataFrame(
                {
                    "season": q.season,
                    "team": q[side],
                    "complete": g.notna(),
                    "goals": g,
                    "conceded": c,
                    "wins": (g > c),
                }
            )
        )
    totals = (
        pd.concat(rows)
        .groupby(["season", "team"])
        .agg(
            resolved=("complete", "sum"),
            new_gf=("goals", "sum"),
            new_ga=("conceded", "sum"),
            new_wins=("wins", "sum"),
        )
        .reset_index()
    )
    agg = pd.read_csv(REPORT / "season_review.csv").merge(
        totals, on=["season", "team"], validate="1:1"
    )
    agg["wins_checked"] = agg.resolved.eq(agg.played) & agg.new_wins.eq(agg.victories)
    agg["goals_checked"] = (
        agg.resolved.eq(agg.played)
        & agg.new_gf.eq(agg.scored_ref)
        & agg.new_ga.eq(agg.conceded_ref)
    )
    print(
        agg.groupby("season")[
            ["count_confirmed", "wins_checked", "goals_checked"]
        ].sum()
    )
    save("club_checks", agg)


if __name__ == "__main__":
    main()
