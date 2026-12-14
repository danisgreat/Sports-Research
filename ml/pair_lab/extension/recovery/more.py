import pandas as pd

from . import DATA, download


def bulletins():
    s = pd.read_csv(DATA / "espn_schedules.csv.gz", low_memory=False).query(
        "league=='nba'"
    )
    t = pd.to_datetime(s.start, utc=True, format="mixed").dt.tz_convert(
        "America/New_York"
    )
    urls = set()
    for d in t.dropna():
        if 2019 <= d.year <= 2021:
            hour = d.hour + d.minute / 60
            slot = (
                "01PM"
                if hour < 17.75
                else "05PM"
                if d.year == 2019 and d.month < 10
                else None
            )
            if slot:
                urls.add(
                    f"https://ak-static.cms.nba.com/referee/injury/Injury-Report_{d.date()}_{slot}.pdf"
                )
    return sorted(urls)


def chart(g, name):
    return f"https://raw.githubusercontent.com/JeffSackmann/tennis_MatchChartingProject/master/charting-{g}-{name}.csv"


if __name__ == "__main__":
    urls = bulletins()
    print(len(urls))
    download(
        [
            *urls,
            *[chart(g, "points-" + d) for g in "mw" for d in ("2010s", "2020s")],
            "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv",
        ]
    )
