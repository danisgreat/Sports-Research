"""Audit source-defined preseason, midseason and postseason scores by calendar year."""

from __future__ import annotations

import json
from urllib.parse import urlencode

import pandas as pd

from .backfill_2021 import Capture, write_table
from .history_context_2015_2021 import HOME, nfl, text_frame
from .top20_2021 import AUDIT

TABLES = HOME / "tables"
OUTPUT = HOME / "annual_2015_2021"
YEARS = range(2015, 2022)
NBA_ALL_STAR = "https://www.nba.com/news/history-nba-all-star-game"
NBA_PLAY_IN = "https://www.nba.com/news/play-in-tournament-history"
NBA_CUP = "https://www.nba.com/news/2023-in-season-tournament-debut-official-release"
MLB_ALL_STAR_CANCELLATION = "https://www.mlb.com/press-release/mlb-cancels-2020-all-star-game-dodgers-to-host-in-2022"
MLB_TYPES = {
    "R": ("regular_season", "Regular season"),
    "S": ("preseason", "Spring training"),
    "E": ("exhibition", "Exhibition"),
    "A": ("all_star", "All-Star Game"),
    "F": ("postseason", "Wild Card"),
    "D": ("postseason", "Division Series"),
    "L": ("postseason", "League Championship Series"),
    "W": ("postseason", "World Series"),
}
RETROSHEET_TYPES = dict(
    zip(
        (
            "regular",
            "playoff",
            "allstar",
            "wildcard",
            "divisionseries",
            "lcs",
            "worldseries",
        ),
        ("R", "R", "A", "F", "D", "L", "W"),
        strict=True,
    )
)


def sides(frame, *, id_col, side_col, team_col, score_col, first, second):
    index = frame.set_index([id_col, side_col])
    if not index.index.is_unique:
        raise ValueError(f"Duplicate source score side in {id_col}")
    a, b = (index.xs(side, level=side_col) for side in (first, second))
    if not a.index.symmetric_difference(b.index).empty:
        raise ValueError(f"Unpaired source scores in {id_col}")
    return (
        a.drop(columns=[team_col, score_col])
        .assign(
            game_id=a.index,
            team_a=a[team_col],
            score_a=a[score_col],
            team_b=b[team_col],
            score_b=b[score_col],
        )
        .reset_index(drop=True)
    )


def nba_games():
    boxes = text_frame(
        TABLES / "NBA_TEAM_BOXES.csv.gz",
        usecols=[
            "game_id",
            "date",
            "stage",
            "SEASON_YEAR",
            "TEAM_NAME",
            "MATCHUP",
            "PTS",
            "source_url",
        ],
    )
    boxes["side"] = boxes.MATCHUP.str.contains(" vs. ", regex=False).map(
        {True: "home", False: "away"}
    )
    games = sides(
        boxes,
        id_col="game_id",
        side_col="side",
        team_col="TEAM_NAME",
        score_col="PTS",
        first="home",
        second="away",
    )
    games = games.rename(
        columns={"SEASON_YEAR": "season", "stage": "phase_detail"}
    ).assign(
        phase=lambda x: x.phase_detail.map(
            {"regular": "regular_season", "playoffs": "postseason"}
        ),
        competition="NBA",
        publisher="NBA historical box archive",
        score_basis="Final points including overtime",
    )
    # Single-game results verified against the league archive and an external historical results source.
    all_star = [
        ("2015-02-15", "West", 163, "East", 158),
        ("2016-02-14", "West", 196, "East", 173),
        ("2017-02-19", "West", 192, "East", 182),
        ("2018-02-18", "Team LeBron", 148, "Team Stephen", 145),
        ("2019-02-17", "Team LeBron", 178, "Team Giannis", 164),
        ("2020-02-16", "Team LeBron", 157, "Team Giannis", 155),
        ("2021-03-07", "Team LeBron", 170, "Team Durant", 150),
    ]
    play_in = [
        ("2020-08-15", "Portland Trail Blazers", 126, "Memphis Grizzlies", 122),
        ("2021-05-18", "Indiana Pacers", 144, "Charlotte Hornets", 117),
        ("2021-05-18", "Boston Celtics", 118, "Washington Wizards", 100),
        ("2021-05-19", "Memphis Grizzlies", 100, "San Antonio Spurs", 96),
        ("2021-05-19", "Los Angeles Lakers", 103, "Golden State Warriors", 100),
        ("2021-05-20", "Washington Wizards", 142, "Indiana Pacers", 115),
        ("2021-05-21", "Memphis Grizzlies", 117, "Golden State Warriors", 112),
    ]
    extras = []
    for phase, source, independent, rows in (
        (
            "all_star",
            NBA_ALL_STAR,
            "https://www.landofbasketball.com/allstargames/year_by_year_results.htm",
            all_star,
        ),
        (
            "play_in",
            NBA_PLAY_IN,
            "https://www.si.com/nba/full-history-results-of-nba-play-in-tournament",
            play_in,
        ),
    ):
        for date, a, score_a, b, score_b in rows:
            year = int(date[:4])
            extras.append(
                {
                    "date": date,
                    "game_id": f"NBA:{phase}:{date}:{a}",
                    "season": f"{year - 1}-{year % 100:02d}",
                    "team_a": a,
                    "score_a": score_a,
                    "team_b": b,
                    "score_b": score_b,
                    "source_url": source,
                    "independent_source_url": independent,
                    "competition": "NBA",
                    "publisher": "NBA",
                    "phase": phase,
                    "phase_detail": phase,
                    "score_basis": "Final points including overtime",
                }
            )
    return pd.concat([games, pd.DataFrame(extras)], ignore_index=True)


