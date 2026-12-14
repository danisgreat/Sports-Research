"""Private, local-only Australian rules football downloads (round of 8 December 2026). Nothing built here is committed.

    python -m ml.bulk.private_afl afltables [--years 2026,2025]   (AFL men: season pages and match-statistics pages)
    python -m ml.bulk.private_afl waflff [--years 2022,2021]     (WAFL: season results and game-statistics pages)
    python -m ml.bulk.private_afl wiki                           (Wikipedia season articles; waits for WIKI.lock)
    python -m ml.bulk.private_afl build                          (offline rebuild of every table and the records)

All raw bodies and tables go to ~/sports_private_data/afl/ (outside the repository). Every request goes through
``ml.bulk_history.fetch`` via ``ml.bulk.rugby_league.Fetcher`` (cache by URL, one request at a time per host, at least 1.8 s
apart, back-off on 429/5xx, give up after 3 tries). Rows captured now are history, never point-in-time evidence for an
earlier forecast. No odds, lines, tips or prices are read or stored.
"""
from __future__ import annotations

import argparse
import html
import os
import re
import subprocess
import time
import urllib.parse
from collections import Counter
from datetime import date
from pathlib import Path

from ml.bulk.rugby_league import Fetcher, write_csv

BASE = (Path.home() / "sports_private_data/afl")
RAW, TABLES = BASE / "raw", BASE / "tables"
DATASET = "private_afl"
DELAY = 1.8
YEARS = (2026, 2025, 2024, 2023, 2022, 2021)

AT = "https://afltables.com/afl"
AT_SOURCE = "afltables.com"
AFL = "Australian Football/AFL"
MONTHS = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}
FINALS = ("Wildcard Final", "Elimination Final", "Qualifying Final", "Semi Final", "Preliminary Final", "Grand Final")

# match-page column codes, as expanded by the page's own abbreviations key
AT_STATS = {
    "KI": "kicks", "MK": "marks", "HB": "handballs", "DI": "disposals", "GL": "goals", "BH": "behinds", "HO": "hitouts",
    "TK": "tackles", "RB": "rebound_50s", "IF": "inside_50s", "CL": "clearances", "CG": "clangers", "FF": "frees_for",
    "FA": "frees_against", "BR": "brownlow_votes", "CP": "contested_possessions", "UP": "uncontested_possessions",
    "CM": "contested_marks", "MI": "marks_inside_50", "1%": "one_percenters", "BO": "bounces", "GA": "goal_assists",
    "%P": "pct_game_played",
}


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text or "")).replace("\xa0", " ")).strip()


def iso_date(text: str) -> str:
    m = re.search(r"(\d{1,2})-([A-Z][a-z]{2})-(\d{4})", text or "")
    if not m or m.group(2) not in MONTHS:
        return ""
    return date(int(m.group(3)), MONTHS[m.group(2)], int(m.group(1))).isoformat()


def intnum(text: str):
    text = clean(text).replace(",", "")
    return int(text) if re.fullmatch(r"-?\d+", text) else ""


def rows_of(table: str) -> list[list[str]]:
    """Raw cell bodies per row; tolerant of unclosed </tr> and </td>."""
    out = []
    for tr in re.split(r"<tr\b[^>]*>", table)[1:]:
        cells = re.split(r"<t[dh]\b[^>]*>", tr)[1:]
        if cells:
            out.append([re.split(r"</t[dh]>|</tr>|</table>", c)[0] for c in cells])
    return out


def gb(text: str) -> tuple:
    """'14.9' or '14.9.93' -> (14, 9, 93); anything else -> blanks."""
    m = re.fullmatch(r"(\d+)\.(\d+)(?:\.(\d+))?", clean(text).replace(" ", ""))
    if not m:
        return "", "", ""
    g, b = int(m.group(1)), int(m.group(2))
    return g, b, int(m.group(3)) if m.group(3) else 6 * g + b


def quarter_fields(prefix: str, quarters: list[tuple]) -> dict:
    """Cumulative goals/behinds/points at each break (q1..q4, et = after extra time) plus the final score."""
    out = {}
    names = ("q1", "q2", "q3", "q4", "et", "et2")
    for i, name in enumerate(names):
        g, b, p = quarters[i] if i < len(quarters) else ("", "", "")
        out[f"{prefix}_{name}_goals"], out[f"{prefix}_{name}_behinds"], out[f"{prefix}_{name}_points"] = g, b, p
    g, b, p = quarters[-1] if quarters else ("", "", "")
    out[f"{prefix}_goals"], out[f"{prefix}_behinds"], out[f"{prefix}_points"] = g, b, p
    return out


# ------------------------------------------------------------------ AFL Tables: season page
def at_season_url(year: int) -> str:
    return f"{AT}/seas/{year}.html"


def parse_at_season(page: str, url: str) -> list[dict]:
    """Every game on a season page: round label, teams (home listed first), quarter scores, date, crowd, venue, match link."""
    games, label = [], ""
    for table in re.findall(r"<table\b[^>]*>(?:(?!<table\b).)*?</table>", page, re.S):
        head = clean(table)
        m = re.match(r"(Round \d+|" + "|".join(FINALS) + r")", head)
        if m and "<tt>" not in table:
            label = m.group(1)
            continue
        if "<tt>" not in table:
            continue
        rows = rows_of(table)
        if len(rows) < 2 or len(rows[0]) < 4 or "<tt>" not in rows[0][1] or "<tt>" not in rows[1][1]:
            continue
        sides = []
        for cells in rows[:2]:
            parts = re.findall(r"\d+\.\d+", clean(cells[1]))
            sides.append((clean(cells[0]), [gb(x) for x in parts], intnum(cells[2])))
        info = clean(rows[0][3])
        link = re.search(r'href="([^"]*stats/games/[^"]+\.html)"', table)
        venue = re.search(r"Venue:\s*(.*)$", info)
        att = re.search(r"Att:\s*([\d,]+)", info)
        when = re.search(r"\d{4}\s+(\d{1,2}:\d{2} [AP]M)", info)
        games.append(dict(round=label, home=sides[0][0], away=sides[1][0], home_q=sides[0][1], away_q=sides[1][1],
                          home_points=sides[0][2], away_points=sides[1][2], date=iso_date(info),
                          time_local=when.group(1) if when else "", crowd=intnum(att.group(1)) if att else "",
                          venue=venue.group(1).strip() if venue else "",
                          match_url=urllib.parse.urljoin(url, link.group(1)) if link else ""))
    return games


