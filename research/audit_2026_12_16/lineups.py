"""Separate post-event sources for the 33 requests, never training data."""

import csv
import hashlib
import json
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from bs4 import BeautifulSoup

from ml.bulk.audit_capture import ROOT
from ml.bulk_history import fetch

BASE = Path(__file__).resolve().parent
STORE = ROOT / "retrospective"
STORE.mkdir(exist_ok=True)


def sources(r):
    fid = r["fixture_id"]
    key = fid.split(":")[-1]
    if fid.startswith("ESPN:"):
        league = "nba" if r["competition"] == "NBA" else "mens-college-basketball"
        yield (
            "box",
            f"https://site.api.espn.com/apis/site/v2/sports/basketball/{league}/summary?event={key}",
        )
    if fid.startswith("NHL:"):
        slug = "-".join((r["team_1"] + " " + r["team_2"]).lower().split())
        day = 14 if key == "2026020534" else 15
        yield (
            "preview",
            f"https://www.nhl.com/news/{slug}-game-preview-december-{day}-2026",
        )
        yield (
            "report",
            f"https://www.nhl.com/scores/htmlreports/20262027/RO{key[4:]}.HTM",
        )
    if fid.startswith("J.LEAGUE"):
        yield "XI", f"https://www.jleague.jp/en/match/j1/2026/{key}/"
    if fid.startswith("B.LEAGUE"):
        yield (
            "box_japan",
            f"https://www.bleague.jp/game_detail/?ScheduleKey={key}&tab=4",
        )
    if fid.startswith("KBL:"):
        yield "kbl", "https://api.kbl.or.kr/match/S49G01N101/player-stat"
    if fid.startswith("AHL:"):
        yield "ahl", "https://theahl.com/stats/game-center/1029508"
    if fid.startswith("CA:"):
        yield "cricket", "https://www.cricbuzz.com/live-cricket-scores/167440"
    if fid.startswith("BCCI:"):
        yield (
            "cricket",
            "https://www.cricbuzz.com/live-cricket-scores/151624/ind-vs-sl-2nd-odi-sri-lanka-tour-of-india-2026",
        )


def load(name):
    with (BASE / "logs" / name).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def capture(task):
    fid, k, url = task
    file = STORE / (hashlib.sha256(url.encode()).hexdigest() + ".json")
    if file.exists():
        return
    receipts = []
    try:
        if k == "kbl":
            from unittest.mock import patch

            from ml.bulk import audit_capture

            with (
                patch.object(audit_capture, "ROOT", STORE),
                patch.object(audit_capture, "RAW", STORE / "raw"),
            ):
                audit_capture.get(url)
            return
        fetch(url, STORE / "raw", k, receipts)
        file.write_text(json.dumps(receipts[0]))
    except (OSError, ValueError) as e:
        print(fid, k, str(e)[:80], flush=True)


def run():
    games = load("games.csv") + load("supplemental_games.csv")
    with ThreadPoolExecutor(4) as pool:
        list(
            pool.map(
                capture, [(r["fixture_id"], k, u) for r in games for k, u in sources(r)]
            )
        )


