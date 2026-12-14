"""Extract dated finals separately from tournament weeks."""

import json
import re

import pandas as pd
from bs4 import BeautifulSoup

from . import cached, save
from .build import build, row
from .circuit import calendars
from .fourth import cells_of, read_date
from .third import calendar_day
from .tour import bowl, tour


def championship(blob, r, y):
    s = BeautifulSoup(blob, "html.parser")
    box = s.select_one("table.infobox")
    if not box or not s.title or str(y) not in s.title.text:
        return
    allrows = [cells_of(tr) for tr in box.select("tr")]
    meta = {a[0]: a[1] for a in allrows if len(a) == 2}
    stamp = meta.get("Date", "")
    m = re.search(r"([A-Z][a-z]+) (\d+), (\d{4})", stamp)
    if not m:
        return
    date = calendar_day(int(m[3]), m[1], m[2])
    if not date:
        return
    coaches = next(
        (
            v
            for v in allrows
            if len(v) == 2 and all(k.startswith("Head coach:") for k in v)
        ),
        [],
    )
    for i, cells in enumerate(allrows):
        if cells[1:] != ["1", "2", "3", "4", "Total"]:
            continue
        a, b = allrows[i + 1 : i + 3]
        if not all(
            len(v) == 6
            and all(c.isdigit() for c in v[1:])
            and sum(map(int, v[1:5])) == int(v[-1])
            for v in [a, b]
        ):
            continue
        yield row(
            "American football",
            r,
            {11: "NCAA II", 12: "NCAA III", 13: "NAIA", 14: "NJCAA"}[r],
            date,
            a[0],
            b[0],
            a[-1],
            b[-1],
            detail=json.dumps([a[1:5], b[1:5]]),
            coaches=json.dumps(coaches),
            officials=meta.get("Referee"),
            venue=meta.get("Stadium"),
            phase="championship",
        )


def laver(blob, r, y):
    for table in BeautifulSoup(blob, "html.parser").select("table"):
        day = kind = None
        trs = table.select("tr")
        if not trs or cells_of(trs[0])[:5] != [
            "Day",
            "Date",
            "Match type",
            "Team Europe",
            "Team World",
        ]:
            continue
        for tr in trs[1:]:
            v = cells_of(tr)
            if len(v) == 7:
                m = re.fullmatch(r"(\d+) (Sep.*)", v[1])
                day = calendar_day(y, m[2], m[1]) if m else None
            if len(v) in (5, 7):
                kind = v[-5]
            if len(v) not in (4, 5, 7) or not day or kind not in ("Singles", "Doubles"):
                continue
            a, b, score, _ = v[-4:]
            pairs = re.findall(r"(\d+)[\u2013-](\d+)", re.sub(r"\(.*?\)", "", score))
            x = sum(int(i) > int(j) for i, j in pairs)
            z = sum(int(i) < int(j) for i, j in pairs)
            if max(x, z) != 2 or min(x, z) > 1:
                continue
            yield row(
                "Tennis",
                13,
                "Laver Cup",
                day,
                a,
                b,
                x,
                z,
                score_basis="sets",
                detail=score,
                phase=kind,
            )


def weeks():
    sources = [(y, "WTA", u) for r, y, u in tour() if r == 15] + list(calendars())
    rows = []
    for y, g, u in sources:
        blob = cached(u)
        if not blob:
            continue
        for table in BeautifulSoup(blob, "html.parser").select("table.wikitable"):
            trs = table.select("tr")
            if not trs or "Week of" not in cells_of(trs[0]):
                continue
            day = None
            for tr in trs[1:]:
                v = cells_of(tr)
                if len(v) == 6:
                    day = read_date(v[0], y)
                    if day and day.month == 12 and "January" in u:
                        day = day.replace(year=y - 1)
                if not day or len(v) not in (5, 6):
                    continue
                name, winner, other = v[-5:-2]
                level = re.search(r"\b[WM](100|60|25|15)\b", name) or re.search(
                    r"\$(100|60|25|15),000", name
                )
                rank = (
                    15
                    if g == "WTA"
                    else {
                        ("Women", "100"): 17,
                        ("Women", "60"): 18,
                        ("Men", "25"): 19,
                        ("Men", "15"): 20,
                    }.get((g, level[1]))
                    if level
                    else None
                )
                m = re.fullmatch(r"(.+?) (\d[\u2013-]\d.*)", winner)
                if not rank or not m or not other or not 2015 <= day.year <= 2021:
                    continue
                rows.append(
                    {
                        "sport": "Tennis",
                        "rank": rank,
                        "year": day.year,
                        "week_of": str(day),
                        "tournament": name,
                        "champion": m[1],
                        "finalist": other,
                        "score": m[2],
                        "source": u,
                    }
                )
    x = pd.DataFrame(rows).drop_duplicates(["rank", "week_of", "champion", "finalist"])
    print(x.groupby("rank").size())
    save("tour_weeks", x, True)
    save(
        "weekly_counts",
        x.groupby(["rank", "year"]).size().rename("finals").reset_index(),
    )


if __name__ == "__main__":
    build(
        "finals",
        [
            (championship, [v for v in bowl() if v[0] in [11, 12, 13, 14]]),
            (laver, [v for v in tour() if v[0] == 13]),
        ],
    )
    weeks()
