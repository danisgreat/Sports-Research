"""Download official game-day snapshots. An NFL week has no inferred publication timestamp."""

import pandas as pd

from . import DATA, batch, save


def requests():
    nba = pd.read_csv(DATA / "espn_schedules.csv.gz", low_memory=False)
    dates = sorted(
        nba.loc[nba.league.eq("nba") & nba.year.between(2019, 2021), "date"].unique()
    )
    dates = [d for d in dates if d >= "2019-10-01"]
    request = [
        (
            "nba",
            d,
            f"https://ak-static.cms.nba.com/referee/injury/Injury-Report_{d}_05PM.pdf",
        )
        for d in dates
    ]
    for y in range(2014, 2022):
        for stage in (
            ["reg" + str(i) for i in range(1, 19 if y == 2021 else 18)]
            if y != 2014
            else []
        ) + ([] if y == 2021 else ["post1", "post2", "post3", "post4"]):
            request.append(
                ("nfl", y, f"https://www.nfl.com/injuries/league/{y}/{stage}")
            )
    return request


def validate(q, raw):
    if q[0] == "nba" and not raw.startswith(b"%PDF"):
        raise ValueError("Not PDF")
    if q[0] == "nfl" and b"nfl-o-injury-report__unit" not in raw:
        raise ValueError("No injury units")
    return [q[1]]


if __name__ == "__main__":
    _, logs = batch("availability", requests(), validate)
    save("availability_sources", logs)
