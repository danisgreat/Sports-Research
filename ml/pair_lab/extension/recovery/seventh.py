import json
import re

import pandas as pd
from bs4 import BeautifulSoup

from . import cached, save
from .again import baseball, singles
from .build import build, row
from .cycle import extra, more
from .fourth import cells_of, gridiron, read_date


def finals(blob, y, r, extended=False):
    s = BeautifulSoup(blob, "html.parser")
    for table in s.select("table.wikitable"):
        day = None
        for tr in table.select("tr"):
            v = cells_of(tr)
            if len(v) < 4:
                continue
            if r == 3:
                if not v[0].isdigit():
                    continue
                day = read_date(v[1], y)
                text = v[2].replace("\u2013", "-")
                if extended:
                    text = re.sub(r"\s*,\s*", ", ", re.sub(r" \(\d+\)$", "", text))
                m = re.fullmatch(r"(.+?) - (\d+), (.+?) - (\d+)", text) or re.fullmatch(
                    r"(.+?) (\d+) - (.+?) (\d+)(?: \(\d+\))?", text
                )
                if m:
                    a, x, b, z = m.groups()
                else:
                    m = re.fullmatch(r"(.+?) (\d+) - (\d+) (.+)", text)
                    if not m:
                        continue
                    a, x, z, b = m.groups()
                venue = v[3]
            elif r == 12:
                if read_date(v[0], y):
                    day = read_date(v[0], y)
                    v = v[1:]
                if not day or not re.match(r"^\d+:\d+", v[0]):
                    continue
                m = re.fullmatch(r"(\d+)\s*[\u2013-]\s*(\d+)(?: \[.*\])?", v[2])
                if not m:
                    continue
                a, b, x, z = v[1], v[3], *m.groups()
                venue = v[4] if len(v) > 4 else ""
            else:
                continue
            if day and day.year == y:
                yield row(
                    "Baseball",
                    r,
                    "Korean Series" if r == 3 else "Caribbean Series",
                    day,
                    a,
                    b,
                    x,
                    z,
                    venue=venue,
                    phase="finals" if r == 3 else "tournament",
                )


def section(blob, r, y):
    soup = BeautifulSoup(blob, "html.parser")
    for table in soup.select("table"):
        h = table.find_previous("h2")
        if h and h.get_text(strip=True) == str(y) and "Opponent" in table.text:
            yield from gridiron(str(table).encode(), r, y, "Ferris State Bulldogs")


def awards():
    rows = []
    for y, r, g, url in singles():
        b = cached(url)
        if not b:
            continue
        soup = BeautifulSoup(b, "html.parser")
        t = soup.select_one("table.infobox")
        if (
            not t
            or not soup.title
            or str(y) not in soup.title.text
            or "doubles" not in soup.title.text.lower()
        ):
            continue
        data = {v[0]: v[1] for tr in t.select("tr") if len(v := cells_of(tr)) == 2}
        if {"Champions", "Runners-up", "Score"} <= set(data):
            rows.append(
                {
                    "sport": "Tennis",
                    "rank": 16,
                    "year": y,
                    "slam_rank": r,
                    "division": g,
                    "champions": data["Champions"],
                    "runners_up": data["Runners-up"],
                    "score": data["Score"],
                    "source": url,
                }
            )
    save("doubles_finals", pd.DataFrame(rows), True)
    print("doubles finals", len(rows), flush=True)


def staff():
    rows = []
    for r, y, url in more():
        b = cached(url)
        if not b:
            continue
        s = BeautifulSoup(b, "html.parser")
        for table in s.select("table.wikitable"):
            trs = table.select("tr")
            if not trs:
                continue
            header = [x.lower().strip() for x in cells_of(trs[0])]
            if not header or header[0] not in ("team", "club"):
                continue
            if not any(
                re.search(r"coach|manager|outgoing|arena|stadium|venue", x)
                for x in header
            ):
                continue
            for tr in trs[1:]:
                values = cells_of(tr)
                if (
                    len(values) != len(header)
                    or len(header) != len(set(header))
                    or not values[0]
                ):
                    continue
                values = [re.sub(r"\s*\[ \d+ \]", "", v).strip() for v in values]
                record = dict(zip(header, values, strict=True))
                rows.append(
                    {
                        "sport": "Basketball",
                        "rank": r,
                        "season_start": y,
                        "club": values[0],
                        "appointment": record.get("date of appointment"),
                        "vacancy": record.get("date of vacancy"),
                        "facts": json.dumps(record, ensure_ascii=False),
                        "source": url,
                    }
                )
    t = pd.DataFrame(rows).drop_duplicates()
    save("club_evidence", t, True)
    print("team evidence", len(t), flush=True)
    save(
        "club_counts",
        t.groupby(["rank", "season_start"])
        .agg(
            evidence=("club", "size"),
            appointment_fields=("appointment", "count"),
            vacancy_fields=("vacancy", "count"),
        )
        .reset_index(),
    )


if __name__ == "__main__":
    build(
        "seventh",
        [
            (finals, [v for v in baseball() if v[1] in (3, 12)]),
            (section, [v for v in extra() if "Ferris" in v[-1]]),
        ],
    )
    awards()
    staff()
