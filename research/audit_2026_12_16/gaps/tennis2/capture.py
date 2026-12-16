import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from ml.source_access import fetch

B = Path.home() / "sports_private_data/audit_20261216/gaps/tennis2"
B.mkdir(parents=True, exist_ok=True)


def grab(url):
    key = hashlib.sha256(url.encode()).hexdigest()[:20]
    f = B / (key + ".json")
    if not f.exists():
        try:
            b, end = fetch(url, timeout=15)
        except (OSError, ValueError) as e:
            print(e)
            return
        sha = hashlib.sha256(b).hexdigest()
        (B / sha).write_bytes(b)
        f.write_text(
            json.dumps(
                {
                    "url": url,
                    "final": end,
                    "sha": sha,
                    "observed": datetime.now(timezone.utc).isoformat(),
                }
            )
        )
    return BeautifulSoup(
        (B / json.loads(f.read_bytes())["sha"]).read_bytes(), "html.parser"
    )


if __name__ == "__main__":
    prefix = "https://en.tennistemple.com"
    events = [
        "oviedo-2026/38457",
        "lausanne-2026/48772",
        "oldenzaal-2026/42946",
        "falun-2026/35439",
    ]
    urls = [prefix + "/competitions/" + e + "/orderofplay" for e in events]
    urls += [prefix + "/competitions/" + e + "/draw" for e in events]
    with ThreadPoolExecutor(5) as pool:
        soups = list(pool.map(grab, urls))
        pages = {
            prefix + a["href"]
            for s in soups[:4]
            if s
            for a in s.select("a[href]")
            if "/orderofplay/2026-" in a["href"]
            and a["href"].startswith("/competitions/")
        }
        print(len(pages))
        list(pool.map(grab, sorted(pages)))
