"""Preseason, exhibition and club-friendly results, 2025(-26) and 2026(-27), from English Wikipedia (CC BY-SA 4.0).

Why Wikipedia: no official or statistics site with preseason box scores is open to a script here (robots rules or the
site's own terms; see PROVENANCE.md). Team season pages publish the preseason game log.

For each league the league's season article lists the team season pages. A team page is read only if its infobox links to
that league article. Every table or match box under a heading naming pre-season, exhibition or friendlies gives one row per
game **from that team's side**, so a game between two listed teams appears twice. ``raw`` keeps every published column.

    python -m ml.bulk.preseason --cache ~/sports_bulk_cache/preseason download
    python -m ml.bulk.preseason --cache ~/sports_bulk_cache/preseason build      # offline

Captured today means known today: these rows are history, never point-in-time evidence for an earlier forecast.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
import json
import re
import urllib.parse
from collections import Counter
from pathlib import Path

from ml.bulk.basketball import Getter, _Tables, _wt_plain
from ml.bulk_history import _write

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "research" / "bulk_history" / "preseason" / "v30.1"
DEFAULT_CACHE = (Path.home() / "sports_bulk_cache/preseason")
WIKI = "https://en.wikipedia.org/wiki/"
DASH = "\u2013"
SPLIT = (f"2025{DASH}26", f"2026{DASH}27")          # seasons that span two calendar years
YEAR = ("2025", "2026")

# competition -> (season labels, league article title pattern)
LEAGUES = {
    "Basketball/NBA": (SPLIT, "{s} NBA season"),
    "Basketball/WNBA": (YEAR, "{s} WNBA season"),
    "Basketball/NBL": (SPLIT, "{s} NBL season"),
    "Ice Hockey/NHL": (SPLIT, "{s} NHL season"),
    "American Football/NFL": (YEAR, "{s} NFL season"),
    "American Football/CFL": (YEAR, "{s} CFL season"),
    "Soccer/Premier League": (SPLIT, "{s} Premier League"),
    "Soccer/La Liga": (SPLIT, "{s} La Liga"),
    "Soccer/Bundesliga": (SPLIT, "{s} Bundesliga"),
    "Soccer/Serie A": (SPLIT, "{s} Serie A"),
    "Soccer/Ligue 1": (SPLIT, "{s} Ligue 1"),
}
SECTION = re.compile(r"pre[- ]?season|exhibition|friendl", re.I)
NOT_GAMES = re.compile(r"roster|transfer|statistic|signing|kit\b|standings|draft|transaction|movement|addition|departure|trade"
                       r"|free agen|injur", re.I)
PRICE = re.compile(r"odds|spread|moneyline|over/under|\bline\b|\bats\b|handicap|price", re.I)
MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
SCORE = re.compile(r"(\d{1,3})\s*[\u2013\u2212-]\s*(\d{1,3})")
FIELDS = ("competition", "season", "team", "section", "date", "opponent", "home_away", "result", "score_text", "home_team",
          "away_team", "venue", "attendance", "raw", "source", "source_url")


def wurl(title: str) -> str:
    return WIKI + urllib.parse.quote(title.replace(" ", "_"), safe="()_,'.-")


def team_links(page: str, label: str, league_title: str) -> list[str]:
    """Titles linked from the league article that look like '<label> <team> season'."""
    out = set()
    for href in re.findall(r'href="(?:https://en\.wikipedia\.org)?/wiki/([^"#?]+)"', page):
        title = urllib.parse.unquote(html.unescape(href)).replace("_", " ")
        if title.startswith(label + " ") and title.endswith(" season") and title != league_title:
            name = title[len(label) + 1:-len(" season")]
            if not re.search(r"\b(NBA|WNBA|NHL|NFL|CFL|NBL|League|Cup|Liga|Bundesliga|Serie|Ligue|Championship)\b", name):
                out.add(title)
    return sorted(out)


def infobox(page: str) -> str:
    m = re.search(r'<table class="infobox.*?</table>', page, re.S)
    return m.group(0) if m else ""


def links_to(page: str, league_title: str) -> bool:
    want = league_title.replace(" ", "_")
    return any(urllib.parse.unquote(h) == want for h in re.findall(r'/wiki/([^"#?]+)', page))


class SectionTables(_Tables):
    """The shared table reader, with each table's heading given as the whole h2 > h3 > h4 path."""

    def __init__(self):
        super().__init__()
        self.path = {}

    def handle_endtag(self, tag):
        closing = tag in ("h2", "h3", "h4") and self.in_h
        super().handle_endtag(tag)
        if closing:
            level = int(tag[1])
            self.path = {k: v for k, v in self.path.items() if k < level}
            self.path[level] = self.heading
            self.heading = " > ".join(self.path[k] for k in sorted(self.path))


