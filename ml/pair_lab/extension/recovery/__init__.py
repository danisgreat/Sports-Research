"""Second-pass dated source recovery. Raw material stays in the private workspace."""

import hashlib
import json
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

from .. import DATA, OUT, fetch
from .. import YEARS as YEARS

BASE = DATA / "recovery"
REPORT = OUT / "recovery"


def save(name, t, private=False):
    path = (BASE if private else REPORT) / (name + (".csv.gz" if private else ".csv"))
    path.parent.mkdir(exist_ok=True, parents=True)
    b = t.to_csv(index=False, lineterminator="\n").encode("utf8")
    if private:
        import gzip

        b = gzip.compress(b, mtime=0)
    if path.exists():
        if path.read_bytes() != b:
            raise FileExistsError(path)
    else:
        with path.open("xb") as f:
            f.write(b)


def download(urls, *, interval=1.85):
    groups = defaultdict(list)
    for url in dict.fromkeys(urls):
        groups[urlsplit(url).netloc].append(url)

    def work(pair):
        host, tasks = pair
        ok = 0
        for u in tasks:
            key = hashlib.sha256(u.encode()).hexdigest()
            failed = BASE / "attempts" / (key + ".json")
            failed.parent.mkdir(exist_ok=True, parents=True)
            if failed.exists():
                continue
            existing = (DATA / "cache" / (key + ".json")).exists()
            start = time.monotonic()
            try:
                fetch(u)
                ok += 1
            except (OSError, ValueError) as exc:
                failed.write_text(json.dumps({"url": u, "error": str(exc)[:150]}))
            if not existing:
                time.sleep(max(0, interval - (time.monotonic() - start)))
        print(host, ok, len(tasks), flush=True)

    with ThreadPoolExecutor(9) as pool:
        list(pool.map(work, groups.items()))


def cached(url):
    key = hashlib.sha256(url.encode()).hexdigest()
    if (DATA / "cache" / (key + ".json")).exists():
        return fetch(url)
    return None
