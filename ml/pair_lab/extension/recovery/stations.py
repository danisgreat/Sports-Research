"""Split the rejected station groups. Verify timestamps, models and ground observations."""

import pandas as pd

from . import cached, download, save
from .register import read
from .weather import games, parse, requests


def batches(g):
    for d, b in g.groupby("runtime"):
        names = sorted(b.station.unique())
        if len(names) <= 6:
            continue
        for j in range(0, len(names), 6):
            yield from requests(b[b.station.isin(names[j : j + 6])])


def main():
    g = games()
    req = list(batches(g))
    print(len(req), flush=True)
    download([q[-1] for q in req], interval=1.0)
    rows = []
    for q in req:
        raw = cached(q[-1])
        if raw:
            rows.extend(parse(q, raw))
    extra = g.merge(
        pd.DataFrame(rows).drop_duplicates(), on=["runtime", "station", "ftime"]
    )
    old = read("nfl_forecasts")
    for key in ["runtime", "ftime", "start"]:
        old[key] = pd.to_datetime(old[key], utc=True)
    w = pd.concat([old, extra], ignore_index=True)
    if (
        w.duplicated(["game_id", "model"]).any()
        or ((w.start - w.runtime) < pd.Timedelta(hours=8)).any()
        or ((w.start - w.ftime).abs() > pd.Timedelta(minutes=90)).any()
    ):
        raise ValueError("weather alignment")
    w["error_f"] = (w.tmp - w.temp).abs()
    w["wind_error_mph"] = (w.wsp * 1.15077945 - w.wind).abs()
    w["year"] = w.gameday.str[:4]
    save("nfl_station_checks", w, True)
    save(
        "nfl_weather_reviewed",
        w.groupby(["year", "station", "model"])
        .agg(
            games=("game_id", "size"),
            comparisons=("error_f", "count"),
            mae_f=("error_f", "mean"),
            wind_mae_mph=("wind_error_mph", "mean"),
        )
        .reset_index(),
    )
    print(w.groupby("model").error_f.agg(["mean", "size", "count"]))


if __name__ == "__main__":
    main()
