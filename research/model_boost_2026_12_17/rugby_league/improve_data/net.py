"""Polite cached fetcher for the rugby league improve_data agent (18 December 2026).

Every request goes through ml.source_access.fetch (robots checked, redirects checked), at least `gap` seconds apart
per host, is cached gzip in the private folder, and gets a receipt (url, final url, status, bytes, sha256, time).
A refusal (403/429/robots/challenge) stops the run: nothing is retried round a block.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_league/improve_data"
UA = "sports-results-research/1.0"
_last: dict = {}


class Blocked(SystemExit):
    pass


def cache_path(sub: str, name: str) -> Path:
    p = PRIV / sub
    p.mkdir(parents=True, exist_ok=True)
    return p / (name + ".gz")


def get(url: str, sub: str, name: str, gap: float = 1.2, timeout: int = 90, refetch: bool = False) -> bytes | None:
    """Return the body (cached if present). None on 404/other error (recorded)."""
    p = cache_path(sub, name)
    if p.exists() and not refetch:
        return gzip.decompress(p.read_bytes())
    from urllib.parse import urlparse
    from ml import source_access
    host = urlparse(url).netloc
    wait = gap - (time.time() - _last.get(host, 0.0))
    if wait > 0:
        time.sleep(wait)
    _last[host] = time.time()
    status, body, final = "200", b"", ""
    try:
        body, final = source_access.fetch(url, user_agent=UA, timeout=timeout)
    except Exception as exc:  # recorded, never retried round a block
        status = "ERR:" + type(exc).__name__ + ":" + str(exc)[:160].replace("\n", " ")
    rec = PRIV / "receipts.csv"
    new = not rec.exists()
    with rec.open("a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["url", "final_url", "status", "bytes", "sha256", "retrieved_at"])
        w.writerow([url, final, status, len(body), hashlib.sha256(body).hexdigest() if body else "",
                    datetime.now(timezone.utc).isoformat(timespec="seconds")])
    if not body:
        if any(k in status for k in ("403", "429", "REFUSED", "captcha", "challenge")):
            raise Blocked("stopped (no retry round a block): " + status + " " + url)
        return None
    p.write_bytes(gzip.compress(body, mtime=0))
    return body
