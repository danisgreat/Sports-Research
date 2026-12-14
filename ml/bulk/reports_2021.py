"""Verify publisher-hosted 2021 reports without storing publisher article text."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
import unicodedata
from datetime import date, datetime, timezone
from urllib.parse import urljoin

import pandas as pd
from bs4 import BeautifulSoup

from ml import source_access

from .backfill_2021 import LOCAL, Capture, atomic_write, write_table
from .soccer import MONTHS

OUTPUT = LOCAL / "match_enrichment_2021"
JLEAGUE = "https://www.jleague.jp"
NHL_RECAP = "https://www.nhl.com/news/lightning-game-by-game-recap-of-stanley-cup-repeat-325596546"
J1_NAMES = {
    "アビスパ福岡": "Avispa Fukuoka",
    "セレッソ大阪": "Cerezo Osaka",
    "FC東京": "FC Tokyo",
    "ガンバ大阪": "Gamba Osaka",
    "北海道コンサドーレ札幌": "Hokkaido Consadole Sapporo",
    "鹿島アントラーズ": "Kashima Antlers",
    "柏レイソル": "Kashiwa Reysol",
    "川崎フロンターレ": "Kawasaki Frontale",
    "名古屋グランパス": "Nagoya Grampus",
    "大分トリニータ": "Oita Trinita",
    "サガン鳥栖": "Sagan Tosu",
    "サンフレッチェ広島": "Sanfrecce Hiroshima",
    "清水エスパルス": "Shimizu S-Pulse",
    "湘南ベルマーレ": "Shonan Bellmare",
    "徳島ヴォルティス": "Tokushima Vortis",
    "浦和レッズ": "Urawa Red Diamonds",
    "ベガルタ仙台": "Vegalta Sendai",
    "ヴィッセル神戸": "Vissel Kobe",
    "横浜FC": "Yokohama FC",
    "横浜F・マリノス": "Yokohama F. Marinos",
}


def j1_index():
    capture = Capture(OUTPUT / "j1_index", False)
    source = LOCAL / "top20/j1_openfootball/tables/RESULTS.csv"
    games = pd.read_csv(source, dtype=str, keep_default_na=False).set_index(["date", "team_a", "team_b"])
    found = {}
    for start, end in (("01-01", "06-30"), ("07-01", "12-31")):
        index_url = (
            f"{JLEAGUE}/j1/match/search-list/?category=j1&startdate=2021-{start}"
            f"&enddate=2021-{end}&period=custom"
        )
        soup = BeautifulSoup(capture.require(index_url, "2021 J.League fixture index"), "html.parser")
        for link in soup.select("a.m-schedule__link"):
            path = link.get("href", "")
            card = re.fullmatch(r"/match/j1/2021/(\d\d)(\d\d)\d\d/", path)
            if not card:
                continue
            day = f"2021-{card[1]}-{card[2]}"
            home = link.select_one(".m-schedule__team-home .m-schedule__team-name")
            away = link.select_one(".m-schedule__team-away .m-schedule__team-name")
            scores = [x.get_text(strip=True) for x in link.select(".m-schedule__score")]
            if home is None or away is None or len(scores) != 2:
                continue
            teams = [
                J1_NAMES.get(unicodedata.normalize("NFKC", node.get_text(strip=True)), "")
                for node in (home, away)
            ]
            key = (day, *teams)
            if key not in games.index:
                continue
            game = games.loc[key]
            if scores not in [
                [game.score_a, game.score_b],
                [game.score_a_on_field, game.score_b_on_field],
            ]:
                continue
            item = {
                "lane": "j1_openfootball",
                "date": day,
                "participant_a": teams[0],
                "participant_b": teams[1],
                "outlet": "J.League",
                "fixture_index_url": index_url,
                "report_url": urljoin(JLEAGUE, path + "review/"),
            }
            if key in found and found[key]["report_url"] != item["report_url"]:
                raise ValueError(f"Conflicting J.League match pages for {key}")
            found[key] = item
    return list(found.values())


def nhl_report_sections(fixtures, output):
    archive = Capture(output / "nhl_recap_index", True)
    body = archive.get(NHL_RECAP, "NHL.com Stanley Cup narrative sections")
    if not body:
        return pd.DataFrame()
    soup = BeautifulSoup(body, "html.parser")
    teams = {
        "Lightning": "TBL",
        "Canadiens": "MTL",
        "Islanders": "NYI",
        "Hurricanes": "CAR",
        "Panthers": "FLA",
    }
    games = fixtures.loc[fixtures.lane.eq("nhl_playoffs")].set_index("source_match_id")
    rows = []
    for anchor in soup.select("a[href*='/gamecenter/']"):
        label = anchor.get_text(" ", strip=True)
        match = re.search(
            r"^([A-Z][a-z]+ \d+)[,:] Game \d+, .*: ([A-Za-z]+) (\d+), ([A-Za-z]+) (\d+)",
            label,
        )
        link = re.search(r"/2021/(\d{2})/(\d{2})/(\d{10})", anchor["href"])
        if not match or not link or link[3] not in games.index:
            continue
        fixture = games.loc[link[3]]
        scores = {
            teams.get(match[2]): int(match[3]),
            teams.get(match[4]): int(match[5]),
        }
        if fixture.date != f"2021-{link[1]}-{link[2]}" or scores != {
            fixture.participant_a: fixture.score_a,
            fixture.participant_b: fixture.score_b,
        }:
            continue
        rows.append(
            {
                "match_key": fixture.match_key,
                "lane": "nhl_playoffs",
                "date": fixture.date,
                "participant_a": fixture.participant_a,
                "participant_b": fixture.participant_b,
                "outlet": "NHL.com",
                "author": "David Satriano",
                "headline": "How Lightning won Stanley Cup",
                "published_date": "2021-07-08",
                "report_url": NHL_RECAP,
                "report_kind": "MATCH_SECTION",
                "verification": "NHL_GAME_ID_DATE_TEAMS_AND_SCORE",
            }
        )
    return pd.DataFrame(rows)


def j1_reports(limit=None):
    candidates = j1_index()
    folder = OUTPUT / "j1_checks"
    write_table(OUTPUT, "J1_REPORT_CANDIDATES", pd.DataFrame(candidates))
    checked = 0
    failures = 0
    for row in candidates:
        url = row["report_url"]
        path = folder / (hashlib.sha256(url.encode()).hexdigest() + ".json")
        if path.is_file() and json.loads(path.read_bytes())["status"] in {
            "VERIFIED",
            "NO_NARRATIVE",
        }:
            continue
        if limit is not None and checked >= limit:
            break
        audit = {
            **row,
            "checked_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        try:
            body, resolved = source_access.fetch(url, timeout=25)
        except (OSError, source_access.SourceAccessError) as exc:
            audit.update(status="ACCESS_OR_HTTP_FAILURE", detail=str(exc))
            failures += 1
        else:
            failures = 0
            soup = BeautifulSoup(body, "html.parser")
            editorial = soup.select_one(
                ".p-game-details-highlight__review-editorial-collapse .m-collapse__wrapper"
            )
            headline = soup.select_one('meta[property="og:title"]')
            canonical = soup.select_one('link[rel="canonical"]')
            if resolved != url or canonical is None or canonical.get("href") != url or headline is None:
                audit.update(status="IDENTITY_UNCONFIRMED")
            elif editorial is None or len(editorial.get_text(" ", strip=True)) < 120:
                audit.update(status="NO_NARRATIVE")
            else:
                audit.update(
                    status="VERIFIED",
                    headline=headline.get("content", ""),
                    report_kind="MATCH_REPORT",
                )
            audit["response_sha256"] = hashlib.sha256(body).hexdigest()
        atomic_write(path, json.dumps(audit, ensure_ascii=False).encode())
        checked += 1
        if checked % 25 == 0:
            print(f"Checked {checked} J.League report pages this run", flush=True)
        if failures >= 3:
            break
        time.sleep(1.2)
    print(
        f"{len(candidates)} J.League report candidates, {checked} pages checked this run",
        flush=True,
    )


def aflw_reports(limit=None):
    from .enrich_2021 import get_fixtures

    fixtures = get_fixtures(LOCAL)
    fixtures = fixtures.loc[fixtures.lane.eq("aflw")].set_index(["date", "participant_a", "participant_b"])
    index = "https://en.wikipedia.org/wiki/2021_AFL_Women%27s_season"
    held = Capture(OUTPUT / "aflw_index", False).require(index, "AFLW 2021 fixture and report index")
    soup = BeautifulSoup(held, "html.parser")
    candidates = []
    for link in soup.select('a[href*="/match-centre/2021/"]'):
        match = re.search(r"/match-centre/2021/(\d+)/", link.get("href", ""))
        if not match:
            continue
        cells = link.find_parent("tr").find_all("td", recursive=False)
        day = re.search(r", (\d{1,2}) ([A-Za-z]+) ", cells[0].get_text(" ", strip=True))
        teams = [
            re.fullmatch(r"(.*?) (\d+)\.(\d+) \((\d+)\)", cells[i].get_text(" ", strip=True)) for i in (1, 3)
        ]
        if not day or not all(teams):
            continue
        when = date(2021, MONTHS[day[2][:3].lower()], int(day[1])).isoformat()
        key = (when, teams[0][1], teams[1][1])
        if key not in fixtures.index:
            continue
        game = fixtures.loc[key]
        if [int(team[4]) for team in teams] != [game.score_a, game.score_b]:
            continue
        candidates.append(
            {
                "lane": "aflw",
                "date": when,
                "participant_a": key[1],
                "participant_b": key[2],
                "outlet": "AFL.com.au",
                "fixture_index_url": index,
                "report_url": f"https://www.afl.com.au/aflw/matches/{match[1]}",
                "game_card": match[1],
                "score_tokens": [f"{team[2]}.{team[3]} ({team[4]})" for team in teams],
            }
        )
    write_table(OUTPUT, "AFLW_REPORT_CANDIDATES", pd.DataFrame(candidates).drop(columns="score_tokens"))
    checked = 0
    failures = 0
    for fixture in candidates:
        url = fixture["report_url"]
        path = OUTPUT / "aflw_checks" / f"{fixture['game_card']}.json"
        if path.is_file() and json.loads(path.read_bytes())["status"] in {"VERIFIED", "NO_NARRATIVE"}:
            continue
        if limit is not None and checked >= limit:
            break
        audit = {**fixture, "checked_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        try:
            body, resolved = source_access.fetch(url, timeout=25)
        except (OSError, source_access.SourceAccessError) as exc:
            audit.update(status="ACCESS_OR_HTTP_FAILURE", detail=str(exc))
            failures += 1
        else:
            failures = 0
            page = BeautifulSoup(body, "html.parser")
            audit.update(status="IDENTITY_UNCONFIRMED", response_sha256=hashlib.sha256(body).hexdigest())
            if resolved == url and page.select_one(f'[data-match-id="{fixture["game_card"]}"]'):
                audit["status"] = "NO_NARRATIVE"
                for article in page.select("article.article--standard"):
                    scores = article.select_one(".article__body")
                    headline = article.select_one(".article__heading")
                    text = " ".join(scores.get_text(" ", strip=True).split()) if scores else ""
                    if (
                        len(text) < 250
                        or headline is None
                        or not all(token in text for token in fixture["score_tokens"])
                    ):
                        continue
                    author = article.select_one(".article__author-headshot-list")
                    published = article.select_one("time[datetime]")
                    published_date = published["datetime"][:10] if published is not None else ""
                    if published_date and published_date < fixture["date"]:
                        continue
                    audit.update(
                        status="VERIFIED",
                        report_kind="MATCH_REPORT",
                        report_url=f"{url}#{article['id']}" if article.get("id") else url,
                        headline=headline.get_text(" ", strip=True),
                        author=author.get_text(" ", strip=True).removeprefix("By ") if author else "",
                        published_date=published_date,
                    )
                    break
        atomic_write(path, json.dumps(audit, ensure_ascii=False).encode())
        checked += 1
        if checked % 20 == 0:
            print(f"Checked {checked} AFLW report pages this run", flush=True)
        if failures >= 3:
            break
        time.sleep(1.2)
    print(f"{len(candidates)} AFLW report candidates, {checked} pages checked this run", flush=True)


def carlton_reports(fixtures, root):
    archive_folder = root / "alternatives_2021/blueseum"
    archive = Capture(archive_folder, True)
    links = pd.read_csv(
        archive_folder / "tables/CARLTON_PLAYER_BOXES.csv", dtype=str, usecols=["game_id", "source_url"]
    )
    links = links.drop_duplicates().set_index("game_id")
    output = []
    for fixture in fixtures.loc[
        fixtures.lane.eq("aflw") & fixtures.source_match_id.isin(links.index)
    ].itertuples(index=False):
        url = links.loc[fixture.source_match_id, "source_url"]
        body = archive.get(url, "Blueseum Carlton AFLW match report")
        if not body:
            continue
        soup = BeautifulSoup(body, "html.parser")
        heading = soup.find("h2", string="Match Report")
        section = heading.find_parent("section") if heading is not None else None
        if section is None:
            continue
        paragraphs = []
        for node in section.find_all(["h3", "p"]):
            if node.name == "h3" and node.get_text(" ", strip=True) != "Game Review":
                break
            if node.name == "p":
                paragraphs.append(node.get_text(" ", strip=True))
        if sum(map(len, paragraphs)) < 200:
            continue
        output.append(
            {
                "match_key": fixture.match_key,
                "lane": "aflw",
                "date": fixture.date,
                "participant_a": fixture.participant_a,
                "participant_b": fixture.participant_b,
                "outlet": "Blueseum",
                "headline": f"{fixture.participant_a} vs {fixture.participant_b} match report",
                "report_url": url,
                "report_kind": "MATCH_REPORT",
                "verification": "BLUESEUM_MATCH_CROSSWALK_AND_HELD_NARRATIVE",
            }
        )
    return pd.DataFrame(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--aflw", action="store_true")
    args = parser.parse_args()
    (aflw_reports if args.aflw else j1_reports)(args.limit)
