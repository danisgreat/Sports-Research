"""Match calendar links are indexed by tournament in the Enisei-STM archive."""

import re
from datetime import date
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from . import YEARS, cached, download
from .match import row, txt

INDEX = "https://www.enisei-stm.ru/competition/"


def url(i):
    return INDEX + "calendar.php?tournament=" + str(i)


EVENTS = [21, 22, 26, 31, 36, 42, 43, 46, 54, 59, 62]


def games():
    months = [
        "января",
        "февраля",
        "марта",
        "апреля",
        "мая",
        "июня",
        "июля",
        "августа",
        "сентября",
        "октября",
        "ноября",
        "декабря",
    ]
    for i in EVENTS:
        raw = cached(url(i))
        if not raw:
            continue
        s = BeautifulSoup(raw, "html.parser")
        if "чемпионат" not in txt(s.title).lower():
            continue
        for t in s.select(".other-games-list li"):
            teams = [txt(v) for v in t.select(".team")]
            ref = t.select_one(".count a[href]")
            stamp = txt(t.find_previous(class_="title-h"))
            d = re.match(r"(\d+) (\w+) (20\d\d)", stamp)
            m = re.fullmatch(r"(\d+):(\d+)", txt(ref))
            if (
                not d
                or not m
                or len(teams) != 2
                or d[2] not in months
                or int(d[3]) not in YEARS
            ):
                continue
            dt = date(int(d[3]), 1 + months.index(d[2]), int(d[1]))
            yield row(
                "Rugby union",
                20,
                "Russian Rugby Championship",
                dt,
                *teams,
                int(m[1]),
                int(m[2]),
                source=url(i),
                feed="enisei",
                phase="playoff" if i in [31, 42, 43] else "unclassified",
                reference=urljoin(INDEX, ref["href"]),
            )


if __name__ == "__main__":
    download([INDEX, *map(url, EVENTS)])
    import pandas as pd

    d = pd.DataFrame(games())
    print(d.groupby(d.date.str[:4]).size())
    print(d[["score_a", "score_b"]].max(), d.reference.duplicated().sum())