def nhl_games():
    frame = text_frame(
        TABLES / "NHL_TEAM_STATS.csv.gz",
        usecols=[
            "date",
            "season",
            "gameId",
            "playerTeam",
            "opposingTeam",
            "home_or_away",
            "situation",
            "playoffGame",
            "goalsFor",
            "goalsAgainst",
            "source_url",
        ],
    )
    home = frame.loc[frame.home_or_away.eq("HOME") & frame.situation.eq("all")]
    return home.rename(
        columns={
            "gameId": "game_id",
            "playerTeam": "team_a",
            "opposingTeam": "team_b",
            "goalsFor": "score_a",
            "goalsAgainst": "score_b",
        }
    ).assign(
        phase=lambda x: x.playoffGame.map({"0": "regular_season", "1": "postseason"}),
        phase_detail=lambda x: x.playoffGame.map(
            {"0": "Regular", "1": "MoneyPuck playoff flag"}
        ),
        competition="NHL",
        publisher="MoneyPuck",
        score_basis="Goals excluding deciding shootout tally",
    )


def nfl_games():
    return nfl(True).assign(
        phase=lambda x: x.game_type.map(
            {
                "REG": "regular_season",
                "WC": "postseason",
                "DIV": "postseason",
                "CON": "postseason",
                "SB": "postseason",
            }
        ),
        phase_detail=lambda x: x.game_type,
        publisher="nflverse",
        score_basis="Final points including overtime",
    )


def mlb_games():
    cache = Capture(HOME / "yearly_sources" / "mlb_independent", True)
    records = []
    for year in YEARS:
        url = "https://statsapi.mlb.com/api/v1/schedule?" + urlencode(
            {
                "sportId": 1,
                "startDate": f"{year}-01-01",
                "endDate": f"{year}-12-31",
            }
        )
        body = cache.get(url, "MLB historical schedule")
        if not body:
            continue
        for day in json.loads(body)["dates"]:
            for game in day["games"]:
                phase = MLB_TYPES.get(game["gameType"])
                if not phase or game["status"]["abstractGameState"] != "Final":
                    continue
                a, b = (game["teams"][side] for side in ("home", "away"))
                if "score" in a and "score" in b:
                    records.append(
                        {
                            "game_id": str(game["gamePk"]),
                            "date": game["officialDate"],
                            "season": game["season"],
                            "team_a": str(a["team"]["id"]),
                            "score_a": a["score"],
                            "team_b": str(b["team"]["id"]),
                            "score_b": b["score"],
                            "phase": phase[0],
                            "phase_detail": phase[1],
                            "source_url": url,
                        }
                    )
    schedule = (
        pd.DataFrame(records)
        .drop_duplicates("game_id")
        .assign(publisher="MLB official schedule")
    )
    held = text_frame(
        TABLES / "MLB_TEAMSTATS.csv",
        usecols=[
            "gid",
            "date",
            "gametype",
            "vishome",
            "team",
            "b_r",
            "source_url",
        ],
    )
    held = held.loc[held.gametype.isin(RETROSHEET_TYPES)]
    archive = sides(
        held,
        id_col="gid",
        side_col="vishome",
        team_col="team",
        score_col="b_r",
        first="h",
        second="v",
    )
    archive["date"] = pd.to_datetime(archive.date, format="mixed").dt.strftime(
        "%Y-%m-%d"
    )
    codes = archive.gametype.map(RETROSHEET_TYPES)
    archive = archive.assign(
        phase=codes.map({k: v[0] for k, v in MLB_TYPES.items()}),
        phase_detail=codes.map({k: v[1] for k, v in MLB_TYPES.items()}),
        publisher="Retrosheet",
        season=archive.date.str[:4],
    )
    return pd.concat([schedule, archive], ignore_index=True).assign(
        competition="MLB", score_basis="Final runs"
    )


