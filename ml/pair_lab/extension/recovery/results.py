import json
import re

import pandas as pd
from bs4 import BeautifulSoup

from . import cached, save
from .build import build, row
from .fifth import tennis
from .fourth import cells_of, read_date
from .more import chart
from .reserve import hopman
from .sources import WIKI
from .third import calendar_day


def women(blob):
    for unit in BeautifulSoup(blob, "html.parser").select("div.vevent"):
        trs = unit.select("tr")
        if len(trs) < 3:
            continue
        cells = cells_of(trs[1])
        if len(cells) != 3:
            continue
        m = re.match(r"(\d+)\s*[\u2013-]\s*(\d+)", cells[1])
        day = read_date(trs[0].get_text(" ", strip=True), 2015)
        if not day or not m:
            continue
        text = trs[-1].get_text(" ", strip=True).split("Referee:")
        yield row(
            "Rugby union",
            15,
            "Women's Six Nations",
            day,
            cells[0],
            cells[2],
            m[1],
            m[2],
            venue=text[0],
            officials=text[1].split("[")[0].strip() if len(text) > 1 else "",
        )


def international(blob):
    for tr in BeautifulSoup(blob, "html.parser").select("tr"):
        cells = cells_of(tr)
        if len(cells) != 6:
            continue
        m = re.search(r"(\d+) August", cells[0])
        if not m:
            continue
        gender = tr.find_previous("h2")
        if not gender or "tournament" not in gender.text.lower():
            continue
        teams = [
            re.fullmatch(r"(.+?) (\d+)\.(\d+) \((\d+)\)", v)
            for v in (cells[1], cells[3])
        ]
        if not all(t and int(t[2]) * 6 + int(t[3]) == int(t[4]) for t in teams):
            continue
        a, b = teams
        yield row(
            "Australian rules",
            10,
            gender.get_text(" ", strip=True),
            calendar_day(2017, "Aug", m[1]),
            a[1],
            b[1],
            a[4],
            b[4],
            venue=cells[4],
            detail=json.dumps([cells[1], cells[3]]),
        )


def cups(blob, r):
    for tr in BeautifulSoup(blob, "html.parser").select("table.wikitable tr"):
        v = cells_of(tr)
        if len(v) < 7:
            continue
        if r == 18:
            stamp = re.fullmatch(r"([A-Za-z]+) (\d+), (\d{4})", v[2])
            if not stamp:
                continue
            day = calendar_day(int(stamp[3]), stamp[1], stamp[2])
            venue, a, score, b = v[3:7]
        else:
            day = read_date(v[1], 0)
            a, score, b, _, venue = v[2:7]
        m = re.match(r"(\d+)\s*[\u2013-]\s*(\d+)", score)
        if not m or not day or int(m[1]) <= int(m[2]):
            continue
        yield row(
            "American football",
            r,
            "Casque de Diamant" if r == 18 else "Tazon Mexico",
            day,
            a,
            b,
            m[1],
            m[2],
            phase="winner_first",
            venue=venue,
        )


def team_tennis(blob, y):
    for table in BeautifulSoup(blob, "html.parser").select("table"):
        tr = table.select_one("tr")
        if not tr:
            continue
        v = cells_of(tr)
        if len(v) != 3 or "Perth Arena" not in v[1]:
            continue
        d = read_date(v[1], y)
        a, b = [re.fullmatch(r"(.+?) ([0-3])", v[i]) for i in (0, 2)]
        if not d or not a or not b or int(a[2]) + int(b[2]) != 3:
            continue
        yield row(
            "Tennis",
            11,
            "Hopman Cup",
            d,
            a[1],
            b[1],
            a[2],
            b[2],
            venue="Perth Arena",
            substitute=True,
            score_basis="rubbers",
        )


def rio(blob):
    yield from tennis(blob, "m", "2010s", rio=True)


def year_results():
    rows = []
    for sport, rank, stem in [
        ("Rugby league", 10, "Elite_One_Championship"),
        ("Rugby league", 19, "Elite_Two_Championship"),
        ("Rugby union", 16, "Premier_15s"),
        ("Rugby union", 19, "Top10_(rugby_union)"),
        ("American football", 16, "Italian_Bowl"),
        ("American football", 8, "Japan_X_Bowl"),
        ("Baseball", 6, "Taiwan_Series"),
        ("Ice hockey", 9, "List_of_Calder_Cup_champions"),
        ("Ice hockey", 15, "Kelly_Cup"),
        ("Ice hockey", 20, "Isobel_Cup"),
    ]:
        url = WIKI + stem
        if not cached(url):
            continue
        for tr in BeautifulSoup(cached(url), "html.parser").select(
            "table.wikitable tr"
        ):
            v = cells_of(tr)
            if len(v) < 4:
                continue
            k = 1 if stem == "Italian_Bowl" else 0
            y = re.fullmatch(r"(20\d\d)(?:[\u2013-](\d\d))?", v[k])
            if not y:
                continue
            year = int(y[1]) + int(bool(y[2]))
            if not 2015 <= year <= 2021:
                continue
            if stem == "Japan_X_Bowl" and len(v) >= 6:
                a, score, b = v[3:6]
            elif stem == "Italian_Bowl" and len(v) >= 5:
                a, b, score = v[2:5]
            elif stem == "Isobel_Cup" and len(v) >= 5:
                a, score, b = v[1], v[3], v[4]
            else:
                a, score, b = v[1:4]
            if not re.match(r"\d+\s*[\u2013-]\s*\d+", score):
                continue
            rows.append(
                {
                    "sport": sport,
                    "rank": rank,
                    "year": year,
                    "edition": v[k],
                    "first": a,
                    "second": b,
                    "score_as_printed": score,
                    "source": url,
                }
            )
    df = pd.DataFrame(rows)
    print(df.groupby(["sport", "rank"]).size())
    save("edition_results", df, True)


if __name__ == "__main__":
    build(
        "extras",
        [
            (women, [(WIKI + "2015_Women%27s_Six_Nations_Championship",)]),
            (international, [(WIKI + "2017_Australian_Football_International_Cup",)]),
            (
                cups,
                [
                    (18, WIKI + "Casque_de_Diamant"),
                    (9, WIKI + "Taz%C3%B3n_M%C3%A9xico"),
                ],
            ),
            (team_tennis, hopman()),
            (rio, [(chart("m", "points-2010s"),)]),
        ],
    )
    year_results()
