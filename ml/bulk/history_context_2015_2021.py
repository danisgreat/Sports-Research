"""Build the calendar-2015-to-2021 fixture and staffing context from sourced archives."""

from __future__ import annotations

import argparse
import io
import json
import re
import zipfile
from calendar import day_abbr, month_abbr
from datetime import date
from urllib.parse import urlencode, urljoin

import pandas as pd
from bs4 import BeautifulSoup

from .backfill_2021 import LOCAL, ROOT, TENNIS, Capture, atomic_write, write_table
from .private_afl import at_season_url, parse_at_match, parse_at_season
from .rugby_league import RLP
from .soccer import parse_fbtxt
from .top20_2021 import AUDIT

HOME = LOCAL.parent / "history_2015_2021"
PERIOD = ("2015-01-01", "2021-12-31")
NFL = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"
RETRO_GAME = "https://retrosheet.org/downloads/gameinfo.zip"
RETRO_BIO = "https://www.retrosheet.org/downloads/biodata.zip"
RETRO_PARK = "https://www.retrosheet.org/ballparks.zip"
STATSBOMB = "https://raw.githubusercontent.com/hudl/open-data/master/data/"
EURO_REFEREES = (
    "https://www.uefa.com/uefaeuro/history/news/"
    "026a-127ef5f13962-515e3a43402c-1000--who-is-the-referee-which-officials-are-in-charge-of-the-eu/"
)
MISSING = {"", "unknown", "n/a", "na", "none", "-", "?", "(unknown)"}
OFFICIALS = (
    "referee",
    "assistant_referees",
    "touch_judges",
    "video_referee",
    "referees",
    "linesmen",
    "chair_umpire",
    "umpires",
    "tv_umpires",
    "reserve_umpires",
    "match_referees",
    "field_umpires",
)


def text_frame(source, **kwargs):
    return pd.read_csv(
        source, dtype=str, keep_default_na=False, low_memory=False, **kwargs
    )


def selected(frame, column):
    dates = frame[column].str.replace(r"^(\d{4}-\d{2}-\d{2}).*$", r"\1", regex=True)
    iso = pd.to_datetime(dates, format="mixed", errors="coerce").dt.strftime("%Y-%m-%d")
    scoped = frame.loc[iso.between(*PERIOD)].copy()
    scoped["date"] = iso.loc[scoped.index]
    return scoped


def is_known(series):
    return ~series.fillna("").str.strip().str.lower().isin(MISSING)


def context_frame(
    frame,
    competition,
    sport,
    source,
    *,
    identifier,
    teams,
    scores,
    venue="venue",
    numeric=True,
):
    fields = {
        "game_id": identifier,
        "team_a": teams[0],
        "team_b": teams[1],
        "score_a": scores[0],
        "score_b": scores[1],
        "venue": venue,
    }
    rename = {value: key for key, value in fields.items() if value in frame}
    data = frame.rename(columns=rename).copy()
    if competition:
        data["competition"] = competition
    else:
        data["competition"] = data.competition.str.split("/", n=1).str[-1]
    data["sport"], data["feed"] = sport, source
    if "source_url" not in data:
        data["source_url"] = ""
    if numeric:
        data = data.loc[
            pd.to_numeric(data.score_a, errors="coerce").notna()
            & pd.to_numeric(data.score_b, errors="coerce").notna()
        ].copy()
    data["fixture_key"] = data.feed + ":" + data.game_id
    return data


def assignments(fixtures, columns):
    maps = []
    identity = [
        "sport",
        "competition",
        "feed",
        "fixture_key",
        "date",
        "season",
        "source_url",
    ]
    for column, role, side in columns:
        if column not in fixtures:
            continue
        rows = fixtures.loc[is_known(fixtures[column]), identity + [column]].copy()
        rows["role"] = role
        rows["side"] = side
        rows["team"] = fixtures.loc[rows.index, f"team_{side}"] if side else ""
        rows["name_as_published"] = rows.pop(column).str.split(r"\s*\|\s*")
        maps.append(rows.explode("name_as_published", ignore_index=True))
    return pd.concat(maps, ignore_index=True) if maps else pd.DataFrame()


def nfl(offline):
    capture = Capture(HOME / "nfl", offline)
    raw = text_frame(
        io.BytesIO(capture.require(NFL, "nflverse fixtures")),
        usecols=[
            "game_id",
            "season",
            "game_type",
            "gameday",
            "gametime",
            "home_team",
            "away_team",
            "home_score",
            "away_score",
            "stadium_id",
            "stadium",
            "roof",
            "surface",
            "temp",
            "wind",
            "home_coach",
            "away_coach",
            "referee",
        ],
    )
    games = selected(raw, "gameday")
    games = games.rename(
        columns={"stadium_id": "venue_id", "temp": "temperature_f", "wind": "wind_mph"}
    )
    games["source_url"] = NFL
    return context_frame(
        games,
        "NFL",
        "American football",
        "nflverse",
        identifier="game_id",
        teams=("home_team", "away_team"),
        scores=("home_score", "away_score"),
        venue="stadium",
    )


def retro_files(capture, url, names):
    blob = capture.require(url, "Retrosheet bulk data")
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        return {
            name: text_frame(io.BytesIO(archive.read(name)), encoding="latin-1")
            for name in names
        }


