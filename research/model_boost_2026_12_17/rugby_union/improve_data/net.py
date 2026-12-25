"""Polite cached HTTP GET with receipts (rugby union improve_data, 18 Dec 2026).

Every network read goes through get(): cached gzip file under PRIV/raw, one receipt row per request
(url, file, bytes, sha256, status, at_utc, source_type). Stops on 403/429 (never retried or routed round).
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_union/improve_data"
RECEIPTS = PRIV / "raw/receipts.csv"
UA = "Mozilla/5.0 (research script; results only)"
_last = [0.0]


class Blocked(RuntimeError):
    pass


def _receipt(row):
    new = not RECEIPTS.exists()
    RECEIPTS.parent.mkdir(parents=True, exist_ok=True)
    with RECEIPTS.open("a", newline="") as fp:
        w = csv.writer(fp)
        if new:
            w.writerow(["url", "file", "bytes", "sha256", "status", "at_utc", "source_type"])
        w.writerow(row)


def get(url: str, path: Path, source_type: str, delay: float = 0.6, refresh: bool = False, timeout: int = 60):
    """Return bytes for url (cached at path, gzip). None on 404. Raises Blocked on 403/429."""
    path = Path(path)
    if path.exists() and not refresh:
        return gzip.decompress(path.read_bytes())
    wait = delay - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    status, body = None, None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                status, body = r.status, r.read()
            break
        except urllib.error.HTTPError as e:
            status = e.code
            if e.code in (403, 429):
                _receipt([url, "", 0, "", status, datetime.now(timezone.utc).isoformat(timespec="seconds"), source_type])
                raise Blocked(f"{status} {url}")
            if e.code == 404:
                break
            time.sleep(3 * (attempt + 1))
        except Exception:
            status = "error"
            time.sleep(3 * (attempt + 1))
    _last[0] = time.time()
    if body is None:
        _receipt([url, "", 0, "", status, datetime.now(timezone.utc).isoformat(timespec="seconds"), source_type])
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(body))
    _receipt([url, str(path.relative_to(PRIV)), len(body), hashlib.sha256(body).hexdigest(), status,
              datetime.now(timezone.utc).isoformat(timespec="seconds"), source_type])
    return body
