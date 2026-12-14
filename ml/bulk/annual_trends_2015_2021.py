"""Build calendar-year trends, leaders and evidence coverage from the historical holdings."""

from __future__ import annotations

import argparse
import io
import json
import zipfile
from urllib.parse import urlencode

import pandas as pd

from .backfill_2021 import Capture, write_table
from .history_context_2015_2021 import HOME, RETRO_BIO, is_known, text_frame
from .top20_2021 import AUDIT

SOURCE = HOME / "yearly_sources"
TABLES = HOME / "tables"
OUTPUT = HOME / "annual_2015_2021"
KEY = ["sport", "competition", "feed", "year"]
YEAR = "date"
NOAA = [
    ("MLB", "DEN02", "USW00003017", "Coors Field", "Denver International Airport"),
    (
        "MLB",
        "SEA03",
        "USW00024233",
        "T-Mobile Park",
        "Seattle-Tacoma International Airport",
    ),
    (
        "MLB",
        "BOS07",
        "USW00014739",
        "Fenway Park",
        "Boston Logan International Airport",
    ),
    ("MLB", "NYC21", "USW00094728", "Yankee Stadium", "New York Central Park"),
    (
        "MLB",
        "CHI11",
        "USW00094846",
        "Wrigley Field",
        "Chicago O’Hare International Airport",
    ),
]
MLB_TEAMS = dict(
    zip(
        (
            108,
            109,
            110,
            111,
            112,
            113,
            114,
            115,
            116,
            117,
            118,
            119,
            120,
            121,
            133,
            134,
            135,
            136,
            137,
            138,
            139,
            140,
            141,
            142,
            143,
            144,
            145,
            146,
            147,
            158,
        ),
        [
            "ANA",
            "ARI",
            "BAL",
            "BOS",
            "CHN",
            "CIN",
            "CLE",
            "COL",
            "DET",
            "HOU",
            "KCA",
            "LAN",
            "WAS",
            "NYN",
            "OAK",
            "PIT",
            "SDN",
            "SEA",
            "SFN",
            "SLN",
            "TBA",
            "TEX",
            "TOR",
            "MIN",
            "PHI",
            "ATL",
            "CHA",
            "MIA",
            "NYA",
            "MIL",
        ],
        strict=True,
    )
)


def save(name, frame, output=OUTPUT):
    if not frame.empty:
        write_table(output, name, frame)


def number(values):
    return pd.to_numeric(values, errors="coerce")


def rat(numerator, denominator):
    return numerator / denominator.where(denominator.gt(0))


def nba_team_scorecards():
    frame = text_frame(TABLES / "NBA_TEAM_BOXES.csv.gz")
    frame = frame.loc[frame.stage.eq("regular")].copy()
    sides = frame.MATCHUP.str.contains(" vs. ", regex=False).map(
        {True: "a", False: "b"}
    )
    role = frame.assign(side=sides).set_index(["game_id", "side"])
    if not role.index.is_unique:
        raise ValueError("NBA team box did not identify two distinct sides")
    a, b = [role.xs(key, level="side") for key in ("a", "b")]
    games = pd.DataFrame(
        {
            "date": a.date,
            "season": a.SEASON_YEAR,
            "game_id": a.index,
            "team_a": a.TEAM_NAME,
            "team_b": b.TEAM_NAME,
            "score_a": a.PTS,
            "score_b": b.PTS,
            "source_url": a.source_url,
            "sport": "Basketball",
            "competition": "NBA",
            "feed": "nba_team_boxes_regular",
            "score_basis": "regular-season final points including overtime",
        }
    ).dropna(subset=["team_b"])
    attempts = frame[["FGM", "FG3M", "FGA", "FG3A", "FTA", "PTS", "TOV"]].apply(number)
    y = frame.date.str[:4]
    sums = attempts.groupby(y).sum(min_count=1)
    trend = (
        pd.DataFrame(
            {
                "team_games": frame.groupby(y).size(),
                "effective_fg_pct": 100 * rat(sums.FGM + 0.5 * sums.FG3M, sums.FGA),
                "true_shooting_pct_044": 100
                * rat(sums.PTS, 2 * (sums.FGA + 0.44 * sums.FTA)),
                "three_point_attempt_share_pct": 100 * rat(sums.FG3A, sums.FGA),
                "turnovers_per_team_game": rat(sums.TOV, frame.groupby(y).size()),
                "source_url": frame.groupby(y).source_url.first(),
            }
        )
        .rename_axis("year")
        .reset_index()
    )
    save("NBA_SHOOTING_AND_TURNOVERS", trend)
    return games


def nhl_team_scorecards():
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
            "xGoalsFor",
            "shotsOnGoalFor",
            "source_url",
        ],
    )
    frame = frame.loc[frame.situation.eq("all") & frame.playoffGame.eq("0")].copy()
    frame["year"] = frame.date.str[:4]
    keys = ["year", "playerTeam"]
    staff = frame.assign(
        goals_for=number(frame.goalsFor),
        goals_against=number(frame.goalsAgainst),
        xg=number(frame.xGoalsFor),
        shots=number(frame.shotsOnGoalFor),
    )
    stats = (
        staff.groupby(keys)
        .agg(
            team_games=("gameId", "nunique"),
            goal_rate=("goals_for", "mean"),
            goals_allowed_rate=("goals_against", "mean"),
            moneypuck_xg_per_team_game=("xg", "mean"),
            shots_on_goal_per_team_game=("shots", "mean"),
            source_url=("source_url", "first"),
        )
        .reset_index()
    )
    save("NHL_REGULAR_SEASON_TEAM_TRENDS", stats)
    home = frame.loc[frame.home_or_away.eq("HOME")]
    return home.rename(
        columns={
            "gameId": "game_id",
            "playerTeam": "team_a",
            "opposingTeam": "team_b",
            "goalsFor": "score_a",
            "goalsAgainst": "score_b",
        }
    ).assign(
        sport="Ice hockey",
        competition="NHL",
        feed="moneypuck_regular",
        score_basis="regular-season hockey goals excluding shootout-deciding tally",
    )


