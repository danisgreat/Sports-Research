"""Conservative score extraction from dated match tables, retaining secondary provenance."""

import json
import re
import sys
from datetime import datetime

import pandas as pd
from bs4 import BeautifulSoup

from . import WIKI, YEARS, cached, download, save
from .archives import pages
from .intake import baseball
from .tennis import collect

BOWLS = [
    "Polish_Bowl",
    "Mermaid_Bowl",
    "Koshien_Bowl",
    "Rice_Bowl",
    "Eurobowl",
    "European_Football_League",
    "Maple_Bowl",
    "National_Arena_League",
    "Indoor_Football_League",
    "Czech_Bowl",
    "Tulip_Bowl",
    "Belgian_Bowl",
    "Swiss_Bowl",
    "German_Junior_Bowl",
    "Portugal_Bowl",
    "Shamrock_Bowl",
    "Atlantic_Cup_(American_football)",
    "Nordic_Championship_(American_football)",
    "American_Football_World_Cup",
    "Copa_Telus",
    "Challenge_Bowl",
    "List_of_Vanier_Cup_champions",
]


def membership(y):
    return f"https://statsapi.mlb.com/api/v1/teams?season={y}&sportIds=16,23,21,14"


def milb():
    for y, lid, u in baseball():
        if lid not in [120, 121, 124, 128, 130, 442]:
            continue
        teams = {
            t["id"]: t["league"]["name"]
            for t in json.loads(cached(membership(y)))["teams"]
            if t["league"].get("id") == lid
        }
        for day in json.loads(cached(u))["dates"]:
            for g in day["games"]:
                if (
                    g["status"]["detailedState"]
                    not in ("Final", "Game Over", "Completed Early")
                    or int(g["season"]) != y
                ):
                    continue
                a, b = [g["teams"][side] for side in ("home", "away")]
                if any(
                    t["team"]["id"] not in teams or "score" not in t for t in [a, b]
                ):
                    continue
                if g["officialDate"][:4] != str(y):
                    continue
                if "isWinner" in a and a["isWinner"] != (a["score"] > b["score"]):
                    continue
                yield {
                    "sport": "Baseball",
                    "league": teams[a["team"]["id"]],
                    "game": g["gamePk"],
                    "year": y,
                    "date": g["officialDate"],
                    "a": a["team"]["name"],
                    "b": b["team"]["name"],
                    "score_a": a["score"],
                    "score_b": b["score"],
                    "venue": g["venue"].get("name"),
                    "phase": g.get("seriesDescription"),
                    "source": u,
                    "membership": membership(y),
                }


MON = "January|February|March|April|May|June|July|August|September|October|November|December"


def day(text, y):
    for pattern, fmt in [
        (rf"\b(\d{{1,2}} (?:{MON}))(?:,? (\d{{4}}))?", "%d %B"),
        (rf"\b((?:{MON}) \d{{1,2}})\b(?:,? (\d{{4}}))?", "%B %d"),
    ]:
        m = re.search(pattern, text)
        if not m or not (m[2] or y):
            continue
        try:
            d = datetime.strptime(f"{m[1]} {m[2] or y}", fmt + " %Y").date()  # noqa: DTZ007
        except ValueError:
            continue
        if d.year in YEARS and (not y or d.year == y):
            return str(d)


def cells(tr):
    return [
        " ".join(i.stripped_strings) for i in tr.find_all(["td", "th"], recursive=False)
    ]


