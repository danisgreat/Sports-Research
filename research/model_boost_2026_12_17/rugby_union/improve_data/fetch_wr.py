"""World Rugby match API (api.wr-rims-prod.pulselive.com, the public feed behind world.rugby; no robots file,
SOURCE_ACCESS_AUDIT: NO_RULES_FILE) for men's 15s: venue + venue country (neutral flags), referees and team lists.

Usage:
    python3 fetch_wr.py list [2005 2026]       # monthly match listings, sport=mru
    python3 fetch_wr.py summary <ids_file>     # per-match summary (teams, team lists, officials)
Raw JSON cached gzip under ~/sports_private_data/.../improve_data/raw/wr_*; receipts in raw/receipts.csv.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import net  # noqa: E402

BASE = "https://api.wr-rims-prod.pulselive.com/rugby/v3"
ST = "original (World Rugby public match API)"


def months(y0, y1):
    for y in range(y0, y1 + 1):
        for m in range(1, 13):
            a = date(y, m, 1)
            b = date(y + (m == 12), m % 12 + 1, 1)
            if a > date.today():
                return
            yield a, date.fromordinal(b.toordinal() - 1)


def list_matches(y0=2005, y1=2026):
    n = 0
    for a, b in months(y0, y1):
        page, pages = 0, 1
        while page < pages:
            url = f"{BASE}/match?startDate={a}&endDate={b}&sort=asc&pageSize=100&sport=mru&page={page}"
            refresh = b >= date(2026, 10, 1)        # recent months may have changed
            raw = net.get(url, net.PRIV / f"raw/wr_list/{a:%Y-%m}_p{page}.json.gz", ST, refresh=refresh)
            d = json.loads(raw)
            pages = d["pageInfo"]["numPages"]
            n += len(d["content"])
            page += 1
        print(a, n, flush=True)


def summaries(ids, threads=3):
    """Three request threads at most (about 2 requests a second in all); ids shuffled so a partial run covers every year."""
    import random
    import threading
    ids = [m for m in ids if not (net.PRIV / f"raw/wr_summary/{m}.json.gz").exists()]
    random.Random(7).shuffle(ids)
    lock = threading.Lock()
    it = iter(enumerate(ids))

    def work():
        while True:
            with lock:
                try:
                    i, mid = next(it)
                except StopIteration:
                    return
            net.get(f"{BASE}/match/{mid}/summary", net.PRIV / f"raw/wr_summary/{mid}.json.gz", ST, delay=0.0)
            if i % 200 == 0:
                print(i, mid, flush=True)
    ts = [threading.Thread(target=work) for _ in range(threads)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()


if __name__ == "__main__":
    if sys.argv[1] == "list":
        a = [int(x) for x in sys.argv[2:4]] or [2005, 2026]
        list_matches(*a)
    elif sys.argv[1] == "summary":
        ids = [x.strip() for x in Path(sys.argv[2]).read_text().split() if x.strip()]
        summaries(ids)
