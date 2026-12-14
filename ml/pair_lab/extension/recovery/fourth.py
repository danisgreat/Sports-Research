"""Scorecard extracts. Cricket innings aggregates are never treated as outcomes."""

import io
import json
import re
import zipfile

from bs4 import BeautifulSoup

from .alternate import teams, wikipedia
from .build import build, row
from .extra import alternatives, cricket
from .third import calendar_day


def japan_games(blob, y, m, d):
    if y < 2016 or (y == 2016 and m < 9):
        return
    soup = BeautifulSoup(blob, "html.parser")
    for li in soup.select("ul#schedule-b1 li.list-item[id]"):
        k = re.match(
            r"(\S+) (\d+) (\d+) (\S+) (.*?)\s+(\d\d?:\d\d) FINAL",
            li.get_text(" ", strip=True),
        )
        if k and max(int(k[2]), int(k[3])) >= 45:
            yield row(
                "Basketball",
                8,
                "B1",
                f"{y}-{m:02}-{d:02}",
                k[1],
                k[4],
                k[2],
                k[3],
                event=li["id"],
                detail=k[5],
                local_time=k[6],
            )


def cricket_cards(blob, r, y, infer=False):
    for table in BeautifulSoup(blob, "html.parser").select("table"):
        t = table.get_text(" ", strip=True)
        if not re.search(r"won by|[Mm]atch drawn|[Mm]atch tied", t) or len(t) > 480:
            continue
        p = table.parent
        stamp = re.match(
            r"(\d+)(?: ([A-Za-z]+))?(?:\s*[\u2013-]\s*\d+)? ([A-Za-z]+) (\d{4})",
            p.get_text(" ", strip=True),
        )
        if not stamp and infer:
            stamp = re.match(
                r"(\d+)(?: ([A-Za-z]+))?(?:\s*[\u2013-]\s*\d+)? ([A-Za-z]+)\b",
                p.get_text(" ", strip=True),
            )
            if not stamp:
                continue
            month = stamp[2] or stamp[3]
            day = calendar_day(
                y + int(month[:3] in ("Jan", "Feb", "Mar", "Apr", "May", "Jun")),
                month,
                stamp[1],
            )
        elif stamp:
            day = calendar_day(int(stamp[4]), stamp[2] or stamp[3], stamp[1])
        else:
            continue
        if not day or day.year not in (y, y + 1):
            continue
        q = table.find_previous("table")
        if not q or q.parent != p:
            continue
        cells = [
            [c.get_text(" ", strip=True) for c in tr.select("td,th")]
            for tr in q.select("tr")
        ]
        if not cells or len(cells[0]) != 3 or cells[0][1] != "v":
            continue
        clubs = []
        scores = []
        for i in [0, 2]:
            text = cells[0][i].replace("(H)", "").strip()
            name = re.split(r" \d+(?:/\d+)?(?:\s*d)?\s*\(", text)[0]
            if re.search(r"\d|overs", name):
                break
            clubs.append(name)
            pts = []
            for part in (
                [line[i] for line in cells[1:] if len(line) == 3]
                if r == 11
                else [text[len(name) :].strip()]
            ):
                if not part or "did not bat" in part.lower():
                    continue
                m = re.match(r"(\d+)(?:/(\d+))?\s*d?\s*\([\d.]+\s*ov", part)
                if not m:
                    pts = []
                    break
                pts.append(
                    int(m[2] if m[2] and r in (11, 14) and int(m[1]) <= 10 else m[1])
                )
            if not pts:
                break
            scores.append(sum(pts))
        if len(scores) != 2:
            continue
        ref = re.search(r"Umpires?: (.*?)(?: Player of the match|$)", t)
        yield row(
            "Cricket",
            r,
            {
                11: "Sheffield Shield",
                14: "Australian One-Day Cup",
                15: "Super Smash men",
                16: "Super Smash women",
                18: "Syed Mushtaq Ali",
            }[r],
            day,
            *clubs,
            *scores,
            detail=t,
            officials=ref[1] if ref else "",
            score_basis="aggregate innings runs",
        )