def calendar_fixtures():
    held = text_frame(TABLES / "FIXTURE_CONTEXT.csv")
    held["score_basis"] = (
        "published fixture score; source phases and endpoints can vary"
    )
    for override in (nba_team_scorecards(), nhl_team_scorecards()):
        held = pd.concat([held, override], ignore_index=True).fillna("")
    return held


def trend_tables(fixtures):
    dated = fixtures.loc[fixtures.date.ne("")].copy()
    dated["year"] = dated.date.str[:4]
    a, b = number(dated.score_a), number(dated.score_b)
    scores = a.notna() & b.notna()
    dated["score_records"] = scores
    dated["total"] = (a + b).where(scores)
    dated["margin"] = (a - b).abs().where(scores)
    dated["side_a_score"] = a.where(scores)
    dated["side_b_score"] = b.where(scores)
    for name in ("temperature_f", "wind_mph"):
        dated[name] = number(dated[name])
    dated["venue_known"] = is_known(dated.venue)
    dated["roof_known"] = is_known(dated.roof)
    dated["surface_known"] = is_known(dated.surface)
    dated["turf_condition_known"] = is_known(dated.field_condition)
    dated["precip_known"] = ~dated.precipitation.str.casefold().isin(
        {"", "unknown", "n/a"}
    )
    dated["sky_known"] = is_known(dated.sky)
    yearly = (
        dated.groupby(KEY, sort=True)
        .agg(
            dated_fixtures=("game_id", "size"),
            numeric_score_fixtures=("score_records", "sum"),
            mean_total_score=("total", "mean"),
            median_total_score=("total", "median"),
            mean_absolute_margin=("margin", "mean"),
            mean_side_a_score=("side_a_score", "mean"),
            mean_side_b_score=("side_b_score", "mean"),
            venues_reported=("venue_known", "sum"),
            temperature_observations=("temperature_f", "count"),
            mean_reported_temperature_f=("temperature_f", "mean"),
            wind_observations=("wind_mph", "count"),
            mean_reported_wind_mph=("wind_mph", "mean"),
            surface_observations=("surface_known", "sum"),
            roof_observations=("roof_known", "sum"),
            field_condition_observations=("turf_condition_known", "sum"),
            sky_observations=("sky_known", "sum"),
            precipitation_observations=("precip_known", "sum"),
            score_basis=("score_basis", "first"),
            source_urls=(
                "source_url",
                lambda items: " | ".join(sorted(set(items) - {""})),
            ),
        )
        .reset_index()
    )
    previous = yearly.groupby(KEY[:-1], sort=False)
    consecutive = number(yearly.year).eq(number(previous.year.shift()) + 1)
    yearly["observed_total_score_change_from_previous_year"] = (
        previous.mean_total_score.diff().where(consecutive)
    )
    yearly["observed_absolute_margin_change_from_previous_year"] = (
        previous.mean_absolute_margin.diff().where(consecutive)
    )
    save("COMPETITION_YEAR_TRENDS", yearly.round(5))
    activity = []
    for side, opposite in (("a", "b"), ("b", "a")):
        subset = dated.loc[
            scores,
            KEY
            + [
                "source_url",
                f"team_{side}",
                f"side_{side}_score",
                f"side_{opposite}_score",
            ],
        ]
        renamed = subset.rename(
            columns={
                f"team_{side}": "team",
                f"side_{side}_score": "scored",
                f"side_{opposite}_score": "allowed",
            }
        )
        activity.append(renamed)
    team = pd.concat(activity, ignore_index=True)
    team["wins"] = team.scored.gt(team.allowed)
    team["ties"] = team.scored.eq(team.allowed)
    team["score_difference"] = team.scored - team.allowed
    team_stats = (
        team.groupby(KEY + ["team"], sort=True)
        .agg(
            games=("wins", "size"),
            wins=("wins", "sum"),
            score_ties=("ties", "sum"),
            season_slice_points_scored=("scored", "sum"),
            season_slice_points_allowed=("allowed", "sum"),
            offense_score_per_game=("scored", "mean"),
            defense_score_allowed_per_game=("allowed", "mean"),
            average_score_difference=("score_difference", "mean"),
            source_url=("source_url", "first"),
        )
        .reset_index()
    )
    team_stats["threshold_games"] = (
        (team_stats.groupby(KEY).games.transform("max").clip(lower=10) + 1) // 2
    ).astype(int)
    team_stats["eligible_for_rate_leader"] = team_stats.games.ge(
        team_stats.threshold_games
    )
    save("TEAM_OFFENSE_AND_DEFENSE_BY_YEAR", team_stats.round(5))
    eligible = team_stats.loc[team_stats.eligible_for_rate_leader]
    leaders = []
    for stat, selector in (
        ("offense_score_per_game", "max"),
        ("defense_score_allowed_per_game", "min"),
        ("average_score_difference", "max"),
    ):
        leader = eligible.groupby(KEY)[stat].transform(selector)
        winners = eligible.loc[eligible[stat].eq(leader)].copy()
        leaders.append(
            winners[KEY + ["team", "games", "threshold_games", "source_url"]].assign(
                metric=stat,
                value=winners[stat].round(5),
            )
        )
    save("TEAM_LEADERS_BY_YEAR", pd.concat(leaders, ignore_index=True))
    formats = dated.loc[
        dated.sport.eq("Tennis"), KEY + ["date", "result", "source_url"]
    ].copy()
    if not formats.empty:
        formats["walkover"] = formats.result.eq("W/O")
        formats["retirement"] = formats.result.str.contains("RET|DEF")
        formats["set_slots"] = formats.result.str.count(r"\d+-\d+")
        formats["set_slots"] = formats.set_slots.where(~formats.walkover)
        save(
            "TENNIS_DRAW_OUTCOME_TRENDS",
            formats.groupby(KEY)
            .agg(
                entries=("date", "size"),
                walkovers=("walkover", "sum"),
                retirements_or_defaults=("retirement", "sum"),
                mean_set_slots_played=("set_slots", "mean"),
                source_url=("source_url", "first"),
            )
            .reset_index(),
        )
    return yearly


