"""Individually published team histories for additional corroboration."""

from concurrent.futures import ThreadPoolExecutor

from . import download, read
from .nhl import TEAMS

CLUB = {v: k for k, v in TEAMS.items()}
CLUB.update(ARI="Arizona Coyotes", MTL="Montreal Canadiens")


def url(y, home):
    return f"https://en.wikipedia.org/wiki/{y}%E2%80%93{str(y + 1)[-2:]}_{CLUB[home].replace(' ', '_')}_season"


if __name__ == "__main__":
    d = read("results")
    urls = sorted({url(g.season, g.home) for g in d.itertuples()})
    print(len(urls), flush=True)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda i: download(urls[i::2], interval=2.3), range(2)))
