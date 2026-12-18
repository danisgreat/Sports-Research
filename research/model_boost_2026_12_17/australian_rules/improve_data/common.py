"""Shared paths, polite HTTP getter with receipts, and venue coordinates for the improve_data scripts (research only)."""
from __future__ import annotations

import hashlib
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(SPORT, "../../.."))
PRIV0 = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/australian_rules")
PRIV = os.path.join(PRIV0, "improve_data")
RAW = os.path.join(PRIV, "raw")
TAB = os.path.join(PRIV, "tables")
RES = os.path.join(HERE, "results")
UA = "research-client/1.0 (sports research; 1 request per second)"

_last: dict[str, float] = {}


class Refused(Exception):
    """403/401/429-daily/CAPTCHA: the caller must stop using the source (never get round it)."""


def get(url: str, path: str, gap: float = 1.1, refresh: bool = False, data: bytes | None = None) -> bytes:
    """Fetch url once into path (cache), at most one request per `gap` seconds per host; append a receipt line."""
    if not refresh and os.path.exists(path) and os.path.getsize(path) > 20:
        return open(path, "rb").read()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    host = url.split("/")[2]
    for attempt in range(4):
        wait = _last.get(host, 0) + gap - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[host] = time.time()
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"}, data=data)
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                body = r.read()
            break
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                raise Refused(f"{exc.code} {url}") from exc
            if exc.code == 429:
                ra = int(exc.headers.get("Retry-After") or 0)
                if ra > 600 or attempt == 3 or ra == 0 and attempt >= 1:
                    raise Refused(f"429 {url}") from exc
                time.sleep(max(ra, 60))
                continue
            if exc.code == 404:
                raise
            if attempt == 3:
                raise
            time.sleep(5 * (attempt + 1))
        except urllib.error.URLError:
            if attempt == 3:
                raise
            time.sleep(5 * (attempt + 1))
    low = body[:4000].lower()
    if b"captcha" in low or b"cf-challenge" in low or b"just a moment" in low:
        raise Refused(f"challenge page {url}")
    with open(path, "wb") as fh:
        fh.write(body)
    with open(os.path.join(RAW, "receipts.tsv"), "a") as fh:
        fh.write(f"{datetime.now(timezone.utc).isoformat()}\t{url}\t{len(body)}\t{hashlib.sha256(body).hexdigest()[:16]}"
                 f"\t{os.path.relpath(path, RAW)}\n")
    return body


def venue_coords() -> dict:
    """Ground coordinates: the best model's table plus AFLW grounds it lacked (approximate ones say so)."""
    import sys
    sys.path.insert(0, os.path.join(SPORT, "best"))
    from build_inputs import VENUES, ROOFED  # noqa: E402
    v = dict(VENUES)
    v.update({
        "Markscon Stadium": (-37.822, 145.124),          # Hawthorn AFLW home (eastern Melbourne), approximate
        "Sullivan Logistics Stadium": (-31.932, 115.910),  # West Coast AFLW home, Perth (approximate: Lathlain)
        "Cockburn ARC Oval": (-32.131, 115.851),
        "Kennedy Community Centre": (-37.983, 145.121),
        "C.ex Coffs International Stadium": (-30.316, 153.098),
        "Wilson Storage Trevor Barker Beach Oval": (-37.952, 145.001),
        "Bond University": (-28.073, 153.416),
        "Maroochydore": (-26.660, 153.090),
        "Moreton Bay Central Sports Complex": (-27.230, 153.050),
        "South Pine Sports Complex": (-27.350, 152.980),
        "Robertson Oval": (-34.590, 148.370),
        "Mildura Sporting Precinct": (-34.200, 142.150),
        "Melbourne Avalon Airport Oval": (-37.899, 144.661),
        "Ted Summerton Recreational Reserve": (-38.237, 146.393),
        "KGM Centre": (-37.800, 144.990),                # approximate (Melbourne)
        "Magain Stadium": (-34.920, 138.600),            # approximate (Adelaide)
        "Stratarama Stadium": (-34.920, 138.600),        # approximate (Adelaide)
    })
    return v, set(ROOFED)