def retrosheet(out, offline, *, include_box_scores=False):
    capture = Capture(HOME / "retrosheet", offline)
    games = retro_files(capture, RETRO_GAME, ["gameinfo.csv"])["gameinfo.csv"]
    games = selected(games, "date")
    games = games.loc[
        games.gametype.isin(
            (
                "regular",
                "tiebreaker",
                "lcs",
                "divisionseries",
                "wildcard",
                "worldseries",
                "allstar",
                "playoff",
            )
        )
    ].copy()
    biographies = retro_files(
        capture, RETRO_BIO, ["ballparks0.csv", "biofile0.csv", "coaches0.csv"]
    )
    parks = biographies["ballparks0.csv"].drop_duplicates("site").set_index("site")
    people = biographies["biofile0.csv"].drop_duplicates("id").set_index("id")
    names = people.usename.str.cat(people.lastname, sep=" ")
    games["venue"] = games.site.map(parks.name).fillna("")
    games["venue_city"] = games.site.map(parks.city).fillna("")
    games["venue_state"] = games.site.map(parks.state).fillna("")
    games = games.rename(
        columns={
            "site": "venue_id",
            "temp": "temperature_f",
            "windspeed": "wind_mph",
            "winddir": "wind_direction",
            "fieldcond": "field_condition",
            "precip": "precipitation",
            "hruns": "home_score",
            "vruns": "away_score",
        }
    )
    temperatures = pd.to_numeric(games.temperature_f, errors="coerce")
    games["temperature_f"] = games.temperature_f.where(
        temperatures.notna() & temperatures.ne(0), ""
    )
    games["wind_mph"] = games.wind_mph.where(
        pd.to_numeric(games.wind_mph, errors="coerce").ge(0), ""
    )
    games["source_url"] = RETRO_GAME
    fields = {
        "umphome": "home plate umpire",
        "ump1b": "first base umpire",
        "ump2b": "second base umpire",
        "ump3b": "third base umpire",
        "umplf": "left field umpire",
        "umprf": "right field umpire",
    }
    role_ids = (
        games[["gid", *fields]]
        .set_index("gid")
        .stack()
        .rename("person_id")
        .reset_index()
    )
    role_ids = role_ids.rename(columns={"level_1": "role_code"})
    role_ids = role_ids.loc[is_known(role_ids.person_id)]
    role_ids["role"] = role_ids.role_code.map(fields)
    role_ids["name_as_published"] = role_ids.person_id.map(names).fillna("")
    role_ids["source_url"] = RETRO_GAME
    role_ids["names_source_url"] = RETRO_BIO
    role_ids["fixture_key"] = "retrosheet:" + role_ids.gid

    coaches = biographies["coaches0.csv"]
    coaches = coaches.loc[coaches.year.between(PERIOD[0][:4], PERIOD[1][:4])].copy()
    coaches["name_as_published"] = coaches.id.map(names).fillna("")
    coaches["source_url"] = RETRO_BIO
    for col in ("first_g", "last_g"):
        values = coaches[col].str.replace(r"^[A-Z]{3}", "", regex=True).str[:8]
        coaches[col] = pd.to_datetime(
            values, format="%Y%m%d", errors="coerce"
        ).dt.strftime("%Y-%m-%d")
    write_table(out, "MLB_COACH_STINTS", coaches)
    official = retro_files(capture, RETRO_PARK, ["ballparks.csv"])["ballparks.csv"]
    official = official.loc[official.PARKID.isin(games.venue_id)].assign(
        source_url=RETRO_PARK
    )
    write_table(out, "MLB_BALLPARK_REGISTER", official)

    result = context_frame(
        games,
        "MLB",
        "Baseball",
        "retrosheet",
        identifier="gid",
        teams=("hometeam", "visteam"),
        scores=("home_score", "away_score"),
    )
    for key in (
        ("teamstats", "batting", "pitching", "fielding") if include_box_scores else ()
    ):
        url = f"https://retrosheet.org/downloads/{key}.zip"
        content = capture.get(url, f"Retrosheet {key}")
        if content is None and key == "fielding":
            content = Capture(HOME / "retrosheet_extra", True).get(
                url, "Retrosheet fielding"
            )
        if content is None:
            continue
        with (
            zipfile.ZipFile(io.BytesIO(content)) as archive,
            archive.open(f"{key}.csv") as stream,
        ):
            chunks = pd.read_csv(
                stream,
                dtype=str,
                keep_default_na=False,
                chunksize=150_000,
                encoding="latin-1",
            )
            keys = set(result.game_id)
            held = [chunk.loc[chunk.gid.isin(keys)] for chunk in chunks]
        normalized = pd.concat(held, ignore_index=True)
        if not normalized.empty:
            write_table(out, f"MLB_{key.upper()}", normalized.assign(source_url=url))
    write_table(
        out,
        "MLB_OFFICIATING_CREW",
        role_ids.loc[role_ids.fixture_key.isin(result.fixture_key)],
    )
    crew = role_ids.loc[role_ids.fixture_key.isin(result.fixture_key)].copy()
    managers_path = out / "MLB_TEAMSTATS.csv"
    if managers_path.exists():
        managers = text_frame(
            managers_path, usecols=["gid", "team", "vishome", "mgr", "source_url"]
        )
        managers = managers.loc[is_known(managers.mgr)].drop_duplicates()
        managers["name_as_published"] = managers.mgr.map(names).fillna("")
        managers["fixture_key"] = "retrosheet:" + managers.gid
        managers["role"] = "manager"
        managers["side"] = managers.vishome.map({"h": "a", "v": "b"})
        managers = managers.loc[
            managers.fixture_key.isin(result.fixture_key) & managers.side.notna()
        ]
        write_table(out, "MLB_MATCH_MANAGERS", managers)
    else:
        managers = pd.DataFrame()
    return result, crew, managers


def statsbomb(offline):
    capture = Capture(HOME / "statsbomb", offline)
    catalog = json.loads(
        capture.require(
            STATSBOMB + "competitions.json", "StatsBomb open competition index"
        )
    )
    result = []
    for entry in catalog:
        years = [int(year) for year in re.findall(r"20\d\d", entry["season_name"])]
        if not years or min(years) > 2021 or max(years) < 2015:
            continue
        url = STATSBOMB + f"matches/{entry['competition_id']}/{entry['season_id']}.json"
        body = capture.get(url, "StatsBomb historical match metadata")
        if body is None:
            continue
        for match in json.loads(body):
            day = match["match_date"]
            if not PERIOD[0] <= day <= PERIOD[1] or match.get("match_status") not in (
                None,
                "available",
            ):
                continue
            left, right, stadium = (
                match["home_team"],
                match["away_team"],
                match.get("stadium") or {},
            )
            result.append(
                {
                    "game_id": str(match["match_id"]),
                    "date": day,
                    "season": entry["season_name"],
                    "competition": entry["competition_name"],
                    "gender": entry["competition_gender"],
                    "home": left["home_team_name"],
                    "away": right["away_team_name"],
                    "home_score": match["home_score"],
                    "away_score": match["away_score"],
                    "home_coach": " | ".join(
                        x["name"] for x in (left.get("managers") or [])
                    ),
                    "away_coach": " | ".join(
                        x["name"] for x in (right.get("managers") or [])
                    ),
                    "referee": (match.get("referee") or {}).get("name", ""),
                    "venue": stadium.get("name", ""),
                    "venue_id": stadium.get("id", ""),
                    "venue_country": (stadium.get("country") or {}).get("name", ""),
                    "source_url": url,
                }
            )
    return context_frame(
        pd.DataFrame(result),
        "",
        "Soccer",
        "statsbomb",
        identifier="game_id",
        teams=("home", "away"),
        scores=("home_score", "away_score"),
    )