def source_metric_coverage(trends, tennis):
    scope = text_frame(AUDIT / "top20_scope_2015_2021.csv")
    findings = []
    for row in scope.itertuples(index=False):
        aliases = set(row.matched_labels.split(" | ")) - {""}
        aliases.update(row.alternate_candidate.split(" | "))
        relevant = trends.loc[
            trends.sport.eq(row.sport)
            & trends.year.eq(row.year)
            & trends.competition.isin(aliases)
        ]
        counts = [
            "dated_fixtures",
            "numeric_score_fixtures",
            "temperature_observations",
            "wind_observations",
            "field_condition_observations",
            "surface_observations",
            "roof_observations",
            "venues_reported",
        ]
        maximum = relevant[counts].max().fillna(0).astype(int)
        draws = tennis.loc[
            tennis.competition_group.eq(row.original_group) & tennis.year.eq(row.year)
        ]
        fixture_status = (
            "ROWS_LINKED_CENSUS_OPEN"
            if not relevant.empty or not draws.empty
            else "NO_LINKED_TREND_ROWS"
        )
        findings.append(
            {
                "sport": row.sport,
                "rank": row.rank,
                "competition_group": row.original_group,
                "year": row.year,
                "source_label_and_feed_counts": " | ".join(
                    sorted(set(relevant.competition + ":" + relevant.feed))
                ),
                "edition_evidence": row.edition_evidence,
                "alternate_candidate": row.alternate_candidate,
                "max_dated_fixture_rows_one_feed": maximum["dated_fixtures"],
                "max_score_rows_one_feed": maximum["numeric_score_fixtures"],
                "max_temperature_rows_one_feed": maximum["temperature_observations"],
                "max_wind_rows_one_feed": maximum["wind_observations"],
                "max_field_condition_rows_one_feed": maximum[
                    "field_condition_observations"
                ],
                "max_surface_rows_one_feed": maximum["surface_observations"],
                "max_roof_rows_one_feed": maximum["roof_observations"],
                "max_venue_rows_one_feed": maximum["venues_reported"],
                "tennis_singles_draw_entries": int(draws.draw_entries.sum()),
                "tennis_singles_surface_entries": int(draws.surface_entries.sum()),
                "fixture_status": fixture_status,
                "injury_history_status": "NBA_BOX_REASON_OBSERVATIONS_ONLY"
                if row.original_group == "NBA"
                else "NO_FULL_DATED_INJURY_CENSUS",
            }
        )
    save("annual_scope_coverage_2015_2021", pd.DataFrame(findings), AUDIT)


def player_totals(
    frame, group, player, metric_map, *, game, identity, source="source_url"
):
    fields = list(metric_map)
    data = frame.copy()
    data[fields] = data[fields].apply(number)
    data["player_id"] = data[identity].where(
        data[identity].ne(""), "published_name:" + data[player]
    )
    keys = group + ["player_id", player]
    values = data.groupby(keys)[fields].sum(min_count=1)
    output = values.join(
        data.groupby(keys).agg(
            games_observed=(game, "nunique"), source_url=(source, "first")
        )
    )
    return (
        output.reset_index()
        .rename(columns={player: "player", **metric_map})
        .melt(
            id_vars=group + ["player_id", "player", "games_observed", "source_url"],
            value_vars=list(metric_map.values()),
            var_name="metric",
            value_name="value",
        )
    )


