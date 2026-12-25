"""Venue coordinates for the cricket grounds in Cricsheet (DATA agent, 18 Dec 2026; research only).

Source: English Wikipedia article pages (https://en.wikipedia.org/wiki/<title>, allowed by robots.txt; the /w/ and
/api/ paths are not used). For each Cricsheet (venue, city) pair the ground's own article is tried first (the venue name
before the comma, then the full name), then the city's article. Coordinates are read from the page's geo microformat
(<span class="geo">lat; lon</span>). Disambiguation pages are skipped. At most 1 request per second; pages cached.

    python research/model_boost_2026_12_17/cricket/improve_data/geo.py

Writes (private) improve_data/raw/wiki_geo/<hash>.html and improve_data/venue_geo.csv with
venue, city, matches, title_used, level (venue | city), lat, lon, fetched_utc, sha256.
"""
from __future__ import annotations

import csv
import hashlib
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

PRIV = Path(os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/cricket"))
OUT = PRIV / "improve_data"
RAW = OUT / "raw" / "wiki_geo"
UA = "sports-research-data/1.0 (research; contact via repository)"
_last = [0.0]
CACHE_ONLY = "--cache-only" in sys.argv   # after an HTTP 429: build the table from cached pages, fetch nothing


def fetch(title: str):
    RAW.mkdir(parents=True, exist_ok=True)
    f = RAW / (hashlib.sha1(title.encode()).hexdigest()[:16] + ".html")
    if f.exists():
        b = f.read_bytes()
        return (b.decode("utf-8", "replace") if b else None), f
    if CACHE_ONLY:
        return None, f
    wait = 1.05 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    url = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"), safe="")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    _last[0] = time.time()
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            b = r.read()
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            raise SystemExit(f"stopped: HTTP {e.code} from Wikipedia (not retried)")
        b = b""
    except Exception:
        return None, f
    f.write_bytes(b)
    return (b.decode("utf-8", "replace") if b else None), f


# Hand-entered city-level coordinates (approximate, +-10 km) where the ground's own article could not be used.
MANUAL = {"Etihad Stadium, Melbourne": (-37.81, 144.96, "manual: Melbourne city centre (Docklands)"),
          "Warner Park, St Kitts": (17.30, -62.72, "manual: Basseterre, St Kitts"),
          "Green Park, Kanpur": (26.45, 80.33, "manual: Kanpur")}

GEO = re.compile(r'<span class="geo">\s*(-?\d+(?:\.\d+)?)\s*;\s*(-?\d+(?:\.\d+)?)\s*</span>')


def coords(html: str | None):
    if not html:
        return None
    if 'id="disambigbox"' in html or "mw-disambig" in html[:200000] and "may refer to" in html:
        return None
    m = GEO.search(html)
    return (float(m[1]), float(m[2])) if m else None


def main():
    t = pd.read_parquet(PRIV / "innings.parquet", columns=["match_id", "inns", "venue", "city"])
    t = t[t.inns == 1]
    g = t.groupby(["venue", "city"]).size().sort_values(ascending=False).reset_index(name="matches")
    rows = []
    for i, r in g.iterrows():
        venue, city = r.venue, r.city or ""
        cands = []
        head = venue.split(",")[0].strip()
        for c in (head, venue.strip()):
            if c and c not in cands:
                cands.append(("venue", c))
        if city:
            cands.append(("city", city))
        got = None
        toks = [t for t in [city, *[x.strip() for x in venue.split(",")[1:]]] if t]
        for level, title in cands:
            html, f = fetch(title)
            c = coords(html)
            if c and level == "venue" and toks:
                # a ground's article must name its city outside hatnotes (else e.g. "Warner Park" -> Madison, WI)
                body = re.sub(r'<div[^>]*class="[^"]*hatnote[^"]*"[^>]*>.*?</div>', " ", html, flags=re.S).lower()
                if not any(t.lower() in body for t in toks):
                    continue
            if c:
                got = (level, title, c, f)
                break
        rec = dict(venue=venue, city=city, matches=int(r.matches))
        if got:
            level, title, (lat, lon), f = got
            rec.update(level=level, title_used=title, lat=lat, lon=lon,
                       sha256=hashlib.sha256(f.read_bytes()).hexdigest())
        else:
            rec.update(level="", title_used="", lat="", lon="", sha256="")
        rec["fetched_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        rows.append(rec)
        if i % 50 == 0:
            print(i, venue, rec.get("level"), flush=True)
    for rec in rows:   # grounds whose article lookup went wrong: city-level coordinates entered by hand, labelled
        for pat, (lat, lon, note) in MANUAL.items():
            if pat in rec["venue"]:
                rec.update(level="manual_city", title_used=note, lat=lat, lon=lon, sha256="")
    with open(OUT / "venue_geo.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("done", len(rows), sum(1 for r in rows if r["level"]), flush=True)


if __name__ == "__main__":
    sys.exit(main())