def held_context():
    history = ROOT / "research/bulk_history"
    feeds = (
        (
            "soccer",
            "Soccer",
            "MATCHES.csv",
            "match_id",
            "date",
            ("home", "away"),
            ("ft_home", "ft_away"),
        ),
        (
            "basketball",
            "Basketball",
            "GAMES.csv",
            "game_id",
            "date",
            ("home_team", "away_team"),
            ("home_pts", "away_pts"),
        ),
        (
            "ice_hockey",
            "Ice hockey",
            "GAMES.csv",
            "game_id",
            "date",
            ("home_team", "away_team"),
            ("home_score", "away_score"),
        ),
        (
            "rugby_league",
            "Rugby league",
            "GAMES.csv",
            "game_id",
            "date",
            ("home_team", "away_team"),
            ("home_score", "away_score"),
        ),
        (
            "rugby_union",
            "Rugby union",
            "GAMES.csv",
            "game_id",
            "date",
            ("home_team", "away_team"),
            ("home_score", "away_score"),
        ),
        (
            "baseball",
            "Baseball",
            "GAMES.csv",
            "game_id",
            "date",
            ("home_team", "away_team"),
            ("home_score", "away_score"),
        ),
    )
    frames = []
    for lane, sport, filename, identity, day, teams, score in feeds:
        games = selected(text_frame(history / lane / "v30.1" / filename), day)
        games = (
            games.loc[~games.competition.eq("Baseball/MLB")]
            if lane == "baseball"
            else games
        )
        if "date_precision" in games:
            approximate = games.date_precision.str.contains(
                "round|week|month|season", case=False
            )
            games["date_as_written"] = games.date
            games.loc[approximate, "date"] = ""
        frames.append(
            context_frame(
                games, "", sport, lane, identifier=identity, teams=teams, scores=score
            )
        )
    for file in ("AFL_MATCHES.csv", "WAFL_MATCHES.csv", "WIKI_MATCHES.csv"):
        games = selected(text_frame(LOCAL.parent / "afl/tables" / file), "date")
        frames.append(
            context_frame(
                games,
                "",
                "Australian rules",
                file.removesuffix(".csv").lower(),
                identifier="game_id",
                teams=("home_team", "away_team"),
                scores=("home_points", "away_points"),
            )
        )
    return frames


def cricket_context():
    path = HOME / "cricket_tables/MATCHES.csv"
    if not path.exists():
        return None
    games = selected(text_frame(path), "start_date").rename(
        columns={"city": "venue_city"}
    )
    return context_frame(
        games,
        "",
        "Cricket",
        "cricsheet",
        identifier="match_id",
        teams=("team1", "team2"),
        scores=("team1_innings_runs", "team2_innings_runs"),
        numeric=False,
    )


def olympic_tennis_context():
    folder = LOCAL / "verification_2021/la84"
    census = folder / "OFFICIAL_DAILY_RESULTS.csv"
    if not census.exists():
        return None
    games = text_frame(census)
    detail = text_frame(folder / "OFFICIAL_MATCH_STATISTICS.csv")
    scorecards = folder / "OFFICIAL_SCORECARD_COVERAGE.csv"
    if scorecards.exists():
        detail = pd.concat([detail, text_frame(scorecards)], ignore_index=True)
        detail = detail.drop_duplicates("official_result_id")
    officials = detail.loc[
        detail.official_result_id.ne(""), ["official_result_id", "chair_umpire"]
    ]
    games = games.merge(
        officials, on="official_result_id", how="left", validate="one_to_one"
    )
    games["venue"] = "Ariake Tennis Park"
    games["venue_country"] = "Japan"
    games["surface"] = "hard"
    games["season"] = "Tokyo 2020"
    games["result"] = games.score_winner
    return context_frame(
        games,
        "Tokyo Olympic tennis",
        "Tennis",
        "tokyo2020_book",
        identifier="official_result_id",
        teams=("daily_winner", "daily_opponent"),
        scores=("", ""),
        numeric=False,
    )


def arizona_fall_league(offline):
    cache = Capture(HOME / "arizona", offline)
    records = []
    for year in range(2015, 2022):
        args = urlencode(
            {
                "sportId": 17,
                "leagueId": 119,
                "startDate": f"{year}-01-01",
                "endDate": f"{year}-12-31",
                "hydrate": "team,venue",
            }
        )
        url = "https://statsapi.mlb.com/api/v1/schedule?" + args
        body = cache.get(url, "MLB Arizona Fall League schedule")
        if not body:
            continue
        for day in json.loads(body)["dates"]:
            for game in day["games"]:
                if game["status"]["abstractGameState"] != "Final":
                    continue
                home, away = game["teams"]["home"], game["teams"]["away"]
                if "score" not in home or "score" not in away:
                    continue
                venue = game.get("venue", {})
                records.append(
                    {
                        "game_id": str(game["gamePk"]),
                        "date": game["officialDate"],
                        "season": game["season"],
                        "home": home["team"]["name"],
                        "away": away["team"]["name"],
                        "home_score": home["score"],
                        "away_score": away["score"],
                        "venue": venue.get("name", ""),
                        "venue_id": venue.get("id", ""),
                        "venue_city": venue.get("location", {}).get("city", ""),
                        "source_url": url,
                    }
                )
    if not records:
        return None
    return context_frame(
        pd.DataFrame(records),
        "Arizona Fall League",
        "Baseball",
        "mlb_schedule",
        identifier="game_id",
        teams=("home", "away"),
        scores=("home_score", "away_score"),
    )