def player_summaries():
    results = []
    nba = text_frame(TABLES / "NBA_PLAYER_BOXES.csv.gz")
    nba["year"] = nba.date.str[:4]
    nba = nba.loc[nba.stage.eq("regular")].copy()
    minutes = nba.minutes.str.extract(r"^(\d+):(\d\d)$")
    nba["minutes_over_zero"] = number(minutes[0]).fillna(0).gt(0) | number(
        minutes[1]
    ).fillna(0).gt(0)
    played = nba.minutes_over_zero
    comments = nba.comment.str.casefold()
    injury = comments.str.contains(
        r"injur|sprain|strain|fracture|contusion|soreness|concussion|tendinit|illness|injur(?:ed|y) list",
        regex=True,
    )
    coach = comments.str.contains(r"coach.{0,3} decision")
    other_reason = nba.comment.ne("")
    conditions = pd.DataFrame(
        {
            "year": nba.year,
            "listed_rows": 1,
            "played_positive_minutes": played,
            "nonappearance_explicit_injury_or_illness": ~played & injury,
            "nonappearance_explicit_coach_decision": ~played & coach & ~injury,
            "nonappearance_other_published_comment": ~played
            & other_reason
            & ~coach
            & ~injury,
            "nonappearance_missing_comment": ~played & ~other_reason,
        }
    )
    save(
        "NBA_BOX_AVAILABILITY_BY_CALENDAR_YEAR",
        conditions.groupby("year", as_index=False).sum(),
    )
    availability = nba.loc[
        (~played) & injury,
        [
            "date",
            "game_id",
            "teamId",
            "teamTricode",
            "personId",
            "personName",
            "comment",
            "source_url",
        ],
    ]
    save("NBA_BOX_INJURY_OR_ILLNESS_NONAPPEARANCES", availability)
    results.append(
        player_totals(
            nba.loc[played].assign(sport="Basketball", competition="NBA"),
            ["sport", "competition", "year"],
            "personName",
            {
                "points": "points",
                "assists": "assists",
                "reboundsTotal": "rebounds",
                "steals": "steals",
                "blocks": "blocks",
                "threePointersMade": "three_pointers_made",
            },
            game="game_id",
            identity="personId",
        )
    )
    c = Capture(HOME / "retrosheet", True)
    body = c.require(RETRO_BIO, "Retrosheet people")
    with (
        zipfile.ZipFile(io.BytesIO(body)) as zipped,
        zipped.open("biofile0.csv") as stream,
    ):
        roster = text_frame(
            stream, usecols=["id", "usename", "lastname"], encoding="latin-1"
        )
    name_map = (
        roster.drop_duplicates("id")
        .set_index("id")
        .apply(lambda r: f"{r.usename} {r.lastname}".strip(), axis=1)
    )
    for label, cols in (
        (
            "BATTING",
            {
                "b_hr": "home_runs",
                "b_h": "hits",
                "b_rbi": "runs_batted_in",
                "b_sb": "stolen_bases",
            },
        ),
        (
            "PITCHING",
            {"p_k": "strikeouts_pitching", "p_ipouts": "outs_recorded_pitching"},
        ),
    ):
        boxes = text_frame(TABLES / f"MLB_{label}.csv")
        boxes = boxes.loc[
            boxes.gametype.eq("regular") & boxes.stattype.eq("value")
        ].copy()
        boxes["year"] = boxes.date.str[:4]
        boxes["name"] = boxes.id.map(name_map).fillna(boxes.id)
        results.append(
            player_totals(
                boxes.assign(sport="Baseball", competition="MLB"),
                ["sport", "competition", "year"],
                "name",
                cols,
                game="gid",
                identity="id",
            )
        )
    for label, cols in (
        (
            "SKATERS",
            {
                "I_F_goals": "goals",
                "I_F_points": "points",
                "I_F_hits": "hits",
                "I_F_shotsOnGoal": "shots_on_goal",
                "shotsBlockedByPlayer": "blocks",
            },
        ),
        (
            "GOALIES",
            {
                "ongoal": "shots_on_goal_faced",
                "goals": "goals_allowed",
                "xGoals": "moneypuck_xg_faced",
            },
        ),
    ):
        h = []
        for path in sorted(TABLES.glob(f"NHL_{label}_*.csv.gz")):
            box = text_frame(
                path,
                usecols=[
                    "gameId",
                    "playerId",
                    "name",
                    "date",
                    "situation",
                    "icetime",
                    "source_url",
                    *cols,
                ],
            )
            # NHL game ID type 02 is regular season. Strength situations would repeat totals.
            box = box.loc[
                box.situation.eq("all")
                & box.gameId.str[4:6].eq("02")
                & number(box.icetime).gt(0)
            ]
            h.append(box)
        if h:
            hockey = pd.concat(h, ignore_index=True).assign(
                sport="Ice hockey", competition="NHL"
            )
            hockey["year"] = hockey.date.str[:4]
            if label == "GOALIES":
                hockey["saves"] = number(hockey.ongoal) - number(hockey.goals)
                cols = {**cols, "saves": "saves"}
            results.append(
                player_totals(
                    hockey,
                    ["sport", "competition", "year"],
                    "name",
                    cols,
                    game="gameId",
                    identity="playerId",
                )
            )
    cricket = HOME / "cricket_tables"
    archive = (
        text_frame(cricket / "MATCHES.csv").groupby("competition").source_url.first()
    )
    for kind, cols in (
        ("BATTING", {"runs": "runs", "fours": "fours", "sixes": "sixes"}),
        ("BOWLING", {"wickets": "bowler_credited_wickets"}),
    ):
        players = text_frame(cricket / f"PLAYER_{kind}.csv")
        players = players.loc[players.player.ne("")].copy()
        players["year"] = players.start_date.str[:4]
        players["source_url"] = players.competition.map(archive)
        players["competition"] = players.competition.str.split("/", n=1).str[-1]
        results.append(
            player_totals(
                players.assign(sport="Cricket"),
                ["sport", "competition", "year"],
                "player",
                cols,
                game="match_id",
                identity="player_id",
            )
        )
    order = ["sport", "competition", "year", "metric"]
    full = pd.concat(results, ignore_index=True).dropna(subset=["value"])
    leaders = full.loc[
        full.value.eq(full.groupby(order).value.transform("max"))
    ].sort_values(order)
    save("PLAYER_STAT_TOTALS_BY_YEAR", full.round(5))
    save("PLAYER_STAT_LEADERS_BY_YEAR", leaders.round(5))
    return leaders


