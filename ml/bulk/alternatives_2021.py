"""Build 2021 research supplements using independent sources and held records."""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
from datetime import date
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
from bs4 import BeautifulSoup

from .backfill_2021 import (
    LOCAL,
    ROOT,
    TENNIS,
    WINDOW,
    Capture,
    atomic_write,
    table,
    write_table,
)
from .basketball import _pbp_box, pbp_game_url

ALT = LOCAL / "alternatives_2021"
ELITE_TEAMS = {
    "ALBI RUGBY LEAGUE": "ALB",
    "CARCASSONNE XIII": "CAR",
    "FC LEZIGNAN XIII": "LEZ",
    "PALAU XIII": "PAL",
    "RC ST GAUDENS XIII": "STG",
    "SO AVIGNON XIII": "AVI",
    "ST ESTEVE XIII CATALAN": "STE",
    "TOULOUSE OLYMPIQUE": "TOU",
    "VILLENEUVE XIII RL": "VIL",
    "XIII LIMOUXIN": "LIM",
}
ELITE_BOX_NAMES = {
    "ALB": "Albi",
    "AVI": "Avignon",
    "CAR": "Carcassonne",
    "LEZ": "Lézignan",
    "LIM": "Limoux",
    "PAL": "Palau",
    "STE": "Saint-Estève XIII Catalan",
    "STG": "Saint-Gaudens",
    "TOU": "Toulouse Olympique",
    "VIL": "Villeneuve",
}
FRENCH_MONTHS = [
    "JANVIER",
    "FÉVRIER",
    "MARS",
    "AVRIL",
    "MAI",
    "JUIN",
    "JUILLET",
    "AOÛT",
    "SEPTEMBRE",
    "OCTOBRE",
    "NOVEMBRE",
    "DÉCEMBRE",
]


def player_key(name):
    # TennisExplorer often writes surname first. Require every name token.
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return " ".join(sorted(re.findall(r"[a-z]+", ascii_name)))


def set_score(score):
    """Return the ordered game counts with bracketed tiebreak points removed."""
    without_tiebreak = re.sub(r"\([^)]*\)|\[[^]]*\]", "", score)
    counts = re.findall(r"\b(\d+)\s*[-–:]\s*(\d+)\b", without_tiebreak)
    return " ".join(f"{won}-{lost}" for won, lost in counts)


def compatible_dates(matches, provider_date, low=-3, high=21):
    gap = (pd.to_datetime(matches[provider_date]) - pd.to_datetime(matches.tourney_start)).dt.days
    return matches.loc[gap.between(low, high)].copy()


def unique_links(frame, provider_id):
    return frame.loc[
        ~frame.draw_match_id.duplicated(keep=False) & ~frame[provider_id].duplicated(keep=False)
    ].copy()


