"""Tennis bulk history 2021-2026 (BULK-v2, release v30.1): singles results, seeds, entry types, player bios, coaches,
seeded-player rankings and charted match statistics from permitted sources only.

    python -m ml.bulk.tennis --cache ~/sports_bulk_cache/tennis [--years 2021,...,2026] [--stage all|draws|build] [--tours ATP,WTA,W125,CH]

Every request goes through ``ml.bulk_history.fetch`` (the one checked fetcher: robots.txt for all eight AI agent names
before every request, redirects checked). Raw bodies stay in the cache folder outside the repository; a url->sha index
(``index.json`` in the cache) makes a re-run resume without re-downloading. ``--stage build`` rebuilds every CSV from the
cache with no network.

Sources (decisions recorded in research/bulk_history/tennis/v30.1/PROVENANCE.md and SOURCE_ATTEMPTS.csv):
- en.wikipedia.org/wiki/ article pages (robots ALLOWED; Wikimedia Terms of Use read at
  foundation.wikimedia.org/wiki/Policy:Terms_of_Use: text reusable under CC BY-SA 4.0; only abusive/disruptive automated
  use is barred, robots asks for friendly low-speed bots on article pages). Season pages ({year} ATP Tour, WTA Tour, ATP
  Challenger Tour, WTA 125 tournaments) give the calendar; each event's singles draw page gives the bracket, read from
  the Parsoid ``data-mw`` template parameters (seed, player link, set scores with tiebreak points). Player articles give
  the biography infobox (country, birth date, height, plays, turned pro, coach). Pages are read at least 1.5 s apart (plus the robots check before each).
  /w/ (index.php, api.php), /api/rest_v1 and Special:Export are robots-blocked and are never used; ``?action=raw`` is not
  used either (it is the robots-blocked raw-wikitext action reached by another path).
- raw.githubusercontent.com/JeffSackmann/tennis_MatchChartingProject (no rules file; still published by its author; CC
  BY-NC-SA 4.0, attribution "The Tennis Abstract Match Charting Project"): charted matches and their per-player
  Overview totals. This is the author's own crowdsourced collection, not a copy of the withdrawn tennis_atp/tennis_wta
  repositories (both still HTTP 404 on 6 Dec 2026).
Refused (never fetched another way): atptour.com (HTTP 403 to the fetcher; match-stats pages robots-blocked for AI),
wtatennis.com (terms forbid automated harvesting), tennisexplorer.com (terms page robots-blocked, so unreadable),
ultimatetennisstatistics.com and tennis-db.com archives (derived from the withdrawn Sackmann data), tennisabstract.com
player/results pages (the same withdrawn data), Slam sites (terms not readable through the fetcher), tennisstats.com,
tennistemple.com, matchstat.com, stevegtennis.com, tennis24/flashscore (terms forbid automated extraction), itftennis.com
and tennismylife.org (RULES_UNKNOWN), tennis-data.co.uk and coretennis.net (blocked for AI).
No odds, lines or prices are read or stored. Captured today means known today.
"""
from __future__ import annotations

import argparse
import csv
import html
import io
import json
import math
import re
import time
import urllib.parse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from ml.bulk_history import RECEIPT_FIELDS, ROOT, _write, fetch

OUT = ROOT / "research" / "bulk_history" / "tennis" / "v30.1"
WIKI = "https://en.wikipedia.org/wiki/"
MCP = "https://raw.githubusercontent.com/JeffSackmann/tennis_MatchChartingProject/master/"
YEARS = tuple(range(2021, 2027))
SEASON_PAGES = {  # tour key -> (Wikipedia season page pattern, competition label)
    "ATP": ("{y}_ATP_Tour", "ATP Tour"),
    "WTA": ("{y}_WTA_Tour", "WTA Tour"),
    "CH": ("{y}_ATP_Challenger_Tour", "ATP Challenger Tour"),
    "W125": ("{y}_WTA_125_tournaments", "WTA 125"),
}
CUP_PAGES = {y: tuple(t.format(y=y) for t in (
    "{y}_Davis_Cup_Finals", "{y}_Davis_Cup_Qualifying_round", "{y}_Davis_Cup_qualifying_round",
    "{y}_Billie_Jean_King_Cup_Finals", "{y}_Billie_Jean_King_Cup_qualifying_round", "{y}_United_Cup"))
    for y in YEARS}
EXTRA_DRAWS = {  # events not reached through a season-page singles link
    2021: [("ATP", "Tennis_at_the_2020_Summer_Olympics_–_Men's_singles", "Olympics", "Hard", "2021-07-24"),
           ("WTA", "Tennis_at_the_2020_Summer_Olympics_–_Women's_singles", "Olympics", "Hard", "2021-07-24")],
    2024: [("ATP", "Tennis_at_the_2024_Summer_Olympics_–_Men's_singles", "Olympics", "Clay", "2024-07-27"),
           ("WTA", "Tennis_at_the_2024_Summer_Olympics_–_Women's_singles", "Olympics", "Clay", "2024-07-27")],
}
DELAY = {"en.wikipedia.org": 1.5}
PRIORITY = {"ATP": 0, "WTA": 0, "W125": 1, "CH": 2}  # download order: tour level first, then WTA 125, then Challenger
DEFAULT_DELAY = 1.5
MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
PRICE_WORDS = re.compile(r"odds|line|spread|price|moneyline|\bats\b|implied|bet", re.I)

MATCH_FIELDS = ("match_id", "competition", "tour", "season", "tournament", "event_page", "level", "surface", "indoor",
                "location", "tourney_start", "draw_size", "stage", "round", "round_name", "match_num", "best_of",
                "winner_name", "winner_wiki", "winner_country", "winner_seed", "winner_entry",
                "loser_name", "loser_wiki", "loser_country", "loser_seed", "loser_entry",
                "score", "sets_w", "sets_l", "games_w", "games_l",
                "s1_w", "s1_l", "s1_tb", "s2_w", "s2_l", "s2_tb", "s3_w", "s3_l", "s3_tb", "s4_w", "s4_l", "s4_tb",
                "s5_w", "s5_l", "s5_tb", "outcome", "match_date", "duration_min", "source", "source_url")
EVENT_FIELDS = ("competition", "tour", "season", "tournament", "event_page", "level", "surface", "indoor", "location",
                "tourney_start", "draw_size_listed", "draw_page", "draw_page_status", "matches_found", "source_url")
PLAYER_FIELDS = ("player_wiki", "player_canonical", "name", "tours", "country", "birth_date", "height_cm", "hand", "backhand", "turned_pro",
                 "career_high_rank", "career_high_date", "page_status", "source", "source_url")
COACH_FIELDS = ("player_wiki", "player_name", "coach", "coach_wiki", "period", "source", "source_url")
RANK_FIELDS = ("tour", "season", "as_of", "basis", "player_wiki", "player_name", "rank", "points", "tournament",
               "source", "source_url")
STAT_FIELDS = ("mcp_match_id", "competition", "season", "match_date", "tournament", "round", "surface", "best_of",
               "player", "opponent", "hand", "won_match", "serve_pts", "aces", "dfs", "first_in", "first_won", "second_in",
               "second_won", "bk_pts", "bp_saved", "return_pts", "return_pts_won", "winners", "winners_fh", "winners_bh",
               "unforced", "unforced_fh", "unforced_bh", "first_in_pct", "first_won_pct", "second_won_pct",
               "bp_faced", "bp_converted", "bp_chances", "total_pts_won", "total_pts", "matched_match_id", "source",
               "source_url")
