"""Match-centre editorial links and dated news metadata. Leave text in source cache."""

import hashlib
import re
import sys
from urllib.parse import urljoin

import pandas as pd
from bs4 import BeautifulSoup

from . import cached, download, save
from .intake import detail


def links():
    for c, y, g, u in detail():
        if not (b := cached(u)):
            continue
        for a in BeautifulSoup(b, "html.parser").select(
            'a[aria-label][href*="/news/"]'
        ):
            label = a["aria-label"]
            if " Article - " not in label:
                continue
            topic = label.split(" Article - ")[0]
            ref = urljoin(u, a["href"])
            if not ref.startswith("https://www.nrl.com/news/"):
                continue
            if "Match Report" in topic:
                kind = "report"
            elif re.search(
                "coach|sack|appoint|signs|extends|resigns|referee|official|whistle|bunker|umpire",
                label,
                re.IGNORECASE,
            ):
                kind = "staff_review"
            elif re.search(
                "injur|banned|suspens|charged|ruled out|sidelined|team list|late mail|judiciary",
                label,
                re.IGNORECASE,
            ):
                kind = "availability_review"
            else:
                continue
            yield {"source": u, "url": ref, "kind": kind, "topic": topic}


def main():
    d = pd.DataFrame(links()).drop_duplicates()
    print(d.kind.value_counts(), flush=True)
    if "--download" in sys.argv:
        download(d.url)
    rows = []
    for url in d.url.unique():
        if not (b := cached(url)):
            continue
        h = BeautifulSoup(b, "html.parser")
        dt = h.select_one("time[datetime]")
        author = h.select_one('[itemprop="author"],.author__name')
        body = h.select_one(
            '[itemprop="articleBody"],.article__body,.s-cms-content--article'
        )
        txt = (
            " ".join(p.get_text(" ", strip=True) for p in body.select("p"))
            if body
            else ""
        )
        rows.append(
            {
                "url": url,
                "published": dt["datetime"] if dt else None,
                "author": author.get_text(" ", strip=True) if author else None,
                "words": len(txt.split()),
                "body_sha256": hashlib.sha256(txt.encode()).hexdigest()
                if txt
                else None,
            }
        )
    if rows:
        d = d.merge(pd.DataFrame(rows), how="left", on="url", validate="m:1")
        print(
            d.groupby("kind").agg(
                links=("url", "size"),
                date=("published", "count"),
                long=("words", lambda x: x.ge(100).sum()),
            )
        )
        if "--write" in sys.argv:
            save("editorial", d)


if __name__ == "__main__":
    main()
