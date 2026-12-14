"""Build dated research supplements and the 20-group inventory for each sport."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
from bs4 import BeautifulSoup

from . import cricket, rugby_league, soccer
from .alternatives_2021 import FRENCH_MONTHS
from .backfill_2021 import (
    LOCAL,
    ROOT,
    WINDOW,
    Capture,
    atomic_write,
    table,
    write_cricket_deliveries,
    write_table,
)
from .top20_scores_2021 import (
    atp_cup,
    concacaf,
    european_football,
    j1_openfootball,
    laver_cup,
    next_gen_finals,
    spring_league,
    sydney_afl,
)

DATA = LOCAL / "top20"
AUDIT = ROOT / "research/sport_models/data_audit_2021"
MISSING_CRICKET = "https://cricsheet.org/missing/"
SEASON_2020_21 = ("2020/21", "2020-21", "2020–21", "2020/2021", "2020-2021")


def cricket_archives(capture, out):
    selection = pd.read_csv(
        AUDIT / "top20_additions.csv", dtype=str, keep_default_na=False
    )
    cricket_scope = selection.loc[selection.sport.eq("Cricket")]
    archives = tuple(
        (row.source_lane, f"Cricket/{row.competition}")
        for row in cricket_scope.itertuples()
    )
    cache = cricket.Cache(capture.folder)
    available = []
    for stem, competition in archives:
        url = f"{cricket.DOWNLOADS}{stem}_json.zip"
        body = capture.get(url, competition)
        if body is None:
            continue
        digest = hashlib.sha256(body).hexdigest()
        cache.index[url] = {"cache_file": f"raw/{digest}", "sha256": digest}
        available.append((stem, competition))
    missing_body = capture.get(MISSING_CRICKET, "Cricsheet missing fixture list")
    if missing_body:
        digest = hashlib.sha256(missing_body).hexdigest()
        cache.index[MISSING_CRICKET] = {"cache_file": f"raw/{digest}", "sha256": digest}
    if not available:
        raise ValueError("No expansion cricket archive available")

    normalized = cricket.build(
        cache,
        out,
        since=WINDOW[0],
        until="2022-01-01",
        archives=tuple(available),
        include_seasons=SEASON_2020_21,
    )
    manifest = out / "MATCHES.csv"
    deliveries = write_cricket_deliveries(cache, manifest, out, tuple(available))
    matches = pd.read_csv(manifest, dtype=str, keep_default_na=False)
    matches["calendar_2021"] = matches.start_date.between(*WINDOW)
    matches["season_2020_21"] = matches.season.isin(SEASON_2020_21)
    counts = matches.groupby("competition").agg(
        combined=("match_id", "size"),
        calendar_2021=("calendar_2021", "sum"),
        season_2020_21=("season_2020_21", "sum"),
    )
    write_table(out, "WINDOWS", counts.reset_index())
    missing = []
    if missing_body:
        for (section, gender), dates in cricket.parse_missing(missing_body).items():
            for day, fixture in dates:
                if WINDOW[0] <= day <= WINDOW[1]:
                    missing.append(
                        {
                            "section": section,
                            "gender": gender,
                            "date": day,
                            "fixture": fixture,
                            "source_url": MISSING_CRICKET,
                        }
                    )
    if missing:
        write_table(out, "SOURCE_LISTED_MISSING_2021", pd.DataFrame(missing))
    return {
        "archives_selected": len(archives),
        "archives_read": len(available),
        "windows": counts.to_dict("index"),
        "source_listed_missing_calendar_2021": len(missing) if missing_body else None,
        "batting_rows": normalized["PLAYER_BATTING"],
        "bowling_rows": normalized["PLAYER_BOWLING"],
        **deliveries,
    }


PRO_D2_TEAMS = {
    "AS Béziers Hérault": "Béziers",
    "Aviron Bayonnais": "Bayonne",
    "Biarritz Olympique": "Biarritz",
    "Colomiers Rugby": "Colomiers",
    "FC Grenoble Rugby": "Grenoble",
    "Oyonnax Rugby": "Oyonnax",
    "Provence Rugby": "Provence",
    "RC Narbonne": "Narbonne",
    "RC Vannes": "Vannes",
    "Rouen Normandie Rugby": "Rouen",
    "Soyaux Angoulême XV": "Soyaux Angoulême",
    "SU Agen": "Agen",
    "Stade Aurillacois": "Aurillac",
    "Stade Montois Rugby": "Mont-de-Marsan",
    "US Carcassonnaise": "Carcassonne",
    "US Montauban": "Montauban",
    "USON Nevers": "Nevers",
    "USAP Perpignan": "Perpignan",
    "Valence Romans Drôme Rugby": "Valence Romans",
    "US Bressane": "Bourg-en-Bresse",
}


def prod2(capture, out):
    rows = []
    for season in (2020, 2021):
        url = f"https://www.rugbyallgames.com/matchs?competition=pro-d2&saison={season}-{season + 1}"
        soup = BeautifulSoup(
            capture.require(url, "Rugby All Games Pro D2 dates and results"),
            "html.parser",
        )
        for match in soup.select('main div[role="group"][aria-label]'):
            label = match["aria-label"]
            data = re.fullmatch(
                r"(.+) (\d+), (.+) (\d+), ([^,]+), (\d{2})/(\d{2})", label
            )
            if data is None:
                raise ValueError(f"Unrecognized Pro D2 result {label}")
            home, hs, away, aws, round_label, day, month = data.groups()
            match_date = date(
                season + (int(month) < 8), int(month), int(day)
            ).isoformat()
            round_name = (
                f"Journée {round_label[1:]}"
                if re.fullmatch(r"R\d+", round_label)
                else round_label
            )
            rows.append(
                {
                    "competition": "Rugby Union/Pro D2",
                    "season_start": season,
                    "round": round_name,
                    "home_team": PRO_D2_TEAMS.get(home, home),
                    "away_team": PRO_D2_TEAMS.get(away, away),
                    "reported_match_date": match_date,
                    "source_home_score": int(hs),
                    "source_away_score": int(aws),
                    "source_url": url,
                }
            )
    fixtures = pd.DataFrame(rows)
    fixtures = fixtures.loc[
        fixtures.season_start.eq(2020) | fixtures.reported_match_date.between(*WINDOW)
    ]
    keys = ["round", "home_team", "away_team"]
    if fixtures.duplicated(["season_start", *keys]).any():
        raise ValueError("Duplicate Pro D2 fixture in alternate source")
    path = ROOT / "research/bulk_history/rugby_union/v30.1/GAMES.csv"
    held = pd.read_csv(path, low_memory=False)
    eligible = held.competition.eq("Rugby Union/Pro D2") & held.season.isin(
        ("2020–21", "2021–22")
    )
    held = held.loc[
        eligible,
        [
            *keys,
            "season",
            "game_id",
            "date",
            "date_precision",
            "home_score",
            "away_score",
        ],
    ].copy()
    held["season_start"] = held.season.str.slice(0, 4).astype(int)
    keys.insert(0, "season_start")
    joined = fixtures.merge(held, on=keys, how="left", validate="one_to_one")
    agrees = joined.source_home_score.eq(
        joined.home_score
    ) & joined.source_away_score.eq(joined.away_score)
    joined["link_status"] = "SCORE_CONFLICT"
    joined.loc[joined.game_id.isna(), "link_status"] = "SOURCE_ONLY"
    joined.loc[agrees, "link_status"] = "EXACT_SCORE"
    write_table(out, "DATED_RESULTS", joined)
    return {
        "competition": "Rugby Union/Pro D2",
        "combined": len(joined),
        "calendar_2021": int(joined.reported_match_date.between(*WINDOW).sum()),
        "season_2020_21": int(joined.season_start.eq(2020).sum()),
        "crosswalk": joined.link_status.value_counts().to_dict(),
        "matched_previous_round_dates": int(
            (agrees & joined.date_precision.eq("first day of round")).sum()
        ),
    }


def argentina(capture, out):
    rows = []
    for source_season in ("2020", "2021"):
        url = f"https://raw.githubusercontent.com/openfootball/south-america/master/argentina/{source_season}_ar1.txt"
        raw = capture.require(url, "OpenFootball Argentina Primera Division")
        for match in soccer.parse_fbtxt(raw.decode("utf-8-sig"), source_season):
            if not WINDOW[0] <= match["date"] <= WINDOW[1] or match["ft"] is None:
                continue
            ht = match["ht"] or (None, None)
            pens = match["pen"] or (None, None)
            rows.append(
                {
                    "competition": "Soccer/Argentine Primera División",
                    "source_season": source_season,
                    "date": match["date"],
                    "home": match["home"],
                    "away": match["away"],
                    "round": match["round"],
                    "ft_home": match["ft"][0],
                    "ft_away": match["ft"][1],
                    "ht_home": ht[0],
                    "ht_away": ht[1],
                    "pen_home": pens[0],
                    "pen_away": pens[1],
                    "kickoff_local": match["time"],
                    "source_url": url,
                }
            )
    frame = pd.DataFrame(rows)
    if frame.duplicated(["date", "home", "away"]).any():
        raise ValueError("Duplicate dated Argentine result")
    write_table(out, "RESULTS", frame)
    return {
        "combined": len(frame),
        "calendar_2021": len(frame),
        "season_2020_21": None,
        "published_half_time_scores": int(frame.ht_home.notna().sum()),
        "archive_labels": frame.source_season.value_counts().to_dict(),
    }


OLYMPIC_EVENTS = {
    "19004600": "Men's singles",
    "19004709": "Women's singles",
    "19004671": "Men's doubles",
    "19004780": "Women's doubles",
    "19004818": "Mixed doubles",
}


def olympic_tennis(capture, out):
    base = "https://www.olympedia.org/results/"
    rows = []
    for event_id, event in OLYMPIC_EVENTS.items():
        url = base + event_id
        soup = BeautifulSoup(
            capture.require(url, "Olympedia Tokyo tennis draws"), "html.parser"
        )
        for match_table in soup.select("table"):
            header = match_table.select_one("tr th")
            if header is None or header.get_text(strip=True) != "Match":
                continue
            heading = match_table.find_previous("h2")
            for tr in match_table.select("tr")[1:]:
                cells = tr.find_all("td", recursive=False)
                if len(cells) != 8 or cells[0].find("a", href=True) is None:
                    raise ValueError(f"Unexpected Olympic draw table in {url}")
                locator = cells[0].find("a", href=True)["href"]
                day = cells[1].get_text(" ", strip=True)
                date_part = re.match(r"(\d{1,2}) ([A-Za-z]{3})\b", day)
                exact = (
                    date(
                        2021, soccer.MONTHS[date_part[2].lower()], int(date_part[1])
                    ).isoformat()
                    if date_part
                    else ""
                )
                score = cells[4].get_text(" ", strip=True)
                score_pair = re.fullmatch(r"(\d+)\s*[–-]\s*(\d+)", score)
                participants = {}
                for side, column in (("a", 2), ("b", 5)):
                    people = cells[column].select('a[href^="/athletes/"]')
                    participants[f"players_{side}"] = " | ".join(
                        a.get_text(" ", strip=True) for a in people
                    )
                    participants[f"athlete_ids_{side}"] = " | ".join(
                        a["href"].rsplit("/", 1)[-1] for a in people
                    )
                    participants[f"country_{side}"] = cells[column + 1].get_text(
                        " ", strip=True
                    )
                rows.append(
                    {
                        "event": event,
                        "round": heading.get_text(" ", strip=True),
                        "match_id": locator.rsplit("/", 1)[-1],
                        "match_date": exact,
                        "score_reported": score,
                        "sets_a": score_pair[1] if score_pair else "",
                        "sets_b": score_pair[2] if score_pair else "",
                        "source_url": url,
                        "source_match_url": urljoin(url, locator),
                        **participants,
                    }
                )
    frame = pd.DataFrame(rows)
    if frame.match_id.duplicated().any():
        raise ValueError("Duplicate Olympic tennis match")
    write_table(out, "MATCHES", frame)
    return {
        "calendar_2021": len(frame),
        "season_2020_21": None,
        "exact_dates": int(frame.match_date.ne("").sum()),
        "events": frame.event.value_counts().to_dict(),
    }


def olympic_tennis_boxes(capture, out):
    source = capture.folder.with_name("olympic_tennis")
    archive = Capture(source, capture.offline)
    held = pd.read_csv(source / "tables/MATCHES.csv", dtype=str, keep_default_na=False)
    rows = []
    for match in held.itertuples(index=False):
        body = archive.get(
            match.source_match_url, "Olympedia Tokyo tennis individual match"
        )
        row = {
            "match_id": match.match_id,
            "event": match.event,
            "draw_date": match.match_date,
            "detail_date": "",
            "match_date": match.match_date,
            "coverage": "BODY_NOT_HELD",
            "source_url": match.source_match_url,
        }
        if not body:
            rows.append(row)
            continue
        soup = BeautifulSoup(body, "html.parser")
        date_heading = soup.find("th", string="Date")
        if (
            date_heading is not None
            and date_heading.find_next_sibling("td") is not None
        ):
            label = date_heading.find_next_sibling("td").get_text(" ", strip=True)
            day = re.match(r"(\d{1,2}) ([A-Za-z]+) 2021\b", label)
            if day:
                row["detail_date"] = date(
                    2021, soccer.MONTHS[day[2][:3].lower()], int(day[1])
                ).isoformat()
        score_table = next(
            (
                t
                for t in soup.select("table")
                if [th.get_text(" ", strip=True) for th in t.select("th")][:3]
                == ["Competitor", "NOC", "Sets Won"]
            ),
            None,
        )
        row["coverage"] = "NO_STANDARD_SET_BOX"
        competitor_table = next(
            (
                t
                for t in soup.select("table")
                if [th.get_text(" ", strip=True) for th in t.select("th")][:2]
                == ["Competitor", "NOC"]
            ),
            None,
        )
        if competitor_table is not None and not (match.sets_a or match.sets_b):
            text = competitor_table.get_text(" ", strip=True)
            listed_ids = {
                a["href"].rsplit("/", 1)[-1]
                for a in competitor_table.select('a[href^="/athletes/"]')
            }
            expected_ids = set(
                match.athlete_ids_a.split(" | ") + match.athlete_ids_b.split(" | ")
            )
            if listed_ids == expected_ids and re.search(
                r"\bwalkover\b", text, flags=re.IGNORECASE
            ):
                row["coverage"] = "WALKOVER"
                row["match_date"] = match.match_date or row["detail_date"]
        if score_table is not None:
            teams = {}
            for line in score_table.select("tbody tr") or score_table.select("tr")[1:]:
                ids = tuple(
                    sorted(
                        a["href"].rsplit("/", 1)[-1]
                        for a in line.select('a[href^="/athletes/"]')
                    )
                )
                cells = [cell.get_text(" ", strip=True) for cell in line.select("td")]
                if ids and len(cells) >= 3:
                    teams[ids] = cells[2:]
            a = teams.get(tuple(sorted(match.athlete_ids_a.split(" | "))), [])
            b = teams.get(tuple(sorted(match.athlete_ids_b.split(" | "))), [])
            if (
                a
                and b
                and (a[0], b[0]) == (match.sets_a, match.sets_b)
                and len(a) == len(b)
                and len(a) > 1
            ):
                row["coverage"] = "SETS_RECONCILED"
                row["set_scores_a"], row["set_scores_b"] = (
                    " | ".join(a[1:]),
                    " | ".join(b[1:]),
                )
                row["match_date"] = match.match_date or row["detail_date"]
            elif match.sets_a or match.sets_b:
                row["coverage"] = "IDENTITY_OR_SET_SCORE_CONFLICT"
        if (
            match.match_date
            and row["detail_date"]
            and match.match_date != row["detail_date"]
        ):
            row["coverage"] = "DATE_CONFLICT"
            row["match_date"] = ""
        rows.append(row)
    frame = pd.DataFrame(rows)
    write_table(out, "MATCH_SET_BOXES", frame)
    return {
        "fixtures": len(frame),
        "status": frame.coverage.value_counts().to_dict(),
        "exact_dates": int(frame.match_date.ne("").sum()),
        "new_exact_dates": int(
            (frame.draw_date.eq("") & frame.match_date.ne("")).sum()
        ),
    }


OLYMPIC_TEAM_EVENTS = {
    "19001250": "Men's Olympic basketball",
    "19001285": "Women's Olympic basketball",
    "18001550": "Olympic baseball",
}


def olympic_team(capture, out):
    fixtures, lines, players = [], [], []
    corrections = pd.read_csv(
        AUDIT / "olympic_baseball_corrections.csv", dtype=str, keep_default_na=False
    )
    held_corrections = {}
    for item in corrections.itertuples(index=False):
        if capture.get(item.source_url, "Samurai Japan official box score corrections"):
            key = item.game_id, item.nation, item.athlete_id
            held_corrections.setdefault(key, []).append(item)
    for event_id, event in OLYMPIC_TEAM_EVENTS.items():
        url = f"https://www.olympedia.org/results/{event_id}"
        source = BeautifulSoup(capture.require(url, event), "html.parser")
        for section in source.select("table"):
            header = section.select_one("tr th")
            if header is None or header.get_text(strip=True) != "Match":
                continue
            for match in section.select("tr")[1:]:
                cells = match.find_all("td", recursive=False)
                if len(cells) != 8:
                    raise ValueError(f"Unexpected Olympic fixture layout in {url}")
                item = cells[0].select_one('a[href^="/results/"]')
                match_url = urljoin(url, item["href"])
                game_id = item["href"].rsplit("/", 1)[-1]
                day = re.match(
                    r"(\d{1,2}) ([A-Za-z]{3})\b", cells[1].get_text(" ", strip=True)
                )
                match_date = (
                    date(2021, soccer.MONTHS[day[2].lower()], int(day[1])).isoformat()
                    if day
                    else ""
                )
                result = re.fullmatch(
                    r"(\d+)\s*[–-]\s*(\d+)", cells[4].get_text(" ", strip=True)
                )
                nations = [cells[i].get_text(" ", strip=True) for i in (3, 6)]
                points = [int(result[1]), int(result[2])] if result else []
                base = {
                    "event": event,
                    "game_id": game_id,
                    "date": match_date,
                    "source_url": match_url,
                }
                status = "BOX_NOT_HELD"
                detail = capture.get(match_url, event)
                if detail:
                    status = "BOX_CONFLICT_OR_INCOMPLETE"
                    soup = BeautifulSoup(detail, "html.parser")
                    line_table = next(
                        (
                            t
                            for t in soup.select("table")
                            if t.select_one("tr th")
                            and t.select_one("tr th").get_text(strip=True) == "Number"
                        ),
                        None,
                    )
                    line_data, box_data = [], []
                    if line_table:
                        for row in line_table.select("tr")[1:]:
                            values = [
                                cell.get_text(" ", strip=True)
                                for cell in row.select("td")
                            ]
                            if (
                                len(values) > 3
                                and values[2] in nations
                                and values[3].isdigit()
                            ):
                                line_data.append(
                                    {
                                        **base,
                                        "nation": values[2],
                                        "team": values[1],
                                        "score": int(values[3]),
                                        "period_scores": " | ".join(values[4:-1]),
                                    }
                                )
                    exact_scores = (
                        len(line_data) == 2
                        and [line["nation"] for line in line_data] == nations
                        and [line["score"] for line in line_data] == points
                    )
                    box_tables = [
                        t
                        for t in soup.select("table")
                        if t.select_one("tr th")
                        and t.select_one("tr th").get_text(strip=True) == "Pos"
                    ]
                    if exact_scores and len(box_tables) == 2:
                        for box, line in zip(box_tables, line_data, strict=True):
                            heading = box.find_previous(["h2", "h3", "h4"])
                            if (
                                heading is None
                                or heading.get_text(" ", strip=True) != line["team"]
                            ):
                                break
                            headers = [
                                h.get_text(" ", strip=True)
                                for h in box.select("tr")[0].select("th")
                            ]
                            is_baseball = event == "Olympic baseball"
                            strikeouts = walks = 0
                            for index, header in enumerate(headers):
                                if is_baseball and header == "Strikeouts":
                                    strikeouts += 1
                                    headers[index] = (
                                        "Batting strikeouts"
                                        if strikeouts == 1
                                        else "Pitching strikeouts"
                                    )
                                if is_baseball and header == "Walks":
                                    walks += 1
                                    headers[index] = (
                                        "Batting walks"
                                        if walks == 1
                                        else "Pitching walks"
                                    )
                            reported = []
                            for row in box.select("tr")[1:]:
                                who = row.select_one('a[href^="/athletes/"]')
                                if who is None:
                                    continue
                                cells_ = [
                                    cell.get_text(" ", strip=True)
                                    for cell in row.select("td")
                                ]
                                if len(cells_) != len(headers):
                                    continue
                                metrics = {
                                    rugby_league._snake(key): val
                                    for key, val in zip(headers, cells_, strict=True)
                                    if key and key != "Competitor"
                                }
                                athlete_id = who["href"].rsplit("/", 1)[-1]
                                for correction in held_corrections.get(
                                    (game_id, line["nation"], athlete_id), []
                                ):
                                    if metrics.get(correction.field) not in (
                                        correction.published_value,
                                        correction.verified_value,
                                    ):
                                        raise ValueError(
                                            f"Olympic box changed for {game_id} {athlete_id} {correction.field}"
                                        )
                                    metrics[f"{correction.field}_as_published"] = (
                                        metrics[correction.field]
                                    )
                                    metrics[correction.field] = (
                                        correction.verified_value
                                    )
                                    metrics[f"{correction.field}_source_url"] = (
                                        correction.source_url
                                    )
                                reported.append(
                                    {
                                        **base,
                                        "nation": line["nation"],
                                        "athlete_id": athlete_id,
                                        "player": who.get_text(" ", strip=True),
                                        **metrics,
                                    }
                                )
                            scoring_key = "runs" if is_baseball else "points"
                            tally = [p.get(scoring_key, "") for p in reported]
                            if not tally or any(
                                score not in {"", "-", "–", "—"} and not score.isdigit()
                                for score in tally
                            ):
                                break
                            if (
                                sum(int(score) for score in tally if score.isdigit())
                                != line["score"]
                            ):
                                break
                            box_data.extend(reported)
                        else:
                            status = "PLAYER_SCORES_RECONCILED"
                            players.extend(box_data)
                    if exact_scores:
                        lines.extend(line_data)
                fixtures.append(
                    {
                        **base,
                        "round": section.find_previous("h2").get_text(" ", strip=True),
                        "nation_a": nations[0],
                        "nation_b": nations[1],
                        "score_a": points[0] if points else None,
                        "score_b": points[1] if points else None,
                        "status": status,
                        "tournament_source_url": url,
                    }
                )
    results = pd.DataFrame(fixtures)
    if results.game_id.duplicated().any():
        raise ValueError("Duplicate Olympic team game ID")
    write_table(out, "FIXTURES", results)
    if lines:
        write_table(out, "TEAM_LINES", pd.DataFrame(lines))
    if players:
        boxes = pd.DataFrame(players)
        if boxes.duplicated(["game_id", "nation", "athlete_id"]).any():
            raise ValueError("Duplicate Olympic team player key")
        write_table(out, "PLAYER_BOXES", boxes)
    counts = (
        results.groupby(["event", "status"])
        .size()
        .unstack(fill_value=0)
        .to_dict("index")
    )
    baseball = results[results.event.eq("Olympic baseball")]
    return {
        "windows": {
            "olympic_baseball": {
                "calendar_2021": len(baseball),
                "season_2020_21": None,
                "private_folder": "top20/olympic_team",
            }
        },
        "fixtures": len(results),
        "player_rows": len(players),
        "event_coverage": counts,
    }


STATE_RUGBY = {
    "nswrl": {
        162: "NSW Women's Premiership",
        159: "Jersey Flegg Cup",
        144: "SG Ball Cup",
        143: "Harold Matthews Cup",
    },
    "qrl": {179: "QRL Women's Premiership"},
}


def state_rugby(capture, out):
    rows, attempts = [], []
    for host, competitions in STATE_RUGBY.items():
        for comp_id, name in competitions.items():
            base = (
                f"https://www.{host}.com.au/draw/data?competition={comp_id}&season=2021"
            )
            body = capture.get(base, name)
            if not body:
                attempts.append(
                    {
                        "competition": name,
                        "round": "",
                        "status": "INDEX_MISSING",
                        "source_url": base,
                    }
                )
                continue
            initial = json.loads(body)
            if (
                str(initial.get("selectedCompetitionId")),
                str(initial.get("selectedSeasonId")),
            ) != (
                str(comp_id),
                "2021",
            ):
                attempts.append(
                    {
                        "competition": name,
                        "round": "",
                        "status": "INDEX_CONFLICT",
                        "source_url": base,
                    }
                )
                continue
            rounds = {str(rd["value"]) for rd in initial.get("filterRounds", [])}
            selected = str(initial.get("selectedRoundId", ""))
            for round_id in sorted(rounds | {selected}, key=int):
                url = base if round_id == selected else f"{base}&round={round_id}"
                raw = body if round_id == selected else capture.get(url, name)
                state = "ROUND_NOT_HELD"
                if raw:
                    data = json.loads(raw)
                    identity = (
                        str(data.get(key))
                        for key in (
                            "selectedCompetitionId",
                            "selectedSeasonId",
                            "selectedRoundId",
                        )
                    )
                    state = "IDENTITY_CONFLICT"
                    if tuple(identity) == (str(comp_id), "2021", round_id):
                        state = "HELD"
                        for match in data.get("fixtures", []):
                            path = match.get("matchCentreUrl", "")
                            if match.get("type") != "Match" or not path:
                                continue
                            home, away = (
                                match[side] for side in ("homeTeam", "awayTeam")
                            )
                            kickoff = (match.get("clock") or {}).get(
                                "kickOffTimeLong", ""
                            )
                            timezone = (
                                "Australia/Brisbane"
                                if host == "qrl"
                                else "Australia/Sydney"
                            )
                            local_day = (
                                pd.Timestamp(kickoff)
                                .tz_convert(timezone)
                                .date()
                                .isoformat()
                                if kickoff
                                else ""
                            )
                            rows.append(
                                {
                                    "competition": name,
                                    "competition_id": comp_id,
                                    "season": 2021,
                                    "round_id": round_id,
                                    "round": match.get("roundTitle"),
                                    "status": match.get("matchState"),
                                    "date": local_day,
                                    "kickoff_utc": kickoff,
                                    "home": home.get("nickName"),
                                    "away": away.get("nickName"),
                                    "home_id": home.get("teamId"),
                                    "away_id": away.get("teamId"),
                                    "home_score": home.get("score"),
                                    "away_score": away.get("score"),
                                    "venue": match.get("venue"),
                                    "source_url": url,
                                    "source_match_url": urljoin(url, path),
                                }
                            )
                attempts.append(
                    {
                        "competition": name,
                        "round": round_id,
                        "status": state,
                        "source_url": url,
                    }
                )
    audit = pd.DataFrame(attempts)
    frame = pd.DataFrame(rows)
    if frame.empty or frame.source_match_url.duplicated().any():
        raise ValueError(
            "No state rugby fixtures, or more than one round lists the same match"
        )
    write_table(out, "ROUND_COVERAGE", audit)
    write_table(out, "FIXTURES", frame)
    scored = frame[
        frame.status.eq("FullTime")
        & frame.home_score.notna()
        & frame.away_score.notna()
    ]
    windows = {
        f"state_{comp_id}": {
            "calendar_2021": int(
                scored.loc[scored.competition_id.eq(comp_id), "date"]
                .between(*WINDOW)
                .sum()
            ),
            "season_2020_21": None,
            "private_folder": "top20/state_rugby",
        }
        for groups in STATE_RUGBY.values()
        for comp_id in groups
        if frame.competition_id.eq(comp_id).any()
    }
    return {
        "fixtures": len(frame),
        "completed_scored": len(scored),
        "windows": windows,
        "round_coverage": audit.groupby(["competition", "status"])
        .size()
        .unstack(fill_value=0)
        .to_dict("index"),
    }


def state_rugby_boxes(capture, out):
    fixtures = pd.read_csv(
        capture.folder.with_name("state_rugby") / "tables/FIXTURES.csv",
        low_memory=False,
    )
    fixtures = fixtures.loc[
        fixtures.status.eq("FullTime")
        & fixtures.home_score.notna()
        & fixtures.away_score.notna()
    ]
    coverage, rosters, players, teams, events = [], [], [], [], []
    for fixture in fixtures.itertuples(index=False):
        url = fixture.source_match_url + "data"
        body = capture.get(url, f"NRL network 2021 {fixture.competition} match centre")
        status = "BODY_NOT_HELD"
        game_id, has_players, has_rosters, has_timeline, has_teams = (
            "",
            False,
            False,
            False,
            False,
        )
        if body:
            data = json.loads(body)
            game_id = str(data.get("matchId", ""))
            boxes = [data.get(f"{side}Team", {}) for side in ("home", "away")]
            expected_start = pd.to_datetime(
                fixture.kickoff_utc, utc=True, errors="coerce"
            )
            observed_start = pd.to_datetime(
                data.get("startTime"), utc=True, errors="coerce"
            )
            exact = (
                observed_start == expected_start
                and data.get("matchState") == "FullTime"
                and all(
                    team.get("teamId") == getattr(fixture, f"{side}_id")
                    and team.get("score") == getattr(fixture, f"{side}_score")
                    for side, team in zip(("home", "away"), boxes, strict=True)
                )
            )
            status = "FIXTURE_CONFLICT"
            if game_id and exact:
                status = "RECONCILED"
                base = {
                    "competition": fixture.competition,
                    "game_id": game_id,
                    "date": fixture.date,
                    "source_url": url,
                }
                stats = data.get("stats") or {}
                timeline = data.get("timeline") or []
                has_players = all(
                    (stats.get("players") or {}).get(f"{side}Team")
                    for side in ("home", "away")
                )
                has_rosters = all(team.get("players") for team in boxes)
                has_timeline = bool(timeline)
                has_teams = bool(stats.get("groups"))
                for side, team in zip(("home", "away"), boxes, strict=True):
                    side_info = {**base, "side": side, "team_id": team["teamId"]}
                    for p in team.get("players", []):
                        rosters.append(
                            {
                                **side_info,
                                "player_id": p.get("playerId"),
                                "jersey": p.get("number"),
                                "player_name": f"{p.get('firstName', '')} {p.get('lastName', '')}".strip(),
                                "position": p.get("position"),
                            }
                        )
                    for p in (stats.get("players") or {}).get(f"{side}Team", []):
                        metrics = {
                            rugby_league._snake(key): value
                            for key, value in p.items()
                            if key not in rugby_league.NRL_PLAYER_DROP | {"playerId"}
                            and not rugby_league.PRICE_WORDS.search(
                                rugby_league._snake(key)
                            )
                            and not isinstance(value, (dict, list))
                        }
                        players.append(
                            {**side_info, "player_id": p.get("playerId"), **metrics}
                        )
                    for group in stats.get("groups", []):
                        for stat in group.get("stats", []):
                            measure = rugby_league._snake(stat.get("title", ""))
                            if rugby_league.PRICE_WORDS.search(measure):
                                continue
                            value = stat.get(f"{side}Value") or {}
                            teams.append(
                                {
                                    **side_info,
                                    "group": group.get("title"),
                                    "stat": measure,
                                    "value": value.get("value"),
                                    "numerator": value.get("numerator"),
                                    "denominator": value.get("denominator"),
                                    "units": stat.get("units"),
                                }
                            )
                for index, item in enumerate(timeline, 1):
                    events.append(
                        {
                            **base,
                            "source_sequence": index,
                            "seconds": item.get("gameSeconds"),
                            "event": item.get("type"),
                            "team_id": item.get("teamId"),
                            "player_id": item.get("playerId"),
                            "home_score": item.get("homeScore"),
                            "away_score": item.get("awayScore"),
                        }
                    )
        coverage.append(
            {
                "competition": fixture.competition,
                "source_url": url,
                "game_id": game_id,
                "status": status,
                "both_team_lists": has_rosters,
                "both_player_stats": has_players,
                "team_stats": has_teams,
                "timeline": has_timeline,
            }
        )
    checked = pd.DataFrame(coverage)
    if checked.loc[checked.status.eq("RECONCILED"), "game_id"].duplicated().any():
        raise ValueError("Duplicate NRL network match ID")
    write_table(out, "COVERAGE", checked)
    for name, rows in (
        ("TEAM_SHEETS", rosters),
        ("PLAYER_STATS", players),
        ("TEAM_STATS", teams),
        ("TIMELINE", events),
    ):
        if rows:
            write_table(out, name, pd.DataFrame(rows))
    counts = checked.groupby("competition")[
        ["both_team_lists", "both_player_stats", "team_stats", "timeline"]
    ].sum()
    return {
        "fixtures": len(checked),
        "status": checked.status.value_counts().to_dict(),
        "detail_coverage": counts.to_dict("index"),
        "player_rows": len(players),
    }


def elite2(capture, out):
    rows = []
    for season in ("2020-2021", "2021-2022"):
        url = f"https://treizemondial.fr/calendrier-et-resultats-elite-2-{season}/"
        soup = BeautifulSoup(
            capture.require(url, "Treize Mondial Elite 2 results"), "html.parser"
        )
        for fixture_table in soup.select("article table"):
            label = date_from = date_to = ""
            for row in fixture_table.select("tr"):
                cells = row.find_all("td", recursive=False)
                text = [cell.get_text(" ", strip=True) for cell in cells]
                if len(text) == 1:
                    label = text[0]
                    dates = re.fullmatch(
                        r"\w+ (\d{1,2})(?:ER)?(?:\s*[-–]\s*(\d{1,2}))? (\w+) (\d{4})",
                        label.upper(),
                    )
                    date_from = date_to = ""
                    if dates:
                        first, last, month, year = dates.groups()
                        month_no = FRENCH_MONTHS.index(month) + 1
                        date_from = date(int(year), month_no, int(first)).isoformat()
                        date_to = date(
                            int(year), month_no, int(last or first)
                        ).isoformat()
                if len(text) != 3 or (
                    season == "2021-2022" and not WINDOW[0] <= date_from <= WINDOW[1]
                ):
                    continue
                score = re.match(r"(\d+)\s*[-–]\s*(\d+)(\*)?", text[1])
                status = "UNRESOLVED"
                if text[1].casefold() == "annulé":
                    status = "CANCELLED"
                if score:
                    status = "STARRED_SCORE" if score[3] else "SCORED"
                anchor = cells[1].find("a", href=True)
                rows.append(
                    {
                        "season": season,
                        "date_from": date_from,
                        "date_to": date_to,
                        "date_label": label,
                        "home": text[0],
                        "away": text[2],
                        "status": status,
                        "home_score": int(score[1]) if score else None,
                        "away_score": int(score[2]) if score else None,
                        "source_url": url,
                        "source_match_url": anchor["href"] if anchor else "",
                    }
                )
    frame = pd.DataFrame(rows)
    write_table(out, "FIXTURES", frame)
    scored = frame[frame.status.eq("SCORED")]
    return {
        "calendar_2021": int(scored.date_from.between(*WINDOW).sum()),
        "season_2020_21": int(scored.season.eq("2020-2021").sum()),
        "exact_dates": int(
            scored.date_from.ne("").mul(scored.date_from.eq(scored.date_to)).sum()
        ),
        "fixture_statuses": frame.groupby(["season", "status"])
        .size()
        .unstack(fill_value=0)
        .to_dict("index"),
    }


def cpbl_public(capture, out):
    catalog = "https://data.gov.tw/en/datasets/11273"
    url = "https://ws.sports.gov.tw/FS01/FilePath/1/relfile/164/10276/770c3630-1dbe-47c2-ac94-330bb07283a7.csv"
    published = table(capture.require(url, "Taiwan government CPBL annual totals"))
    published = published.rename(
        columns={
            "年度": "roc_year",
            "職棒年": "league_year",
            "場次": "matches_reported",
        }
    )
    current = published.loc[
        published.roc_year.eq("110"), ["roc_year", "league_year", "matches_reported"]
    ].copy()
    if len(current) != 1:
        raise ValueError("Expected one Taiwanese calendar-2021 league total")
    current["calendar_year"] = current.roc_year.astype(int) + 1911
    current["source_url"], current["catalog_url"] = url, catalog
    write_table(out, "ANNUAL_TOTAL", current)
    return {
        "calendar_year": int(current.calendar_year.iat[0]),
        "matches_reported": int(current.matches_reported.iat[0]),
        "grain": "annual aggregate",
    }


def soccer_half_time(_, out):
    baseline = ROOT / "research/bulk_history/soccer/v30.1"
    fixtures = pd.read_csv(baseline / "MATCHES.csv", low_memory=False)
    scoped = fixtures.date.between(*WINDOW) | fixtures.season.isin(SEASON_2020_21)
    nominations = fixtures.loc[
        scoped
        & fixtures.status.eq("PLAYED")
        & fixtures.ht_home.isna()
        & fixtures.ht_away.isna()
        & fixtures.ft_home.notna()
        & fixtures.ft_away.notna()
    ].copy()
    prior = LOCAL / "alternatives_2021/soccer/tables/BUNDESLIGA_HALF_TIME_CROSSWALK.csv"
    if prior.exists():
        fixed = pd.read_csv(prior, usecols=["match_id", "status"])
        nominations = nominations[
            ~nominations.match_id.isin(
                fixed.loc[
                    fixed.status.isin(
                        ("MISSING_HALF_TIME_RECOVERED", "HALF_TIME_CONFLICT")
                    ),
                    "match_id",
                ]
            )
        ]
    events = pd.read_csv(baseline / "EVENTS.csv", low_memory=False)
    proposed = events.loc[
        events.match_id.isin(nominations.match_id)
        & events.event_type.isin(("GOAL", "PENALTY_GOAL", "OWN_GOAL"))
    ]
    per_match = {key: rows for key, rows in proposed.groupby("match_id", sort=False)}
    rows = []
    for match in nominations.itertuples(index=False):
        ht = (0, 0)
        sources = ""
        method = "DERIVED_SCORELESS_REGULATION"
        if (match.ft_home, match.ft_away) != (0, 0):
            goals = per_match.get(match.match_id)
            if goals is None or not goals.side.isin(("home", "away")).all():
                continue
            if (
                not goals.period.isin(("1H", "2H")).all()
                or not goals.minute.gt(0).all()
            ):
                continue
            # An unlabeled boundary minute can put a stoppage-time goal into the wrong half.
            if (goals.minute.between(45, 49) & goals.stoppage.isna()).any():
                continue
            totals = goals.side.value_counts()
            if (totals.get("home", 0), totals.get("away", 0)) != (
                match.ft_home,
                match.ft_away,
            ):
                continue
            first = goals.loc[goals.period.eq("1H"), "side"].value_counts()
            ht = (int(first.get("home", 0)), int(first.get("away", 0)))
            sources = " | ".join(sorted(set(goals.source_url.dropna())))
            method = "DERIVED_RECONCILED_GOALS"
        rows.append(
            {
                "match_id": match.match_id,
                "competition": match.competition,
                "season": match.season,
                "date": match.date,
                "ft_home": int(match.ft_home),
                "ft_away": int(match.ft_away),
                "ht_home": ht[0],
                "ht_away": ht[1],
                "method": method,
                "fixture_source_url": match.source_url,
                "events_source_urls": sources,
            }
        )
    facts = pd.DataFrame(rows)
    write_table(out, "HALF_TIME_SUPPLEMENT", facts)
    return {
        "missing_pairs_reviewed": len(nominations),
        "filled": len(facts),
        "methods": facts.method.value_counts().to_dict(),
        "competitions": facts.competition.value_counts().to_dict(),
    }


def inventory(folder):
    """Preserve the owner's original groups and expose source-specific coverage for the additions."""
    original = pd.read_csv(
        AUDIT / "backfill_register.csv", dtype=str, keep_default_na=False
    )
    additions = pd.read_csv(
        AUDIT / "top20_additions.csv", dtype=str, keep_default_na=False
    )
    additions["rank"] = additions["rank"].astype(int)
    if (
        set(original.sport) != set(additions.sport)
        or not original.groupby("sport").size().eq(10).all()
    ):
        raise ValueError("Expected 10 original groups for each expanded sport")
    if (
        not additions.groupby("sport")["rank"]
        .apply(lambda ranks: sorted(ranks) == list(range(11, 21)))
        .all()
    ):
        raise ValueError("Expected ranks 11 to 20 exactly once per sport")

    primary = pd.read_csv(AUDIT / "primary_competitions.csv", low_memory=False)
    primary = primary[
        primary.period.isin(
            (
                "calendar_2021",
                "season_2020_21",
                "season_2020-21",
                "label_2020_21",
                "season_2021",
            )
        )
    ]
    supplement = {}
    for lane in (
        "cricket",
        "prod2",
        "argentina",
        "j1_openfootball",
        "concacaf",
        "atp_cup",
        "laver_cup",
        "next_gen",
        "olympic_tennis",
        "state_rugby",
        "elite2",
        "olympic_team",
        "sydney_afl",
        "spring_league",
        "austrian_football",
        "italian_football",
    ):
        summary = folder / lane / "summary.json"
        if summary.is_file():
            data = json.loads(summary.read_bytes())
            supplement.update(data.get("windows", {lane: data}))
    mlr_path = ROOT / "research/bulk_stats/rugby_r2/data/games.csv"
    if mlr_path.exists():
        mlr = pd.read_csv(mlr_path, dtype=str, keep_default_na=False)
        held_mlr = mlr.loc[
            mlr.competition.eq("Major League Rugby")
            & mlr.kickoff_utc.str[:10].between(*WINDOW)
        ]
        counted_mlr = held_mlr.loc[
            held_mlr.home_score.ne("") & held_mlr.away_score.ne(""), "game_id"
        ].nunique()
        supplement["mlr_held"] = {"calendar_2021": counted_mlr, "season_2020_21": None}
    tennis_path = folder.parent / "tennis/tables/2021.csv"
    tennis_baseline = {}
    if tennis_path.is_file():
        tennis = pd.read_csv(tennis_path, dtype=str, keep_default_na=False)
        for event in ("ATP Cup", "Laver Cup"):
            matches = tennis.loc[
                tennis.tourney_name.eq(event)
                & tennis.tourney_date.str.startswith("2021")
                & tennis.score.ne("")
                & ~tennis.score.str.contains(r"\b(?:W/O|DEF)\b", regex=True)
            ]
            tennis_baseline[event] = len(
                matches.drop_duplicates(["tourney_id", "match_num"])
            )
    rows = []
    for sport, group in original.groupby("sport", sort=False):
        for rank, row in enumerate(group.itertuples(index=False), 1):
            rows.append(
                {
                    "sport": sport,
                    "rank": rank,
                    "competition": row.requested_group,
                    "status": row.status,
                    "coverage_note": row.backfill_or_remaining_gap,
                    "private_folder": row.private_backfill_folder,
                }
            )
        for row in (
            additions.loc[additions.sport.eq(sport)]
            .sort_values("rank")
            .itertuples(index=False)
        ):
            counted = primary.loc[primary.competition.eq(row.primary_keys)]
            cal = counted.loc[counted.period.eq("calendar_2021")]
            season = counted.loc[
                counted.period.isin(
                    ("season_2020_21", "season_2020-21", "label_2020_21")
                )
            ]
            year_label = counted.loc[counted.period.eq("season_2021")]
            source_key = (
                f"Cricket/{row.competition}" if sport == "Cricket" else row.source_lane
            )
            new = supplement.get(source_key, {}) if row.source_lane else {}
            current = {
                "sport": sport,
                "rank": row.rank,
                "competition": row.competition,
                "status": "BASELINE_INDEXED"
                if not counted.empty
                else "NO_VERIFIED_ARCHIVE_IN_REGISTER",
                "coverage_note": "Held source counts only. Fixture completeness and individual fields require reconciliation."
                if not counted.empty
                else "Fixture and player coverage still needs a verified source or crosswalk.",
                "baseline_calendar_2021_results": cal.distinct_scored_or_played_ids.sum()
                if len(cal)
                else None,
                "baseline_calendar_2021_exact_dates": cal.exact_dates.sum()
                if len(cal)
                else None,
                "baseline_calendar_2021_player_games": cal.games_with_player_rows.sum()
                if len(cal)
                else None,
                "baseline_season_2020_21_results": season.distinct_scored_or_played_ids.sum()
                if len(season)
                else None,
                "baseline_2021_edition_results": year_label.distinct_scored_or_played_ids.sum()
                if len(year_label)
                else None,
            }
            if sport == "Tennis" and tennis_baseline.get(row.competition, 0):
                current.update(
                    status="BASELINE_INDEXED",
                    private_folder="tennis",
                    baseline_2021_edition_results=tennis_baseline[row.competition],
                    coverage_note="Held TennisMyLife singles results. The source date is the event start. Doubles and actual match dates need a separate archive.",
                )
            if new:
                lane = "cricket" if sport == "Cricket" else row.source_lane
                current.update(
                    {
                        "status": "SUPPLEMENT_HELD",
                        "private_folder": new.get("private_folder", f"top20/{lane}"),
                        "supplement_calendar_2021": new.get("calendar_2021"),
                        "supplement_season_2020_21": new.get("season_2020_21"),
                        "coverage_note": "Supplement counts use this source's fixture IDs and may overlap the baseline.",
                    }
                )
            if new and row.source_lane == "mlr_held":
                current.update(
                    {
                        "status": "EXISTING_ARCHIVE_TERMS_REVIEW",
                        "private_folder": "",
                        "coverage_note": "Existing RugbyPass archive in research/bulk_stats/rugby_r2. Verify reusable fields and rights before further ingestion.",
                    }
                )
            rows.append(current)
    expanded = pd.DataFrame(rows)
    if expanded.duplicated(["sport", "rank"]).any() or len(expanded) != 200:
        raise ValueError("Invalid competition inventory")
    integer_columns = [
        name for name in expanded if name.startswith(("baseline_", "supplement_"))
    ]
    expanded[integer_columns] = expanded[integer_columns].astype("Int64")
    path = AUDIT / "top20_register.csv"
    atomic_write(path, expanded.to_csv(index=False, lineterminator="\n").encode())
    return {
        "groups": len(expanded),
        "sports": expanded.sport.nunique(),
        "new_group_status": expanded.loc[expanded["rank"].gt(10), "status"]
        .value_counts()
        .to_dict(),
    }