def fa_cup(offline):
    cache = Capture(HOME / "facup", offline)
    records = []
    for year in range(2018, 2022):
        season = f"{year}-{(year + 1) % 100:02d}"
        url = f"https://raw.githubusercontent.com/openfootball/england/master/{season}/facup.txt"
        body = cache.get(url, "OpenFootball English FA Cup scores")
        if body:
            for row in parse_fbtxt(body.decode(), season):
                if row["ft"] and not row["status"]:
                    score_a, score_b = row["aet"] or row["ft"]
                    records.append(
                        {
                            **row,
                            "season": season,
                            "source_url": url,
                            "ft_home": score_a,
                            "ft_away": score_b,
                            "result": f"penalties {row['pen']}" if row["pen"] else "",
                        }
                    )
    if not records:
        return None
    games = pd.DataFrame(records)
    games = selected(games, "date")
    games["game_id"] = games.date + ":" + games.home + ":" + games.away
    return context_frame(
        games,
        "FA Cup",
        "Soccer",
        "openfootball_facup",
        identifier="game_id",
        teams=("home", "away"),
        scores=("ft_home", "ft_away"),
    )


def fa_cup_early(offline):
    cache = Capture(HOME / "facup_rsssf", offline)
    rows = []
    for end_year in range(2015, 2019):
        url = f"https://www.rsssf.org/tablese/eng{end_year}.html"
        body = cache.get(url, "RSSSF FA Cup main draw and replays")
        if not body:
            continue
        soup = BeautifulSoup(body, "html.parser")
        text = soup.select_one('a[name="cups"]').find_next("pre").get_text()
        section = text.split("\nFA Cup\n", 1)[1].split("\nLeague Cup\n", 1)[0]
        day, round_name, city = "", "", ""
        for line in map(str.strip, section.splitlines()):
            if re.match(
                r"^(?:Round|Replays?|Quarterfinal|Semifinal|Final|\d+/\d+ Final)",
                line,
                re.IGNORECASE,
            ):
                round_name = line.split("[", 1)[0].strip()
                day, city = "", ""
            stamp = re.search(r"\[([A-Z][a-z]{2}) (\d{1,2})(?:, ([^]]+))?\]$", line)
            if stamp:
                month = list(month_abbr).index(stamp[1])
                day = date(end_year - (month > 6), month, int(stamp[2])).isoformat()
                city = stamp[3] or ""
            elif day and (
                match := re.fullmatch(
                    r"(.+?)\s+(\d+)-(\d+)\s+([^\[]+?)(?:\s*\[([^]]+)\])?", line
                )
            ):
                home, a, b, away, details = match.groups()
                rows.append(
                    {
                        "date": day,
                        "season": f"{end_year - 1}-{end_year % 100:02d}",
                        "game_id": f"{day}:{home}:{away.strip()}",
                        "home": home,
                        "away": away.strip(),
                        "score_a": a,
                        "score_b": b,
                        "round": round_name,
                        "result": details or "",
                        "venue_city": city,
                        "source_url": url + "#facup",
                    }
                )
    if not rows:
        return None
    games = selected(pd.DataFrame(rows), "date")
    return context_frame(
        games,
        "FA Cup",
        "Soccer",
        "rsssf_fa_cup",
        identifier="game_id",
        teams=("home", "away"),
        scores=("score_a", "score_b"),
    )


def fa_cup_qualifying(out, offline, early):
    cache = Capture(HOME / "facup_fwp", offline)
    archives = []
    for year in range(2014, 2018):
        source = (
            f"https://www.footballwebpages.co.uk/files/archives/{year}{year + 1}.csv"
        )
        body = cache.get(source, "Football Web Pages FA Cup qualifying and results")
        if not body:
            continue
        data = text_frame(io.BytesIO(body), encoding="latin-1")
        data = data.loc[data.Competition.isin(["FA Cup", "Emirates FA Cup"])].rename(
            columns={
                "Date/Time": "source_date",
                "Home Team": "home",
                "Away Team": "away",
                "Home Score": "score_a",
                "Away Score": "score_b",
                "Round": "round",
                "Attendance": "attendance",
            }
        )
        # Earlier files use UK slash dates. Later files use ISO.
        data["source_date"] = data.source_date.str.replace(
            r"^(\d{1,2})/(\d{1,2})/(\d{4}).*$",
            lambda match: date(int(match[3]), int(match[2]), int(match[1])).isoformat(),
            regex=True,
        )
        data = selected(data, "source_date")
        data["season"] = f"{year}-{(year + 1) % 100:02d}"
        data["source_url"] = source
        archives.append(data)
    if not archives:
        return None
    frame = pd.concat(archives, ignore_index=True)
    frame = frame.loc[frame.score_a.str.isdigit() & frame.score_b.str.isdigit()].copy()
    qualifying = frame["round"].str.contains("qualifying|preliminary", case=False)
    unique = (
        frame.loc[qualifying]
        .drop_duplicates(["date", "home", "away", "score_a", "score_b"])
        .copy()
    )
    unique["game_id"] = unique.date + ":" + unique.home + ":" + unique.away
    write_table(out, "FA_CUP_QUALIFYING_RESULTS", unique)
    if early is not None:
        key = ["date", "team_a", "team_b"]
        second = frame.loc[~qualifying].rename(
            columns={"home": "team_a", "away": "team_b"}
        )
        comparison = early[key + ["score_a", "score_b", "source_url"]].merge(
            second[key + ["score_a", "score_b", "source_url"]],
            how="left",
            on=key,
            suffixes=("_rsssf", "_fwp"),
            validate="one_to_one",
        )
        pair = comparison.source_url_fwp.notna()
        equals = comparison.score_a_rsssf.eq(
            comparison.score_a_fwp
        ) & comparison.score_b_rsssf.eq(comparison.score_b_fwp)
        comparison["score_readback"] = "UNMATCHED_NAME_OR_DATE"
        comparison.loc[pair & equals, "score_readback"] = "SCORE_AGREES"
        comparison.loc[pair & ~equals, "score_readback"] = "SCORE_DISAGREES"
        write_table(out, "FA_CUP_2015_2018_RESULTS_RECONCILIATION", comparison)
    return context_frame(
        unique,
        "FA Cup qualifying",
        "Soccer",
        "footballwebpages_facup",
        identifier="game_id",
        teams=("home", "away"),
        scores=("score_a", "score_b"),
    )


