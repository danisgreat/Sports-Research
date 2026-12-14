"""Manually checked NFL gamebook weather observations, joined by game identity."""

import pandas as pd

from . import save
from .register import read

CHECKS = [
    (
        "2019_03_BAL_KC",
        "2019-09-22",
        71,
        3,
        "https://static.www.nfl.com/image/upload/v1677629172/gamecenter/10012019-0922-04fb-bf36-b81cb1fd3518.pdf#page=1",
    ),
    (
        "2019_17_IND_JAX",
        "2019-12-29",
        74,
        6,
        "https://static.www.nfl.com/gamecenter/10012019-1229-07f0-fa41-b116a1fe561b.pdf#page=1",
    ),
    (
        "2019_19_HOU_KC",
        "2020-01-12",
        29,
        12,
        "https://static.www.nfl.com/gamecenter/10012020-0112-006a-8a5b-7b7fbc8ee635.pdf#page=1",
    ),
    (
        "2019_20_TEN_KC",
        "2020-01-19",
        17,
        10,
        "https://static.www.nfl.com/gamecenter/10012020-0119-0040-dd1f-94f7b421fbe8.pdf#page=1",
    ),
    (
        "2016_13_NYG_PIT",
        "2016-12-04",
        43,
        71,
        "https://www.huddle.org/wp-content/uploads/2016/12/gb_2016_13_pit.pdf#page=1",
    ),
    (
        "2016_07_BAL_NYJ",
        "2016-10-23",
        58,
        36,
        "https://static.www.nfl.com/image/upload/v1677630391/gamecenter/10012016-1023-06f3-b321-8d74f1f0de23.pdf#page=1",
    ),
    (
        "2020_08_LV_CLE",
        "2020-11-01",
        49,
        35,
        "https://static.clubs.nfl.com/image/upload/browns/yhugdugyc5jlp0jxdpzr.pdf#page=1",
    ),
]


def main():
    checks = pd.DataFrame(
        CHECKS,
        columns=["game_id", "gameday", "reported_temp", "reported_wind", "gamebook"],
    )
    w = read("active_nfl_forecasts").merge(
        checks, on=["game_id", "gameday"], how="left", validate="m:1"
    )
    if len(w[w.gamebook.notna()]) != 2 * len(checks):
        raise ValueError("gamebook ID")
    w["temperature_f"] = w.temp.fillna(w.reported_temp)
    w["reported_wind_mph"] = w.wind.fillna(w.reported_wind)
    w["wind_flag"] = w.game_id.eq("2016_13_NYG_PIT")
    w["error_f"] = (w.tmp - w.temperature_f).abs()
    w["wind_error_mph"] = (
        (w.wsp * 1.15077945 - w.reported_wind_mph).abs().where(~w.wind_flag)
    )
    if w.error_f.isna().any() or not w.groupby("game_id").model.nunique().eq(2).all():
        raise ValueError("incomplete forecast comparison")
    save("gamebook_checks", checks)
    save("weather_final", w, True)
    save(
        "weather_final",
        w.groupby(["year", "station", "model"])
        .agg(
            games=("game_id", "size"),
            compared=("error_f", "count"),
            mae_f=("error_f", "mean"),
            wind_comparisons=("wind_error_mph", "count"),
            wind_mae_mph=("wind_error_mph", "mean"),
        )
        .reset_index(),
    )
    print(w.groupby("model").error_f.agg(["mean", "size", "count"]))


if __name__ == "__main__":
    main()
