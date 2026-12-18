"""Download raw public baseball results into the private raw/ folder, with receipts.

Sources (all public, original publishers; at most 1 request per second per host):
  statsapi.mlb.com  schedule with probablePitcher + linescore hydration (MLB sportId 1, Triple-A 11,
                    winter leagues 17, international 51)
  retrosheet.org    per-season CSV zips (gameinfo / teamstats / pitching by game). "The information used here
                    was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may
                    contact Retrosheet at www.retrosheet.org." Robots: /gamelogs/ and /boxesetc/ are not used.
  npb.jp            /bis/<year>/calendar/index_<mm>.html monthly result calendars (2021-2025) and
                    /games/2026/schedule_<mm>_detail.html (2026)
  KBO 2023-2026     Hugging Face dataset slothman3878/kbo_playbyplay (CC-BY-4.0, Naver-derived), downloaded with curl
                    (receipts in raw/kbo/receipts.csv). koreabaseball.com is not used: its robots.txt disallows crawlers.
  Retrosheet zips   downloaded with curl from https://www.retrosheet.org/downloads/<year>/<year>csvs.zip
                    (receipts in raw/retrosheet/receipts.csv).

Usage: python fetch.py statsapi|npb   (writes ~/sports_private_data/model_boost_2026_12_17/baseball/raw)
No odds, prices or lines are requested or stored.
"""

from __future__ import annotations

import csv
import hashlib
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

PRIVATE = Path.home() / "sports_private_data/model_boost_2026_12_17/baseball"
RAW = PRIVATE / "raw"
UA = {"User-Agent": "Mozilla/5.0 (research script; results only)"}
_last: dict[str, float] = {}


def receipt(folder: Path, url: str, file: Path, status: int, extra: str = ""):
    path = folder / "receipts.csv"
    new = not path.exists()
    with path.open("a", newline="", encoding="utf8") as fp:
        w = csv.writer(fp)
        if new:
            w.writerow(["url", "file", "http_status", "bytes", "sha256", "retrieved_utc", "note"])
        data = file.read_bytes() if file.exists() else b""
        w.writerow([url, file.name, status, len(data), hashlib.sha256(data).hexdigest(),
                    datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), extra])


def get(url, file: Path, folder: Path, method="GET", data=None, headers=None, min_gap=1.1, force=False):
    if file.exists() and file.stat().st_size > 0 and not force:
        return file.read_bytes()
    host = url.split("/")[2]
    wait = _last.get(host, 0) + min_gap - time.time()
    if wait > 0:
        time.sleep(wait)
    try:
        r = requests.request(method, url, data=data, headers={**UA, **(headers or {})}, timeout=60)
        status = r.status_code
    except requests.RequestException as e:  # network failure: record and continue
        _last[host] = time.time()
        receipt(folder, url, file, -1, repr(e)[:100])
        return None
    _last[host] = time.time()
    if status != 200:
        receipt(folder, url, file, status)
        return None
    file.write_bytes(r.content)
    receipt(folder, url, file, status, (data and str(data)[:80]) or "")
    return r.content


def statsapi():
    folder = RAW / "statsapi"
    folder.mkdir(parents=True, exist_ok=True)
    plan = [(1, range(2006, 2027)), (11, range(2008, 2027)), (17, range(2008, 2027)), (51, range(2009, 2027)), (23, range(2008, 2027))]
    for sport, years in plan:
        for y in years:
            for half, (a, b) in enumerate([("01-01", "06-30"), ("07-01", "12-31")]):
                url = (
                    f"https://statsapi.mlb.com/api/v1/schedule?sportId={sport}&startDate={y}-{a}&endDate={y}-{b}"
                    "&gameType=R,F,D,L,W,C,P&hydrate=probablePitcher,linescore,team"
                )
                get(url, folder / f"sched_{sport}_{y}_{half}.json", folder)
                print(sport, y, half, flush=True)


def npb():
    folder = RAW / "npb"
    folder.mkdir(parents=True, exist_ok=True)
    for y in range(2021, 2027):
        for m in range(2, 12):
            url = f"https://npb.jp/bis/{y}/calendar/index_{m:02d}.html"
            get(url, folder / f"cal_{y}_{m:02d}.html", folder)
        print("npb", y, flush=True)
    for m in range(3, 12):  # 2026 calendars moved; use the schedule detail pages (team1 = home)
        url = f"https://npb.jp/games/2026/schedule_{m:02d}_detail.html"
        get(url, folder / f"sched_2026_{m:02d}.html", folder)


if __name__ == "__main__":
    {"statsapi": statsapi, "npb": npb}[sys.argv[1]]()