def historical_afl(out, offline):
    cache = Capture(HOME / "afl_early", offline)
    fixtures, player_rows = [], []
    for year in range(2015, 2021):
        source = at_season_url(year)
        body = cache.get(source, "AFL Tables historical seasons")
        if not body:
            continue
        for match in parse_at_season(body.decode(errors="replace"), source):
            url = match["match_url"]
            identifier = (
                url.rsplit("/", 1)[-1].removesuffix(".html")
                if url
                else f"{match['date']}:{match['home']}:{match['away']}"
            )
            match.update(game_id=identifier, season=str(year), source_url=source)
            if match["round"] == "Grand Final" and url:
                detail = cache.get(url, "AFL Tables Grand Final")
                parsed = (
                    parse_at_match(detail.decode(errors="replace")) if detail else None
                )
                if parsed and set(parsed["teams"]) == {match["home"], match["away"]}:
                    match.update(
                        home_coach=parsed["coaches"].get(match["home"], ""),
                        away_coach=parsed["coaches"].get(match["away"], ""),
                        field_umpires=" | ".join(parsed["umpires"]),
                        source_url=url,
                    )
                    player_rows.extend(
                        {
                            **p,
                            "game_id": identifier,
                            "date": match["date"],
                            "source_url": url,
                        }
                        for p in parsed["players"]
                    )
            for side in ("home", "away"):
                periods = match.pop(f"{side}_q")
                for index, (goals, behinds, points) in enumerate(periods, 1):
                    match.update(
                        {
                            f"{side}_q{index}_goals": goals,
                            f"{side}_q{index}_behinds": behinds,
                            f"{side}_q{index}_points": points,
                        }
                    )
            fixtures.append(match)
    if not fixtures:
        return None
    frame = pd.DataFrame(fixtures)
    write_table(out, "AFL_2015_2020_SEASON_SCORES", frame)
    if player_rows:
        write_table(
            out, "AFL_2015_2020_GRAND_FINAL_PLAYER_BOXES", pd.DataFrame(player_rows)
        )
    return context_frame(
        frame,
        "AFL",
        "Australian rules",
        "afltables_early",
        identifier="game_id",
        teams=("home", "away"),
        scores=("home_points", "away_points"),
    )


def historical_nrl(out, offline):
    cache = Capture(HOME / "nrl_early", offline)
    fixtures = []
    for year in range(2015, 2021):
        url = f"{RLP}/seasons/nrl-{year}/results.html"
        body = cache.get(
            url, "Rugby League Project historical NRL results and officials"
        )
        if not body:
            continue
        soup = BeautifulSoup(body, "html.parser")
        month = None
        for link in soup.select('a.rlplnk[href^="/matches/"]'):
            row = link.find_parent("tr")
            cells = row.find_all("td", recursive=False)
            scores = [
                cell.get_text(strip=True) for cell in row.select("td.team + td.n")
            ]
            teams = [cell.get_text(" ", strip=True) for cell in row.select("td.team")]
            if (
                len(scores) != 2
                or len(teams) != 2
                or not all(x.isdigit() for x in scores)
            ):
                continue
            day = re.fullmatch(
                r"(?:([A-Z][a-z]{2})\s+)?(\d{1,2})", cells[1].get_text(" ", strip=True)
            )
            if not day:
                continue
            if day[1]:
                month = list(month_abbr).index(day[1])
            if month is None:
                continue
            game_day = date(year, month, int(day[2]))
            time = cells[2].get_text(" ", strip=True)
            if not time.startswith(day_abbr[game_day.weekday()]):
                continue
            officials = row.select('a[href^="/officials/"]')
            venue = row.select_one('a[href^="/venues/"]')
            fixtures.append(
                {
                    "date": game_day.isoformat(),
                    "season": str(year),
                    "game_id": link["href"].rsplit("/", 1)[-1],
                    "home": teams[0],
                    "away": teams[1],
                    "home_score": scores[0],
                    "away_score": scores[1],
                    "time_as_reported": time,
                    "referees": " | ".join(
                        x.get_text(" ", strip=True) for x in officials
                    ),
                    "official_ids": " | ".join(
                        x["href"].rsplit("/", 1)[-1] for x in officials
                    ),
                    "venue": venue.get_text(" ", strip=True) if venue else "",
                    "venue_id": venue["href"].rsplit("/", 1)[-1] if venue else "",
                    "match_url": RLP + link["href"],
                    "source_url": url,
                }
            )
    if not fixtures:
        return None
    frame = pd.DataFrame(fixtures)
    write_table(out, "NRL_2015_2020_RESULTS_AND_REFEREES", frame)
    return context_frame(
        frame,
        "NRL",
        "Rugby league",
        "rlp_early",
        identifier="game_id",
        teams=("home", "away"),
        scores=("home_score", "away_score"),
    )


