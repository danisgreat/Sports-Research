"""Resolve crew residuals via official league Game Center links."""

from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

from . import cached, download, fetch, save


def listing():
    t = pd.read_csv(Path(__file__).with_name("outstanding.csv"))

    def url(d):
        y, w = d.game_id.split("_")[:2]
        return (
            "https://www.nfl.com/games/"
            + d.away_name.split()[-1].lower()
            + "-at-"
            + d.home_name.split()[-1].lower()
            + "-"
            + y
            + "-reg-"
            + str(int(w))
        )

    t["listing"] = t.apply(url, axis=1)
    return t


def gamebook(u):
    if not cached(u):
        return ""
    s = BeautifulSoup(cached(u), "html.parser")
    return next(
        (
            a["href"]
            for a in s.select("a[href]")
            if a["href"].startswith("https://static.www.nfl.com/")
            and "/gamecenter/" in a["href"]
            and a["href"].endswith(".pdf")
        ),
        "",
    )


def get():
    t = listing()
    download(t.listing)
    t["url"] = t.listing.map(gamebook)
    print(t.url.ne("").sum(), len(t))
    download(t.url[t.url != ""])
    save("game_center", t)


def resolved():
    t = listing()
    t["listing"] = t.listing.str.replace("washington-at", "redskins-at").str.replace(
        "2015-reg-18", "2015-post-1"
    )
    download(t.listing)
    t["url"] = t.listing.map(gamebook)
    for u in t.url:
        if u and not cached(u):
            try:
                fetch(u)
            except (ValueError, OSError) as exc:
                print(str(exc)[:115])
    return t


if __name__ == "__main__":
    get()