def iso(text: str, label: str) -> str:
    """'October 4', '4 October 2025', 'Aug 9' -> ISO date; a missing year comes from the season label."""
    t = text.lower()
    m = (re.search(r"\b([a-z]{3})[a-z]*\.?\s+(\d{1,2})\b(?:,?\s*(\d{4}))?", t)
         or re.search(r"\b(\d{1,2})\s+([a-z]{3})[a-z]*\.?(?:\s+(\d{4}))?", t))
    if not m:
        return ""
    a, b, year = m.groups()
    mon, day = (MONTHS.get(b), int(a)) if a.isdigit() else (MONTHS.get(a), int(b))
    if not mon:
        return ""
    if not year:
        start = int(label[:4])
        year = start if len(label) == 4 or mon >= 6 else start + 1
    try:
        return dt.date(int(year), mon, day).isoformat()
    except ValueError:
        return ""


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def table_rows(table: dict, label: str) -> list[dict]:
    grid = [[_clean(c["text"]) for c in row] for row in table["grid"] if row]
    head_at = next((i for i, r in enumerate(grid[:4]) if any(c.lower().startswith("date") for c in r)), None)
    if head_at is None:
        return []
    while head_at + 1 < len(grid) and any(c.lower() == "date" for c in grid[head_at + 1]):
        head_at += 1
    head = grid[head_at]
    out = []
    for r in grid[head_at + 1:]:
        if len(r) != len(head) or len(set(r)) < 3:
            continue
        raw = {}
        for h, v in zip(head, r):
            if h and not PRICE.search(h):
                key = h if h not in raw else f"{h} 2"
                raw[key] = v
        low = {k.lower(): v for k, v in raw.items()}

        def pick(*words):
            return next((v for k, v in low.items() if any(w in k for w in words)), "")

        date = iso(pick("date"), label)
        if not date:
            continue
        home, away = low.get("home", low.get("home team", "")), low.get("visitor", low.get("away", low.get("road team", "")))
        opp = pick("opponent") or ("" if home else pick("team"))
        side = "away" if re.match(r"(@|at\s)", opp) else ("home" if re.match(r"(vs\.?|v\.)\s", opp) else "")
        opp = re.sub(r"^(@|at\s|vs\.?\s|v\.\s)\s*", "", opp)
        scoreish = " ".join(v for k, v in low.items() if re.search(r"score|result|^final", k))
        letter = re.search(r"\b([WLTD])\b", scoreish)
        out.append(dict(date=date, opponent=opp, home_away=side, result=letter.group(1) if letter else "",
                        score_text=_clean(scoreish), home_team=home, away_team=away,
                        venue=pick("location", "venue", "stadium", "arena", "ground"), attendance=pick("attendance", "crowd"),
                        raw=json.dumps(raw, ensure_ascii=False)))
    return out


def _plain(wikitext: str) -> str:
    """Wikitext of one template value as text; goal and card templates keep their minutes."""
    t = re.sub(r"\{\{\s*(goal|yel|sent off|pengoal|owngoal)\s*\|([^{}]*)\}\}", r"(\1 \2)", wikitext, flags=re.I)
    t = re.sub(r"\n\s*\*", "; ", t)
    return _clean(_wt_plain(t)).strip("*; ")


def match_boxes(page: str, label: str) -> list[dict]:
    """Soccer match boxes under a preseason or friendlies heading, read from the template parameters Wikipedia keeps in
    each box's ``data-mw`` attribute (date, teams, score, scorers with minutes, stadium, attendance, referee)."""
    out = []
    marks = [(m.start(), int(m.group(1)), _clean(re.sub(r"<[^>]+>", "", html.unescape(m.group(2)))))
             for m in re.finditer(r"<h([234])[^>]*>(.*?)</h\1>", page, re.S)]
    for m in re.finditer(r"data-mw='(\{[^']*)'", page):
        if "ootball" not in m.group(1)[:400]:
            continue
        try:
            parts = json.loads(html.unescape(m.group(1))).get("parts", [])
        except ValueError:
            continue
        path = {}
        for pos, level, text in marks:
            if pos > m.start():
                break
            path = {k: v for k, v in path.items() if k < level}
            path[level] = text
        section = " > ".join(path[k] for k in sorted(path))
        if not SECTION.search(section):
            continue
        for part in parts:
            tpl = part.get("template") if isinstance(part, dict) else None
            if not tpl or not re.search(r"football ?box", tpl.get("target", {}).get("wt", ""), re.I):
                continue
            raw = {k.strip(): _plain(v.get("wt", "")) for k, v in tpl.get("params", {}).items()
                   if not PRICE.search(k) and k.strip() != "report" and v.get("wt", "").strip()}
            date = iso(re.sub(r"\{\{[^|{}]*date\|(\d{4})\|(\d+)\|(\d+).*?\}\}",
                              lambda d: f"{int(d[3])} {list(MONTHS)[int(d[2]) - 1]} {d[1]}",
                              tpl["params"].get("date", {}).get("wt", ""), flags=re.I), label)
            home, away = raw.get("team1", ""), raw.get("team2", "")
            if date and (home or away):
                result = raw.get("result", "")
                out.append(dict(section=section, date=date, opponent="", home_away="",
                                result=result if result in ("W", "L", "D") else "", score_text=raw.get("score", ""),
                                home_team=home, away_team=away, venue=raw.get("stadium", ""),
                                attendance=raw.get("attendance", ""), raw=json.dumps(raw, ensure_ascii=False)))
    return out


