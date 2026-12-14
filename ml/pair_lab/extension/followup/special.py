"""Match each earlier NBA exception by calendar date, team identities and oriented total."""

import pandas as pd

from . import read, save


def fixtures():
    east = "Eastern Conf All-Stars"
    west = "Western Conf All-Stars"
    base = "https://www.nba.com/news/"
    for phase, slug, rows in [
        (
            "all_star",
            "history-nba-all-star-game",
            [
                ("2015-02-15", east, west, 158, 163, "Russell Westbrook"),
                ("2016-02-14", east, west, 173, 196, "Russell Westbrook"),
                ("2017-02-19", west, east, 192, 182, "Anthony Davis"),
                ("2018-02-18", "Team Stephen", "Team LeBron", 145, 148, "LeBron James"),
                ("2019-02-17", "Team Giannis", "Team LeBron", 164, 178, "Kevin Durant"),
                (
                    "2020-02-16",
                    "Team Giannis",
                    "Team LeBron",
                    155,
                    157,
                    "Kawhi Leonard",
                ),
                (
                    "2021-03-07",
                    "Team Durant",
                    "Team LeBron",
                    150,
                    170,
                    "Giannis Antetokounmpo",
                ),
            ],
        ),
        (
            "rising_stars",
            "history-nba-rising-stars-challenge",
            [
                ("2015-02-13", "USA", "World", 112, 121, "Andrew Wiggins"),
                ("2016-02-12", "USA", "World", 157, 154, "Zach LaVine"),
                ("2017-02-17", "USA", "World", 141, 150, "Jamal Murray"),
                ("2018-02-16", "USA", "World", 124, 155, "Bogdan Bogdanovic"),
                ("2019-02-15", "USA", "World", 161, 144, "Kyle Kuzma"),
                ("2020-02-14", "USA", "World", 151, 131, "Miles Bridges"),
            ],
        ),
        (
            "play_in",
            "play-in-tournament-history",
            [
                ("2020-08-15", "POR", "MEM", 126, 122, None),
                ("2021-05-18", "BOS", "WAS", 118, 100, None),
                ("2021-05-18", "IND", "CHA", 144, 117, None),
                ("2021-05-19", "LAL", "GSW", 103, 100, None),
                ("2021-05-19", "MEM", "SAS", 100, 96, None),
                ("2021-05-20", "WAS", "IND", 142, 115, None),
                ("2021-05-21", "GSW", "MEM", 112, 117, None),
            ],
        ),
    ]:
        for day, a, b, x, y, mvp in rows:
            yield {
                "date": day,
                "phase": phase,
                "home": a,
                "away": b,
                "points_a": x,
                "points_b": y,
                "mvp": mvp,
                "reference": base + slug,
            }


def reconcile(new, exceptions):
    exceptions = exceptions.copy()
    rev = (
        exceptions.date.eq("2021-05-21")
        & exceptions.home.eq("MEM")
        & exceptions.away.eq("GSW")
    )
    for x, y in [
        ("home", "away"),
        ("score_a_x", "score_b_x"),
        ("score_a_y", "score_b_y"),
    ]:
        exceptions.loc[rev, [x, y]] = exceptions.loc[rev, [y, x]].to_numpy(copy=True)
    keys = ["date", "home", "away"]
    d = new.merge(
        exceptions[
            keys
            + [
                "score_a_x",
                "score_a_y",
                "score_b_x",
                "score_b_y",
                "game_id_x",
                "game_id_y",
            ]
        ],
        how="outer",
        on=keys,
        validate="1:1",
        indicator=True,
    )
    for side in ["a", "b"]:
        for col in ["x", "y"]:
            score = d[f"score_{side}_{col}"]
            if (score.notna() & ~score.eq(d["points_" + side])).any():
                raise ValueError("conflicting published result")
    if d._merge.eq("right_only").any():
        raise ValueError("unmatched earlier result")
    d["action"] = d._merge.map({"left_only": "added", "both": "reconciled"})
    d["date_source"] = d.date.map(
        {
            "2015-02-13": "https://www.houstonchronicle.com/sports/rockets/article/NBA-All-Star-Weekend-report-Wiggins-World-win-6080889.php",
            "2016-02-12": "https://hoopshabit.com/2016/02/12/2016-nba-all-star-rising-stars-challenge-recap/",
            "2017-02-17": "https://www.nba.com/game/wld-vs-usa-0031600002",
        }
    )
    d.loc[d.date.eq("2021-05-21"), "date_source"] = (
        "https://www.nba.com/game/0052000211-grizzlies-vs-warriors-san-francisco-ca-05-21-2021"
    )
    d["prior_order_reversed"] = d.date.eq("2021-05-21")
    return d.drop(columns="_merge").sort_values("date")


if __name__ == "__main__":
    d = reconcile(pd.DataFrame(fixtures()), read("nba_crosscheck_exceptions", "."))
    print(d.groupby("phase").size())
    save("nba_events", d)
