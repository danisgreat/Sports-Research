"""Enrich the held 2021 backfill with sourced results, derived metrics and editorial links."""

from __future__ import annotations

import hashlib
import json
import re

import pandas as pd

from .backfill_2021 import LOCAL, ROOT, WINDOW, atomic_write, write_table
from .derived import div
from .reports_2021 import OUTPUT, carlton_reports, nhl_report_sections
from .top20_2021 import AUDIT, SEASON_2020_21


def read(path, **kwargs):
    return pd.read_csv(path, dtype=str, keep_default_na=False, **kwargs)


def number(series):
    return pd.to_numeric(series, errors="coerce")


def plain_fixture(frame, lane, sport, competition="competition", **columns):
    out = pd.DataFrame(index=frame.index)
    out["sport"], out["lane"] = sport, lane
    for key, name in {
        "competition": competition,
        "source_url": "source_url",
        **columns,
    }.items():
        out[key] = frame.get(name, name)
    return out


def numeric_fixture(frame, lane, sport, competition="competition", **columns):
    out = plain_fixture(frame, lane, sport, competition, **columns)
    for key in ("score_a", "score_b"):
        out[key] = number(out[key])
    return out.loc[out.score_a.notna() & out.score_b.notna()].copy()


def paired_scores(frame, lane, sport, competition, predicate=None):
    if predicate is not None:
        frame = frame.loc[predicate]
    return numeric_fixture(
        frame,
        lane,
        sport,
        competition,
        date="date",
        participant_a="team_a",
        participant_b="team_b",
        score_a="score_a",
        score_b="score_b",
    )


