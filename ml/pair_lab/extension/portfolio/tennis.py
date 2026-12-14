from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..completion.scores import observations
from ..completion.series import DATABASE, links
from . import YEARS, cached, download


def pages():
    for name in links("tennis"):
        if name.endswith("-mixed-doubles") or name.startswith("exhibition-"):
            yield name, f"{DATABASE}/tennis/{name}"


def files():
    for name, url in pages():
        if not (b := cached(url)):
            continue
        links = {
            urljoin(url, t["href"])
            for t in BeautifulSoup(b, "html.parser").select('a[href$=".csv"]')
        }
        for y in YEARS:
            u = f"{url}/{y}.csv"
            if u in links:
                yield name, y, u


def collect():
    for name, y, u in files():
        if not (b := cached(u)):
            continue
        for r in observations(b, "Tennis", 0, name, y):
            if (
                name.endswith("mixed-doubles")
                and y == 2020
                and name != "atp-australian-open-mixed-doubles"
            ):
                continue
            yield dict(r, source=u, year=y)


if __name__ == "__main__":
    download([u for _, u in pages()])
    download([u for _, _, u in files()])
    from collections import Counter

    print(Counter((r["league"], r["year"]) for r in collect()))
