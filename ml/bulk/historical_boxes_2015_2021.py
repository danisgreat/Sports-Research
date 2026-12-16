"""Scope NBA and NHL public archive stats to calendar 2015–2021."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import zipfile

import pandas as pd

from . import cricket
from .backfill_2021 import Capture, atomic_write, write_cricket_deliveries, write_table
from .history_context_2015_2021 import HOME, selected, text_frame
from .ice_hockey import MP, PT
from .top20_2021 import AUDIT

NBA = "https://raw.githubusercontent.com/NocturneBear/NBA-Data-2010-2024/main/"
NBA_FILES = {
    "team": ("regular_season_totals_2010_2024.csv", "play_off_totals_2010_2024.csv"),
    "player": (
        *[f"regular_season_box_scores_2010_2024_part_{i}.csv" for i in range(1, 4)],
        "play_off_box_scores_2010_2024.csv",
    ),
}
MP_TEAMS = MP + "/careers/gameByGame/all_teams.csv"


def compressed(out, key, frame):
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{key}.csv.gz"
    scratch = out / f"{key}.part"
    frame.to_csv(
        scratch,
        compression={"method": "gzip", "compresslevel": 3, "mtime": 0},
        index=False,
        lineterminator="\n",
    )
    scratch.replace(path)


def nba(out, offline):
    cap = Capture(HOME / "nba", offline)
    frames = {}
    files = []
    for category, names in NBA_FILES.items():
        tables = []
        for filename in names:
            url = NBA + filename
            body = cap.get(url, "NBA historic team and player boxes")
            if not body:
                files.append(
                    {"archive": filename, "source_url": url, "status": "NOT_HELD"}
                )
                continue
            team = category == "team"
            dates = "GAME_DATE" if team else "game_date"
            id_column = "GAME_ID" if team else "gameId"
            data = selected(text_frame(io.BytesIO(body)), dates)
            data["game_id"] = data[id_column].str.zfill(10)
            data["source_url"] = url
            data["stage"] = "playoffs" if filename.startswith("play_off") else "regular"
            tables.append(data)
            files.append(
                {
                    "archive": filename,
                    "source_url": url,
                    "status": "HELD",
                    "rows": len(data),
                }
            )
        if tables:
            frames[category] = pd.concat(tables, ignore_index=True)
    write_table(out, "NBA_ARCHIVES", pd.DataFrame(files))
    if frames.keys() != NBA_FILES.keys():
        return
    teams, players = frames["team"], frames["player"]
    team_keys = ["game_id", "TEAM_ID"]
    if (
        teams.duplicated(team_keys).any()
        or players.duplicated(["game_id", "teamId", "personId"]).any()
    ):
        raise ValueError("NBA archive contains duplicate team or player game keys")
    player_scores = (
        players.assign(player_points=pd.to_numeric(players.points, errors="coerce"))
        .groupby(["game_id", "teamId"], as_index=False)
        .agg(
            sum_player_points=("player_points", lambda values: values.sum(min_count=1)),
            player_box_rows=("personId", "size"),
        )
    )
    cross = teams[
        team_keys + ["date", "TEAM_ABBREVIATION", "TEAM_NAME", "PTS", "source_url"]
    ].merge(
        player_scores.rename(columns={"teamId": "TEAM_ID"}),
        on=team_keys,
        how="outer",
        validate="one_to_one",
    )
    cross["score_check"] = "MISSING_TEAM_OR_PLAYER_BOX"
    both = cross.PTS.notna() & cross.sum_player_points.notna()
    match = pd.to_numeric(cross.PTS, errors="coerce").eq(cross.sum_player_points)
    cross.loc[both & match, "score_check"] = "PLAYER_TOTAL_EQUALS_TEAM_POINTS"
    cross.loc[both & ~match, "score_check"] = "POINTS_DISAGREE"
    write_table(out, "NBA_PLAYER_TEAM_RECONCILIATION", cross)
    for category, frame in frames.items():
        compressed(out, f"NBA_{category.upper()}_BOXES", frame)
    # A calculation is released only where the published components are present.
    attempts = teams[["FGM", "FG3M", "FGA", "FTA", "PTS"]].apply(
        pd.to_numeric, errors="coerce"
    )
    derived = teams[team_keys + ["date", "source_url"]].copy()
    derived["effective_field_goal_pct"] = (
        100
        * (attempts.FGM + 0.5 * attempts.FG3M)
        / attempts.FGA.where(attempts.FGA.gt(0))
    )
    possessions = attempts.FGA + 0.44 * attempts.FTA
    derived["true_shooting_pct_044"] = (
        100 * attempts.PTS / (2 * possessions.where(possessions.gt(0)))
    )
    write_table(out, "NBA_DERIVED_TEAM_SHOOTING", derived)
    print(
        f"NBA {len(teams)} team game rows, {len(players)} player box rows", flush=True
    )
    print(cross.score_check.value_counts().to_json(), flush=True)


def nhl(out, offline, *, seasons=range(2014, 2022), cache_home=HOME):
    team_cap = Capture(HOME / "moneypuck_teams", offline)
    player_cap = Capture(cache_home / "moneypuck_player", offline)
    teams_body = team_cap.get(MP_TEAMS, "MoneyPuck NHL team game stats")
    if not teams_body:
        return
    teams = selected(text_frame(io.BytesIO(teams_body)), "gameDate")
    teams["source_url"] = MP_TEAMS
    compressed(out, "NHL_TEAM_STATS", teams)
    dates = teams[["gameId", "date"]].drop_duplicates().set_index("gameId").date
    if not dates.index.is_unique:
        raise ValueError("MoneyPuck has multiple game dates for one ID")
    summary = [
        {
            "season_start": "",
            "table": "team",
            "rows": len(teams),
            "games": len(dates),
            "status": "HELD",
            "source_url": MP_TEAMS,
        }
    ]
    for year in seasons:
        for table, tail in (
            ("skaters", f"seasonPlayersSummary/skaters/{year}.zip"),
            ("goalies", f"seasonPlayersSummary/goalies/{year}.zip"),
            ("shots", f"shots_{year}.zip"),
        ):
            url = f"{PT}/{tail}"
            body = player_cap.get(url, "MoneyPuck NHL player game and shot data")
            receipt = {"season_start": year, "table": table, "source_url": url}
            if not body:
                summary.append({**receipt, "status": "NOT_HELD"})
                continue
            with (
                zipfile.ZipFile(io.BytesIO(body)) as zipped,
                zipped.open(zipped.namelist()[0]) as stream,
            ):
                data = text_frame(stream)
            missing_dates = 0
            if table == "shots":
                data["gameId"] = data.season + data.game_id.str.zfill(6)
                data["date"] = data.gameId.map(dates)
                missing_dates = int(data.date.isna().sum())
                # Rows outside the requested date window also have no assignment in this lookup.
                data = data.loc[data.date.notna()].copy()
            else:
                data = selected(data, "gameDate")
            data["source_url"] = url
            if not data.empty:
                compressed(out, f"NHL_{table.upper()}_{year}", data)
            summary.append(
                {
                    **receipt,
                    "status": "HELD",
                    "rows": len(data),
                    "games": data.gameId.nunique(),
                    "rows_outside_or_missing_date": missing_dates,
                }
            )
            print(f"NHL {year} {table} {len(data)} rows", flush=True)
    write_table(out, "NHL_ARCHIVES", pd.DataFrame(summary))


def build_cricket(out, offline):
    folder = HOME / "cricket"
    capture = Capture(folder, offline)
    source = cricket.Cache(folder)
    catalogue = text_frame(AUDIT / "top20_additions.csv")
    archives = dict(cricket.ARCHIVES)
    for row in catalogue.loc[catalogue.sport.eq("Cricket")].itertuples():
        archives.setdefault(row.source_lane, f"Cricket/{row.competition}")
    used = []
    for stem, competition in archives.items():
        url = f"{cricket.DOWNLOADS}{stem}_json.zip"
        if source.has(url):
            used.append((stem, competition))
            continue
        body = capture.get(url, competition)
        if body:
            sha = hashlib.sha256(body).hexdigest()
            source.index[url] = {"cache_file": f"raw/{sha}", "sha256": sha}
            used.append((stem, competition))
    for url in (cricket.PEOPLE, *cricket.INFO_PAGES):
        if source.has(url):
            continue
        body = capture.get(url, "Cricsheet archive documentation or people register")
        if body:
            sha = hashlib.sha256(body).hexdigest()
            source.index[url] = {"cache_file": f"raw/{sha}", "sha256": sha}
    source._save()
    if not used:
        raise ValueError("No historical Cricsheet archives held")
    scope = HOME / "cricket_tables"
    summary = cricket.build(
        source, scope, since="2015-01-01", until="2022-01-01", archives=tuple(used)
    )
    ledger = write_cricket_deliveries(source, scope / "MATCHES.csv", scope, tuple(used))
    output = {"normalized": summary, "delivery_reconciliation": ledger}
    atomic_write(scope / "summary.json", json.dumps(output, indent=2).encode())
    print(json.dumps(ledger), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    builds = {"nba": nba, "nhl": nhl, "cricket": build_cricket}
    parser.add_argument("sport", choices=tuple(builds))
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    builds[args.sport](HOME / "tables", args.offline)