def sheets(blob, code):
    ranks = {
        "msl": 8,
        "wsl": 19,
        "bwt": 12,
        "ssh": 11,
        "odc": 14,
        "ssm": 15,
        "sma": 18,
        "ctc": 17,
    }
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for n in z.namelist():
            if not n.endswith(".json"):
                continue
            game = json.loads(z.read(n))
            t = game["info"]
            if not "2015" <= t["dates"][0] < "2022":
                continue
            runs = {}
            for innings in game.get("innings", []):
                if innings.get("super_over"):
                    continue
                team = innings["team"]
                runs[team] = (
                    runs.get(team, 0)
                    + sum(
                        d["runs"]["total"]
                        for o in innings.get("overs", [])
                        for d in o["deliveries"]
                    )
                    + sum(innings.get("penalty_runs", {}).values())
                )
            if len(runs) != 2 or set(runs) != set(t["teams"]):
                continue
            rank = 16 if code == "ssm" and t["gender"] == "female" else ranks[code]
            yield row(
                "Cricket",
                rank,
                t["event"]["name"],
                t["dates"][0],
                *runs.keys(),
                *runs.values(),
                event=n,
                venue=t.get("venue"),
                officials=json.dumps(t.get("officials")),
                lineup=json.dumps(t.get("players")),
                detail=json.dumps(t.get("outcome")),
                score_basis="aggregate innings runs",
                substitute=code in ("msl", "wsl", "bwt"),
            )


def cells_of(tr):
    return [
        c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"], recursive=False)
    ]


def read_date(t, y):
    m = re.search(r"\b(\d{1,2}) ([A-Z][a-z]+) (\d{4})", t)
    if m:
        return calendar_day(int(m[3]), m[2], m[1])
    m = re.search(r"([A-Z][a-z]+) (\d{1,2})\b", t)
    if m:
        return calendar_day(y, m[1], m[2])
    return None


def team_games(blob, sport, r, y):
    soup = BeautifulSoup(blob, "html.parser")
    league = {
        ("Rugby union", 15): "Women's Six Nations",
        ("Rugby union", 13): "MLR",
        ("Basketball", 3): "FIBA World Cup" if y == 2019 else "Olympics",
        ("Basketball", 20): "AfroBasket",
        ("Baseball", 9): "Premier12",
    }.get((sport, r))
    if not league:
        return
    for table in soup.select("table"):
        day = None
        for tr in table.find_all("tr"):
            if tr.find_parent("table") != table:
                continue
            cells = cells_of(tr)
            if len(cells) == 1:
                day = read_date(cells[0], y)
                continue
            if sport == "Basketball" and day and len(cells) == 6:
                a, _, score, _, b, _ = cells
                v = None
            elif sport == "Rugby union" and len(cells) == 7:
                _, stamp, a, score, b, v, _ = cells
                day = read_date(stamp, y)
                b = re.sub(r"\s*\(.*?BP.*?\)", "", b)
                a = re.sub(r"\s*\(.*?BP.*?\)", "", a)
            elif sport == "Baseball" and len(cells) == 10:
                stamp, _, a, score, b, _, v, *_ = cells
                day = read_date(stamp, y)
            else:
                continue
            m = re.fullmatch(r"(\d+)\s*[\u2013-]\s*(\d+)(?:\s*\(OT\))?", score)
            if not day or day.year != y or not m:
                continue
            yield row(sport, r, league, day, a, b, m[1], m[2], venue=v)


def gridiron(blob, r, y, club=None):
    team = (
        club
        or {
            3: "Calgary Stampeders",
            4: "North Dakota State",
            11: "Northwest Missouri State",
            12: "Mount Union",
            13: "Marian",
        }[r]
    )
    for tr in BeautifulSoup(blob, "html.parser").select("tr"):
        cells = cells_of(tr)
        if len(cells) < 5:
            continue
        stamp = cells[2] if r == 3 else cells[0]
        day = read_date(stamp, y + 1 if stamp.startswith("January") else y)
        if not day:
            continue
        score = next(
            (
                m
                for v in cells
                if (
                    m := re.fullmatch(
                        r"([WL])\s*(\d+)\s*[\u2013-]\s*(\d+)(?:\s*.*OT)?", v
                    )
                )
            ),
            None,
        )
        if not score or (score[1] == "W") != (int(score[2]) > int(score[3])):
            continue
        opp = (
            cells[4]
            if r == 3
            else cells[2 if ":" in cells[1] or "TBA" in cells[1] else 1]
        )
        opp = re.sub(r"^(?:(?:at|vs\.?|No\. \d+)\s+)+", "", opp).rstrip("* ")
        if not opp or len(opp) > 70 or re.search(r"^\d|p\.m|a\.m", opp):
            continue
        yield row(
            "American football",
            r,
            {3: "CFL", 4: "NCAA FCS", 11: "NCAA II", 12: "NCAA III", 13: "NAIA"}[r],
            day,
            team,
            opp,
            score[2],
            score[3],
            phase="club schedule",
        )


if __name__ == "__main__":
    build(
        "fourth",
        [
            (cricket_cards, cricket()),
            (sheets, [t for t in alternatives() if t[0] not in ("pks", "wtc")]),
            (team_games, teams()),
            (
                gridiron,
                [
                    v
                    for v in wikipedia()
                    if v[-1].endswith("_team") or "Stampeders" in v[-1]
                ],
            ),
        ],
    )
