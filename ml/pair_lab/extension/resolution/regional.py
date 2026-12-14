"""Regional schedules and national pathways. Keep predecessors identifiable."""

import re
from datetime import date
from time import strptime

from bs4 import BeautifulSoup

from ..completion.match import row
from . import WIKI, cached
from .fixtures import points


def page(url):
    t = BeautifulSoup(cached(url), "html.parser")
    for s in t.select("sup"):
        s.decompose()
    return t


def cells(tr):
    return [" ".join(c.stripped_strings) for c in tr.select("td,th")]


def youth(issues):
    for k, years in [(12, [2016, 2017, 2018, 2019, 2021]), (13, range(2015, 2020))]:
        for y in years:
            suffix = (
                "Under_18"
                if k == 13
                else (
                    "Youth_Girls_National"
                    if y == 2016
                    else "Women%27s_Under-" + ("19" if y == 2021 else "18")
                )
            )
            url = WIKI + str(y) + "_AFL_" + suffix + "_Championships"
            for tr in page(url).select("tr"):
                vs = cells(tr)
                if len(vs) < 5 or "def" not in vs[2] and "drew" not in vs[2]:
                    continue
                try:
                    s = re.search(r"(\d{1,2} [A-Z][a-z]+)", vs[0])
                    day = date(*strptime(s[1] + " " + str(y), "%d %B %Y")[:3])
                    teams = []
                    for z in [vs[1], vs[3]]:
                        m = re.fullmatch(r"(.+?) (\d+)\.(\d+) \((\d+)\)", z)
                        name = m[1].replace("Western jAustralia", "Western Australia")
                        score = "-".join(m.groups()[1:])
                        teams.append((name, points(score), score))
                    (a, x, l), (b, z, r) = teams
                    if (x < z) != ("by" in vs[2]) or (x == z) != ("drew" in vs[2]):
                        raise ValueError(vs)
                except (TypeError, ValueError):
                    issues.append((y, " ".join(vs[:4])))
                    continue
                yield row(
                    "Australian rules",
                    k,
                    suffix.replace("%27", "'").replace("_", " "),
                    day,
                    a,
                    b,
                    x,
                    z,
                    venue=vs[4],
                    detail_a=l,
                    detail_b=r,
                    feed="national_championships",
                    source=url,
                    phase="tournament",
                    lineage="predecessor" if y < 2021 else "direct",
                )


def oceania():
    url = WIKI + "2019_Oceania_Cup"
    tables = page(url).select("table")
    for i, p in enumerate(tables):
        m = re.match(r"(\d+ \w+ 2019) \d+:", p.get_text(" ", strip=True))
        if not m:
            continue
        day = date(*strptime(m[1], "%d %B %Y")[:3])
        a, score, b = cells(tables[i + 1].select_one("tr"))
        x, y = map(int, score.split("–"))
        detail = tables[i + 2].get_text(" ", strip=True)
        match = re.search(r"Referee: ([^(]+)", detail)
        yield row(
            "Rugby league",
            4,
            "Oceania Cup",
            day,
            a,
            b,
            x,
            y,
            source=url,
            phase="tournament",
            venue=detail.split("Attendance:")[0].split("Referee:")[0].strip(),
            referee=match[1].strip() if match else "",
            feed="oceania",
            lineage="predecessor",
            reference="https://www.internationalrugbyleague.com/competitions/mens-pacific-championship",
        )


ROOT = "https://leagueunlimited.com"
SUFFIX = "/nswrl-womens-premiership/2017"
RED = ROOT + "/club/show/redfern-all-blacks" + SUFFIX
FINAL = "https://www.nswrl.com.au/news/2017/09/24/redfern-women-simply-the-best/"


def nsw(players, issues):
    clubs = {RED: "Redfern All Blacks"}
    for a in page(RED).select('table a[href^="/club/show/"]'):
        clubs[ROOT + a["href"] + SUFFIX] = a.get_text(strip=True)
    games = {}
    for url, club in sorted(clubs.items()):
        games_table, player_table = page(url).select("table")[:2]
        for tr in games_table.select("tr")[1:]:
            dt, stage, side, opp, score, venue = cells(tr)
            day = date(*strptime(dt + " 2017", "%d %b %Y")[:3])
            if not re.fullmatch(r"[WLD] \d+-\d+", score):
                issues.append((2017, str(cells(tr))))
                continue
            x, y = map(int, score[2:].split("-"))
            if (x > y) != (score[0] == "W") or (x < y) != (score[0] == "L"):
                raise ValueError(score)
            link = ROOT + tr.select_one('a[href^="/live-update/"]')["href"]
            games.setdefault(link, []).append(
                (day, club, opp, x, y, stage, venue, url, side)
            )
        for tr in player_table.select("tr")[1:]:
            vs = cells(tr)
            if len(vs) != 10:
                continue
            name, *counts = vs
            if not all(v.isdigit() for v in counts):
                continue
            g, starts, bench, tries, goals, fg, pts, sb, so = map(int, counts)
            if pts != 4 * tries + 2 * goals + fg or starts + bench != g:
                issues.append((2017, f"unreconciled player totals {club}"))
                continue
            players.append(
                {
                    "club": club,
                    "player": name,
                    "games": g,
                    "starts": starts,
                    "bench": bench,
                    "tries": tries,
                    "goals": goals,
                    "field_goals": fg,
                    "points": pts,
                    "sin_bin": sb,
                    "sent_off": so,
                    "source": url,
                }
            )
    for link, pair in sorted(games.items()):
        if len(pair) != 2:
            issues.append((2017, link))
            continue
        first, second = sorted(pair, key=lambda x: x[-1], reverse=True)
        day, a, b, x, y, stage, venue, url, _ = first
        if (day, b, a, y, x, stage, venue) != second[:7]:
            issues.append((2017, link))
            continue
        detail = cached(link)
        checked = bool(
            detail
            and f"{a} {x} Full time {b} {y}"
            in " ".join(BeautifulSoup(detail, "html.parser").stripped_strings)
        )
        if stage == "Grand Final":
            if (day.isoformat(), a, b, x, y) != (
                "2017-09-24",
                "Redfern All Blacks",
                "North Newcastle",
                26,
                18,
            ):
                raise ValueError(first)
            y = 16
        yield row(
            "Rugby league",
            14,
            "NSW Women's Premiership",
            day,
            a,
            b,
            x,
            y,
            stage=stage,
            venue=venue,
            source=FINAL if stage == "Grand Final" else url,
            club_source=url,
            opponent_source=second[7],
            reference=link,
            detail_match=checked and stage != "Grand Final",
            feed="league_unlimited",
            phase="regular" if stage.startswith("Round") else "playoff",
        )
