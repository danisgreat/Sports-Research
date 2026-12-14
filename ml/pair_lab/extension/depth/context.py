"""Supplemental sources, without updating earlier audit or evidence timestamps."""

import numpy as np
import pandas as pd

from . import REPORT, save
from .align import read


def wind(taf, grid):
    d = taf.merge(
        grid[
            [
                "game_id",
                "station",
                "cycle",
                "valid",
                "hrrr_mph",
                "UGRD_url",
                "VGRD_url",
                "km",
            ]
        ],
        on=["game_id", "station"],
        how="left",
        validate="m:1",
    )
    if not (d.taf_mph.notna() ^ d.hrrr_mph.notna()).all():
        raise ValueError("missing wind or ambiguous origin")
    d["comparison"] = np.where(d.taf_mph.notna(), "IEM TAF", "Utah HRRR")
    d["comparison_mph"] = d.taf_mph.fillna(d.hrrr_mph)
    d["comparison_time"] = d.issued.fillna(d.cycle)
    d["comparison_valid"] = d.effective.fillna(d.valid)
    d["comparison_error"] = (d.reported_wind_mph - d.comparison_mph).abs()
    return d


def corrections():
    d = pd.read_csv(REPORT / "samples.csv")
    r = d[d.conflict.notna()]
    assert (
        len(r) == 1
        and r.date.iloc[0] == "2020-09-12"
        and r.score_a.iloc[0] == 38
        and r.score_b.iloc[0] == 22
    )
    d.loc[r.index, "periods"] = "7:10 10:0 13:0 8:12"
    d.loc[r.index, "additional"] = (
        "https://it.wikipedia.org/wiki/Superserien_2020#4ª_giornata"
    )
    d.loc[r.index, "result_check"] = (
        "https://www.americanfootballinternational.com/stockholm-mean-machines-halt-late-surge-power-past-orebro-black-knights-in-sweden/"
    )
    d.loc[r.index, "conflict"] = "original Q3 130:0, corrected from alternate splits"
    d.loc[(d.league == "Tokyo Big6") & (d.date == "2020-11-08"), "additional"] = (
        "https://baseballjapan.org/system/prog/news.php?i=2109&l=e"
    )
    d.loc[
        (d.league == "Sweden Superserien") & (d.date == "2020-10-24"), "additional"
    ] = "https://amerikanskfotboll.swe3.se/wp-content/uploads/sites/4/2025/07/Matchprogram-SM-finaler-2025.pdf#page=12"
    for row in d[d.periods.notna()].itertuples():
        periods = [tuple(map(int, v.split(":"))) for v in row.periods.split()]
        assert [sum(group) for group in zip(*periods)] == [row.score_a, row.score_b]
    save("reviewed_samples", d)
    scores = read("mlb").query("not line_ok").copy()
    assert set(zip(scores.game, scores.hruns, scores.vruns)) == {
        (632172, 2, 2),
        (632099, 5, 3),
    }
    scores["reference"] = scores.game.map(
        {
            632172: "https://www.mlb.com/amp/news/aaron-judge-hits-home-run-after-inning-ends.html",
            632099: "https://www.cubsinsider.com/2020/07/20/chicago-cubs-score-and-recap-7-20-20-white-sox-5-cubs-3-darvish-pitches-well-after-very-rough-start/",
        }
    )
    save(
        "spring_totals",
        scores[
            [
                "game",
                "day",
                "home",
                "hruns",
                "away",
                "vruns",
                "line_ok",
                "reference",
                "source",
            ]
        ],
    )


def venues():
    j = read("linked_final")
    m = read("games_checked")
    parks = [
        "gid",
        "site",
        "temp",
        "windspeed",
        "fieldcond",
        "precip",
        "sky",
        "timeofgame",
        "daynight",
    ]
    d = j.merge(m[parks], on="gid", validate="1:1")
    d["runs"] = d.H + d.V
    d["wind_mph"] = pd.to_numeric(d.wind.str.extract(r"^(\d+) mph")[0])
    for col in ["temp", "temperature"]:
        d[col] = d[col].where(d[col].between(-40, 130) & d[col].ne(0))
    d["temp_delta"] = (d.temp - d.temperature).abs()
    d["wind_delta"] = (d.windspeed - d.wind_mph).abs()
    d["field_known"] = ~d.fieldcond.fillna("unknown").eq("unknown")
    d["rain_known"] = ~d.precip.fillna("unknown").eq("unknown")
    d["home_win"] = d.H.gt(d.V)
    save("park_checks", d, True)
    save(
        "park_year",
        d.groupby(["season", "phase", "site", "park", "venue"], dropna=False)
        .agg(
            games=("game", "size"),
            runs_per_game=("runs", "mean"),
            home_wins=("home_win", "sum"),
            attendance_median=("attendance", "median"),
            temperature_f=("temperature", "mean"),
            wind_mph=("wind_mph", "mean"),
            temperature_overlap=("temp_delta", "count"),
            temperature_mae=("temp_delta", "mean"),
            wind_overlap=("wind_delta", "count"),
            wind_mae=("wind_delta", "mean"),
            field_known=("field_known", "sum"),
            precip_known=("rain_known", "sum"),
            duration_min=("timeofgame", "mean"),
            reports=("reports", "sum"),
        )
        .reset_index(),
    )
    print(d[["temp_delta", "wind_delta", "field_known", "rain_known"]].mean())


def main():
    d = wind(read("airport"), read("hrrr"))
    save("wind_complete", d, True)
    save(
        "wind_group",
        d.groupby(["model", "comparison"])
        .agg(
            games=("game_id", "size"),
            with_observation=("comparison_error", "count"),
            comparator_mae_mph=("comparison_error", "mean"),
            model_mae_mph=("model_error", "mean"),
        )
        .reset_index(),
    )
    corrections()
    venues()
    readings = read("rechecked")
    save("availability_checks", readings)
    i = read("intervals")
    save(
        "interval_coverage",
        i.groupby("bucket")
        .agg(
            rows=("pid", "size"),
            original=("before", "mean"),
            adjusted=("after", "mean"),
            width=("width", "mean"),
        )
        .reset_index(),
    )
    from ..qualification import monitor, trial

    save("prospective", pd.DataFrame(monitor(trial.STORE)))


if __name__ == "__main__":
    main()
