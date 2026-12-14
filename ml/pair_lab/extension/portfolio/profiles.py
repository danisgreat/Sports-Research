"""Assignment, news and observational profiles, with no availability inferred from a game sheet."""

import pandas as pd

from . import BASE, REPORT, save

NEWS = {
    "roosters-coach-regrets-playing-pearce": [
        (
            "Trent Robinson",
            "coach",
            "Reconsidered bringing Mitchell Pearce back after injury",
        )
    ],
    "coaches-question-timing-of-players-dispute": [
        (p, "coach", "Questioned when players raised a dispute")
        for p in ("Wayne Bennett", "Paul Green")
    ],
    "walters-starts-his-coaching-career-with-a-win": [
        ("Kevin Walters", "coach", "Won his first game in charge of Queensland")
    ],
    "titans-coach-questions-crucial-calls": [
        ("Neil Henry", "coach", "Sought clarification of two decisions"),
        (
            "Tony Archer",
            "referees chief",
            "Named as the official from whom Henry sought clarification",
        ),
    ],
    "sea-eagles-trent-barrett-questions-bunker-during-panthers-finals-loss": [
        (
            "Trent Barrett",
            "coach",
            "Criticised video review in the Panthers finals loss",
        )
    ],
    "queensland-maroons-womens-state-of-origin-coach-jason-hetherington-calls-for-three-game-series-and-longer-matches": [
        ("Jason Hetherington", "coach", "Advocated an expanded women’s Origin series")
    ],
    "nsw-womens-state-of-origin-team-named": [
        ("Ben Cross", "coach", "Addressed eligibility after NSW team selection")
    ],
    "samoan-coach-matt-parish-committed-for-the-long-haul": [
        ("Matt Parish", "coach", "Reaffirmed commitment to Samoa")
    ],
    "welcome-selection-headaches-for-bulldogs-coach-dean-pay": [
        ("Dean Pay", "coach", "Discussed selection after a trial victory")
    ],
    "bennetts-moving-tribute-to-other-master-coach-thompson": [
        ("Wayne Bennett", "coach", "Remembered Duncan Thompson")
    ],
}


def leaders(f, keys, stats):
    totals = (
        f.groupby([*keys, "person", "id"], as_index=False)[stats]
        .sum(min_count=1)
        .melt(id_vars=[*keys, "person", "id"], var_name="metric")
    )
    return totals[
        totals.value.eq(totals.groupby([*keys, "metric"]).value.transform("max"))
        & totals.value.gt(0)
    ]


def main():
    def read(name):
        return pd.read_csv(BASE / (name + ".csv.gz"), low_memory=False)

    g = read("league")
    r = pd.read_csv(REPORT / "editorial.csv")
    reports = r[r.kind.eq("report")].merge(
        g[["source", "game", "start"]], on="source", validate="1:1"
    )
    reports["minutes_from_start"] = (
        pd.to_datetime(reports.published, utc=True)
        - pd.to_datetime(reports.start, utc=True)
    ).dt.total_seconds() / 60
    assert (
        reports.minutes_from_start.between(60, 1440).all() and reports.words.gt(0).all()
    )
    save("linked_reports", reports)
    timeline = []
    for item in r.itertuples():
        for name, role, note in NEWS.get(item.url.rstrip("/").split("/")[-1], []):
            timeline.append(
                {
                    "person": name,
                    "role": role,
                    "published": item.published,
                    "source": item.url,
                    "summary": note,
                }
            )
    save("staff_news", pd.DataFrame(timeline).sort_values("published"))
    v = (
        g.assign(total=g.score_a + g.score_b)
        .groupby(
            ["year", "code", "league", "venue", "city", "weather", "ground"],
            dropna=False,
        )
        .agg(
            games=("game", "size"),
            mean_points=("total", "mean"),
            first_seen=("date", "min"),
            last_seen=("date", "max"),
        )
        .reset_index()
    )
    save("conditions", v)
    p = read("league_players").merge(
        g[g.players_checked][["game", "year", "league"]], on="game", validate="m:1"
    )
    p["person"] = p.firstName.fillna("") + " " + p.lastName.fillna("")
    p["id"] = p.playerId
    top = leaders(
        p,
        ["year", "league"],
        ["points", "tries", "tacklesMade", "allRunMetres", "minutesPlayed"],
    )
    save("league_leaders", top)
    c = read("cricket")
    c.league = c.league.fillna("unnamed")
    keys = ["year", "gender", "kind", "league"]
    cr = read("players").merge(c[["game", *keys]], on="game", validate="m:1")
    cr["id"] = cr.identifier
    awards = c[c.award.notna()].copy()
    awards["award"] = awards.award.str.split("|", regex=False)
    save(
        "match_awards",
        awards.explode("award")[
            ["game", "date", "gender", "kind", "league", "award", "source"]
        ],
        True,
    )
    save(
        "cricket_leaders",
        leaders(cr, keys, ["runs", "credited", "fours", "sixes", "dots"]),
    )
    print(len(reports), len(timeline), len(v), len(awards), len(top))


if __name__ == "__main__":
    main()