# ------------------------------------------------------------------ AFL Tables: match page
def _name(cell: str) -> tuple[str, str]:
    """('First Last', page id) from '<a href=".../players/J/Joel_Amartey.html">Amartey, Joel</a>'."""
    link = re.search(r'href="[^"]*/([^"/]+)\.html"', cell)
    text = clean(cell)
    if "," in text:
        last, first = [x.strip() for x in text.split(",", 1)]
        text = f"{first} {last}"
    return text, link.group(1) if link else ""


def parse_at_match(page: str) -> dict | None:
    head = re.search(r"<b>Round: </b>(.*?)<b>Venue: </b>(.*?)<b>Date: </b>(.*?)(?:<b>Attendance:</b>\s*([\d,]*)\s*)?</td>",
                     page, re.S)   # closed-crowd games carry no attendance label
    if not head:
        return None
    first = page[head.start():page.find("</table>", head.start())]
    out = dict(round=clean(head.group(1)), venue=clean(head.group(2)), crowd=intnum(head.group(4) or ""), teams=[],
               quarters=[], umpires=[], players=[], team_totals={}, rushed={}, coaches={}, events=[], quarter_lengths=[])
    when = clean(head.group(3))
    out["when"] = when
    out["time_local"] = (re.search(r"\d{4}\s+(\d{1,2}:\d{2} [AP]M)", when) or [None, ""])[1]
    for cells in rows_of(first):
        scores = [gb(c) for c in cells[1:] if gb(c) != ("", "", "")]
        label = clean(cells[0])
        if scores and len(out["teams"]) < 2 and not label.startswith("Qrt"):
            out["teams"].append(label)
            out["quarters"].append(scores)
        elif "umpire" in label.lower():
            joined = clean(" ".join(cells[1:]))
            out["umpires"] = [re.sub(r"\s+", " ", x).strip() for x in re.findall(r"([^,()]+?)\s*\(\d+\)", joined)]
    if len(out["teams"]) != 2:
        return None

    for table in re.findall(r"<table class=\"sortable\".*?</table>", page, re.S):
        title = clean((re.search(r"<th colspan=\d+>(.*?)</th>", table, re.S) or [None, ""])[1])
        if " Match Statistics" in title:
            team = title.split(" Match Statistics")[0]
            header = [clean(x) for x in re.findall(r"<th\b[^>]*>(.*?)</th>", table.split("</thead>")[0], re.S)][1:]
            body = table.split("<tbody>", 1)[-1]
            foot = body.split("<tfoot>", 1)[1] if "<tfoot>" in body else ""
            body = body.split("</tbody>")[0].split("<tfoot>")[0]
            for cells in rows_of(body):
                if len(cells) != len(header):
                    continue
                row = dict(zip(header, cells))
                jumper = clean(row.get("#", ""))
                name, pid = _name(row["Player"])
                stats = {out_name: intnum(row.get(code, "")) for code, out_name in AT_STATS.items()}
                out["players"].append(dict(team=team, jumper=re.sub(r"\D", "", jumper), player=name, player_id=pid,
                                           subbed_on="Y" if "↑" in jumper else "", subbed_off="Y" if "↓" in jumper else "",
                                           **stats))
            stat_codes = header[2:]
            for cells in rows_of(foot):
                label = clean(cells[0])
                if label.startswith("Totals"):
                    out["team_totals"][team] = {AT_STATS[c]: intnum(v) for c, v in zip(stat_codes, cells[1:])
                                                if c in AT_STATS and c != "%P"}
                elif label == "Rushed" and len(cells) > 1:
                    out["rushed"][team] = intnum(cells[1])
        elif title.endswith(" Player Details"):
            team = title[:-len(" Player Details")]
            for cells in rows_of(table.split("<tbody>", 1)[-1]):
                if len(cells) < 3:
                    continue
                if clean(cells[0]) == "C":
                    out["coaches"][team] = _name(cells[1])[0]
                    continue
                if "players/" not in cells[1]:
                    continue
                pid = _name(cells[1])[1]
                games = re.match(r"(\d+)", clean(cells[3])) if len(cells) > 3 else None
                goals = re.match(r"(\d+)", clean(cells[4])) if len(cells) > 4 else None
                for p in out["players"]:
                    if p["team"] == team and p["player_id"] == pid:
                        p["age"] = clean(cells[2])
                        p["career_games_incl_this"] = int(games.group(1)) if games else ""
                        p["career_goals_incl_this"] = int(goals.group(1)) if goals else ""

    prog = re.search(r'<a name="prog"></a>\s*<table.*?</table>', page, re.S)
    if prog:
        quarter, seq = 0, 0
        home_team, away_team = out["teams"]
        for chunk in re.split(r"<tr\b[^>]*>", prog.group(0))[1:]:
            q = re.search(r"(?:1st|2nd|3rd|4th|Final|Extra)[^<(]*(?:quarter|time)[^<(]*\(([^)]*)\)", chunk, re.I)
            if q:
                quarter += 1
                out["quarter_lengths"].append(q.group(1).strip())
                continue
            cells = [re.split(r"</td>|</tr>|</table>", c)[0] for c in re.split(r"<td\b[^>]*>", chunk)[1:]]
            if len(cells) != 5 or not quarter:
                continue
            side = 0 if clean(cells[0]) else 4
            text = clean(cells[side])
            kind = re.search(r"\b(goal|behind)\b", text)
            if not kind or "Biggest lead" in text:
                continue
            seq += 1
            score = re.findall(r"\d+\.\d+\.\d+", re.sub(r"<[^>]+>", "", cells[2]))
            rushed = text.lower().startswith("rushed")
            out["events"].append(dict(
                quarter=quarter, seq=seq, time_in_quarter=clean(cells[1 if side == 0 else 3]),
                team=home_team if side == 0 else away_team,
                player="" if rushed else text[:kind.start()].strip(),
                kind="rushed behind" if rushed else kind.group(1),
                home_score=score[0] if score else "", away_score=score[1] if len(score) > 1 else ""))
        total = re.search(r"Game time:\s*([0-9ms ]+)", clean(prog.group(0)))
        out["game_time"] = total.group(1).strip() if total else ""
    return out


