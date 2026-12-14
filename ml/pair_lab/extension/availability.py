"""Dated report observations, kept apart from realised nonappearances."""

import re
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import pymupdf
from bs4 import BeautifulSoup

from . import OLD, OUT, fetch, save


def clubs():
    t = pd.read_csv(
        OLD / "tables/NBA_PLAYER_BOXES.csv.gz",
        usecols=["teamCity", "teamName", "teamTricode"],
    ).drop_duplicates()
    mapping = dict(zip(t.teamCity + " " + t.teamName, t.teamTricode, strict=True))
    mapping["Los Angeles Clippers"] = "LAC"
    return mapping


def nba(raw, url, teams):
    states = {"Available", "Probable", "Questionable", "Doubtful", "Out"}
    rows = []
    team = match = day = issued = None
    with pymupdf.open(stream=raw, filetype="pdf") as doc:
        for i, page in enumerate(doc):
            text = page.get_text()
            header = re.search(r"Injury Report:\s*(\d+/\d+/\d+ \d+:\d+ [AP]M)", text)
            if not header:
                raise ValueError("Report stamp missing")
            dt = datetime.strptime(header[1], "%m/%d/%y %I:%M %p").replace(
                tzinfo=ZoneInfo("America/New_York")
            )
            if str(dt.date()) not in url or (issued and issued != dt):
                raise ValueError("Stamp differs")
            issued = dt
            words = []
            for x, y, u, v, t, *_ in page.get_text("words"):
                r = pymupdf.Rect(x, y, u, v) * page.rotation_matrix
                words.append((r.x0, r.y0, t))
            if len(text.strip()) < 70 and "Page " in text:
                continue
            fields = {
                t: x
                for x, y, t in words
                if y < 74
                and t in {"Player", "Current", "Team", "Reason", "Previous", "Category"}
            }
            if not {"Player", "Current", "Team", "Reason"} <= fields.keys():
                raise ValueError("Unexpected layout")
            # A fixture can start on a NOT YET SUBMITTED line. Its date and
            # matchup apply to later rows even when no player appears on it.
            for x, y, t in sorted(words, key=lambda w: (w[1], w[0])):
                if x < fields["Team"] - 3:
                    if re.fullmatch(r"\d\d/\d\d/\d{4}", t):
                        day = datetime.strptime(t, "%m/%d/%Y").date()  # noqa: DTZ007
                        match = team = None
                    elif "@" in t:
                        match = t
                        team = None
                if t not in states or abs(x - fields["Current"]) >= 4:
                    continue
                # Group by printed row, tolerating centred wrapped reasons.
                line = [(a, w) for a, b, w in words if abs(b - y) < 7]

                def col(key, fields=fields, line=line):
                    start = fields[key] - 3
                    end = min(
                        [v - 3 for v in fields.values() if v > fields[key]] + [1000]
                    )
                    return " ".join(w for a, w in line if start <= a < end)

                if col("Team"):
                    team = teams.get(col("Team"))
                name = col("Player")
                if (
                    "," not in name
                    or not team
                    or not day
                    or not match
                    or team not in match.split("@")
                    or day.year > 2021
                ):
                    continue
                last, first = name.split(",", 1)
                rows.append(
                    {
                        "report_time": issued.isoformat(),
                        "date": str(day),
                        "match": match,
                        "team": team,
                        "player": (first.strip() + " " + last.strip()).strip(),
                        "status": t,
                        "reason_excerpt": col("Reason"),
                        "page": i + 1,
                        "source": url,
                    }
                )
    return rows


def nfl(raw, url):
    soup = BeautifulSoup(raw, "html.parser")
    season, week = url.split("/")[-2:]
    rows = []
    for unit in soup.select(".nfl-o-injury-report__unit"):
        teams = [
            node.get_text(" ", strip=True).split(" ")[0]
            for node in unit.select(".nfl-c-matchup-strip__team-name")
        ]
        tables = unit.select("table")
        if len(tables) != 2 or len(teams) != 2:
            continue
        for j, table in enumerate(tables):
            for tr in table.select("tbody tr"):
                vs = [c.get_text(" ", strip=True) for c in tr.select("td")]
                if len(vs) != 5 or not vs[0]:
                    continue
                rows.append(
                    {
                        "season": int(season),
                        "week": week,
                        "team": teams[j],
                        "opponent": teams[1 - j],
                        "player": vs[0],
                        "position": vs[1],
                        "injury": vs[2],
                        "practice": vs[3],
                        "status": vs[4],
                        "publication_time": None,
                        "source": url,
                    }
                )
    return rows


def main():
    log = pd.read_csv(OUT / "availability_sources.csv")
    teams = clubs()
    a, b, stats = [], [], []
    for url in log[log.error.isna()].url:
        target = a if url.endswith(".pdf") else b
        try:
            data = nba(fetch(url), url, teams) if target is a else nfl(fetch(url), url)
            target.extend(data)
            stats.append({"url": url, "rows": len(data), "error": ""})
        except ValueError as exc:
            stats.append({"url": url, "rows": 0, "error": str(exc)})
    nba_rows = pd.DataFrame(a).drop_duplicates()
    nfl_rows = pd.DataFrame(b).drop_duplicates()
    save("nba_reports_checked", nba_rows, True)
    save("nfl_reports", nfl_rows, True)
    save("report_extraction", pd.DataFrame(stats))
    print(
        len(a),
        len(b),
        len(stats),
        nba_rows.status.value_counts(),
        nfl_rows.groupby("season").size(),
    )


if __name__ == "__main__":
    main()