def cricket_innings_trends():
    frame = text_frame(HOME / "cricket_tables/INNINGS.csv")
    frame = frame.loc[
        ~frame.super_over.str.casefold().isin({"1", "true", "y", "yes"})
    ].copy()
    frame["year"] = frame.start_date.str[:4]
    counts = ["runs", "wickets", "legal_balls", "fours", "sixes"]
    frame[counts] = frame[counts].apply(number)
    keys = ["competition", "format", "year"]
    totals = frame.groupby(keys)[counts].sum(min_count=1)
    innings = (
        frame.groupby(keys)
        .agg(
            matches=("match_id", "nunique"),
            innings=("innings", "size"),
            source_url=("source_url", "first"),
            wickets_per_innings=("wickets", "mean"),
            runs_per_innings=("runs", "mean"),
        )
        .join(totals)
    )
    innings["runs_per_six_legal_balls"] = 6 * rat(innings.runs, innings.legal_balls)
    save("CRICKET_SCORING_AND_BOWLING_BY_YEAR", innings.reset_index().round(5))


def station_weather(fixtures):
    cache = Capture(SOURCE / "weather", True)
    selections = []
    for competition, site, station_id, park, station in NOAA:
        url = "https://www.ncei.noaa.gov/access/services/data/v1?" + urlencode(
            {
                "dataset": "daily-summaries",
                "stations": station_id,
                "startDate": "2015-01-01",
                "endDate": "2021-12-31",
                "format": "csv",
                "units": "standard",
                "dataTypes": "TMAX,TMIN,PRCP",
                "includeStationName": "true",
            }
        )
        body = cache.get(url, "NOAA historical station data")
        if not body:
            continue
        days = text_frame(io.BytesIO(body)).rename(
            columns={
                "DATE": "date",
                "TMIN": "station_daily_min_f",
                "TMAX": "station_daily_max_f",
                "PRCP": "station_daily_rain_in",
            }
        )
        matches = fixtures.loc[
            fixtures.feed.eq("retrosheet")
            & fixtures.competition.eq(competition)
            & fixtures.venue_id.eq(site)
        ].copy()
        joined = matches.merge(days, on="date", how="left", validate="many_to_one")
        fields = [
            "station_daily_min_f",
            "station_daily_max_f",
            "station_daily_rain_in",
            "temperature_f",
            "wind_mph",
        ]
        joined[fields] = joined[fields].apply(number)
        joined["year"] = joined.date.str[:4]
        joined["park"] = park
        joined["station_name"] = station
        joined["station_source_url"] = url
        selections.append(
            joined[
                [
                    "fixture_key",
                    "date",
                    "year",
                    "park",
                    "venue_id",
                    "station_name",
                    "source_url",
                    "station_source_url",
                    *fields,
                ]
            ]
        )
    if not selections:
        return
    comparison = pd.concat(selections, ignore_index=True)
    save("WEATHER_RETROSHEET_NOAA_MATCH_DATE_READBACK", comparison)
    totals = (
        comparison.groupby(["year", "park", "station_name"])
        .agg(
            games=("fixture_key", "nunique"),
            game_temperature_observations=("temperature_f", "count"),
            station_temperature_observations=("station_daily_max_f", "count"),
            game_mean_at_game_time_f=("temperature_f", "mean"),
            station_mean_daily_max_f=("station_daily_max_f", "mean"),
            station_mean_daily_min_f=("station_daily_min_f", "mean"),
            station_mean_daily_rain_inches=("station_daily_rain_in", "mean"),
            station_source_url=("station_source_url", "first"),
            match_source_url=("source_url", "first"),
        )
        .reset_index()
    )
    save("VENUE_YEAR_WEATHER_COMPARISON", totals.round(5))