def download_afltables(years=YEARS, log=print) -> dict:
    f = Fetcher(RAW, DATASET, delay=DELAY, index_name="url_index_afltables.json")
    done = Counter()
    try:
        for year in years:
            url = at_season_url(year)
            page = f.text(url)
            if not page:
                log(f"afltables {year}: season page not available ({f.status(url)[:40]})")
                continue
            games = parse_at_season(page, url)
            log(f"afltables {year}: {len(games)} games listed")
            for i, g in enumerate(games, 1):
                if g["match_url"] and f.get(g["match_url"]) is not None:
                    done[year] += 1
                if i % 50 == 0:
                    log(f"  {year} {i}/{len(games)}")
    finally:
        f.close()
    return dict(done)


def build_afltables(f: Fetcher, years=YEARS) -> dict:
    out = {k: [] for k in ("AFL_MATCHES", "AFL_TEAM_STATS", "AFL_PLAYER_STATS", "AFL_SCORING_EVENTS")}
    coverage = []
    for year in years:
        url = at_season_url(year)
        page = f.text(url)
        if not page:
            continue
        games = parse_at_season(page, url)
        got = 0
        for g in games:
            gid = "afltables:" + g["match_url"].rsplit("/", 1)[-1][:-5] if g["match_url"] else \
                f"afltables:{g['date']}:{g['home']}:{g['away']}"
            body = f.text(g["match_url"]) if g["match_url"] else None
            m = parse_at_match(body) if body else None
            got += bool(m)
            base = dict(competition=AFL, season=str(year), game_id=gid, date=g["date"])
            tail = dict(source=AT_SOURCE, source_url=g["match_url"] if m else url)
            phase = "finals" if g["round"] in FINALS else "home_and_away"
            row = dict(base, round=g["round"], phase=phase, time_local=g["time_local"], home_team=g["home"],
                       away_team=g["away"], venue=g["venue"], crowd=g["crowd"],
                       **quarter_fields("home", g["home_q"]), **quarter_fields("away", g["away_q"]))
            row.update(field_umpires="; ".join(m["umpires"]) if m else "",
                       home_coach=m["coaches"].get(g["home"], "") if m else "",
                       away_coach=m["coaches"].get(g["away"], "") if m else "",
                       quarter_lengths="; ".join(m["quarter_lengths"]) if m else "",
                       game_time=m.get("game_time", "") if m else "", **tail)
            out["AFL_MATCHES"].append(row)
            if not m:
                continue
            for team, totals in m["team_totals"].items():
                home = team == g["home"]
                out["AFL_TEAM_STATS"].append(dict(base, team=team, opponent=g["away"] if home else g["home"],
                                                  side="home" if home else "away", **totals,
                                                  rushed_behinds=m["rushed"].get(team, 0), **tail))
            for p in m["players"]:
                home = p["team"] == g["home"]
                out["AFL_PLAYER_STATS"].append(dict(base, opponent=g["away"] if home else g["home"],
                                                    side="home" if home else "away", **p, **tail))
            for e in m["events"]:
                out["AFL_SCORING_EVENTS"].append(dict(base, **e, **tail))
        for table, n_games in (("AFL_MATCHES", len([r for r in out["AFL_MATCHES"] if r["season"] == str(year)])),
                               ("AFL_TEAM_STATS", got), ("AFL_PLAYER_STATS", got), ("AFL_SCORING_EVENTS", got)):
            coverage.append(dict(competition=AFL, season=str(year), table=table,
                                 rows=sum(1 for r in out[table] if r["season"] == str(year)),
                                 games_expected=len(games), games_found=n_games,
                                 note="expected = games on the afltables season page (home-and-away and finals only)"))
    return dict(tables=out, coverage=coverage)


# ------------------------------------------------------------------ WAFL FootyFacts
WF = "https://www.waflfootyfacts.net/season/games"
WF_SOURCE = "waflfootyfacts.net"
WAFL = "Australian Football/WAFL"
WF_STATS = {"D": "disposals", "K": "kicks", "HB": "handballs", "M": "marks", "T": "tackles", "HO": "hitouts",
            "I50": "inside_50s", "FF": "frees_for", "FA": "frees_against", "G": "goals", "B": "behinds",
            "GP": "wafl_games_incl_this"}
WF_TEAM = {"Inside 50's": "inside_50s", "Disposals": "disposals", "Kicks": "kicks", "Handballs": "handballs",
           "Marks": "marks", "Hit Outs": "hitouts", "Tackles": "tackles", "Frees For": "frees_for",
           "Frees Against": "frees_against", "Scoring Shots": "scoring_shots"}


def wf_season_url(year: int) -> str:
    return f"{WF}/results.php?Season={year}"


def wf_game_url(game_id: str) -> str:
    return f"{WF}/stats.php?GameID={game_id}"


def parse_wf_season(page: str) -> list[dict]:
    """League games of one season (the page repeats itself for phones; each game id is kept once)."""
    games, seen, label, pending = [], set(), "", None
    for chunk in re.split(r"<tr\b[^>]*>", page):
        head = re.search(r"<th colspan=7>(.*?)</th>", chunk, re.S)
        cells = [re.split(r"</td>|</tr>|</table>", c)[0] for c in re.split(r"<td\b[^>]*>", chunk)[1:]]
        if len(cells) >= 7 or (len(cells) >= 6 and "Team=" in cells[0]):
            scores = [gb(c) for c in cells[1:-2]]
            scores = [s for s in scores if s != ("", "", "")]
            side = dict(team=clean(cells[0]), quarters=scores, points=intnum(cells[-2]), info=cells[-1])
            if "Team=" in cells[0]:
                if pending is None:
                    pending = side
                else:
                    gid = re.search(r"GameID=(\d+)", side["info"])
                    info = clean(pending["info"])
                    key = gid.group(1) if gid else f"{iso_date(info)}:{pending['team']}"
                    if key not in seen and iso_date(info):      # undated pairs are the premiership-team blocks
                        seen.add(key)
                        att = re.search(r"Att:\s*([\d,]+)", info)
                        venue = re.search(r"Venue:\s*(.*)$", info)
                        when = re.search(r"\d{4}\s+(\d{1,2}:\d{2} [AP]M)", info)
                        games.append(dict(round=label, game_id=gid.group(1) if gid else "", date=iso_date(info),
                                          time_local=when.group(1) if when else "", home=pending["team"],
                                          away=side["team"], home_q=pending["quarters"], away_q=side["quarters"],
                                          home_points=pending["points"], away_points=side["points"],
                                          crowd=intnum(att.group(1)) if att else "",
                                          venue=venue.group(1).strip() if venue else ""))
                    pending = None
        if head:                     # a round header follows the previous table's last row
            text = clean(head.group(1))
            if re.match(r"Round|.*Final", text):
                label, pending = text, None
    return games


