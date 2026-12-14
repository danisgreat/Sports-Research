import re

from bs4 import BeautifulSoup

from .build import build, row
from .cups import ice
from .fourth import cells_of, read_date
from .sources import WIKI


def ice_cups(blob, r, y):
    for tr in BeautifulSoup(blob, "html.parser").select("tr"):
        cells = cells_of(tr)
        if len(cells) < 6:
            continue
        day = read_date(cells[0], y)
        if not day or day.year != y:
            continue
        if r == 20:
            if len(cells) != 8 or ":" not in cells[1]:
                continue
            if day.month >= 8:
                day = day.replace(year=y - 1)
            a, b = cells[2], cells[4]
            venue = None
            decision = cells[5]
        elif (
            len(cells) in (8, 9)
            and 3 <= day.month <= 7
            and cells[2] in ["", "OT", "SO", "2OT", "3OT", "4OT"]
        ):
            a, b = cells[1], cells[5]
            venue = cells[6]
            decision = cells[4] or cells[2]
        else:
            continue
        m = re.fullmatch(r"(\d+)\s*[\u2013-]\s*(\d+)", cells[3])
        if not m or m[1] == m[2]:
            continue
        link = next(
            (
                t["href"]
                for t in tr.select("a[href^='http']")
                if "Recap" in t.text or "Game" in t.text
            ),
            None,
        )
        yield row(
            "Ice hockey",
            r,
            {9: "AHL", 15: "ECHL", 17: "QMJHL", 18: "WHL", 19: "OHL", 20: "NWHL"}[r],
            day,
            a,
            b,
            m[1],
            m[2],
            phase="playoffs" if r != 20 else "season",
            venue=venue,
            decision=decision,
            reference=link,
        )


def euro_bowls(blob, r, n):
    for tr in BeautifulSoup(blob, "html.parser").select("tr"):
        v = cells_of(tr)
        if len(v) < 6:
            continue
        if r == 19:
            if not v[1].isdigit() or not 2015 <= int(v[1]) <= 2021:
                continue
            d = read_date(v[2], int(v[1]))
            if len(v) < 7:
                continue
            a, score, b, venue = v[3:7]
        else:
            stamp = re.fullmatch(r"([A-Z][a-z]+ \d+), (20\d\d)", v[1])
            if not stamp:
                continue
            d = read_date(stamp[1], int(stamp[2]))
            a, b, score, venue = v[2:6]
        if not d:
            continue
        m = re.fullmatch(r"(\d+)\s*[\u2013-]\s*(\d+)(?: \(.*OT.*\))?", score)
        if not m or int(m[1]) <= int(m[2]):
            continue
        a, b = [re.sub(r" \(\d+\)$", "", k) for k in [a, b]]
        yield row(
            "American football",
            r,
            n,
            d,
            a,
            b,
            m[1],
            m[2],
            venue=venue,
            phase="winner_first",
        )


if __name__ == "__main__":
    build(
        "playoffs",
        [
            (ice_cups, ice()),
            (
                euro_bowls,
                [
                    (r, n, WIKI + n)
                    for r, n in [
                        (7, "German_Bowl"),
                        (17, "Austrian_Bowl"),
                        (19, "BritBowl"),
                    ]
                ],
            ),
        ],
    )
