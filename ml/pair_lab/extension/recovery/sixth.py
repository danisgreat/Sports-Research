import re
from urllib.parse import unquote

from bs4 import BeautifulSoup

from .again import pro
from .alternate import teams, wikipedia
from .build import build, row
from .cycle import extra, leads, more
from .extra import cricket
from .fourth import cells_of, cricket_cards, gridiron, read_date
from .nbl import fixtures
from .roundthree import rsssf
from .second import rlp
from .third import football


def nbl(blob, r, y, label):
    s = BeautifulSoup(blob, "html.parser")
    for table in s.select("table"):
        tr = table.select_one("tr")
        if not tr:
            continue
        cells = cells_of(tr)
        if len(cells) != 5:
            continue
        stamp, a, score, b, v = cells
        d = read_date(stamp, y)
        if not d or d.year not in (y, y + 1):
            continue
        m = re.fullmatch(r"(\d+)\s*[\u2013-]\s*(\d+)(?:\s*\(.*OT.*\))?", score)
        if not m or min(map(int, m.groups())) < 25:
            continue
        text = table.get_text(" ", strip=True)
        refs = re.search(r"Referees?\s*:\s*(.+)$", text)
        crowd = re.search(r"Attendance:\s*([\d,]+)", text)
        q = re.search(
            r"Scoring by quarter:\s*((?:\d+\s*[\u2013-]\s*\d+,?\s*){4})", text
        )
        phase = label
        if not phase:
            h = table.find_previous("h2")
            phase = h.get_text(" ", strip=True) if h else "unknown"
        links = {
            a.text.strip().lower(): a["href"]
            for a in table.select("a[href^='http']")
            if a.text.strip().lower() in ["report", "boxscore"]
        }
        yield row(
            "Basketball",
            6,
            "NBL Australia",
            d,
            a,
            b,
            m[1],
            m[2],
            venue=v,
            phase=phase,
            crowd=crowd[1] if crowd else "",
            detail=q[1] if q else "",
            officials=refs[1] if refs else "",
            reference=links.get("boxscore"),
            report_link=links.get("report"),
        )


def test_rugby(blob, sport, r, y):
    for unit in BeautifulSoup(blob, "html.parser").select("div.vevent"):
        text = unit.get_text(" ", strip=True)
        date = read_date(text[:36], y)
        if not date or date.year != y:
            continue
        for tr in unit.select("tr"):
            cells = cells_of(tr)
            if len(cells) != 3:
                continue
            m = re.fullmatch(r"(\d+)\s*[\u2013-]\s*(\d+)", cells[1])
            if not m:
                continue
            a, b = [
                re.sub(r"\s*\(.*?BP.*?\)", "", s).strip() for s in [cells[0], cells[2]]
            ]
            ref = re.search(r"Referee:\s*(.*)$", text)
            crowd = re.search(r"Attendance:\s*([\d,]+)", text)
            yield row(
                sport,
                r,
                "Lions tour" if r == 18 else "Rugby Europe Championship",
                date,
                a,
                b,
                m[1],
                m[2],
                officials=ref[1] if ref else "",
                crowd=crowd[1] if crowd else "",
            )
            break


def early(blob, r, y):
    yield from cricket_cards(blob, r, y, True)


def soccer(blob, r, y):
    soup = BeautifulSoup(blob, "html.parser")
    for p in soup.select("pre"):
        text = p.get_text()
        # Scorer annotations must not clear the current match date.
        text = re.sub(r"(?m)^[ \t]+\[(?![A-Z][a-z]{2} \d{1,2}\])[^\n]*", "", text)
        text = re.sub(r"(?m)(\S)\s{4,}0[ \t]*\r?$", r"\1", text)
        p.string = text
    yield from football(str(soup).encode("utf8"), r, y)


def clubs(blob, r, y, name):
    yield from gridiron(blob, r, y, name)


def stamps(blob, r, y):
    for tr in BeautifulSoup(blob, "html.parser").select("tr"):
        cells = cells_of(tr)
        if len(cells) < 8:
            continue
        day = read_date(cells[1], y)
        m = re.fullmatch(
            r"([WLT])\s*(\d+)\s*[\u2013-]\s*(\d+)(?:\s+\(.*?\))?", cells[4]
        )
        if not m or not day or day.year != y:
            continue
        if m[1] != (
            "W" if int(m[2]) > int(m[3]) else "L" if int(m[2]) < int(m[3]) else "T"
        ):
            continue
        a = re.sub(r"^(?:at|vs\.?)\s+", "", cells[3])
        yield row(
            "American football",
            3,
            "CFL",
            day,
            "Calgary Stampeders",
            a,
            m[2],
            m[3],
            venue=cells[7],
            phase="club schedule",
        )


def nbl_links():
    for r, y, u in more():
        if r == 6 and y < 2018:
            yield r, y, "", u
    for r, y, u in fixtures():
        yield (
            r,
            y,
            "pre-season" if "pre-" in u else "finals" if "Finals" in u else "regular",
            u,
        )


def tests():
    yield from (v for v in teams() if v[0] == "Rugby union" and v[1] in (17, 18))
    yield "Rugby union", 18, 2021, next(u for u in leads() if "Lions_tour" in u)


def older():
    for r, y, u in cricket():
        if r == 11 and y <= 2016 or r == 14 and 2017 <= y <= 2019:
            yield r, y, u
    for u in leads():
        if "Matador" in u:
            yield 14, int(u.split("/")[-1][:4]), u


if __name__ == "__main__":
    build(
        "sixth",
        [
            (soccer, [v for v in rsssf() if v[0] in (11, 17)]),
            (test_rugby, tests()),
            (nbl, nbl_links()),
            (early, older()),
            (stamps, [v for v in wikipedia() if v[0] == 3 and v[1] < 2018]),
            (rlp, pro()),
            (
                clubs,
                [
                    (r, y, unquote(u.split("/")[-1][5:-14]).replace("_", " "), u)
                    for r, y, u in extra()
                ],
            ),
        ],
    )