def parse_team_page(page: str, comp: str, label: str, title: str, url: str) -> list[dict]:
    team = title[len(label) + 1:-len(" season")]
    p = SectionTables()
    p.feed(page)
    found = []
    for table in p.tables:
        if SECTION.search(table["heading"]) and not NOT_GAMES.search(table["heading"]):
            found += [dict(r, section=table["heading"]) for r in table_rows(table, label)]
    found += match_boxes(page, label)
    return [dict(r, competition=comp, season=label.replace(DASH, "-"), team=team, source="Wikipedia (CC BY-SA 4.0)",
                 source_url=url) for r in found]


def walk(g: Getter, log=print):
    """(competition, label, title, url, page) for every team season page the cache or the network gives."""
    for comp, (labels, pattern) in LEAGUES.items():
        for label in labels:
            league = pattern.format(s=label)
            raw = g.get(wurl(league), "preseason/wikipedia")
            if raw is None:
                log(f"NO LEAGUE PAGE {comp} {label}")
                continue
            titles = team_links(raw.decode("utf-8", "replace"), label, league)
            pages = {}
            for title in titles:
                body = g.get(wurl(title), "preseason/wikipedia")
                if body is not None:
                    pages[title] = body.decode("utf-8", "replace")
            own = [t for t, p in pages.items() if links_to(infobox(p), league)]      # the page's own league
            if not own:                                  # NFL, CFL: the infobox names no league article
                own = [t for t, p in pages.items() if links_to(p, league)]
            for title in own:
                yield comp, label, title, wurl(title), pages[title]
            used = len(own)
            log(f"{comp} {label}: {used} team pages of {len(titles)} candidates")


def build(g: Getter, out: Path = OUT) -> dict:
    rows, pages = [], Counter()
    with_games = Counter()
    for comp, label, title, url, page in walk(g, log=lambda s: None):
        got = parse_team_page(page, comp, label, title, url)
        key = (comp, label.replace(DASH, "-"))
        pages[key] += 1
        with_games[key] += bool(got)
        rows += got
    seen, unique = set(), []
    for r in rows:
        k = (r["competition"], r["season"], r["team"], r["date"], r["opponent"], r["home_team"], r["away_team"])
        if k not in seen:
            seen.add(k)
            unique.append(r)
    unique.sort(key=lambda r: (r["competition"], r["season"], r["team"], r["date"]))
    _write(out / "PRESEASON_TEAM_GAMES.csv", FIELDS, unique)
    n = Counter((r["competition"], r["season"]) for r in unique)
    scored = Counter((r["competition"], r["season"]) for r in unique if SCORE.search(r["score_text"]))
    _write(out / "COVERAGE.csv", ("competition", "season", "team_pages_read", "team_pages_with_preseason", "rows", "rows_with_score"),
           [dict(competition=c, season=s, team_pages_read=pages[(c, s)], team_pages_with_preseason=with_games[(c, s)],
                 rows=n[(c, s)], rows_with_score=scored[(c, s)]) for c, s in sorted(pages)])
    receipts = g.cache / "receipts.jsonl"
    if receipts.exists():
        recs = [json.loads(line) for line in receipts.read_text("utf-8").splitlines() if line.startswith("{")]
        _write(out / "RECEIPTS.csv", ("dataset", "url", "retrieved_at", "bytes", "sha256", "cache_file"), recs)
    return dict(rows=len(unique), team_pages=sum(pages.values()), by={f"{c} {s}": n[(c, s)] for c, s in sorted(pages)})


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    ap.add_argument("step", choices=("download", "build"))
    a = ap.parse_args(argv)
    if a.step == "download":
        g = Getter(a.cache)
        n = sum(1 for _ in walk(g))
        print(f"DONE team pages {n}, new downloads {g.new}")
    else:
        print(json.dumps(build(Getter(a.cache, offline=True)), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
