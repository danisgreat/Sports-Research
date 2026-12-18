"""Fetch TennisDB (tennis-db.com) season match lists: exact match dates for ATP and WTA main-tour matches incl.
qualifying. robots.txt allows these pages for all agents (and names AI agents as welcome); only /api/, /dev/, /auth/
are disallowed. Plain HTML pages /matches?season=Y&page=N and /wta/matches?season=Y&page=N, one request every 3 s.
A 403/429/challenge stops the run. Raw pages: PRIVATE/raw/tennisdb/<tour>_<season>_<page>.html.gz, receipts in
PRIVATE/raw/tennisdb_receipts.csv; resumable.   Usage: python3 -I fetch_tennisdb.py [first_season] [last_season]
"""
from __future__ import annotations
import csv, gzip, hashlib, re, sys, time, urllib.request, urllib.error
from datetime import datetime, timezone
from pathlib import Path

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/tennis/improve_data"
RAW = PRIV / "raw/tennisdb"
REC = PRIV / "raw/tennisdb_receipts.csv"
UA = "sports-research-model/1.0 (research)"


def http(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""


def receipt(url, st, body, dest):
    new = not REC.exists()
    with REC.open("a", newline="") as fp:
        w = csv.writer(fp)
        if new:
            w.writerow(["retrieved_utc", "url", "status", "bytes", "sha256", "file"])
        w.writerow([datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), url, st, len(body),
                    hashlib.sha256(body).hexdigest(), dest])


def main(y0=2014, y1=2026):
    RAW.mkdir(parents=True, exist_ok=True)
    done = set()
    if REC.exists():
        done = {r["url"] for r in csv.DictReader(REC.open()) if r["status"] == "200"}
    for tour, base in (("atp", "https://tennis-db.com/matches"), ("wta", "https://tennis-db.com/wta/matches")):
        for y in range(y1, y0 - 1, -1):
            page, last = 1, 1
            while page <= last:
                url = f"{base}?season={y}&page={page}"
                dest = RAW / f"{tour}_{y}_{page:03d}.html.gz"
                if url in done and dest.exists():
                    body = gzip.decompress(dest.read_bytes())
                else:
                    st, body = http(url)
                    blocked = st in (403, 429) or b"Just a moment" in body[:3000]
                    if st == 200 and not blocked:
                        dest.write_bytes(gzip.compress(body))
                    receipt(url, st, body, str(dest.relative_to(PRIV)) if st == 200 else "")
                    if blocked:
                        print("STOP blocked", st, url, flush=True)
                        return
                    if st != 200:
                        print("status", st, url, flush=True)
                        break
                    time.sleep(3)
                m = re.search(rb'name="page" type="number" min="1" max="(\d+)"', body)
                last = int(m.group(1)) if m else 1
                page += 1
            print(tour, y, "pages", last, flush=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    main(int(a[0]) if a else 2014, int(a[1]) if len(a) > 1 else 2026)