def parse_wf_game(page: str) -> dict:
    """Both player tables (home first) and the team-statistics panel."""
    out = dict(players=[[], []], team={})
    start = page.find('id="_page_1"')
    tables = re.findall(r"<table class=w3-table-all-sortable-50 align=(?:left|right)>(.*?)</table>", page[start:], re.S)
    for side, table in enumerate(tables[:2]):
        header = [clean(x) for x in re.findall(r"<th\b[^>]*>(.*?)</th>", table, re.S)]
        body = table.split("<tfoot>")[0]
        for cells in rows_of(body):
            if len(cells) != len(header) or "PlayerID=" not in cells[1]:
                continue
            row = dict(zip(header, cells))
            name = clean(re.sub(r"<sup>.*?</sup>", "", row["Player"], flags=re.S))
            if "," in name:
                last, first = [x.strip() for x in name.split(",", 1)]
                name = f"{first} {last.title() if last.isupper() else last}"
            afl = clean((re.search(r"<sup>(.*?)</sup>", row["Player"], re.S) or [None, ""])[1])
            out["players"][side].append(dict(
                jumper=clean(row.get("#", "")), player=name,
                player_id=re.search(r"PlayerID=(\d+)", row["Player"]).group(1), afl_listed_club=afl,
                **{v: intnum(row.get(k, "")) for k, v in WF_STATS.items()}))
    panel = page.find('id="_page_4"')
    if panel >= 0:
        for left, label, right in re.findall(
                r"<td[^>]*>\s*<strong>([^<]*)</strong>\s*</td>\s*<td[^>]*>\s*<strong>([^<]*)</strong>(?:<br\s*/?>)?\s*</td>\s*"
                r"<td[^>]*>\s*<strong>([^<]*)</strong>", page[panel:], re.S):
            key = WF_TEAM.get(html.unescape(label).strip())
            if key and key not in out["team"]:
                out["team"][key] = (intnum(left), intnum(right))
    return out


def download_waflff(years=YEARS, log=print) -> dict:
    f = Fetcher(RAW, DATASET, delay=DELAY, index_name="url_index_waflff.json")
    done = Counter()
    try:
        for year in years:
            page = f.text(wf_season_url(year))
            if not page:
                log(f"waflff {year}: season page not available")
                continue
            games = parse_wf_season(page)
            log(f"waflff {year}: {len(games)} games listed")
            for g in games:
                if g["game_id"] and f.get(wf_game_url(g["game_id"])) is not None:
                    done[year] += 1
    finally:
        f.close()
    return dict(done)


def build_waflff(f: Fetcher, years=YEARS) -> dict:
    out = {k: [] for k in ("WAFL_MATCHES", "WAFL_TEAM_STATS", "WAFL_PLAYER_STATS")}
    coverage = []
    for year in years:
        page = f.text(wf_season_url(year))
        if not page:
            continue
        games = parse_wf_season(page)
        for g in games:
            url = wf_game_url(g["game_id"]) if g["game_id"] else wf_season_url(year)
            gid = f"waflff:{g['game_id']}" if g["game_id"] else f"waflff:{g['date']}:{g['home']}"
            body = f.text(url) if g["game_id"] else None
            base = dict(competition=WAFL, season=str(year), game_id=gid, date=g["date"])
            tail = dict(source=WF_SOURCE, source_url=url if body else wf_season_url(year))
            out["WAFL_MATCHES"].append(dict(
                base, round=g["round"], phase="finals" if "Final" in g["round"] else "home_and_away",
                time_local=g["time_local"], home_team=g["home"], away_team=g["away"], venue=g["venue"],
                crowd=g["crowd"], **quarter_fields("home", g["home_q"]), **quarter_fields("away", g["away_q"]), **tail))
            if not body:
                continue
            parsed = parse_wf_game(body)
            for side, team, other in ((0, g["home"], g["away"]), (1, g["away"], g["home"])):
                label = "home" if side == 0 else "away"
                players = parsed["players"][side]
                if not any((p["disposals"] or 0) > 0 or (p["goals"] or 0) > 0 for p in players):
                    stats_note = "team list only (no statistics published)"
                else:
                    stats_note = ""
                if parsed["team"] and not stats_note:
                    out["WAFL_TEAM_STATS"].append(dict(base, team=team, opponent=other, side=label,
                                                       **{k: v[side] for k, v in parsed["team"].items()}, **tail))
                for p in players:
                    out["WAFL_PLAYER_STATS"].append(dict(base, team=team, opponent=other, side=label, **p,
                                                         note=stats_note, **tail))
        n = len(games)
        for table in out:
            rows = [r for r in out[table] if r["season"] == str(year)]
            coverage.append(dict(competition=WAFL, season=str(year), table=table, rows=len(rows), games_expected=n,
                                 games_found=len({r["game_id"] for r in rows}),
                                 note="expected = league games on the season results page (no preseason, no reserves)"))
    return dict(tables=out, coverage=coverage)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=("afltables", "waflff", "wiki", "build"))
    ap.add_argument("--years", default=",".join(map(str, YEARS)))
    a = ap.parse_args(argv)
    years = tuple(int(x) for x in a.years.split(",") if x)
    if a.command == "afltables":
        print(download_afltables(years, log=lambda s: print(s, flush=True)))
    elif a.command == "waflff":
        print(download_waflff(years, log=lambda s: print(s, flush=True)))
    elif a.command == "wiki":
        print(download_wiki(log=lambda s: print(s, flush=True)))
    elif a.command == "build":
        build(years)


# ------------------------------------------------------------------ Wikipedia: download queue
WIKI = "https://en.wikipedia.org/wiki/"
WIKI_LOCK = (Path.home() / "sports_private_data/WIKI.lock")
WIKI_MAIN = ("AFL_Women%27s", "Victorian_Football_League", "VFL_Women%27s", "South_Australian_National_Football_League",
             "SANFL_Women%27s_League", "West_Australian_Football_League", "WAFL_Women%27s", "Talent_League",
             "Tasmanian_State_League", "Queensland_Australian_Football_League", "Northern_Territory_Football_League",
             "Australian_Football_International_Cup")