def get_fixtures(root):
    top = root / "top20"
    history = ROOT / "research/bulk_history"

    def read_top(lane, name="RESULTS.csv"):
        return read(top / lane / "tables" / name)

    sources = []
    for lane, sport, competition in (
        ("j1_openfootball", "Soccer", "J1 League"),
        ("concacaf", "Soccer", "CONCACAF Champions League"),
        ("sydney_afl", "Australian rules", "Sydney AFL Premier Division"),
        ("austrian_football", "American football", "Austrian Football League"),
        ("italian_football", "American football", "Italian Football League"),
        ("spring_league", "American football", "The Spring League"),
    ):
        games = read_top(lane)
        fixtures = paired_scores(games, lane, sport, competition)
        if lane == "j1_openfootball":
            fixtures["played_score_a"] = number(games.score_a_on_field)
            fixtures["played_score_b"] = number(games.score_b_on_field)
            fixtures["score_adjustment_source"] = games.award_source_url
        if lane == "sydney_afl":
            for col in ("goals_a", "goals_b", "behinds_a", "behinds_b"):
                fixtures[col] = number(games[col])
        if lane in ("austrian_football", "italian_football"):
            fixtures["period_scores"] = games.period_scores
        sources.append(fixtures)

    afl = read(root.parent / "afl/tables/WIKI_MATCHES.csv")
    afl = afl.loc[afl.competition.eq("Australian Football/AFLW") & afl.season.eq("2021")]
    afl = afl.assign(date=afl.date.str[:10])
    afl_matches = numeric_fixture(
        afl,
        "aflw",
        "Australian rules",
        "AFLW",
        date="date",
        participant_a="home_team",
        participant_b="away_team",
        score_a="home_points",
        score_b="away_points",
        source_match_id="game_id",
    )
    for key, column in (
        ("goals_a", "home_goals"),
        ("goals_b", "away_goals"),
        ("behinds_a", "home_behinds"),
        ("behinds_b", "away_behinds"),
    ):
        afl_matches[key] = number(afl[column])
    for side, source in (("a", "home"), ("b", "away")):
        computed = 6 * afl_matches[f"goals_{side}"] + afl_matches[f"behinds_{side}"]
        agrees = computed.eq(afl_matches[f"score_{side}"])
        afl_matches.loc[~agrees, [f"goals_{side}", f"behinds_{side}"]] = None
    sources.append(afl_matches)

    top_soccer = (
        ("argentina", read_top("argentina"), "ft_home", "ft_away"),
        (
            "soccer_half_time",
            read_top("soccer_half_time", "HALF_TIME_SUPPLEMENT.csv"),
            "ft_home",
            "ft_away",
        ),
        (
            "statsbomb_euro",
            read(root / "soccer/tables/soccer_statsbomb_matches.csv"),
            "home_score",
            "away_score",
        ),
    )
    base_soccer = history / "soccer/v30.1/MATCHES.csv"
    for lane, data, score_a, score_b in top_soccer:
        if lane == "soccer_half_time":
            spine = read(base_soccer, usecols=["match_id", "home", "away"])
            data = data.merge(spine, on="match_id", validate="one_to_one")
            data["source_url"] = data.fixture_source_url
        if lane == "statsbomb_euro":
            data = data.loc[data.date.between(*WINDOW)]
        fixtures = numeric_fixture(
            data,
            lane,
            "Soccer",
            date="date",
            participant_a="home",
            participant_b="away",
            score_a=score_a,
            score_b=score_b,
        )
        if lane != "argentina":
            fixtures["source_match_id"] = data["match_id" if lane == "soccer_half_time" else "game_id"]
        sources.append(fixtures)

    originals = (
        (
            "nfl",
            "American football",
            "NFL",
            root / "football/tables/NFL_GAMES.csv",
            "gameday",
            "home_score",
            "away_score",
        ),
        (
            "npb",
            "Baseball",
            "competition",
            root / "npb/tables/GAMES.csv",
            "date",
            "home_score",
            "away_score",
        ),
        (
            "wnba",
            "Basketball",
            "WNBA",
            history / "basketball/v30.1/GAMES.csv",
            "date",
            "home_pts",
            "away_pts",
        ),
        (
            "rugby_union",
            "Rugby union",
            "competition",
            root / "union/tables/GAMES.csv",
            "date",
            "home_score",
            "away_score",
        ),
        (
            "elite_one",
            "Rugby league",
            "competition",
            root / "elite_one/tables/REGULAR_SEASON_RESULTS.csv",
            "date",
            "home_score",
            "away_score",
        ),
        (
            "nba",
            "Basketball",
            "NBA",
            history / "basketball/v30.1/GAMES.csv",
            "date",
            "home_pts",
            "away_pts",
        ),
        (
            "nhl_playoffs",
            "Ice hockey",
            "NHL",
            history / "ice_hockey/v30.1/GAMES.csv",
            "date",
            "home_score",
            "away_score",
        ),
    )
    for lane, sport, competition, path, day, score_a, score_b in originals:
        games = read(path)
        if lane == "wnba":
            games = games.loc[games.competition.eq("Basketball/WNBA") & games.date.between(*WINDOW)]
        if lane == "nba":
            ids = pd.concat(
                [
                    read(root / f"alternatives_2021/{part}/tables/GAME_CROSSWALK.csv").game_id
                    for part in ("nba2", "nba_playin")
                ]
            )
            games = games.loc[games.game_id.isin(ids)]
        if lane == "nhl_playoffs":
            ids = read(root / "nhl_playoffs/tables/GOALIES.csv", usecols=["gameId"]).gameId
            id_pattern = re.compile(r"(?<!\d)(\d{10})(?!\d)")
            native_ids = games.game_id.str.extract(id_pattern, expand=False)
            games = games.loc[native_ids.isin(ids)].copy()
            games["game_id"] = native_ids
        if lane == "rugby_union":
            games = games.loc[games.status.str.upper().isin(("PLAYED", "FINAL", "COMPLETE", "COMPLETED"))]
        precision = {}
        if "date_precision" in games:
            games = games.assign(date_as_written=games[day])
            games.loc[games.date_precision.isin(("first day of round", "season only")), day] = ""
            precision = {"date_precision": "date_precision", "date_as_written": "date_as_written"}
        sources.append(
            numeric_fixture(
                games,
                lane,
                sport,
                competition,
                date=day,
                participant_a="home_team",
                participant_b="away_team",
                score_a=score_a,
                score_b=score_b,
                source_match_id="game_id",
                **precision,
            )
        )

    for edition in ("2020", "2021"):
        data = read(root / f"euroleague/tables/EUROLEAGUE_{edition}_GAMES.csv")
        if edition == "2021":
            data = data.loc[data.date.between(*WINDOW)]
        sources.append(
            numeric_fixture(
                data,
                "euroleague",
                "Basketball",
                "EuroLeague",
                date="date",
                participant_a="home",
                participant_b="away",
                score_a="home_score",
                score_b="away_score",
                source_match_id="game_id",
            )
        )

    data = read_top("prod2", "DATED_RESULTS.csv")
    sources.append(
        numeric_fixture(
            data,
            "prod2",
            "Rugby union",
            "Pro D2",
            date="reported_match_date",
            participant_a="home_team",
            participant_b="away_team",
            score_a="source_home_score",
            score_b="source_away_score",
        )
    )
    data = read_top("elite2", "FIXTURES.csv")
    data = data.loc[data.status.eq("SCORED") & data.date_from.eq(data.date_to)]
    sources.append(
        numeric_fixture(
            data,
            "elite2",
            "Rugby league",
            "French Elite 2",
            date="date_from",
            participant_a="home",
            participant_b="away",
            score_a="home_score",
            score_b="away_score",
        )
    )
    data = read_top("state_rugby", "FIXTURES.csv")
    data = data.loc[data.status.eq("FullTime")].copy()
    data["source_match_id"] = data.source_match_url
    coverage = read_top("state_rugby_boxes", "COVERAGE.csv").set_index("source_url")
    data["result_verification"] = (data.source_match_url.str.rstrip("/") + "/data").map(coverage.status)
    sources.append(
        numeric_fixture(
            data,
            "state_rugby",
            "Rugby league",
            date="date",
            participant_a="home",
            participant_b="away",
            score_a="home_score",
            score_b="away_score",
            source_match_id="source_match_id",
            result_verification="result_verification",
        )
    )

    data = read_top("olympic_team", "FIXTURES.csv")
    for baseball, sport in ((True, "Baseball"), (False, "Basketball")):
        subset = data.loc[data.event.eq("Olympic baseball").eq(baseball)]
        sources.append(
            numeric_fixture(
                subset,
                "olympic_team",
                sport,
                "event",
                date="date",
                participant_a="nation_a",
                participant_b="nation_b",
                score_a="score_a",
                score_b="score_b",
                source_match_id="game_id",
            )
        )
    olympic_tennis = read_top("olympic_tennis", "MATCHES.csv")
    olympic_tennis = olympic_tennis.merge(
        read_top("olympic_tennis_boxes", "MATCH_SET_BOXES.csv")[["match_id", "coverage"]],
        on="match_id",
        validate="one_to_one",
    )
    olympic_tennis["competition"] = "Tokyo Olympic tennis / " + olympic_tennis.event
    tennis = plain_fixture(
        olympic_tennis,
        "olympic_tennis",
        "Tennis",
        date="match_date",
        participant_a="players_a",
        participant_b="players_b",
        source_match_id="match_id",
        score_as_reported="score_reported",
        result_verification="coverage",
    )
    tennis["source_url"] = olympic_tennis.source_match_url
    tennis["score_a"], tennis["score_b"] = (
        number(olympic_tennis.sets_a),
        number(olympic_tennis.sets_b),
    )
    sources.append(tennis)
    for lane, competition in (
        ("atp_cup", "ATP Cup"),
        ("laver_cup", "Laver Cup"),
        ("next_gen", "Next Gen ATP Finals"),
    ):
        data = read_top(lane)
        if lane == "atp_cup":
            data = data.loc[data.status.isin(("PLAYED", "RETIRED"))]
        elif lane == "laver_cup":
            data = data.loc[data.status.eq("PLAYED")]
        else:
            data["score_a_b"] = data.set_scores_a.str.cat(data.set_scores_b, sep=" / ")
        sources.append(
            plain_fixture(
                data,
                lane,
                "Tennis",
                competition,
                date="date",
                participant_a="team_a",
                participant_b="team_b",
                score_as_reported="score_a_b",
            )
        )

    cricket_frames = []
    for lane, path in (
        ("cricket_top20", top / "cricket/tables/MATCHES.csv"),
        ("cricket_original", root / "cricket/MATCHES.csv"),
    ):
        data = read(path)
        data = data.loc[data.start_date.between(*WINDOW) | data.season.isin(SEASON_2020_21)]
        cricket_frames.append(
            plain_fixture(
                data,
                lane,
                "Cricket",
                date="start_date",
                end_date="end_date",
                participant_a="team1",
                participant_b="team2",
                source_match_id="match_id",
                cricket_result="result",
                cricket_winner="winner",
                win_by_runs="win_by_runs",
                win_by_wickets="win_by_wickets",
                win_by_innings="win_by_innings",
            )
        )
    sources.append(pd.concat(cricket_frames).drop_duplicates("source_match_id"))

    fixtures = pd.concat(sources, ignore_index=True)
    for col in ("source_match_id", "score_as_reported", "end_date"):
        fixtures[col] = fixtures[col].fillna("")
    fixtures["date"] = fixtures.date.where(fixtures.date.str.fullmatch(r"\d{4}-\d{2}-\d{2}"), "")
    fixtures["match_key"] = [
        row.lane
        + ":"
        + (
            row.source_match_id
            or hashlib.sha256(
                f"{row.competition}|{row.date}|{row.participant_a}|{row.participant_b}".encode()
            ).hexdigest()[:20]
        )
        for row in fixtures.itertuples(index=False)
    ]
    if fixtures.match_key.duplicated().any():
        raise ValueError(
            f"Duplicate match keys: {fixtures.loc[fixtures.match_key.duplicated(), 'match_key'].tolist()[:8]}"
        )
    return fixtures


