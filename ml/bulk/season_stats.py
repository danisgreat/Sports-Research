"""Basic season totals per player and per team, from English Wikipedia (CC BY-SA 4.0): the building blocks.

Team season pages give player tables (appearances, goals, points, minutes, batting, pitching, ...); league season articles
give team tables (standings, scoring for and against). Every number becomes one row
``competition, season, team, section, player, stat, value`` so later statistics can be built by pivoting.

    python -m ml.bulk.season_stats --cache ~/sports_bulk_cache/preseason download     # newest seasons first
    python -m ml.bulk.season_stats --cache ~/sports_bulk_cache/preseason build        # offline

The cache is shared with ``ml.bulk.preseason`` so a page is never fetched twice. Values are as published, not recomputed
and not checked against a second source. Captured today means known today.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from ml.bulk.basketball import Getter
from ml.bulk.preseason import DASH, DEFAULT_CACHE, PRICE, SectionTables, _clean, infobox, links_to, team_links, wurl
from ml.bulk_history import _write

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "research" / "bulk_history" / "season_stats" / "v30.1"
YEARS = (2026, 2025, 2024, 2023, 2022, 2021)

# competition -> (True when the season spans two years, league article title)
LEAGUES = {
    "Basketball/NBA": (True, "{s} NBA season"), "Basketball/WNBA": (False, "{s} WNBA season"),
    "Basketball/NBL": (True, "{s} NBL season"), "Basketball/EuroLeague": (True, "{s} EuroLeague"),
    "Basketball/EuroCup": (True, "{s} EuroCup Basketball"), "Basketball/Liga ACB": (True, "{s} ACB season"),
    "Basketball/LBA Serie A": (True, "{s} LBA season"), "Basketball/Turkish Super League": (True, "{s} Basketbol Süper Ligi"),
    "Ice Hockey/NHL": (True, "{s} NHL season"), "Ice Hockey/AHL": (True, "{s} AHL season"),
    "Ice Hockey/KHL": (True, "{s} KHL season"), "Ice Hockey/SHL": (True, "{s} SHL season"),
    "Ice Hockey/Liiga": (True, "{s} Liiga season"), "Ice Hockey/DEL": (True, "{s} DEL season"),
    "Ice Hockey/PWHL": (True, "{s} PWHL season"),
    "Baseball/MLB": (False, "{s} Major League Baseball season"), "Baseball/NPB": (False, "{s} Nippon Professional Baseball season"),
    "Baseball/KBO": (False, "{s} KBO League season"), "Baseball/CPBL": (False, "{s} Chinese Professional Baseball League season"),
    "American Football/NFL": (False, "{s} NFL season"), "American Football/CFL": (False, "{s} CFL season"),
    "American Football/UFL": (False, "{s} UFL season"),
    "Rugby League/NRL": (False, "{s} NRL season"), "Rugby League/NRLW": (False, "{s} NRL Women's season"),
    "Rugby Union/Premiership": (True, "{s} Premiership Rugby"), "Rugby Union/Top 14": (True, "{s} Top 14 season"),
    "Rugby Union/United Rugby Championship": (True, "{s} United Rugby Championship"),
    "Rugby Union/Super Rugby": (False, "{s} Super Rugby Pacific season"),
    "Soccer/Premier League": (True, "{s} Premier League"), "Soccer/La Liga": (True, "{s} La Liga"),
    "Soccer/Bundesliga": (True, "{s} Bundesliga"), "Soccer/Serie A": (True, "{s} Serie A"),
    "Soccer/Ligue 1": (True, "{s} Ligue 1"), "Soccer/EFL Championship": (True, "{s} EFL Championship"),
    "Soccer/Eredivisie": (True, "{s} Eredivisie"), "Soccer/Primeira Liga": (True, "{s} Primeira Liga"),
    "Soccer/Scottish Premiership": (True, "{s} Scottish Premiership"), "Soccer/Super Lig": (True, "{s} Süper Lig"),
    "Soccer/2. Bundesliga": (True, "{s} 2. Bundesliga"), "Soccer/Segunda Division": (True, "{s} Segunda División"),
    "Soccer/Serie B": (True, "{s} Serie B"), "Soccer/Ligue 2": (True, "{s} Ligue 2"),
    "Soccer/MLS": (False, "{s} Major League Soccer season"), "Soccer/Liga MX": (True, "{s} Liga MX season"),
    "Soccer/A-League Men": (True, "{s} A-League Men"), "Soccer/Brasileirao Serie A": (False, "{s} Campeonato Brasileiro Série A"),
}
SKIP = re.compile(r"transaction|transfer|draft|contract|signing|trade|free agen|departure|addition|release|loan|schedule"
                  r"|game log|match log|results|fixtures|pre-?season|friendl|award|coaching staff|suspension", re.I)
PLAYER_COL = re.compile(r"^(player|name|skater|goaltender|goalie|pitcher|batter)s?\b", re.I)
TEAM_COL = re.compile(r"^(team|club)s?\b", re.I)
NUMBER = re.compile(r"^[+\u2212-]?(\d[\d,]*(\.\d+)?|\.\d+)%?(\s*\(\d+\))?$|^\d+:\d\d$|^[\u2013\u2014-]$")
FIELDS = ("competition", "season", "team", "section", "player", "stat", "value", "source_url")


def label(split: bool, year: int) -> str:
    return f"{year}{DASH}{str(year + 1)[2:]}" if split else str(year)


def columns_and_rows(table: dict):
    """(column names, data rows). Stacked header rows are joined, e.g. 'Premier League|Apps'."""
    grid = [row for row in table["grid"] if row]
    n = 0
    while n < len(grid) and n < 4 and all(c["th"] for c in grid[n]):
        n += 1
    if n == 0 or n >= len(grid):
        return [], []
    width = max(len(r) for r in grid[:n])
    names = []
    for i in range(width):
        parts = []
        for r in grid[:n]:
            if i < len(r):
                t = _clean(r[i]["text"])
                if t and (not parts or parts[-1] != t):
                    parts.append(t)
        names.append("|".join(parts))
    return names, [[_clean(c["text"]) for c in r] for r in grid[n:] if len(r) == width]


def stat_rows(table: dict, key_col: re.Pattern) -> list[tuple[str, str, str]]:
    """(name, stat, value) for a table with a name column and at least two mostly numeric columns."""
    if SKIP.search(table["heading"]):
        return []
    names, rows = columns_and_rows(table)
    at = next((i for i, c in enumerate(names) if key_col.search(c.split("|")[-1]) or key_col.search(c)), None)
    if at is None or not rows:
        return []
    numeric = []
    for i, c in enumerate(names):
        if i == at or not c or PRICE.search(c):
            continue
        cells = [r[i] for r in rows if r[i]]
        if cells and sum(bool(NUMBER.match(v)) for v in cells) >= 0.6 * len(cells):
            numeric.append(i)
    if len(numeric) < 2:
        return []
    out = []
    for r in rows:
        who = re.sub(r"\[[^\]]*\]|[*†‡#^]", "", r[at]).strip()
        if not who or NUMBER.match(who) or re.match(r"(total|totals|team total|opponents?)\b", who, re.I):
            continue
        out += [(who, names[i], r[i]) for i in numeric if NUMBER.match(r[i]) and not re.match(r"^[\u2013\u2014-]$", r[i])]
    return out


def tables_of(page: str) -> list[dict]:
    p = SectionTables()
    p.feed(page)
    return p.tables


def walk(g: Getter, log=print):
    """(competition, season label, kind, team, url, page): the league article first, then each team's season page."""
    for year in YEARS:
        for comp, (split, pattern) in LEAGUES.items():
            s = label(split, year)
            league = pattern.format(s=s)
            raw = g.get(wurl(league), "season_stats/wikipedia")
            if raw is None:
                log(f"NO LEAGUE PAGE {comp} {s}")
                continue
            page = raw.decode("utf-8", "replace")
            yield comp, s, "league", "", wurl(league), page
            pages = {}
            for title in team_links(page, s, league):
                body = g.get(wurl(title), "season_stats/wikipedia")
                if body is not None:
                    pages[title] = body.decode("utf-8", "replace")
            own = [t for t, p in pages.items() if links_to(infobox(p), league)]
            if not own:
                own = [t for t, p in pages.items() if links_to(p, league)]
            for title in own:
                yield comp, s, "team", title[len(s) + 1:-len(" season")], wurl(title), pages[title]
            log(f"{comp} {s}: {len(own)} team pages")