LANES = {
    "cricket": cricket_archives,
    "prod2": prod2,
    "argentina": argentina,
    "j1_openfootball": j1_openfootball,
    "concacaf": concacaf,
    "atp_cup": atp_cup,
    "laver_cup": laver_cup,
    "next_gen": next_gen_finals,
    "soccer_half_time": soccer_half_time,
    "olympic_tennis": olympic_tennis,
    "olympic_tennis_boxes": olympic_tennis_boxes,
    "state_rugby": state_rugby,
    "elite2": elite2,
    "olympic_team": olympic_team,
    "state_rugby_boxes": state_rugby_boxes,
    "cpbl_public": cpbl_public,
    "sydney_afl": sydney_afl,
    "spring_league": spring_league,
    "austrian_football": european_football,
    "italian_football": european_football,
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lane", choices=(*LANES, "inventory"))
    parser.add_argument("--folder", type=Path, default=DATA)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    folder = args.folder.resolve()
    if folder.is_relative_to(ROOT):
        parser.error(
            "Keep source bodies and row-level supplements outside the repository"
        )
    if args.lane == "inventory":
        summary = inventory(folder)
    else:
        folder /= args.lane
        summary = LANES[args.lane](Capture(folder, args.offline), folder / "tables")
        atomic_write(folder / "summary.json", json.dumps(summary, indent=2).encode())
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