def attach(facts, fixtures, lanes, native_col="game_id"):
    keys = fixtures.loc[fixtures.lane.isin(lanes), ["source_match_id", "match_key"]]
    return facts.merge(keys, left_on=native_col, right_on="source_match_id", validate="many_to_one")


def cricket_metrics(root, fixtures):
    top = root / "top20/cricket/tables"
    pairs = [(top, "cricket_top20"), (root / "cricket", "cricket_original")]
    frames = []
    for folder, lane in pairs:
        for table_name, grain in (
            ("INNINGS", "team_innings"),
            ("PLAYER_BATTING", "player_batting_innings"),
            ("PLAYER_BOWLING", "player_bowling_innings"),
        ):
            data = attach(read(folder / f"{table_name}.csv"), fixtures, (lane,), "match_id")
            lineage = ["source_key"] if "source_key" in data else ["source_url", "source_sha256"]
            values = data[["match_key", "innings", *lineage]].copy()
            team = "batting_team" if grain == "team_innings" else "team"
            values["team"] = data[team]
            if grain.startswith("player"):
                values[["player_id", "player"]] = data[["player_id", "player"]]
            if grain in ("team_innings", "player_batting_innings"):
                runs = number(data.runs)
                off_bat = number(data.fours) * 4 + number(data.sixes) * 6
                values["boundary_runs"] = off_bat.where(off_bat.le(runs))
                values["boundary_run_pct"] = 100 * div(values.boundary_runs, runs)
                values[
                    "non_boundary_runs_including_extras" if grain == "team_innings" else "non_boundary_runs"
                ] = runs - values.boundary_runs
            if grain == "team_innings":
                values["runs_per_scheduled_over"] = div(
                    number(data.runs) * number(data.balls_per_over),
                    number(data.legal_balls),
                )
                values["extras_share_pct"] = 100 * div(number(data.extras), number(data.runs))
            elif grain == "player_batting_innings":
                balls = number(data.balls)
                values["boundary_balls_pct"] = 100 * div(
                    (number(data.fours) + number(data.sixes)).where(
                        (number(data.fours) + number(data.sixes)).le(balls)
                    ),
                    balls,
                )
            else:
                legal = number(data.legal_balls)
                wickets = number(data.wickets)
                values["balls_per_credited_wicket"] = div(legal, wickets)
                values["runs_per_credited_wicket"] = div(number(data.runs_conceded), wickets)
            frames.append(values.assign(grain=grain, evidence="DERIVED"))
    return pd.concat(frames, ignore_index=True)