ATTEMPT_FIELDS = ("url_or_host", "status", "note")
SOURCE_DECISIONS = (  # checked 6 Dec 2026 with `python -m ml source-audit` and the fetcher; terms read through the fetcher
    ("en.wikipedia.org/wiki/", "ALLOWED", "USED: season calendars, singles draw pages (brackets, seeds, entry types, seeded-player rank/points), player infoboxes, coaches. Terms: foundation.wikimedia.org/wiki/Policy:Terms_of_Use (CC BY-SA 4.0 reuse; no abusive/disruptive automation); robots welcomes low-speed bots on article pages; 2.5 s gap"),
    ("en.wikipedia.org/w/index.php?action=raw ; /api/rest_v1 ; /wiki/Special:Export", "BLOCKED_FOR_AI", "robots Disallow /w/, /api/, Special:; the ?action=raw form on /wiki/ passes robots but is the same blocked raw action, so not used"),
    ("raw.githubusercontent.com/JeffSackmann/tennis_MatchChartingProject", "NO_RULES_FILE", "USED: charting-{m,w}-matches.csv and charting-{m,w}-stats-Overview.csv (author's own crowdsourced collection, still published; licence CC BY-NC-SA 4.0 in its README: attribution, non-commercial, share-alike)"),
    ("raw.githubusercontent.com/JeffSackmann/tennis_atp ; tennis_wta", "NO_DATA", "HTTP 404 on 6 Dec 2026 (repos withdrawn; github.com/JeffSackmann/tennis_atp also 404). Mirrors/forks not used"),
    ("www.atptour.com", "TECHNICAL_FAILURE", "robots ALLOWED for results-archive/rankings, but every page (results-archive, rankings, terms-of-service) returns HTTP 403 to the fetcher; /en/scores/match-stats/ is BLOCKED_FOR_AI. Terms unreadable. Not used"),
    ("www.wtatennis.com ; api.wtatennis.com", "TERMS_REFUSED", "robots ALLOWED / NO_RULES_FILE, but www.wtatennis.com/terms-and-conditions forbids harvesting information 'using an automated software tool or manually on a mass basis' and automated access. Not used"),
    ("www.tennisexplorer.com", "RULES_UNKNOWN", "robots ALLOWED for results/player pages but Disallows /terms-of-use/ for every agent, so its terms cannot be read through the fetcher; unread terms are not permission: no bulk use (odds never read in any case)"),
    ("www.ultimatetennisstatistics.com", "TERMS_REFUSED", "robots ALLOWED; its /about page states its data come from Jeff Sackmann's open-source repository = a mirror of withdrawn data. Not used"),
    ("tennis-db.com", "TERMS_REFUSED", "terms (tennis-db.com/terms): archive is the CC BY-NC-SA Sackmann ATP/WTA dataset (mirror) and 'Automated bulk extraction, systematic database cloning ... is not permitted without prior written consent'. Not used"),
    ("www.tennisabstract.com", "TERMS_REFUSED", "robots ALLOWED, no terms page found; player/results pages carry the same Sackmann database whose bulk repos were withdrawn, so bulk reading them would defeat the withdrawal (mirror rule). Only the separately published Match Charting Project files are used"),
    ("www.tennismylife.org", "RULES_UNKNOWN", "robots returns HTML; also forbids redistribution of raw rows. Not fetched"),
    ("www.itftennis.com", "RULES_UNKNOWN", "robots returns HTML; ITF World Tennis Tour results therefore missing"),
    ("www.tennis-data.co.uk ; www.coretennis.net", "BLOCKED_FOR_AI", "robots name AI agents. Not fetched"),
    ("www.tennisstats.com", "TERMS_REFUSED", "terms bar automated access, scrapers and systematic retrieval"),
    ("en.tennistemple.com", "TERMS_REFUSED", "terms forbid extracting a substantial part of the databases by automated means"),
    ("matchstat.com", "TERMS_REFUSED", "terms allow personal-use extracts only"),
    ("www.stevegtennis.com", "TERMS_REFUSED", "terms: personal, non-commercial transitory viewing only; no copying"),
    ("www.tennis24.com ; www.flashscore.com ; www.livesport.com", "TERMS_REFUSED", "tennis24 terms (same Livesport group) forbid scraping/extraction of database content and automated requests"),
    ("www.tennislive.net ; www.tennis.com", "BLOCKED_FOR_AI", "robots name ClaudeBot/GPTBot"),
    ("www.olympics.com", "BLOCKED_FOR_AI", "robots name AI agents; Olympic draws taken from Wikipedia instead"),
    ("www.protennislive.com", "RULES_UNKNOWN", "robots HTTP 503"),
    ("ausopen.com ; www.rolandgarros.com ; www.wimbledon.com ; www.usopen.org", "RULES_UNKNOWN", "robots ALLOWED, but terms not readable through the fetcher (AO terms link redirects to a ticket PDF and tennis.com.au conditions return 403; RG legal notice, Wimbledon and US Open terms are rendered by script). Unread terms are not permission: their match-statistics feeds were not used"),
    ("www.daviscup.com ; www.billiejeankingcup.com ; www.unitedcup.com", "NO_DATA", "robots ALLOWED; daviscup results page 404, unitedcup terms are tennis.com.au conditions (403). Team-cup ties not collected in this release"),
    ("live-tennis.eu", "NO_DATA", "robots ALLOWED; live (current) ranking only, no weekly history; not used"),
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ------------------------------------------------------------------ polite, resumable fetching
class Getter:
    """``fetch`` with a per-host gap, back-off on 429/5xx (30 s, 120 s, give up after 3 tries), and a url->sha index."""

    def __init__(self, cache: Path, offline: bool = False):
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.index_path = self.cache / "index.json"
        self.index = json.loads(self.index_path.read_text(encoding="utf-8")) if self.index_path.exists() else {}
        self.receipts: list = []
        self.offline = offline
        self.last: dict = {}
        self.new = 0

    def save(self):
        tmp = self.index_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.index, ensure_ascii=False, indent=0), encoding="utf-8")
        tmp.replace(self.index_path)

    def get(self, url: str, dataset: str = "tennis") -> bytes | None:
        """The body, or None when the page does not exist / was refused (status kept in the index)."""
        hit = self.index.get(url)
        if hit:
            if hit.get("sha") and (self.cache / hit["sha"]).exists():
                return (self.cache / hit["sha"]).read_bytes()
            if hit.get("status") in ("HTTP_404", "REFUSED"):
                return None
        if self.offline:
            return None
        host = urllib.parse.urlparse(url).netloc
        for attempt, pause in enumerate((30, 120, None)):
            gap = DELAY.get(host, DEFAULT_DELAY) - (time.monotonic() - self.last.get(host, 0))
            if gap > 0:
                time.sleep(gap)
            self.last[host] = time.monotonic()
            try:
                raw = fetch(url, self.cache, dataset, self.receipts)
                self.index[url] = dict(sha=self.receipts[-1]["sha256"], status="OK", at=self.receipts[-1]["retrieved_at"])
                self.new += 1
                if self.new % 5 == 0:
                    self.save()
                return raw
            except Exception as exc:  # noqa: BLE001 - every failure is recorded, never worked around
                text = str(exc)
                if "SOURCE_ACCESS_REFUSED" in text:
                    self.index[url] = dict(status="REFUSED", note=text[:200], at=_now())
                    return None
                code = getattr(exc, "code", None)
                if code in (404, 410):
                    self.index[url] = dict(status="HTTP_404", at=_now())
                    return None
                if (code == 429 or (code or 0) >= 500 or code is None) and pause:
                    time.sleep(pause)
                    continue
                self.index[url] = dict(status=f"FAILED_{code}", note=text[:200], at=_now())
                return None
        return None


def wiki_url(title: str) -> str:
    return WIKI + urllib.parse.quote(title.replace(" ", "_"), safe="_()'%,.-–:!&")


def _title_from_href(href: str) -> str | None:
    if not href.startswith(WIKI) or "redlink" in href or "action=" in href:
        return None
    title = urllib.parse.unquote(html.unescape(href)[len(WIKI):]).split("#")[0]
    return None if ":" in title.split("_")[0] and title.startswith(("File:", "Category:", "Help:", "Template:")) else title