WIKI_SEEDS = tuple(f"{y}_{stem}" for y in (2026, 2025, 2024, 2023, 2022, 2021) for stem in (
    "AFL_season", "AFL_Women%27s_season", "VFL_season", "VFL_Women%27s_season", "SANFL_season", "WAFL_season"))
WIKI_SEASON = re.compile(
    r"^20(?:2[1-6])(?:–\d\d)?_(?:AFL|AFL_Women's|AFLW|VFL|VFL_Women's|VFLW|SANFL|SANFL_Women's|SANFL_Women's_League|SANFLW|"
    r"WAFL|WAFL_Women's|WAFLW|Talent_League|Coates_Talent_League|NAB_League|NAB_League_Boys|NAB_League_Girls|"
    r"Talent_League_Boys|Talent_League_Girls|TSL|Tasmanian_State_League|Tasmanian_football|SFL|QAFL|QAFLW|NTFL|"
    r"AFL_pre-season_competition|AFL_pre-season)(?:_season(?:_(?:6|7|Boys|Girls))?)?(?:_\(.*\))?$", re.I)


def wiki_title(href: str) -> str:
    """One spelling per article, percent-encoded as the fetcher needs it."""
    return urllib.parse.quote(urllib.parse.unquote(href), safe="_-.(),")


def wiki_links(page: str) -> set[str]:
    """Season article titles of the wanted competitions linked from one page."""
    return {wiki_title(t) for t in re.findall(r'href="(?:https://en\.wikipedia\.org)?/wiki/([^"#?]+)"', page)
            if WIKI_SEASON.match(urllib.parse.unquote(t))}


def season_stats_running() -> bool:
    cmd = ["powershell", "-NoProfile", "-Command",
           "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ForEach-Object { $_.CommandLine }"]
    return "ml.bulk.season_stats download" in subprocess.run(cmd, capture_output=True, text=True).stdout


def take_wiki_lock(wait_minutes: float, log=print) -> bool:
    deadline = time.time() + wait_minutes * 60
    while True:
        if not season_stats_running():
            try:
                with open(WIKI_LOCK, "x", encoding="utf-8") as fh:
                    fh.write(f"private_afl pid {os.getpid()}\n")
                return True
            except FileExistsError:
                pass
        if time.time() > deadline:
            return False
        time.sleep(30)


def download_wiki(wait_minutes: float = 240, log=print) -> dict:
    if not take_wiki_lock(wait_minutes, log):
        log("wikipedia: queue never became free; nothing requested")
        return {}
    try:
        log("wikipedia: lock taken")
        f = Fetcher(RAW, DATASET, delay=DELAY, index_name="url_index_wiki.json")
        queue = list(dict.fromkeys(WIKI_MAIN + WIKI_SEEDS))
        seen, got = set(queue), []
        try:
            while queue and len(seen) <= 400:
                title = queue.pop(0)
                page = f.text(WIKI + title)
                if page is None:
                    continue
                got.append(title)
                for link in sorted(wiki_links(page)):
                    if link not in seen:
                        seen.add(link)
                        queue.append(link)
        finally:
            f.close()
        log(f"wikipedia: {len(got)} pages read")
        return dict(pages=len(got))
    finally:
        WIKI_LOCK.unlink(missing_ok=True)


# ------------------------------------------------------------------ Wikipedia: season articles
WIKI_SOURCE = "en.wikipedia.org (CC BY-SA 4.0)"
WIKI_COMPS = (("AFL_Women's", "AFLW"), ("AFLW", "AFLW"), ("AFL", "AFL"), ("VFL_Women's", "VFLW"), ("VFLW", "VFLW"),
              ("VFL", "VFL"), ("SANFL_Women's_League", "SANFLW"), ("SANFL_Women's", "SANFLW"), ("SANFLW", "SANFLW"),
              ("SANFL", "SANFL"), ("WAFL_Women's", "WAFLW"), ("WAFLW", "WAFLW"), ("WAFL", "WAFL"), ("TSL", "TSL"),
              ("QAFLW", "QAFLW"), ("QAFL", "QAFL"), ("NTFL", "NTFL"), ("Talent_League", "Talent League"))
RESULT_WORD = re.compile(r"^(def\.|def\. by|def|def by|drew|drew with|drew to|d\.|vs\.?|v\.?)$", re.I)
TEAM_SCORE = re.compile(r"^(.*?)\s*(\d+)\.\s?(\d+)(?:\s*\(|\s+)\s*(\d+)\s*\)?\s*$")   # tolerates a lost bracket
MONTH_NAMES = {m: i for i, m in enumerate("january february march april may june july august september october november "
                                          "december".split(), 1)}


def wiki_page_meta(title: str) -> dict | None:
    """('AFL_Women\\'s', season) from a season article title; None for any other article."""
    m = re.match(r"^(20\d\d)(?:–(\d\d))?_(.+?)_season(?:_(6|7))?$", title)
    if not m:
        return None
    comp = dict(WIKI_COMPS).get(m.group(3))
    if not comp:
        return None
    season = m.group(1) + (f"-{m.group(2)}" if m.group(2) else "") + (f" (season {m.group(4)})" if m.group(4) else "")
    return dict(competition=f"Australian Football/{comp}", season=season, year=int(m.group(1)), split=bool(m.group(2)))


def wiki_date(text: str, year: int, split: bool) -> str:
    low = text.lower()
    names = {k[:3]: v for k, v in MONTH_NAMES.items()}
    month_re = r"(" + "|".join(names) + r")[a-z]*\b"
    m = re.search(r"\b(\d{1,2}),?\s+" + month_re + r"(?:\s+(20\d\d))?", low)
    if m:
        day, month, explicit = int(m.group(1)), names[m.group(2)], m.group(3)
    else:
        m = re.search(r"\b" + month_re + r"\s+(\d{1,2})\b(?:,?\s+(20\d\d))?", low)
        if not m:
            return ""
        day, month, explicit = int(m.group(2)), names[m.group(1)], m.group(3)
    y = int(explicit) if explicit else year + (1 if split and month < 7 else 0)
    try:
        return date(y, month, day).isoformat()
    except ValueError:
        return ""


