"""Retry missing weather pairs in smaller station groups with the same forecast clocks."""

import pandas as pd

from . import cached, download, save
from .register import read
from .weather import games, parse, requests


def main():
    t = games()
    d = read("nfl_station_checks")
    for col in ("start", "runtime", "ftime"):
        d[col] = pd.to_datetime(d[col], utc=True)
    idx = ["game_id", "model"]
    expected = t.merge(pd.DataFrame({"model": ["GFS", "NAM"]}), how="cross")
    missing = expected.merge(d[idx], how="left", on=idx, indicator=True).query(
        "_merge=='left_only'"
    )
    jobs = []
    for (_, model), group in missing.groupby(["runtime", "model"]):
        names = sorted(group.station.unique())
        for i in range(0, len(names), 3):
            jobs.extend(
                q
                for q in requests(group[group.station.isin(names[i : i + 3])])
                if q[1] == model and not cached(q[-1])
            )
    print("missing, retry", len(missing), len(jobs), flush=True)
    download([v[-1] for v in jobs])
    records = []
    for v in jobs:
        if raw := cached(v[-1]):
            records.extend(parse(v, raw))
    if records:
        add = t.merge(
            pd.DataFrame(records).drop_duplicates(), on=["station", "runtime", "ftime"]
        )
        d = pd.concat([d, add], ignore_index=True)
    if d.duplicated(idx).any():
        raise ValueError("duplicate game forecast")
    active = expected.merge(
        d[[*idx, "tmp", "wsp", "forecast_url", "runtime", "ftime", "station"]],
        on=[*idx, "runtime", "ftime", "station"],
        how="left",
        validate="1:1",
    )
    if len(active) != len(d) and len(active.forecast_url.dropna()) != len(d):
        raise ValueError("unmatched run")
    active["error_f"] = (active.tmp - active.temp).abs()
    active["wind_error_mph"] = (active.wsp * 1.15077945 - active.wind).abs()
    active["year"] = active.gameday.str[:4]
    save("active_nfl_forecasts", active, True)
    stat = (
        active.groupby(["year", "station", "model"])
        .agg(
            eligible=("game_id", "size"),
            forecasts=("tmp", "count"),
            compared=("error_f", "count"),
            mae_f=("error_f", "mean"),
            wind_mae_mph=("wind_error_mph", "mean"),
        )
        .reset_index()
    )
    save("active_weather", stat)
    print(
        active.groupby("model").error_f.agg(["mean", "size", "count"]),
        active.tmp.count(),
    )


if __name__ == "__main__":
    main()
