import io

import pandas as pd

from ..weather import parse
from . import cached, download, save

URL = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"
STATIONS = {
    "CHI": "KORD",
    "DEN": "KDEN",
    "NYG": "KLGA",
    "NYJ": "KLGA",
    "SEA": "KSEA",
    "PHI": "KPHL",
    "PIT": "KPIT",
    "CLE": "KCLE",
    "GB": "KGRB",
    "BUF": "KBUF",
    "CIN": "KCVG",
    "BAL": "KBWI",
    "MIA": "KMIA",
    "JAX": "KJAX",
    "SF": "KSJC",
    "TEN": "KBNA",
    "CAR": "KCLT",
    "TB": "KTPA",
    "KC": "KMCI",
    "WAS": "KDCA",
}


def games():
    data = pd.read_csv(io.BytesIO(cached(URL)), low_memory=False)
    games = data[
        data.gameday.between("2015", "2022")
        & data.home_score.notna()
        & data.away_score.notna()
    ].copy()
    games["source"] = URL
    fields = [
        "game_id",
        "gameday",
        "gametime",
        "game_type",
        "home_team",
        "away_team",
        "home_score",
        "away_score",
        "location",
        "roof",
        "surface",
        "temp",
        "wind",
        "home_coach",
        "away_coach",
        "referee",
        "stadium_id",
        "stadium",
        "source",
    ]
    games = games[fields].copy()
    save("nfl_staff_weather", games, True)
    g = games[
        games.roof.eq("outdoors")
        & games.location.eq("Home")
        & games.home_team.isin(STATIONS)
    ].copy()
    g["start"] = (
        pd.to_datetime(g.gameday + " " + g.gametime)
        .dt.tz_localize("America/New_York")
        .dt.tz_convert("UTC")
    )
    g["station"] = g.home_team.map(STATIONS)
    g["runtime"] = (g.start - pd.Timedelta(hours=8)).dt.floor("48h")
    g["ftime"] = g.start.dt.round("3h")
    return g


def requests(g):
    for d, b in g.groupby("runtime"):
        stations = "&".join("station=" + s for s in sorted(b.station.unique()))
        for model in ["GFS", "NAM"]:
            yield (
                d,
                model,
                f"https://mesonet.agron.iastate.edu/api/1/mos.txt?{stations}&model={model}&runtime={d:%Y-%m-%d}T00:00Z",
            )


def main():
    g = games()
    req = list(requests(g))[::-1]
    print(len(g), len(req), flush=True)
    download([q[-1] for q in req])
    rows = []
    for q in req:
        b = cached(q[-1])
        if b:
            try:
                rows.extend(parse(q, b))
            except ValueError:
                continue
    w = g.merge(
        pd.DataFrame(rows).drop_duplicates(), on=["runtime", "station", "ftime"]
    )
    if (
        w.duplicated(["game_id", "model"]).any()
        or ((w.start - w.runtime) < pd.Timedelta(hours=8)).any()
        or ((w.start - w.ftime).abs() > pd.Timedelta(minutes=90)).any()
    ):
        raise ValueError("weather alignment")
    w["error_f"] = (w.tmp - w.temp).abs()
    w["year"] = w.gameday.str[:4]
    save("nfl_forecasts", w, True)
    save(
        "nfl_weather",
        w.groupby(["year", "station", "model"])
        .agg(
            games=("game_id", "size"),
            comparisons=("error_f", "count"),
            mae_f=("error_f", "mean"),
        )
        .reset_index(),
    )
    print(w.groupby("model").error_f.agg(["mean", "size", "count"]))


if __name__ == "__main__":
    main()
