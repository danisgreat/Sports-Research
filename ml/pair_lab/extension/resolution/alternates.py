"""Candidate circuits with no overlap in competition identity with the existing groups."""

from urllib.parse import urljoin

import pandas as pd
from bs4 import BeautifulSoup

from ..completion.scores import observations
from ..completion.series import DATABASE, links
from . import YEARS, cached, download

CIRCUITS = {
    "basketball": (
        "Basketball",
        [
            "argentina-argentina-liga-nacional",
            "brazil-brazil-nbb",
            "israel-israeli-basketball-super-league",
            "australia-wnbl",
            "finland-korisliiga",
        ],
    ),
    "football": (
        "Soccer",
        ["belgium-pro-league", "austria-austrian-bundesliga", "australia-a-league-men"],
    ),
    "ice-hockey": ("Ice hockey", ["finland-mestis", "poland-polska-hokej-liga"]),
}


def pages():
    for cat, (sport, names) in CIRCUITS.items():
        known = links(cat)
        for name in names:
            if name in known:
                yield sport, name, f"{DATABASE}/{cat}/{name}"


def files():
    for sport, name, u in pages():
        if not (raw := cached(u)):
            continue
        allowed = {f"{u}/{y}.csv": y for y in YEARS}
        for url in sorted(
            {
                urljoin(u, a["href"])
                for a in BeautifulSoup(raw, "html.parser").select('a[href$=".csv"]')
            }
        ):
            if url in allowed:
                yield sport, name, url, allowed[url]


def collect():
    for sp, item, url, y in files():
        if not (raw := cached(url)):
            continue
        for r in observations(raw, sp, 0, item, y):
            if r and r["a"] != r["b"]:
                yield dict(r, year=y, source=url, feed="candidate_archive")


if __name__ == "__main__":
    download([v[2] for v in pages()])
    download([v[2] for v in files()])
    data = pd.DataFrame(collect())
    print(data.groupby(["league", "year"]).size().unstack())
    print(data.duplicated(["league", "date", "a", "b"], keep=False).sum())
