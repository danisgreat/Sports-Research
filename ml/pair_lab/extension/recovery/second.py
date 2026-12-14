import json
import re
from datetime import datetime

import pandas as pd
from bs4 import BeautifulSoup

from . import YEARS
from .build import baseball, build, row, rugby, triples
from .roundthree import mlb
from .roundtwo import results, rounds, union


def dayof(stamp, year, weekday=""):
    try:
        d = datetime.strptime(stamp, "%d %b %Y").date()  # noqa: DTZ007
    except ValueError:
        return None
    return (
        d
        if d.year == year and (not weekday or weekday[:3] == d.strftime("%a"))
        else None
    )


def rlp(blob, y, rank, name, include_origin=False):
    soup = BeautifulSoup(blob, "html.parser")
    month = phase = ""
    for tr in soup.select("tr"):
        if tr.select_one("th[colspan]"):
            phase = tr.get_text(" ", strip=True)
        link = tr.select_one('a[href^="/matches/"]')
        if not link:
            continue
        cells = [t.get_text(" ", strip=True) for t in tr.select("td")]
        if len(cells) == 12 and cells[5] == "-":
            cells.pop(5)
        if len(cells) < 10:
            continue
        stamp, time, a, x, b, z, refs, v, crowd, _ = cells[-10:]
        if re.fullmatch(r"[A-Za-z]{3}", stamp):
            d = dayof(time, y, stamp)
        else:
            if " " in stamp:
                month, stamp = stamp.split(" ", 1)
            d = dayof(
                f"{stamp} {month} {y}",
                y,
                time if re.match("Mon|Tue|Wed|Thu|Fri|Sat|Sun", time) else "",
            )
        if not d:
            continue
        if re.search(
            "Yorkshire Cup|World Club|1895 Cup|Friendly|Test Match|Qualifiers|Intercontinental|Magic Weekend Cup",
            phase,
            re.IGNORECASE,
        ):
            continue
        if "Challenge Cup" in phase and rank not in (6, 13):
            continue
        if " - " in phase and not any(
            t in phase
            for t in [
                "Challenge Cup",
                "Super League",
                "Championship",
                "League One",
                "League 1",
                "World Cup",
            ]
        ):
            continue
        yield row(
            "Rugby league",
            rank,
            re.sub(r" \d{4}$", "", name),
            d,
            a,
            b,
            x,
            z,
            officials=refs,
            venue=v,
            crowd=crowd,
            phase=phase,
            event=link["href"],
        )
    if rank != 2 or not include_origin:
        return
    for a in soup.select('a.rlplnk[href^="/matches/"]'):
        t = a.find_parent("div").get_text(" ", strip=True)
        m = re.search(
            r"([A-Z]{3}) (\d+) \(.*?defeated ([A-Z]{3}) (\d+).*? at (.*?) \. Date: (\w{3}), (\d+)\w\w (\w{3})",
            t,
        )
        if m:
            d = dayof(f"{m[7]} {m[8]} {y}", y, m[6])
            refs = re.search(r"Referees?: (.*?) \.", t)
            if d:
                yield row(
                    "Rugby league",
                    2,
                    "State of Origin",
                    d,
                    m[1],
                    m[3],
                    m[2],
                    m[4],
                    venue=m[5],
                    officials=refs[1] if refs else "",
                    phase="winner_first",
                    event=a["href"],
                )


def state(blob, y, rank, c):
    obj = json.loads(blob)
    if str(obj.get("selectedSeasonId")) != str(y) or str(
        obj.get("selectedCompetitionId")
    ) != str(c):
        return
    for g in obj.get("fixtures", []):
        if g.get("matchState") != "FullTime":
            continue
        a, b = g["homeTeam"], g["awayTeam"]
        clock = g["clock"]["kickOffTimeLong"]
        day = pd.Timestamp(clock).tz_convert(
            "Australia/Brisbane" if rank in (8, 15) else "Australia/Sydney"
        )
        if day.year != y:
            continue
        yield row(
            "Rugby league",
            rank,
            "state " + str(c),
            day,
            a["nickName"],
            b["nickName"],
            a["score"],
            b["score"],
            event=g["matchCentreUrl"],
            venue=g.get("venue"),
            phase=g.get("roundTitle"),
            start=clock,
        )


def wafl(blob, y):
    pair = None
    for tr in BeautifulSoup(blob, "html.parser").select("tr"):
        cells = [t.get_text(" ", strip=True) for t in tr.select("td")]
        if len(cells) != 7:
            continue
        club, *quarters, pts, note = cells
        m = re.search(
            r"(\w{3}) (\d+-\w{3}-\d{4}).*?Att:\s*([\d,]*)\s*Venue:\s*(.+)", note
        )
        if m:
            pair = None
        if not re.fullmatch(r"\d+\.\d+", quarters[-1]) or not pts.isdigit():
            continue
        goals, behinds = map(int, quarters[-1].split("."))
        if 6 * goals + behinds != int(pts):
            pair = None
            continue
        if m:
            day = dayof(m[2].replace("-", " "), y, m[1])
            if day:
                pair = day, club, pts, quarters, m[3], m[4]
        elif pair:
            d, a, x, q, c, v = pair
            pair = None
            diff = re.search(r"by (\d+) point", note)
            if diff and int(diff[1]) != abs(int(x) - int(pts)):
                continue
            yield row(
                "Australian rules",
                5,
                "WAFL",
                d,
                a,
                club,
                x,
                pts,
                venue=v,
                crowd=c,
                detail=json.dumps([q, quarters]),
            )


if __name__ == "__main__":
    build(
        "second",
        [
            (rugby, triples(union())),
            (baseball, mlb()),
            (rlp, results()),
            (state, rounds()),
            (
                wafl,
                [
                    (
                        y,
                        f"https://waflfootyfacts.net/season/games/results.php?Season={y}",
                    )
                    for y in YEARS
                ],
            ),
        ],
    )
