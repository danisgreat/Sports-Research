"""Gather original per-season MLB records and field context."""

import calendar

from . import YEARS, download


def retro(y):
    return f"https://www.retrosheet.org/downloads/plays/{y}plays.zip"


def stats(y, m):
    start = f"{y}-{m:02}-01"
    end = f"{y}-{m:02}-{calendar.monthrange(y, m)[1]}"
    return f"https://statsapi.mlb.com/api/v1/schedule?sportId=1&startDate={start}&endDate={end}&hydrate=officials,lineups,gameInfo,weather,linescore,decisions"


def months():
    for y in YEARS:
        for m in range(2, 12):
            yield y, m, stats(y, m)


if __name__ == "__main__":
    download(
        [retro(y) for y in YEARS]
        + [u for *_, u in months()]
        + [
            f"https://www.retrosheet.org/downloads/{n}.zip"
            for n in ["gameinfo", "biodata", "allplayers"]
        ]
    )
