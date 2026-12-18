"""Polite, cached downloads of rugbyleagueproject.org (RLP) season results pages and calendar competition lists.

    python research/model_boost_2026_12_17/rugby_league/fetch.py calendar 1998 2020
    python research/model_boost_2026_12_17/rugby_league/fetch.py results nrl-2015 super-league-2015 ...
    python research/model_boost_2026_12_17/rugby_league/fetch.py auto           # results pages for every slug in SLUGS

Every request goes through ml.source_access.fetch (robots checked for the script reader); at least 1.2 s between requests;
bodies are kept (gzip) under the private raw/ folder and listed in raw/receipts.csv (url, status, bytes, sha256, time).
Results pages only: no odds, prices or tips exist on these pages and none are read.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
PRIVATE = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_league"
RAW = PRIVATE / "raw" / "rlp"
RLP = "https://www.rugbyleagueproject.org"
UA = "sports-results-research/1.0"
_last = [0.0]


def cache_path(url: str) -> Path:
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", url.replace(RLP, "").strip("/"))
    return RAW / (name + ".html.gz")


def get(url: str, refresh: bool = False) -> str | None:
    """Return the page text (cache first). None on a refusal or error (logged in receipts)."""
    from ml import source_access

    p = cache_path(url)
    if p.exists() and not refresh:
        return gzip.decompress(p.read_bytes()).decode("utf-8", "replace")
    RAW.mkdir(parents=True, exist_ok=True)
    wait = 1.2 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.time()
    status, body = "200", b""
    try:
        body = source_access.fetch_bytes(url, user_agent=UA, timeout=90)
    except Exception as exc:  # refusal, 404, timeout: recorded, never retried round a block
        status = "ERR:" + type(exc).__name__ + ":" + str(exc)[:120].replace("\n", " ")
    rec = RAW.parent / "receipts.csv"
    new = not rec.exists()
    with rec.open("a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["url", "status", "bytes", "sha256", "retrieved_at", "cache_file"])
        w.writerow([url, status, len(body), hashlib.sha256(body).hexdigest() if body else "",
                    datetime.now(timezone.utc).isoformat(timespec="seconds"), p.name if body else ""])
    if not body:
        return None
    p.write_bytes(gzip.compress(body, mtime=0))
    return body.decode("utf-8", "replace")


def calendar(y: int) -> str | None:
    return get(f"{RLP}/calendar/{y}/comps.html")


def results(slug: str) -> str | None:
    return get(f"{RLP}/seasons/{slug}/results.html")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:]
    if cmd == "calendar":
        for y in range(int(args[0]), int(args[1]) + 1):
            print(y, bool(calendar(y)), flush=True)
    elif cmd == "results":
        for s in args:
            print(s, bool(results(s)), flush=True)
