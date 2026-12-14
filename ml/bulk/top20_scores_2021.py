"""Dated 2021 results from independent competition archives."""

from __future__ import annotations

import io
import re
from datetime import date

import pandas as pd
from bs4 import BeautifulSoup

from .backfill_2021 import WINDOW, write_table
from .soccer import MONTHS, parse_fbtxt


def finish(out, rows):
    data = pd.DataFrame(rows)
    if data.duplicated(["date", "team_a", "team_b"]).any():
        raise ValueError("Duplicate fixture in published result list")
    write_table(out, "RESULTS", data)
    return {"calendar_2021": len(data), "season_2020_21": None}


def j1_openfootball(capture, out):
    url = "https://raw.githubusercontent.com/openfootball/world/master/asia/japan/2021_jp1.txt"
    source = capture.require(url, "OpenFootball 2021 J1 results").decode("utf-8-sig")
    matches = parse_fbtxt(source, "2021")
    clubs = {match[side] for match in matches for side in ("home", "away")}
    if (
        len(clubs) != 20
        or len(matches) != 380
        or len({(match["home"], match["away"]) for match in matches}) != len(matches)
        or any(
            match["ft"] is None or not WINDOW[0] <= match["date"] <= WINDOW[1]
            for match in matches
        )
    ):
        raise ValueError("J1 archive does not cover the expected double round robin")

    rows = []
    for match in matches:
        home, away, day = (match[field] for field in ("home", "away", "date"))
        played_home, played_away = match["ft"]
        ht_home, ht_away = match["ht"] or (None, None)
        awarded = (day, home, away) == (
            "2021-06-20",
            "Urawa Red Diamonds",
            "Shonan Bellmare",
        )
        if awarded and (played_home, played_away) != (2, 3):
            raise ValueError(
                "J1 source no longer agrees with the published on-field score for the awarded match"
            )
        rows.append(
            {
                "competition": "J1 League",
                "source_season": "2021",
                "date": day,
                "round": match["round"],
                "team_a": home,
                "team_b": away,
                "score_a_on_field": played_home,
                "score_b_on_field": played_away,
                "score_a": 0 if awarded else played_home,
                "score_b": 3 if awarded else played_away,
                "half_time_a": ht_home,
                "half_time_b": ht_away,
                "award_source_url": "https://www.jleague.jp/news/article/20200/"
                if awarded
                else "",
                "source_url": url,
            }
        )
    half_times = sum(row["half_time_a"] is not None for row in rows)
    return {**finish(out, rows), "published_half_time_scores": half_times}


def concacaf(capture, out):
    url = "https://www.rsssf.org/tablesc/cacups2021.html"
    source = BeautifulSoup(
        capture.require(url, "RSSSF CONCACAF Champions League 2021"), "html.parser"
    )
    report = source.find("a", attrs={"name": "cc"}).find_next("pre")
    lines = report.get_text().partition("\nRound of 16\n")[2].splitlines()
    stages = ("Round of 16", "Quarterfinals", "Semifinals", "Final")
    match_pattern = r"(.+?)\s{2,}([A-Za-z]{3})\s{2,}(.+?)\s{2,}([A-Za-z]{3})\s{2,}(.+)"
    stage = stages[0]
    days = []
    rows = []
    for line in lines:
        stage_name = line.partition(" (")[0]
        if stage_name in stages:
            stage = stage_name
        if day_line := re.search(
            r"\((\w{3} \d{1,2})(?: & ((?:\w{3} )?\d{1,2}))?\)", line
        ):
            first, second = day_line.groups()
            days = [first]
            if second:
                days.append(second if " " in second else f"{first[:3]} {second}")
        match = re.fullmatch(match_pattern, line)
        if match is None:
            continue
        first, first_country, second, second_country, result = match.groups()
        scores = [(int(a), int(b)) for a, b in re.findall(r"(\d+)-(\d+)", result)]
        if len(days) != (1 if stage == "Final" else 2) or len(scores) != (
            1 if stage == "Final" else 3
        ):
            raise ValueError(f"Unexpected CONCACAF tie row: {line}")
        if len(days) == 2 and tuple(map(sum, zip(*scores[:2]))) != scores[2]:
            raise ValueError(f"CONCACAF tie scores do not reconcile: {line}")
        for leg, day_text in enumerate(days):
            month, day = day_text.lower().split()
            score_a, score_b = scores[leg]
            club_a, club_b = first, second
            country_a, country_b = first_country, second_country
            if leg == 1:
                club_a, club_b = club_b, club_a
                country_a, country_b = country_b, country_a
                score_a, score_b = score_b, score_a
            rows.append(
                {
                    "competition": "CONCACAF Champions League",
                    "source_season": "2021",
                    "date": date(2021, MONTHS[month], int(day)).isoformat(),
                    "round": stage,
                    "leg": leg + 1,
                    "team_a": club_a,
                    "team_b": club_b,
                    "country_a": country_a,
                    "country_b": country_b,
                    "score_a": score_a,
                    "score_b": score_b,
                    "source_url": url,
                    "source_attribution": "Erik Francisco Lugo, Rec.Sport.Soccer Statistics Foundation",
                }
            )
    coverage = pd.Series([row["round"] for row in rows]).value_counts().to_dict()
    if coverage != dict(zip(stages, (16, 8, 4, 1))):
        raise ValueError("CONCACAF results do not cover every leg and the final")
    return finish(out, rows)


