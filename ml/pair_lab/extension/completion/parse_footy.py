"""Run alongside the fixture downloader. A failed page never becomes a score."""

import hashlib
import json
import time

import pandas as pd

from . import BASE, cached, save
from .detail import match_page
from .match_pages import pending, priority


def parse_cached(wait=False):
    folder = BASE / "footy_rows"
    folder.mkdir(parents=True, exist_ok=True)
    for _, u in sorted(pending(), key=priority):
        key = hashlib.sha256(u.encode()).hexdigest()
        record = BASE / "requests" / (key + ".json")
        path = folder / (key + ".json")
        if path.exists():
            continue
        while wait and not record.exists():
            time.sleep(3)
        raw = cached(u)
        if not raw:
            continue
        d = match_page(raw, u)
        with path.open("x") as f:
            json.dump(d or {"rejected": u}, f)


def collect():
    rows = [
        json.loads(p.read_text()) for p in sorted((BASE / "footy_rows").glob("*.json"))
    ]
    t = pd.DataFrame([v for v in rows if "rejected" not in v])
    print(
        "pages",
        len(rows),
        "parsed",
        len(t),
        "player lines",
        t.player_rows.sum(),
        flush=True,
    )
    return t


if __name__ == "__main__":
    parse_cached(wait=True)
    save("footy_details", collect(), True)