def american_association_2020(out, offline):
    index_url = "https://aabaseballfan.com/2020-2/"
    cache = Capture(HOME / "aa", offline)
    source = cache.get(index_url, "American Association 2020 historical results")
    if not source:
        return None
    index = BeautifulSoup(source, "html.parser")
    marker = index.find(
        string=lambda value: value and value.strip() == "Milwaukee Milkmen"
    )
    standings = marker.find_parent("table")
    records = []
    for anchor in standings.select("td a"):
        team = anchor.get_text(" ", strip=True)
        if not team:
            continue
        url = urljoin(index_url, anchor["href"])
        body = cache.get(url, "American Association team results")
        if not body:
            continue
        page = BeautifulSoup(body, "html.parser")
        for row in page.select("table tr"):
            cells = row.find_all("td", recursive=False)
            if len(cells) < 4:
                continue
            date_cell, opposition, score_cell, result_cell = cells[:4]
            stamp = re.fullmatch(
                r"(\d{1,2})/(\d{1,2})/2020(?:\s+\(\d+\))?",
                date_cell.get_text(" ", strip=True),
            )
            score = re.fullmatch(
                r"(\d+)-(\d+)(?:\s+\(\d+\))?", score_cell.get_text(" ", strip=True)
            )
            alternate = opposition.get_text(" ", strip=True)
            if not stamp or not score or not alternate:
                continue
            a, b = score.groups()
            away = alternate.startswith("@")
            opponent = alternate.removeprefix("@").strip()
            home, visitor = (opponent, team) if away else (team, opponent)
            home_score, away_score = (b, a) if away else (a, b)
            box = date_cell.find("a", href=True)
            box_url = urljoin(url, box["href"]) if box else ""
            if not box_url:
                continue
            expected = "W" if int(a) > int(b) else "L"
            records.append(
                {
                    "game_id": box_url.rsplit("/", 1)[-1],
                    "source_url": url,
                    "box_score_url": box_url,
                    "date": date(2020, int(stamp[1]), int(stamp[2])).isoformat(),
                    "season": "2020",
                    "home": home,
                    "away": visitor,
                    "home_score": home_score,
                    "away_score": away_score,
                    "source_team": team,
                    "source_result_agrees": bool(
                        result_cell.get_text(strip=True).startswith(expected)
                    ),
                }
            )
    if not records:
        return None
    raw = pd.DataFrame(records)
    dimensions = ["date", "home", "away", "home_score", "away_score"]
    raw = raw.rename(columns={"game_id": "reported_box_name"})
    raw["game_id"] = raw[dimensions].agg("|".join, axis=1)
    pairs = raw.groupby("game_id")
    raw["source_perspectives"] = pairs.source_team.transform("nunique")
    raw["box_link_ambiguity"] = pairs.box_score_url.transform("nunique").gt(1)
    raw["matching_source_perspectives"] = raw.source_perspectives.eq(
        2
    ) & pairs.source_team.transform("size").eq(2)
    write_table(out, "AA_2020_TEAM_RESULTS_CROSSWALK", raw)
    result = raw.loc[
        raw.matching_source_perspectives & raw.source_result_agrees
    ].drop_duplicates("game_id")
    return context_frame(
        result,
        "American Association",
        "Baseball",
        "aa_fan_archive",
        identifier="game_id",
        teams=("home", "away"),
        scores=("home_score", "away_score"),
    )


def euro_referees(fixtures, coach_and_crew, out, offline):
    body = Capture(HOME / "uefa", offline).get(
        EURO_REFEREES, "UEFA Euro 2020 match referees"
    )
    if not body:
        return pd.DataFrame()
    rows = []
    soup = BeautifulSoup(body, "html.parser")
    for anchor in soup.select('a[href*="/match/"]'):
        match = re.search(r"/match/(\d+)", anchor["href"])
        pair = anchor.get_text(" ", strip=True).split(" vs ")
        official = re.match(
            r"\s*(\d\d)/(\d\d):\s*[–—]\s*(.*?)\s*\(([^)]+)\)",
            str(anchor.previous_sibling) + str(anchor.next_sibling),
        )
        if match and len(pair) == 2 and official:
            d, m, person, nation = official.groups()
            rows.append(
                {
                    "uefa_id": match[1],
                    "date": f"2021-{m}-{d}",
                    "team_a": pair[0],
                    "team_b": pair[1],
                    "name_as_published": person,
                    "nationality": nation,
                    "match_url": anchor["href"],
                    "role": "referee",
                    "source_url": EURO_REFEREES,
                }
            )
    if len(rows) != 51:
        raise ValueError(f"Expected 51 UEFA assignments, found {len(rows)}")
    keys = ["date", "team_a", "team_b"]
    candidates = fixtures.loc[
        fixtures.feed.eq("statsbomb") & fixtures.competition.eq("UEFA Euro"),
        keys + ["fixture_key", "season", "sport", "competition", "feed"],
    ]
    result = pd.DataFrame(rows).merge(
        candidates, on=keys, how="left", validate="one_to_one"
    )
    previous = coach_and_crew.loc[
        coach_and_crew.role.eq("referee") & coach_and_crew.feed.eq("statsbomb"),
        ["fixture_key", "name_as_published"],
    ]
    result = result.merge(
        previous.rename(columns={"name_as_published": "statsbomb_name"}),
        on="fixture_key",
        how="left",
        validate="many_to_one",
    )
    write_table(out, "EURO_2020_REFEREE_RECONCILIATION", result)
    return result.loc[result.fixture_key.notna()].copy()


def tennis_history(out, offline):
    cache = Capture(HOME / "tennismylife", offline)
    inventory, tables = [], []
    for year in range(2015, 2022):
        for series, filename in (
            ("ATP main draw", f"{year}.csv"),
            ("WTA main draw", f"{year}_wta.csv"),
            ("ATP Challenger", f"{year}_challenger.csv"),
            ("ATP qualifying", f"atp_quali/{year}_atp_quali.csv"),
        ):
            url = TENNIS + "data/" + filename
            body = cache.get(url, "TennisMyLife historical results and stats")
            if not body:
                inventory.append(
                    {
                        "year": year,
                        "series": series,
                        "source_url": url,
                        "archive_status": "NOT_HELD",
                    }
                )
                continue
            frame = text_frame(io.BytesIO(body))
            if not {"winner_name", "loser_name", "tourney_date"} <= set(frame):
                raise ValueError(f"Unexpected tennis schema: {url}")
            frame = frame.assign(
                source_url=url,
                provider_year=year,
                series=series,
                date_basis="tournament date",
            )
            serve = (
                frame.reindex(columns=["w_svpt", "l_svpt"])
                .fillna("")
                .ne("")
                .all(axis=1)
                .sum()
            )
            inventory.append(
                {
                    "year": year,
                    "series": series,
                    "source_url": url,
                    "archive_status": "HELD",
                    "match_records": len(frame),
                    "both_service_points": serve,
                }
            )
            tables.append(frame)
    if tables:
        write_table(out, "TENNIS_EVENT_RESULTS", pd.concat(tables, ignore_index=True))
    write_table(AUDIT, "tennis_archive_2015_2021", pd.DataFrame(inventory))


