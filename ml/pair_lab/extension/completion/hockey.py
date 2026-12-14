import calendar
import re
from datetime import date

from bs4 import BeautifulSoup

from . import WIKI, cached, download
from .match import cells, cleanup, row, txt
from .sources import split


def selected():
    yield 2016, WIKI + split(2016) + "_Boston_Pride_season"
    for y in range(2018, 2022):
        yield y, WIKI + split(y) + "_NWHL_season"


def parse(raw, y, url):
    s = BeautifulSoup(raw, "html.parser")
    stamp = None
    left = 0
    for tr in s.select("tr"):
        c = cells(tr)
        if y == 2016:
            if len(c) != 9 or not c[0].isdecimal():
                continue
            day = c[1]
            a, res, b = c[3:6]
            venue = c[6]
        else:
            if not txt(tr.find_parent("table")).startswith("Regular season schedule"):
                continue
            expected = 7 if y < 2020 else 6
            if len(c) == expected and re.fullmatch(r"[A-Za-z]+ \d{1,2}", c[0]):
                stamp = c.pop(0)
                left = int(tr.find(["td", "th"]).get("rowspan", 1))
            if len(c) != expected - 1 or left <= 0:
                continue
            day = stamp
            left -= 1
            a, res, b = c[:3]
            venue = ""
        m = re.fullmatch(r"(\w{3})\w* (\d{1,2})", day)
        score = re.fullmatch(r"(\d+)\s*[-–]\s*(\d+)", cleanup(res))
        if (
            not m
            or not score
            or score[1] == score[2]
            or m[1] not in calendar.month_abbr
        ):
            continue
        month = list(calendar.month_abbr).index(m[1])
        dt = date(y + int(month < 7), month, int(m[2]))
        if dt.year > 2021:
            continue
        yield row(
            "Ice hockey",
            20,
            "NWHL / PHF",
            dt,
            a,
            b,
            int(score[1]),
            int(score[2]),
            phase="seeded" if "#" in a + b else "regular",
            venue=venue,
            source=url,
            feed="womens_hockey",
        )


def fixtures():
    for y, u in selected():
        if cached(u):
            yield from parse(cached(u), y, u)


if __name__ == "__main__":
    download([u for _, u in selected()])
