import json
import re
from calendar import month_abbr
from datetime import date

from bs4 import BeautifulSoup

from . import cached
from .build import baseball, build, row, rugby
from .roundthree import mlb, rsssf
from .roundtwo import results, union
from .second import rlp


def columns(blob, c, y):
    t = json.loads(blob)
    if isinstance(t, dict) and isinstance(t.get("date"), dict):
        games = [
            {k: v.get(i) for k, v in t.items() if isinstance(v, dict)}
            for i in t["date"]
        ]
        yield from rugby(json.dumps(games), c, y)


def classic(blob, sport, y):
    if sport != 51 or y != 2017:
        return
    t = json.loads(blob)
    for day in t["dates"]:
        day["games"] = [g for g in day["games"] if day["date"] == g.get("officialDate")]
    yield from baseball(json.dumps(t), sport, y)


def origin(blob, y, rank, name):
    for g in rlp(blob, y, rank, name, True):
        if g.get("phase") == "winner_first":
            yield g


def calendar_day(y, m, d):
    try:
        return date(y, list(month_abbr).index(m[:3]), int(d))
    except ValueError:
        return None


LEAGUES = {
    8: "Championship",
    9: "Brazil",
    10: "Eredivisie",
    11: "Liga MX",
    12: "Argentine Primera",
    13: "AFC Champions League",
    14: "CAF Champions League",
    15: "CONCACAF Champions League",
    17: "J1",
    18: "Scottish Premiership",
    19: "Sudamericana",
    20: "Turkish Super Lig",
}


def domestic(text, r, y):
    day = None
    for line in text.splitlines():
        line = line.strip()
        m = re.search(
            r"\[([A-Z][a-z]{2}) (\d{1,2})(?:, (?:[A-Za-z]+|(\d{4})))?\]", line
        )
        if m:
            mon, d, year = m.groups()
            year = int(
                year
                or y
                - (
                    r not in (9, 17)
                    and mon in ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
                )
            )
            day = calendar_day(year, mon, d)
            continue
        if not line:
            continue
        if line.startswith(
            (
                "[",
                "Round",
                "Final Table",
                "Table",
                "Playoff",
                "Quarter",
                "Semi",
                "Group",
                "NB:",
            )
        ):
            day = None
            continue
        if not day:
            continue
        line = re.split(r"\s+\[", line)[0].strip()
        match = re.fullmatch(
            r"([^\d\s].*?)\s+(\d{1,2})-(\d{1,2})\s+(.+?)(?:\s+(\d{1,3},\d{3}|\d{3,6}))?",
            line,
        )
        if not match:
            continue
        a, x, z, b, c = match.groups()
        if r == 12:
            b = re.split(r"\s{3,}", b)[0]
        if (
            not b
            or len(b) > 45
            or re.search(
                r"\d-\d|\baet\b|\bpen\b|awarded|abandon|w/o|annul|postp",
                line.lower().replace(match[2] + "-" + match[3], "", 1),
            )
        ):
            continue
        if any(len(t.split()) > 8 for t in (a, b)):
            continue
        yield row("Soccer", r, LEAGUES[r], day, a.strip(), b.strip(), x, z, crowd=c)


def cups(text, r, y, cross):
    dates = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        m = re.fullmatch(r"([A-Z][a-z]{2})\s+(\d+):\s+(.+)\s+(\d+)-(\d+)[a-z]?", line)
        if m and m[3].count("-") == 1:
            mon, d, teams, x, z = m.groups()
            day = calendar_day(
                y - int(cross and mon in ("Jul", "Aug", "Sep", "Oct", "Nov", "Dec")),
                mon,
                d,
            )
            a, b = teams.strip().split("-")
            if day:
                yield row("Soccer", r, LEAGUES[r], day, a.strip(), b.strip(), x, z)
            continue
        m = re.search(
            r"\(([A-Z][a-z]{2}) (\d+)(?: (?:and|&) (?:([A-Z][a-z]{2}) )?(\d+))?\)$",
            line,
        )
        if m:
            dates = [
                calendar_day(
                    y
                    - int(cross and mon in ("Jul", "Aug", "Sep", "Oct", "Nov", "Dec")),
                    mon,
                    d,
                )
                for mon, d in [(m[1], m[2]), (m[3] or m[1], m[4])]
                if d
            ]
            continue
        m = re.fullmatch(
            r"(.+?)\s+([A-Z][a-z]{2})\s{2,}(.+?)\s+([A-Z][a-z]{2})\s+(\d+)-(\d+)(?:\s+(\d+)-(\d+))?(?:\s+[^a-zA-Z]*[a-z]?)?",
            line,
        )
        if not m:
            dates = []
            continue
        if len(dates) != (2 if m[7] else 1):
            continue
        a, b = m[1] + " (" + m[2] + ")", m[3] + " (" + m[4] + ")"
        for i, day in enumerate(dates):
            if day:
                yield row(
                    "Soccer",
                    r,
                    LEAGUES[r],
                    day,
                    a if not i else b,
                    b if not i else a,
                    m[5 + i * 2],
                    m[6 + i * 2],
                    score_basis="published leg, first listed club first",
                )


def football(blob, r, y):
    soup = BeautifulSoup(blob, "html.parser")
    tables = soup.select("pre")
    if not tables:
        return
    pre = tables[0]
    if r in (13, 14, 15, 19):
        if r == 15:
            pre = next(
                (
                    t
                    for t in tables
                    if t.find_previous(["h2", "h3"])
                    and f"Champions League {y}" in t.find_previous(["h2", "h3"]).text
                ),
                None,
            )
            if not pre:
                return
        head = pre.find_previous(["h2", "h3"])
        if not head or not re.search(
            "Sudamericana|Champions'? League", head.text, re.IGNORECASE
        ):
            return
        cross = bool(re.search(str(y - 1) + r"/", head.text))
        if str(y) not in head.text and not cross:
            return
        text = pre.get_text()
        if r == 15:
            k = re.search(
                r"Round of 16|1/8 Finals|First Round.*?\n\(Feb", text, re.IGNORECASE
            )
            if not k:
                return
            text = text[k.start() :]
        yield from cups(text, r, y, cross)
        return
    if r == 8:
        if len(tables) < 3:
            return
        pre = tables[2]
        if (
            not re.search(r"46\s+\d+\s+\d+\s+\d+", pre.text)
            or "Championship" not in soup.get_text()
        ):
            return
    if r == 12:
        head = pre.find_previous(["h2", "h3"])
        if not head or str(y - 1) + "/" not in head.text:
            return
    yield from domestic(pre.get_text(), r, y)


if __name__ == "__main__":
    build(
        "third",
        [
            (
                columns,
                [
                    (c, y, u)
                    for (c, y), u in union().items()
                    if (cached(u) or b"").lstrip().startswith(b"{")
                ],
            ),
            (classic, [v for v in mlb() if v[:2] == (51, 2017)]),
            (origin, [v for v in results() if v[1] == 2]),
            (football, rsssf()),
        ],
    )