def laver_cup(capture, out):
    url = "https://en.wikipedia.org/wiki/2021_Laver_Cup"
    source = BeautifulSoup(
        capture.require(url, "2021 Laver Cup match table"), "html.parser"
    )
    schedule = next(
        item
        for item in source.select("table")
        if item.get_text(" ", strip=True).startswith(
            "Day Date Match type Team Europe Team World Score Team points"
        )
    )
    schedule = pd.read_html(io.StringIO(str(schedule)), keep_default_na=False)[0]
    rows = []
    for day, when, discipline, europe, world, score, tie_tally in schedule.itertuples(
        index=False, name=None
    ):
        day_number, month = when.lower().split()
        match_date = date(2021, MONTHS[month], int(day_number)).isoformat()
        played = score != "not played"
        rows.append(
            {
                "date": match_date,
                "day": day,
                "team_a": europe,
                "team_b": world,
                "discipline": discipline,
                "score_a_b": score if played else "",
                "team_points_after_match": tie_tally if played else "",
                "status": "PLAYED" if played else "NOT_PLAYED",
                "source_url": url,
            }
        )
    played_counts = (
        pd.Series([r["discipline"] for r in rows if r["status"] == "PLAYED"])
        .value_counts()
        .to_dict()
    )
    if (
        len(rows) != 12
        or played_counts != {"Singles": 6, "Doubles": 3}
        or rows[8]["team_points_after_match"] != "14–1"
    ):
        raise ValueError(
            "Laver Cup match table does not reconcile with the published competition result"
        )
    return {
        **finish(out, rows),
        "calendar_2021": sum(played_counts.values()),
        "scheduled_entries": len(rows),
    }


def atp_cup(capture, out):
    url = "https://en.wikipedia.org/wiki/2021_ATP_Cup"
    source = BeautifulSoup(
        capture.require(url, "2021 ATP Cup tie scores"), "html.parser"
    )
    for footnote in source.select("sup.reference"):
        footnote.decompose()
    ties = [
        item
        for item in source.select("table")
        if item.select_one("table") and len(item.select("tr")) == 6
    ]
    if len(ties) != 15:
        raise ValueError("ATP Cup archive does not contain all 15 ties")

    def paired_text(cell):
        for superscript in cell.select("sup"):
            superscript.replace_with(f"({superscript.get_text(strip=True)})")
        for separator in cell.select("br"):
            separator.replace_with("\n")
        return tuple(
            " ".join(part.split())
            for part in cell.get_text().splitlines()
            if part.strip()
        )

    rows = []
    for i, tie in enumerate(ties):
        team_a, when, team_b = [
            c.get_text(" ", strip=True)
            for c in tie.select_one("tr").find_all(["th", "td"])
        ]
        day_number, month, year = when.lower().split()
        day = date(int(year), MONTHS[month[:3]], int(day_number)).isoformat()
        match_rows = tie.select_one("table").select("tr")[1:]
        for line in match_rows:
            cells = line.find_all(["th", "td"], recursive=False)
            if len(cells) != 7:
                raise ValueError("ATP Cup match must have seven cells")
            number = int(cells[0].get_text(strip=True))
            player_a, player_b = paired_text(cells[2])
            scores = [pair for cell in cells[3:-1] if (pair := paired_text(cell))]
            note = cells[-1].get_text(" ", strip=True)
            rows.append(
                {
                    "date": day,
                    "round": "Group stage"
                    if i < 12
                    else "Semifinal"
                    if i < 14
                    else "Final",
                    "tie_team_a_and_total": team_a,
                    "tie_team_b_and_total": team_b,
                    "team_a": player_a,
                    "team_b": player_b,
                    "discipline": "Doubles" if number == 3 else "Singles",
                    "score_a_b": " | ".join(f"{a}–{b}" for a, b in scores),
                    "status": note.upper() if note else "PLAYED",
                    "source_url": url,
                }
            )
    played = [row for row in rows if row["status"] in ("PLAYED", "RETIRED")]
    if len(rows) != 45 or len(played) != 43:
        raise ValueError("ATP Cup results do not reconcile with the 15 published ties")
    return {
        **finish(out, rows),
        "calendar_2021": len(played),
        "scheduled_entries": len(rows),
    }


