"""Discover ITF results by event city or national futures suffix, then require a final match."""

import re
from urllib.parse import urljoin

import pandas as pd
from bs4 import BeautifulSoup

from . import BASE, YEARS, cached, download
from .match import norm
from .series import DATABASE, links


def weeks():
    d = pd.read_csv(BASE.parent / "recovery/tour_weeks.csv.gz")
    d = d[d["rank"] >= 17].copy()
    d["slug"] = d.tournament.map(lambda n: re.sub(r"[^a-z0-9]+", "-", norm(n)))
    d["gender"] = d["rank"].map(lambda k: "women" if k < 19 else "men")
    return d


def search():
    d = weeks()
    for item in links("tennis"):
        if not item.startswith(("itf-women-", "itf-men-")) or "doubles" in item:
            continue
        gender = item.split("-")[1]
        city = re.sub(
            r"^(?:itf-)?(?:w\d+|m\d+)-", "", item.split("-", 2)[2].removeprefix("itf-")
        )
        city = re.split(r"-(?:women|men|singles|itf|[0-9]+)\b", city)[0]
        if len(city) < 3 or city in ["men", "women", "singles"]:
            continue
        allowed = d[
            (d.gender == gender)
            & d.slug.str.contains(r"(?:^|-)" + re.escape(city) + r"(?:-|$)")
        ]
        if len(allowed):
            yield gender, item, set(allowed.year), DATABASE + "/tennis/" + item


def csvs():
    for gender, item, years, u in search():
        if not cached(u):
            continue
        for a in BeautifulSoup(cached(u), "html.parser").select('a[href$=".csv"]'):
            v = urljoin(u, a["href"])
            if (
                v.startswith(u + "/")
                and re.fullmatch(r"20\d\d\.csv", v.split("/")[-1])
                and int(v[-8:-4]) in (years & set(YEARS))
            ):
                yield gender, item, int(v[-8:-4]), v


if __name__ == "__main__":
    todo = list(search())
    print("tour indexes", len(todo))
    download([v[-1] for v in todo])
    files = list(csvs())
    print("tour files", len(files))
    download([v[-1] for v in files])
