"""Improvement round (18 Dec 2026), baseball DATA agent: raw downloads with receipts.

All raw files go to the private folder ~/sports_private_data/model_boost_2026_12_17/baseball/improve_data/raw/.
Every request is logged in raw/<source>/receipts.csv (url, status, bytes, sha256, utc). At most 1 request per second per
host; resumable (files already on disk are not fetched again). Never gets round a 403/429/CAPTCHA/login: a 403/429 stops
that source and is recorded.

Sub-commands (python3 fetch_improve.py <cmd> [...]):
  schedules [y0 y1]     MLB statsapi season schedules with hydrate=probablePitcher (current/back-filled probables)
  feeds [years...]      MLB statsapi game feed at the EARLIEST timecode (first stored state, game day, typically 1.5-3 h
                        before first pitch): timestamped probable pitchers + pre-game weather (temp, wind, condition)
  chadwick              Chadwick Bureau register (Retrosheet id <-> MLBAM id), raw.githubusercontent.com
  wind [a b]            Open-Meteo Previous Runs API: day-before (previous_day1) wind speed/direction + temperature,
                        and the historical-forecast / ERA5 archive wind at the same parks (for the park-bearing fit)
  espn_moves            ESPN core odds movement history (timestamps of the opening line) for the 2025-2026 games the
                        closing round already joined (evaluation only; private)
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

PRIVATE = Path.home() / "sports_private_data/model_boost_2026_12_17/baseball"
OUT = PRIVATE / "improve_data"
RAW = OUT / "raw"
UA = "Mozilla/5.0 (research data collection; contact via repository owner)"
_last: dict[str, float] = {}
import threading as _threading
_lock = _threading.Lock()


class Blocked(Exception):
    pass


def get(url: str, src: str, timeout: int = 60, tries: int = 3) -> bytes | None:
    host = url.split("/")[2]
    for k in range(tries):
        with _lock:  # one request start per second per host, across threads
            wait = 1.05 - (time.time() - _last.get(host, 0))
            if wait > 0:
                time.sleep(wait)
            _last[host] = time.time()
        status, body = None, b""
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                status, body = r.status, r.read()
        except urllib.error.HTTPError as e:
            status, body = e.code, b""
        except Exception as e:  # network error: retry
            status = f"ERR:{type(e).__name__}"
        receipt(src, url, status, body)
        if status == 200:
            return body
        if status in (403, 429):
            raise Blocked(f"{status} {url}")
        if status == 404:
            return None
        time.sleep(3 * (k + 1))
    return None


def receipt(src: str, url: str, status, body: bytes) -> None:
    d = RAW / src
    d.mkdir(parents=True, exist_ok=True)
    f = d / "receipts.csv"
    new = not f.exists()
    with open(f, "a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["url", "status", "bytes", "sha256", "utc"])
        w.writerow([url, status, len(body), hashlib.sha256(body).hexdigest() if body else "",
                    datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")])


# ------------------------------------------------------------------------------------------- statsapi schedules
def schedules(y0: int = 2008, y1: int = 2026) -> None:
    d = RAW / "statsapi_sched"
    d.mkdir(parents=True, exist_ok=True)
    for y in range(y0, y1 + 1):
        p = d / f"mlb_{y}.json.gz"
        if p.exists():
            continue
        url = (f"https://statsapi.mlb.com/api/v1/schedule?sportId=1&season={y}&gameType=R,F,D,L,W"
               f"&hydrate=probablePitcher,venue")
        b = get(url, "statsapi_sched", timeout=180)
        if b:
            p.write_bytes(gzip.compress(b))
            print(y, len(b), flush=True)


def schedule_table():
    import pandas as pd
    rows = []
    for p in sorted((RAW / "statsapi_sched").glob("mlb_*.json.gz")):
        d = json.loads(gzip.decompress(p.read_bytes()))
        for day in d.get("dates", []):
            for g in day["games"]:
                t = g["teams"]
                rows.append({
                    "gamePk": g["gamePk"], "season": int(g["season"]), "gameType": g["gameType"],
                    "officialDate": g.get("officialDate", day["date"]), "gameDate": g.get("gameDate"),
                    "state": g["status"].get("detailedState"), "abstract": g["status"].get("abstractGameState"),
                    "doubleHeader": g.get("doubleHeader"), "gameNumber": g.get("gameNumber"),
                    "dayNight": g.get("dayNight"), "venue_id": g.get("venue", {}).get("id"),
                    "venue": g.get("venue", {}).get("name"),
                    "home_id": t["home"]["team"]["id"], "home_name": t["home"]["team"]["name"],
                    "away_id": t["away"]["team"]["id"], "away_name": t["away"]["team"]["name"],
                    "home_score": t["home"].get("score"), "away_score": t["away"].get("score"),
                    "home_prob_id": (t["home"].get("probablePitcher") or {}).get("id"),
                    "home_prob": (t["home"].get("probablePitcher") or {}).get("fullName"),
                    "away_prob_id": (t["away"].get("probablePitcher") or {}).get("id"),
                    "away_prob": (t["away"].get("probablePitcher") or {}).get("fullName"),
                    "rescheduledFrom": g.get("rescheduledFrom"),
                })
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------- statsapi first-state feeds
FEED_FIELDS = ("gamePk,metaData,timeStamp,gameData,probablePitchers,away,home,id,fullName,datetime,dateTime,"
               "officialDate,status,detailedState,weather,condition,temp,wind")


def feeds(years: list[int]) -> None:
    import pandas as pd
    S = schedule_table()
    S = S[S.abstract.eq("Final") & S.season.isin(years)]
    d = RAW / "statsapi_feed0"
    d.mkdir(parents=True, exist_ok=True)
    for y in years:
        f = d / f"feed0_{y}.jsonl"
        have = set()
        if f.exists():
            for line in f.read_text().splitlines():
                try:
                    have.add(json.loads(line)["gamePk"])
                except Exception:
                    pass
        todo = [int(x) for x in S.loc[S.season.eq(y), "gamePk"].drop_duplicates() if int(x) not in have]
        print(y, "todo", len(todo), "have", len(have), flush=True)
        from concurrent.futures import ThreadPoolExecutor
        wl = _threading.Lock()

        def one(pk):
            url = (f"https://statsapi.mlb.com/api/v1.1/game/{pk}/feed/live?timecode=20000101_000000"
                   f"&fields={FEED_FIELDS}")
            b = get(url, "statsapi_feed0")
            if b is None:
                return
            try:
                j = json.loads(b)
            except Exception:
                return
            j["gamePk"] = pk
            with wl:
                fh.write(json.dumps(j, separators=(",", ":")) + "\n")
                fh.flush()

        # two workers: each feed answer takes ~2 s, so two in flight keep the start rate at (not above) 1 per second
        with open(f, "a") as fh, ThreadPoolExecutor(2) as ex:
            list(ex.map(one, todo))
        print(y, "done", flush=True)


# ------------------------------------------------------------------------------------------- Chadwick register
def chadwick() -> None:
    d = RAW / "chadwick"
    d.mkdir(parents=True, exist_ok=True)
    for h in "0123456789abcdef":
        p = d / f"people-{h}.csv"
        if p.exists():
            continue
        url = f"https://raw.githubusercontent.com/chadwickbureau/register/master/data/people-{h}.csv"
        b = get(url, "chadwick", timeout=120)
        if b:
            p.write_bytes(b)
            print(h, len(b), flush=True)


# ------------------------------------------------------------------------------------------- Open-Meteo wind
WIND_URL = ("https://previous-runs-api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
            "&hourly=wind_speed_10m_previous_day1,wind_direction_10m_previous_day1,temperature_2m_previous_day1"
            "&start_date={a}&end_date={b}&temperature_unit=fahrenheit&wind_speed_unit=mph&timezone=auto{model}")
EXTRA_PARKS = {"ARL02": (32.751, -97.083), "ATL02": (33.735, -84.389), "BUF05": (42.881, -78.874),
               "DUN01": (28.003, -82.787)}


def wind(min_games: int = 20) -> None:
    """Day-before wind forecasts. JMA (jma_seamless) previous_day1 runs exist from 2016 (checked: they differ from
    the same-day run, and previous_day2 differs more, as a real forecast archive should); the default blend
    (best_match) has previous_day1 wind only from about February 2024, so JMA is used for every year (one source).
    Open-Meteo counts a long request as many calls (about one per 14 days), so requests are one park-season
    (20 Mar - 10 Nov) each, 12 s apart (~4,800 weighted calls per hour, under the free 5,000/hour limit), and only
    parks with at least `min_games` MLB games 2016-2026. A 429 stops the run (no retry round it)."""
    import pandas as pd
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "edge"))
    from edge import PARKS  # (lat, lon) per Retrosheet site code, 2022-2026 parks
    parks = {**PARKS, **EXTRA_PARKS}
    F = pd.read_parquet(PRIVATE / "edge/features.parquet", columns=["site", "season"])
    F = F[F.season.ge(2016)]
    n = F.groupby("site").size()
    d = RAW / "openmeteo_wind"
    d.mkdir(parents=True, exist_ok=True)
    for site in sorted(parks, key=lambda s: -n.get(s, 0)):
        if n.get(site, 0) < min_games:
            continue
        lat, lon = parks[site]
        yrs = sorted(F.loc[F.site.eq(site), "season"].unique())
        for y in yrs:
            p = d / f"jma_{site}_{y}.json"
            if p.exists():
                continue
            url = WIND_URL.format(lat=lat, lon=lon, a=f"{y}-03-20", b=f"{y}-11-10", model="&models=jma_seamless")
            bb = get(url, "openmeteo_wind", timeout=300, tries=2)
            if bb:
                p.write_bytes(bb)
                print("jma", site, y, len(bb), flush=True)
            time.sleep(11)


# ------------------------------------------------------------------------------------------- KBO (English site)
def kbo(years=(2021, 2022, 2023)) -> None:
    """eng.koreabaseball.com Scoreboard.aspx?searchDate=YYYY-MM-DD (robots.txt allows /Schedule/; only /Common/,
    /Help/, /Member/ and /ws/ are disallowed). One page per date: line scores, W/L/S pitchers, park, start time."""
    import datetime as dt
    d = RAW / "kbo_eng"
    d.mkdir(parents=True, exist_ok=True)
    for y in years:
        # 2023 only as a cross-check against the play-by-play rows already held (April-May)
        day, end = dt.date(y, 3, 28), (dt.date(y, 11, 20) if y != 2023 else dt.date(y, 5, 31))
        while day <= end:
            p = d / f"sb_{day.isoformat()}.html.gz"
            if not p.exists():
                b = get(f"https://eng.koreabaseball.com/Schedule/Scoreboard.aspx?searchDate={day.isoformat()}", "kbo_eng")
                if b is not None:
                    p.write_bytes(gzip.compress(b))
            day += dt.timedelta(days=1)
        print("kbo", y, flush=True)


# ------------------------------------------------------------------------------------------- NPB box scores (starters)
def npb_url(gid: str, season: int) -> str | None:
    import re as _re
    m = _re.search(r"page=(/bis/\d{4}/games/s\d+\.html)", gid)
    if m:
        return "https://npb.jp" + m.group(1)
    m = _re.fullmatch(r"npb:(\d{8})(\d+)", gid)
    if m and season <= 2025:
        return f"https://npb.jp/bis/{season}/games/s{m.group(1)}{m.group(2)}.html"
    m = _re.fullmatch(r"npb:(\d{4})(\d{4})(.+)", gid)
    if m:
        return f"https://npb.jp/scores/{m.group(1)}/{m.group(2)}/{m.group(3)}/box.html"
    return None


def npb(years=tuple(range(2026, 2015, -1))) -> None:
    """npb.jp official game pages (robots.txt: no file, nothing disallowed): per-team pitcher tables, first row =
    starter, with IP, BF, H, BB, HBP, K, ER. URLs come from the games table's NPB gids (official calendar links)."""
    import pandas as pd
    G = pd.read_parquet(PRIVATE / "games.parquet", columns=["comp", "season", "gid"])
    G = G[G.comp.eq("NPB")]
    d = RAW / "npb_box"
    d.mkdir(parents=True, exist_ok=True)
    for y in years:
        n = 0
        for gid in G.loc[G.season.eq(y), "gid"]:
            url = npb_url(gid, y)
            if not url:
                continue
            p = d / (hashlib.sha1(gid.encode()).hexdigest()[:16] + ".html.gz")
            if p.exists():
                continue
            b = get(url, "npb_box")
            if b is not None:
                p.write_bytes(gzip.compress(b))
                n += 1
        print("npb", y, n, flush=True)


def multi() -> None:
    """Two hosts at once in one process (threads; each host still at most 1 request per second)."""
    import threading
    th = [threading.Thread(target=wind), threading.Thread(target=npb)]
    for t in th:
        t.start()
    for t in th:
        t.join()


if __name__ == "__main__":
    cmd = sys.argv[1]
    try:
        if cmd == "schedules":
            schedules(*(int(x) for x in sys.argv[2:4]))
        elif cmd == "feeds":
            feeds([int(x) for x in sys.argv[2:]])
        elif cmd == "chadwick":
            chadwick()
        elif cmd == "kbo":
            kbo([int(x) for x in sys.argv[2:]] or (2021, 2022, 2023))
        elif cmd == "npb":
            npb()
        elif cmd == "multi":
            multi()
        elif cmd == "wind":
            wind()
    except Blocked as e:
        print("BLOCKED", e, flush=True)
        sys.exit(3)