def next_gen_finals(capture, out):
    url = "https://www.tennisexplorer.com/next-gen-atp-finals/2021/atp-men/"
    source = BeautifulSoup(
        capture.require(url, "2021 Next Gen Finals results"), "html.parser"
    )
    rows = []
    for a in source.select("tr[id]"):
        row_id = a["id"]
        if not re.fullmatch(r"r\d+", row_id) or a.select_one(".t-name") is None:
            continue
        b = source.find("tr", id=f"{row_id}b")
        first = a.find_all("td", recursive=False)
        day_month = first[0].get_text(" ", strip=True).split()[0]
        day_number, month = day_month.rstrip(".").split(".")
        day = date(2021, int(month), int(day_number)).isoformat()
        result = {
            "date": day,
            "round": first[1].get_text(strip=True),
            "source_url": url,
        }
        for side, line in (("a", a), ("b", b)):
            player = line.select_one(".t-name a")
            codes = [cell.get_text(" ", strip=True) for cell in line.select(".score")]
            result.update(
                {
                    f"team_{side}": player.get_text(strip=True),
                    f"player_path_{side}": player["href"],
                    f"sets_{side}": int(
                        line.select_one(".result").get_text(strip=True)
                    ),
                    f"set_scores_{side}": " | ".join(code for code in codes if code),
                }
            )
        rows.append(result)
    if len(rows) != 15 or sorted(row["round"] for row in rows) != ["-"] * 12 + [
        "F",
        "SF",
        "SF",
    ]:
        raise ValueError(
            "Next Gen Finals archive does not contain the 12 group matches and three knockout matches"
        )
    return finish(out, rows)


def sydney_afl(capture, out):
    url = "https://www.elitetograssroots.net/nsw/2021.htm"
    soup = BeautifulSoup(
        capture.require(url, "2021 AFL Sydney Premier Division results"), "html.parser"
    )
    rows = []
    for element in soup.select("p"):
        text = " ".join(element.get_text(" ", strip=True).split())
        result = re.fullmatch(
            r"(\d{2})/(\d{2})/2021 \([A-Za-z]+\) (.*?) (\d+)-(\d+)-(\d+) (.*?) (\d+)-(\d+)-(\d+) Venue:\s*(.+)",
            text,
        )
        if not result:
            continue
        day, month, home, hg, hb, hs, away, ag, ab, aws, venue = result.groups()
        if 6 * int(hg) + int(hb) != int(hs) or 6 * int(ag) + int(ab) != int(aws):
            raise ValueError(f"Invalid Australian rules score: {text}")
        rows.append(
            {
                "competition": "Sydney AFL Premier Division",
                "date": date(2021, int(month), int(day)).isoformat(),
                "team_a": home,
                "team_b": away,
                "goals_a": int(hg),
                "behinds_a": int(hb),
                "score_a": int(hs),
                "goals_b": int(ag),
                "behinds_b": int(ab),
                "score_b": int(aws),
                "venue": venue,
                "source_url": url,
            }
        )
    ladder = soup.select_one("table")
    expected = next(
        (r for r in ladder.select("tr") if "Total" in r.get_text(" ", strip=True)), None
    )
    totals = (
        [c.get_text(" ", strip=True) for c in expected.select("td")] if expected else []
    )
    if (
        len(totals) < 8
        or int(totals[2]) != 2 * len(rows)
        or int(totals[6]) != sum(r["score_a"] + r["score_b"] for r in rows)
    ):
        raise ValueError("AFL Sydney results do not reconcile to the published ladder")
    return finish(out, rows)