def fixture_fields(data):
    identity = [
        "fixture_key",
        "sport",
        "competition",
        "feed",
        "season",
        "date",
        "game_id",
        "team_a",
        "team_b",
        "score_a",
        "score_b",
        "source_url",
    ]
    conditions = [
        "venue",
        "venue_id",
        "venue_city",
        "venue_state",
        "venue_country",
        "court",
        "roof",
        "surface",
        "temperature_f",
        "wind_mph",
        "wind_direction",
        "field_condition",
        "precipitation",
        "sky",
        "daynight",
        "weather",
        "date_as_written",
        "date_precision",
    ]
    formed = data.reindex(columns=identity + ["result"] + conditions).fillna("")
    assert formed.fixture_key.is_unique
    return formed


def venue_breakdown(fixtures):
    info = fixtures.loc[is_known(fixtures.venue)].copy()
    info["year"] = info.date.str[:4].where(
        info.date.ne(""), info.date_as_written.str[:4]
    )
    info["site_key"] = info.venue_id.mask(~is_known(info.venue_id), info.venue)
    info["temperature_f"] = pd.to_numeric(info.temperature_f, errors="coerce")
    info["wind_mph"] = pd.to_numeric(info.wind_mph, errors="coerce")
    counts = info.groupby(
        ["sport", "competition", "feed", "site_key", "year"], sort=True
    ).agg(
        match_records=("fixture_key", "size"),
        first_observed=("date", "min"),
        last_observed=("date", "max"),
        venue_names=("venue", lambda xs: " | ".join(sorted(set(xs) - {""}))),
        cities=("venue_city", lambda xs: " | ".join(sorted(set(xs) - {""}))),
        roof_reported=("roof", lambda xs: is_known(xs).sum()),
        roof_states=("roof", lambda xs: " | ".join(sorted(set(xs) - {""}))),
        surfaces=("surface", lambda xs: " | ".join(sorted(set(xs) - {""}))),
        wind_observations=("wind_mph", "count"),
        temperature_observations=("temperature_f", "count"),
        mean_wind_mph=("wind_mph", "mean"),
        min_temperature_f=("temperature_f", "min"),
        max_temperature_f=("temperature_f", "max"),
        field_condition_observations=("field_condition", lambda xs: is_known(xs).sum()),
        sky_observations=("sky", lambda xs: is_known(xs).sum()),
        precipitation_observations=(
            "precipitation",
            lambda xs: (~xs.isin({"", "unknown"})).sum(),
        ),
        wind_directions=(
            "wind_direction",
            lambda xs: " | ".join(sorted(set(xs[is_known(xs)]))),
        ),
        source_url=("source_url", "first"),
    )
    return counts.reset_index()


def team_coverage(fixtures, coach, crew):
    base = ["sport", "competition", "feed", "year", "fixture_key", "date", "venue"]
    parts = []
    for side in ("a", "b"):
        rows = fixtures[base + [f"team_{side}"]].rename(
            columns={f"team_{side}": "team"}
        )
        assignments_for_side = coach.loc[coach.side.eq(side), "fixture_key"]
        rows["head_coach_known"] = rows.fixture_key.isin(assignments_for_side)
        parts.append(rows)
    teams = pd.concat(parts, ignore_index=True)
    teams["official_known"] = teams.fixture_key.isin(crew.fixture_key)
    teams["venue_known"] = is_known(teams.venue)
    return (
        teams.groupby(["sport", "competition", "feed", "year", "team"])
        .agg(
            fixtures=("fixture_key", "nunique"),
            head_coach_known=("head_coach_known", "sum"),
            official_known=("official_known", "sum"),
            venue_known=("venue_known", "sum"),
        )
        .reset_index()
    )


def scope_register(summary):
    original = text_frame(AUDIT / "top20_register.csv")
    exceptions = text_frame(AUDIT / "edition_exceptions_2015_2021.csv")
    options = {
        ("Cricket", "1"): ["Men's T20I"],
        ("Cricket", "2"): ["Men's ODI"],
        ("Cricket", "3"): ["Men's Test"],
        ("Cricket", "9"): ["T20 Blast", "The Hundred Men", "The Hundred Women"],
        ("Soccer", "1"): ["UEFA Champions League", "Champions League"],
        ("Soccer", "7"): ["FIFA World Cup", "UEFA Euro"],
        ("Soccer", "9"): ["Brasileirao Serie A", "Copa Libertadores"],
        ("Soccer", "20"): ["Super Lig"],
        ("Ice hockey", "2"): ["IIHF World Championship"],
        ("Basketball", "4"): ["Liga ACB"],
        ("Basketball", "6"): ["NBL"],
        ("Basketball", "13"): ["LBA Serie A"],
    }
    records = []
    for row in original.itertuples():
        aliases = options.get((row.sport, row.rank), row.competition.split(" / "))
        scoped = summary.loc[summary.sport.eq(row.sport)]
        for year in range(2015, 2022):
            relevant = scoped.loc[scoped.year.eq(str(year))]
            matching = relevant.loc[
                relevant.competition.str.casefold().isin(
                    [x.casefold() for x in aliases]
                )
            ]
            evidence = []
            substitutes = []
            for item in exceptions.loc[
                exceptions.sport.eq(row.sport) & exceptions["rank"].eq(row.rank)
            ].itertuples():
                active = any(
                    int(part.split("–")[0]) <= year <= int(part.split("–")[-1])
                    for part in item.calendar_years.split("|")
                )
                if active:
                    evidence.append(
                        f"{item.original_competition}: {item.edition_status}"
                    )
                    if item.replacement:
                        substitutes.append(item.replacement)
            alternate = relevant.loc[relevant.competition.isin(substitutes)]
            records.append(
                {
                    "sport": row.sport,
                    "rank": row.rank,
                    "original_group": row.competition,
                    "year": year,
                    "direct_context_status": "SOURCE_ROWS_HELD"
                    if not matching.empty
                    else "NO_LINKED_CONTEXT_ROWS",
                    "matched_labels": " | ".join(sorted(set(matching.competition))),
                    "fixture_provider_rows": int(matching.fixture_rows.sum()),
                    "venues_reported_rows": int(matching.venues.sum()),
                    "officiating_reported_rows": int(matching.any_official.sum()),
                    "both_head_coaches_reported_rows": int(
                        matching.both_head_coaches.sum()
                    ),
                    "edition_evidence": " | ".join(evidence),
                    "alternate_candidate": " | ".join(substitutes),
                    "alternate_fixture_provider_rows": int(
                        alternate.fixture_rows.sum()
                    ),
                    "original_2021_status": row.status if year == 2021 else "",
                    "completeness_check": "CENSUS_AND_FIELDS_OPEN",
                }
            )
    write_table(AUDIT, "top20_scope_2015_2021", pd.DataFrame(records))