def shooting_metrics(root, fixtures):
    config = {
        "nba": (
            "alternatives_2021/nba2/tables/PLAYER_BOXES.csv",
            "player_id",
            "team_id",
            "personName",
            "points",
            "fieldGoalsMade",
            "fieldGoalsAttempted",
            "threePointersMade",
            "threePointersAttempted",
            "freeThrowsMade",
            "freeThrowsAttempted",
        ),
        "nba_playin": (
            "alternatives_2021/nba_playin/tables/PLAYER_BOXES.csv",
            "player_id",
            "team_id",
            "player",
            "pts",
            "fgm",
            "fga",
            "fg3m",
            "fg3a",
            "ftm",
            "fta",
        ),
        "wnba": (
            "wnba/tables/PLAYER_GAME_STATS.csv",
            "EntityId",
            "team_id",
            "Name",
            "Points",
            "",
            "",
            "FG3M",
            "FG3A",
            "FtPoints",
            "FTA",
        ),
        "euroleague": (
            "euroleague/tables/EUROLEAGUE_*_PLAYER_BOX.csv",
            "player_id",
            "team",
            "player",
            "pts",
            "",
            "",
            "fg3m",
            "fg3a",
            "ftm",
            "fta",
        ),
    }
    output = []
    for lane, (
        path,
        player_id,
        team,
        name,
        pts,
        fgm,
        fga,
        tpm,
        tpa,
        ftm,
        fta,
    ) in config.items():
        data = pd.concat([read(file) for file in root.glob(path)], ignore_index=True)
        data = attach(data, fixtures, ("nba" if lane == "nba_playin" else lane,))
        s = {
            k: number(data[v])
            for k, v in {
                "pts": pts,
                "tpm": tpm,
                "tpa": tpa,
                "ftm": ftm,
                "fta": fta,
            }.items()
        }
        if fgm and fga:
            s["fgm"], s["fga"] = number(data[fgm]), number(data[fga])
        else:
            two_m, two_a = ("FG2M", "FG2A") if lane == "wnba" else ("fg2m", "fg2a")
            s["fgm"] = number(data[two_m]) + s["tpm"]
            s["fga"] = number(data[two_a]) + s["tpa"]
        scoring_points = 2 * s["fgm"] + s["tpm"] + s["ftm"]
        scoring_conflict = scoring_points.notna() & s["pts"].notna() & scoring_points.ne(s["pts"])
        fg_conflict = (
            s["fgm"].gt(s["fga"]) | s["tpm"].gt(s["tpa"]) | s["tpm"].gt(s["fgm"]) | s["tpa"].gt(s["fga"])
        )
        ft_conflict = s["ftm"].gt(s["fta"])
        frame = data[["match_key", player_id, team, name, "source_url"]].rename(
            columns={player_id: "player_id", team: "team", name: "player"}
        )
        frame["efg_pct"] = (100 * div(s["fgm"] + 0.5 * s["tpm"], s["fga"])).where(
            ~fg_conflict & ~scoring_conflict
        )
        frame["true_shooting_pct_044"] = (100 * div(s["pts"], 2 * (s["fga"] + 0.44 * s["fta"]))).where(
            ~fg_conflict & ~ft_conflict & ~scoring_conflict
        )
        frame["three_point_attempt_share_pct"] = (100 * div(s["tpa"], s["fga"])).where(~fg_conflict)
        metrics = ["efg_pct", "true_shooting_pct_044", "three_point_attempt_share_pct"]
        output.append(frame.dropna(subset=metrics, how="all").assign(evidence="DERIVED", input_feed=lane))
    return pd.concat(output, ignore_index=True)