def tennis(_, out):
    historical = ROOT / "research/bulk_history/tennis/v30.1"
    supplemental = ROOT / "research/bulk_stats/tennis/data"
    draws = []
    fields = [
        "match_id",
        "tour",
        "season",
        "tournament",
        "tourney_start",
        "stage",
        "outcome",
        "winner_name",
        "loser_name",
        "winner_wiki",
        "loser_wiki",
        "score",
        "source_url",
    ]
    for tour in ("ATP", "WTA"):
        data = pd.read_csv(
            historical / f"MATCHES_{tour}.csv", usecols=fields, dtype=str, keep_default_na=False
        )
        data = data[data.season.eq("2021") & data.stage.eq("main") & data.outcome.eq("COMPLETED")].copy()
        for side in ("winner", "loser"):
            name = data[f"{side}_name"]
            article = data[f"{side}_wiki"].str.replace(r"\s*\([^)]*\)$", "", regex=True)
            data[f"{side}_key"] = article.where(article.ne(""), name).map(player_key)
        data["score_key"] = data.score.map(set_score)
        draws.append(data.rename(columns={"match_id": "draw_match_id", "source_url": "draw_source_url"}))
    draw = pd.concat(draws, ignore_index=True)
    draw = draw[draw.score_key.ne("") & draw.winner_key.ne("") & draw.loser_key.ne("")]
    keys = ["tour", "winner_key", "loser_key", "score_key"]

    reference = pd.read_csv(supplemental / "matches.csv.gz", dtype=str, keep_default_na=False)
    names = pd.read_csv(supplemental / "players.csv", dtype=str, keep_default_na=False).set_index(
        "player_id"
    )["name"]
    reference = reference[reference.season.eq("2021") & reference.status.eq("completed")].copy()
    reference = reference.rename(
        columns={
            "match_id": "fixture_source_id",
            "date": "reported_match_date",
            "source_url": "fixture_source_url",
        }
    )
    for side in ("winner", "loser"):
        reference[f"{side}_key"] = reference[f"{side}_id"].map(names).fillna("").map(player_key)
    reference["score_key"] = reference.score.map(set_score)
    reference = reference[reference.reported_match_date.str.fullmatch(r"2021-\d{2}-\d{2}")]
    joined = draw.merge(
        reference[keys + ["reported_match_date", "fixture_source_id", "fixture_source_url"]],
        on=keys,
        validate="many_to_many",
    )
    dated = unique_links(compatible_dates(joined, "reported_match_date"), "fixture_source_id")
    date_columns = [
        "draw_match_id",
        "tour",
        "season",
        "tournament",
        "tourney_start",
        "winner_name",
        "loser_name",
        "score",
        "reported_match_date",
        "fixture_source_id",
        "fixture_source_url",
        "draw_source_url",
    ]
    charted = pd.read_csv(historical / "MATCH_STATS.csv", dtype=str, keep_default_na=False)
    charted = charted[charted.season.eq("2021") & charted.matched_match_id.ne("")]
    chart_dates = charted.groupby("matched_match_id").match_date.agg(
        lambda values: "|".join(sorted(set(values)))
    )
    dated["charting_match_date"] = dated.draw_match_id.map(chart_dates).fillna("")
    dated["date_conflict"] = dated.charting_match_date.ne("") & dated.charting_match_date.ne(
        dated.reported_match_date
    )
    write_table(out, "MATCH_DATE_LINKS", dated[date_columns + ["charting_match_date", "date_conflict"]])
    good = dated.loc[~dated.date_conflict]

    stat_links = []
    for tour, filename in (("ATP", "2021.csv"), ("WTA", "2021_wta.csv")):
        compiled = pd.read_csv(LOCAL / "tennis/tables" / filename, dtype=str, keep_default_na=False)
        compiled["tour"] = tour
        compiled["compilation_match_id"] = tour + ":" + compiled.tourney_id + ":" + compiled.match_num
        compiled["compilation_tourney_date"] = pd.to_datetime(
            compiled.tourney_date, format="%Y%m%d", errors="coerce"
        ).dt.strftime("%Y-%m-%d")
        compiled["score_key"] = compiled.score.map(set_score)
        for side in ("winner", "loser"):
            compiled[f"{side}_key"] = compiled[f"{side}_name"].map(player_key)
        metrics = ["minutes", *[column for column in compiled if column.startswith(("w_", "l_"))]]
        fields = [*keys, "compilation_match_id", "compilation_tourney_date", *metrics]
        joined_stats = draw.merge(compiled[fields], on=keys, validate="many_to_many")
        matches = unique_links(
            compatible_dates(joined_stats, "compilation_tourney_date", low=-7, high=7), "compilation_match_id"
        )
        matches["compilation_source_url"] = TENNIS + filename
        stat_links.append(
            matches[
                [
                    "draw_match_id",
                    "tour",
                    "compilation_match_id",
                    "compilation_tourney_date",
                    "compilation_source_url",
                    *metrics,
                ]
            ]
        )
    linked_stats = pd.concat(stat_links, ignore_index=True)
    write_table(out, "COMPILED_STAT_LINKS", linked_stats)
    return {
        "completed_main_draw_by_tour": draw.groupby("tour").size().to_dict(),
        "unique_date_links_by_tour": dated.groupby("tour").size().to_dict(),
        "usable_date_links_by_tour": good.groupby("tour").size().to_dict(),
        "date_conflicts": int(dated.date_conflict.sum()),
        "charted_corroborations": int(good.charting_match_date.ne("").sum()),
        "unique_compiled_stat_links_by_tour": linked_stats.groupby("tour").size().to_dict(),
        "with_both_service_point_totals_by_tour": linked_stats.loc[
            linked_stats.w_svpt.ne("") & linked_stats.l_svpt.ne("")
        ]
        .groupby("tour")
        .size()
        .to_dict(),
    }


