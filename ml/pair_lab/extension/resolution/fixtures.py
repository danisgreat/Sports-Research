"""Extract results and reject cancellations, forfeits and score discrepancies."""

import re
from datetime import date
from time import strptime

from bs4 import BeautifulSoup

from ..completion.match import row
from . import WIKI, YEARS, cached


def sydney_url(y):
    return f"https://www.elitetograssroots.net/nsw/{y}.htm"


def points(s):
    g, b, total = map(int, s.split("-"))
    if 6 * g + b != total:
        raise ValueError(s)
    return total


def sydney(raw, y, issues):
    t = BeautifulSoup(raw, "html.parser")
    stage = ""
    for p in t.select("p"):
        v = " ".join(p.get_text(" ", strip=True).split())
        if re.fullmatch(r"Round \d+.*|.{0,30}Final", v, re.IGNORECASE):
            stage = v
        if not re.match(r"^\d+/", v) or "BYE" in v:
            continue
        m = re.fullmatch(
            r"(\d+/\d+/\d+) \(\w+\) (.+?) (\d+-\d+-\d+) (.+?) (\d+-\d+-\d+) Venue: (.+)",
            v,
        )
        if not m:
            issues.append((y, v))
            continue
        dt, a, left, b, right, venue = m.groups()
        day = date(*strptime(dt, "%d/%m/%Y")[:3])
        try:
            x, z = points(left), points(right)
            if day.year != y or not stage:
                raise ValueError()
        except ValueError:
            issues.append((y, v))
            continue
        abandoned = day.isoformat() == "2017-08-12" and (a, b) == (
            "Sydney University",
            "Pennant Hills",
        )
        if abandoned and (
            "was abandoned" not in " ".join(t.text.split()) or (x, z) != (6, 23)
        ):
            raise ValueError("Recheck 2017 ladder ruling")
        yield row(
            "Australian rules",
            16,
            "Sydney AFL Premier Division",
            day,
            a,
            b,
            x,
            z,
            venue=venue,
            stage=stage,
            phase="playoff" if "final" in stage.lower() else "regular",
            detail_a=left,
            detail_b=right,
            source=sydney_url(y),
            feed="elite_to_grassroots",
            score_basis="abandoned_draw" if abandoned else "final",
        )


def grid_sources():
    for y in range(2017, 2021):
        yield (
            y,
            15,
            WIKI
            + str(y)
            + "_The_Spring_League_"
            + ("Fall_" if y == 2020 else "")
            + "season",
        )
    yield 2020, 9, WIKI + "2020_LFA_season"
    yield 2020, 11, WIKI + "2020_West_Texas_A%26M_Buffaloes_football_team"


def grid(raw, y, rank, url):
    t = BeautifulSoup(raw, "html.parser")
    for s in t.select("sup"):
        s.decompose()
    for table in t.select("table"):
        head = " ".join(table.stripped_strings).lower()
        if not (
            ("score" in head and "date" in head)
            or (rank == 11 and "result" in head and "opponent" in head)
        ):
            continue
        day = None
        for tr in table.select("tr"):
            vs = [" ".join(c.stripped_strings) for c in tr.select("td,th")]
            phase = "regular"
            venue = ""
            if rank == 15:
                if vs and (vs[0].startswith("Week") or vs[0] == "Final"):
                    vs.pop(0)
                if vs and re.fullmatch(r"(April|October|November|December) \d+", vs[0]):
                    day = vs.pop(0)
                if any("Forfeited" in v or "Cancelled" in v for v in vs) or "-" in vs:
                    continue
                if not day or len(vs) < 4:
                    continue
                a, x, b, z = vs[:4]
                z = z.rstrip("*")
                if not (x.isdigit() and z.isdigit()):
                    continue
                phase = (
                    "playoff"
                    if "Championship Game" in vs
                    else "exhibition"
                    if "Overtime Test Game" in vs
                    else "regular"
                )
                name = "The Spring League"
            elif rank == 9:
                if len(vs) < 5 or not re.fullmatch(r"\d+–\d+", vs[1]):
                    continue
                b, score, a, venue, day = vs[:5]
                z, x = score.split("–")
                name = "LFA"
            else:
                if len(vs) != 7 or not re.fullmatch(r"[WL] \d+–\d+", vs[5]):
                    continue
                day, _, b, venue, _, score, _ = vs
                b = b.removeprefix("at ").rstrip(" *")
                if b != "Angelo State":
                    continue
                a = "West Texas A&M"
                x, z = score[2:].split("–")
                name = "NCAA Division II"
            d = date(*strptime(f"{day} {y}", "%B %d %Y")[:3])
            yield row(
                "American football",
                rank,
                name,
                d,
                a,
                b,
                int(x),
                int(z),
                venue=venue,
                source=url,
                phase=phase,
                feed="season_table",
            )


def collect(issues):
    for y in YEARS:
        yield from sydney(cached(sydney_url(y)), y, issues)
    for y, k, url in grid_sources():
        yield from grid(cached(url), y, k, url)


if __name__ == "__main__":
    import pandas as pd

    issues = []
    r = pd.DataFrame(collect(issues))
    print(r.groupby(["league", r.date.str[:4], "phase"]).size())
    print(len(issues), issues[:10])
