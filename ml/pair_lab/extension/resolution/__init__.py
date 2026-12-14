"""Fourth-pass evidence. Older data and reports remain unchanged."""

import gzip
import hashlib
import json
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

from .. import DATA, OUT, fetch
from .. import YEARS as YEARS
from ..recovery import cached

BASE = DATA / "resolution"
REPORT = OUT / "resolution"
PREV = OUT / "completion"
WIKI = "https://en.wikipedia.org/wiki/"


def save(name, df, private=False):
    p = (BASE if private else REPORT) / (name + (".csv.gz" if private else ".csv"))
    p.parent.mkdir(exist_ok=True, parents=True)
    b = df.to_csv(index=False, lineterminator="\n").encode()
    if private:
        b = gzip.compress(b, mtime=0)
    if p.exists():
        if p.read_bytes() != b:
            raise ValueError(f"changed {p}")
    else:
        with p.open("xb") as f:
            f.write(b)


def download(urls, *, interval=1.05):
    folder = BASE / "requests"
    folder.mkdir(exist_ok=True, parents=True)
    buckets = defaultdict(list)
    for url in dict.fromkeys(urls):
        buckets[urlsplit(url).netloc].append(url)

    def work(item):
        host, urls = item
        success = 0
        for u in urls:
            path = folder / (hashlib.sha256(u.encode()).hexdigest() + ".json")
            if path.exists():
                continue
            start = time.monotonic()
            record = {"url": u}
            hit = cached(u)
            try:
                b = hit or fetch(u)
                record.update(size=len(b), sha256=hashlib.sha256(b).hexdigest())
                success += 1
            except (OSError, ValueError) as exc:
                record["error"] = str(exc)[:220]
            with path.open("x") as f:
                json.dump(record, f)
            if not hit:
                time.sleep(max(0, interval - (time.monotonic() - start)))
        print(host, success, len(urls), flush=True)

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(work, buckets.items()))