# ------------------------------------------------------------------ wikitext helpers
def _templates(page: str):
    """(position, template name, params as {name: wikitext}) for every Parsoid transclusion on a page."""
    for m in re.finditer(r"data-mw='([^']*)'", page):
        try:
            data = json.loads(html.unescape(m.group(1)))
        except ValueError:
            continue
        for part in data.get("parts", []):
            if isinstance(part, dict) and "template" in part:
                tpl = part["template"]
                name = tpl.get("target", {}).get("wt", "").strip()
                params = {k: (v.get("wt", "") if isinstance(v, dict) else "") for k, v in tpl.get("params", {}).items()}
                yield m.start(), name, params


def _strip(wt: str) -> str:
    """Plain text of a short wikitext value."""
    wt = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>|<!--.*?-->", "", wt, flags=re.S)
    wt = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", wt)
    wt = re.sub(r"\{\{(?:nowrap|nobr|small)\|([^{}]*)\}\}", r"\1", wt, flags=re.I)
    wt = re.sub(r"\{\{[^{}]*\}\}", "", wt)
    wt = re.sub(r"<[^>]+>", " ", wt).replace("'''", "").replace("''", "")
    return re.sub(r"\s+", " ", html.unescape(wt)).strip()


def _flag(wt: str) -> str:
    m = re.search(r"\{\{\s*(?:flagicon|flagu|flag|flagcountry|flagathlete)[^|}]*\|([^|}]*)", wt, re.I)
    return m.group(1).strip() if m else ""


def _team(wt: str) -> dict:
    bold = "'''" in wt
    link = re.search(r"\[\[([^|\]]+)(?:\|([^\]]*))?\]\]", wt)
    entry = ""
    em = re.search(r"\((Q|WC|LL|PR|SE|Alt|ALT|ITF|JR|JE|A)\)", _strip(wt))
    if em:
        entry = em.group(1).upper()
    if link:
        wiki = link.group(1).strip().replace("_", " ")
        name = _strip(link.group(2) or link.group(1))
    else:
        wiki, name = "", re.sub(r"\((Q|WC|LL|PR|SE|Alt|ALT|ITF|JR|JE|A)\)", "", _strip(wt)).strip()
    return dict(name=name, wiki=wiki, country=_flag(wt), bold=bold, entry=entry)


def _score(wt: str) -> dict:
    raw = wt or ""
    bold = "'''" in raw
    sup = re.search(r"<sup>(.*?)</sup>", raw, re.S)
    supv = _strip(sup.group(1)) if sup else ""
    body = _strip(re.sub(r"<sup>.*?</sup>", "", raw, flags=re.S))
    low = (body + " " + supv).lower()
    games = re.match(r"\s*(\d+)", body)
    tb = re.match(r"\s*(\d+)", supv)
    return dict(g=int(games.group(1)) if games else None, tb=int(tb.group(1)) if tb else None, bold=bold,
                wo="w/o" in low or "walkover" in low, ret=bool(re.search(r"\bret|\br\b|^r$|\d+r\b", low)),
                dflt="def" in low, text=body)


ROUND_WORDS = (("bronze", "BR"), ("third place", "BR"), ("3rd place", "BR"), ("quarterfinal", "QF"), ("semifinal", "SF"),
               ("final", "F"), ("gold medal", "F"), ("round robin", "RR"))
ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "1st": 1, "2nd": 2,
            "3rd": 3, "4th": 4}


def _ordinal(name: str) -> int:
    m = re.search(r"(first|second|third|fourth|fifth|sixth|seventh|1st|2nd|3rd|4th) round", _strip(name).lower())
    return ORDINALS[m.group(1)] if m else 0


def _round_code(name: str, draw: int, stage: str, idx: int, pre: int = 0) -> str:
    """Round code; 'k-th round' counts back from the quarterfinal (pre = rounds before it), so a 96- or 48-player draw
    with first-round byes still names its last-16 round R16."""
    low = _strip(name).lower()
    if stage == "Q":
        return f"Q{idx}"
    m = re.search(r"round of (\d+)", low)
    if m:
        return f"R{m.group(1)}"
    for word, code in ROUND_WORDS:
        if word in low:
            return code
    m = re.search(r"(first|second|third|fourth|fifth|sixth|seventh|1st|2nd|3rd|4th) round", low)
    if m and pre:
        return f"R{2 ** (pre - ORDINALS[m.group(1)] + 4)}"
    if m and draw:
        return f"R{max(draw // 2 ** (ORDINALS[m.group(1)] - 1), 2)}"
    return f"RD{idx}"


# ------------------------------------------------------------------ season calendars
def _date(text: str, year: int) -> str:
    m = re.search(r"(\d{1,2})\s*([A-Za-z]{3})[a-z]*|([A-Za-z]{3})[a-z]*\s*(\d{1,2})", text)
    if not m:
        return ""
    day, mon = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
    mon_i = MONTHS.get(mon.lower())
    return f"{year}-{mon_i:02d}-{int(day):02d}" if mon_i else ""


LEVEL_PATTERNS = (("Grand Slam", "Grand Slam"), ("Masters 1000", "1000"), ("ATP 1000", "1000"), ("WTA 1000", "1000"),
                  ("ATP 500", "500"), ("WTA 500", "500"), ("ATP 250", "250"), ("WTA 250", "250"),
                  ("ATP Finals", "Finals"), ("WTA Finals", "Finals"), ("Next Gen", "NextGen Finals"),
                  ("WTA Elite Trophy", "Elite Trophy"), ("Challenger 175", "Challenger 175"),
                  ("Challenger 125", "Challenger 125"), ("Challenger 110", "Challenger 110"),
                  ("Challenger 100", "Challenger 100"), ("Challenger 90", "Challenger 90"),
                  ("Challenger 80", "Challenger 80"), ("Challenger 75", "Challenger 75"),
                  ("Challenger 50", "Challenger 50"), ("Challenger", "Challenger"), ("WTA 125", "125"),
                  ("WTA 160", "125"), ("United Cup", "United Cup"), ("Davis Cup", "Davis Cup"),
                  ("Billie Jean King", "BJK Cup"), ("Olympic", "Olympics"), ("Laver Cup", "Laver Cup"))


def parse_season(page: str, tour: str, year: int, url: str) -> list[dict]:
    """One row per event that the season page's calendar tables list, with its singles draw page when linked."""
    events, week = [], ""
    for table in re.findall(r"<table[^>]*class=\"[^\"]*wikitable[^\"]*\"[^>]*>(.*?)</table>", page, re.S):
        for row in re.split(r"<tr[\s>]", table)[1:]:
            clean = re.sub(r"data-mw='[^']*'", "", row)
            cells = re.findall(r"<t[dh][^>]*>(.*?)(?=<t[dh][^>]*>|$)", clean, re.S)
            texts = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in cells]
            if cells and len(texts[0]) < 30 and re.match(r"(\d{1,2}\s*[A-Z][a-z]{2}|[A-Z][a-z]+\s+\d{1,2})", texts[0] or ""):
                week = _date(texts[0], year) or week
            hrefs = re.findall(r"href=\"([^\"]+)\"[^>]*title=\"([^\"]+)\"", clean)
            draw = [(h, t) for h, t in hrefs if re.search(r"– (Men's |Women's )?[Ss]ingles$", html.unescape(t))]
            if not draw:
                redl = [t for h, t in hrefs if "redlink" in h and re.search(r"[Ss]ingles", html.unescape(t))]
                if not redl:
                    continue
            full = " | ".join(texts)
            tourn_cell = next((c for c, t in zip(cells, texts) if re.search(r"\b(Hard|Clay|Grass|Carpet)\b", t, re.I)), "")
            tlink = re.search(r"href=\"([^\"]+)\"[^>]*title=\"([^\"]+)\"", tourn_cell)
            ttext = re.sub(r"\s+", " ", html.unescape(re.sub(r"<br[^>]*>", " | ", tourn_cell)))
            ttext = re.sub(r"<[^>]+>", "", ttext)
            level = next((lv for pat, lv in LEVEL_PATTERNS if pat.lower() in ttext.lower()), "")
            surf = re.search(r"\b(Hard|Clay|Grass|Carpet)\b\s*(\((i|indoor)\))?", ttext, re.I)
            if not level and tour == "W125":
                level = "125"
            drawn = re.search(r"(\d+)S\b", ttext)
            parts = [p.strip() for p in ttext.split("|") if p.strip()]
            if draw:
                dhref, dtitle = draw[0]
                dpage = _title_from_href(dhref) or html.unescape(dtitle).replace(" ", "_")
                status = "LINKED"
            else:
                dpage, status = html.unescape(redl[0]).replace(" ", "_"), "NO_ARTICLE"
            events.append(dict(
                competition=f"Tennis/{SEASON_PAGES[tour][1]}", tour=tour, season=year,
                tournament=html.unescape(tlink.group(2)) if tlink else (parts[0] if parts else ""),
                event_page=urllib.parse.unquote(tlink.group(1)[len(WIKI):]) if tlink and tlink.group(1).startswith(WIKI) else "",
                level=level, surface=surf.group(1).capitalize() if surf else "",
                indoor="indoor" if surf and surf.group(2) else ("outdoor" if surf else ""),
                location=parts[1] if len(parts) > 1 else "", tourney_start=week, draw_size_listed=drawn.group(1) if drawn else "",
                draw_page=dpage, draw_page_status=status, source_url=url, _full=full[:80]))
    seen, out = set(), []
    for e in events:  # a calendar may list the same draw twice (e.g. a combined event); keep the first
        if e["draw_page"] in seen:
            continue
        seen.add(e["draw_page"])
        out.append(e)
    return out