def additional_metrics(root, fixtures):
    top = root / "top20"
    batting = attach(read(root / "npb/tables/BATTING.csv"), fixtures, ("npb",))
    columns = ["match_key", "side", "row_order", "player_as_written", "source_url"]
    batter = batting[columns].copy()
    batter["batting_average_single_game"] = div(
        number(batting.H).where(number(batting.H).le(number(batting.AB))),
        number(batting.AB),
    )
    batter["strikeouts_per_at_bat_pct"] = 100 * div(
        number(batting.SO).where(number(batting.SO).le(number(batting.AB))),
        number(batting.AB),
    )
    pitching = attach(read(root / "npb/tables/PITCHING.csv"), fixtures, ("npb",))
    pitcher = pitching[columns].copy()
    outs = number(pitching.outs_recorded)
    pitcher["earned_runs_per_nine_innings"] = div(27 * number(pitching.ER), outs)
    pitcher["walks_hits_per_inning"] = div(3 * (number(pitching.BB) + number(pitching.H)), outs)

    goalies = read(root / "nhl_playoffs/tables/GOALIES.csv")
    goalies = attach(
        goalies.loc[goalies.situation.eq("all") & number(goalies.icetime).gt(0)],
        fixtures,
        ("nhl_playoffs",),
        "gameId",
    )
    goalie = goalies[["match_key", "playerId", "name", "playerTeam", "source_url"]].copy()
    goals, shots = number(goalies.goals), number(goalies.ongoal)
    goalie["save_pct"] = 100 * div((shots - goals).where(goals.le(shots)), shots)
    goalie["goals_saved_above_expected"] = number(goalies.xGoals) - goals

    coverage = read(top / "state_rugby_boxes/tables/COVERAGE.csv")
    players = read(top / "state_rugby_boxes/tables/PLAYER_STATS.csv")
    players = players.loc[players.game_id.isin(coverage.loc[coverage.status.eq("RECONCILED"), "game_id"])]
    players = players.assign(fixture_url=players.source_url.str.removesuffix("data"))
    players = players.merge(
        fixtures.loc[fixtures.lane.eq("state_rugby"), ["match_key", "source_match_id"]],
        left_on="fixture_url",
        right_on="source_match_id",
        validate="many_to_one",
    )
    rugby = players[["match_key", "side", "team_id", "player_id", "source_url"]].copy()
    rugby["run_metres_per_carry"] = div(number(players.allrunmetres), number(players.allruns))
    rugby["post_contact_metres_share_pct"] = 100 * div(
        number(players.postcontactmetres).where(
            number(players.postcontactmetres).le(number(players.allrunmetres))
        ),
        number(players.allrunmetres),
    )
    game_sources = fixtures.loc[fixtures.lane.eq("olympic_team") & fixtures.sport.eq("Basketball")]
    players = attach(
        read(top / "olympic_team/tables/PLAYER_BOXES.csv").loc[lambda f: f.event.str.contains("basketball")],
        game_sources,
        ("olympic_team",),
    )
    points = number(players.points)
    team_points = points.groupby([players.match_key, players.nation]).transform("sum", min_count=1)
    made, attempted = (
        number(players.free_throws_made),
        number(players.free_throw_attempts),
    )
    olympic = players[["match_key", "athlete_id", "player", "nation", "source_url"]].copy()
    olympic["team_point_share_pct"] = 100 * div(points, team_points)
    olympic["free_throw_pct"] = 100 * div(made.where(made.le(attempted)), attempted)
    olympic["assists_per_turnover"] = div(number(players.assists), number(players.tov))

    players = attach(
        read(root / "soccer/tables/soccer_statsbomb_player_stats.csv"),
        fixtures,
        ("statsbomb_euro",),
    )
    passing = players[["match_key", "team", "player", "shirt", "source_url"]].copy()
    completed, attempts = number(players.passes_completed), number(players.passes)
    on_target, shots = number(players.shots_on_target), number(players.shots)
    passing["pass_completion_pct"] = 100 * div(completed.where(completed.le(attempts)), attempts)
    passing["shot_on_target_pct"] = 100 * div(on_target.where(on_target.le(shots)), shots)
    passing["statsbomb_xg_per_shot"] = div(number(players.xg), shots)
    carlton = attach(
        read(root / "alternatives_2021/blueseum/tables/CARLTON_PLAYER_BOXES.csv"), fixtures, ("aflw",)
    )
    afl = carlton[["match_key", "team", "number", "player", "source_url"]].copy()
    contested = number(carlton.contested_possessions)
    afl["contested_possession_share_pct"] = 100 * div(
        contested, contested + number(carlton.uncontested_possessions)
    )
    handballs, kicks, disposals = (number(carlton[key]) for key in ("handballs", "kicks", "disposals"))
    afl["handball_share_of_disposals_pct"] = 100 * div(
        handballs.where((handballs + kicks).eq(disposals)), disposals
    )
    union = attach(read(root / "union/tables/TEAMS.csv"), fixtures, ("rugby_union",))
    union = union.loc[union.scoring_reconciles.eq("Y")]
    rugby_union = union[["match_key", "team", "opponent", "side", "source_url"]].copy()
    converted, attempts = number(union.conversions), number(union.conversion_attempts)
    scored, penalty_attempts = number(union.penalty_goals), number(union.penalty_goal_attempts)
    rugby_union["try_conversion_pct"] = 100 * div(converted.where(converted.le(attempts)), attempts)
    rugby_union["penalty_goal_success_pct"] = 100 * div(
        scored.where(scored.le(penalty_attempts)), penalty_attempts
    )
    rugby_union["penalty_goal_points_share_pct"] = 100 * div(
        (3 * scored).where((3 * scored).le(number(union.points))), number(union.points)
    )
    return {
        "NPB_BATTER_METRICS": batter.assign(evidence="DERIVED"),
        "NPB_PITCHER_METRICS": pitcher.assign(evidence="DERIVED"),
        "NHL_GOALIE_METRICS": goalie.assign(evidence="DERIVED"),
        "RUGBY_LEAGUE_PLAYER_METRICS": rugby.assign(evidence="DERIVED"),
        "OLYMPIC_BASKETBALL_PLAYER_METRICS": olympic.assign(evidence="DERIVED"),
        "EURO_2020_PLAYER_METRICS": passing.assign(evidence="DERIVED"),
        "AFLW_CARLTON_PLAYER_METRICS": afl.assign(evidence="DERIVED"),
        "RUGBY_UNION_TEAM_METRICS": rugby_union.assign(evidence="DERIVED"),
    }


