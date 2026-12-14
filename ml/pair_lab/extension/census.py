"""Coverage checks independent of model training."""

import pandas as pd

from . import DATA, OLD, save
from .availability import clubs


def round_robin(d, count):
    teams = set(d.a) | set(d.b)
    pairs = set(zip(d.a, d.b, strict=True))
    return (
        len(teams) == count
        and len(d) == count * (count - 1)
        and pairs == {(a, b) for a in teams for b in teams if a != b}
    )


def main():
    f = pd.read_csv(DATA / "openfootball.csv.gz")
    expected = {
        "en.1": 20,
        "en.2": 24,
        "es.1": 20,
        "it.1": 20,
        "de.1": 18,
        "fr.1": 20,
        "pt.1": 18,
        "nl.1": 18,
    }
    rows = []
    for (league, season), d in f.groupby(["league", "season"]):
        if league not in expected or not 2015 <= int(season[:4]) <= 2020:
            continue
        n = expected[league]
        rows.append(
            {
                "league": league,
                "season": season,
                "observed": len(d),
                "double_round_robin_size": n * (n - 1),
                "every_ordered_pair_once": round_robin(d, n),
            }
        )
    save("round_robin", pd.DataFrame(rows))
    s = (
        pd.read_csv(DATA / "espn_schedules.csv.gz", low_memory=False)
        .query("league=='nba'")
        .copy()
    )
    boxes = pd.read_csv(
        OLD / "annual_2015_2021/PHASE_FIXTURE_SCORES_2015_2021.csv", low_memory=False
    )
    boxes = boxes[
        (boxes.competition == "NBA")
        & boxes.phase.isin(["regular_season", "postseason", "play_in"])
    ].copy()
    totals = []
    for t, h, a in [(s, "a", "b"), (boxes, "team_a", "team_b")]:
        names = clubs()
        names.update({v: v for v in names.values()})
        t["home"] = t[h].map(names).fillna(t[h])
        t["away"] = t[a].map(names).fillna(t[a])
    key = ["year", "date", "home", "away"]
    out = boxes.merge(s, on=key, how="outer", indicator=True, validate="1:1")
    out["same"] = out.score_a_x.eq(out.score_a_y) & out.score_b_x.eq(out.score_b_y)
    for y, d in out.groupby("year"):
        totals.append(
            {
                "year": y,
                "paired": d._merge.eq("both").sum(),
                "matching": d.same.sum(),
                "box_only": d._merge.eq("left_only").sum(),
                "schedule_only": d._merge.eq("right_only").sum(),
            }
        )
    save("nba_crosscheck", pd.DataFrame(totals))
    save("nba_crosscheck_exceptions", out[~out.same], True)
    print(
        pd.DataFrame(rows).every_ordered_pair_once.value_counts(),
        pd.DataFrame(totals).to_string(),
    )


if __name__ == "__main__":
    main()
