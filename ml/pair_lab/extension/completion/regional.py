import re
from datetime import date
from time import strptime

from bs4 import BeautifulSoup

from .match import cells, cleanup, parse_date, row, txt


def taiwan(s, y):
    for tr in s.select("tr"):
        c = cells(tr)
        if not c or "比賽結果" not in c[0]:
            continue
        for v in c[1:]:
            m = re.fullmatch(
                r"(\d{1,2})/(\d{1,2}) (\S+) (\S+) (\d+) *[:：] *(\d+) (\S+)", v
            )
            if m and m[5] != m[6]:
                yield row(
                    "Baseball",
                    6,
                    "CPBL Taiwan Series",
                    date(y, int(m[1]), int(m[2])),
                    m[4],
                    m[7],
                    int(m[5]),
                    int(m[6]),
                    venue=m[3],
                    phase="playoff",
                )


def parse_region(raw, sp, k, y):
    s = BeautifulSoup(raw, "html.parser")
    if sp == "Baseball":
        yield from taiwan(s, y)
        return
    for tr in s.select("tr"):
        c = cells(tr)
        if len(c) != 5:
            continue
        stage = "unknown"
        if sp == "Rugby league":
            if (
                txt(tr.find_previous(["h2", "h3"]))
                not in {"National Competition", "NZRL Premiership"}
                or txt(tr.find_previous(["h2", "h3", "h4"])) == "National Championship"
            ):
                continue
            a, res, b, stamp, venue = c
            dt = parse_date(stamp, y)
            league = "NZ National Competition"
        elif sp == "American football" and k == 17:
            stamp, _time, a, res, b = c
            dt = parse_date(stamp, y)
            venue = ""
            league = "Austrian Football League"
        else:
            stamp, a, res, b, venue = c
            if k == 20:
                m = re.search(r"\b(\d{1,2}) ([а-я]+) (20\d\d)", stamp)
                ms = [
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
                if not m or m[2] not in ms:
                    continue
                dt = date(int(m[3]), 1 + ms.index(m[2]), int(m[1]))
                league = "Russian Rugby Championship"
            else:
                dt = parse_date(stamp)
                league = (
                    "Italian Football League"
                    if sp == "American football"
                    else "Italian Top10"
                )
                if re.search("semifinale|finale", stamp, re.IGNORECASE):
                    stage = "playoff"
        m = re.match(r"^(\d+) *[:–-] *(\d+)\b", res)
        if not dt or dt.year not in (y, y + 1) or not m:
            continue
        parts = re.split("Arbitro:|Судья:", venue)
        yield row(
            sp,
            k,
            league,
            dt,
            cleanup(a),
            cleanup(b),
            int(m[1]),
            int(m[2]),
            venue=cleanup(parts[0].split("Зрителей:")[0]),
            officials=parts[-1] if len(parts) > 1 else None,
            phase=stage,
        )


def spring(raw, sp, k, y):
    s = BeautifulSoup(raw, "html.parser")
    for table in s.select("table"):
        if not re.search(r"Team 1 Score Team 2 Score", txt(table)):
            continue
        day = None
        left = 0
        for tr in table.select("tr"):
            c = cells(tr)
            if len(c) < 5:
                continue
            for td in tr.find_all("td", recursive=False):
                m = re.match(
                    r"^(April|May|June|July|October|November|December) (\d{1,2})\b",
                    txt(td),
                )
                if m:
                    day = date(*strptime(f"{m[0]} {y}", "%B %d %Y")[:3])
                    left = int(td.get("rowspan", 1))
                    break
            if not left:
                continue
            left -= 1
            i = next(
                (j for j, t in enumerate(c) if re.match(r"^\d+:\d+ [AP]M", t)), None
            )
            if i is None or i + 4 >= len(c):
                continue
            a, x, b, z = c[i + 1 : i + 5]
            if x.isdigit() and z.isdigit():
                yield row(sp, k, "The Spring League", day, a, b, int(x), int(z))