def match_metrics(root, fixtures):
    result = fixtures[["match_key", "source_url"]].copy()
    a, b = fixtures.score_a, fixtures.score_b
    numeric_results = fixtures.sport.ne("Tennis")
    result["combined_score"] = (a + b).where(numeric_results)
    result["absolute_score_margin"] = (a - b).abs().where(numeric_results)
    result["sets_won_margin"] = (a - b).abs().where(fixtures.sport.eq("Tennis"))
    result["on_field_combined_score"] = fixtures.played_score_a + fixtures.played_score_b
    result["on_field_score_margin"] = (fixtures.played_score_a - fixtures.played_score_b).abs()
    result["scoring_shots_a"] = fixtures.goals_a + fixtures.behinds_a
    result["scoring_shots_b"] = fixtures.goals_b + fixtures.behinds_b
    result["scoring_shot_goal_share_a_pct"] = 100 * div(fixtures.goals_a, result.scoring_shots_a)
    result["scoring_shot_goal_share_b_pct"] = 100 * div(fixtures.goals_b, result.scoring_shots_b)
    for game in fixtures.loc[fixtures.period_scores.notna() & fixtures.period_scores.ne("")].itertuples():
        periods = re.findall(r"(\d+)-(\d+)", game.period_scores)
        if len(periods) not in (4, 5):
            continue
        for side, final, column in ((0, game.score_a, "a"), (1, game.score_b, "b")):
            points = [int(pair[side]) for pair in periods]
            if sum(points) != final:
                continue
            result.loc[game.Index, f"first_half_points_{column}"] = sum(points[:2])
            result.loc[game.Index, f"second_half_points_{column}"] = sum(points[2:4])
    for lane, home_ht, away_ht in (
        ("argentina", "ht_home", "ht_away"),
        ("j1_openfootball", "half_time_a", "half_time_b"),
    ):
        data = read(root / f"top20/{lane}/tables/RESULTS.csv")
        a_name, b_name = ("home", "away") if lane == "argentina" else ("team_a", "team_b")
        keys = fixtures.loc[
            fixtures.lane.eq(lane),
            ["match_key", "date", "participant_a", "participant_b"],
        ]
        half = keys.merge(
            data,
            left_on=["date", "participant_a", "participant_b"],
            right_on=["date", a_name, b_name],
            validate="one_to_one",
        ).set_index("match_key")
        match_keys = result.match_key.isin(half.index)
        stage_a, stage_b = number(half[home_ht]), number(half[away_ht])
        result.loc[match_keys, "first_half_combined_goals"] = result.loc[match_keys, "match_key"].map(
            stage_a + stage_b
        )
        played_a = number(half["ft_home" if lane == "argentina" else "score_a_on_field"])
        played_b = number(half["ft_away" if lane == "argentina" else "score_b_on_field"])
        valid = stage_a.le(played_a) & stage_b.le(played_b)
        if lane == "argentina":
            valid &= half.pen_home.eq("") & half.pen_away.eq("")
        result.loc[match_keys, "second_half_combined_goals"] = result.loc[match_keys, "match_key"].map(
            (played_a + played_b - stage_a - stage_b).where(valid)
        )
    scoreless = fixtures.lane.eq("soccer_half_time") & a.eq(0) & b.eq(0)
    result.loc[scoreless, ["first_half_combined_goals", "second_half_combined_goals"]] = 0
    result["phase_score_evidence"] = ""
    result.loc[scoreless, "phase_score_evidence"] = "DERIVED_FROM_SCORELESS_REGULATION"
    result.loc[
        fixtures.lane.isin(("argentina", "j1_openfootball")) & result.first_half_combined_goals.notna(),
        "phase_score_evidence",
    ] = "PUBLISHED_HALF_TIME_SCORE"
    return result.loc[~fixtures.result_verification.eq("FIXTURE_CONFLICT")].assign(evidence="DERIVED")