def elite(capture, out):
    rows = []
    for season in ("2020-2021", "2021-2022"):
        url = f"https://treizemondial.fr/calendrier-et-resultats-elite-1-{season}/"
        body = capture.get(url, "elite")
        if not body:
            raise ValueError(f"No source body for {url}")
        for schedule in BeautifulSoup(body, "html.parser").select("article table"):
            match_date = None
            for row in schedule.select("tr"):
                cells = row.find_all("td", recursive=False)
                labels = [cell.get_text(" ", strip=True) for cell in cells]
                if len(labels) == 1:
                    heading = re.fullmatch(r"\w+ (\d{1,2})(?:ER)? (\w+) (\d{4})", labels[0].upper())
                    match_date = None
                    if heading:
                        day, month, year = heading.groups()
                        match_date = date(int(year), FRENCH_MONTHS.index(month) + 1, int(day))
                if len(labels) != 3 or not match_date:
                    continue
                score = re.match(r"^(\d+)\s*[-–]\s*(\d+)\b", labels[1])
                if not score:
                    continue
                match_url = cells[1].find("a", href=True)["href"]
                phase = re.search(r"-(journee-\d+|barrage|demi-finale|finale)-elite-1-", match_url)
                if phase is None:
                    raise ValueError(f"Unrecognized phase in {match_url}")
                round_label = phase[1]
                rows.append(
                    {
                        "season": f"{season[:4]}-{season[-2:]}",
                        "match_date": match_date.isoformat(),
                        "home_team": labels[0],
                        "away_team": labels[2],
                        "home_code": ELITE_TEAMS[labels[0]],
                        "away_code": ELITE_TEAMS[labels[2]],
                        "home_score": int(score[1]),
                        "away_score": int(score[2]),
                        "phase": "regular" if round_label.startswith("journee-") else round_label,
                        "round": round_label,
                        "source_url": url,
                        "source_match_url": match_url,
                    }
                )

    fixtures = pd.DataFrame(rows)
    fixtures = fixtures[fixtures.season.eq("2020-21") | fixtures.match_date.str.startswith("2021-")].copy()
    if fixtures.source_match_url.duplicated().any():
        raise ValueError("Duplicate fixture in Treize Mondial results")
    held = pd.read_csv(LOCAL / "elite_one/tables/REGULAR_SEASON_RESULTS.csv")
    codes = held.game_id.str.replace("É", "E").str.split(":", expand=True)
    held["home_code"], held["away_code"] = codes[2], codes[3]
    held = held.rename(columns={"home_score": "held_home_score", "away_score": "held_away_score"})
    regular = fixtures.phase.eq("regular") & fixtures.season.eq("2020-21")
    crosswalk = fixtures.loc[regular].merge(
        held[["game_id", "home_code", "away_code", "held_home_score", "held_away_score"]],
        on=["home_code", "away_code"],
        how="outer",
        validate="one_to_one",
        indicator=True,
    )
    equal_scores = crosswalk.home_score.eq(crosswalk.held_home_score) & crosswalk.away_score.eq(
        crosswalk.held_away_score
    )
    crosswalk["link_status"] = crosswalk._merge.map(
        {"left_only": "SOURCE_ONLY", "right_only": "HELD_ONLY", "both": "SCORE_CONFLICT"}
    ).astype(str)
    crosswalk.loc[equal_scores, "link_status"] = "EXACT_SCORE"
    write_table(out, "FIXTURES", fixtures)
    write_table(out, "REGULAR_SEASON_CROSSWALK", crosswalk.drop(columns="_merge"))
    return {
        "fixtures_by_season": fixtures.groupby("season").size().to_dict(),
        "calendar_2021_fixtures": int(fixtures.match_date.str.startswith("2021-").sum()),
        "crosswalk": crosswalk.link_status.value_counts().to_dict(),
        "2020_21_playoffs": int((~fixtures.phase.eq("regular") & fixtures.season.eq("2020-21")).sum()),
    }


