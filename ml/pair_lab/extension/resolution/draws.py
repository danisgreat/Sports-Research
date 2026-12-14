"""Tournament results require dated match links, completed sets and consistent winners."""

import re
from datetime import date

from bs4 import BeautifulSoup

from ..completion.match import dump, row
from ..completion.scores import valid_sets
from . import cached

EVENTS = {
    "w100-cairo-1": (17, 2020),
    "w100-nicholasville-1": (17, 2020),
    "m25-los-angeles-1": (19, 2020),
    "m25-rancho-santa-fe-1": (19, 2020),
    "m25-villena-1": (19, 2021),
}


def matches(raw, slug, k, y, url):
    t = BeautifulSoup(raw, "html.parser")
    if not t.title.text.lower().startswith(slug.replace("-", " ") + f" {y}:"):
        raise ValueError(slug)
    for group in t.select("#zt-panel-results .vt-skupina"):
        stage = group["data-filtr"]
        if stage not in {"F", "SF", "QF", "R16", "R32"}:
            continue
        for a in group.select("a.vt-radek"):
            dt = date.fromisoformat(a["href"].split("/")[2])
            if dt.year != y:
                raise ValueError(dt)
            names = [
                n.select_one(".vt-jmeno span").text.strip()
                for n in a.select(".vt-vitez,.vt-porazeny")
            ]
            text = a.select_one(".vt-skore").text.replace("\u2060", "")
            if len(names) != 2 or not re.fullmatch(
                r"\d+–\d+(?:\(\d+\))?(?: \d+–\d+(?:\(\d+\))?){1,2}", text
            ):
                continue
            sets = [tuple(map(int, p)) for p in re.findall(r"(\d+)–(\d+)", text)]
            result = (2, len(sets) - 2)
            if not valid_sets(sets, result):
                continue
            yield row(
                "Tennis",
                k,
                slug,
                dt,
                *names,
                *result,
                source=url,
                reference="https://umpiry.com" + a["href"],
                score_basis="sets",
                periods=dump(sets),
                stage=stage,
                phase="main_draw",
                feed="umpiry",
                detail_a=text,
            )


def collect():
    for name, (k, y) in EVENTS.items():
        url = "https://umpiry.com/tournaments/itf-" + name
        yield from matches(cached(url), name, k, y, url)