# ------------------------------------------------------------------ draw pages
def parse_draw(page: str) -> dict:
    """Matches from every tennis bracket template on a singles draw page, plus the seeded-players ranking table."""
    heads = [(m.start(), m.group(1)) for m in re.finditer(r"<h[2-4][^>]*id=\"([^\"]+)\"", page)]
    brackets, infobox = [], {}
    for pos, name, params in _templates(page):
        if name.lower().startswith("infobox tennis"):
            infobox = params
        if "bracket" not in name.lower() or not any(re.match(r"RD\d+-team", k) for k in params):
            continue
        head = next((h for p, h in reversed(heads) if p < pos), "")
        stage = "Q" if re.search(r"qualif", head, re.I) or re.search(r"qualif", name, re.I) else "M"
        brackets.append((stage, head, name, params))
    # draw size from the first round slots of the main draw
    slots = 0
    for stage, head, name, params in brackets:
        if stage == "M":
            rd1 = _strip(params.get("RD1", ""))
            if re.search(r"first round|round of (64|128|32)|1st round", rd1, re.I) or (
                    not re.search(r"final|round of 16", rd1, re.I) and rd1):
                slots += len([k for k in params if re.fullmatch(r"RD1-team0*\d+", k)])
    if slots == 0:  # a small draw shown in one bracket
        for stage, head, name, params in brackets:
            if stage == "M":
                slots = max(slots, len([k for k in params if re.fullmatch(r"RD1-team0*\d+", k)]))
    draw = 2 ** math.ceil(math.log2(slots)) if slots else 0
    if not draw and infobox.get("draw", "").strip().isdigit():
        draw = int(infobox["draw"])
    matches, seen = [], set()
    for stage, head, name, params in brackets:
        teams = defaultdict(dict)
        for k, v in params.items():
            m = re.fullmatch(r"RD(\d+)-(team|seed)0*(\d+)", k)
            if m:
                teams[(int(m.group(1)), int(m.group(3)))][m.group(2)] = v
            m = re.fullmatch(r"RD(\d+)-score0*(\d+)-(\d+)", k)
            if m:
                teams[(int(m.group(1)), int(m.group(2)))].setdefault("scores", {})[int(m.group(3))] = v
        rounds = sorted({r for r, _ in teams})
        for r in rounds:
            rname = params.get(f"RD{r}", "")
            nums = sorted(n for rr, n in teams if rr == r)
            if not _strip(rname) and re.search(r"final|medal", head, re.I):  # unnamed rounds of a finals bracket
                size = len([1 for rr, _ in teams if rr == 1]) // 2 ** (r - 1)
                rname = {8: "Quarterfinals", 4: "Semifinals", 2: "Final"}.get(size, "")
            for n in nums:
                if n % 2 == 0:
                    continue
                a, b = teams.get((r, n), {}), teams.get((r, n + 1), {})
                ta, tb = _team(a.get("team", "")), _team(b.get("team", ""))
                if not ta["name"] or not tb["name"] or re.fullmatch(r"(?i)bye|tbd|", ta["name"]) or \
                        re.fullmatch(r"(?i)bye|tbd|", tb["name"]):
                    continue
                sa = [_score(a.get("scores", {}).get(i, "")) for i in range(1, 6)]
                sb = [_score(b.get("scores", {}).get(i, "")) for i in range(1, 6)]
                matches.append(dict(stage=stage, section=head, template=name, rd=r, round_name=_strip(rname),
                                    slot=n, a=ta, b=tb, seed_a=_strip(a.get("seed", "")), seed_b=_strip(b.get("seed", "")),
                                    sa=sa, sb=sb))
    for pos, name, params in _templates(page):
        if re.search(r"TeamRR", name) and any(re.fullmatch(r"\d+v\d+", k) for k in params):
            head = next((h for p, h in reversed(heads) if p < pos), "")
            matches.extend(_round_robin(params, head, name))
    out = {}  # one row per pairing and stage; a pairing shown in two brackets keeps the one with a named round
    for m in matches:
        key = (m["stage"], m["round_name"] == "Round robin",  # a group pairing may meet again in the knockout
               frozenset((m["a"]["wiki"] or m["a"]["name"], m["b"]["wiki"] or m["b"]["name"])))
        if key in out and (out[key]["round_name"] or not m["round_name"]):
            continue
        out[key] = m
    pre = max([_ordinal(m["round_name"]) for m in out.values() if m["stage"] == "M"] or [0])
    for m in out.values():
        m["pre"] = pre
    return dict(matches=list(out.values()), draw=draw, infobox=infobox, seeded=_seeded_table(page))


def _rr_sets(text: str) -> tuple[list, list]:
    """Set scores of a round-robin cell, written from the row player's side: '7–6<sup>(7–4)</sup>, 2–6 ret.'"""
    low = _strip(text).lower()
    wo, ret = "w/o" in low or "walkover" in low, bool(re.search(r"\bret", low))
    a, b = [], []
    for m in re.finditer(r"(\d+)\s*[–-]\s*(\d+)\s*(?:<sup>\s*\(?\s*(\d+)\s*[–-]\s*(\d+)\s*\)?\s*</sup>|\((\d+)[–-](\d+)\))?", text):
        x, y = int(m.group(1)), int(m.group(2))
        tbs = [g for g in (m.group(3), m.group(4), m.group(5), m.group(6)) if g is not None]
        tb = min(int(t) for t in tbs) if tbs else None
        a.append(dict(g=x, tb=tb if tb is not None and x < y else None, bold=False, wo=wo, ret=ret, dflt=False, text=""))
        b.append(dict(g=y, tb=tb if tb is not None and y < x else None, bold=False, wo=wo, ret=ret, dflt=False, text=""))
    pad = dict(g=None, tb=None, bold=False, wo=wo, ret=ret, dflt=False, text="")
    return (a + [pad] * 5)[:5], (b + [pad] * 5)[:5]


