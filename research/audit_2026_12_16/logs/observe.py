"""Capture public, post-start results only. Run separately from offline reconciliation."""

import csv
import hashlib
import json
import re
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from bs4 import BeautifulSoup

from ml import source_access as access
from ml.source_access import fetch_bytes

OUT = Path(__file__).with_name("observations.csv")
AEDT = timezone(timedelta(hours=11))


def observe(fid, url, page=None):
    if page is None:
        page = fetch_bytes(url, timeout=20)
    soup = BeautifulSoup(page.decode("utf-8"), "html.parser")
    text = " ".join(soup.stripped_strings)
    row = {
        "fixture_id": fid,
        "observed_at": datetime.now(AEDT).isoformat(),
        "url": url,
        "response_sha256": hashlib.sha256(page).hexdigest(),
        "status": "UNRESOLVED",
        "home": "",
        "away": "",
        "ht_home": "",
        "ht_away": "",
        "corners_home": "",
        "corners_away": "",
        "evidence": "",
    }
    if fid.startswith("B."):
        key = fid.split(":")[-1]
        for a in soup.select("a.data-game[href]"):
            if f"ScheduleKey={key}&" in a["href"] and any(
                v in a.get_text() for v in ("\u8a66\u5408\u7d42\u4e86", "FINAL")
            ):
                row.update(
                    status="FINAL",
                    home=a.select_one(".home-score").get_text(strip=True),
                    away=a.select_one(".away-score").get_text(strip=True),
                    evidence=" ".join(a.stripped_strings),
                )
                return row
        for a in soup.select("a[href]"):
            if a["href"].endswith(f"ScheduleKey={key}&tab=2"):
                score = " ".join(a.stripped_strings)
                m = re.fullmatch(r"試合終了 (\S+) (\d+) (\S+) (\d+)", score)
                if m and f"2026/12/16 {m[1]} VS {m[3]}" in text:
                    row.update(status="FINAL", home=m[2], away=m[4], evidence=score)
    elif fid.startswith("J."):
        score = re.search(
            r"16 Dec 2026, 19:04 \(JST\) KO Matchweek 16 (.{5,40}) Full Time (\d+) - (\d+) (.{10,25})",
            text,
        )
        if score and "First Half No goals" in text:
            row.update(
                status="FINAL",
                home=score[2],
                away=score[3],
                ht_home="0",
                ht_away="0",
                evidence=score[0] + " / First Half No goals",
            )
            # Embedded official comparison panels contain full match and half splits.
            html = page.decode().replace('\\"', '"')
            for side in ("home", "away"):
                values = re.findall(
                    r"Corner kicks-info-" + side + r'.{0,420}?"children":\[(\d+),', html
                )
                if len(values) >= 3 and values[0] == values[2]:
                    row["corners_" + side] = values[0]
                    row["evidence"] += f" / {side} CK panels {values}"
    elif url.startswith("https://statgg.com/"):
        m = re.search(
            r"부산 KCC (\d+) - (\d+) 안양 정관장 경기 결과 \(2026.12.16\)", text
        )
        q = re.search(
            r"합계 부산 KCC (\d+ \d+ \d+ \d+) (\d+) 안양 정관장 (\d+ \d+ \d+ \d+) (\d+)",
            text,
        )
        if (
            m
            and q
            and all(
                sum(map(int, q[k].split())) == int(q[k + 1]) == int(m[i])
                for k, i in [(1, 1), (3, 2)]
            )
        ):
            row.update(
                status="FINAL",
                home=m[1],
                away=m[2],
                evidence="Secondary / " + m[0] + " / " + q[0],
            )
    elif "2026.12.16" in text:
        m = re.search(
            r"2026\.12\.16\(수\) 19:00 홈경기 부산 KCC 안양 정관장 (\d+) : (\d+) 결과",
            text,
        )
        if m:
            row.update(status="FINAL", home=m[1], away=m[2], evidence=m[0])
        else:
            row["evidence"] = (
                "No confirmed home final extracted from 16 December club listing"
            )
    return row


def confirm_kbl():
    url = "https://api.kbl.or.kr/match/list?fromDate=20261216&toDate=20261216"
    access.ensure_allowed(url)
    request = urllib.request.Request(
        url,
        headers={
            "Channel": "WEB",
            "TeamCode": "XX",
            "Accept": "application/json",
            "User-Agent": access.source_audit.UA,
        },
    )
    with urllib.request.build_opener(access._CheckedRedirect()).open(
        request, timeout=20
    ) as response:
        data = response.read()
    (game,) = [
        g for g in json.loads(data) if g["gmkey"] == "S49G01N101" and g["isEnded"] == 1
    ]
    assert (
        game["gameDate"] == "20261216"
        and game["tnameH"] == "\ubd80\uc0b0 KCC"
        and game["tnameA"] == "\uc548\uc591 \uc815\uad00\uc7a5"
    )
    previous = list(csv.DictReader(OUT.open(encoding="utf8")))
    last = next(
        r
        for r in reversed(previous)
        if r["fixture_id"].startswith("KBL:") and r["status"] == "FINAL"
    )
    assert (game["scoreH"], game["scoreA"]) == (int(last["home"]), int(last["away"]))
    if last["url"] != url:
        last.update(
            url=url,
            observed_at=datetime.now(AEDT).isoformat(),
            response_sha256=hashlib.sha256(data).hexdigest(),
            evidence=" ".join(
                str(game[k])
                for k in ("gmkey", "tnameH", "scoreH", "scoreA", "tnameA", "gameEnd")
            ),
        )
        with OUT.open("a", encoding="utf8", newline="") as f:
            csv.DictWriter(f, fieldnames=last.keys(), lineterminator="\n").writerow(
                last
            )


if __name__ == "__main__":
    urls = {
        f"B.LEAGUE:{n}": f"https://www.bleague.jp/game_detail/?ScheduleKey={n}&tab=2"
        for n in [
            506659,
            506660,
            506661,
            506662,
            506663,
            506665,
            506667,
            506668,
            506669,
        ]
    }
    urls.update(
        {
            f"J.LEAGUE:J1:2026:{n}": f"https://www.jleague.jp/en/match/j1/2026/{n}/"
            for n in (121601, 121602)
        }
    )
    urls["KBL:2026-12-16:BUSAN-KCC:ANYANG"] = (
        "https://www.kccegis.com/scheduleList?selectMonth=12&selectYear=2026"
    )
    if OUT.exists():
        with OUT.open(encoding="utf-8") as f:
            for entry in csv.DictReader(f):
                if entry["status"] == "FINAL":
                    urls.pop(entry["fixture_id"], None)
    schedule = "https://www.bleague.jp/schedule/?year=2026&mon=12&day=16&tab=1"
    page = None
    for fixture, target in urls.items():
        try:
            if fixture.startswith("B."):
                if page is None:
                    page = fetch_bytes(schedule, timeout=20)
                result = observe(fixture, schedule, page)
                if result["status"] != "FINAL":
                    try:
                        detail = observe(fixture, target)
                    except (OSError, ValueError):
                        detail = result
                    if detail["status"] == "FINAL":
                        result = detail
            else:
                result = observe(fixture, target)
                if fixture.startswith("KBL:") and result["status"] != "FINAL":
                    result = observe(
                        fixture, "https://statgg.com/ko/kbl/matches/S49G01N101"
                    )
        except (OSError, ValueError) as exc:
            print(fixture, exc)
            continue
        print(fixture, result["status"], result["evidence"])
        with OUT.open("a", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=result.keys(), lineterminator="\n")
            if f.tell() == 0:
                writer.writeheader()
            writer.writerow(result)