def main(offline=False, include_box_scores=False):
    out = HOME / "tables"
    mlb, mlb_crew, mlb_managers = retrosheet(
        out, offline, include_box_scores=include_box_scores
    )
    early_fa_cup = fa_cup_early(offline)
    frames = [
        nfl(offline),
        mlb,
        statsbomb(offline),
        cricket_context(),
        olympic_tennis_context(),
        arizona_fall_league(offline),
        fa_cup(offline),
        early_fa_cup,
        fa_cup_qualifying(out, offline, early_fa_cup),
        historical_afl(out, offline),
        historical_nrl(out, offline),
        american_association_2020(out, offline),
        *held_context(),
    ]
    data = pd.concat(frames, ignore_index=True)
    fixtures = fixture_fields(data)
    write_table(out, "FIXTURE_CONTEXT", fixtures)
    coach = assignments(
        data, [("home_coach", "head coach", "a"), ("away_coach", "head coach", "b")]
    )
    crew = assignments(data, [(name, name.replace("_", " "), "") for name in OFFICIALS])
    linkage = ["sport", "competition", "feed", "fixture_key", "date", "season"]
    if not mlb_managers.empty:
        managers = mlb_managers.merge(
            fixtures[linkage], on="fixture_key", validate="many_to_one"
        )
        coach = pd.concat(
            [coach, managers.loc[is_known(managers.name_as_published)]],
            ignore_index=True,
        )
    mlb_officials = mlb_crew.merge(
        fixtures[linkage], on="fixture_key", validate="many_to_one"
    )
    crew = pd.concat([crew, mlb_officials], ignore_index=True)
    euro = euro_referees(fixtures, crew, out, offline)
    if not euro.empty:
        crew = pd.concat(
            [
                crew.loc[
                    ~(crew.role.eq("referee") & crew.fixture_key.isin(euro.fixture_key))
                ],
                euro,
            ],
            ignore_index=True,
        )
    for filename in (
        "nfl_verified_crews_2015_2021.csv",
        "euro_final_verified_crew.csv",
    ):
        additional = AUDIT / filename
        if not additional.exists():
            continue
        verified = text_frame(additional).merge(
            fixtures[linkage], on="fixture_key", validate="many_to_one"
        )
        covered_referees = verified.loc[verified.role.eq("referee"), "fixture_key"]
        crew = pd.concat(
            [
                crew.loc[
                    ~(crew.role.eq("referee") & crew.fixture_key.isin(covered_referees))
                ],
                verified,
            ],
            ignore_index=True,
        )
    write_table(out, "MATCH_COACH_OBSERVATIONS", coach)
    write_table(out, "MATCH_OFFICIAL_OBSERVATIONS", crew)
    venues = venue_breakdown(fixtures)
    write_table(out, "VENUE_CONDITIONS_BY_COMPETITION_YEAR", venues)
    roles = pd.concat([coach, crew], ignore_index=True).fillna("")
    roles = roles.loc[is_known(roles.name_as_published) & is_known(roles.date)]
    timeline = (
        roles.sort_values("date")
        .groupby(
            ["sport", "competition", "feed", "team", "role", "name_as_published"],
            dropna=False,
        )
        .agg(
            first_observed=("date", "first"),
            last_observed=("date", "last"),
            match_observations=("fixture_key", "nunique"),
            first_source_url=("source_url", "first"),
            last_source_url=("source_url", "last"),
        )
        .reset_index()
    )
    write_table(out, "STAFF_AND_OFFICIAL_OBSERVATION_TIMELINE", timeline)
    both = (
        coach.groupby("fixture_key")
        .side.nunique()
        .loc[lambda counts: counts >= 2]
        .index
    )
    basic_mlb_crew = mlb_crew.loc[
        mlb_crew.role_code.isin(["umphome", "ump1b", "ump2b", "ump3b"])
    ]
    basic_mlb_crew = (
        basic_mlb_crew.groupby("fixture_key")
        .role_code.nunique()
        .loc[lambda counts: counts.eq(4)]
        .index
    )
    known = fixtures.assign(
        year=fixtures.date.str[:4].where(
            fixtures.date.ne(""), fixtures.date_as_written.str[:4]
        ),
        date_count=is_known(fixtures.date),
        venue_count=is_known(fixtures.venue),
        coach_count=fixtures.fixture_key.isin(coach.fixture_key),
        both_coaches=fixtures.fixture_key.isin(both),
        official_count=fixtures.fixture_key.isin(crew.fixture_key),
        four_mlb_bases=fixtures.fixture_key.isin(basic_mlb_crew),
        weather_count=is_known(fixtures.temperature_f)
        | is_known(fixtures.wind_mph)
        | is_known(fixtures.weather),
    )
    summary = (
        known.groupby(["sport", "competition", "feed", "year"], sort=True)
        .agg(
            fixture_rows=("fixture_key", "size"),
            exact_dates=("date_count", "sum"),
            venues=("venue_count", "sum"),
            any_coach=("coach_count", "sum"),
            both_head_coaches=("both_coaches", "sum"),
            any_official=("official_count", "sum"),
            four_mlb_umpire_assignments=("four_mlb_bases", "sum"),
            weather=("weather_count", "sum"),
        )
        .reset_index()
    )
    write_table(AUDIT, "context_coverage_2015_2021", summary)
    write_table(
        out, "TEAM_CONTEXT_BY_COMPETITION_YEAR", team_coverage(known, coach, crew)
    )
    scope_register(summary)
    tennis_history(out, offline)
    totals = {
        "fixture_records": len(fixtures),
        "coach_match_roles": len(coach),
        "official_match_roles": len(crew),
        "venue_year_provider_profiles": len(venues),
        "dated_staff_official_timeline_rows": len(timeline),
    }
    atomic_write(HOME / "summary.json", json.dumps(totals, indent=2).encode())
    print(json.dumps(totals, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--include-box-scores", action="store_true")
    args = parser.parse_args()
    main(args.offline, args.include_box_scores)
