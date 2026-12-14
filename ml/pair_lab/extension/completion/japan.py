"""Top League season pages use the opening calendar year in the URL."""

import hashlib
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from . import BASE, cached, fetch
from .sources import foreign


def fixture(extra=False):
    for name, y, url in foreign():
        if name != "Japan" or y == 2021:
            continue
        if not cached(url):
            continue
        soup = BeautifulSoup(cached(url), "html.parser")
        if str(y) not in soup.title.text:
            continue
        for tr in soup.select("table.games tr"):
            if not tr.select_one(".teams"):
                continue
            links = tr.select(".teams a[href^='/team/']")
            link = tr.select_one(".teams a[href^='/schedule/detail/']")
            phase = tr.find_previous("h2").get_text(" ", strip=True)
            if len(links) != 2 or not link or "チャレンジ" in phase:
                continue
            points = re.fullmatch(r"(\d+)\s*-\s*(\d+)", link.get_text(" ", strip=True))
            match = re.search(
                r"(\d+)/(\d+)\s*\(([日月火水木金土])\)",
                tr.select_one(".date").get_text(" ", strip=True),
            )
            if not points or not match:
                continue
            month, day = map(int, match.groups()[:2])
            dt = date(y + int(month < 6), month, day)
            if dt.year < 2015 or "月火水木金土日"[dt.weekday()] != match[3]:
                continue
            fields = (
                dt,
                phase,
                links[0].text.strip(),
                links[1].text.strip(),
                int(points[1]),
                int(points[2]),
                tr.select_one(".site").get_text(" ", strip=True),
                url,
                urljoin(url, link["href"]),
            )
            yield (*fields, tr) if extra else fields


def collect():
    folder = BASE / "requests"
    folder.mkdir(exist_ok=True, parents=True)

    def get(u):
        path = folder / (hashlib.sha256(u.encode()).hexdigest() + ".json")
        if path.exists():
            return
        rec = {"url": u}
        try:
            b = fetch(u)
            rec.update(sha256=hashlib.sha256(b).hexdigest(), size=len(b))
        except (OSError, ValueError) as e:
            rec["error"] = str(e)[:180]
        with path.open("x") as out:
            json.dump(rec, out)

    urls = list(dict.fromkeys(t[-1] for t in fixture()))
    print(len(urls), flush=True)
    with ThreadPoolExecutor(3) as pool:
        jobs = []
        for u in urls:
            if cached(u):
                continue
            jobs.append(pool.submit(get, u))
            time.sleep(0.8)
        for job in jobs:
            job.result()


if __name__ == "__main__":
    collect()