def spring_league(capture, out):
    url = "https://en.wikipedia.org/wiki/2021_The_Spring_League_season"
    soup = BeautifulSoup(
        capture.require(url, "2021 Spring League results"), "html.parser"
    )
    scores = next(
        t
        for t in soup.select("table")
        if [h.get_text(" ", strip=True) for h in t.select("tr")[0].select("th")][:4]
        == ["Week", "Date", "Time (EST)", "Team 1"]
    )
    for tag in scores.select("sup.reference"):
        tag.decompose()
    grid = pd.read_html(io.StringIO(str(scores)), keep_default_na=False)[0]
    rows = []
    for week, day, _, a, points_a, b, points_b, site in grid.iloc[:, :8].itertuples(
        index=False, name=None
    ):
        month, day_number = re.match(r"([A-Za-z]+) (\d+)", str(day)).groups()
        score_a, score_b = (
            re.fullmatch(r"(\d+)(?:\s*\((OT)\))?", str(value))
            for value in (points_a, points_b)
        )
        if score_a is None or score_b is None:
            raise ValueError(
                f"Unexpected Spring League score {points_a!r} {points_b!r}"
            )
        rows.append(
            {
                "competition": "The Spring League",
                "date": date(
                    2021, MONTHS[month[:3].lower()], int(day_number)
                ).isoformat(),
                "round": week,
                "team_a": a,
                "score_a": int(score_a[1]),
                "team_b": b,
                "score_b": int(score_b[1]),
                "overtime_reported": bool(score_a[2] or score_b[2]),
                "venue_or_event": site,
                "source_url": url,
            }
        )
    return finish(out, rows)


def european_football(capture, out):
    austria = capture.folder.name == "austrian_football"
    title = "Austrian_Football_League_2021" if austria else "Prima_Divisione_FIDAF_2021"
    lang = "de" if austria else "it"
    url = f"https://{lang}.wikipedia.org/wiki/{title}"
    soup = BeautifulSoup(
        capture.require(url, "European American football 2021"), "html.parser"
    )
    months = (
        "januar februar märz april mai juni juli august september oktober november dezember"
        if austria
        else "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre"
    ).split()
    rows = []

    def result(when, home, away, score, period=None, round_name=""):
        day = re.search(r"\b(\d{1,2})\.? ([A-Za-zä]+)\b", when)
        totals = re.match(r"\s*(\d+)\s*[:–-]\s*(\d+)", score)
        if day is None or totals is None:
            return
        name = "Austrian Football League" if austria else "Italian Football League"
        scores = tuple(int(n) for n in totals.groups())
        periods = re.findall(r"(\d+)\s*[-:]\s*(\d+)", period or "")
        consistent = (
            bool(periods)
            and tuple(sum(int(p[side]) for p in periods) for side in (0, 1)) == scores
        )
        rows.append(
            {
                "competition": name,
                "date": date(
                    2021, months.index(day[2].lower()) + 1, int(day[1])
                ).isoformat(),
                "round": round_name,
                "team_a": home,
                "team_b": away,
                "score_a": scores[0],
                "score_b": scores[1],
                "period_scores": " | ".join(f"{a}-{b}" for a, b in periods)
                if consistent
                else "",
                "period_status": "RECONCILED"
                if consistent
                else "UNAVAILABLE_OR_CONFLICTING",
                "source_url": url,
            }
        )

    if austria:
        season = next(
            t
            for t in soup.select("table.wikitable")
            if "Datum Kickoff Heim Ergebnis Auswärts"
            in t.get_text(" ", strip=True)[:80]
        )
        matchday = ""
        for tr in season.select("tr")[1:]:
            cells = [
                c.get_text(" ", strip=True) for c in tr.find_all("td", recursive=False)
            ]
            if len(cells) == 1:
                matchday = cells[0]
            elif len(cells) == 5:
                result(cells[0], cells[2], cells[4], cells[3], round_name=matchday)
        for t in soup.select("table.toptextcells"):
            _, match, line = t.select("tr")[:3]
            values = [
                c.get_text(" ", strip=True)
                for c in match.find_all("td", recursive=False)
            ]
            if len(values) == 7:
                result(
                    values[0],
                    values[2],
                    values[4],
                    values[3],
                    line.get_text(" ", strip=True),
                    "Playoffs",
                )
    else:
        for t in soup.select("table.idc-maintable"):
            values = [
                c.get_text(" ", strip=True)
                for c in t.select_one("tr").find_all("td", recursive=False)
            ]
            if len(values) == 5:
                score, _, periods = values[2].partition(" (")
                result(
                    values[0], values[1], values[3], score, periods.partition(")")[0]
                )
    return finish(out, rows)