def mlb_schedule_readback():
    cache = Capture(SOURCE / "mlb_independent", True)
    official = []
    for year in range(2015, 2022):
        url = "https://statsapi.mlb.com/api/v1/schedule?" + urlencode(
            {
                "sportId": 1,
                "startDate": f"{year}-01-01",
                "endDate": f"{year}-12-31",
            }
        )
        body = cache.get(url, "MLB official historical schedule")
        if not body:
            continue
        for date_rows in json.loads(body)["dates"]:
            for game in date_rows["games"]:
                if (
                    game["gameType"] != "R"
                    or game["status"]["abstractGameState"] != "Final"
                ):
                    continue
                home, away = game["teams"]["home"], game["teams"]["away"]
                if "score" in home and "score" in away:
                    official.append(
                        {
                            "date": game["officialDate"],
                            "hi": home["score"],
                            "vi": away["score"],
                            "source_url": url,
                            "mlb_game_id": str(game["gamePk"]),
                            "home": MLB_TEAMS[home["team"]["id"]],
                            "away": MLB_TEAMS[away["team"]["id"]],
                        }
                    )
    if not official:
        return
    held = text_frame(
        TABLES / "MLB_TEAMSTATS.csv",
        usecols=[
            "gid",
            "date",
            "gametype",
            "vishome",
            "b_r",
            "source_url",
            "team",
            "opp",
        ],
    )
    held = held.loc[held.gametype.isin(["regular", "playoff"])].copy()
    pivot = held.pivot_table(
        index=["gid", "date", "source_url"],
        columns="vishome",
        values="b_r",
        aggfunc="first",
    ).reset_index()
    pivot = pivot.rename(columns={"h": "hi", "v": "vi"})
    home = held.loc[held.vishome.eq("h"), ["gid", "team", "opp"]].drop_duplicates("gid")
    pivot = pivot.merge(
        home.rename(columns={"team": "home", "opp": "away"}),
        on="gid",
        validate="one_to_one",
    )
    ref = pd.DataFrame(official).drop_duplicates("mlb_game_id")
    for frame in (pivot, ref):
        frame[["hi", "vi"]] = frame[["hi", "vi"]].apply(number)
        frame["date"] = pd.to_datetime(
            frame.date, format="mixed", errors="raise"
        ).dt.strftime("%Y-%m-%d")
        frame["year"] = frame.date.str[:4]
        frame["runs"] = frame.hi + frame.vi
    summaries = []
    for frame, publisher in ((pivot, "Retrosheet"), (ref, "MLB official schedule")):
        summary = (
            frame.groupby("year")
            .agg(
                games=("runs", "count"),
                total_runs=("runs", "sum"),
                runs_per_game=("runs", "mean"),
                source_url=("source_url", "first"),
            )
            .reset_index()
        )
        summaries.append(summary.assign(publisher=publisher))
    save(
        "MLB_REGULAR_SEASON_SCORE_TRENDS_TWO_SOURCES",
        pd.concat(summaries, ignore_index=True),
    )
    keys = ["date", "home", "away", "hi", "vi"]
    for frame in (pivot, ref):
        frame["same_score_fixture_ordinal"] = frame.groupby(keys).cumcount()
    join_keys = [*keys, "same_score_fixture_ordinal"]
    held_scores = pivot.rename(columns={"source_url": "retrosheet_source_url"})
    published = ref.drop(columns=["year", "runs"]).rename(
        columns={"source_url": "mlb_source_url"}
    )
    published = published.assign(
        mlb_home=published.home,
        mlb_away=published.away,
        mlb_home_runs=published.hi,
        mlb_away_runs=published.vi,
    )
    direct = held_scores.merge(
        published,
        on=join_keys,
        how="outer",
        indicator="comparison",
        validate="one_to_one",
    )
    held_ids = direct.loc[direct.comparison.eq("left_only"), "gid"]
    published_ids = direct.loc[direct.comparison.eq("right_only"), "mlb_game_id"]
    # Some relocated games disagree on who was designated home. Match the remaining scores by team.
    reversed_sides = published.loc[published.mlb_game_id.isin(published_ids)].rename(
        columns={
            "home": "away",
            "away": "home",
            "hi": "vi",
            "vi": "hi",
        }
    )
    shifted = held_scores.loc[held_scores.gid.isin(held_ids)].merge(
        reversed_sides,
        on=join_keys,
        how="outer",
        indicator="comparison",
        validate="one_to_one",
    )
    shifted["comparison"] = shifted.comparison.astype(str).replace(
        {"both": "both_home_away_reversed"}
    )
    original_orientation = shifted.comparison.eq("right_only")
    for field, published_field in (
        ("home", "mlb_home"),
        ("away", "mlb_away"),
        ("hi", "mlb_home_runs"),
        ("vi", "mlb_away_runs"),
    ):
        shifted[field] = shifted[field].where(
            ~original_orientation, shifted[published_field]
        )
    compare = pd.concat(
        [direct.loc[direct.comparison.eq("both")], shifted], ignore_index=True
    )
    save(
        "MLB_SCORE_CROSSWALK_TWO_SOURCES", compare.sort_values(["date", "home", "away"])
    )