def audit():
    import re
    from datetime import datetime

    entries = []
    games = load("games.csv") + load("supplemental_games.csv")
    for row in games:
        fid = row["fixture_id"]
        attempts = list(sources(row))
        if not attempts:
            attempts = [("none", "")]
        for kind, url in attempts:
            rec = {
                "fixture_id": fid,
                "source_type": kind,
                "url": url,
                "status": "NO_VERIFIED_LIST",
                "published": "",
                "modified": "",
                "retrieved": "",
                "sha256": "",
                "players": "",
                "prospective": False,
            }
            entries.append(rec)
            if not url:
                rec["status"] = (
                    "SINGLES_DATE_CONFLICT" if "TENNIS" in fid else "NO_CHECKED_FEED"
                )
                continue
            file = STORE / (hashlib.sha256(url.encode()).hexdigest() + ".json")
            if not file.exists():
                rec["status"] = "NO_CHECKED_RESPONSE"
                continue
            meta = json.loads(file.read_bytes())
            raw = (STORE / "raw" / meta["sha256"]).read_bytes()
            assert hashlib.sha256(raw).hexdigest() == meta["sha256"]
            rec.update(retrieved=meta["retrieved_at"], sha256=meta["sha256"])
            if kind == "kbl":
                data = json.loads(raw)
                teams = [
                    [
                        x["player"]["pname"]
                        for x in data
                        if x["homeAway"] == side and x["startFlag"] == 1
                    ]
                    for side in ("1", "2")
                ]
                scores = [
                    sum(x["records"]["score"] for x in data if x["homeAway"] == side)
                    for side in ("1", "2")
                ]
                if all(len(t) == 5 for t in teams) and sorted(scores) == [80, 90]:
                    rec.update(
                        status="OFFICIAL_STARTERS_RETRIEVED_LATER",
                        players=json.dumps(
                            teams if scores[0] == 90 else teams[::-1],
                            ensure_ascii=False,
                        ),
                    )
                continue
            soup = BeautifulSoup(raw, "lxml")
            if kind == "preview":
                dates = re.findall('date(?:Published|Modified)":"(.*?)"', raw.decode())[
                    :2
                ]
                paras = [p.get_text(" ", strip=True) for p in soup.select("p")]
                heads = [
                    i
                    for i, p in enumerate(paras)
                    if p.lower().endswith("projected lineup")
                ]
                groups = []
                for i in heads:
                    group = []
                    for line in paras[i + 1 :]:
                        if (
                            ":" in line
                            or "projected lineup" in line.lower()
                            or len(group) >= 20
                        ):
                            break
                        group.extend(re.split(r"\s+(?:--|\u2013)\s+", line))
                    groups.append(group)
                if (
                    len(groups) == 2
                    and len(dates) == 2
                    and all(
                        datetime.fromisoformat(t)
                        < datetime.fromisoformat(row["verified_scheduled_start_aedt"])
                        for t in dates
                    )
                ):
                    rec.update(
                        status="PUBLISHED_PROJECTION_RETRIEVED_LATER",
                        published=dates[0],
                        modified=dates[1],
                        players=json.dumps(groups, ensure_ascii=False),
                    )
                    print(fid, [len(g) for g in groups])
            if kind == "report":
                teams = []
                for table in soup.select("table"):
                    if not table.get_text(" ", strip=True).startswith("# Pos Name"):
                        continue
                    players = [
                        x.get_text(" ", strip=True)
                        for x in table.select("tr")
                        if x.select_one("td.bold")
                    ]
                    if len(players) == 6:
                        teams.append(players)
                if len(teams) == 2 and "Final" in soup.get_text():
                    rec.update(
                        status="OFFICIAL_STARTERS_RETRIEVED_LATER",
                        players=json.dumps(teams, ensure_ascii=False),
                    )
            if kind == "XI":
                sides = [
                    [
                        x.get_text(" ", strip=True)
                        for x in soup.select(f'div[class$="__{side}-player__details"]')
                    ]
                    for side in ("home", "away")
                ]
                if all(len(group) == 11 for group in sides):
                    rec.update(
                        status="OFFICIAL_STARTERS_RETRIEVED_LATER",
                        players=json.dumps(sides, ensure_ascii=False),
                    )
    with (BASE / "lineups.csv").open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=entries[0])
        w.writeheader()
        w.writerows(entries)
    assert len({r["fixture_id"] for r in entries}) == 33
    with zipfile.ZipFile(next((BASE / "logs/originals").glob("d5d*.zip"))) as f:
        evidence = list(
            csv.DictReader(
                f.read("evidence_sources.csv").decode("utf-8-sig").splitlines()
            )
        )
        with (BASE / "reported_lineups.csv").open(
            "w", encoding="utf8", newline=""
        ) as target:
            w = csv.DictWriter(target, fieldnames=evidence[0])
            w.writeheader()
            w.writerows(
                [
                    x
                    for x in evidence
                    if "lineup" in x["evidence_type"] or "goalies" in x["evidence_type"]
                ]
            )


if __name__ == "__main__":
    run()
    audit()