def _round_robin(params: dict, head: str, name: str) -> list[dict]:
    """Group matches of a round-robin table (e.g. ATP/WTA Finals): cell 'ivj' is player i's score against slot j; an
    '(w/ X)' note names the alternate who actually filled a withdrawn player's slot."""
    out = []
    for k, cell in params.items():
        m = re.fullmatch(r"(\d+)v(\d+)", k)
        if not m or not _strip(cell):
            continue
        i, j = int(m.group(1)), int(m.group(2))  # both 'ivj' and 'jvi' are read; parse_draw keeps one per pairing
        ti, tj = _team(params.get(f"team-{i}", "")), _team(params.get(f"team-{j}", ""))
        alt = re.search(r"w/\s*\[\[([^|\]]+)(?:\|([^\]]*))?\]\]", cell)
        if alt:
            sub = dict(name=_strip(alt.group(1)), wiki=alt.group(1).strip(), country="", bold=False, entry="")
            gray_i = "gray" in params.get(f"team-{i}", "")
            if gray_i:
                ti = sub
            else:
                tj = sub
        body = re.sub(r"<small>.*?</small>|''\(w/.*?\)''", "", cell, flags=re.S)
        sa, sb = _rr_sets(body)
        ti = dict(ti, bold="'''" in body)
        tj = dict(tj, bold="'''" not in body and any(s["g"] is not None for s in sa))
        out.append(dict(stage="M", section=head, template=name, rd=1, round_name="Round robin", slot=i * 10 + j, a=ti, b=tj,
                        seed_a=_strip(re.sub(r"<span.*?</span>|<br\s*/?>", "", params.get(f"seed-{i}", ""))),
                        seed_b=_strip(re.sub(r"<span.*?</span>|<br\s*/?>", "", params.get(f"seed-{j}", ""))), sa=sa, sb=sb))
    return out


def _seeded_table(page: str) -> list[dict]:
    """Seed, rank and points-before rows from a 'Seeded players' table (ranking at tournament start, seeds only)."""
    i = page.find('id="Seeded_players"')
    if i < 0:
        return []
    m = re.search(r"<table.*?</table>", page[i:], re.S)
    if not m:
        return []
    note = re.sub(r"<[^>]+>", " ", page[i:i + m.start()])
    asof = re.search(r"[Rr]ankings and points before are as of\s+([^.]+)\.", html.unescape(note)) or \
        re.search(r"as of\s+(\d{1,2}\s+\w+\s+\d{4})", html.unescape(note))
    table = re.sub(r"data-mw='[^']*'", "", m.group(0))
    rows, header = [], []
    for tr in re.split(r"<tr[\s>]", table)[1:]:
        cells = re.findall(r"<t([dh])[^>]*>(.*?)(?=<t[dh][^>]*>|</tr>|$)", tr, re.S)
        texts = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for _, c in cells]
        if cells and all(k == "h" for k, _ in cells):
            header = [t.lower() for t in texts]
            continue
        if not header or len(texts) < 4:
            continue
        col = {h: j for j, h in enumerate(header)}
        pc = cells[col.get("player", 2)][1] if len(cells) > col.get("player", 2) else ""
        links = re.findall(r"href=\"([^\"]+)\"[^>]*title=\"([^\"]+)\"", re.sub(r"<span class=\"flagicon\".*?</span></span>", "", pc, flags=re.S))
        link = links[-1] if links else None

        def val(key):
            j = next((col[h] for h in col if h.startswith(key)), None)
            return texts[j].replace(",", "") if j is not None and j < len(texts) else ""
        if not val("seed").isdigit():
            continue
        title = _title_from_href(link[0]) if link else None
        rows.append(dict(seed=val("seed"), rank=val("rank"), points=val("points before"),
                         player_wiki=(title or "").replace("_", " "), player_name=html.unescape(link[1]) if link else val("player"),
                         as_of=asof.group(1).strip() if asof else ""))
    return rows


def _match_row(m: dict, ev: dict, best_of: int, idx: int, draw: int, url: str) -> dict | None:
    sa, sb = m["sa"], m["sb"]
    sets = [(x, y) for x, y in zip(sa, sb) if x["g"] is not None or y["g"] is not None]
    wo = any(s["wo"] for s in sa + sb)
    ret = any(s["ret"] for s in sa + sb)
    dflt = any(s["dflt"] for s in sa + sb)
    won_a = sum(1 for x, y in sets if (x["g"] or 0) > (y["g"] or 0))
    won_b = sum(1 for x, y in sets if (y["g"] or 0) > (x["g"] or 0))
    if m["a"]["bold"] != m["b"]["bold"]:
        a_wins = m["a"]["bold"]
    elif sum(s["bold"] for s in sa) != sum(s["bold"] for s in sb) and not (ret or wo):
        a_wins = sum(s["bold"] for s in sa) > sum(s["bold"] for s in sb)
    elif won_a != won_b and not (ret or wo):
        a_wins = won_a > won_b
    else:
        return None
    w, l = (m["a"], m["b"]) if a_wins else (m["b"], m["a"])
    ws, ls = (m["seed_a"], m["seed_b"]) if a_wins else (m["seed_b"], m["seed_a"])
    row = dict(winner_name=w["name"], winner_wiki=w["wiki"], winner_country=w["country"],
               loser_name=l["name"], loser_wiki=l["wiki"], loser_country=l["country"])
    for side, seed, team in (("winner", ws, w), ("loser", ls, l)):
        bits = [b.strip() for b in re.split(r"[/,]", seed) if b.strip()]  # e.g. "1/WC", "ALT/8"
        num = next((b for b in bits if b.isdigit()), "")
        tag = next((b.upper() for b in bits if not b.isdigit()), "")
        row[f"{side}_seed"] = num
        row[f"{side}_entry"] = team["entry"] or tag
    parts, gw, gl, sw, sl = [], 0, 0, 0, 0
    for i, (x, y) in enumerate(sets[:5], 1):
        xw, yl = (x, y) if a_wins else (y, x)
        if xw["g"] is None or yl["g"] is None:
            continue
        tbp = ""
        if {xw["g"], yl["g"]} in ({7, 6}, {1, 0}) or (xw["tb"] is not None or yl["tb"] is not None):
            loser_side = yl if xw["g"] > yl["g"] else xw
            other = xw if loser_side is yl else yl
            if loser_side["tb"] is not None:
                tbp = loser_side["tb"]
            elif other["tb"] is not None and abs(xw["g"] - yl["g"]) == 1:
                tbp = ""
        row[f"s{i}_w"], row[f"s{i}_l"], row[f"s{i}_tb"] = xw["g"], yl["g"], tbp
        parts.append(f"{xw['g']}-{yl['g']}" + (f"({tbp})" if tbp != "" else ""))
        gw += xw["g"]
        gl += yl["g"]
        sw += xw["g"] > yl["g"]
        sl += yl["g"] > xw["g"]
    outcome = "W/O" if wo else ("DEF" if dflt else ("RET" if ret else "COMPLETED"))
    score = "W/O" if wo and not parts else " ".join(parts) + (" RET" if outcome == "RET" else "") + (" DEF" if outcome == "DEF" else "")
    rcode = _round_code(m["round_name"], draw, m["stage"], m["rd"], m.get("pre", 0))
    slug = re.sub(r"[^A-Za-z0-9]+", "-", ev["draw_page"]).strip("-")[:90]
    row.update(score=score.strip(), sets_w=sw, sets_l=sl, games_w=gw, games_l=gl, outcome=outcome,
               match_id=f"{ev['season']}-{ev['tour']}-{slug}-{m['stage']}-{rcode}-{idx:03d}",
               stage="qualifying" if m["stage"] == "Q" else "main", round=rcode, round_name=m["round_name"],
               match_num=idx, best_of=best_of, draw_size=ev.get("draw_size_listed") or draw, match_date="", duration_min="",
               source="wikipedia_draw", source_url=url)
    for k in ("competition", "tour", "season", "tournament", "event_page", "level", "surface", "indoor", "location", "tourney_start"):
        row[k] = ev[k]
    return row