def parse(s, name, y, url):
    if not (b := cached(url)):
        return
    h = BeautifulSoup(b, "html.parser")
    for v in h.select("sup, .sortkey, .display-none, [style*='display:none']"):
        v.decompose()

    def game(dt, a, b, x, z, league=name, **extras):
        return dict(
            sport=s,
            league=league,
            date=dt,
            year=int(dt[:4]),
            a=a,
            b=b,
            score_a=int(x),
            score_b=int(z),
            source=url,
            **extras,
        )

    if name == "University football Canada":
        desc = " ".join(h.select_one("table").stripped_strings)
        dt = day(desc.split("Date")[-1], y)
        for t in h.select("table")[:4]:
            parts = [cells(r) for r in t.select("tr")]
            if (
                not dt
                or len(parts) != 3
                or any(
                    len(r) != 6 or not all(i.isdigit() for i in r[1:])
                    for r in parts[1:]
                )
            ):
                continue
            a, b = parts[1:]
            if all(sum(map(int, r[1:-1])) == int(r[-1]) for r in [a, b]):
                yield game(
                    dt,
                    a[0],
                    b[0],
                    a[-1],
                    b[-1],
                    phase="final",
                    periods_a="|".join(a[1:-1]),
                    periods_b="|".join(b[1:-1]),
                )
                return
        return
    if name == "VAFA" and y == 2018:
        for tr in h.select("tr"):
            r = cells(tr)
            if len(r) < 5 or "def." not in r[2]:
                continue
            div = tr.find_previous("h2").get_text(strip=True)
            if not re.fullmatch(r"Premier [BC]|Division [1-4]", div):
                continue
            dt = day(r[0], y)
            matches = [
                re.fullmatch(r"(.+?) (\d+)\.(\d+) \((\d+)\)", r[i]) for i in (1, 3)
            ]
            if not dt or not all(
                m and int(m[2]) * 6 + int(m[3]) == int(m[4]) for m in matches
            ):
                continue
            a, b = matches
            yield game(
                dt, a[1], b[1], a[4], b[4], "VAFA " + div, venue=r[4], phase="playoff"
            )
        return
    if name == "VAFA":
        for t in h.select("table"):
            rows = [cells(r) for r in t.select("tr")]
            if len(rows) < 4:
                continue
            m = re.search(
                r"VAFA (Premier B|Premier C|Division [1-4]) Grand Final",
                " ".join(rows[1]),
            )
            if not m:
                continue
            row = rows[2]
            dt = day(row[0], y)
            if not dt or len(row) < 5:
                continue
            scores = [re.findall(r"(\d+)\.(\d+) \((\d+)\)", rows[3][k]) for k in (1, 3)]
            if any(
                len(v) != 4 or any(int(a) * 6 + int(b) != int(c) for a, b, c in v)
                for v in scores
            ):
                continue
            yield game(
                dt,
                row[1],
                row[3],
                scores[0][-1][2],
                scores[1][-1][2],
                "VAFA " + m[1],
                venue=row[4],
                phase="final",
            )
        return
    if name in [
        "U Sports football",
        "Canadian Interuniversity Sport football",
        "List of Vanier Cup champions",
    ]:
        return
    for tr in h.select("tr"):
        r = cells(tr)
        if not 3 <= len(r) <= 12:
            continue
        for i, p in enumerate(r):
            score = re.fullmatch(r"(\d{1,3})\s*[–−-]\s*(\d{1,3})", p)
            if not score or i == 0:
                continue
            if name == "Mermaid Bowl" and i == 4:
                a, b = r[2:4]
            elif i + 1 < len(r):
                a, b = r[i - 1], r[i + 1]
            else:
                continue
            if not all(
                2 <= len(x) <= 65 and re.search(r"[A-Za-z]{2}", x) for x in [a, b]
            ):
                continue
            date = day(" ".join(r[: i - 1]), y)
            if not date and i == 1 and s.startswith("Rugby"):
                prev = tr.find_previous("table").find_previous("table")
                if prev:
                    text = " ".join(prev.stripped_strings)
                    if len(text) < 100:
                        date = day(text, y)
            if not date:
                continue
            if name == "Rugby League Four Nations" and date < "2016-10-28":
                continue
            if name == "NRL Auckland Nines" and (
                "Ferns" in a + b or "Jillaroos" in a + b
            ):
                continue
            if name == "Koshien Bowl" and y is None and date[:4] in ("2016", "2017"):
                continue
            a, b = [
                re.sub(r"\s*\((?:\d+ ?)?(?:[LT]?BP)?\)\s*", " ", x).strip()
                for x in [a, b]
            ]
            yield game(date, a, b, score[1], score[2], name.replace("%27", "'"))


def main():
    plan = [
        *pages(),
        *[("American football", k.replace("_", " "), None, WIKI + k) for k in BOWLS],
    ]
    if "--download" in sys.argv:
        download([z[-1] for z in plan] + [membership(y) for y in YEARS])
    games = pd.DataFrame([r for args in plan for r in parse(*args)]).drop_duplicates(
        ["sport", "league", "date", "a", "b", "score_a", "score_b"]
    )
    print(
        games.groupby("league")
        .agg(n=("date", "size"), a=("a", "first"), b=("b", "first"))
        .to_string()
    )
    base = pd.DataFrame(milb()).drop_duplicates("game")
    print(base.groupby(["league", "year"]).size().unstack())
    tennis = pd.DataFrame(collect())
    print(tennis.iloc[0].to_dict())
    if "--write" in sys.argv:
        for n, x in [("secondary", games), ("milb", base), ("tennis", tennis)]:
            save(n, x, True)


if __name__ == "__main__":
    main()
