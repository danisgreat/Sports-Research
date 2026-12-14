"""Collect and verify specific calendar 2021 and 2020–21 supplements for local research."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import re
import time
import urllib.error
import urllib.parse
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd
from bs4 import BeautifulSoup

from ml import source_access

from . import basketball, cricket, private_missing_comps, rugby_union

ROOT = Path(__file__).resolve().parents[2]
LOCAL = Path.home() / "sports_private_data/backfill_2021"
NFL = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"
EUROLEAGUE = "https://675hoops.com/downloads/"
TENNIS = "https://stats.tennismylife.org/"
WINDOW = ("2021-01-01", "2021-12-31")


def atomic_write(path: Path, content: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        temporary.write(content)
    Path(temporary.name).replace(path)


class Capture:
    """Keep immutable, hash-checked bodies and receipts for each successful URL."""

    def __init__(self, folder: Path, offline: bool):
        self.folder = folder
        self.offline = offline
        self.last_request = None
        self.consecutive_failures = {}

    def get(self, url: str, dataset: str) -> bytes | None:
        key = hashlib.sha256(url.encode()).hexdigest()
        receipt_path = self.folder / "receipts" / f"{key}.json"
        receipt = json.loads(receipt_path.read_bytes()) if receipt_path.exists() else {}
        if receipt.get("sha256"):
            content = (self.folder / "raw" / receipt["sha256"]).read_bytes()
            if hashlib.sha256(content).hexdigest() != receipt["sha256"] or receipt["url"] != url:
                raise ValueError(f"Source receipt mismatch for {url}")
            return content
        host = urllib.parse.urlparse(url).netloc
        if self.offline or self.consecutive_failures.get(host, 0) >= 3:
            return None
        if self.last_request is not None:
            time.sleep(max(0, 1.2 - (time.monotonic() - self.last_request)))
        receipt = {
            "dataset": dataset,
            "url": url,
            "observed_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        try:
            content, resolved = source_access.fetch(url, timeout=45)
        except (OSError, source_access.SourceAccessError) as exc:
            receipt["error"] = str(exc)
            print(f"{url} {exc}", flush=True)
            content = None
            if not isinstance(exc, urllib.error.HTTPError) or exc.code in {403, 429} or exc.code >= 500:
                self.consecutive_failures[host] = self.consecutive_failures.get(host, 0) + 1
        finally:
            self.last_request = time.monotonic()
        if content is not None:
            self.consecutive_failures[host] = 0
            digest = hashlib.sha256(content).hexdigest()
            atomic_write(self.folder / "raw" / digest, content)
            receipt.update(sha256=digest, bytes=len(content), resolved_url=resolved)
        atomic_write(receipt_path, json.dumps(receipt, indent=2).encode())
        return content

    def require(self, url: str, dataset: str) -> bytes:
        content = self.get(url, dataset)
        if not content:
            raise ValueError(f"Missing source: {url}")
        return content

    def text(self, url: str) -> str | None:
        content = self.get(url, "Wikipedia season results")
        return content.decode("utf-8") if content else None


def table(content, **kwargs):
    return pd.read_csv(io.BytesIO(content), dtype=str, keep_default_na=False, **kwargs)


def write_table(out, name, frame):
    if frame.empty:
        raise ValueError(f"Empty data for {name}")
    atomic_write(out / f"{name}.csv", frame.to_csv(index=False, lineterminator="\n").encode())


def football(cache, out):
    source = table(cache.require(NFL, "NFL results"))
    # nflverse labels this cross-year season as 2020.
    eligible = source.gameday.between(*WINDOW) | source.season.eq("2020")
    completed = source.home_score.ne("") & source.away_score.ne("")
    columns = [
        "game_id",
        "old_game_id",
        "season",
        "game_type",
        "week",
        "gameday",
        "gametime",
        "home_team",
        "away_team",
        "home_score",
        "away_score",
        "overtime",
        "location",
        "stadium",
        "roof",
        "surface",
        "temp",
        "wind",
        "home_rest",
        "away_rest",
        "home_qb_id",
        "away_qb_id",
        "home_qb_name",
        "away_qb_name",
        "home_coach",
        "away_coach",
        "referee",
        "gsis",
        "espn",
    ]
    rows = source.loc[eligible & completed, columns].copy()
    rows["source_url"] = NFL
    if rows.game_id.duplicated().any():
        raise ValueError("NFL source game IDs are not unique")
    baseline = pd.read_csv(
        ROOT / "research/bulk_history/american_football/v30.1/GAMES.csv", dtype=str, usecols=["game_id"]
    )
    new = ~rows.game_id.isin(baseline.game_id)
    write_table(out, "NFL_GAMES", rows)
    write_table(out, "NFL_ADDITIONAL_GAMES", rows.loc[new])
    return {
        "games": len(rows),
        "season_2020": int(rows.season.eq("2020").sum()),
        "calendar_2021": int(rows.gameday.between(*WINDOW).sum()),
        "additional_calendar_2021": int((new & rows.gameday.between(*WINDOW)).sum()),
        "additional_games": int(new.sum()),
    }


def euroleague(cache, out):
    summary = {}
    season_frames = []
    for year in (2020, 2021):
        url = f"{EUROLEAGUE}euroleague-{year}.zip"
        frames = {}
        with zipfile.ZipFile(io.BytesIO(cache.require(url, "EuroLeague from 6.75 Analytics"))) as archive:
            for stem in ("games", "team_games", "player_box", "shots"):
                names = [
                    n
                    for n in archive.namelist()
                    if Path(n).name in {f"{stem}-{year}.csv", f"{stem}-{year}.csv.gz"}
                ]
                if len(names) != 1:
                    raise ValueError(f"Missing or ambiguous {stem} file in {url}")
                frames[stem] = table(
                    archive.read(names[0]), compression="gzip" if names[0].endswith(".gz") else None
                )
        game_id = next(
            (k for k in ("game_id", "game_code", "gamecode") if k in frames["games"].columns), None
        )
        if not game_id or frames["games"][game_id].duplicated().any():
            raise ValueError(f"Ambiguous game IDs for EuroLeague {year}")
        games = set(frames["games"][game_id])
        for name, frame in frames.items():
            if not set(frame[game_id]) <= games:
                raise ValueError(f"Unmatched EuroLeague game IDs in {name}")
            frame["source_url"] = url
            write_table(out, f"EUROLEAGUE_{year}_{name.upper()}", frame)
        season_frames.append(frames["games"])
        summary[year] = {
            name: {"rows": len(frame), "games": frame[game_id].nunique()} for name, frame in frames.items()
        }
    coverage = euroleague_reconciliation(pd.concat(season_frames), out)
    return {"seasons": summary, "historical_reconciliation": coverage}


def euroleague_reconciliation(provider, out):
    codes = {
        "ASV": ("LDLC ASVEL",),
        "BAR": ("Barcelona",),
        "BAY": ("Bayern Munich",),
        "BER": ("ALBA Berlin", "Alba Berlin"),
        "CSK": ("CSKA Moscow",),
        "CZV": ("Crvena zvezda mts",),
        "DYR": ("Zenit Saint Petersburg",),
        "EFS": ("Anadolu Efes",),
        "FBT": ("Fenerbahçe Beko",),
        "KBA": ("TD Systems Baskonia", "Bitci Baskonia"),
        "KHI": ("Khimki",),
        "MIL": ("AX Armani Exchange Milan", "A|X Armani Exchange Milan"),
        "MTA": ("Maccabi Tel Aviv",),
        "OLY": ("Olympiacos",),
        "PAO": ("Panathinaikos", "Panathinaikos OPAP"),
        "RMB": ("Real Madrid",),
        "VBC": ("Valencia Basket",),
        "ZAL": ("Žalgiris",),
        "MCO": ("AS Monaco",),
        "UNK": ("UNICS",),
    }
    aliases = {name: code for code, names in codes.items() for name in names}
    base = pd.read_csv(ROOT / "research/bulk_history/basketball/v30.1/GAMES.csv", dtype=str)
    base = base[base.competition.eq("Basketball/EuroLeague") & base.season.isin(provider.season_label)].copy()
    base = base.rename(columns={"season": "season_label"})
    base["home"] = base.home_team.map(aliases)
    base["away"] = base.away_team.map(aliases)
    keys = ["date", "home", "away", "season_label"]
    joined = provider.merge(
        base[keys + ["game_id", "home_pts", "away_pts"]],
        on=keys,
        how="outer",
        suffixes=("_supplement", "_main"),
        indicator=True,
    )
    paired = joined._merge.eq("both")
    score_ok = paired & joined.home_score.eq(joined.home_pts) & joined.away_score.eq(joined.away_pts)
    joined["score_agrees"] = score_ok
    joined["coverage"] = joined.pop("_merge")
    write_table(out, "FIXTURE_RECONCILIATION", joined)
    return {
        "matched_date_and_teams": int(paired.sum()),
        "scores_agree": int(score_ok.sum()),
        "unmatched_supplement_rows": int(joined.coverage.eq("left_only").sum()),
        "unmatched_main_rows": int(joined.coverage.eq("right_only").sum()),
    }


def tennis(cache, out):
    summary = {}
    for name in ("2021.csv", "2021_challenger.csv", "2021_wta.csv", "atp_quali/2021_atp_quali.csv"):
        url = urllib.parse.urljoin(TENNIS, "data/" + name)
        content = cache.get(url, "TennisMyLife 2021")
        if content is None:
            continue
        frame = table(content)
        if not {"tourney_date", "winner_name", "loser_name"} <= set(frame.columns):
            raise ValueError(f"Unexpected TennisMyLife headers in {name}")
        stem = name.removesuffix(".csv").replace("/", "_")
        write_table(out, stem, frame)
        serve = [key for key in ("w_svpt", "l_svpt") if key in frame]
        summary[name] = {
            "match_rows": len(frame),
            "both_have_serve_points": int(frame[serve].ne("").all(axis=1).sum()) if len(serve) == 2 else None,
            "date_basis": "tournament date"
            if "match_date" not in frame
            else "match_date available as separate field",
        }
    if not summary:
        raise ValueError("No TennisMyLife 2021 files recovered")
    return summary


def soccer(cache, out):
    counts = private_missing_comps.statsbomb_tournaments(
        cache, out, (("Soccer/UEFA Euro", "2020", 55, 43),), include_coverage=True
    )
    historical_path = LOCAL.parent / "missing_comps/tables/soccer_international_results.csv"
    if not counts["soccer_statsbomb_matches"] or not historical_path.is_file():
        return counts
    primary = pd.read_csv(out / "soccer_statsbomb_matches.csv", dtype=str)
    reference = pd.read_csv(historical_path, dtype=str)
    reference = reference[
        reference.tournament.eq("UEFA Euro") & reference.date.str.startswith("2021")
    ].rename(columns={"home_team": "home", "away_team": "away"})
    for frame in (primary, reference):
        frame["team_pair"] = ["|".join(sorted(teams)) for teams in zip(frame.home, frame.away)]
    matches = primary.merge(
        reference,
        on=["date", "team_pair"],
        how="outer",
        indicator=True,
        validate="one_to_one",
        suffixes=("_statsbomb", "_results"),
    )
    paired = matches._merge.eq("both")
    reversed_side = paired & matches.home_statsbomb.ne(matches.home_results)
    aligned_home = matches.home_score_results.where(~reversed_side, matches.away_score_results)
    aligned_away = matches.away_score_results.where(~reversed_side, matches.home_score_results)
    agrees = (
        paired & aligned_home.eq(matches.home_score_statsbomb) & aligned_away.eq(matches.away_score_statsbomb)
    )
    matches["score_agrees_after_side_alignment"] = agrees
    matches["neutral_listed_sides_differ"] = reversed_side
    matches["coverage"] = matches.pop("_merge")
    write_table(out, "FIXTURE_RECONCILIATION", matches)
    counts.update(
        matched_independent_results=int(paired.sum()),
        aligned_scores=int(agrees.sum()),
        reversed_listed_sides=int(reversed_side.sum()),
    )
    return counts


def union(cache, out):
    season = rugby_union._nh(2020)
    names = {
        "Premiership": [f"{season} Premiership Rugby"],
        "Top 14": [f"{season} Top 14 season"],
        "Pro D2": [f"{season} Rugby Pro D2 season"],
        "United Rugby Championship": [f"{season} Pro14"],
        "Champions Cup": [f"{season} European Rugby Champions Cup"],
        "Challenge Cup": [f"{season} European Rugby Challenge Cup"],
    }
    seeds = {f"Rugby Union/{key}": [(season, titles)] for key, titles in names.items()}
    french = {
        "Rugby Union/Top 14": [(season, ["Championnat de France de rugby à XV 2020-2021"])],
        "Rugby Union/Pro D2": [(season, ["Championnat de France de rugby à XV de Pro D2 2020-2021"])],
    }
    tables = rugby_union.build_wiki(cache, seeds=seeds, french_seeds=french)
    games = pd.DataFrame(tables["games"])
    if games.empty or games.game_id.duplicated().any():
        raise ValueError("No unambiguous 2020–21 rugby union fixtures")
    for key, rows in tables.items():
        if rows:
            write_table(out, key.upper(), pd.DataFrame(rows))
    return {
        key: {
            "games": len(group),
            "calendar_2021_by_recorded_date": int(group.date.between(*WINDOW).sum()),
            "exact_dates": int((group.date.ne("") & group.date_precision.fillna("").eq("")).sum()),
        }
        for key, group in games.groupby("competition")
    }


def wnba(cache, out):
    fixtures = pd.read_csv(ROOT / "research/bulk_history/basketball/v30.1/GAMES.csv", dtype=str)
    fixtures = fixtures[fixtures.competition.eq("Basketball/WNBA") & fixtures.season.eq("2021")]
    games, players, periods, attempts = [], [], [], []
    for game in fixtures.itertuples(index=False):
        gid = game.game_id.removeprefix("wnba:")
        url = basketball.pbp_game_url(gid)
        body = cache.get(url, "WNBA/PBP Stats")
        status = "NO_BODY"
        if body:
            response = json.loads(body)
            status = "FIXTURE_OR_BOX_MISMATCH"
            raw_teams = response.get("team_results", {})
            raw_players = response.get("stats", {})
            sides = (
                ("Home", game.home_team, game.home_team_id, game.home_pts),
                ("Away", game.away_team, game.away_team_id, game.away_pts),
            )
            verified = response.get("date") == game.date and all(
                str(response.get(side.lower() + "_team_id")) == str(team_id)
                and points == str(raw_teams.get(side, {}).get("FullGame", {}).get("Points"))
                and bool(raw_players.get(side, {}).get("FullGame"))
                for side, _, team_id, points in sides
            )
            if verified:
                status = "RECONCILED"
                base = {
                    "competition": game.competition,
                    "season": game.season,
                    "phase": game.phase,
                    "game_id": game.game_id,
                    "date": game.date,
                    "source_url": url,
                }
                games.append(
                    {
                        **base,
                        "home_team": game.home_team,
                        "away_team": game.away_team,
                        "home_pts": game.home_pts,
                        "away_pts": game.away_pts,
                    }
                )
                for side, team, team_id, _ in sides:
                    team_base = {**base, "side": side, "team": team, "team_id": team_id}
                    for period, entries in raw_players[side].items():
                        target = players if period == "FullGame" else periods
                        target.extend(
                            {**team_base, "period": period, **p}
                            for p in entries
                            if p.get("EntityId") not in (None, "", "0", 0)
                        )
        attempts.append({"game_id": game.game_id, "status": status, "source_url": url})
        if len(attempts) % 25 == 0:
            print(f"WNBA archives checked {len(attempts)}/{len(fixtures)}", flush=True)
    for name, rows in (
        ("GAMES", games),
        ("PLAYER_GAME_STATS", players),
        ("PLAYER_PERIOD_STATS", periods),
        ("ATTEMPTS", attempts),
    ):
        if rows:
            write_table(out, name, pd.DataFrame(rows))
    return {
        "held_fixtures": len(fixtures),
        "reconciled_games": len(games),
        "player_rows": len(players),
        "player_period_rows": len(periods),
    }


def cricket_deliveries(cache, out):
    """Extract the delivery records for the verified normalized match manifest."""
    original = cricket.Cache(Path.home() / "sports_bulk_cache/cricket")
    return write_cricket_deliveries(original, cache.folder.parent / "cricket/MATCHES.csv", out, cricket.ARCHIVES)


def write_cricket_deliveries(original, manifest_path, out, archives):
    normalized = pd.read_csv(manifest_path, dtype=str, keep_default_na=False)
    targets = {
        (comp, mid): int(innings)
        for comp, mid, innings in normalized[["competition", "match_id", "innings_count"]].itertuples(
            index=False, name=None
        )
    }
    observed = set()
    covered = set()
    total_rows = 0
    fields = (
        "competition",
        "match_id",
        "season",
        "date",
        "innings",
        "batting_team",
        "super_over",
        "over",
        "delivery_in_over",
        "batter",
        "batter_id",
        "non_striker",
        "non_striker_id",
        "bowler",
        "bowler_id",
        "runs_batter",
        "runs_extras",
        "runs_total",
        "legal",
        "source_url",
        "source_sha256",
        "delivery_json",
    )
    out.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=out, delete=False) as temporary:
        staging = Path(temporary.name)
    try:
        with gzip.open(staging, "wt", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(fields)
            for stem, competition in archives:
                url = f"{cricket.DOWNLOADS}{stem}_json.zip"
                body = original.read(url)
                if body is None:
                    raise ValueError(f"Cricket archive missing from checked cache: {url}")
                with zipfile.ZipFile(io.BytesIO(body)) as archive:
                    for match_id in sorted(key[1] for key in targets if key[0] == competition):
                        match = json.loads(archive.read(match_id + ".json"))
                        key = competition, match_id
                        info = match["info"]
                        people = cricket._ppl(info)
                        innings = match.get("innings", [])
                        if sum(not i.get("super_over") for i in innings) != targets[key] or key in observed:
                            raise ValueError(f"Cricket fixture mismatch: {key}")
                        observed.add(key)
                        for number, innings_data in enumerate(innings, 1):
                            for over in innings_data.get("overs", []):
                                for i, delivery in enumerate(over["deliveries"], 1):
                                    batter, other, bowler = (
                                        delivery[k] for k in ("batter", "non_striker", "bowler")
                                    )
                                    runs = delivery["runs"]
                                    extras = delivery.get("extras", {})
                                    writer.writerow(
                                        (
                                            competition,
                                            match_id,
                                            info["season"],
                                            info["dates"][0],
                                            number,
                                            innings_data["team"],
                                            bool(innings_data.get("super_over")),
                                            over["over"],
                                            i,
                                            batter,
                                            people.get(batter, ""),
                                            other,
                                            people.get(other, ""),
                                            bowler,
                                            people.get(bowler, ""),
                                            runs["batter"],
                                            runs["extras"],
                                            runs["total"],
                                            not any(k in extras for k in ("wides", "noballs")),
                                            url,
                                            original.index[url]["sha256"],
                                            json.dumps(delivery, separators=(",", ":")),
                                        )
                                    )
                                    covered.add(key)
                                    total_rows += 1
        if observed != set(targets) or not total_rows:
            raise ValueError("Delivery archive does not reconcile to the normalized match manifest")
        staging.replace(out / "DELIVERIES.csv.gz")
    finally:
        staging.unlink(missing_ok=True)
    return {"matches": len(observed), "matches_with_deliveries": len(covered), "delivery_rows": total_rows}


def nhl_playoffs(cache, out):
    mp = "https://moneypuck.com/moneypuck/playerData/"
    all_games = pd.read_csv(ROOT / "research/bulk_history/ice_hockey/v30.1/GAMES.csv", dtype=str)
    fixtures = all_games[
        all_games.competition.eq("Ice Hockey/NHL")
        & all_games.season.eq("2020-21")
        & all_games.stage.eq("playoffs")
    ]
    games = set(fixtures.game_id)
    summary = {}
    for kind in ("goalies", "skaters"):
        census = table(
            cache.require(f"{mp}seasonSummary/2020/playoffs/{kind}.csv", "MoneyPuck.com NHL playoffs")
        )
        counts = (
            census[census.situation.eq("all")]
            .groupby("playerId")
            .games_played.apply(lambda values: values.astype(int).sum())
            .to_dict()
        )
        frames, unresolved = [], []
        for index, (player, expected) in enumerate(counts.items(), 1):
            url = f"{mp}careers/gameByGame/playoffs/{kind}/{player}.csv"
            body = cache.get(url, "MoneyPuck.com NHL playoffs")
            actual = 0
            if body:
                records = table(body)
                current = records[records.gameId.isin(games) & records.playerId.eq(player)].copy()
                actual = current.loc[current.situation.eq("all"), "gameId"].nunique()
                if not current.empty:
                    current["source_url"] = url
                    frames.append(current)
            if actual != expected:
                unresolved.append(
                    {"player_id": player, "expected_games": expected, "held_games": actual, "source_url": url}
                )
            if index % 25 == 0:
                print(f"NHL playoff {kind} archive checks {index}/{len(counts)}", flush=True)
        if unresolved:
            write_table(out, kind.upper() + "_GAPS", pd.DataFrame(unresolved))
        elif (out / (kind.upper() + "_GAPS.csv")).is_file():
            atomic_write(
                out / (kind.upper() + "_GAPS.csv"), b"player_id,expected_games,held_games,source_url\n"
            )
        combined = pd.concat(frames, ignore_index=True)
        if combined.duplicated(["playerId", "gameId", "situation"]).any():
            raise ValueError(f"Duplicate NHL playoff player data in {kind}")
        write_table(out, kind.upper(), combined)
        summary[kind] = {
            "rows": len(combined),
            "covered_games": combined.gameId.nunique(),
            "held_fixtures": len(games),
            "players_with_count_mismatch": len(unresolved),
            "full_game_rows": int(combined.situation.eq("all").sum()),
            "expected_player_game_rows": int(sum(counts.values())),
        }
    return summary


def elite_one(cache, out):
    url = "https://fr.wikipedia.org/wiki/Championnat_de_France_de_rugby_%C3%A0_XIII_2020-2021"
    body = cache.require(url, "Wikipedia Elite 1")
    page = BeautifulSoup(body, "html.parser")
    tables = [
        t
        for t in page.find_all("table")
        if t.find("tr") and t.find("tr").get_text(" ", strip=True).startswith("Clubs ALB AVI CAR")
    ]
    if len(tables) != 1:
        raise ValueError("Cannot identify the Elite 1 home-away grid")
    grid = pd.read_html(io.StringIO(str(tables[0])))[0]
    clubs = grid.pop("Clubs").tolist()
    if len(clubs) != len(set(clubs)) or len(clubs) != len(grid.columns):
        raise ValueError("Invalid Elite 1 club grid")
    scores = []
    for home, row in enumerate(grid.itertuples(index=False, name=None)):
        for away, cell in enumerate(row):
            if home == away:
                continue
            pair = re.fullmatch(r"(\d+)\s*[-–]\s*(\d+)", str(cell))
            if not pair:
                continue
            scores.append(
                {
                    "competition": "Rugby League/Elite 1",
                    "season": "2020-21",
                    "game_id": f"elite1:2020-21:{grid.columns[home]}:{grid.columns[away]}",
                    "home_team": clubs[home],
                    "away_team": clubs[away],
                    "date": "",
                    "date_precision": "season only",
                    "home_score": int(pair[1]),
                    "away_score": int(pair[2]),
                    "source_url": url,
                }
            )
    write_table(out, "REGULAR_SEASON_RESULTS", pd.DataFrame(scores))
    return {"clubs": len(clubs), "regular_season_results": len(scores), "exact_game_dates": 0}


def aflw_season(cache, out):
    import rdata

    url = "https://raw.githubusercontent.com/dicook/mulgar/main/data/aflw.rda"
    data = rdata.conversion.convert(rdata.parser.parse_data(cache.require(url, "mulgar AFLW season sample")))
    frame = data["aflw"].copy()
    frame["season"] = 2021
    frame["grain"] = "season per-player averages"
    frame["source_url"] = url
    write_table(out, "PLAYER_SEASON_AVERAGES", frame)
    return {"player_season_rows": len(frame), "player_game_rows": 0}


NPB = "https://npb.jp/bis/eng/2021/"
NPB_TEAM_CODES = {
    "M": "Chiba Lotte Marines",
    "D": "Chunichi Dragons",
    "H": "Fukuoka SoftBank Hawks",
    "T": "Hanshin Tigers",
    "C": "Hiroshima Toyo Carp",
    "F": "Hokkaido Nippon-Ham Fighters",
    "B": "Orix Buffaloes",
    "L": "Saitama Seibu Lions",
    "E": "Tohoku Rakuten Golden Eagles",
    "S": "Tokyo Yakult Swallows",
    "DB": "Yokohama DeNA BayStars",
    "G": "Yomiuri Giants",
    "CL": "Central League All-Stars",
    "PL": "Pacific League All-Stars",
}
NPB_SHORT_CODES = {
    "lotte": "M",
    "chunichi": "D",
    "softbank": "H",
    "hanshin": "T",
    "hiroshima": "C",
    "nippon-ham": "F",
    "orix": "B",
    "seibu": "L",
    "rakuten": "E",
    "yakult": "S",
    "dena": "DB",
    "yomiuri": "G",
    "central league": "CL",
    "pacific league": "PL",
    "c.l.": "CL",
    "p.l.": "PL",
}


def npb_box_lines(page, game):
    by_side = {game[f"{side}_code"]: side for side in ("home", "away")}
    lines = []
    for tbl in page.find_all("table"):
        first = tbl.find("tr")
        if first is None or [c.get_text(" ", strip=True) for c in first.find_all("td", recursive=False)][
            -3:
        ] != ["R", "H", "E"]:
            continue
        for row in tbl.find_all("tr")[1:]:
            cells = [c.get_text(" ", strip=True) for c in row.find_all("td", recursive=False)]
            if len(cells) < 4:
                continue
            team = NPB_SHORT_CODES.get(cells[0].casefold())
            side = by_side.get(team)
            if not side or cells[-3] != game[f"{side}_score"]:
                continue
            values = [x for x in cells[1:-3] if x and x != "-"]
            parsed_runs = [re.fullmatch(r"(\d+)[xX]?", x) for x in values]
            if any(
                match is None and cell.upper() != "X" for match, cell in zip(parsed_runs, values, strict=True)
            ):
                continue
            if sum(int(match[1]) for match in parsed_runs if match) != int(cells[-3]):
                continue
            lines.append(
                {
                    **game,
                    "side": side,
                    "team_code": team,
                    "runs": cells[-3],
                    "hits": cells[-2],
                    "errors": cells[-1],
                    "innings_as_written": ",".join(values),
                }
            )
    return lines if len(lines) == 2 and {r["side"] for r in lines} == {"home", "away"} else []


def npb_reconciliation(official, out):
    """Reconcile duplicate and reversed-side legacy records through official dated fixtures."""
    legacy = pd.read_csv(ROOT / "research/bulk_history/baseball/v30.1/GAMES.csv", dtype=str)
    legacy = legacy[legacy.competition.eq("Baseball/NPB") & legacy.season.eq("2021")].copy()
    legacy[["home_team", "away_team"]] = legacy[["home_team", "away_team"]].replace(
        {"Orix": "Orix Buffaloes", "Yakult": "Tokyo Yakult Swallows"}
    )
    for frame in (official, legacy):
        frame["team_pair"] = ["|".join(sorted(teams)) for teams in zip(frame.home_team, frame.away_team)]
    keys = ["date", "team_pair"]
    if official.duplicated(keys).any():
        raise ValueError(
            "Multiple official games share a team-pair/date key. Reconcile doubleheaders separately."
        )
    legacy_count = legacy.groupby(keys).size().rename("legacy_rows")
    official = official.merge(legacy_count, on=keys, how="left", validate="one_to_one")
    joined = official.merge(
        legacy[keys + ["game_id", "home_team", "away_team", "home_score", "away_score"]],
        on=keys,
        how="outer",
        suffixes=("_official", "_legacy"),
        validate="one_to_many",
    )
    both = joined.game_id_official.notna() & joined.game_id_legacy.notna()
    reversed_side = both & joined.home_team_official.ne(joined.home_team_legacy)
    home_score = joined.home_score_legacy.where(~reversed_side, joined.away_score_legacy)
    away_score = joined.away_score_legacy.where(~reversed_side, joined.home_score_legacy)
    joined["score_agrees_after_alignment"] = (
        both & home_score.eq(joined.home_score_official) & away_score.eq(joined.away_score_official)
    )
    joined["legacy_side_reversed"] = reversed_side
    joined["status"] = "ALIGNED"
    joined.loc[both & ~joined.score_agrees_after_alignment, "status"] = "SCORE_DIFFERS"
    joined.loc[joined.game_id_official.isna(), "status"] = "LEGACY_ONLY"
    joined.loc[joined.game_id_legacy.isna(), "status"] = "OFFICIAL_ONLY"
    write_table(out, "RECONCILIATION", joined)
    return {
        "official_only_games": int(joined.status.eq("OFFICIAL_ONLY").sum()),
        "legacy_duplicate_rows": int(legacy.duplicated(keys).sum()),
        "legacy_rows_with_reversed_sides": int(reversed_side.sum()),
        "legacy_rows_with_score_disagreement": int(joined.status.eq("SCORE_DIFFERS").sum()),
    }


def npb(cache, out):
    games = {}
    for month in range(4, 12):
        url = f"{NPB}calendar/index_{month:02d}.html"
        body = cache.get(url, "NPB calendar")
        if not body:
            continue
        for link in BeautifulSoup(body, "html.parser").find_all("a", href=True):
            href = link["href"]
            match = re.fullmatch(r"/bis/eng/2021/games/(s(2021\d{4})\d+)\.html", href)
            score = re.fullmatch(r"(\w+)\s+(\d+)\s*-\s*(\d+)\s+(\w+)", link.get_text(" ", strip=True))
            if not (match and score):
                continue
            game_id, day = match.groups()
            game = {
                "competition": "Baseball/NPB",
                "season": "2021",
                "game_id": f"npb:{game_id}",
                "date": date.fromisoformat(day).isoformat(),
                "home_code": score[1],
                "away_code": score[4],
                "home_score": score[2],
                "away_score": score[3],
                "home_team": NPB_TEAM_CODES[score[1]],
                "away_team": NPB_TEAM_CODES[score[4]],
                "calendar_url": url,
                "source_url": urllib.parse.urljoin(NPB, href),
            }
            if game_id in games and any(
                games[game_id][k] != v for k, v in game.items() if k != "calendar_url"
            ):
                raise ValueError(f"Conflicting NPB results for {game_id}")
            games[game_id] = game
    write_table(out, "GAMES", pd.DataFrame(games.values()))
    reconciliation = npb_reconciliation(pd.DataFrame(games.values()), out)
    records = {"BATTING": [], "PITCHING": []}
    lines = []
    checked = []

    def checkpoint():
        for key, rows in records.items():
            if rows:
                write_table(out, key, pd.DataFrame(rows))
        if lines:
            write_table(out, "LINE_SCORES", pd.DataFrame(lines))
        attempts = pd.DataFrame(checked)
        write_table(out, "ATTEMPTS", attempts)
        return {
            "calendar_games": len(games),
            **reconciliation,
            "fixtures_considered": len(checked),
            "game_pages_held": int(attempts.status.ne("NO_BODY").sum()),
            "game_boxes_found": int(attempts.status.eq("BOX_FOUND").sum()),
            "confirmed_line_score_games": len(lines) // 2,
            **{key.lower() + "_rows": len(rows) for key, rows in records.items()},
        }

    for index, game in enumerate(games.values(), 1):
        url = game["source_url"]
        body = cache.get(url, "NPB game boxes")
        status = "NO_BODY"
        if body:
            status = "BOX_SCHEMA_UNMATCHED"
            page = BeautifulSoup(body, "html.parser")
            tables = {}
            box_teams = []
            for t in page.select("table.gmtbltop"):
                rows = [
                    [c.get_text(" ", strip=True) for c in row.find_all(["td", "th"], recursive=False)]
                    for row in t.find_all("tr")
                ]
                if not rows:
                    continue
                columns = rows[0][1:]
                if len(rows) == 2 and t.find("img"):
                    team = NPB_SHORT_CODES.get(t.get_text(" ", strip=True).casefold())
                    if team in {game["home_code"], game["away_code"]}:
                        box_teams.append(team)
                elif columns == ["AB", "H", "RBI", "BB", "HP", "SO"]:
                    tables.setdefault("BATTING", []).append((columns, rows[1:]))
                elif columns == ["IP", "", "BF", "H", "BB", "HB", "SO", "ER"]:
                    columns[1] = "IP_OUTS_PART"
                    tables.setdefault("PITCHING", []).append((columns, rows[1:]))
            valid_lines = npb_box_lines(page, game)
            if valid_lines:
                lines.extend(valid_lines)
            if (
                len(box_teams) == 2
                and set(box_teams) == {game["home_code"], game["away_code"]}
                and all(len(tables.get(key, [])) == 2 for key in records)
            ):
                extracted = {}
                for key, paired in tables.items():
                    extracted[key] = {}
                    for code, (columns, rows) in zip(box_teams, paired, strict=True):
                        side = "home" if code == game["home_code"] else "away"
                        parsed = []
                        for order, values in enumerate(rows, 1):
                            if len(values) != len(columns) + 1 or not values[0] or not values[1].isdigit():
                                continue
                            row = {
                                **game,
                                "side": side,
                                "row_order": order,
                                "player_as_written": values[0],
                                **dict(zip(columns, values[1:], strict=True)),
                            }
                            if key == "PITCHING":
                                fraction = {"": 0, "+": 0, ".1": 1, ".2": 2}.get(row["IP_OUTS_PART"])
                                row["outs_recorded"] = (
                                    "" if fraction is None else 3 * int(row["IP"]) + fraction
                                )
                                row["listed_first_pitcher"] = not parsed
                            parsed.append(row)
                        extracted[key][side] = parsed
                if all(rows for by_side in extracted.values() for rows in by_side.values()):
                    status = "BOX_FOUND"
                    for key, by_side in extracted.items():
                        for rows in by_side.values():
                            records[key].extend(rows)
        checked.append({"game_id": game["game_id"], "status": status, "source_url": url})
        if index % 50 == 0:
            print(f"NPB boxes checked {index}/{len(games)}", flush=True)
            atomic_write(cache.folder / "summary.json", json.dumps(checkpoint(), indent=2).encode())
    return checkpoint()


def verify(folder):
    results = {"lanes": {}, "verified_source_bodies": 0, "source_failures": 0}
    for lane in LANES:
        root = folder / lane
        if not root.is_dir():
            continue
        for path in (root / "receipts").glob("*.json"):
            receipt = json.loads(path.read_bytes())
            if "sha256" not in receipt:
                results["source_failures"] += 1
                continue
            with (root / "raw" / receipt["sha256"]).open("rb") as body:
                digest = hashlib.file_digest(body, "sha256").hexdigest()
            if digest != receipt["sha256"]:
                raise ValueError(f"Changed source body for {receipt['url']}")
            results["verified_source_bodies"] += 1
        manifest = {}
        for path in sorted((root / "tables").glob("*.csv*")):
            with path.open("rb") as table_file:
                manifest[path.name] = hashlib.file_digest(table_file, "sha256").hexdigest()
        summary = root / "summary.json"
        results["lanes"][lane] = {
            "summary": json.loads(summary.read_bytes()) if summary.exists() else None,
            "files": manifest,
        }
    if not results["lanes"]:
        raise ValueError("No backfill data found")
    return results


LANES = {
    "football": football,
    "euroleague": euroleague,
    "tennis": tennis,
    "soccer": soccer,
    "union": union,
    "wnba": wnba,
    "cricket_deliveries": cricket_deliveries,
    "nhl_playoffs": nhl_playoffs,
    "elite_one": elite_one,
    "npb": npb,
    "aflw_season": aflw_season,
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lane", choices=(*LANES, "verify"))
    parser.add_argument("--folder", type=Path, default=LOCAL)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    if args.lane == "verify":
        print(json.dumps(verify(args.folder), indent=2))
        return
    out = (args.folder / args.lane).resolve()
    if out.is_relative_to(ROOT):
        parser.error("Keep these source files in a private directory outside the repository")
    results = LANES[args.lane](Capture(out, args.offline), out / "tables")
    atomic_write(out / "summary.json", json.dumps(results, indent=2).encode())
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