# ------------------------------------------------------------------ player pages
def parse_player(page: str) -> dict:
    canon = re.search(r"<link rel=\"canonical\" href=\"https://en.wikipedia.org/wiki/([^\"]+)\"", page)
    info = {}
    for _, name, params in _templates(page):
        if name.lower().startswith("infobox tennis"):
            info = params
            break
    out = dict(canonical=urllib.parse.unquote(canon.group(1)).replace("_", " ") if canon else "", has_infobox=bool(info))
    if not info:
        return out
    out["name"] = _strip(info.get("name", "")) or out["canonical"]
    cwt = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>|<!--.*?-->", "", info.get("country", ""), flags=re.S)
    code = re.search(r"\{\{\s*([A-Z]{3})\s*(?:\|[^}]*)?\}\}", cwt)  # {{ITA}}: first (current) country listed
    out["country"] = code.group(1) if code else (_flag(cwt) or _strip(cwt).split("(")[0].strip())
    bd = re.search(r"\{\{\s*birth[ _]date(?: and age)?\s*\|(?:[a-z]+=[^|]*\|)*\s*(\d{4})\s*\|\s*(\d{1,2})\s*\|\s*(\d{1,2})",
                   info.get("birth_date", ""), re.I)
    out["birth_date"] = f"{bd.group(1)}-{int(bd.group(2)):02d}-{int(bd.group(3)):02d}" if bd else ""
    h = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>|<!--.*?-->|abbr=\w+\|?|precision=\d\|?", "", info.get("height", ""), flags=re.S)
    hm = (re.search(r"m\s*=\s*(\d\.\d{1,2})", h) or re.search(r"(\d\.\d{1,2})\s*\|?\s*m\b", h)
          or re.search(r"(\d\.\d{1,2})\s*m\b", _strip(h)))
    hc = re.search(r"(\d{3})\s*\|?\s*cm", h)
    hf = (re.search(r"(\d)\s*\|\s*ft\s*\|\s*(\d{1,2})\s*\|\s*in", h) or re.search(r"(\d)\s*ft\s*(\d{1,2})\s*in", _strip(h))
          or re.search(r"(\d)\s*['′]\s*(\d{1,2})\s*[\"″]", _strip(h)))
    out["height_cm"] = (round(float(hm.group(1)) * 100) if hm else int(hc.group(1)) if hc else
                        round((int(hf.group(1)) * 12 + int(hf.group(2))) * 2.54) if hf else "")
    plays = _strip(info.get("plays", "")).lower()
    out["hand"] = "R" if plays.startswith("right") else ("L" if plays.startswith("left") else "")
    out["backhand"] = "2H" if "two-handed backhand" in plays else ("1H" if "one-handed backhand" in plays else "")
    out["turned_pro"] = (re.search(r"\d{4}", _strip(info.get("turned_pro", info.get("turnedpro", "")))) or [""])[0]
    hr = _strip(info.get("highest_singles_ranking", info.get("highestsinglesranking", "")))
    hm2 = re.search(r"No\.\s*(\d+)\s*\(([^)]+)\)", hr)
    out["career_high_rank"], out["career_high_date"] = (hm2.group(1), hm2.group(2)) if hm2 else ("", "")
    coaches = []
    for piece in re.split(r"<br\s*/?>|\n|\*|;", info.get("coach", info.get("coaches", ""))):
        piece = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>|<!--.*?-->", "", piece, flags=re.S).strip(" ,")
        if not _strip(piece):
            continue
        link = re.search(r"\[\[([^|\]]+)(?:\|([^\]]*))?\]\]", piece)
        period = re.search(r"\(([^)]*\d{4}[^)]*)\)", _strip(piece))
        coach = _strip(link.group(2) or link.group(1)) if link else re.sub(r"\([^)]*\)", "", _strip(piece)).strip()
        if coach:
            coaches.append(dict(coach=coach, coach_wiki=link.group(1).strip() if link else "", period=period.group(1) if period else ""))
    out["coaches"] = coaches
    return out


# ------------------------------------------------------------------ Match Charting Project
def _csv(raw: bytes) -> list[dict]:
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8", "replace"))))


def mcp_rows(get: Getter) -> tuple[list[dict], list]:
    rows, notes = [], []
    for g, label in (("m", "ATP"), ("w", "WTA")):
        mraw = get.get(MCP + f"charting-{g}-matches.csv", "tennis_mcp")
        sraw = get.get(MCP + f"charting-{g}-stats-Overview.csv", "tennis_mcp")
        if not mraw or not sraw:
            notes.append(f"MCP {g} files not fetched")
            continue
        meta = {r.get("match_id"): r for r in _csv(mraw)}
        for r in _csv(sraw):
            if r.get("set") != "Total":
                continue
            mt = meta.get(r.get("match_id"))
            if not mt:
                continue
            d = (mt.get("Date") or "").strip()
            if len(d) != 8 or not d.isdigit() or int(d[:4]) < 2021:
                continue
            p1, p2 = mt.get("Player 1", ""), mt.get("Player 2", "")
            who = (r.get("player") or "").strip()  # the Overview file names the player (older files used 1/2)
            me = p1 if who in ("1", p1) else (p2 if who in ("2", p2) else who)
            opp = p2 if me == p1 else p1
            hand = mt.get("Pl 1 hand" if me == p1 else "Pl 2 hand", "")
            rows.append(dict(mcp_match_id=r["match_id"], competition=f"Tennis/{label} (charted)", season=d[:4],
                             match_date=f"{d[:4]}-{d[4:6]}-{d[6:]}", tournament=mt.get("Tournament", ""),
                             round=mt.get("Round", ""), surface=mt.get("Surface", ""), best_of=mt.get("Best of", ""),
                             player=me, opponent=opp, hand=hand, _pid=r.get("player"),
                             **{k: r.get(k, "") for k in ("serve_pts", "aces", "dfs", "first_in", "first_won", "second_in",
                                                         "second_won", "bk_pts", "bp_saved", "return_pts", "return_pts_won",
                                                         "winners", "winners_fh", "winners_bh", "unforced", "unforced_fh",
                                                         "unforced_bh")},
                             source="match_charting_project", source_url=MCP + f"charting-{g}-stats-Overview.csv"))
    seen, uniq = set(), []  # the source repeats a few player lines; keep the first
    for r in rows:
        if (r["mcp_match_id"], r["player"]) not in seen:
            seen.add((r["mcp_match_id"], r["player"]))
            uniq.append(r)
    rows = uniq
    # derived, opponent-linked fields
    by = defaultdict(list)
    for r in rows:
        by[r["mcp_match_id"]].append(r)
    for mid, pair in by.items():
        for r in pair:
            o = next((x for x in pair if x is not r), None)

            def num(x, k):
                try:
                    return int(x[k])
                except (KeyError, ValueError, TypeError):
                    return None
            sp, fi, fw, si, sw = (num(r, k) for k in ("serve_pts", "first_in", "first_won", "second_in", "second_won"))
            r["first_in_pct"] = round(100 * fi / sp, 1) if sp and fi is not None else ""
            r["first_won_pct"] = round(100 * fw / fi, 1) if fi and fw is not None else ""
            r["second_won_pct"] = round(100 * sw / (sp - fi), 1) if sp and fi is not None and sw is not None and sp > fi else ""
            r["bp_faced"] = r.get("bk_pts", "")
            if o:
                ob, obs = num(o, "bk_pts"), num(o, "bp_saved")
                r["bp_chances"] = ob if ob is not None else ""
                r["bp_converted"] = ob - obs if ob is not None and obs is not None else ""
                spw = (fw or 0) + (sw or 0)
                rpw = num(r, "return_pts_won")
                r["total_pts_won"] = spw + rpw if rpw is not None and fw is not None else ""
                osp = num(o, "serve_pts")
                r["total_pts"] = sp + osp if sp is not None and osp is not None else ""
    for mid, pair in by.items():
        if len(pair) == 2:
            a, b = pair
            ta = (num2(a, "first_won") + num2(a, "second_won") + num2(a, "return_pts_won"))
            tb = (num2(b, "first_won") + num2(b, "second_won") + num2(b, "return_pts_won"))
            a["won_match"], b["won_match"] = "", ""  # MCP Overview does not state the winner; joined from MATCHES below
            a["_tp"], b["_tp"] = ta, tb
    return rows, notes


def num2(r, k):
    try:
        return int(r[k])
    except (KeyError, ValueError, TypeError):
        return 0


# ------------------------------------------------------------------ orchestration
def _norm(name: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]", "", s)