def soccer_two_sources(fixtures):
    cache = Capture(HOME / "facup_fwp", True)
    output = []
    for start in range(2014, 2018):
        url = (
            f"https://www.footballwebpages.co.uk/files/archives/{start}{start + 1}.csv"
        )
        body = cache.get(url, "Football Web Pages full results")
        if not body:
            continue
        data = text_frame(io.BytesIO(body), encoding="latin-1")
        epl = data.loc[
            data.Competition.isin(["Premier League", "Barclays Premier League"])
        ].copy()
        if epl.empty:
            continue
        epl["total"] = number(epl["Home Score"]) + number(epl["Away Score"])
        scores = epl.loc[epl.total.notna()]
        names = ["Home Team", "Away Team"]
        score_fields = ["Home Score", "Away Score"]
        counts = scores.groupby(names)[score_fields].nunique().max(axis=1)
        verified = counts.loc[counts.eq(1)].index
        scored = (
            scores.set_index(names)
            .loc[verified]
            .reset_index()
            .drop_duplicates(names)
            .total
        )
        tag = f"{start}/{start + 1}"
        counts = {
            "season": tag,
            "publisher": "Football Web Pages",
            "games": int(scored.count()),
            "goals": int(scored.sum()),
            "goals_per_game": scored.mean(),
            "disagreeing_home_away_pairs": int(counts.gt(1).sum()),
            "source_url": url,
        }
        output.append(counts)
        source = fixtures.loc[
            fixtures.feed.eq("statsbomb")
            & fixtures.competition.eq("Premier League")
            & fixtures.season.eq(tag)
        ]
        if not source.empty:
            official = number(source.score_a) + number(source.score_b)
            output.append(
                {
                    **counts,
                    "publisher": "StatsBomb",
                    "games": int(official.count()),
                    "goals": int(official.sum()),
                    "goals_per_game": official.mean(),
                    "source_url": source.source_url.iat[0],
                }
            )
    openfootball = Capture(SOURCE / "openfootball", True)
    league_url = "https://www.premierleague.com/en/news/3490140"
    goals_by_season = [975, 1026, 1064, 1018, 1072, 1034, 1024]
    for start, goals in zip(range(2014, 2021), goals_by_season, strict=True):
        season = f"{start}/{start + 1}"
        output.append(
            {
                "season": season,
                "publisher": "Premier League",
                "games": 380,
                "goals": goals,
                "goals_per_game": goals / 380,
                "source_url": league_url,
            }
        )
        url = f"https://raw.githubusercontent.com/openfootball/football.json/master/{start}-{(start + 1) % 100:02d}/en.1.json"
        body = openfootball.get(url, "OpenFootball Premier League full results")
        if body:
            scores = [
                match["score"]["ft"]
                for match in json.loads(body)["matches"]
                if "ft" in match.get("score", {})
            ]
            output.append(
                {
                    "season": season,
                    "publisher": "OpenFootball",
                    "games": len(scores),
                    "goals": sum(map(sum, scores)),
                    "goals_per_game": sum(map(sum, scores)) / len(scores),
                    "source_url": url,
                }
            )
    data = pd.DataFrame(output).sort_values(["season", "publisher"])
    variations = (
        data.groupby("season")[["games", "goals"]].transform("nunique").max(axis=1)
    )
    data["comparison"] = "SOURCE_DISAGREEMENT"
    data.loc[variations.eq(1), "comparison"] = "PUBLISHERS_AGREE_ON_SEASON_TOTALS"
    data.loc[data.groupby("season").publisher.transform("size").eq(1), "comparison"] = (
        "ONE_PUBLISHER"
    )
    save("PREMIER_LEAGUE_SCORING_BY_SEASON_TWO_SOURCES", data)


def nba_season_readback():
    # Basketball Reference publishes these as one-decimal per-team-game figures.
    reference = {
        "2015-16": (1230, 102.7, 24.1),
        "2016-17": (1230, 105.6, 27.0),
        "2017-18": (1230, 106.3, 29.0),
        "2018-19": (1230, 111.2, 32.0),
        "2019-20": (1059, 111.8, 34.1),
        "2020-21": (1080, 112.1, 34.6),
    }
    boxed = text_frame(
        TABLES / "NBA_TEAM_BOXES.csv.gz",
        usecols=["SEASON_YEAR", "game_id", "PTS", "FG3A", "stage", "source_url"],
    )
    frame = boxed.loc[
        boxed.stage.eq("regular") & boxed.SEASON_YEAR.isin(reference)
    ].copy()
    frame[["PTS", "FG3A"]] = frame[["PTS", "FG3A"]].apply(number)
    totals = frame.groupby("SEASON_YEAR").agg(
        archive_games=("game_id", "nunique"),
        archive_points_per_team_game=("PTS", "mean"),
        archive_three_attempts_per_team_game=("FG3A", "mean"),
        source_url=("source_url", "first"),
    )
    expectations = pd.DataFrame.from_dict(
        reference,
        orient="index",
        columns=[
            "reference_games",
            "reference_points_per_team_game",
            "reference_three_attempts_per_team_game",
        ],
    )
    summary = totals.join(expectations)
    summary["comparison"] = "DIFFERS"
    same = (
        summary.archive_games.eq(summary.reference_games)
        & summary.archive_points_per_team_game.round(1).eq(
            summary.reference_points_per_team_game
        )
        & summary.archive_three_attempts_per_team_game.round(1).eq(
            summary.reference_three_attempts_per_team_game
        )
    )
    summary.loc[same, "comparison"] = "AGREES_AT_PUBLISHED_PRECISION"
    summary["independent_source_url"] = (
        "https://www.basketball-reference.com/leagues/NBA_stats_per_game.html"
    )
    save(
        "NBA_REGULAR_SEASON_SCORING_AND_THREES_TWO_SOURCES",
        summary.rename_axis("season").reset_index(),
    )