def elite_boxes(capture, out):
    fixture_file = capture.folder.with_name("elite") / "tables/FIXTURES.csv"
    fixtures = pd.read_csv(fixture_file, dtype={"match_date": str})
    rows, attempts = [], []
    for fixture in fixtures.itertuples(index=False):
        url = fixture.source_match_url
        body = capture.get(url, "Treize Mondial player scoring and lineup")
        status = "BODY_NOT_HELD"
        if body:
            tables = [
                t for t in BeautifulSoup(body, "html.parser").select("article table") if t.select("tr.lineup")
            ]
            status = "NO_TWO_LINEUPS"
            headings = [table.find_previous("h4") for table in tables]
            team_names = [heading.get_text(" ", strip=True) if heading else "" for heading in headings]
            expected = [ELITE_BOX_NAMES[fixture.home_code], ELITE_BOX_NAMES[fixture.away_code]]
            if len(tables) == 2 and team_names != expected:
                status = "LINEUP_TEAMS_UNMATCHED"
            if team_names == expected:
                by_team = []
                for side, table in zip(("home", "away"), tables, strict=True):
                    players = []
                    for tr in table.select("tr.lineup"):
                        names = tr.select("td.data-name")
                        if len(names) != 1 or not names[0].get_text(strip=True):
                            continue
                        keys = ("number", "position", "t", "c", "p", "dg")
                        cells = [tr.select_one(f"td.data-{key}") for key in keys]
                        if any(cell is None for cell in cells):
                            continue
                        number, position, tries, conversions, penalties, drops = [
                            cell.get_text(strip=True) for cell in cells
                        ]
                        anchor = names[0].find("a", href=True)
                        players.append(
                            {
                                "source_match_url": url,
                                "season": fixture.season,
                                "match_date": fixture.match_date,
                                "side": side,
                                "team_code": getattr(fixture, f"{side}_code"),
                                "number": number,
                                "player": names[0].get_text(" ", strip=True),
                                "position": position,
                                "player_source_url": anchor["href"] if anchor else "",
                                "tries": tries,
                                "conversions": conversions,
                                "penalty_goals": penalties,
                                "drop_goals": drops,
                            }
                        )
                    by_team.append(players)
                if all(by_team):
                    scoring = {"tries": 4, "conversions": 2, "penalty_goals": 2, "drop_goals": 1}
                    reconciled = []
                    for team, target in zip(by_team, (fixture.home_score, fixture.away_score), strict=True):
                        if all(item[key].isdigit() for item in team for key in scoring):
                            reconciled.append(
                                sum(int(item[key]) * v for item in team for key, v in scoring.items())
                                == target
                            )
                        rows.extend(team)
                    status = "SCORING_RECONCILED" if reconciled == [True, True] else "SCORING_UNVERIFIED"
        attempts.append(
            {
                "source_match_url": url,
                "match_date": fixture.match_date,
                "season": fixture.season,
                "status": status,
            }
        )
    coverage = pd.DataFrame(attempts)
    write_table(out, "COVERAGE", coverage)
    if rows:
        write_table(out, "PLAYER_SCORING", pd.DataFrame(rows))
    return {
        "fixtures": len(attempts),
        "coverage": coverage.status.value_counts().to_dict(),
        "coverage_by_season": coverage.groupby(["season", "status"])
        .size()
        .unstack(fill_value=0)
        .to_dict("index"),
        "player_rows": len(rows),
    }