def _cell(text: str) -> str:
    return re.sub(r"\s*\[\s*[^\]]{0,20}\]", "", clean(re.sub(r"(?s)<style.*?</style>", "", text))).strip()


def parse_wiki_season(page: str, year: int, split: bool = False) -> list[dict]:
    """Match rows 'date | A g.b (p) | def. | B g.b (p) | venue (crowd: n)', with the quarter row that may follow."""
    out, section, sub, label = [], "", "", ""
    for token in re.findall(r"<h[234]\b[^>]*>.*?</h[234]>|<tr\b.*?</tr>", page, re.S):
        if token.startswith("<h"):
            text = _cell(token).replace("[ edit ]", "").strip()
            if token.startswith("<h2"):
                section, sub = text, ""
            else:
                sub = text
            label = ""
            continue
        cells = [_cell(x) for x in re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", token, re.S)]
        full = [c for c in cells if c]
        if len(full) == 1 and re.match(r"^(Round \d+|Opening Round|Week \d+|.*(?:Grand Final|Semi.?finals?|Qualifying.*|"
                                       r"Elimination.*|Preliminary.*))$", full[0], re.I) and len(full[0]) < 50:
            label = full[0]
            continue
        if any(c.startswith("Q1") for c in cells) and out:
            sides = [re.findall(r"(\d+)\.(\d+) \((\d+)\)", c) for c in cells]
            sides = [[(int(g), int(b), int(p)) for g, b, p in s] for s in sides if len(s) >= 4]
            if len(sides) == 2:
                last = out[-1]
                known = last["home_q"][-1:] and last["away_q"][-1:]
                if not known or (last["home_q"][-1][2], last["away_q"][-1][2]) == (sides[0][-1][2], sides[1][-1][2]):
                    last["home_q"], last["away_q"] = sides[0], sides[1]
                    umps = re.search(r"(?:Field umpires|Umpires)\s*:\s*(.*?)(?=\s+[A-Z][\w.' ]{2,40}:|$)", " ".join(cells))
                    if umps:
                        last["umpires"] = re.sub(r"\s+,", ",", umps.group(1)).strip()
            continue
        for i in range(1, len(cells) - 1):
            if not RESULT_WORD.match(cells[i]):
                continue
            home, away = TEAM_SCORE.match(cells[i - 1]), TEAM_SCORE.match(cells[i + 1])
            when = cells[i - 2] if i >= 2 else ""
            summary = not home and not away and ("final" in label.lower() or "final" in f"{section} {sub}".lower()) \
                and wiki_date(when, year, split)
            if not (home and away) and not summary:
                continue
            if cells[i].lower().startswith("v") and not (home and away):
                continue
            where = cells[i + 2] if len(cells) > i + 2 else ""
            crowd = re.search(r"\(\s*crowd\s*:?\s*([\d,]+)[^)]*\)", where, re.I)
            heading = f"{section} / {sub}".strip(" /")
            if re.search(r"representative|state of origin|\bvs?\b|all.stars", heading, re.I):
                phase = "representative"
            elif re.search(r"pre-?season|practice|community series", heading, re.I):
                phase = "preseason"
            elif re.search(r"final", heading, re.I) or re.search(r"final", label, re.I):
                phase = "finals"
            else:
                phase = "home_and_away"
            out.append(dict(
                section=heading, round=label or sub, phase=phase, date=wiki_date(when, year, split), when=when,
                home=home.group(1).strip() if home else cells[i - 1], away=away.group(1).strip() if away else cells[i + 1],
                home_q=[(int(home.group(2)), int(home.group(3)), int(home.group(4)))] if home else [],
                away_q=[(int(away.group(2)), int(away.group(3)), int(away.group(4)))] if away else [],
                venue=re.sub(r"\(\s*crowd.*$", "", where, flags=re.I).strip(),
                crowd=intnum(crowd.group(1)) if crowd else "", umpires=""))
            break
    return [m for m in out if m["home_q"] and m["away_q"]]


def parse_talent_premiers(page: str) -> list[dict]:
    """Grand-final rows of the Talent League premiers table: year | premier | score - score | runner-up | venue."""
    out = []
    for token in re.findall(r"<tr\b.*?</tr>", page, re.S):
        cells = [_cell(x) for x in re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", token, re.S)]
        if len(cells) < 5 or not re.fullmatch(r"202\d", cells[0]):
            continue
        score = re.fullmatch(r"(\d+)\.(\d+) \((\d+)\)\s*[–-]\s*(\d+)\.(\d+) \((\d+)\)", cells[2])
        if score:
            n = [int(x) for x in score.groups()]
            out.append(dict(season=cells[0], home=cells[1], away=cells[3], venue=cells[4], home_q=[tuple(n[:3])],
                            away_q=[tuple(n[3:])]))
    return out


def build_wiki(f: Fetcher, years=YEARS) -> dict:
    index = {u: s for u, s in f.index.items() if u.startswith(WIKI)}
    rows, coverage, seen = [], [], set()

    def add(meta, url, g):
        quarters = g["home_q"], g["away_q"]
        partial = len(quarters[0]) < 4
        fields = {}
        for side, q in zip(("home", "away"), quarters):
            fields.update(quarter_fields(side, q))
            if partial:                          # only the final score is published: leave the quarter columns blank
                for k in list(fields):
                    if re.match(side + r"_(q\d|et2?)_", k):
                        fields[k] = ""
        n = len(rows) + 1
        gid = f"wiki:{meta['competition'].split('/')[-1]}:{meta['season']}:{g.get('date') or 'nodate'}:{g['home']}:{g['away']}"
        rows.append(dict(competition=meta["competition"], season=meta["season"], game_id=gid, date=g.get("date", ""),
                         section=g.get("section", ""), round=g.get("round", ""), phase=g.get("phase", "finals"),
                         when_text=g.get("when", ""), home_team=g["home"], away_team=g["away"], venue=g["venue"],
                         crowd=g.get("crowd", ""), umpires=g.get("umpires", ""), **fields,
                         score_check="" if all(6 * g_ + b_ == p_ for g_, b_, p_ in (quarters[0][-1], quarters[1][-1]))
                         else "article's goals.behinds and points disagree", source=WIKI_SOURCE,
                         source_url=url, row=n))

    for url, sha in sorted(index.items()):
        title = urllib.parse.unquote(url.split("/wiki/", 1)[1])
        page = f.text(url)
        if not page:
            continue
        canon = re.search(r'<link rel="canonical" href="([^"]+)"', page)
        real = urllib.parse.unquote(canon.group(1)).split("/wiki/", 1)[-1] if canon else title
        if real in seen:
            continue
        seen.add(real)
        if real == "Talent_League":
            for g in parse_talent_premiers(page):
                meta = dict(competition="Australian Football/Talent League", season=g.pop("season"))
                add(meta, url, dict(g, section="Premiers table", round="Grand Final", phase="finals"))
            continue
        meta = wiki_page_meta(real)
        if not meta or meta["year"] not in years:
            continue
        games = parse_wiki_season(page, meta["year"], meta["split"])
        for g in games:
            add(meta, url, g)
        phases = Counter(g["phase"] for g in games)
        note = "; ".join(f"{k} {v}" for k, v in sorted(phases.items())) or "no match rows parsed"
        if not phases.get("home_and_away"):
            note += "; the article lists no home-and-away match scores"
        coverage.append(dict(competition=meta["competition"], season=meta["season"], table="WIKI_MATCHES",
                             rows=len(games), games_expected="", games_found=len(games), note=note))
    for r in rows:
        del r["row"]
    return dict(tables={"WIKI_MATCHES": rows}, coverage=coverage)


def cross_check(tables: dict) -> list[str]:
    """Final scores of Wikipedia AFL / WAFL rows against the main source, matched on date and the two scores."""
    notes = []
    for prefix, comp in (("AFL", AFL), ("WAFL", WAFL)):
        main = {}
        for r in tables.get(f"{prefix}_MATCHES", []):
            main.setdefault((r["season"], r["date"]), []).append((r["home_points"], r["away_points"]))
        wiki = [r for r in tables.get("WIKI_MATCHES", [])
                if r["competition"] == comp and r["phase"] in ("home_and_away", "finals") and r["date"]]
        if not wiki or not main:
            continue
        same, other, absent = 0, [], 0
        for r in wiki:
            scores = main.get((r["season"], r["date"]))
            pair = (r["home_points"], r["away_points"])
            if not scores:
                absent += 1
            elif pair in scores or pair[::-1] in scores:
                same += 1
            else:
                other.append(f"{r['date']} {r['home_team']} {pair[0]}-{pair[1]} {r['away_team']}")
        notes.append(f"{prefix} second source (Wikipedia, {len(wiki)} season/finals rows): {same} agree on date and both "
                     f"scores, {len(other)} differ {other[:8]}, {absent} on a date the main source has no game")
    return notes


# ------------------------------------------------------------------ checks and records
PROVENANCE_HEAD = """# Australian rules football: private local copies (round of 8 December 2026)

Personal, non-commercial, local use only. Never commit or publish these rows or raw bodies.
Rows captured now are history, never point-in-time evidence for an earlier forecast.
No odds, prices or other models' tips are stored. Code: ml/bulk/private_afl.py (fetcher: ml.bulk_history.fetch).

## Terms relied on (read 8 December 2026)
- afltables.com: no robots.txt (404); no terms page is linked from the home page; /afl/notes.html (read) sets no condition
  on reading or copying. Unofficial hobby compilation.
- waflfootyfacts.net: no robots.txt (404); no terms page is linked; /about.php (read) sets no condition on reading or copying.
  Unofficial hobby compilation.
- Wikipedia (/wiki/ article pages only; /w/ not used): text CC BY-SA 4.0, Wikimedia Terms of Use; one request at a time.

## Notes
- AFL_PLAYER_STATS: a blank stat is a blank cell on the page (zero or not recorded). brownlow_votes are awarded after the
  season and were not knowable at match time. career_*_incl_this include the game itself.
- afltables lists the home side first; quarter columns are cumulative scores at each break (et = after extra time).
- AFL preseason games are not on afltables.
- WAFL_PLAYER_STATS rows with a note hold the team list only. WAFL_TEAM_STATS is the site's own team panel.
- WIKI_MATCHES: volunteer-edited. Rows with score_check have goals.behinds that disagree with the printed points in the
  article itself. Quarter columns are filled only where an article prints them (mostly grand finals). Some competition-seasons
  list finals only (see COVERAGE.csv). 'preseason' and 'representative' follow the article's section headings.
- waflfootyfacts.net stopped answering part-way through the 2022 pages (robots.txt unreachable, so not permission). It
  was re-checked every 15 minutes, answered once for a short while, then stopped again; nothing was fetched another way.
  WAFL 2021 and 2022 results are also in WIKI_MATCHES.
- Not held anywhere permitted: AFLW, VFL, VFLW, SANFL, SANFLW, WAFLW team and player match statistics; AFL preseason
  statistics; injuries; pre-match team selections; AFL goal/boundary umpires; AFL International Cup (none played since 2017:
  2020 and 2023 were cancelled, per the Wikipedia article read).
""".rstrip().split("\n")

SOURCE_ATTEMPTS = (
    ("https://api.squiggle.com.au/", "TERMS_NOT_MET",
     "robots ALLOWED; API page: bots 'must' set a User-Agent that 'contains a contact email'. The repository sends no contact "
     "details, so the condition cannot be met: only the documentation page was read, no data query. 'tips' never used."),
    ("https://www.afl.com.au/ (and aflapi.afl.com.au, api.afl.com.au)", "TERMS_REFUSED",
     "/terms-of-use: 'You are authorised to view ... using your web browser ... You must not otherwise reproduce ... or "
     "otherwise use any of the material'. No AFL, AFLW, VFL page or API was used for data (api.afl.com.au robots also 403)."),
    ("https://www.footywire.com/", "TERMS_UNREADABLE",
     "robots ALLOWED; /afl/footy/info?if=t answered HTTP 503 on six tries in two runs: terms unread, not used (home page only)."),
    ("https://australianfootball.com/", "RULES_UNKNOWN", "robots.txt 403: not requested."),
    ("https://www.austadiums.com/", "TERMS_REFUSED",
     "/terms section 11: 'Automated access to the site, including ... scraping, crawling, harvesting ... data mining ... is not "
     "permitted'. Only the home page and terms were read."),
    ("https://api3.sanflstats.com/", "RULES_UNKNOWN",
     "the feed sanfl.com.au's own script calls for SANFL/SANFLW matches and statistics; robots.txt 403: not requested."),
    ("https://sanfl.com.au/", "NO_DATA",
     "terms allow 'access, download, or print material ... for your personal use only' (also 'agree not to ... try to copy or "
     "imitate our online services or underlying content'); match pages are filled by script from the refused feed."),
    ("https://wafl.com.au/", "NOT_USED",
     "no terms-of-use page found (privacy policy only; wafootball.com.au/terms-* are 'Page not found'): terms unread."),
    ("https://www.vfl.com.au/", "NO_DATA", "no longer the Victorian Football League (a horse-racing blog)."),
    ("https://www.playhq.com/", "RULES_UNKNOWN", "robots.txt 403: not requested (community and state league fixtures)."),
    ("afltas.com.au, aflq.com.au, aflnt.com.au", "RULES_UNKNOWN", "robots.txt HTTP 526: not requested."),
    ("tslfootball.com.au, qafl.com.au, ntfl.com.au, coatestalentleague.com.au, thevfl.com.au, aflic.com.au",
     "RULES_UNKNOWN", "robots.txt unreachable (no such host or connection error): not requested."),
    ("https://en.wikipedia.org/wiki/", "USED", "article pages only (robots ALLOWED); CC BY-SA 4.0; one downloader under WIKI.lock."),
    ("https://afltables.com/", "USED", "robots 404 (no rules); no terms page; notes page read."),
    ("https://www.waflfootyfacts.net/", "USED_PARTLY", "robots 404, no terms page; stopped answering part-way through 2022."),
    ("https://wheeloratings.com/", "NOT_USED",
     "AFL statistics are second-hand (fitzRoy: AFL Tables, Footywire and others); the about page was read, no data taken."),
)



def run_checks(tables: dict) -> list[str]:
    """Duplicate game ids, score arithmetic, and player/rushed sums against the published score."""
    notes = []
    for name, rows in tables.items():
        if name.endswith("_MATCHES"):
            dup = [k for k, n in Counter(r["game_id"] for r in rows).items() if n > 1]
            notes.append(f"{name}: {len(rows)} games, duplicate game ids {len(dup)} {dup[:5]}")
            bad = [r["game_id"] for r in rows for s in ("home", "away")
                   if r.get(f"{s}_goals") not in ("", None) and r.get(f"{s}_behinds") not in ("", None)
                   and 6 * int(r[f"{s}_goals"]) + int(r[f"{s}_behinds"]) != int(r[f"{s}_points"])]
            notes.append(f"{name}: sides where 6*goals+behinds differs from points: {len(bad)} {bad[:5]}")
    for prefix, extra in (("AFL", True), ("WAFL", False)):
        matches = {r["game_id"]: r for r in tables.get(f"{prefix}_MATCHES", [])}
        sums: dict = {}
        for p in tables.get(f"{prefix}_PLAYER_STATS", []):
            s = sums.setdefault((p["game_id"], p["side"]), [0, 0])
            s[0] += p.get("goals") or 0
            s[1] += p.get("behinds") or 0
        rushed = {(t["game_id"], t["side"]): t.get("rushed_behinds") or 0 for t in tables.get(f"{prefix}_TEAM_STATS", [])}
        goals_bad, behinds_bad = [], []
        for (gid, side), (g, b) in sums.items():
            m = matches.get(gid)
            if not m or m.get(f"{side}_goals") in ("", None):
                continue
            if g != m[f"{side}_goals"]:
                goals_bad.append(f"{gid}/{side} {g}!={m[f'{side}_goals']}")
            if extra and b + rushed.get((gid, side), 0) != m[f"{side}_behinds"]:
                behinds_bad.append(f"{gid}/{side}")
        if sums:
            notes.append(f"{prefix}: team-games with player rows {len(sums)}; player goals differ from score in "
                         f"{len(goals_bad)} {goals_bad[:6]}")
            if extra:
                notes.append(f"{prefix}: player behinds + rushed differ from score behinds in {len(behinds_bad)} {behinds_bad[:6]}")
    return notes


def build(years=YEARS) -> None:
    f = Fetcher(RAW, DATASET, offline=True, index_name="url_index_build.json")
    tables, coverage = {}, []
    for builder in (build_afltables, build_waflff, build_wiki):
        result = builder(f, years)
        tables.update(result["tables"])
        coverage += result["coverage"]
    TABLES.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        if rows:
            write_csv(TABLES / f"{name}.csv", rows)
        print(name, len(rows))
    notes = run_checks(tables) + cross_check(tables)
    for n in notes:
        print(n)
    coverage += [
        dict(competition="Australian Football/Talent League", season="2022-2026", table="WIKI_MATCHES",
             rows=sum(1 for r in tables["WIKI_MATCHES"] if r["competition"].endswith("/Talent League")), games_expected="",
             games_found=sum(1 for r in tables["WIKI_MATCHES"] if r["competition"].endswith("/Talent League")),
             note="grand finals only (premiers table); no home-and-away source permitted"),
        dict(competition="Australian Football/AFL International Cup", season="2021-2026", table="WIKI_MATCHES", rows=0,
             games_expected=0, games_found=0, note="no tournament played: 2020 and 2023 cancelled, then on hiatus"),
    ]
    write_csv(BASE / "COVERAGE.csv", coverage,
              ["competition", "season", "table", "rows", "games_expected", "games_found", "note"])
    receipts = f.receipts()
    write_csv(BASE / "RECEIPTS.csv", receipts, ["dataset", "url", "retrieved_at", "bytes", "sha256", "cache_file"])
    attempts = [dict(url_or_host=u, status=s, note=n) for u, s, n in SOURCE_ATTEMPTS]
    attempts += [dict(url_or_host=a["url"], status=a["status"], note=f"{a.get('note', '')} {a.get('at', '')}".strip())
                 for a in f.attempts()]
    write_csv(BASE / "SOURCE_ATTEMPTS.csv", attempts, ["url_or_host", "status", "note"])
    lines = PROVENANCE_HEAD + [""] + ["## Tables"] + [f"- {k}.csv: {len(v)} rows" for k, v in tables.items()]
    lines += ["", "## Checks"] + [f"- {n}" for n in notes]
    (BASE / "PROVENANCE.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("receipts", len(receipts), "attempts", len(attempts))


if __name__ == "__main__":
    main()
