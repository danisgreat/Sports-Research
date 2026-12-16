"""Checked result capture. Original card files and training releases stay untouched."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ml.bulk_history import fetch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CAP = ROOT.parent / "one_chat_captures" / "2026-12-17-1"
URLS = {
    "sac3": "https://www.nba.com/pelicans/game/0022600354-pelicans-vs-kings-sacramento-ca-12-13-2026/event-details",
    "mia": "https://www.nba.com/heat/game/0022600321-hawks-vs-heat-miami-fl-12-01-2026/event-details",
    "sac": "https://www.nba.com/game/0022600354-pelicans-vs-kings-sacramento-ca-12-13-2026",
    "mtl": "https://www.nhl.com/scores/htmlreports/20262027/GS020445.HTM",
    "vil": "https://www.lhf.lv/en/game/pun-pri/20261205/35893/summary",
    "vil2": "https://lhf.lv/en/game/pun-pri/20261205/35893/summary",
    "mia2": "https://cdn.nba.com/static/json/liveData/boxscore/boxscore_0022600321.json",
    "sac2": "https://cdn.nba.com/static/json/liveData/boxscore/boxscore_0022600354.json",
    "mtl2": "https://api-web.nhle.com/v1/gamecenter/2026020445/boxscore",
}


def get(key):
    file = CAP / (key + ".json")
    if not file.exists():
        records = []
        data = fetch(URLS[key], CAP, key, records)
        file.write_text(json.dumps(records[0]))
    receipt = json.loads(file.read_bytes())
    data = (CAP / receipt["sha256"]).read_bytes()
    assert (
        hashlib.sha256(data).hexdigest() == receipt["sha256"]
        and receipt["url"] == URLS[key]
    )
    return receipt, data


def probe(key):
    try:
        _r, b = get(key)
        print(key, len(b), b[:36], flush=True)
    except (ValueError, OSError) as exc:
        print(key, str(exc)[:110])


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(probe, URLS))