def nba(capture, out):
    base = "https://raw.githubusercontent.com/NocturneBear/NBA-Data-2010-2024/main/"
    files = ["play_off_box_scores_2010_2024.csv"]
    files.extend(f"regular_season_box_scores_2010_2024_part_{n}.csv" for n in range(1, 4))
    frames = []
    for filename in files:
        url = base + filename
        raw = table(capture.require(url, "NBA published player boxes"))
        eligible = raw.season_year.eq("2020-21") | raw.game_date.between(*WINDOW)
        frame = raw.loc[eligible].rename(columns={"teamId": "team_id", "personId": "player_id"}).copy()
        frame["game_id"] = "nba:" + frame.pop("gameId").str.zfill(10)
        frame["source_url"] = url
        frames.append(frame)
    boxes = pd.concat(frames, ignore_index=True)
    identity = ["game_id", "team_id", "player_id"]
    if boxes.duplicated(identity).any():
        raise ValueError("Duplicate NBA player and team key in alternate source")

    directory = ROOT / "research/bulk_history/basketball/v30.1"
    fields = [
        "competition",
        "game_id",
        "date",
        "season",
        "phase",
        "home_team_id",
        "away_team_id",
        "home_pts",
        "away_pts",
    ]
    held = pd.read_csv(directory / "GAMES.csv", usecols=fields, dtype=str, keep_default_na=False)
    target = held.competition.eq("Basketball/NBA") & (held.season.eq("2020-21") | held.date.between(*WINDOW))
    spine = held.loc[target, fields[1:]].copy()

    points = (
        boxes.assign(points=pd.to_numeric(boxes.points))
        .groupby(["game_id", "team_id"])
        .points.sum()
        .reset_index()
    )
    dates = boxes.groupby("game_id").game_date.agg(lambda values: "|".join(sorted(set(values))))
    teams = points.groupby("game_id").team_id.nunique()
    points = points.set_index(["game_id", "team_id"]).points.to_dict()
    spine["source_date"] = spine.game_id.map(dates).fillna("")
    for side in ("home", "away"):
        spine[f"{side}_player_points"] = [
            points.get(key) for key in zip(spine.game_id, spine[f"{side}_team_id"])
        ]
    exact_score = (
        spine.home_player_points.eq(pd.to_numeric(spine.home_pts))
        & spine.away_player_points.eq(pd.to_numeric(spine.away_pts))
        & spine.game_id.map(teams).eq(2)
    )
    verified = spine.source_date.eq(spine.date) & exact_score
    spine["source_status"] = "DATE_TEAM_OR_SCORE_CONFLICT"
    spine.loc[spine.source_date.eq(""), "source_status"] = "SOURCE_MISSING"
    spine.loc[verified, "source_status"] = "RECONCILED"

    checked = boxes[boxes.game_id.isin(spine.loc[verified, "game_id"])].copy()
    prior = pd.read_csv(
        directory / "PLAYER_GAME_STATS_NBA.csv", usecols=identity, dtype=str, keep_default_na=False
    )
    known = pd.MultiIndex.from_frame(prior[identity])
    checked["new_player_game_key"] = ~pd.MultiIndex.from_frame(checked[identity]).isin(known)
    write_table(out, "PLAYER_BOXES", checked)
    write_table(out, "GAME_CROSSWALK", spine)
    held_games = set(prior.game_id)
    return {
        "source_rows": len(boxes),
        "source_games_outside_spine": int((~dates.index.isin(spine.game_id)).sum()),
        "reconciled_player_rows": len(checked),
        "new_player_game_keys": int(checked.new_player_game_key.sum()),
        "games_reconciled_without_prior_player_rows": int((verified & ~spine.game_id.isin(held_games)).sum()),
        "2020_21": spine.loc[spine.season.eq("2020-21"), "source_status"].value_counts().to_dict(),
        "calendar_2021": spine.loc[spine.date.between(*WINDOW), "source_status"].value_counts().to_dict(),
        "combined_by_phase": spine.groupby(["phase", "source_status"])
        .size()
        .unstack(fill_value=0)
        .to_dict("index"),
    }


def nba_playin(capture, out):
    crosswalk = capture.folder.with_name("nba2") / "tables/GAME_CROSSWALK.csv"
    games = pd.read_csv(crosswalk, dtype=str, keep_default_na=False)
    games = games[games.phase.eq("play-in") & games.source_status.eq("SOURCE_MISSING")]
    coverage, players = [], []
    for game in games.itertuples(index=False):
        url = pbp_game_url(game.game_id.removeprefix("nba:"))
        raw = capture.get(url, "PBP Stats NBA play-in player box")
        status = "BODY_NOT_HELD"
        count = 0
        if raw:
            data = json.loads(raw)
            box = []
            matches = data.get("date") == game.date
            for side in ("home", "away"):
                team_id = getattr(game, f"{side}_team_id")
                matches &= str(data.get(f"{side}_team_id")) == team_id
                stats = data.get("stats", {}).get(side.title(), {}).get("FullGame", [])
                team_rows = [row for row in stats if row.get("EntityId") not in (None, "", "0", 0)]
                counts = [_pbp_box(row) for row in team_rows]
                matches &= bool(counts) and sum(row["pts"] for row in counts) == int(
                    float(getattr(game, f"{side}_pts"))
                )
                for row, stats in zip(team_rows, counts, strict=True):
                    box.append(
                        {
                            "game_id": game.game_id,
                            "date": game.date,
                            "team_id": team_id,
                            "player_id": row["EntityId"],
                            "player": row["Name"],
                            "source_url": url,
                            "off_poss": row.get("OffPoss", ""),
                            "def_poss": row.get("DefPoss", ""),
                            **stats,
                        }
                    )
            status = "DATE_TEAM_OR_SCORE_CONFLICT"
            if matches:
                count = len(box)
                players.extend(box)
                status = "RECONCILED"
        coverage.append(
            {"game_id": game.game_id, "source_url": url, "source_status": status, "player_rows": count}
        )
    frame = pd.DataFrame(coverage)
    write_table(out, "GAME_CROSSWALK", frame)
    if players:
        boxes = pd.DataFrame(players)
        if boxes.duplicated(["game_id", "team_id", "player_id"]).any():
            raise ValueError("Duplicate NBA play-in player key")
        write_table(out, "PLAYER_BOXES", boxes)
    return {
        "fixtures": len(frame),
        "coverage": frame.source_status.value_counts().to_dict(),
        "player_rows": len(players),
    }


