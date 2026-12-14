"""Source plans. Each host has one serial worker with immutable receipts."""

import json

import pandas as pd
from bs4 import BeautifulSoup

from . import DATA, YEARS, cached, download


def baseball():
    for y in YEARS:
        for lid in [121, 124, 130, 442, 439, 128, 120, 127, 6045, 126]:
            yield (
                y,
                lid,
                f"https://statsapi.mlb.com/api/v1/schedule?leagueId={lid}&season={y}&sportId=16,23,21,14",
            )


def taf():
    g = pd.read_csv(
        DATA / "recovery/weather_final.csv.gz", usecols=["station", "start"]
    ).drop_duplicates()
    for station, t in g.groupby("station"):
        for year in sorted(pd.to_datetime(t.start, utc=True).dt.year.unique()):
            yield (
                station,
                int(year),
                f"https://mesonet.agron.iastate.edu/cgi-bin/request/taf.py?station={station}&year1={year}&month1=1&day1=1&hour1=0&minute1=0&year2={year + 1}&month2=1&day2=1&hour2=0&minute2=0&tz=UTC&fmt=comma",
            )


def rl():
    for y in YEARS:
        for c in [145, 169, 134, 115, 156, 135, 133, 104, 105, 167, 148, 161, 116, 119]:
            yield c, y, f"https://www.nrl.com/draw/?competition={c}&season={y}"
        for r in [
            "grand-final",
            "finals-week-3",
            "finals-week-2",
            "finals-week-1",
            "round-1",
        ]:
            yield 111, y, f"https://www.nrl.com/draw/nrl-premiership/{y}/{r}/"


def draw(url, c, y):
    if not (raw := cached(url)):
        return []
    tag = BeautifulSoup(raw, "html.parser").select_one("#vue-draw")
    if not tag:
        return []
    d = json.loads(tag["q-data"])
    if (d.get("selectedCompetitionId"), d.get("selectedSeasonId")) != (c, y):
        return []
    return [
        g
        for g in d.get("fixtures", [])
        if g.get("matchState") == "FullTime"
        and (g.get("matchCentreUrl") or "").startswith("/draw/")
    ]


def detail():
    for c, y, url in rl():
        for g in draw(url, c, y):
            yield c, y, g, "https://www.nrl.com" + g["matchCentreUrl"]


def cricket():
    for y in YEARS:
        yield f"https://cricsheet.org/downloads/{y}_json.zip"


def nba():
    d = pd.read_csv(DATA / "espn_schedules.csv.gz", low_memory=False).query(
        "league=='nba'"
    )
    t = pd.to_datetime(d.start, utc=True, format="mixed").dt.tz_convert(
        "America/New_York"
    )
    for day in sorted(set(t[t.dt.year.isin([2019, 2020, 2021])].dt.date)):
        for hour in ["01PM", "08PM"]:
            yield f"https://ak-static.cms.nba.com/referee/injury/Injury-Report_{day}_{hour}.pdf"


if __name__ == "__main__":
    import sys

    tasks = {
        "rl": lambda: [u for _, _, u in rl()],
        "detail": lambda: [u for *_, u in detail()],
        "taf": lambda: [u for _, _, u in taf()],
        "nba": nba,
        "cricket": cricket,
        "baseball": lambda: [u for _, _, u in baseball()],
    }
    for key in sys.argv[1:]:
        urls = list(tasks[key]())
        print(key, len(urls), flush=True)
        download(urls)