def run(cache: Path, years=YEARS, stages=("draws", "players"), offline=False, player_tours=("ATP", "WTA", "CH", "W125"),
        tours=("ATP", "WTA", "W125", "CH")):
    get = Getter(cache, offline=offline)
    attempts: dict = {}

    def attempt(key, status, note):
        attempts[(key, status)] = dict(url_or_host=key, status=status, note=note)

    events, matches, seeded_rank, unparsed = [], [], [], []
    for year in years:
        for tour, (pattern, label) in SEASON_PAGES.items():
            if tour not in tours:
                continue
            url = wiki_url(pattern.format(y=year))
            page = get.get(url)
            if page is None:
                attempt(url, "NO_DATA", f"season page not available ({get.index.get(url, {}).get('status', 'offline')})")
                continue
            evs = parse_season(page.decode("utf-8", "replace"), tour, year, url)
            events.extend(evs)
        for tour, page_title, level, surface, start in EXTRA_DRAWS.get(year, []) if "ATP" in tours else []:
            events.append(dict(competition=f"Tennis/Olympics", tour=tour, season=year, tournament=page_title.split("_–_")[0].replace("_", " "),
                               event_page=page_title.split("_–_")[0], level=level, surface=surface, indoor="outdoor",
                               location="Tokyo" if year == 2021 else "Paris", tourney_start=start, draw_size_listed="64",
                               draw_page=page_title, draw_page_status="LINKED", source_url=wiki_url(page_title)))
    cup_pages = {}
    if "CUP" in tours:  # national-team competitions: one page per edition, rubbers parsed by parse_cup
        for year in years:
            for title in CUP_PAGES.get(year, ()):
                page = get.get(wiki_url(title))
                if page is not None:
                    cup_pages[title] = page.decode("utf-8", "replace")
    get.save()
    # olympic draw rows may also come from the season page: keep the first of each draw page
    seen, uniq = set(), []
    for e in events:
        if e["draw_page"] in seen:
            continue
        seen.add(e["draw_page"])
        uniq.append(e)
    events = sorted(uniq, key=lambda e: (PRIORITY.get(e["tour"], 9), -e["season"]))
    for i, ev in enumerate(events):
        ev["matches_found"] = 0
        if ev["draw_page_status"] != "LINKED":
            continue
        url = wiki_url(ev["draw_page"])
        page = get.get(url)
        if page is None:
            ev["draw_page_status"] = get.index.get(url, {}).get("status", "NOT_FETCHED")
            continue
        parsed = parse_draw(page.decode("utf-8", "replace"))
        men_slam = ev["level"] in ("Grand Slam",) and ev["tour"] == "ATP"
        maxsets = max([sum(1 for x in m["sa"] if x["g"] is not None) for m in parsed["matches"]] or [0])
        idx = Counter()
        for m in parsed["matches"]:
            best_of = 5 if (men_slam and m["stage"] == "M") or (men_slam and maxsets >= 4 and m["stage"] == "M") else 3
            if ev["tour"] == "ATP" and ev["level"] == "Grand Slam" and m["stage"] == "Q":
                best_of = 3
            rcode = _round_code(m["round_name"], parsed["draw"], m["stage"], m["rd"], m.get("pre", 0))
            idx[(m["stage"], rcode)] += 1
            row = _match_row(m, ev, best_of, idx[(m["stage"], rcode)], parsed["draw"], url)
            if row is None:
                unparsed.append((ev["draw_page"], m["round_name"], m["a"]["name"], m["b"]["name"]))
                continue
            matches.append(row)
            ev["matches_found"] += 1
        for s in parsed["seeded"]:
            seeded_rank.append(dict(tour=ev["tour"], season=ev["season"], as_of=s["as_of"] or ev["tourney_start"],
                                    basis="seeded players table (rank and points before the event)",
                                    player_wiki=s["player_wiki"], player_name=s["player_name"], rank=s["rank"],
                                    points=s["points"], tournament=ev["tournament"], source="wikipedia_draw", source_url=url))
        if not parsed["matches"]:
            ev["draw_page_status"] = "NO_BRACKET_PARSED"
        if (i + 1) % 50 == 0:
            get.save()
            print(f"draws {i + 1}/{len(events)} matches={len(matches)} new_downloads={get.new}", flush=True)
    get.save()

    # players
    tours_of = defaultdict(set)
    for r in matches:
        for side in ("winner", "loser"):
            if r[f"{side}_wiki"]:
                tours_of[r[f"{side}_wiki"]].add(r["tour"])
    players, coaches = {}, []
    names = {}
    for r in matches:
        for side in ("winner", "loser"):
            names.setdefault(r[f"{side}_wiki"] or r[f"{side}_name"], (r[f"{side}_name"], r[f"{side}_country"]))
    want = sorted((w for w, t in tours_of.items() if t & set(player_tours)), key=lambda w: (min(PRIORITY[t] for t in tours_of[w]), w))
    for j, w in enumerate(want):
        url = wiki_url(w)
        page = get.get(url) if ("players" in stages or offline or url in get.index) else None
        info = parse_player(page.decode("utf-8", "replace")) if page else {}
        status = "OK" if info.get("has_infobox") else ("NO_INFOBOX" if page else get.index.get(url, {}).get("status", "NOT_FETCHED"))
        nm, ctry = names.get(w, (w, ""))
        players[w] = dict(player_wiki=w, player_canonical=info.get("canonical", ""), name=info.get("name") or w, tours=";".join(sorted(tours_of[w])),
                          country=info.get("country") or ctry, birth_date=info.get("birth_date", ""),
                          height_cm=info.get("height_cm", ""), hand=info.get("hand", ""), backhand=info.get("backhand", ""),
                          turned_pro=info.get("turned_pro", ""), career_high_rank=info.get("career_high_rank", ""),
                          career_high_date=info.get("career_high_date", ""), page_status=status,
                          source="wikipedia_player", source_url=url)
        for c in info.get("coaches", []):
            coaches.append(dict(player_wiki=w, player_name=players[w]["name"], source="wikipedia_player", source_url=url, **c))
        if (j + 1) % 100 == 0:
            get.save()
            print(f"players {j + 1}/{len(want)} new_downloads={get.new}", flush=True)
    for key, (nm, ctry) in names.items():  # players with no linked article: name and draw flag only
        if key and key not in players:
            players[key] = dict(player_wiki="" if key == nm else key, name=nm, tours="", country=ctry,
                                page_status="NO_ARTICLE_LINK" if key == nm else "NOT_FETCHED",
                                source="wikipedia_draw", source_url="")
    get.save()

    stats, notes = mcp_rows(get)
    _link_mcp(stats, matches)
    get.save()
    return dict(get=get, events=events, matches=matches, players=players, coaches=coaches, ranks=seeded_rank,
                stats=stats, unparsed=unparsed, attempts=attempts, cup_pages=cup_pages)


def _link_mcp(stats, matches):
    """Join each charted match to the draw row with the same two players, season and tournament word, when found."""
    idx = defaultdict(list)
    for r in matches:
        idx[(r["season"], frozenset((_norm(r["winner_name"]), _norm(r["loser_name"]))))].append(r)
        idx[(r["season"], frozenset((_norm(r["winner_wiki"]), _norm(r["loser_wiki"]))))].append(r)
    for s in stats:
        key = (int(s["season"]), frozenset((_norm(s["player"]), _norm(s["opponent"]))))
        cands = idx.get(key, [])
        tw = _norm(s["tournament"])[:5]
        pick = [c for c in cands if tw and tw in _norm(c["tournament"] + c["event_page"] + c["location"])] or (cands if len(cands) == 1 else [])
        if len(pick) >= 1:
            c = pick[0]
            s["matched_match_id"] = c["match_id"]
            s["won_match"] = "1" if _norm(s["player"]) in (_norm(c["winner_name"]), _norm(c["winner_wiki"])) else "0"
        else:
            s["matched_match_id"] = ""