def build(g: Getter, out: Path = OUT) -> dict:
    players, teams = defaultdict(list), defaultdict(list)
    pages = Counter()
    for comp, s, kind, team, url, page in walk(g, log=lambda m: None):
        season = s.replace(DASH, "-")
        pages[(comp, season, kind)] += 1
        for table in tables_of(page):
            if kind == "team":
                for who, stat, value in stat_rows(table, PLAYER_COL):
                    players[comp].append(dict(competition=comp, season=season, team=team, section=table["heading"], player=who,
                                              stat=stat, value=value, source_url=url))
            else:
                for who, stat, value in stat_rows(table, TEAM_COL):
                    teams[comp].append(dict(competition=comp, season=season, team=who, section=table["heading"], player="",
                                            stat=stat, value=value, source_url=url))
    out.mkdir(parents=True, exist_ok=True)
    for kind, data in (("PLAYER_SEASON_STATS", players), ("TEAM_SEASON_STATS", teams)):
        for comp, rows in data.items():
            name = re.sub(r"[^A-Za-z0-9]+", "_", comp)
            for part in range(0, len(rows), 200_000):
                suffix = f"_{part // 200_000 + 1}" if len(rows) > 200_000 else ""
                _write(out / f"{kind}_{name}{suffix}.csv", FIELDS, rows[part:part + 200_000])
    cov = []
    for comp in LEAGUES:
        for season in sorted({s for c, s, _ in pages if c == comp}):
            p = [r for r in players.get(comp, []) if r["season"] == season]
            t = [r for r in teams.get(comp, []) if r["season"] == season]
            cov.append(dict(competition=comp, season=season, team_pages=pages[(comp, season, "team")],
                            teams_with_player_stats=len({r["team"] for r in p}), players=len({(r["team"], r["player"]) for r in p}),
                            player_stat_rows=len(p), teams_in_team_tables=len({r["team"] for r in t}), team_stat_rows=len(t)))
    _write(out / "COVERAGE.csv", ("competition", "season", "team_pages", "teams_with_player_stats", "players",
                                  "player_stat_rows", "teams_in_team_tables", "team_stat_rows"), cov)
    receipts = g.cache / "receipts.jsonl"
    if receipts.exists():
        recs = [json.loads(line) for line in receipts.read_text("utf-8").splitlines() if line.startswith("{")]
        _write(out / "RECEIPTS.csv", ("dataset", "url", "retrieved_at", "bytes", "sha256", "cache_file"), recs)
    return dict(player_stat_rows=sum(map(len, players.values())), team_stat_rows=sum(map(len, teams.values())),
                team_pages=sum(v for (c, s, k), v in pages.items() if k == "team"))


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    ap.add_argument("step", choices=("download", "build"))
    a = ap.parse_args(argv)
    if a.step == "download":
        g = Getter(a.cache)
        n = sum(1 for _ in walk(g))
        print(f"DONE pages {n}, new downloads {g.new}")
    else:
        print(json.dumps(build(Getter(a.cache, offline=True)), indent=1))


if __name__ == "__main__":
    main()