def phase_summary(fixtures):
    fixtures["year"] = fixtures.date.str[:4]
    fixtures[["score_a", "score_b"]] = fixtures[["score_a", "score_b"]].apply(
        pd.to_numeric, errors="raise"
    )
    fixtures["total_score"] = fixtures.score_a + fixtures.score_b
    fixtures["absolute_margin"] = (fixtures.score_a - fixtures.score_b).abs()
    fields = [
        "competition",
        "year",
        "season",
        "phase",
        "phase_detail",
        "publisher",
        "game_id",
        "date",
        "team_a",
        "team_b",
        "score_a",
        "score_b",
        "score_basis",
        "source_url",
        "independent_source_url",
    ]
    write_table(
        OUTPUT,
        "PHASE_FIXTURE_SCORES_2015_2021",
        fixtures[fields].sort_values(["competition", "date", "game_id"]),
    )
    keys = ["competition", "year", "phase", "phase_detail", "publisher", "score_basis"]
    yearly = (
        fixtures.groupby(keys)
        .agg(
            games=("game_id", "nunique"),
            total_score=("total_score", "sum"),
            mean_total_score=("total_score", "mean"),
            mean_absolute_margin=("absolute_margin", "mean"),
            source_urls=("source_url", lambda items: " | ".join(sorted(set(items)))),
        )
        .reset_index()
    )
    write_table(OUTPUT, "PHASE_TRENDS_BY_CALENDAR_YEAR", yearly.round(5))
    mlb = yearly.loc[yearly.competition.eq("MLB")].copy()
    groups = mlb.groupby(["year", "phase_detail"])
    has_pair = groups.publisher.transform("nunique").eq(2)
    agrees = groups.games.transform("nunique").eq(1) & groups.total_score.transform(
        "nunique"
    ).eq(1)
    mlb["comparison"] = "ONE_PUBLISHER"
    mlb.loc[has_pair, "comparison"] = "SOURCE_TOTALS_DIFFER"
    mlb.loc[has_pair & agrees, "comparison"] = (
        "TWO_PUBLISHERS_AGREE_ON_GAME_AND_RUN_TOTALS"
    )
    write_table(OUTPUT, "MLB_PHASE_TOTALS_TWO_SOURCES", mlb)


def gap_register(fixtures):
    scope = text_frame(AUDIT / "top20_scope_2015_2021.csv")
    observed = fixtures.groupby(
        ["competition", "year", "phase", "publisher"]
    ).game_id.nunique()
    coverage = observed.groupby(level=[0, 1, 2]).max().to_dict()
    phases = [
        "preseason",
        "exhibition",
        "regular_season",
        "all_star",
        "in_season_cup",
        "play_in",
        "postseason",
    ]
    checked = {"NBA", "MLB", "NHL", "NFL"}
    records = []
    for row in scope.itertuples(index=False):
        out = {
            "sport": row.sport,
            "rank": row.rank,
            "competition_group": row.original_group,
            "year": row.year,
        }
        out["phase_audit_status"] = (
            "CHECKED_SELECTED_SOURCES"
            if row.original_group in checked
            else "STAGE_CENSUS_OPEN"
        )
        for phase in phases:
            out[f"{phase}_matches_max_one_publisher"] = coverage.get(
                (row.original_group, row.year, phase), ""
            )
        if row.original_group == "NBA":
            out["edition_note"] = f"NBA Cup first held in 2023; {NBA_CUP}"
            if int(row.year) < 2020:
                out["edition_note"] += (
                    f" | NBA Play-In first held in 2020; {NBA_PLAY_IN}"
                )
        if row.original_group == "MLB" and row.year == "2020":
            out["edition_note"] = (
                f"MLB All-Star Game cancelled in 2020; {MLB_ALL_STAR_CANCELLATION}"
            )
        records.append(out)
    write_table(AUDIT, "annual_phase_coverage_2015_2021", pd.DataFrame(records))


def main():
    fixtures = pd.concat(
        [nba_games(), nhl_games(), nfl_games(), mlb_games()], ignore_index=True
    )
    if (
        fixtures.phase.isna().any()
        or fixtures.duplicated(["competition", "publisher", "game_id"]).any()
    ):
        raise ValueError("Unexpected phase or duplicate source fixture")
    phase_summary(fixtures)
    gap_register(fixtures)
    print(fixtures.groupby(["competition", "publisher", "phase"]).size().to_string())


if __name__ == "__main__":
    main()