def tennis_metrics(root, fixtures):
    source = root / "top20/olympic_tennis_boxes/tables/MATCH_SET_BOXES.csv"
    boxes = attach(read(source), fixtures, ("olympic_tennis",), "match_id")
    rows = []
    for match in boxes.loc[boxes.coverage.eq("SETS_RECONCILED")].itertuples(index=False):
        score_line = r"(?:^|\|)\s*(\d+)(?:\s*\(\d+\))?(?:\s+ret(?:ired)?\.?)?\s*(?=\||$)"
        scores = [
            re.findall(score_line, value, flags=re.IGNORECASE)
            for value in (match.set_scores_a, match.set_scores_b)
        ]
        raw_tokens = [
            len([part for part in value.split("|") if part.strip()])
            for value in (match.set_scores_a, match.set_scores_b)
        ]
        if not scores[0] or [len(score) for score in scores] != raw_tokens or raw_tokens[0] != raw_tokens[1]:
            continue
        pairs = [(int(a), int(b)) for a, b in zip(*scores)]
        retired = bool(
            re.search(r"\bret(?:ired)?\b", f"{match.set_scores_a} {match.set_scores_b}", flags=re.IGNORECASE)
        )
        # A third-set match tiebreak uses points, not games. When the raw format
        # is ambiguous, leave game aggregates blank and keep the verified sets.
        singles = "singles" in match.event.lower()
        valid_games = (
            singles
            and not retired
            and all(
                (max(a, b) == 6 and min(a, b) <= 4) or (max(a, b) == 7 and min(a, b) in {5, 6})
                for a, b in pairs
            )
        )
        rows.append(
            {
                "match_key": match.match_key,
                "score_lines_reconciled": len(pairs),
                "retirement_reported": retired,
                "games_a_completed_singles": sum(a for a, _ in pairs) if valid_games else None,
                "games_b_completed_singles": sum(b for _, b in pairs) if valid_games else None,
                "went_to_deciding_set": len(pairs) == 3
                and ((pairs[0][0] > pairs[0][1]) != (pairs[1][0] > pairs[1][1])),
                "source_url": match.source_url,
                "evidence": "DERIVED",
            }
        )
    return pd.DataFrame(rows)


def reports(fixtures, output, root=LOCAL):
    key_columns = ["lane", "date", "participant_a", "participant_b"]
    seed_path = AUDIT / "post_match_report_sources_2021.csv"
    known = read(seed_path)
    if not known.report_url.str.startswith("https://").all():
        raise ValueError("Expected a direct HTTPS publisher URL in the report ledger")
    fixture_cols = [*key_columns, "source_match_id", "score_a", "score_b", "match_key"]
    keys = known[key_columns].drop_duplicates().merge(fixtures[fixture_cols], on=key_columns, how="inner")
    seed = known.merge(
        keys,
        on=key_columns,
        validate="many_to_one",
        how="left",
    )
    if seed.match_key.isna().any():
        raise ValueError(
            f"Verified report no longer matches held fixture: {seed.loc[seed.match_key.isna(), key_columns].to_dict('records')}"
        )
    for side in ("a", "b"):
        checked = seed[f"verified_score_{side}"].ne("")
        if (
            not number(seed.loc[checked, f"verified_score_{side}"])
            .eq(seed.loc[checked, f"score_{side}"])
            .all()
        ):
            raise ValueError(f"Publisher report and recorded score differ for side {side}")
    articles = seed.assign(status="VERIFIED", verification="PUBLISHER_ARTICLE_FIXTURE_REVIEW")
    articles = pd.concat(
        (articles, nhl_report_sections(fixtures, output), carlton_reports(fixtures, root)), ignore_index=True
    )
    checked_batches = []
    lookup_keys = fixtures.loc[fixtures.lane.isin(("j1_openfootball", "aflw")), key_columns + ["match_key"]]
    for folder in ("j1_checks", "aflw_checks"):
        items = [json.loads(p.read_bytes()) for p in sorted((output / folder).glob("*.json"))]
        if items:
            checked_batches.extend(items)
    checks = pd.DataFrame(checked_batches)
    if not checks.empty:
        checks = checks.merge(lookup_keys, on=key_columns, validate="one_to_one")
        new_links = checks.loc[checks.status.eq("VERIFIED")].assign(
            verification="FIXTURE_INDEX_DATE_TEAMS_SCORE_AND_PUBLISHER_NARRATIVE"
        )
        articles = pd.concat((articles, new_links), ignore_index=True)
    columns = [
        "match_key",
        *key_columns,
        "outlet",
        "author",
        "headline",
        "published_date",
        "report_url",
        "report_kind",
        "verification",
        "checked_at_utc",
        "fixture_index_url",
        "response_sha256",
    ]
    articles = articles.reindex(columns=columns).drop_duplicates(["match_key", "report_url"])
    articles["availability"] = "POST_MATCH_ONLY"
    if articles.report_kind.isna().any():
        raise ValueError("Missing report scope")
    coverage = fixtures[
        [
            "match_key",
            *key_columns,
            "sport",
            "competition",
            "source_url",
            "source_match_id",
            "result_verification",
        ]
    ].copy()
    coverage["report_status"] = "SEARCH_PENDING"
    for name in ("J1_REPORT_CANDIDATES.csv", "AFLW_REPORT_CANDIDATES.csv"):
        candidates = output / name
        if candidates.is_file():
            official = read(candidates).merge(lookup_keys, on=key_columns, validate="one_to_one")
            coverage.loc[coverage.match_key.isin(official.match_key), "report_status"] = (
                "CANDIDATE_UNVERIFIED"
            )
    if not checks.empty:
        checked = coverage.match_key.map(checks.set_index("match_key").status)
        coverage.loc[checked.notna(), "report_status"] = checked.dropna()
    sections = articles.loc[articles.report_kind.eq("MATCH_SECTION"), "match_key"]
    full = articles.loc[articles.report_kind.eq("MATCH_REPORT"), "match_key"]
    coverage.loc[coverage.match_key.isin(sections), "report_status"] = "VERIFIED_MATCH_SECTION"
    coverage.loc[coverage.match_key.isin(full), "report_status"] = "VERIFIED_MATCH_REPORT"
    coverage.loc[coverage.result_verification.eq("FIXTURE_CONFLICT"), "report_status"] = "FIXTURE_CONFLICT"
    coverage.loc[coverage.result_verification.eq("WALKOVER"), "report_status"] = "NO_MATCH_PLAYED"
    preferred = (
        articles.sort_values("report_kind", kind="stable").drop_duplicates("match_key").set_index("match_key")
    )
    verified = coverage.report_status.isin(("VERIFIED_MATCH_REPORT", "VERIFIED_MATCH_SECTION"))
    coverage["post_match_report_url"] = coverage.match_key.map(preferred.report_url).where(verified, "")
    return articles, coverage