def write_outputs(res: dict, out: Path = OUT, started: str = "", minutes: float = 0.0):
    out.mkdir(parents=True, exist_ok=True)
    matches = sorted(res["matches"], key=lambda r: (r["tour"], r["season"], r["tourney_start"], r["event_page"], r["match_id"]))
    by_tour = defaultdict(list)
    for r in matches:
        by_tour[r["tour"]].append(r)
    for tour, rows in by_tour.items():
        _write(out / f"MATCHES_{tour}.csv", MATCH_FIELDS, rows)
    events = sorted(res["events"], key=lambda e: (e["tour"], e["season"], e["tourney_start"], e["draw_page"]))
    _write(out / "TOURNAMENTS.csv", EVENT_FIELDS, events)
    _write(out / "PLAYERS.csv", PLAYER_FIELDS, sorted(res["players"].values(), key=lambda p: p["name"]))
    _write(out / "COACHES.csv", COACH_FIELDS, res["coaches"])
    _write(out / "RANKINGS.csv", RANK_FIELDS, sorted(res["ranks"], key=lambda r: (r["tour"], r["as_of"], r["tournament"], int(r["rank"] or 0))))
    _write(out / "MATCH_STATS.csv", STAT_FIELDS, res["stats"])
    _write(out / "UNPARSED_MATCHES.csv", ("draw_page", "round_name", "player_a", "player_b"),
           [dict(zip(("draw_page", "round_name", "player_a", "player_b"), u)) for u in res["unparsed"]])
    get = res["get"]  # every body in the cache index, so an interrupted and resumed download still has full receipts
    receipts = [dict(dataset="tennis_mcp" if u.startswith(MCP) else "tennis_wikipedia", url=u, retrieved_at=h.get("at", ""),
                     bytes=(get.cache / h["sha"]).stat().st_size, sha256=h["sha"], cache_file=h["sha"])
                for u, h in sorted(get.index.items()) if h.get("sha") and (get.cache / h["sha"]).exists()]
    _write(out / "RECEIPTS.csv", RECEIPT_FIELDS, receipts)
    attempts = [dict(url_or_host=h, status=st, note=n) for h, st, n in SOURCE_DECISIONS]
    for url, hit in sorted(res["get"].index.items()):  # every page that could not be read in this run, with its status
        if hit.get("status") != "OK":
            st = {"HTTP_404": "NO_DATA", "REFUSED": "BLOCKED_FOR_AI"}.get(hit["status"], "TECHNICAL_FAILURE")
            attempts.append(dict(url_or_host=url, status=st, note=(hit.get("note") or hit["status"])[:200]))
    attempts += list(res["attempts"].values())
    _write(out / "SOURCE_ATTEMPTS.csv", ATTEMPT_FIELDS, attempts)
    _coverage(res, out)
    for f in out.glob("*.csv"):  # no price-like column may exist
        with open(f, encoding="utf-8") as fh:
            header = fh.readline()
        bad = [c for c in header.strip().split(",") if PRICE_WORDS.search(c) and f.name != "SOURCE_ATTEMPTS.csv" and c not in ("url_or_host",)]
        if bad and f.name not in ("RECEIPTS.csv",):
            raise ValueError(f"price-like column in {f.name}: {bad}")


def _pct(rows, key):
    if not rows:
        return ""
    return round(100 * sum(1 for r in rows if str(r.get(key, "")).strip() != "") / len(rows), 1)


def _coverage(res, out):
    rows = []
    groups = defaultdict(list)
    for r in res["matches"]:
        groups[(r["competition"], r["season"])].append(r)
    evg = defaultdict(list)
    for e in res["events"]:
        evg[(e["competition"], e["season"])].append(e)
    for key in sorted(set(groups) | set(evg)):
        comp, season = key
        ms, evs = groups.get(key, []), evg.get(key, [])
        linked = [e for e in evs if e["draw_page_status"] not in ("NO_ARTICLE", "HTTP_404")]
        parsed = [e for e in evs if e.get("matches_found")]
        main = [m for m in ms if m["stage"] == "main"]
        expected_main = sum(max(int(e.get("draw_size_listed") or 0) - 1, 0) for e in parsed)
        fields = {f: _pct(main, f) for f in ("winner_seed", "winner_country", "s1_w", "s1_tb", "winner_wiki", "surface",
                                              "indoor", "tourney_start", "match_date", "duration_min")}
        note = (f"events listed {len(evs)}, with draw article {len(linked)}, parsed {len(parsed)}; main-draw matches "
                f"{len(main)} vs about {expected_main} expected from listed draw sizes (byes and walkovers reduce it); "
                f"qualifying {len(ms) - len(main)}; field % (main draw): " + ", ".join(f"{k}={v}" for k, v in fields.items()))
        rows.append(dict(competition=comp, season=season, table="MATCHES", rows=len(ms), games_expected=expected_main or "",
                         games_found=len(main), completeness_note=note))
    pl = list(res["players"].values())
    linked = [p for p in pl if p["page_status"] == "OK"]
    rows.append(dict(competition="Tennis/all", season="2021-2026", table="PLAYERS", rows=len(pl), games_expected="", games_found="",
                     completeness_note="with infobox %d; field %% of all players: " % len(linked) + ", ".join(
                         f"{k}={_pct(pl, k)}" for k in ("country", "birth_date", "height_cm", "hand", "backhand", "turned_pro",
                                                       "career_high_rank"))))
    rows.append(dict(competition="Tennis/all", season="2021-2026", table="COACHES", rows=len(res["coaches"]), games_expected="",
                     games_found="", completeness_note=f"players with >=1 coach listed: {len({c['player_wiki'] for c in res['coaches']})} of {len(linked)} with infobox"))
    rk = defaultdict(list)
    for r in res["ranks"]:
        rk[(r["tour"], r["season"])].append(r)
    for (t, s), rs in sorted(rk.items()):
        rows.append(dict(competition=f"Tennis/{t}", season=s, table="RANKINGS", rows=len(rs), games_expected="", games_found="",
                         completeness_note="seeded players only, rank and points at event start; no weekly full ranking source permitted"))
    st = defaultdict(list)
    for r in res["stats"]:
        st[(r["competition"], r["season"])].append(r)
    for (c, s), rs in sorted(st.items()):
        rows.append(dict(competition=c, season=s, table="MATCH_STATS", rows=len(rs), games_expected="",
                         games_found=len({r['mcp_match_id'] for r in rs}),
                         completeness_note="charted matches only (volunteer Match Charting Project); linked to MATCHES: "
                                           f"{_pct(rs, 'matched_match_id')}%; field %: " + ", ".join(
                             f"{k}={_pct(rs, k)}" for k in ("aces", "dfs", "first_in", "bp_saved", "return_pts_won", "winners", "unforced"))))
    _write(out / "COVERAGE.csv", ("competition", "season", "table", "rows", "games_expected", "games_found", "completeness_note"), rows)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--cache", type=Path, required=True, help="folder OUTSIDE the repository for raw bodies")
    p.add_argument("--years", default=",".join(map(str, YEARS)))
    p.add_argument("--stage", default="all", choices=("all", "draws", "build"))
    p.add_argument("--out", type=Path, default=OUT)
    p.add_argument("--tours", default="ATP,WTA,W125,CH", help="subset of ATP,WTA,W125,CH (download order follows priority)")
    a = p.parse_args(argv)
    years = tuple(int(y) for y in a.years.split(","))
    stages = {"all": ("draws", "players"), "draws": ("draws",), "build": ()}[a.stage]
    t0, started = time.monotonic(), _now()
    res = run(a.cache, years, stages, offline=a.stage == "build", tours=tuple(a.tours.split(",")))
    write_outputs(res, a.out, started, (time.monotonic() - t0) / 60)
    print(dict(events=len(res["events"]), matches=len(res["matches"]), players=len(res["players"]), coaches=len(res["coaches"]),
               rankings=len(res["ranks"]), match_stats=len(res["stats"]), unparsed=len(res["unparsed"]),
               new_downloads=res["get"].new, minutes=round((time.monotonic() - t0) / 60, 1)))


if __name__ == "__main__":
    main()