def top14(capture, out):
    team_names = {
        "ASM Clermont Auvergne": "Clermont",
        "Aviron Bayonnais": "Bayonne",
        "Biarritz Olympique": "Biarritz",
        "CA Brive": "Brive",
        "Castres Olympique": "Castres",
        "LOU Rugby": "Lyon",
        "Montpellier Hérault Rugby": "Montpellier",
        "RC Toulon": "Toulon",
        "Racing 92": "Racing",
        "SU Agen": "Agen",
        "Section Paloise": "Pau",
        "Stade Français Paris": "Paris",
        "Stade Rochelais": "La Rochelle",
        "Stade Toulousain": "Toulouse",
        "Union Bordeaux-Bègles": "Bordeaux Bègles",
        "USAP Perpignan": "Perpignan",
    }
    phases = {
        "Access match": "Relegation playoff",
        "Quarter-final": "Semi-final Qualifiers",
        "Semi-final": "Semi-finals",
        "Final": "Final",
    }
    rows = []
    for season in (2020, 2021):
        url = f"https://www.rugbyallgames.com/matchs?competition=top-14&saison={season}-{season + 1}"
        soup = BeautifulSoup(capture.require(url, "Rugby All Games dated fixtures"), "html.parser")
        for match in soup.select("div[role=group][aria-label]"):
            match_result = re.fullmatch(
                r"(.+) (\d+), (.+) (\d+), ([^,]+), (\d{2})/(\d{2})", match["aria-label"]
            )
            if not match_result:
                raise ValueError(f"Unrecognized Top 14 result {match['aria-label']}")
            home, hs, away, aws, phase, day, month = match_result.groups()
            match_date = date(season + (int(month) < 8), int(month), int(day)).isoformat()
            if season == 2021 and match_date > WINDOW[1]:
                continue
            round_name = f"Journée {phase[1:]}" if re.fullmatch(r"R\d+", phase) else phases[phase]
            rows.append(
                {
                    "season_start": season,
                    "round": round_name,
                    "home_team": team_names[home],
                    "away_team": team_names[away],
                    "reported_match_date": match_date,
                    "source_home_score": int(hs),
                    "source_away_score": int(aws),
                    "source_url": url,
                }
            )
    fixtures = pd.DataFrame(rows)
    held = pd.read_csv(LOCAL / "union/tables/GAMES.csv")
    held = held.loc[held.competition.eq("Rugby Union/Top 14") & held.season.eq("2020–21")].copy()
    for side in ("home_team", "away_team"):
        held[side] = held[side].replace(
            {"La rochelle": "La Rochelle", "Racing 92": "Racing", "Stade Français Paris": "Paris"}
        )
    keys = ["round", "home_team", "away_team"]
    joined = held[[*keys, "game_id", "date", "date_precision", "home_score", "away_score"]].merge(
        fixtures.loc[fixtures.season_start.eq(2020)],
        on=keys,
        how="outer",
        validate="one_to_one",
        indicator=True,
    )
    agrees = joined.home_score.eq(joined.source_home_score) & joined.away_score.eq(joined.source_away_score)
    joined["link_status"] = joined._merge.map(
        {"left_only": "HELD_ONLY", "right_only": "SOURCE_ONLY", "both": "SCORE_CONFLICT"}
    ).astype(str)
    joined.loc[agrees, "link_status"] = "EXACT_SCORE"
    write_table(out, "DATED_RESULTS", fixtures)
    write_table(out, "CROSSWALK", joined.drop(columns="_merge"))
    return {
        "fixtures_by_season_start": fixtures.groupby("season_start").size().to_dict(),
        "calendar_2021_fixtures": int(fixtures.reported_match_date.between(*WINDOW).sum()),
        "crosswalk": joined.link_status.value_counts().to_dict(),
        "sequencing_dates_recovered": int((agrees & joined.date_precision.eq("first day of round")).sum()),
    }


