"""Japan Rugby League One Division 1 results from the league's own schedule pages (league-one.jp, original source).

Seasons 2022 (year=2021) to 2026-27 (year=2026). robots.txt on league-one.jp returns 404 (no rules); one request per
season page, >= 2 s apart, cached gzip in the private raw folder with receipts. Only date, teams and full-time scores are
read. Output: private league_one_games.csv. Run: python3 research/model_boost_2026_12_17/rugby_union/league_one.py
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import html as H
import re
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_union"
RAW = PRIV / "raw/league_one"
OUT = PRIV / "league_one_games.csv"
UA = "Mozilla/5.0 (research script; results only)"
SEASONS = range(2021, 2027)


def fetch():
    RAW.mkdir(parents=True, exist_ok=True)
    rec = RAW / "receipts.csv"
    for y in SEASONS:
        f = RAW / f"schedule_{y}.html.gz"
        if f.exists() and y < 2026:
            continue
        url = f"https://league-one.jp/en/schedule/?year={y}"
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r:
            status, body = r.status, r.read()
        f.write_bytes(gzip.compress(body, mtime=0))
        new = not rec.exists()
        with rec.open("a", newline="") as fp:
            w = csv.writer(fp)
            if new:
                w.writerow(["url", "file", "status", "bytes", "sha256", "fetched_utc"])
            w.writerow([url, f.name, status, len(body), hashlib.sha256(body).hexdigest(),
                        datetime.now(timezone.utc).isoformat()])
        print(y, status, len(body), flush=True)
        time.sleep(2.0)


def _text(s):
    return H.unescape(re.sub(r"<[^>]+>", " ", s)).strip()


def parse_season(y):
    h = gzip.decompress((RAW / f"schedule_{y}.html.gz").read_bytes()).decode("utf8", "ignore")
    tab = re.search(r'<div id="tab1".*?(?=<div id="tab2")', h, re.S)
    h1 = tab.group(0) if tab else h
    rows = []
    # each round: <h2 class="ttl"><em>R1</em><span>(12.12.2026 - 13.12.2026)</span></h2> ... c-schedule blocks
    for blk in re.finditer(r'<div class="c-schedule">(.*?)<!-- /\.broadcast -->', h1, re.S):
        b = blk.group(1)
        title = _text(re.search(r'<h3 class="ttl">(.*?)</h3>', b, re.S).group(1))
        dm = re.search(r'<p class="date">\s*(\d{1,2})\.(\d{1,2})', b)
        teams = re.findall(r'<p class="name only-pc">(.*?)</p>', b, re.S)
        scores = re.findall(r'<p class="score">(.*?)</p>', b, re.S)
        mid = re.search(r'/en/match/(\d+)', b)
        if not dm or len(teams) != 2 or len(scores) < 2:
            continue
        hs, as_ = _text(scores[0]), _text(scores[1])
        if not (hs.isdigit() and as_.isdigit()):
            continue
        # date "dd.mm": season runs Dec(year y) -> Jun(year y+1); the 2022 season (year=2021) ran Jan-May 2022
        dd, mm = int(dm.group(1)), int(dm.group(2))
        yr = y if (mm >= 8 and y >= 2022) else y + 1
        ft = "Full-Time" in b or "FT" in b
        rows.append(dict(season=y, date=f"{yr:04d}-{mm:02d}-{dd:02d}", title=title, home=_text(teams[0]),
                         away=_text(teams[1]), home_score=int(hs), away_score=int(as_),
                         match_id=mid.group(1) if mid else "", full_time_flag=int(ft),
                         source_url=f"https://league-one.jp/en/schedule/?year={y}"))
    return rows


def build():
    rows = []
    for y in SEASONS:
        if (RAW / f"schedule_{y}.html.gz").exists():
            rows += parse_season(y)
    g = pd.DataFrame(rows).drop_duplicates("match_id")
    g.to_csv(OUT, index=False)
    print(g.groupby("season").agg(n=("date", "size"), first=("date", "min"), last=("date", "max")).to_string())
    return g


if __name__ == "__main__":
    fetch()
    build()
