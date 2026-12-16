"""Recheck supplemental sporting finals using approved sources only."""

import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from bs4 import BeautifulSoup
from reconcile import save

from ml.source_access import fetch

STORE = (
    Path(__file__).resolve().parents[3].parent
    / "one_chat_captures"
    / "2026-12-17-zip-scores"
)
HOCKEY = {
    534: ("UTAH MAMMOTH", "COLORADO AVALANCHE"),
    536: ("FLORIDA PANTHERS", "BOSTON BRUINS"),
    537: ("CALGARY FLAMES", "BUFFALO SABRES"),
    538: ("LOS ANGELES KINGS", "DETROIT RED WINGS"),
    539: ("NEW YORK RANGERS", "NEW JERSEY DEVILS"),
    540: ("TAMPA BAY LIGHTNING", "PITTSBURGH PENGUINS"),
    541: ("CAROLINA HURRICANES", "COLUMBUS BLUE JACKETS"),
    546: ("WASHINGTON CAPITALS", "DALLAS STARS"),
}
BASKET = {
    "nba14": [(401910108, "Heat", "Bulls"), (401910110, "Warriors", "Grizzlies")],
    "nba15": [(401910115, "Spurs", "Cavaliers")],
    "ncaab14": [
        (401920764, "Charleston", "Belmont"),
        (401921737, "Arizona State", "Oregon State"),
        (401921730, "Northern Colorado", "Stanford"),
    ],
    "ncaab15": [
        (401912713, "North Carolina", "NC State"),
        (401917943, "East Texas A&M", "Central Arkansas"),
    ],
}


def grab(key):
    url = (
        f"https://www.nhl.com/scores/htmlreports/20262027/GS02{key:04}.HTM"
        if key in HOCKEY
        else f"https://www.scoresandodds.com/{key[:-2]}?date=2026-12-{key[-2:]}"
    )
    meta = STORE / (str(key) + ".json")
    if meta.exists():
        info = json.loads(meta.read_bytes())
        blob = (STORE / info["sha256"]).read_bytes()
        if info["source"] != url or hashlib.sha256(blob).hexdigest() != info["sha256"]:
            raise ValueError(key)
    else:
        blob, final = fetch(url, timeout=35)
        info = {
            "source": url,
            "final_url": final,
            "retrieved_utc": datetime.now(timezone.utc).isoformat(),
            "sha256": hashlib.sha256(blob).hexdigest(),
        }
        (STORE / info["sha256"]).write_bytes(blob)
        meta.write_text(json.dumps(info))
    text = " ".join(
        " ".join(BeautifulSoup(blob, "html.parser").stripped_strings).split()
    )
    out = []
    if key in HOCKEY:
        a, h = HOCKEY[key]
        match = re.search(
            r"VISITOR ([0-9]+) "
            + a
            + r".*?Game "
            + f"{key:04}"
            + r" Final HOME ([0-9]+) "
            + h,
            text,
        )
        if not match:
            raise ValueError(text[:280])
        out.append(
            {
                "fixture_id": f"NHL:202602{key:04}",
                "away": a,
                "home": h,
                "away_score": match[1],
                "home_score": match[2],
                **info,
            }
        )
    else:
        for fid, a, h in BASKET[key]:
            match = re.search(
                r"Notes ([0-9]+) "
                + re.escape(a)
                + r" [0-9]+-[0-9]+ ([0-9]+) .{0,400}? ([0-9]+) "
                + re.escape(h)
                + r" [0-9]+-[0-9]+ ([0-9]+) ",
                text,
            )
            if not match or int(match[3]) != int(match[1]) + 1:
                raise ValueError((key, a, h))
            out.append(
                {
                    "fixture_id": f"ESPN:{fid}",
                    "away": a,
                    "home": h,
                    "away_score": match[2],
                    "home_score": match[4],
                    **info,
                }
            )
    return out


if __name__ == "__main__":
    STORE.mkdir(exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        rows = [r for result in pool.map(grab, [*HOCKEY, *BASKET]) for r in result]
    save("approved_score_checks.csv", rows)