def aflw_carlton(capture, out):
    """Link Carlton's club archive to the held AFLW fixtures and retain reported stats."""
    url = "https://www.blueseum.org/games/2021-aflw-round-1-carlton-vs-collingwood"
    held = pd.read_csv(
        LOCAL.parent / "afl/tables/WIKI_MATCHES.csv",
        usecols=[
            "competition",
            "season",
            "game_id",
            "date",
            "home_team",
            "away_team",
            "home_points",
            "away_points",
            "home_goals",
            "away_goals",
            "home_behinds",
            "away_behinds",
        ],
        low_memory=False,
    )
    carlton = held.home_team.eq("Carlton") | held.away_team.eq("Carlton")
    held = held.loc[
        held.competition.eq("Australian Football/AFLW") & held.season.astype(str).eq("2021") & carlton
    ]
    aliases = {
        "gws": "Greater Western Sydney",
        "gws giants": "Greater Western Sydney",
        "gold coast suns": "Gold Coast",
        "geelong cats": "Geelong",
    }
    played, players, seen = [], [], set()
    while url and url not in seen:
        seen.add(url)
        soup = BeautifulSoup(capture.require(url, "Blueseum Carlton AFLW match sheets"), "html.parser")
        label = soup.find("span", string="Date")
        date_text = label.find_next_sibling("span").get_text(strip=True).partition(" · ")[2]
        match_date = pd.Timestamp(date_text).date().isoformat()
        score_table = next(
            t for t in soup.select("table") if t.select_one("th").get_text(strip=True) == "Team"
        )
        teams = []
        for row in score_table.select("tbody tr"):
            team = row.select_one("th[scope=row]").get_text(strip=True)
            teams.append((aliases.get(team.casefold(), team), int(row.select("td")[-1].get_text(strip=True))))
        (home, hs), (away, aws) = teams
        linked = held.loc[
            held.date.eq(match_date)
            & held.home_team.eq(home)
            & held.away_team.eq(away)
            & held.home_points.eq(hs)
            & held.away_points.eq(aws)
        ]
        game_id = linked.game_id.iat[0] if len(linked) == 1 else ""
        status = "FIXTURE_UNMATCHED"
        count = 0
        if game_id:
            status = "NO_PLAYER_TABLE"
            stat_table = next(
                (t for t in soup.select("table") if t.select_one('th[title="Percentage Time on Ground"]')),
                None,
            )
            if stat_table:
                names = [
                    re.sub(r"[^a-z0-9]+", "_", cell["title"].lower())
                    for cell in stat_table.select("th[title]")
                ][1:]
                entries = []
                for row in stat_table.select("tbody tr"):
                    anchor = row.select_one('a[href^="/players/"]')
                    if anchor is None:
                        continue
                    number, _, *metrics = [cell.get_text(" ", strip=True) for cell in row.select("td")]
                    values = {
                        name: value if value != "-" else ""
                        for name, value in zip(names, metrics, strict=True)
                    }
                    entries.append(
                        {
                            "game_id": game_id,
                            "date": match_date,
                            "team": "Carlton",
                            "number": number,
                            "player": anchor.get_text(" ", strip=True),
                            "player_source_url": urljoin(url, anchor["href"]),
                            "source_url": url,
                            **values,
                        }
                    )
                status = "PLAYER_TOTALS_UNVERIFIED"
                if entries:
                    side = "home" if home == "Carlton" else "away"
                    goals = sum(int(item["goals"]) for item in entries)
                    behinds = sum(int(item["behinds"]) for item in entries)
                    # Team behinds may include scores that have no individual player credited.
                    if (
                        goals == linked[f"{side}_goals"].iat[0]
                        and behinds <= linked[f"{side}_behinds"].iat[0]
                    ):
                        status = "PLAYER_SCORING_RECONCILED"
                    players.extend(entries)
                    count = len(entries)
        played.append(
            {
                "game_id": game_id,
                "date": match_date,
                "home": home,
                "away": away,
                "status": status,
                "source_url": url,
                "player_rows": count,
            }
        )
        following = next(
            (
                a
                for a in soup.select('a[href^="/games/2021-aflw-round-"]')
                if a.get_text(" ", strip=True).startswith("Next game")
            ),
            None,
        )
        url = urljoin(url, following["href"]) if following else ""
    coverage = pd.DataFrame(played)
    write_table(out, "COVERAGE", coverage)
    if players:
        boxes = pd.DataFrame(players)
        if boxes.duplicated(["game_id", "player_source_url"]).any():
            raise ValueError("Duplicate Carlton AFLW player key")
        write_table(out, "CARLTON_PLAYER_BOXES", boxes)
    return {
        "carlton_2021_fixtures_held": len(held),
        "source_pages": len(coverage),
        "coverage": coverage.status.value_counts().to_dict(),
        "player_rows": len(players),
    }


