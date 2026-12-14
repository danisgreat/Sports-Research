"""Source-specific sport definitions and calendar dates, including cross-division guests."""

import io

import pandas as pd

from . import batch, save

URL = "https://raw.githubusercontent.com/sportsdataverse/"


def clean_schedule(d):
    d = d.copy()
    # The provider also uses phase 2 for showcase events. Keep the raw code
    # alongside the derived phase so these games remain available for study.
    d["provider_phase"] = d.phase
    d["phase"] = d.phase.astype(str)
    nba = d.league.eq("nba")
    d.loc[nba & d.a.str.contains("All-Stars|^Team "), "phase"] = "all_star"
    d.loc[nba & d.a.eq("USA") & d.b.eq("World"), "phase"] = "rising_stars"
    forfeit = d.league.eq("mbb") & d.game_id.eq(400992789)
    d.loc[forfeit, "phase"] = "forfeit"
    zero = d.sport.eq("Basketball") & d.score_a.eq(0) & d.score_b.eq(0)
    d["eligible_scoring"] = ~(
        zero | forfeit | d.phase.isin(["all_star", "rising_stars"])
    )
    return d[~zero].copy(), d[zero].assign(reason="unverified_zero_zero")


def parse(q, raw):
    s, _year, url = q
    d = pd.read_parquet(io.BytesIO(raw))
    if s == "cfb":
        d = d.loc[d.completed.eq(True)].copy()
        d["date"] = (
            pd.to_datetime(d.start_date, utc=True)
            .dt.tz_convert("America/New_York")
            .dt.strftime("%Y-%m-%d")
        )
        d["rank"] = d.home_division.map(
            {"fbs": 2, "fcs": 4, "ii": 11, "iii": 12, "naia": 13}
        )
        d["sport"] = "American football"
        d["league"] = d.home_division
        d = d.rename(
            columns={
                "home_points": "score_a",
                "away_points": "score_b",
                "home_team": "a",
                "away_team": "b",
                "start_date": "start",
            }
        )
    else:
        d = d[
            d.status_type_completed.eq(True)
            & d.status_type_name.str.startswith("STATUS_FINAL")
        ].copy()
        d["rank"] = {"nba": 1, "mbb": 7, "wnba": 5, "wbb": 18}[s]
        d["sport"] = "Basketball"
        d["league"] = s
        d = d.rename(
            columns={
                "date": "start",
                "game_date": "date",
                "home_score": "score_a",
                "away_score": "score_b",
                "home_display_name": "a",
                "away_display_name": "b",
                "venue_full_name": "venue",
            }
        )
        d["date"] = (
            pd.to_datetime(d.date)
            .dt.strftime("%Y-%m-%d")
            .fillna(
                pd.to_datetime(d.start, utc=True, format="mixed")
                .dt.tz_convert("America/New_York")
                .dt.strftime("%Y-%m-%d")
            )
        )
    d["year"] = pd.to_datetime(d.date).dt.year
    d = (
        d[d.year.between(2015, 2021)]
        .dropna(subset=["rank", "score_a", "score_b", "game_id", "a", "b"])
        .copy()
    )
    d["rank"] = d["rank"].astype(int)
    d["source"] = url
    d["phase"] = d.season_type
    return d[
        [
            "sport",
            "rank",
            "league",
            "year",
            "date",
            "season",
            "phase",
            "game_id",
            "start",
            "a",
            "b",
            "score_a",
            "score_b",
            "venue",
            "neutral_site",
            "source",
        ]
    ].to_dict("records")


def main():
    req = [
        (
            s,
            None,
            URL
            + ("wehoop-data" if s.startswith("w") else "hoopR-data")
            + "/main/"
            + s
            + "_schedule_master.parquet",
        )
        for s in ("wbb", "mbb", "wnba", "nba")
    ]
    req += [
        (
            "cfb",
            year,
            URL + f"cfbfastR-data/main/schedules/parquet/schedules_{year}.parquet",
        )
        for year in range(2014, 2022)
    ]
    d, log = batch("college", req, parse)
    d = d.drop_duplicates(
        ["sport", "league", "game_id", "date", "a", "b", "score_a", "score_b"]
    ).drop_duplicates(["sport", "league", "game_id"], keep=False)
    d, pending = clean_schedule(d)
    save("schedule_exceptions", pending, True)
    print(d.groupby(["sport", "league"]).size())
    save("espn_schedules", d, True)
    save("espn_sources", log)


if __name__ == "__main__":
    main()