def tennis_competition_trends(raw):
    frame = raw.loc[
        raw.series.isin(["ATP main draw", "WTA main draw", "ATP Challenger"])
    ].copy()
    name = frame.tourney_name.str.casefold()
    level = frame.tourney_level
    wta = frame.series.eq("WTA main draw")
    groups = [
        (name.eq("australian open"), "Australian Open"),
        (name.eq("roland garros"), "Roland-Garros"),
        (name.eq("wimbledon"), "Wimbledon"),
        (name.eq("us open"), "US Open"),
        (
            name.isin(
                [
                    "atp finals",
                    "tour finals",
                    "wta finals",
                    "singapore",
                    "shenzhen finals",
                    "guadalajara finals",
                ]
            )
            & level.isin(["F", "W"]),
            "ATP Finals / WTA Finals",
        ),
        (level.eq("M"), "ATP Masters 1000"),
        (wta & level.isin(["1000", "PM", "P5"]), "WTA 1000"),
        (level.eq("500") | (wta & level.eq("P")), "ATP 500 / WTA 500"),
        (level.eq("D"), "Davis Cup / Billie Jean King Cup / United Cup"),
        (
            level.isin(["250", "C"]) | (wta & level.eq("I")),
            "ATP 250 / WTA 250 / ATP Challenger",
        ),
        (level.eq("O") & frame.provider_year.eq("2021"), "Tokyo Olympic tennis"),
        (name.eq("atp cup"), "ATP Cup"),
        (name.eq("laver cup"), "Laver Cup"),
        (name.str.match(r"next\s*gen\b"), "Next Gen ATP Finals"),
    ]
    frame["competition_group"] = ""
    for matches, group in groups:
        frame.loc[matches, "competition_group"] = group
    frame = frame.loc[frame.competition_group.ne("")].copy()
    frame["walkover"] = frame.score.str.contains(
        r"\b(?:W/O|WO|WALKOVER)\b", case=False, regex=True
    )
    frame["retirement_or_default"] = frame.score.str.contains(
        r"\b(?:RET|DEF|ABD)\b", case=False, regex=True
    )
    frame["surface_record"] = is_known(frame.surface)
    frame["set_slots_played"] = frame.score.str.count(r"\d+-\d+").where(
        frame.score.ne("") & ~frame.walkover
    )
    frame["available_service_sides"] = number(frame.w_svpt).gt(0).astype(int) + number(
        frame.l_svpt
    ).gt(0).astype(int)
    trend = (
        frame.rename(columns={"provider_year": "year"})
        .groupby(
            ["competition_group", "year", "series", "tourney_level", "surface"],
            sort=True,
        )
        .agg(
            draw_entries=("tourney_id", "size"),
            surface_entries=("surface_record", "sum"),
            walkovers=("walkover", "sum"),
            retirements_or_defaults=("retirement_or_default", "sum"),
            mean_set_slots_played=("set_slots_played", "mean"),
            player_service_boxes=("available_service_sides", "sum"),
            source_urls=("source_url", lambda urls: " | ".join(sorted(set(urls)))),
        )
        .reset_index()
    )
    save("TENNIS_COMPETITION_TRENDS_BY_EDITION_YEAR", trend.round(5))
    return trend


def tennis_tour_trends(raw):
    frame = raw.loc[raw.series.isin(["ATP main draw", "WTA main draw"])].copy()
    completed = ~frame.score.str.contains("W/O|WO|Walkover|DEF", case=False, regex=True)
    frame = frame.loc[completed & frame.score.ne("")].copy()
    side_tables = []
    for side, role in (("w", "winner"), ("l", "loser")):
        service = frame[
            [f"{side}_{x}" for x in ("svpt", "1stWon", "2ndWon", "ace", "df")]
        ].apply(number)
        valid = service.notna().all(axis=1) & service[f"{side}_svpt"].gt(0)
        side_tables.append(
            pd.DataFrame(
                {
                    "year": frame.provider_year,
                    "tour": frame.series,
                    "surface": frame.surface,
                    "person": frame[f"{role}_name"],
                    "person_id": frame[f"{role}_id"],
                    "won": int(side == "w"),
                    "valid_service_box": valid,
                    "source_url": frame.source_url,
                    "serve_points": service[f"{side}_svpt"].where(valid),
                    "serve_points_won": (
                        service[f"{side}_1stWon"] + service[f"{side}_2ndWon"]
                    ).where(valid),
                    "aces": service[f"{side}_ace"].where(valid),
                    "double_faults": service[f"{side}_df"].where(valid),
                }
            )
        )
    individual = pd.concat(side_tables, ignore_index=True)
    metrics = ["serve_points", "serve_points_won", "aces", "double_faults"]
    keys = ["year", "tour", "surface"]
    totals = (
        individual.groupby(keys)[metrics]
        .sum(min_count=1)
        .join(
            individual.groupby(keys).agg(
                player_match_rows=("person", "size"),
                service_box_rows=("valid_service_box", "sum"),
                source_url=("source_url", "first"),
            )
        )
    )
    totals["serve_points_won_pct"] = 100 * rat(
        totals.serve_points_won, totals.serve_points
    )
    totals["aces_per_100_service_points"] = 100 * rat(totals.aces, totals.serve_points)
    save(
        "TENNIS_TOUR_SURFACE_AND_SERVICE_TRENDS_BY_EDITION_YEAR",
        totals.reset_index().round(5),
    )
    leader = (
        individual.groupby(["year", "tour", "person", "person_id"])
        .agg(
            wins=("won", "sum"),
            appearances=("won", "size"),
            source_url=("source_url", "first"),
        )
        .reset_index()
    )
    best = leader.wins.eq(leader.groupby(["year", "tour"]).wins.transform("max"))
    save("TENNIS_TOUR_MATCH_WIN_LEADERS_BY_EDITION_YEAR", leader.loc[best])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    fixtures = calendar_fixtures()
    trends = trend_tables(fixtures)
    tennis = text_frame(TABLES / "TENNIS_EVENT_RESULTS.csv")
    source_metric_coverage(trends, tennis_competition_trends(tennis))
    leaders = player_summaries()
    cricket_innings_trends()
    station_weather(fixtures)
    mlb_schedule_readback()
    soccer_two_sources(fixtures)
    nba_season_readback()
    tennis_tour_trends(tennis)
    print(f"Annual trend rows {len(trends)}, player leaders {len(leaders)}", flush=True)


if __name__ == "__main__":
    main()