def soccer(capture, out):
    aliases = {
        "DSC Arminia Bielefeld": "Arminia Bielefeld",
        "TSG Hoffenheim": "TSG 1899 Hoffenheim",
        "SpVgg Greuther Fürth": "SpVgg Greuther Fürth 1903",
        "VfL Bochum": "VfL Bochum 1848",
    }
    rows = []
    for start in (2020, 2021):
        url = f"https://api.openligadb.de/getmatchdata/bl1/{start}"
        for match in json.loads(capture.require(url, "OpenLigaDB Bundesliga half-time scores")):
            if not match["matchIsFinished"]:
                continue
            results = {
                result["resultTypeID"]: (result["pointsTeam1"], result["pointsTeam2"])
                for result in match["matchResults"]
            }
            if 1 not in results or 2 not in results:
                continue
            home, away = [match[key]["teamName"] for key in ("team1", "team2")]
            rows.append(
                {
                    "season": f"{start}-{(start + 1) % 100:02d}",
                    "date": match["matchDateTime"][:10],
                    "home": aliases.get(home, home),
                    "away": aliases.get(away, away),
                    "ft_home": results[2][0],
                    "ft_away": results[2][1],
                    "source_ht_home": results[1][0],
                    "source_ht_away": results[1][1],
                    "source_match_id": match["matchID"],
                    "source_url": url,
                }
            )
    fixtures = pd.DataFrame(rows)
    held = pd.read_csv(ROOT / "research/bulk_history/soccer/v30.1/MATCHES.csv", low_memory=False)
    keys = ["season", "date", "home", "away", "ft_home", "ft_away"]
    eligible = held.competition.eq("Soccer/Bundesliga") & (
        held.season.eq("2020-21") | held.date.between(*WINDOW)
    )
    linked = held.loc[eligible, ["match_id", *keys, "ht_home", "ht_away"]].merge(
        fixtures, on=keys, how="left", validate="one_to_one"
    )
    source_held = linked.source_match_id.notna()
    absent = linked.ht_home.isna() & linked.ht_away.isna()
    same = linked.ht_home.eq(linked.source_ht_home) & linked.ht_away.eq(linked.source_ht_away)
    linked["status"] = "NO_EXACT_FIXTURE_LINK"
    linked.loc[source_held, "status"] = "HALF_TIME_CONFLICT"
    linked.loc[source_held & absent, "status"] = "MISSING_HALF_TIME_RECOVERED"
    linked.loc[source_held & same, "status"] = "HALF_TIME_CONFIRMED"
    write_table(out, "BUNDESLIGA_HALF_TIME_CROSSWALK", linked)
    return {
        "scope": len(linked),
        "status": linked.status.value_counts().to_dict(),
        "2020_21": linked.loc[linked.season.eq("2020-21"), "status"].value_counts().to_dict(),
        "calendar_2021": linked.loc[linked.date.between(*WINDOW), "status"].value_counts().to_dict(),
    }


LANES = {
    "tennis": tennis,
    "elite": elite,
    "elite_boxes": elite_boxes,
    "nba2": nba,
    "nba_playin": nba_playin,
    "top14": top14,
    "soccer": soccer,
    "blueseum": aflw_carlton,
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lane", choices=LANES)
    parser.add_argument("--folder", type=Path, default=ALT)
    parser.add_argument("--offline", action="store_true")
    options = parser.parse_args()
    folder = (options.folder / options.lane).resolve()
    if folder.is_relative_to(ROOT):
        parser.error("Keep source files and row-level supplements outside the repository")
    result = LANES[options.lane](Capture(folder, options.offline), folder / "tables")
    atomic_write(folder / "summary.json", json.dumps(result, indent=2).encode())
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