def stat_summaries(fixtures, metrics):
    combined = fixtures.merge(
        metrics[["match_key", "second_half_combined_goals"]],
        on="match_key",
        how="left",
        validate="one_to_one",
    )
    rows = []
    for match in combined.itertuples(index=False):
        day = f" on {match.date}" if match.date else ""
        if match.result_verification == "FIXTURE_CONFLICT":
            continue
        line = ""
        if match.sport == "Cricket" and match.cricket_result == "win" and match.cricket_winner:
            margin_parts = ["an innings"] if pd.notna(match.win_by_innings) and match.win_by_innings else []
            for unit, amount in (("run", match.win_by_runs), ("wicket", match.win_by_wickets)):
                if pd.notna(amount) and amount:
                    count = int(amount)
                    margin_parts.append(f"{count} {unit}" + ("" if count == 1 else "s"))
            margin = " and ".join(margin_parts)
            line = f"{match.cricket_winner} won the {match.competition.split('/')[-1]} match{day}"
            line += f" by {margin}." if margin else "."
        elif match.sport == "Cricket" and pd.notna(match.cricket_result) and match.cricket_result:
            line = f"{match.participant_a} played {match.participant_b}{day}. The recorded result was {match.cricket_result.lower().replace('_', ' ')}."
        elif match.sport == "Tennis" and match.score_as_reported and match.score_as_reported != "–":
            line = (
                f"{match.participant_a} and {match.participant_b} met in {match.competition}{day}. "
                f"The archive records {match.score_as_reported}."
            )
        elif pd.notna(match.score_a) and pd.notna(match.score_b):
            a, b = int(match.score_a), int(match.score_b)
            line = f"{match.participant_a} {a}–{b} {match.participant_b}{day} in {match.competition.split('/')[-1]}."
            if pd.notna(getattr(match, "score_adjustment_source", None)) and match.score_adjustment_source:
                line += f" The on-field score was {int(match.played_score_a)}–{int(match.played_score_b)} before the league ruling."
            if pd.notna(match.second_half_combined_goals):
                line += f" The teams combined for {int(match.second_half_combined_goals)} second-half goals."
        if line:
            rows.append(
                {
                    "match_key": match.match_key,
                    "summary": line,
                    "evidence": "DERIVED",
                    "source_url": match.source_url,
                    "availability": "POST_MATCH_ONLY",
                }
            )
    return pd.DataFrame(rows)


def main(root=LOCAL, output=OUTPUT):
    fixtures = get_fixtures(root)
    match = match_metrics(root, fixtures)
    articles, coverage = reports(fixtures, output, root)
    catalog = fixtures.merge(
        coverage[["match_key", "report_status", "post_match_report_url"]],
        on="match_key",
        validate="one_to_one",
    )
    tables = {
        "FIXTURES": catalog,
        "MATCH_METRICS": match,
        "CRICKET_INNINGS_METRICS": cricket_metrics(root, fixtures),
        "BASKETBALL_SHOOTING_METRICS": shooting_metrics(root, fixtures),
        "OLYMPIC_TENNIS_METRICS": tennis_metrics(root, fixtures),
        **additional_metrics(root, fixtures),
        "POST_MATCH_REPORT_LINKS": articles,
        "REPORT_COVERAGE": coverage,
        "STAT_SUMMARIES": stat_summaries(fixtures, match),
    }
    for name, frame in tables.items():
        if not frame.empty:
            write_table(output / "tables", name, frame)
    rollup = coverage.groupby(["sport", "lane", "report_status"]).size().unstack(fill_value=0).reset_index()
    write_table(AUDIT, "post_match_coverage_2021", rollup)
    summary = {
        "tables": {name: len(frame) for name, frame in tables.items()},
        "fixtures_by_sport": fixtures.sport.value_counts().to_dict(),
        "report_coverage": coverage.report_status.value_counts().to_dict(),
    }
    atomic_write(output / "summary.json", json.dumps(summary, indent=2).encode())
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
