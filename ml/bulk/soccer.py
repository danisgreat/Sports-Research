"""Soccer bulk stats history (BULK-v2, release v30.1): results, goals, cards, substitutions, line-ups, player match lines,
squads, managers and round-by-round tables from open, permitted sources only.

Usage (from the repository root)::

    python -m ml.bulk.soccer --cache ~/sports_bulk_cache/soccer            # download what is missing, then build
    python -m ml.bulk.soccer --cache ~/sports_bulk_cache/soccer --offline  # rebuild from the raw cache only
    python -m ml.bulk.soccer --cache ... --refresh-current                              # re-read the in-progress season files

Every request goes through ``ml.bulk_history.fetch`` (the one checked fetcher: robots rules for all eight AI agent names
are read before each request and redirects are checked). Raw bodies stay in the cache folder outside the repository, with
a url -> sha index (``url_index.json``) so a re-run downloads nothing it already has. At least 1.0 s passes between two
requests to one host; 429/5xx back off 30 s, then 120 s, then give up and log the failure.

Sources used (robots and terms read on 6 December 2026; see research/bulk_history/soccer/v30.1/PROVENANCE.md):
- openfootball Football.TXT country repositories on raw.githubusercontent.com (no robots file; public domain / CC0):
  england, deutschland, espana, italy, europe, champions-league, world, south-america. File lists come from the
  documented GitHub REST "git trees" endpoint (api.github.com, no robots file). The 2025-26 "-full" files carry kickoff
  time zone, venue, attendance, referees, line-ups with substitutions, bookings and goal minutes.
- OpenLigaDB (api.openligadb.de, no robots file; data under the Open Database License 1.0; the site's own terms invite
  automated retrieval with caching and back-off): 1./2./3. Bundesliga season match files with goal events and the
  official Bundesliga table. Attribution: "Daten von OpenLigaDB (www.openligadb.de), lizenziert unter ODbL 1.0".
- English Wikipedia /wiki/ article pages (robots ALLOWED; text CC BY-SA 4.0): league season articles' "Personnel and
  kits" and "Managerial changes" tables. /w/api.php and action=raw are blocked by robots and are never used.

Terms refused (no bulk download): premierleague.com (terms page answers 503 to the checked fetcher, so unread terms are
not permission), bundesliga.com (reserves text-and-data mining, bars bots), ligue1.com (no reproduction), eredivisie.nl
(bars scrapers/robots), uefa.com (bars systematic collection and robots), aleagues.com.au, mlssoccer.com (bars spidering
and scraping), 11v11.com (personal use only), soccerway / flashscore / betexplorer (Livesport terms bar scraping and
extraction), fotmob.com (bars robots and systematic use), whoscored.com (terms page refuses the fetcher), StatsBomb open
data (user agreement 1.2.1 forbids distributing or reproducing the data to any third party, so no StatsBomb rows are
committed). Robots-refused or unknown: football-data.co.uk, fbref, understat, transfermarkt, worldfootball.net, kicker,
sofascore, footystats, besoccer, zerozero, espn, skysports, bbc, api.clubelo.com, fotmob.com/api, laliga.com.

No odds, lines or prices are read; none of these sources carries them, and every table is written from an allow-list.
Captured today means known today: these rows are history for future cards and studies, never point-in-time evidence.
"""
from __future__ import annotations

import argparse
import csv
import difflib
import hashlib
import html
import json
import re
import time
import unicodedata
import urllib.error
import urllib.parse
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

from ml.bulk_history import ROOT, _now, _write, fetch
from ml import source_audit

OUT = ROOT / "research" / "bulk_history" / "soccer" / "v30.1"
DATASET = "soccer_v30_1"
RAW = "https://raw.githubusercontent.com/openfootball"
TREE = "https://api.github.com/repos/openfootball/{repo}/git/trees/master?recursive=1"
OLDB = "https://api.openligadb.de"
WIKI = "https://en.wikipedia.org/wiki/"

SEASONS = ("2020-21", "2021-22", "2022-23", "2023-24", "2024-25", "2025-26", "2026-27")
YEARS = ("2020", "2021", "2022", "2023", "2024", "2025", "2026")
CURRENT = ("2025-26", "2026-27", "2025", "2026")

# (repo, path regex with a "season" group, competition, tier) -- the "-full" variant is preferred when both exist
OPENFOOTBALL = (
    ("england", r"(?P<season>\d{4}-\d\d)/1-premierleague(?P<full>-full)?\.txt", "Soccer/Premier League"),
    ("england", r"(?P<season>\d{4}-\d\d)/2-championship(?P<full>-full)?\.txt", "Soccer/EFL Championship"),
    ("deutschland", r"(?P<season>\d{4}-\d\d)/1-bundesliga(?P<full>-full)?\.txt", "Soccer/Bundesliga"),
    ("deutschland", r"(?P<season>\d{4}-\d\d)/2-bundesliga2(?P<full>-full)?\.txt", "Soccer/2. Bundesliga"),
    ("deutschland", r"(?P<season>\d{4}-\d\d)/3-liga3(?P<full>-full)?\.txt", "Soccer/3. Liga"),
    ("espana", r"(?P<season>\d{4}-\d\d)/1-liga(?P<full>-full)?\.txt", "Soccer/La Liga"),
    ("espana", r"(?P<season>\d{4}-\d\d)/2-liga2(?P<full>-full)?\.txt", "Soccer/Segunda Division"),
    ("italy", r"(?P<season>\d{4}-\d\d)/1-seriea(?P<full>-full)?\.txt", "Soccer/Serie A"),
    ("italy", r"(?P<season>\d{4}-\d\d)/2-serieb(?P<full>-full)?\.txt", "Soccer/Serie B"),
    ("europe", r"france/(?P<season>\d{4}-\d\d)_fr1(?P<full>-full)?\.txt", "Soccer/Ligue 1"),
    ("europe", r"france/(?P<season>\d{4}-\d\d)_fr2(?P<full>-full)?\.txt", "Soccer/Ligue 2"),
    ("europe", r"netherlands/(?P<season>\d{4}-\d\d)_nl1(?P<full>-full)?\.txt", "Soccer/Eredivisie"),
    ("europe", r"portugal/(?P<season>\d{4}-\d\d)_pt1(?P<full>-full)?\.txt", "Soccer/Primeira Liga"),
    ("europe", r"scotland/(?P<season>\d{4}-\d\d)_sco1(?P<full>-full)?\.txt", "Soccer/Scottish Premiership"),
    ("europe", r"turkey/(?P<season>\d{4}-\d\d)_tr1(?P<full>-full)?\.txt", "Soccer/Super Lig"),
    ("champions-league", r"(?P<season>\d{4}-\d\d)/(?P<q>cl|clq)(?P<full>-full)?\.txt", "Soccer/UEFA Champions League"),
    ("champions-league", r"(?P<season>\d{4}-\d\d)/(?P<q>el|elq)(?P<full>-full)?\.txt", "Soccer/UEFA Europa League"),
    ("champions-league", r"(?P<season>\d{4}-\d\d)/(?P<q>conf|confq)(?P<full>-full)?\.txt", "Soccer/UEFA Conference League"),
    ("world", r"north-america/major-league-soccer/(?P<season>\d{4})_mls(?P<full>-full)?\.txt", "Soccer/MLS"),
    ("world", r"north-america/mexico/(?P<season>\d{4}-\d\d)_mx1(?P<full>-full)?\.txt", "Soccer/Liga MX"),
    ("world", r"pacific/australia/(?P<season>\d{4}-\d\d)_au1(?P<full>-full)?\.txt", "Soccer/A-League Men"),
    ("south-america", r"brazil/(?P<season>\d{4})_br1(?P<full>-full)?\.txt", "Soccer/Brasileirao Serie A"),
    ("south-america", r"copa-libertadores/(?P<season>\d{4})_copal(?P<full>-full)?\.txt", "Soccer/Copa Libertadores"),
)
TOP10 = ("Soccer/Premier League", "Soccer/La Liga", "Soccer/Bundesliga", "Soccer/Serie A", "Soccer/Ligue 1",
         "Soccer/UEFA Champions League", "Soccer/Eredivisie", "Soccer/Primeira Liga", "Soccer/MLS", "Soccer/EFL Championship")
OPENLIGA = (("bl1", "Soccer/Bundesliga"), ("bl2", "Soccer/2. Bundesliga"), ("bl3", "Soccer/3. Liga"))

# league-phase matches per season (regular season only; play-offs, relegation play-offs and finals are extra)
EXPECTED = {
    "Soccer/Premier League": 380, "Soccer/EFL Championship": 552, "Soccer/La Liga": 380, "Soccer/Serie A": 380,
    "Soccer/Bundesliga": 306, "Soccer/2. Bundesliga": 306, "Soccer/3. Liga": 380, "Soccer/Segunda Division": 462,
    "Soccer/Serie B": 380, "Soccer/Eredivisie": 306, "Soccer/Primeira Liga": 306, "Soccer/Brasileirao Serie A": 380,
    "Soccer/Ligue 1": {"2020-21": 380, "2021-22": 380, "2022-23": 380},
    "Soccer/Ligue 2": {"2020-21": 380, "2021-22": 380, "2022-23": 380, "2023-24": 380},
    "Soccer/UEFA Champions League": {"2020-21": 125, "2021-22": 125, "2022-23": 125, "2023-24": 125, "2024-25": 189,
                                     "2025-26": 189},
}
EXPECTED_DEFAULT = {"Soccer/Ligue 1": 306, "Soccer/Ligue 2": 306}

MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
PRICE_WORDS = re.compile(r"odds|line|spread|price|moneyline|\bats\b|implied|handicap", re.I)


# ------------------------------------------------------------------ fetching
class Fetcher:
    """The one checked fetcher, with a url -> sha cache index, per-host politeness and back-off."""

    def __init__(self, cache: Path, offline: bool = False, refresh=()):
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.index_path = self.cache / "url_index.json"
        self.index = json.loads(self.index_path.read_text(encoding="utf-8")) if self.index_path.exists() else {}
        self.offline, self.refresh = offline, tuple(refresh)
        self.receipts, self.attempts, self.last, self.delay = [], [], {}, {}
        self.refreshed, self.used = set(), set()

    def _delay(self, host: str) -> float:
        if host not in self.delay:
            http, text = source_audit.robots(host)
            d = 1.0
            if text and http == "200":
                try:
                    cd = source_audit._parser(text).crawl_delay("*")
                    d = max(d, float(cd or 0))
                except Exception:
                    pass
            self.delay[host] = d
        return self.delay[host]

    def get(self, url: str) -> bytes | None:
        self.used.add(url)
        entry = self.index.get(url)
        fresh = any(tok in url for tok in self.refresh)
        if entry and entry.get("status") == "OK" and (self.cache / entry["sha256"]).is_file() and (self.offline or not fresh or url in self.refreshed):
            return (self.cache / entry["sha256"]).read_bytes()
        if entry and entry.get("status") == "NOT_FOUND" and not fresh:
            return None
        if self.offline:
            return None
        host = urllib.parse.urlparse(url).hostname
        for attempt, backoff in enumerate((30, 120, None)):
            wait = self.last.get(host, 0) + self._delay(host) - time.time()
            if wait > 0:
                time.sleep(wait)
            self.last[host] = time.time()
            try:
                raw = fetch(url, self.cache, DATASET, self.receipts)
            except urllib.error.HTTPError as exc:
                if exc.code in (404, 410):
                    self.index[url] = dict(status="NOT_FOUND", sha256="", retrieved_at=_now())
                    self._save()
                    return None
                if (exc.code == 429 or exc.code >= 500) and backoff:
                    time.sleep(backoff)
                    continue
                self.attempts.append(dict(url_or_host=url, status="TECHNICAL_FAILURE", note=f"HTTP {exc.code} after {attempt + 1} tries"))
                return None
            except Exception as exc:          # refusals by the fetcher are logged, never worked around
                msg = str(exc)
                status = next((s for s in ("BLOCKED_FOR_AI", "BLOCKED_FOR_ALL", "RULES_UNKNOWN") if s in msg), "TECHNICAL_FAILURE")
                if status == "TECHNICAL_FAILURE" and backoff and attempt < 2:
                    time.sleep(backoff)
                    continue
                self.attempts.append(dict(url_or_host=url, status=status, note=msg[:160]))
                return None
            r = self.receipts[-1]
            self.index[url] = dict(status="OK", sha256=r["sha256"], retrieved_at=r["retrieved_at"], bytes=r["bytes"])
            self.refreshed.add(url)
            self._save()
            return raw
        return None

    def _save(self):
        self.index_path.write_text(json.dumps(self.index, indent=0, sort_keys=True), encoding="utf-8")

    def sha(self, url: str) -> str:
        return (self.index.get(url) or {}).get("sha256", "")


# ------------------------------------------------------------------ Football.TXT parser
SCORE = re.compile(
    r"(?:(?P<p1>\d+)-(?P<p2>\d+)\s*(?:pen\.?|p\.)\s*)?"
    r"(?:(?P<e1>\d+)-(?P<e2>\d+)\s*a\.?e\.?t\.?\s*)?"
    r"(?:(?P<f1>\d+)-(?P<f2>\d+)(?![\d.]))?"
    r"\s*(?:\((?P<a1>\d+)-(?P<a2>\d+)(?:\s*,\s*(?P<b1>\d+)-(?P<b2>\d+))?\))?")
STATUS_WORDS = re.compile(r"\[?\b(abd|abandoned|awd|awarded|postp|postponed|canc|cancelled|n/p|annulled|w/o)\b\.?\]?", re.I)
DATE_RE = re.compile(r"^\s*\[?(?:(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*\.?,?\s+)?(?P<mon>Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?"
                     r"\s*/?\s*(?P<day>\d{1,2})(?:,?\s+(?P<year>\d{4}))?\]?(?P<rest>.*)$", re.I)
TIME_RE = re.compile(r"^\s*(?P<h>\d{1,2})[:.](?P<m>\d\d)(?:\s*(?P<tz>UTC[+-]\d+(?::\d\d)?))?\s+")
MINUTE = re.compile(r"(?P<m>\d{1,3})(?:\+(?P<x>\d{1,2}))?'\s*(?:\((?P<k>p|pen|og|o\.g\.)\))?", re.I)
COUNTRY = re.compile(r"\s*\((?P<c>[A-Z]{3})\)\s*$")


def _score(text: str) -> dict | None:
    """Regulation (90'), half-time, after-extra-time and penalty scores, kept separate (repository rule)."""
    m = SCORE.match(text.strip())
    if not m or not any(m.group(k) for k in ("p1", "e1", "f1", "a1")):
        return None
    g = {k: (int(v) if v is not None else None) for k, v in m.groupdict().items()}
    out = dict(ft=None, ht=None, aet=None, pen=None, rest=text.strip()[m.end():].strip())
    if g["p1"] is not None:
        out["pen"] = (g["p1"], g["p2"])
    if g["e1"] is not None:
        out["aet"] = (g["e1"], g["e2"])
    if g["f1"] is not None:
        out["ft"] = (g["f1"], g["f2"])
        if g["a1"] is not None:
            out["ht"] = (g["a1"], g["a2"])
    elif g["a1"] is not None:          # "(90' score, half-time)" after a pen./a.e.t. prefix
        if g["b1"] is not None:
            out["ft"], out["ht"] = (g["a1"], g["a2"]), (g["b1"], g["b2"])
        elif out["aet"] is not None or out["pen"] is not None:
            out["ft"] = (g["a1"], g["a2"])
    if out["pen"] is not None and out["aet"] is None and out["ft"] is None:
        return None
    return out


def _split_team(name: str) -> tuple[str, str]:
    name = name.strip()
    m = COUNTRY.search(name)
    return (name[:m.start()].strip(), m.group("c")) if m else (name, "")


def _match_line(body: str) -> dict | None:
    """'Team1 v Team2  1-0 (0-0)', 'Team1  1-0 (0-0)  Team2', 'Team1 v Team2' (unplayed)."""
    body = re.sub(r"\s+@\s+.*$", "", body).rstrip()
    status = ""
    sm = STATUS_WORDS.search(body)
    if sm:
        status = sm.group(1).lower().rstrip(".")
        body = (body[:sm.start()] + " " + body[sm.end():]).strip()
    m = re.match(r"^(?P<t1>.+?)\s+(?:v|vs\.?|-)\s+(?P<t2>.+?)(?:\s{2,}(?P<sc>\d.*))?$", body)
    if m and not re.search(r"\d+-\d+", m.group("t1")):
        t2, sc = m.group("t2").strip(), m.group("sc")
        if sc is None:                 # a single space before the score
            mm = re.match(r"^(?P<t2>.*?\D)\s+(?P<sc>\d+-\d+.*)$", t2)
            if mm and _score(mm.group("sc")):
                t2, sc = mm.group("t2"), mm.group("sc")
        res = _score(sc) if sc else None
        if sc and res is None:
            return None
        return dict(t1=m.group("t1"), t2=t2, score=res, status=status)
    m = re.match(r"^(?P<t1>.*?\D)\s+(?P<sc>(?:\d+-\d+\s*(?:pen\.?|a\.?e\.?t\.?)?\s*)+(?:\(\d+-\d+(?:,\s*\d+-\d+)?\))?)"
                 r"\s+(?P<t2>(?!\d+-\d)(?!a\.e\.t)(?!pen\.)[^\s(].*)$", body)
    if m:
        res = _score(m.group("sc"))
        if res:
            return dict(t1=m.group("t1"), t2=m.group("t2"), score=res, status=status)
    return None


def _goal_items(text: str) -> list[dict]:
    out, last = [], ""
    for item in re.split(r",(?![^(]*\))", text):
        item = item.strip()
        if not item:
            continue
        first = MINUTE.search(item)
        if not first:
            continue
        name = item[:first.start()].strip() or last
        last = name
        for mm in MINUTE.finditer(item):
            k = (mm.group("k") or "").lower()
            out.append(dict(player=name, minute=int(mm.group("m")), stoppage=int(mm.group("x") or 0),
                            kind="OWN_GOAL" if k in ("og", "o.g.") else "PENALTY_GOAL" if k in ("p", "pen") else "GOAL"))
    return out


def _goals(text: str, final: tuple | None) -> tuple[list, list]:
    inner = text.strip()
    inner = inner[1:-1] if inner[:1] in "([" and inner[-1:] in ")]" else inner.strip("()[]")
    if ";" in inner:
        h, a = inner.split(";", 1)
        return _goal_items(h), _goal_items(a)
    goals = _goal_items(inner)
    if final and final[0] == 0 and final[1] > 0:
        return [], goals
    return goals, []


def _split_depth0(text: str, sep: str) -> list[str]:
    parts, depth, cur, i = [], 0, "", 0
    while i < len(text):
        ch = text[i]
        depth += ch == "("
        depth -= ch == ")"
        if depth == 0 and text.startswith(sep, i):
            parts.append(cur)
            cur, i = "", i + len(sep)
            continue
        cur += ch
        i += 1
    parts.append(cur)
    return [p.strip() for p in parts if p.strip()]


def _lineup(text: str) -> list[dict]:
    """'GK - D1, D2 (60' S1), ... - M1 [c] ...' -> one row per player with on/off minutes (subs listed as used)."""
    players = []

    def player(chunk: str, group: int, on: int | None, replaced: str = ""):
        chunk = chunk.strip()
        m = re.match(r"^(?P<name>[^(]+?)\s*(?P<cap>\[c\])?\s*(?:\((?P<sub>.*)\))?\s*$", chunk)
        if not m:
            return None
        row = dict(player=m.group("name").replace("[c]", "").strip(), captain="Y" if m.group("cap") or "[c]" in m.group("name") else "",
                   line=group, on=on, off=None, replaced=replaced)
        players.append(row)
        cur = row
        for s in _split_depth0(m.group("sub") or "", ","):
            mm = re.match(r"^(?P<m>\d{1,3})(?:\+(?P<x>\d+))?'\s*(?P<rest>.*)$", s.strip())
            if mm:                         # "(60' A, 80' B)": A replaces this player, then B replaces A
                cur["off"] = int(mm.group("m"))
                nxt = player(mm.group("rest"), group, int(mm.group("m")), cur["player"])
                cur = nxt or cur
        return row

    for g, grp in enumerate(_split_depth0(text, " - "), 1):
        for chunk in _split_depth0(grp, ","):
            player(chunk, g, None)
    return players


def parse_fbtxt(text: str, season: str) -> list[dict]:
    """Parse one Football.TXT file into match dicts (scores, goals, line-ups, bookings, referees, venue, attendance)."""
    lines = text.replace("\r\n", "\n").split("\n")
    first_year = int(season[:4])
    cur_year, last_month, cur_date, cur_time, cur_tz = first_year, None, None, "", ""
    venue = attendance = ""
    rnd, matches, m = "", [], None
    block, block_side = None, None
    i = 0

    span = None                        # the file header's date range decides the year of a date written without one
    for ln in lines[:12]:
        hm = re.match(r"^#\s*Dates?\s+(.*)$", ln)
        if hm:
            ds = re.findall(r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(\d{1,2})(?:\s+(\d{4}))?", hm.group(1))
            if len(ds) == 2 and (ds[0][2] or ds[1][2]):
                y1, y0 = int(ds[1][2] or ds[0][2]), int(ds[0][2] or ds[1][2])
                try:
                    a, b = date(y0, MONTHS[ds[0][0].lower()], int(ds[0][1])), date(y1, MONTHS[ds[1][0].lower()], int(ds[1][1]))
                    span = (a, b) if a <= b else None
                except ValueError:
                    span = None
            break

    def set_date(mon: int, day: int, year: int | None):
        nonlocal cur_year, last_month, cur_date
        if year:
            cur_year = year
        else:
            fits = []
            if span:
                for y in range(span[0].year, span[1].year + 1):
                    try:
                        d = date(y, mon, day)
                    except ValueError:
                        continue
                    if (span[0] - d).days <= 3 and (d - span[1]).days <= 3:
                        fits.append(y)
            if len(fits) == 1:
                cur_year = fits[0]
            elif len(fits) > 1 and cur_date:
                prev = date.fromisoformat(cur_date)
                cur_year = min(fits, key=lambda y: abs((date(y, mon, min(day, 28)) - prev).days))
            elif last_month is not None and mon < last_month and last_month - mon > 5:
                cur_year += 1
            elif last_month is not None and mon > last_month and mon - last_month > 6:
                cur_year -= 1
        last_month = mon
        try:
            cur_date = date(cur_year, mon, day).isoformat()
        except ValueError:
            cur_date = None

    while i < len(lines):
        raw = lines[i]
        i += 1
        line = raw.split(" #")[0].rstrip() if not raw.lstrip().startswith("#") else ""
        s = line.strip()
        if not s or s.startswith("="):
            block = None
            continue
        if s[0] in "▪»" or re.match(r"^(Matchday|Round|Group [A-L]$|Regular Season|Playoffs?|Final|Semi|Quarter|Knockout|League|Play-off)", s) and \
                not _match_line(s) and not DATE_RE.match(s):
            rnd = s.lstrip("▪» ").strip()
            continue
        # goal list: "(Name 12', Name 30'; Name 45')" possibly wrapped over several lines
        if s[0] in "([" and m is not None and not m.get("_goals_done"):
            buf = s
            while buf.count("(") + buf.count("[") > buf.count(")") + buf.count("]") and i < len(lines):
                buf += " " + lines[i].strip()
                i += 1
            final = m["aet"] or m["ft"]
            h, a = _goals(buf, final)
            m["goals"] = [dict(g, side="home") for g in h] + [dict(g, side="away") for g in a]
            m["_goals_done"] = True
            continue
        # "-full" blocks: line-ups, bookings, referees
        lm = re.match(r"^(?P<team>[^:()]{2,60}):\s+(?P<rest>.+)$", s)
        if m is not None and lm and lm.group("team").strip() in (m["home_raw"], m["away_raw"]) and not raw.startswith("  " * 4):
            side = "home" if lm.group("team").strip() == m["home_raw"] else "away"
            buf = lm.group("rest")
            while i < len(lines) and lines[i].startswith("      ") and not re.match(r"^\s*(Yellow|Red|Yellow/Red|Yellow-Red|Refs?)\s*:", lines[i]):
                buf += " " + lines[i].strip()
                i += 1
            m["lineups"][side] = _lineup(buf)
            m["line_groups"][side] = "-".join(str(n) for n in Counter(p["line"] for p in m["lineups"][side] if p["on"] is None).values())
            block_side = side
            continue
        cm = re.match(r"^(?P<kind>Yellow/Red|Yellow-Red|2nd Yellow|Yellow|Red)\s*:\s*(?P<rest>.+)$", s)
        if m is not None and cm and block_side:
            kind = {"yellow": "YELLOW_CARD", "red": "RED_CARD"}.get(cm.group("kind").lower(), "SECOND_YELLOW")
            for it in _goal_items(cm.group("rest")):
                m["cards"].append(dict(side=block_side, player=it["player"], minute=it["minute"], stoppage=it["stoppage"], kind=kind))
            continue
        rm = re.match(r"^Refs?\s*:\s*(?P<rest>.+)$", s)
        if m is not None and rm:
            m["refs"] = [r.strip() for r in rm.group("rest").split(",") if r.strip()]
            continue
        dm = DATE_RE.match(s)
        if dm and MONTHS.get(dm.group("mon")[:3].lower()):
            set_date(MONTHS[dm.group("mon")[:3].lower()], int(dm.group("day")), int(dm.group("year")) if dm.group("year") else None)
            rest = dm.group("rest").strip()
            cur_time = cur_tz = venue = attendance = ""
            tm = TIME_RE.match(rest + " ")
            if tm:
                cur_time, cur_tz = f"{int(tm.group('h')):02d}:{tm.group('m')}", tm.group("tz") or ""
                rest = (rest + " ")[tm.end():].strip()
            vm = re.match(r"^@\s*(?P<v>.*?)(?:,\s*Att:\s*(?P<a>[\d,.]+))?$", rest)
            if vm:
                venue, attendance = vm.group("v").strip(), (vm.group("a") or "").replace(",", "").replace(".", "")
            continue
        body = s
        tm = TIME_RE.match(body + " ")
        if tm:
            cur_time, cur_tz = f"{int(tm.group('h')):02d}:{tm.group('m')}", tm.group("tz") or cur_tz
            body = (body + " ")[tm.end():].strip()
        inline_venue = ""
        vm = re.search(r"\s+@\s+(?P<v>[^,]+(?:,[^,]+)?)\s*$", body)
        if vm:
            inline_venue = vm.group("v").strip()
        ml = _match_line(body)
        if ml and cur_date:
            h, hc = _split_team(ml["t1"])
            a, ac = _split_team(ml["t2"])
            sc = ml["score"] or {}
            m = dict(date=cur_date, time=cur_time, tz=cur_tz, round=rnd, home=h, away=a, home_country=hc, away_country=ac,
                     home_raw=ml["t1"].strip(), away_raw=ml["t2"].strip(), ft=sc.get("ft"), ht=sc.get("ht"), aet=sc.get("aet"),
                     pen=sc.get("pen"), status=ml["status"], venue=venue or inline_venue, attendance=attendance,
                     goals=[], cards=[], lineups={}, line_groups={}, refs=[], note=sc.get("rest", ""))
            matches.append(m)
            block_side = None
            # in "-full" files the team names in line-up blocks are the plain names
            m["home_raw"], m["away_raw"] = h, a
            continue
    for x in matches:
        x.pop("_goals_done", None)
    return matches


# ------------------------------------------------------------------ helpers
def _norm(name: str) -> str:
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    drop = {"fc", "sv", "vfl", "vfb", "tsg", "sc", "bv", "cf", "ac", "afc", "fsv", "1", "ssv", "spvgg", "sg", "tsv", "e", "v", "ev",
            "club", "de", "the", "1899", "04", "05", "09", "96", "98", "1846", "1860", "1900", "1910", "1907", "fk", "sk"}
    alias = {"la": "los angeles", "rb": "red bulls", "nyc": "new york city", "kc": "kansas city", "utd": "united", "man": "manchester",
             "st": "saint", "psg": "paris saint germain", "atl": "atletico", "atletico": "atletico", "internazionale": "inter",
             "munchen": "munich", "mg": "mineiro", "sg": "saint germain"}
    toks = [alias.get(t, t) for t in s.split() if t not in drop]
    return " ".join(toks)


def _sim(a: str, b: str) -> float:
    ta, tb = set(_norm(a).split()), set(_norm(b).split())
    if not ta or not tb:
        return 0.0
    j = len(ta & tb) / len(ta | tb)
    pa, pb = _norm(a).replace(" ", ""), _norm(b).replace(" ", "")
    short, long_ = sorted((pa, pb), key=len)
    if ta <= tb or tb <= ta or (short and short in long_ and len(short) >= 0.6 * len(long_)):
        j = max(j, 0.8)
    if j < 0.6:                       # spelling variants (Pafos/Paphos, Olympiacos/Olympiakos): mean best token ratio
        small, big = sorted((ta, tb), key=len)
        r = sum(max(difflib.SequenceMatcher(None, x, y).ratio() for y in big) for x in small) / len(small)
        if r >= 0.7:
            j = max(j, 0.6 * r)
    return j


def _mid(*parts) -> str:
    return hashlib.sha1("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:16]


def _season_of(comp_season: str) -> str:
    return comp_season


# ------------------------------------------------------------------ openfootball
def openfootball(fx: Fetcher) -> tuple[list, list]:
    """Returns (files, attempts): one row per chosen source file with its parsed matches."""
    files, attempts = [], []
    repos = sorted({r for r, _, _ in OPENFOOTBALL})
    trees = {}
    for repo in repos:
        url = TREE.format(repo=repo)
        raw = fx.get(url)
        if raw is None:
            attempts.append(dict(url_or_host=url, status="TECHNICAL_FAILURE", note="tree listing unavailable"))
            continue
        trees[repo] = [x["path"] for x in json.loads(raw)["tree"] if x["type"] == "blob"]
    chosen = {}
    for repo, pat, comp in OPENFOOTBALL:
        for path in trees.get(repo, []):
            mm = re.fullmatch(pat, path)
            if not mm:
                continue
            season = mm.group("season")
            if season not in SEASONS and season not in YEARS:
                continue
            q = mm.groupdict().get("q") or ""
            key = (comp, season, q.endswith("q"))
            full = bool(mm.group("full"))
            if key not in chosen or (full and not chosen[key][1]):
                chosen[key] = (path, full, repo)
    for (comp, season, qual), (path, full, repo) in sorted(chosen.items()):
        url = f"{RAW}/{repo}/master/{path}"
        raw = fx.get(url)
        if raw is None:
            attempts.append(dict(url_or_host=url, status="NO_DATA", note="listed in the tree but not retrievable"))
            continue
        matches = parse_fbtxt(raw.decode("utf-8", "replace"), season)
        files.append(dict(competition=comp, season=season, qualifying=qual, full=full, url=url, sha=fx.sha(url), matches=matches))
    for repo in ("england", "deutschland", "espana", "italy"):
        for path in trees.get(repo, []):
            mm = re.fullmatch(r"(?P<season>\d{4}-\d\d)/squads/(?P<club>[a-z0-9_]+)\.txt", path)
            if mm and mm.group("season") in SEASONS:
                url = f"{RAW}/{repo}/master/{path}"
                raw = fx.get(url)
                if raw is not None:
                    comp = {"england": "Soccer/Premier League", "deutschland": "Soccer/Bundesliga", "espana": "Soccer/La Liga",
                            "italy": "Soccer/Serie A"}[repo]
                    files.append(dict(competition=comp, season=mm.group("season"), squad=True, url=url, sha=fx.sha(url),
                                      text=raw.decode("utf-8", "replace")))
    return files, attempts


def parse_squad(text: str) -> tuple[str, list]:
    team, rows = "", []
    for line in text.splitlines():
        if line.startswith("="):
            team = line.strip("= ").split(" - ")[0].strip()
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 3 and re.fullmatch(r"\d{1,3}|", parts[0]) and parts[1]:
            name, nat = parts[1], ""
            mm = COUNTRY.search(name)
            if mm:
                name, nat = name[:mm.start()].strip(), mm.group("c")
            pos = parts[2] if len(parts) > 2 and re.fullmatch(r"GK|DF|MF|FW", parts[2]) else ""
            by = next((re.search(r"\d{4}", p).group(0) for p in parts if p.startswith("b.") and re.search(r"\d{4}", p)), "")
            prev = parts[4] if len(parts) > 4 else ""
            rows.append(dict(shirt=parts[0], player=name, nationality=nat, position=pos, birth_year=by, previous_club=prev))
    return team, rows


# ------------------------------------------------------------------ OpenLigaDB
def openliga(fx: Fetcher) -> tuple[list, list, list]:
    """Season match files and end tables for 1./2./3. Bundesliga."""
    out, tables, attempts = [], [], []
    for code, comp in OPENLIGA:
        for season in SEASONS:
            y = season[:4]
            url = f"{OLDB}/getmatchdata/{code}/{y}"
            raw = fx.get(url)
            if raw is None:
                attempts.append(dict(url_or_host=url, status="NO_DATA", note="no season file"))
                continue
            data = json.loads(raw)
            if not data:
                continue
            out.append(dict(competition=comp, season=season, url=url, sha=fx.sha(url), matches=data))
            turl = f"{OLDB}/getbltable/{code}/{y}"
            traw = fx.get(turl)
            if traw:
                for pos, t in enumerate(json.loads(traw), 1):
                    tables.append(dict(competition=comp, season=season, position=pos, team=t.get("teamName", ""),
                                       played=t.get("matches"), won=t.get("won"), drawn=t.get("draw"), lost=t.get("lost"),
                                       goals_for=t.get("goals"), goals_against=t.get("opponentGoals"), goal_diff=t.get("goalDiff"),
                                       points=t.get("points"), source="OpenLigaDB", source_url=turl))
    return out, tables, attempts


# ------------------------------------------------------------------ Wikipedia
class _Tables(HTMLParser):
    """Collects wikitables with the most recent h2/h3/h4 heading text; handles rowspan/colspan."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self.heading, self.in_h, self.hbuf = [], "", False, ""
        self.stack, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("h2", "h3", "h4"):
            self.in_h, self.hbuf = True, ""
        if tag in ("sup", "style") or (tag == "span" and "sortkey" in (a.get("class") or "")):
            self.skip += 1
        if tag == "table":
            self.stack.append(dict(heading=self.heading, cls=a.get("class") or "", rows=[], row=None, cell=None))
        elif self.stack:
            t = self.stack[-1]
            if tag == "tr":
                t["row"] = []
            elif tag in ("td", "th") and t["row"] is not None:
                t["cell"] = dict(text="", th=tag == "th", rs=int(re.sub(r"\D", "", a.get("rowspan") or "1") or 1),
                                 cs=int(re.sub(r"\D", "", a.get("colspan") or "1") or 1))
            elif tag == "br" and t["cell"] is not None:
                t["cell"]["text"] += " "

    def handle_endtag(self, tag):
        if tag in ("h2", "h3", "h4") and self.in_h:
            self.in_h, self.heading = False, re.sub(r"\s+", " ", self.hbuf).replace("[edit]", "").strip()
        if tag in ("sup", "style") and self.skip:
            self.skip -= 1
        if not self.stack:
            return
        t = self.stack[-1]
        if tag in ("td", "th") and t["cell"] is not None and t["row"] is not None:
            t["row"].append(t["cell"])
            t["cell"] = None
        elif tag == "tr" and t["row"] is not None:
            t["rows"].append(t["row"])
            t["row"] = None
        elif tag == "table":
            self.tables.append(self.stack.pop())

    def handle_data(self, data):
        if self.in_h:
            self.hbuf += data
        if self.skip:
            return
        if self.stack and self.stack[-1]["cell"] is not None:
            self.stack[-1]["cell"]["text"] += data


def _grid(table: dict) -> list[list]:
    grid, pending = [], {}
    for row in table["rows"]:
        out, col, cells = [], 0, list(row)
        while cells or col in pending:
            if col in pending:
                text, left, th = pending[col]
                out.append((text, th))
                if left <= 1:
                    del pending[col]
                else:
                    pending[col] = (text, left - 1, th)
                col += 1
                continue
            c = cells.pop(0)
            text = re.sub(r"\s+", " ", c["text"]).strip()
            for _ in range(c["cs"]):
                out.append((text, c["th"]))
                if c["rs"] > 1:
                    pending[col] = (text, c["rs"] - 1, c["th"])
                col += 1
        grid.append(out)
    return grid


def _wdate(text: str) -> str:
    text = re.sub(r"\[.*?\]", "", text)
    m = re.search(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", text)
    if m and m.group(2)[:3].lower() in MONTHS:
        d, mo, y = int(m.group(1)), MONTHS[m.group(2)[:3].lower()], int(m.group(3))
    else:
        m = re.search(r"([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})", text)
        if not (m and m.group(1)[:3].lower() in MONTHS):
            return ""
        d, mo, y = int(m.group(2)), MONTHS[m.group(1)[:3].lower()], int(m.group(3))
    try:
        return date(y, mo, d).isoformat()
    except ValueError:
        return ""


WIKI_TITLES = {
    "Soccer/Premier League": "{s} Premier League", "Soccer/La Liga": "{s} La Liga", "Soccer/Bundesliga": "{s} Bundesliga",
    "Soccer/Serie A": "{s} Serie A", "Soccer/Ligue 1": "{s} Ligue 1", "Soccer/Eredivisie": "{s} Eredivisie",
    "Soccer/Primeira Liga": "{s} Primeira Liga", "Soccer/EFL Championship": "{s} EFL Championship",
    "Soccer/2. Bundesliga": "{s} 2. Bundesliga", "Soccer/Segunda Division": "{s} Segunda División", "Soccer/Serie B": "{s} Serie B",
    "Soccer/Ligue 2": "{s} Ligue 2", "Soccer/Scottish Premiership": "{s} Scottish Premiership", "Soccer/Super Lig": "{s} Süper Lig",
    "Soccer/A-League Men": "{s} A-League Men", "Soccer/Liga MX": "{s} Liga MX season",
    "Soccer/MLS": "{y} Major League Soccer season", "Soccer/Brasileirao Serie A": "{y} Campeonato Brasileiro Série A",
}


def _wiki_season(comp: str, season: str) -> str | None:
    pat = WIKI_TITLES.get(comp)
    if not pat:
        return None
    if "{y}" in pat:
        return pat.format(y=season) if len(season) == 4 else None
    if len(season) != 7:
        return None
    return pat.format(s=season[:5].replace("-", "\u2013") + season[5:])


def _col(header: list[str], *keys) -> int | None:
    for k in keys:
        for i, h in enumerate(header):
            if k in h.lower():
                return i
    return None


def _num(text: str) -> str:
    t = re.sub(r"\[.*?\]|[^\d+\-\u2212]", "", text).replace("\u2212", "-")
    return t.lstrip("+") if re.fullmatch(r"[+-]?\d+", t) else ""


def wikipedia(fx: Fetcher, comps: list[tuple]) -> dict:
    """From league season articles: manager per club (personnel table), managerial changes, the article's league table,
    season leaders (scorers, assists, clean sheets, hat-tricks) and the results matrix (used to cross-check scores)."""
    res = dict(personnel=[], changes=[], attempts=[], tables=[], leaders=[], matrix=[])
    for comp, season in comps:
        title = _wiki_season(comp, season)
        if not title:
            continue
        url = WIKI + urllib.parse.quote(title.replace(" ", "_"), safe="_()")
        raw = fx.get(url)
        if raw is None:
            res["attempts"].append(dict(url_or_host=url, status="NO_DATA", note=f"no article for {comp} {season}"))
            continue
        p = _Tables()
        p.feed(raw.decode("utf-8", "replace"))
        got_p = got_t = False
        for t in p.tables:
            if "wikitable" not in t["cls"]:
                continue
            grid = _grid(t)
            if len(grid) < 2:
                continue
            header = [c[0].lower() for c in grid[0]]
            head = t["heading"].lower()
            body = [[re.sub(r"\[.*?\]", "", c[0]).strip() for c in r] for r in grid[1:] if r and not all(c[1] for c in r)]
            ti = _col(header, "team", "club")
            if ti is not None and not got_p and ("personnel" in head or "stadia" in head or "kits" in head) and \
                    _col(header, "manager", "head coach", "coach") is not None:
                mi = _col(header, "head coach", "manager", "coach")
                ci = _col(header, "captain")
                for r in body:
                    if len(r) > max(ti, mi):
                        res["personnel"].append(dict(competition=comp, season=season, team=r[ti], manager=r[mi],
                                                     captain=r[ci] if ci is not None and ci < len(r) else "", source="Wikipedia", source_url=url))
                got_p = True
            elif ti is not None and ("manag" in head or "coach" in head) and "change" in head and _col(header, "outgoing", "departing") is not None:
                oi, ii = _col(header, "outgoing", "departing"), _col(header, "incoming", "replaced", "replacement")
                mni, vi = _col(header, "manner"), _col(header, "vacancy", "date of departure", "departure")
                pi, ai = _col(header, "position"), _col(header, "appointment", "date of appointment")
                for r in body:
                    def g(ix):
                        return r[ix] if ix is not None and ix < len(r) else ""
                    if not g(oi) and not g(ii):
                        continue
                    res["changes"].append(dict(competition=comp, season=season, team=g(ti), outgoing_manager=g(oi), manner_of_departure=g(mni),
                                               date_of_vacancy=_wdate(g(vi)), position_in_table=g(pi), incoming_manager=g(ii),
                                               date_of_appointment=_wdate(g(ai)), source="Wikipedia", source_url=url))
            elif ti is not None and not got_t and "pld" in header and "pts" in header and _col(header, "pos") is not None:
                ix = {k: _col(header, k) for k in ("pos", "pld", "w", "d", "l", "gf", "ga", "gd", "pts")}
                ix["w"], ix["d"], ix["l"] = header.index("w") if "w" in header else None, header.index("d") if "d" in header else None, \
                    header.index("l") if "l" in header else None
                for r in body:
                    if len(r) < len(header) or not _num(r[ix["pos"]]):
                        continue
                    res["tables"].append(dict(competition=comp, season=season, position=_num(r[ix["pos"]]),
                                              team=re.sub(r"\s*\((C|R|Q|P|O|X|E|T)(, ?[A-Z])*\)\s*$", "", r[ti]).strip(),
                                              played=_num(r[ix["pld"]]), won=_num(r[ix["w"]]) if ix["w"] is not None else "",
                                              drawn=_num(r[ix["d"]]) if ix["d"] is not None else "", lost=_num(r[ix["l"]]) if ix["l"] is not None else "",
                                              goals_for=_num(r[ix["gf"]]) if ix["gf"] is not None else "",
                                              goals_against=_num(r[ix["ga"]]) if ix["ga"] is not None else "",
                                              goal_diff=_num(r[ix["gd"]]) if ix["gd"] is not None else "", points=_num(r[ix["pts"]]),
                                              source="Wikipedia", source_url=url))
                got_t = True
            elif ti is not None and any(k in head for k in ("scorer", "assist", "clean sheet")) and _col(header, "player") is not None:
                cat = "top_scorers" if "scorer" in head else "top_assists" if "assist" in head else "clean_sheets"
                pi_, ri = _col(header, "player"), _col(header, "rank")
                vi = next((i for i in range(len(header) - 1, -1, -1) if i not in (pi_, ti, ri)), None)
                for r in body:
                    if len(r) == len(header) and _num(r[vi]):
                        res["leaders"].append(dict(competition=comp, season=season, category=cat, rank=_num(r[ri]) if ri is not None else "",
                                                   player=r[pi_], team=r[ti], value=_num(r[vi]), date="", detail="", source_url=url))
            elif "hat-trick" in head and _col(header, "player") is not None:
                pi_, fi, oi, ri, di = (_col(header, "player"), _col(header, "for"), _col(header, "against"), _col(header, "result"),
                                       _col(header, "date"))
                for r in body:
                    if len(r) == len(header):
                        res["leaders"].append(dict(competition=comp, season=season, category="hat_tricks", rank="", player=r[pi_],
                                                   team=r[fi] if fi is not None else "", value="",
                                                   date=_wdate(r[di]) if di is not None else "",
                                                   detail=(f"v {r[oi]} " if oi is not None else "") + (r[ri] if ri is not None else ""),
                                                   source_url=url))
            elif len(header) > 8 and "home" in header[0] and ("away" in header[0] or "\\" in header[0]) and "round" not in head:
                # a "Home \\ Away" grid, whatever heading sits above it. A league whose teams meet three times shows the
                # extra meeting in a second block of columns: column j is then opponent j % teams, block j // teams
                names = [r[0] for r in body]
                blocks, rest = divmod(len(header) - 1, len(names)) if len(names) > 1 else (0, 1)
                if rest or blocks < 1:
                    continue
                for i, r in enumerate(body):
                    for j, cell in enumerate(r[1:]):
                        block, col = divmod(j, len(names))
                        sm = re.fullmatch(r"(\d+)\s*[\u2013\-]\s*(\d+)", cell.strip())
                        if sm and i != col:
                            res["matrix"].append(dict(competition=comp, season=season, home=names[i], away=names[col], block=block,
                                                      ft_home=int(sm.group(1)), ft_away=int(sm.group(2)), source_url=url))
        if not got_p:
            res["attempts"].append(dict(url_or_host=url, status="NO_DATA", note="no personnel table recognised"))
    return res


def manager_spells(personnel: list, changes: list) -> list:
    """Head coach spells per club-season: change rows in date order, closed by the personnel table's (latest) manager."""
    out = []
    by = defaultdict(list)
    for c in changes:
        by[(c["competition"], c["season"], c["team"])].append(c)
    seen = set()
    for p in personnel:
        key = (p["competition"], p["season"], p["team"])
        seen.add(key)
        ch = sorted(by.get(key, []), key=lambda c: (c["date_of_vacancy"] or c["date_of_appointment"]))
        if not ch:
            out.append(dict(competition=key[0], season=key[1], team=key[2], manager=p["manager"], role="HEAD_COACH", date_from="",
                            date_to="", how_ended="", spell_order=1, basis="PERSONNEL_TABLE", source_url=p["source_url"]))
            continue
        order, start = 0, ""
        for c in ch:
            order += 1
            out.append(dict(competition=key[0], season=key[1], team=key[2], manager=c["outgoing_manager"], role="HEAD_COACH", date_from=start,
                            date_to=c["date_of_vacancy"], how_ended=c["manner_of_departure"], spell_order=order, basis="CHANGES_TABLE",
                            source_url=c["source_url"]))
            start = c["date_of_appointment"]
        last = ch[-1]["incoming_manager"]
        out.append(dict(competition=key[0], season=key[1], team=key[2], manager=last or p["manager"], role="HEAD_COACH", date_from=start,
                        date_to="", how_ended="", spell_order=order + 1, basis="CHANGES_TABLE" if last else "PERSONNEL_TABLE",
                        source_url=p["source_url"]))
    for key, ch in by.items():          # change rows for a team the personnel table names differently
        if key in seen:
            continue
        for k, c in enumerate(sorted(ch, key=lambda c: c["date_of_vacancy"] or c["date_of_appointment"]), 1):
            out.append(dict(competition=key[0], season=key[1], team=key[2], manager=c["outgoing_manager"], role="HEAD_COACH", date_from="",
                            date_to=c["date_of_vacancy"], how_ended=c["manner_of_departure"], spell_order=k, basis="CHANGES_TABLE_ONLY",
                            source_url=c["source_url"]))
    return out


# ------------------------------------------------------------------ build
MATCH_FIELDS = ("match_id", "competition", "season", "stage", "round", "date", "kickoff_local", "kickoff_tz", "home", "away",
                "home_country", "away_country", "ft_home", "ft_away", "ht_home", "ht_away", "went_extra_time", "aet_home", "aet_away",
                "pens_home", "pens_away", "decided_by", "status", "venue", "attendance", "referee", "assistant_referees",
                "source", "source_url", "source_sha256", "goals_source")
EVENT_FIELDS = ("match_id", "competition", "season", "date", "side", "team", "event_type", "player", "player_in", "minute",
                "stoppage", "period", "score_home_after", "score_away_after", "source", "source_url")
LINEUP_FIELDS = ("match_id", "competition", "season", "date", "side", "team", "player", "role", "captain", "position_group",
                 "position_groups_shape", "minute_on", "minute_off", "minutes_played", "source_url")
PMS_FIELDS = ("match_id", "competition", "season", "date", "side", "team", "opponent", "player", "started", "minutes_played",
              "goals", "penalty_goals", "own_goals", "yellow_cards", "second_yellow", "red_cards", "source_url")
TMS_FIELDS = ("match_id", "competition", "season", "date", "side", "team", "opponent", "goals", "goals_against", "ht_goals",
              "aet_goals", "penalties_scored", "yellow_cards", "red_cards", "second_yellows", "penalty_goals", "own_goals_for",
              "players_used", "substitutions", "position_groups_shape", "source_url")
STAND_FIELDS = ("competition", "season", "stage", "round_no", "round", "position", "team", "played", "won", "drawn", "lost",
                "goals_for", "goals_against", "goal_diff", "points", "basis")
SQUAD_FIELDS = ("competition", "season", "team", "shirt", "player", "position", "nationality", "birth_year", "previous_club", "source_url")
PLAYER_FIELDS = ("competition", "season", "team", "player", "appearances", "starts", "minutes", "goals", "yellow_cards", "red_cards",
                 "squad_position", "nationality", "birth_year", "basis")
MGR_FIELDS = ("competition", "season", "team", "manager", "role", "date_from", "date_to", "how_ended", "spell_order", "basis", "source_url")
PERS_FIELDS = ("competition", "season", "team", "manager", "captain", "source", "source_url")
CHG_FIELDS = ("competition", "season", "team", "outgoing_manager", "manner_of_departure", "date_of_vacancy", "position_in_table",
              "incoming_manager", "date_of_appointment", "source", "source_url")
OTAB_FIELDS = ("competition", "season", "position", "team", "played", "won", "drawn", "lost", "goals_for", "goals_against", "goal_diff",
               "points", "source", "source_url")
LEAD_FIELDS = ("competition", "season", "category", "rank", "player", "team", "value", "date", "detail", "source_url")
XC_FIELDS = ("competition", "season", "check", "second_source", "compared", "agree", "disagree", "examples")
COV_FIELDS = ("competition", "season", "table", "field", "rows", "filled_pct", "games_expected", "games_found", "completeness_note")
ATTEMPT_FIELDS = ("url_or_host", "status", "note")


def _period(minute: int, went_et: bool) -> str:
    return "1H" if minute <= 45 else "2H" if minute <= 90 else "ET" if went_et else "2H"


def _stage(rnd: str, qualifying: bool) -> str:
    r = rnd.lower()
    if qualifying or "qualif" in r:
        return "QUALIFYING"
    if any(k in r for k in ("playoff", "play-off", "final", "semi", "quarter", "round of", "knockout", "liguilla", "wildcard",
                            "relegation", "promotion", "1/8", "leg")) and "matchday" not in r:
        return "KNOCKOUT_OR_PLAYOFF"
    if r.startswith("group"):
        return "GROUP"
    if "league" in r and "matchday" in r and "champions" not in r:
        return "LEAGUE_PHASE"
    return "REGULAR_SEASON"


def _strip(x: str) -> str:
    x = re.sub(r"(?is)<(style|script)[^>]*>.*?</\1>", " ", x)
    x = re.sub(r"(?is)<sup[^>]*>.*?</sup>", " ", x)
    x = re.sub(r"<[^>]+>", " ", x)
    return re.sub(r"\s+", " ", html.unescape(x)).strip()


def _box_goals(cell: str, side: str) -> list:
    out = []
    for li in re.findall(r"(?is)<li[^>]*>(.*?)</li>", cell):
        t = _strip(li).replace("(pen.)", "(p)").replace("( pen. )", "(p)").replace("(o.g.)", "(og)").replace("( o.g. )", "(og)")
        t = re.sub(r"(\d)\s*'", r"\1'", t)
        t = re.sub(r"'\s*\(\s*(p|og)\s*\)", r"'(\1)", t)
        for g in _goal_items(t):
            out.append(dict(g, side=side))
    return out


def parse_footballboxes(text: str, url: str, sha: str, round_prefix: str) -> list:
    """Wikipedia 'Football box' matches: date, local time, teams, score (a.e.t. and penalties kept apart), goals with
    minutes, venue, attendance and referee."""
    heads = [(m.start(), int(m.group(1)), _strip(m.group(2))) for m in re.finditer(r"(?is)<h([234])[^>]*>(.*?)</h\1>", text)]
    out = []
    starts = [m.start() for m in re.finditer(r'class="footballbox"', text)]
    for k, st in enumerate(starts):
        seg = text[st: starts[k + 1] if k + 1 < len(starts) else st + 60000]
        fr = seg.find('class="fright"')
        if fr > 0:
            end = seg.find("</div></div>", fr)
            seg = seg[: end + 12 if end > 0 else fr + 3000]
        dm = re.search(r'class="bday[^"]*">(\d{4}-\d\d-\d\d)<', seg)
        hm = re.search(r'(?is)<th class="fhome"[^>]*>(.*?)</th>', seg)
        am = re.search(r'(?is)<th class="faway"[^>]*>(.*?)</th>', seg)
        sm = re.search(r'(?is)<th class="fscore"[^>]*>(.*?)</th>', seg)
        if not (dm and hm and am and sm):
            continue
        tm = re.search(r'(?is)class="ftime"[^>]*>(.*?)</div>', seg)
        ttxt = _strip(tm.group(1)) if tm else ""
        hhmm = re.search(r"(\d{1,2})[:.](\d\d)", ttxt)
        tz = ""
        loc = re.search(r"\(\s*(\d{1,2})[:.](\d\d)\s*(UTC\s*[+−-]?\s*\d*(?::\d\d)?)\s*\)", ttxt)
        if loc:                                    # UEFA articles: CET/CEST first, the local time in brackets
            hhmm, tz = loc, re.sub(r"\s", "", loc.group(3)).replace("−", "-")
        score = _strip(sm.group(1))
        nums = re.match(r"^(\d+)\s*[\u2013\-]\s*(\d+)", score)
        aet = "a.e.t" in score
        last2 = max([q for q, lv, _ in heads if q < st and lv == 2] or [-1])
        h2 = [h for q, lv, h in heads if q == last2]
        h3 = [h for q, lv, h in heads if last2 < q < st and lv > 2 and h.lower() not in ("matches", "summary")][-1:]
        heading = " / ".join(h for h in h2 + h3 if h.lower() not in ("matches", "summary"))
        heading = re.sub(r"\[edit\]", "", heading).strip()
        goals = []
        gh = re.search(r'(?is)<td class="fhgoal"[^>]*>(.*?)</td>', seg)
        ga = re.search(r'(?is)<td class="fagoal"[^>]*>(.*?)</td>', seg)
        pen_at = re.search(r"(?is)>\s*(?:<a[^>]*>)?\s*Penalties\s*(?:</a>)?\s*</th>", seg)
        if gh and (not pen_at or gh.start() < pen_at.start()):
            goals += _box_goals(gh.group(1), "home")
        if ga and (not pen_at or ga.start() < pen_at.start()):
            goals += _box_goals(ga.group(1), "away")
        pen = None
        if pen_at:
            pm = re.search(r"(?is)<th[^>]*>\s*(\d+)\s*[\u2013\-]\s*(\d+)\s*</th>", seg[pen_at.end():])
            if pm:
                pen = (int(pm.group(1)), int(pm.group(2)))
        ft = aetv = ht = None
        if nums:
            sc = (int(nums.group(1)), int(nums.group(2)))
            if aet:
                aetv = sc
                if goals and (sum(g["side"] == "home" for g in goals), sum(g["side"] == "away" for g in goals)) == sc:
                    reg = [g for g in goals if g["minute"] <= 90]
                    ft = (sum(g["side"] == "home" for g in reg), sum(g["side"] == "away" for g in reg))
            else:
                ft = sc
            if goals and (sum(g["side"] == "home" for g in goals), sum(g["side"] == "away" for g in goals)) == (aetv or ft):
                first = [g for g in goals if g["minute"] <= 45]
                ht = (sum(g["side"] == "home" for g in first), sum(g["side"] == "away" for g in first))
        right = _strip(seg[seg.find(">", fr) + 1:]) if fr > 0 else ""
        att = re.search(r"Attendance:\s*([\d,\.]+)", right)
        ref = re.search(r"Referee:\s*([^()]+?)(?:\s*\(|$)", right)
        venue = re.sub(r"\s+,", ",", re.split(r"\s*(?:Attendance|Referee):", right)[0]).strip(" ,") if right else ""
        for g in goals:
            g["period"] = "ET" if aet and g["minute"] > 90 else ""
        out.append(_ext(dm.group(1), f"{int(hhmm.group(1)):02d}:{hhmm.group(2)}" if hhmm else "", tz,
                        f"{round_prefix}{heading}", _strip(hm.group(1)), _strip(am.group(1)), ft=ft, ht=ht, aet=aetv, pen=pen,
                        finished=bool(nums), venue=venue, attendance=att.group(1).replace(",", "").replace(".", "") if att else "",
                        referee=ref.group(1).strip() if ref else "", goals=goals if (ft or aetv) else [], url=url, sha=sha))
    return out


def _delink(wt: str) -> str:
    wt = re.sub(r"(?is)<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", wt)
    wt = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", wt)
    wt = re.sub(r"\{\{[^{}]*\}\}", "", wt)
    return re.sub(r"\s+", " ", html.unescape(wt).replace("&nbsp;", " ")).strip()


def _wt_events(wt: str, side: str) -> tuple[list, list]:
    """'*[[X|Name]] {{goal|5|pen.|90+1}}, {{yel|23}}, {{sent off|0|80}}' -> goals and cards for one side."""
    goals, cards = [], []
    for line in re.split(r"\n\s*\*|^\s*\*", wt):
        if not line.strip():
            continue
        name = _delink(line.split("{{")[0]).strip(" ,")
        for tname, args in re.findall(r"\{\{\s*([A-Za-z\- ]+?)\s*\|([^{}]*)\}\}", line):
            tname = tname.lower().replace(" ", "")
            parts = [a.strip() for a in args.split("|")]
            if tname == "goal":
                i = 0
                while i < len(parts):
                    mm = re.match(r"^(\d{1,3})(?:\+(\d{1,2}))?$", parts[i])
                    note = parts[i + 1].lower() if i + 1 < len(parts) else ""
                    if mm:
                        kind = "OWN_GOAL" if "o.g" in note or note == "og" else "PENALTY_GOAL" if note.startswith("pen") or note == "p" else "GOAL"
                        goals.append(dict(side=side, player=name, minute=int(mm.group(1)), stoppage=int(mm.group(2) or 0), kind=kind))
                        i += 2 if note and not re.match(r"^\d", note) else 1
                    else:
                        i += 1
            elif tname in ("yel", "yellowcard", "sentoff", "red", "redcard", "yel-red", "second yellow"):
                mins = [a for a in parts if re.match(r"^\d{1,3}(\+\d{1,2})?$", a)]
                if tname == "sentoff" and parts:
                    kind, mins = ("SECOND_YELLOW" if parts[0] == "1" else "RED_CARD"), mins[1:] if parts[0] in ("0", "1", "2") else mins
                else:
                    kind = "YELLOW_CARD" if tname in ("yel", "yellowcard") else "RED_CARD"
                for mtxt in mins[:1]:
                    mm = re.match(r"^(\d{1,3})(?:\+(\d{1,2}))?$", mtxt)
                    cards.append(dict(side=side, player=name, minute=int(mm.group(1)), stoppage=int(mm.group(2) or 0), kind=kind))
    return goals, cards


def parse_collapsible_boxes(text: str, url: str, sha: str, year: str) -> list:
    """Wikipedia 'Football box collapsible' (club season articles): the template parameters carried in the page's
    data-mw attribute -- date, time, teams, score, goals, bookings, venue, attendance, referee."""
    heads = [(m.start(), int(m.group(1)), _strip(m.group(2))) for m in re.finditer(r"(?is)<h([234])[^>]*>(.*?)</h\1>", text)]
    out = []
    for m in re.finditer(r"<div[^>]*class=\"vevent\"[^>]*data-mw='([^']*)'", text):
        try:
            data = json.loads(html.unescape(m.group(1)))
            tpl = data["parts"][0]["template"]
        except (ValueError, KeyError, IndexError, TypeError):
            continue
        if "football box collapsible" not in tpl["target"]["wt"].lower():
            continue
        prm = {k: v.get("wt", "") for k, v in tpl.get("params", {}).items()}
        dtxt = _delink(prm.get("date", ""))
        dm = re.search(r"([A-Za-z]+)\s+(\d{1,2})(?:,?\s*(\d{4}))?", dtxt)
        if not dm or dm.group(1)[:3].lower() not in MONTHS:
            continue
        try:
            d = date(int(dm.group(3) or year), MONTHS[dm.group(1)[:3].lower()], int(dm.group(2))).isoformat()
        except ValueError:
            continue
        score = _delink(prm.get("score", ""))
        nums = re.match(r"^(\d+)\s*[\u2013\-]\s*(\d+)", score)
        pens = re.search(r"(\d+)\s*[\u2013\-]\s*(\d+)\s*p", _delink(prm.get("score", "") + " " + prm.get("penaltyscore", "")))
        aet = "a.e.t" in score.lower() or "aet" in prm.get("aet", "").lower()
        g1, c1 = _wt_events(prm.get("goals1", ""), "home")
        g2, c2 = _wt_events(prm.get("goals2", ""), "away")
        goals = g1 + g2
        ft = aetv = ht = None
        if nums:
            sc = (int(nums.group(1)), int(nums.group(2)))
            got = (len(g1), len(g2))
            if aet:
                aetv = sc
                if got == sc:
                    reg = [g for g in goals if g["minute"] <= 90]
                    ft = (sum(g["side"] == "home" for g in reg), sum(g["side"] == "away" for g in reg))
            else:
                ft = sc
            if got == (aetv or ft):
                first = [g for g in goals if g["minute"] <= 45]
                ht = (sum(g["side"] == "home" for g in first), sum(g["side"] == "away" for g in first))
            else:
                goals = []
        tm = re.search(r"(\d{1,2})[:.](\d\d)\s*(am|pm|a\.m\.|p\.m\.)?\s*(.*)", _delink(prm.get("time", "")), re.I)
        t_out, tz = "", ""
        if tm:
            h = int(tm.group(1)) % 12 + (12 if (tm.group(3) or "").lower().startswith("p") else 0) if tm.group(3) else int(tm.group(1))
            t_out, tz = f"{h:02d}:{tm.group(2)}", tm.group(4).strip()
        path = {}
        for p_, level, h in heads:               # the open h2 > h3 > h4 path at this box
            if p_ > m.start():
                break
            path = {k: v for k, v in path.items() if k < level}
            path[level] = h
        heading = [" / ".join(path[k] for k in sorted(path))] if path else [""]
        venue = ", ".join(x for x in (_delink(prm.get("stadium", "")), _delink(prm.get("location", ""))) if x)
        e = _ext(d, t_out, tz, f"{heading[0]} {_delink(prm.get('round', ''))}".strip(), _delink(prm.get("team1", "")),
                 _delink(prm.get("team2", "")), ft=ft, ht=ht, aet=aetv, pen=(int(pens.group(1)), int(pens.group(2))) if pens else None,
                 finished=bool(nums), venue=venue, attendance=re.sub(r"\D", "", _delink(prm.get("attendance", ""))),
                 referee=_delink(prm.get("referee", "")), goals=goals, url=url, sha=sha)
        e["cards"] = c1 + c2 if nums else []
        out.append(e)
    return out


UEFA_PAGES = (("Soccer/UEFA Champions League", "UEFA Champions League"), ("Soccer/UEFA Europa League", "UEFA Europa League"),
              ("Soccer/UEFA Conference League", "UEFA Europa Conference League"))
MLS_CLUBS = ("Atlanta United FC", "Austin FC", "CF Montréal", "Charlotte FC", "Chicago Fire FC", "Colorado Rapids", "Columbus Crew",
             "D.C. United", "FC Cincinnati", "FC Dallas", "Houston Dynamo FC", "Inter Miami CF", "LA Galaxy", "Los Angeles FC",
             "Minnesota United FC", "Nashville SC", "New England Revolution", "New York City FC", "New York Red Bulls",
             "Orlando City SC", "Philadelphia Union", "Portland Timbers", "Real Salt Lake", "San Diego FC", "San Jose Earthquakes",
             "Seattle Sounders FC", "Sporting Kansas City", "St. Louis City SC", "Toronto FC", "Vancouver Whitecaps FC")
MLS_WIKI_SEASONS = {"2025": "2025-02-22", "2026": "2026-02-21"}     # season -> first regular-season date (pre-season excluded)


def _wiki_url(title: str) -> str:
    return WIKI + urllib.parse.quote(title.replace(" ", "_"), safe="_()")


def wiki_match_pages(fx: Fetcher, matches: list):
    """UEFA club competition stage articles (every season) and MLS club season articles (seasons openfootball lacks)."""
    for comp, name in UEFA_PAGES:
        for season in SEASONS:
            s = season[:5].replace("-", "\u2013") + season[5:]
            nm = name
            if comp.endswith("Conference League"):
                if season < "2021-22":
                    continue
                nm = "UEFA Europa Conference League" if season < "2024-25" else "UEFA Conference League"
            first = "group stage" if season < "2024-25" else "league phase"
            for part, prefix in ((first, "League, " if season >= "2024-25" else "Group stage: "), ("knockout phase", "Knockout: ")):
                url = _wiki_url(f"{s} {nm} {part}")
                raw = fx.get(url)
                if raw is None:
                    continue
                yield comp, season, url, fx.sha(url), parse_footballboxes(raw.decode("utf-8", "replace"), url, fx.sha(url), prefix)
    for y in MLS_WIKI_SEASONS:
        ext_all = []
        for club in MLS_CLUBS:
            url = _wiki_url(f"{y} {club} season")
            raw = fx.get(url)
            if raw is None:
                continue
            text = raw.decode("utf-8", "replace")
            for e in parse_footballboxes(text, url, fx.sha(url), "") + parse_collapsible_boxes(text, url, fx.sha(url), y):
                h = e["round"].lower()
                if any(k in h for k in ("leagues cup", "open cup", "concacaf", "champions", "friendl", "preseason", "club world",
                                        "exhibition", "campeones")):
                    continue
                if e["date"] < MLS_WIKI_SEASONS[y] or max(_sim(e["home"], c) for c in MLS_CLUBS) < 0.5 or                         max(_sim(e["away"], c) for c in MLS_CLUBS) < 0.5:
                    continue
                num = re.search(r"(\d+)\s*$", e["round"])
                e["round"] = "Playoffs" if "playoff" in h or "mls cup" in h else f"Matchday {num.group(1)}" if num else "Regular season"
                ext_all.append(e)
        yield "Soccer/MLS", y, "", "", _dedupe_ext(ext_all)


def _dedupe_ext(ext: list) -> list:
    """A match appears on both clubs' season pages: keep one (dates may differ by a day across time zones)."""
    kept, by_day = [], defaultdict(list)
    for e in ext:
        d0 = date.fromisoformat(e["date"]).toordinal()
        dup = None
        for dd in (0, -1, 1):
            for k in by_day.get(d0 + dd, []):
                if _sim(e["home"], k["home"]) >= 0.5 and _sim(e["away"], k["away"]) >= 0.5:
                    dup = k
                    break
            if dup:
                break
        if dup is None:
            kept.append(e)
            by_day[d0].append(e)
        else:
            for f in ("venue", "attendance", "referee", "time", "tz"):
                if not dup[f] and e[f]:
                    dup[f] = e[f]
            if not dup["goals"] and e["goals"]:
                dup["goals"] = e["goals"]
            if not dup.get("cards") and e.get("cards"):
                dup["cards"] = e["cards"]
    return kept


def _ext(date_: str, time_: str, tz: str, rnd: str, home: str, away: str, ft=None, ht=None, aet=None, pen=None, finished=True,
         venue="", attendance="", referee="", goals=(), url="", sha="") -> dict:
    return dict(date=date_, time=time_, tz=tz, round=rnd, home=home, away=away, ft=ft, ht=ht, aet=aet, pen=pen, finished=finished,
                venue=venue, attendance=str(attendance or ""), referee=referee, goals=list(goals), url=url, sha=sha)


def ext_from_openliga(f: dict) -> list:
    out = []
    for om in f["matches"]:
        res = {x.get("resultTypeID"): (x["pointsTeam1"], x["pointsTeam2"]) for x in om.get("matchResults") or []}
        fin = bool(om.get("matchIsFinished"))
        goals, prev = [], (0, 0)
        for g in sorted(om.get("goals") or [], key=lambda g: (g.get("matchMinute") or 0, g.get("goalID") or 0)):
            sc = (g.get("scoreTeam1") or 0, g.get("scoreTeam2") or 0)
            side = "home" if sc[0] > prev[0] else "away" if sc[1] > prev[1] else ""
            prev = sc
            minute = g.get("matchMinute") or 0
            goals.append(dict(side=side, player=(g.get("goalGetterName") or "").strip(), minute=minute, stoppage="",
                              kind="OWN_GOAL" if g.get("isOwnGoal") else "PENALTY_GOAL" if g.get("isPenalty") else "GOAL",
                              period="ET" if g.get("isOvertime") else "", sh=sc[0], sa=sc[1]))
        loc = om.get("location") or {}
        dt = om.get("matchDateTime") or ""
        out.append(_ext(dt[:10], dt[11:16], "Europe/Berlin", (om.get("group") or {}).get("groupName", ""), om["team1"]["teamName"],
                        om["team2"]["teamName"], ft=res.get(2) if fin else None, ht=res.get(1) if fin else None, finished=fin,
                        venue=", ".join(x for x in (loc.get("locationStadium"), loc.get("locationCity")) if x),
                        attendance=om.get("numberOfViewers") or "", goals=goals, url=f["url"], sha=f["sha"]))
    return out


def merge_ext(matches: list, by_cs: dict, comp: str, season: str, ext: list, source: str, add_new: bool) -> Counter:
    xs = Counter()
    spine = by_cs.setdefault((comp, season), [])
    by_date = defaultdict(list)
    for r in spine:
        by_date[r["date"]].append(r)
    used = set()
    for e in ext:
        if not e["date"]:
            continue
        ft = e["ft"]
        best, bs = None, 0.0
        d0 = date.fromisoformat(e["date"])
        for dd in (0, -1, 1):
            for r in by_date.get(date.fromordinal(d0.toordinal() + dd).isoformat(), []):
                if id(r) in used:
                    continue
                sc = _sim(e["home"], r["home"]) + _sim(e["away"], r["away"]) - (0.1 if dd else 0)
                if ft and r["ft_home"] != "" and (int(r["ft_home"]), int(r["ft_away"])) != tuple(ft):
                    sc -= 0.5
                if sc > bs:
                    best, bs = r, sc
        if best is None or bs < 0.6:
            best, bs = None, 0.0           # re-scheduled game: same home/away pair, the spine row not yet scored
            for r in spine:
                if id(r) in used or r["status"] == "PLAYED" and e["finished"] and r["date"] != e["date"]:
                    continue
                sh, sa = _sim(e["home"], r["home"]), _sim(e["away"], r["away"])
                gap = abs((date.fromisoformat(r["date"]) - d0).days) / 365 if r["date"] else 1
                if sh >= 0.5 and sa >= 0.5 and sh + sa - gap > bs:
                    best, bs = r, sh + sa - gap
            if best is not None:
                xs["linked_by_pair"] += 1
        if best is None:
            xs["unlinked"] += 1
            if not add_new or not (e["finished"] or e["date"] >= date.today().isoformat()):
                continue
            went = e["aet"] is not None
            best = dict(match_id=_mid(comp, season, e["date"], e["home"], e["away"]), competition=comp, season=season,
                        stage=_stage(e["round"], False), round=e["round"], date=e["date"], kickoff_local=e["time"], kickoff_tz=e["tz"],
                        home=e["home"], away=e["away"], home_country="", away_country="", ft_home="", ft_away="", ht_home="", ht_away="",
                        went_extra_time="", aet_home="", aet_away="", pens_home="", pens_away="", decided_by="", status="NO_SCORE",
                        venue="", attendance="", referee="", assistant_referees="", source=source, source_url=e["url"],
                        source_sha256=e["sha"], goals_source="", _m=None, _full=False)
            matches.append(best)
            spine.append(best)
            by_date[best["date"]].append(best)
            xs["added"] += 1
        else:
            xs["linked"] += 1
        used.add(id(best))
        if e["finished"] and (e["ft"] or e["aet"]):
            if best["status"] != "PLAYED":
                if best["source"] != source:
                    best["source"] = best["source"] + "+" + source
                    xs["scores_filled"] += 1
                best["date"] = e["date"]
                best["kickoff_local"], best["kickoff_tz"] = e["time"] or best["kickoff_local"], e["tz"] or best["kickoff_tz"]
                for k, v in (("ft", e["ft"]), ("ht", e["ht"]), ("aet", e["aet"]), ("pens", e["pen"])):
                    best[f"{k}_home"], best[f"{k}_away"] = (v[0], v[1]) if v else ("", "")
                best["went_extra_time"] = "Y" if e["aet"] else "N"
                best["decided_by"] = "PENALTIES" if e["pen"] else "EXTRA_TIME" if e["aet"] else "REGULATION"
                best["status"] = "PLAYED"
            else:
                if e["aet"] and best["went_extra_time"] == "N" and e["ft"] and best["ft_home"] != "" and                         (int(best["ft_home"]), int(best["ft_away"])) == tuple(e["aet"]):
                    # the spine wrote the after-extra-time score as the 90-minute score: keep the periods apart
                    best["ft_home"], best["ft_away"] = e["ft"]
                    best["aet_home"], best["aet_away"] = e["aet"]
                    if e["ht"]:
                        best["ht_home"], best["ht_away"] = e["ht"]
                    if e["pen"]:
                        best["pens_home"], best["pens_away"] = e["pen"]
                    best["went_extra_time"] = "Y"
                    best["decided_by"] = "PENALTIES" if e["pen"] else "EXTRA_TIME"
                    best["source"] += f"+{source}(extra-time split)"
                    xs["et_corrected"] += 1
                for k, v in (("ft", e["ft"]), ("ht", e["ht"]), ("aet", e["aet"]), ("pens", e["pen"])):
                    if v and best[f"{k}_home"] != "":
                        xs[f"{k}_compared"] += 1
                        if (int(best[f"{k}_home"]), int(best[f"{k}_away"])) != (v[0], v[1]):
                            xs[f"{k}_disagree"] += 1
                            xs.setdefault("examples", [])
                            if len(xs["examples"]) < 5:
                                xs["examples"].append(f"{best['date']} {best['home']} v {best['away']} {k} "
                                                      f"{best[k + '_home']}-{best[k + '_away']} vs {v[0]}-{v[1]}")
        for k in ("venue", "attendance", "referee"):
            if not best[k] and e[k]:
                best[k] = e[k]
        if not best["kickoff_local"] and e["time"]:
            best["kickoff_local"], best["kickoff_tz"] = e["time"], e["tz"]
        if e.get("cards") and not best.get("_ext_cards") and not (best.get("_m") or {}).get("cards") and best["status"] == "PLAYED":
            best["_ext_cards"] = (e["cards"], source, e["url"])
            xs["card_lists_added"] += 1
        if not e["goals"] and not best["goals_source"] and best["status"] == "PLAYED" and e["finished"] and                 not any(e["aet"] or e["ft"] or (1, 1)) and best["ft_home"] in (0, "0"):
            best["goals_source"] = source           # a 0-0: the empty goal list is complete
        if e["goals"] and not best["goals_source"] and best["status"] == "PLAYED":
            final = (best["aet_home"], best["aet_away"]) if best["went_extra_time"] == "Y" else (best["ft_home"], best["ft_away"])
            got = (sum(g["side"] == "home" for g in e["goals"]), sum(g["side"] == "away" for g in e["goals"]))
            if final[0] != "" and got == (int(final[0]), int(final[1])):
                best["goals_source"] = source
                best["_ext_goals"] = (e["goals"], source, e["url"])
                xs["goals_added"] += 1
            else:
                xs["goals_count_mismatch"] += 1
    return xs


def build(fx: Fetcher, out: Path = OUT, wiki: bool = True) -> dict:
    t0 = time.time()
    of_files, att1 = openfootball(fx)
    ol_files, ol_tables, att2 = openliga(fx)
    matches, events, lineups, pms, tms, squads = [], [], [], [], [], []
    seen_ids = Counter()
    by_comp_season = defaultdict(list)
    for f in of_files:
        if f.get("squad"):
            team, rows = parse_squad(f["text"])
            for r in rows:
                squads.append(dict(r, competition=f["competition"], season=f["season"], team=team, source_url=f["url"]))
            continue
        f["has_goals"] = any(m["goals"] for m in f["matches"])          # then a 0-0 needs no goal list
        for m in f["matches"]:
            base = _mid(f["competition"], f["season"], m["date"], m["home"], m["away"])
            seen_ids[base] += 1
            mid = base if seen_ids[base] == 1 else f"{base}-{seen_ids[base]}"
            went_et = m["aet"] is not None
            status = {"abd": "ABANDONED", "abandoned": "ABANDONED", "awd": "AWARDED", "awarded": "AWARDED", "postp": "POSTPONED",
                      "postponed": "POSTPONED", "canc": "CANCELLED", "cancelled": "CANCELLED", "annulled": "ANNULLED",
                      "w/o": "AWARDED", "n/p": "NOT_PLAYED"}.get(m["status"], "")
            if not status:
                status = "PLAYED" if (m["ft"] or m["aet"]) else "NO_SCORE"
            row = dict(match_id=mid, competition=f["competition"], season=f["season"], stage=_stage(m["round"], f["qualifying"]),
                       round=m["round"], date=m["date"], kickoff_local=m["time"], kickoff_tz=m["tz"], home=m["home"], away=m["away"],
                       home_country=m["home_country"], away_country=m["away_country"],
                       ft_home=m["ft"][0] if m["ft"] else "", ft_away=m["ft"][1] if m["ft"] else "",
                       ht_home=m["ht"][0] if m["ht"] else "", ht_away=m["ht"][1] if m["ht"] else "",
                       went_extra_time="Y" if went_et else ("N" if m["ft"] else ""),
                       aet_home=m["aet"][0] if went_et else "", aet_away=m["aet"][1] if went_et else "",
                       pens_home=m["pen"][0] if m["pen"] else "", pens_away=m["pen"][1] if m["pen"] else "",
                       decided_by="PENALTIES" if m["pen"] else "EXTRA_TIME" if went_et else ("REGULATION" if m["ft"] else ""),
                       status=status, venue=m["venue"], attendance=m["attendance"], referee=m["refs"][0] if m["refs"] else "",
                       assistant_referees="; ".join(m["refs"][1:]), source="openfootball", source_url=f["url"], source_sha256=f["sha"],
                       goals_source="openfootball" if m["goals"] or (f["has_goals"] and status == "PLAYED" and not any(
                           (m["aet"] or m["ft"] or (1, 1)))) else "", _m=m, _full=f["full"])
            matches.append(row)
            by_comp_season[(f["competition"], f["season"])].append(row)
    # second sources: OpenLigaDB season files and Wikipedia match boxes link to the openfootball spine (date and names,
    # then team pair for re-scheduled games), fill what the spine lacks and are counted as a cross-check where both have it
    link_stats = Counter()
    for f in ol_files:
        f["xc"] = merge_ext(matches, by_comp_season, f["competition"], f["season"], ext_from_openliga(f), "OpenLigaDB",
                            add_new=not by_comp_season.get((f["competition"], f["season"])))
        link_stats.update({k: v for k, v in f["xc"].items() if isinstance(v, int)})
    wiki_boxes = []
    if wiki:
        for comp, season, url, sha, ext in wiki_match_pages(fx, matches):
            xc = merge_ext(matches, by_comp_season, comp, season, ext, "Wikipedia", add_new=True)
            wiki_boxes.append(dict(competition=comp, season=season, url=url, xc=xc))
            link_stats.update({"wiki_" + k: v for k, v in xc.items() if isinstance(v, int)})
    # openfootball events, line-ups and per-player lines
    for r in matches:
        ext = r.pop("_ext_goals", None)
        if ext:
            goals, source, url = ext
            for g in goals:
                events.append(dict(match_id=r["match_id"], competition=r["competition"], season=r["season"], date=r["date"], side=g["side"],
                                   team=r[g["side"]] if g["side"] else "", event_type=g["kind"], player=g["player"], player_in="",
                                   minute=g["minute"], stoppage=g.get("stoppage") or "", period=g.get("period") or
                                   _period(g["minute"], r["went_extra_time"] == "Y"), score_home_after=g.get("sh", ""),
                                   score_away_after=g.get("sa", ""), source=source, source_url=url))
        extc = r.pop("_ext_cards", None)
        if extc:
            cards, source, url = extc
            r["_card_detail"] = True
            for c in cards:
                events.append(dict(match_id=r["match_id"], competition=r["competition"], season=r["season"], date=r["date"], side=c["side"],
                                   team=r[c["side"]], event_type=c["kind"], player=c["player"], player_in="", minute=c["minute"],
                                   stoppage=c.get("stoppage") or "", period=_period(c["minute"], r["went_extra_time"] == "Y"),
                                   score_home_after="", score_away_after="", source=source, source_url=url))
        m = r.pop("_m", None)
        full = r.pop("_full", False)
        if m is None or r["goals_source"] not in ("openfootball", ""):
            if m is not None:          # line-ups and cards still come from openfootball when goals came from elsewhere
                m = dict(m, goals=[])
            else:
                continue
        went_et = r["went_extra_time"] == "Y"
        end = 120 if went_et else 90
        goals = sorted(m["goals"], key=lambda g: (g["minute"], g["stoppage"]))
        sh = sa = 0
        for g in goals:
            if g["side"] == "home":
                sh += 1
            else:
                sa += 1
            events.append(dict(match_id=r["match_id"], competition=r["competition"], season=r["season"], date=r["date"], side=g["side"],
                               team=r[g["side"]], event_type=g["kind"], player=g["player"], player_in="", minute=g["minute"],
                               stoppage=g["stoppage"] or "", period=_period(g["minute"], went_et), score_home_after=sh, score_away_after=sa,
                               source="openfootball", source_url=r["source_url"]))
        final = (r["aet_home"], r["aet_away"]) if went_et else (r["ft_home"], r["ft_away"])
        if m["goals"] and final[0] != "" and (sh, sa) != (int(final[0]), int(final[1])):
            r["_goal_mismatch"] = True
        for c in m["cards"]:
            events.append(dict(match_id=r["match_id"], competition=r["competition"], season=r["season"], date=r["date"], side=c["side"],
                               team=r[c["side"]], event_type=c["kind"], player=c["player"], player_in="", minute=c["minute"],
                               stoppage=c["stoppage"] or "", period=_period(c["minute"], went_et), score_home_after="", score_away_after="",
                               source="openfootball", source_url=r["source_url"]))
        for side in ("home", "away"):
            plist = m["lineups"].get(side)
            if not plist:
                continue
            opp = "away" if side == "home" else "home"
            reds = {c["player"]: c["minute"] for c in m["cards"] if c["side"] == side and c["kind"] in ("RED_CARD", "SECOND_YELLOW")}
            subs = 0
            for p in plist:
                on = 0 if p["on"] is None else p["on"]
                off = p["off"] if p["off"] is not None else reds.get(p["player"], end)
                if p["on"] is not None:
                    subs += 1
                    events.append(dict(match_id=r["match_id"], competition=r["competition"], season=r["season"], date=r["date"], side=side,
                                       team=r[side], event_type="SUBSTITUTION", player=p["replaced"],
                                       player_in=p["player"], minute=p["on"], stoppage="", period=_period(p["on"], went_et),
                                       score_home_after="", score_away_after="", source="openfootball", source_url=r["source_url"]))
                lineups.append(dict(match_id=r["match_id"], competition=r["competition"], season=r["season"], date=r["date"], side=side,
                                    team=r[side], player=p["player"], role="STARTER" if p["on"] is None else "SUBSTITUTE_USED",
                                    captain=p["captain"], position_group=p["line"], position_groups_shape=m["line_groups"].get(side, ""),
                                    minute_on=on, minute_off=off, minutes_played=max(0, off - on), source_url=r["source_url"]))
                pg = [g for g in m["goals"] if g["player"] == p["player"]]
                pc = [c for c in m["cards"] if c["player"] == p["player"] and c["side"] == side]
                pms.append(dict(match_id=r["match_id"], competition=r["competition"], season=r["season"], date=r["date"], side=side,
                                team=r[side], opponent=r[opp], player=p["player"], started="Y" if p["on"] is None else "N",
                                minutes_played=max(0, off - on),
                                goals=sum(1 for g in pg if g["kind"] != "OWN_GOAL" and g["side"] == side),
                                penalty_goals=sum(1 for g in pg if g["kind"] == "PENALTY_GOAL" and g["side"] == side),
                                own_goals=sum(1 for g in pg if g["kind"] == "OWN_GOAL" and g["side"] == opp),
                                yellow_cards=sum(1 for c in pc if c["kind"] == "YELLOW_CARD"),
                                second_yellow=sum(1 for c in pc if c["kind"] == "SECOND_YELLOW"),
                                red_cards=sum(1 for c in pc if c["kind"] == "RED_CARD"), source_url=r["source_url"]))
            r.setdefault("_subs", {})[side] = subs
        r["_full_detail"] = bool(m["lineups"])
    # team match lines
    ev_by = defaultdict(list)
    for e in events:
        ev_by[e["match_id"]].append(e)
    for r in matches:
        if r["status"] != "PLAYED":
            continue
        ev = ev_by.get(r["match_id"], [])
        detail = r.get("_full_detail") or r.get("_card_detail")
        for side, opp in (("home", "away"), ("away", "home")):
            mine = [e for e in ev if e["side"] == side]
            has_goals = bool(r["goals_source"])
            tms.append(dict(match_id=r["match_id"], competition=r["competition"], season=r["season"], date=r["date"], side=side, team=r[side],
                            opponent=r[opp], goals=r[f"ft_{side}"], goals_against=r[f"ft_{opp}"], ht_goals=r[f"ht_{side}"],
                            aet_goals=r[f"aet_{side}"], penalties_scored=r[f"pens_{side}"],
                            yellow_cards=sum(e["event_type"] == "YELLOW_CARD" for e in mine) if detail else "",
                            red_cards=sum(e["event_type"] == "RED_CARD" for e in mine) if detail else "",
                            second_yellows=sum(e["event_type"] == "SECOND_YELLOW" for e in mine) if detail else "",
                            penalty_goals=sum(e["event_type"] == "PENALTY_GOAL" for e in mine) if has_goals else "",
                            own_goals_for=sum(e["event_type"] == "OWN_GOAL" for e in mine) if has_goals else "",
                            players_used="",
                            substitutions=r.get("_subs", {}).get(side, "") if detail else "",
                            position_groups_shape="", source_url=r["source_url"]))
    lu_by = defaultdict(list)
    for x in lineups:
        lu_by[(x["match_id"], x["side"])].append(x)
    for t in tms:
        lu = lu_by.get((t["match_id"], t["side"]))
        t["players_used"] = len(lu) if lu else ""
        t["position_groups_shape"] = lu[0]["position_groups_shape"] if lu else ""
    # Wikipedia managers, tables and results grids
    w = dict(personnel=[], changes=[], attempts=[], tables=[], leaders=[], matrix=[])
    grid_stats = Counter()
    if wiki:
        comps = sorted({(r["competition"], r["season"]) for r in matches if r["competition"] in WIKI_TITLES}
                       | {(c, "2026-27") for c in ("Soccer/Segunda Division", "Soccer/Ligue 2", "Soccer/Serie B")
                          if c in WIKI_TITLES})
        w = wikipedia(fx, comps)
        # cross-check against the spine as it was, before any score is filled from the same grids
        grid_xc = cross_check(matches, w["matrix"], [])
        grid_stats = fill_from_grid(matches, w["matrix"], time.strftime("%Y-%m-%d"))
    standings = compute_standings(matches)
    personnel, changes, wattempts = w["personnel"], w["changes"], w["attempts"]
    spells = manager_spells(personnel, changes)
    xcheck = (grid_xc if wiki else []) + cross_check(matches, [], [(f["competition"], f["season"], "OpenLigaDB", f["xc"]) for f in ol_files] +
                         [(b["competition"], b["season"], "Wikipedia match boxes", b["xc"]) for b in wiki_boxes])
    players = player_table(pms, squads)
    # write
    out.mkdir(parents=True, exist_ok=True)
    for r in matches:
        for k in [k for k in r if k.startswith("_")]:
            r.pop(k)
    matches.sort(key=lambda r: (r["competition"], r["season"], r["date"], r["kickoff_local"], r["home"]))
    _write(out / "MATCHES.csv", MATCH_FIELDS, matches)
    events.sort(key=lambda e: (e["competition"], e["season"], e["date"], e["match_id"], int(e["minute"] or 0), str(e["stoppage"])))
    _write(out / "EVENTS.csv", EVENT_FIELDS, events)
    _write(out / "LINEUPS.csv", LINEUP_FIELDS, lineups)
    _write(out / "PLAYER_MATCH_STATS.csv", PMS_FIELDS, pms)
    _write(out / "TEAM_MATCH_STATS.csv", TMS_FIELDS, tms)
    _write(out / "STANDINGS.csv", STAND_FIELDS, standings)
    _write(out / "STANDINGS_PUBLISHED.csv", OTAB_FIELDS, ol_tables + w["tables"])
    _write(out / "SEASON_LEADERS.csv", LEAD_FIELDS, w["leaders"])
    _write(out / "CROSS_CHECK.csv", XC_FIELDS, xcheck)
    _write(out / "SQUADS.csv", SQUAD_FIELDS, squads)
    _write(out / "PLAYERS.csv", PLAYER_FIELDS, players)
    _write(out / "MANAGERS.csv", MGR_FIELDS, spells)
    _write(out / "MANAGERS_PERSONNEL.csv", PERS_FIELDS, personnel)
    _write(out / "MANAGER_CHANGES.csv", CHG_FIELDS, changes)
    coverage = coverage_rows(matches, events, lineups, pms, tms, spells, squads, standings)
    _write(out / "COVERAGE.csv", COV_FIELDS, coverage)
    attempts = list(STATIC_ATTEMPTS) + att1 + att2 + list(wattempts) + fx.attempts
    _write(out / "SOURCE_ATTEMPTS.csv", ATTEMPT_FIELDS, attempts)
    write_receipts(out, fx)
    for path in out.glob("*.csv"):           # no price-like column may exist (allow-list check)
        head = path.read_text(encoding="utf-8").split("\n", 1)[0]
        bad = [c for c in head.split(",") if PRICE_WORDS.search(c)]
        if bad:
            raise ValueError(f"price-like column in {path.name}: {bad}")
    return dict(matches=len(matches), events=len(events), lineups=len(lineups), player_match=len(pms), team_match=len(tms),
                standings=len(standings), squads=len(squads), players=len(players), manager_spells=len(spells),
                manager_changes=len(changes), openliga_link=dict(link_stats), grid_fill=dict(grid_stats),
                seconds=round(time.time() - t0),
                new_downloads=len(fx.receipts))


def fill_from_grid(matches: list, matrix: list, today: str) -> Counter:
    """Fill what the spine has not entered from Wikipedia's results grid (full-time score per home/away pair).

    A score is filled only where the match has none, its date has passed, and the grid
    agrees with at least 95% of the scores the spine already holds. A competition-season with no spine rows at all gets
    one undated row per grid result."""
    stats = Counter()
    mx = defaultdict(list)
    for r in matrix:
        mx[(r["competition"], r["season"])].append(r)
    for (comp, season), rows in sorted(mx.items()):
        games = [m for m in matches if m["competition"] == comp and m["season"] == season
                 and m["stage"] in ("REGULAR_SEASON", "LEAGUE_PHASE")]
        if not games:
            for r in rows:
                matches.append(dict({k: "" for k in MATCH_FIELDS},
                                    match_id=f"wikigrid:{comp}:{season}:{r['home']}:{r['away']}", competition=comp, season=season,
                                    stage="REGULAR_SEASON", home=r["home"], away=r["away"], ft_home=r["ft_home"],
                                    ft_away=r["ft_away"], decided_by="REGULATION", status="PLAYED", source="Wikipedia results grid",
                                    source_url=r["source_url"]))
                stats["rows_added"] += 1
            continue
        pairs = defaultdict(list)
        for m in games:
            pairs[(m["home"], m["away"])].append(m)
        teams = sorted({m["home"] for m in games} | {m["away"] for m in games})
        names, taken = {}, set()
        wn = sorted({r["home"] for r in rows} | {r["away"] for r in rows})
        for sc, w, t in sorted(((_sim(w, t), w, t) for w in wn for t in teams), reverse=True):
            if sc >= 0.3 and w not in names and t not in taken:
                names[w] = t
                taken.add(t)
        by_pair = defaultdict(list)
        for r in sorted(rows, key=lambda r: r.get("block", 0)):
            k = (names.get(r["home"]), names.get(r["away"]))
            if all(k):
                by_pair[k].append(r)
        linked = []
        for k, scores in by_pair.items():          # a pair's earlier fixture takes the first block's score, a later one the next
            linked += list(zip(sorted(pairs.get(k, []), key=lambda m: m["date"]), scores))
        held = [(m, r) for m, r in linked if str(m["ft_home"]) != ""]
        agree = sum((int(m["ft_home"]), int(m["ft_away"])) == (r["ft_home"], r["ft_away"]) for m, r in held)
        if not held or agree < 0.95 * len(held):
            stats["seasons_not_trusted"] += 1
            continue
        for m, r in linked:
            if str(m["ft_home"]) == "" and m["date"] and m["date"] < today:
                m.update(ft_home=r["ft_home"], ft_away=r["ft_away"], status="PLAYED", decided_by="REGULATION",
                         source=f"{m['source']}+Wikipedia results grid")
                stats["scores_filled"] += 1
    return stats


def cross_check(matches: list, matrix: list, xcs: list) -> list:
    """Spot-check openfootball scores against second permitted sources: OpenLigaDB and Wikipedia match boxes (per match,
    full-time, half-time, after extra time, penalties) and the Wikipedia results matrix (full-time per home/away pair)."""
    out = []
    agg = defaultdict(Counter)
    ex = defaultdict(list)
    for comp, season, source, xs in xcs:
        for k, v in xs.items():
            if isinstance(v, int):
                agg[(comp, season, source)][k] += v
        ex[(comp, season, source)] += xs.get("examples", [])
    for (comp, season, source), xs in sorted(agg.items()):
        for kind in ("ft", "ht", "aet", "pens"):
            if xs.get(f"{kind}_compared"):
                out.append(dict(competition=comp, season=season, check=f"{kind.upper()} score per match", second_source=source,
                                compared=xs[f"{kind}_compared"], agree=xs[f"{kind}_compared"] - xs.get(f"{kind}_disagree", 0),
                                disagree=xs.get(f"{kind}_disagree", 0), examples="; ".join(e for e in ex[(comp, season, source)] if f" {kind} " in e)[:400]))
        out.append(dict(competition=comp, season=season, check="link to openfootball spine", second_source=source,
                        compared=xs.get("linked", 0) + xs.get("unlinked", 0), agree=xs.get("linked", 0), disagree=xs.get("unlinked", 0),
                        examples=f"linked by team pair (re-scheduled): {xs.get('linked_by_pair', 0)}; rows added: {xs.get('added', 0)}; "
                                 f"scores filled: {xs.get('scores_filled', 0)}; goal lists added: {xs.get('goals_added', 0)}; "
                                 f"goal lists not matching the score: {xs.get('goals_count_mismatch', 0)}"))
    mx = defaultdict(list)
    for r in matrix:
        mx[(r["competition"], r["season"])].append(r)
    for (comp, season), rows in sorted(mx.items()):
        games = [m for m in matches if m["competition"] == comp and m["season"] == season and m["status"] == "PLAYED"
                 and m["stage"] in ("REGULAR_SEASON", "LEAGUE_PHASE")]
        pairs = defaultdict(list)
        for m in games:
            pairs[(m["home"], m["away"])].append(m)
        teams = sorted({m["home"] for m in games} | {m["away"] for m in games})
        names, taken = {}, set()
        wn = sorted({r["home"] for r in rows} | {r["away"] for r in rows})
        for sc, w, t in sorted(((_sim(w, t), w, t) for w in wn for t in teams), reverse=True):
            if sc >= 0.3 and w not in names and t not in taken:      # one-to-one, best pairs first
                names[w] = t
                taken.add(t)
        comp_n = agree = 0
        bad = []
        for r in rows:
            h, a = names.get(r["home"]), names.get(r["away"])
            if not h or not a or len(pairs.get((h, a), [])) != 1:
                continue
            m = pairs[(h, a)][0]
            comp_n += 1
            if (int(m["ft_home"]), int(m["ft_away"])) == (r["ft_home"], r["ft_away"]):
                agree += 1
            else:
                bad.append(f"{h} v {a} {m['ft_home']}-{m['ft_away']} vs {r['ft_home']}-{r['ft_away']}")
        out.append(dict(competition=comp, season=season, check="FT score per home/away pair", second_source="Wikipedia results matrix",
                        compared=comp_n, agree=agree, disagree=comp_n - agree, examples="; ".join(bad[:5])))
    return out


def write_receipts(out: Path, fx: Fetcher) -> None:
    """Receipts for every body this build read (from the cache index, so an offline rebuild keeps them), merged with the
    folder's earlier receipts."""
    path = out / "RECEIPTS.csv"
    old = []
    if path.exists():
        with open(path, newline="", encoding="utf-8") as fh:
            old = list(csv.DictReader(fh))
    have = {(r["url"], r["sha256"]) for r in old}
    new = []
    for url in sorted(fx.used):
        e = fx.index.get(url) or {}
        if e.get("status") == "OK" and (url, e["sha256"]) not in have:
            new.append(dict(dataset=DATASET, url=url, retrieved_at=e["retrieved_at"], bytes=e.get("bytes", ""), sha256=e["sha256"],
                            cache_file=e["sha256"]))
            have.add((url, e["sha256"]))
    _write(path, ("dataset", "url", "retrieved_at", "bytes", "sha256", "cache_file"), old + new)


def compute_standings(matches: list) -> list:
    """Table after each round of the league stage (3-1-0 points; no deductions; order points, goal difference, goals)."""
    out = []
    groups = defaultdict(list)
    for r in matches:
        if r["status"] != "PLAYED" or r["stage"] not in ("REGULAR_SEASON", "LEAGUE_PHASE"):
            continue
        rm = re.search(r"(\d+)\s*$", r["round"])
        if not rm:
            continue
        stage = re.sub(r",?\s*(Matchday|Round|Regular Season -|Jornada)?\s*\d+\s*$", "", r["round"]).strip() or "League"
        groups[(r["competition"], r["season"], stage)].append((int(rm.group(1)), r))
    for (comp, season, stage), rows in groups.items():
        rounds = sorted({n for n, _ in rows})
        tab = defaultdict(lambda: dict(played=0, won=0, drawn=0, lost=0, goals_for=0, goals_against=0, points=0))
        for rn in rounds:
            for n, r in rows:
                if n != rn:
                    continue
                h, a = int(r["ft_home"]), int(r["ft_away"])
                for team, gf, ga in ((r["home"], h, a), (r["away"], a, h)):
                    t = tab[team]
                    t["played"] += 1
                    t["goals_for"] += gf
                    t["goals_against"] += ga
                    t["won"] += gf > ga
                    t["drawn"] += gf == ga
                    t["lost"] += gf < ga
                    t["points"] += 3 if gf > ga else 1 if gf == ga else 0
            order = sorted(tab.items(), key=lambda kv: (-kv[1]["points"], -(kv[1]["goals_for"] - kv[1]["goals_against"]),
                                                       -kv[1]["goals_for"], kv[0]))
            for pos, (team, t) in enumerate(order, 1):
                out.append(dict(competition=comp, season=season, stage=stage, round_no=rn, round=f"{stage} {rn}", position=pos, team=team,
                                goal_diff=t["goals_for"] - t["goals_against"], basis="COMPUTED_FROM_MATCHES_NO_DEDUCTIONS", **t))
    out.sort(key=lambda r: (r["competition"], r["season"], r["stage"], r["round_no"], r["position"]))
    return out


def player_table(pms: list, squads: list) -> list:
    agg = {}
    for p in pms:
        k = (p["competition"], p["season"], p["team"], p["player"])
        a = agg.setdefault(k, dict(appearances=0, starts=0, minutes=0, goals=0, yellow_cards=0, red_cards=0))
        a["appearances"] += 1
        a["starts"] += p["started"] == "Y"
        a["minutes"] += int(p["minutes_played"])
        a["goals"] += int(p["goals"])
        a["yellow_cards"] += int(p["yellow_cards"])
        a["red_cards"] += int(p["red_cards"]) + int(p["second_yellow"])
    out = [dict(competition=k[0], season=k[1], team=k[2], player=k[3], squad_position="", nationality="", birth_year="",
                basis="MATCH_LINEUPS", **a) for k, a in agg.items()]
    for s in squads:
        out.append(dict(competition=s["competition"], season=s["season"], team=s["team"], player=s["player"], appearances="", starts="",
                        minutes="", goals="", yellow_cards="", red_cards="", squad_position=s["position"], nationality=s["nationality"],
                        birth_year=s["birth_year"], basis="SQUAD_LIST"))
    out.sort(key=lambda r: (r["competition"], r["season"], r["team"], r["player"]))
    return out


def _expected(comp: str, season: str):
    e = EXPECTED.get(comp)
    if isinstance(e, dict):
        return e.get(season, EXPECTED_DEFAULT.get(comp, ""))
    return e or ""


def coverage_rows(matches, events, lineups, pms, tms, spells, squads, standings) -> list:
    out = []
    ms = defaultdict(list)
    for r in matches:
        ms[(r["competition"], r["season"])].append(r)

    def per(rows_by, table, fields, note=""):
        for (comp, season), rows in sorted(rows_by.items()):
            played = [r for r in ms.get((comp, season), []) if r["status"] == "PLAYED"]
            reg = [r for r in played if r["stage"] in ("REGULAR_SEASON", "LEAGUE_PHASE", "GROUP")]
            exp = _expected(comp, season)
            n = len(rows)
            for f in fields:
                filled = sum(1 for r in rows if str(r.get(f, "")).strip() != "")
                out.append(dict(competition=comp, season=season, table=table, field=f, rows=n,
                                filled_pct=round(100 * filled / n, 1) if n else 0.0, games_expected=exp, games_found=len(reg),
                                completeness_note=note))

    def group(rows):
        g = defaultdict(list)
        for r in rows:
            g[(r["competition"], r["season"])].append(r)
        return g

    played_by = group([r for r in matches if r["status"] == "PLAYED"])
    per(played_by, "MATCHES(played)", ("date", "kickoff_local", "kickoff_tz", "ft_home", "ht_home", "went_extra_time", "venue",
                                       "attendance", "referee", "assistant_referees", "goals_source"),
        "games_found = played league-stage games; ET/pens only exist in cup or play-off ties")
    per(group(tms), "TEAM_MATCH_STATS", ("goals", "ht_goals", "yellow_cards", "red_cards", "penalty_goals", "substitutions", "players_used"),
        "shots, shots on target, corners, fouls, offsides, possession, xG, passes, saves, tackles: no permitted source (see PROVENANCE)")
    per(group([e for e in events if e["event_type"] in ("GOAL", "PENALTY_GOAL", "OWN_GOAL")]), "EVENTS(goals)",
        ("player", "minute", "side"), "assists: no permitted source")
    per(group([e for e in events if "CARD" in e["event_type"] or e["event_type"] == "SECOND_YELLOW"]), "EVENTS(cards)", ("player", "minute"))
    per(group([e for e in events if e["event_type"] == "SUBSTITUTION"]), "EVENTS(substitutions)", ("player", "player_in", "minute"))
    per(group(lineups), "LINEUPS", ("player", "minutes_played", "captain", "position_group"),
        "used substitutes only (unused bench not in source); positions are the source's line groups, not a formation")
    per(group(pms), "PLAYER_MATCH_STATS", ("minutes_played", "goals", "yellow_cards"),
        "assists, shots, xG, passes, tackles, ratings: no permitted source")
    per(group(spells), "MANAGERS", ("manager", "date_from", "date_to"), "Wikipedia league season article")
    per(group(squads), "SQUADS", ("position", "nationality", "birth_year"), "openfootball squads (2023-24 only)")
    per(group(standings), "STANDINGS", ("position", "points"), "computed from results; deductions not applied")
    for (comp, season), rows in sorted(ms.items()):
        if not any((comp, season) == (r["competition"], r["season"]) for r in played_by.get((comp, season), [])):
            out.append(dict(competition=comp, season=season, table="MATCHES(played)", field="*", rows=0, filled_pct=0.0,
                            games_expected=_expected(comp, season), games_found=0, completeness_note="fixtures only, no scores yet"))
    return out


STATIC_ATTEMPTS = (
    dict(url_or_host="raw.githubusercontent.com/openfootball/*", status="NO_RULES_FILE", note="USED: public domain (CC0) Football.TXT"),
    dict(url_or_host="api.github.com (git trees of openfootball repos)", status="NO_RULES_FILE", note="USED: documented GitHub REST API; file lists only"),
    dict(url_or_host="api.openligadb.de", status="NO_RULES_FILE", note="USED: ODbL 1.0; terms (openligadb.de/nutzungsbedingungen) invite automated use with caching and back-off"),
    dict(url_or_host="en.wikipedia.org/wiki/", status="ALLOWED", note="USED: CC BY-SA 4.0; Wikimedia terms bar only abusive/disruptive automation; /w/api.php and action=raw are BLOCKED_FOR_AI and not used"),
    dict(url_or_host="raw.githubusercontent.com/statsbomb/open-data", status="TERMS_REFUSED", note="robots open, but the StatsBomb Public Data User Agreement 1.2.1 forbids distributing or reproducing the data to any third party; nothing committed"),
    dict(url_or_host="https://www.premierleague.com/en/terms-and-conditions", status="TECHNICAL_FAILURE", note="terms page answers HTTP 503 to the checked fetcher; unread terms are not permission, so footballapi.pulselive.com / sdp-prem-prod pulselive are not used"),
    dict(url_or_host="footballapi.pulselive.com", status="NO_RULES_FILE", note="not used: Premier League terms unreadable (see above)"),
    dict(url_or_host="https://www.bundesliga.com/en/bundesliga/info/terms-of-use-services", status="TERMS_REFUSED", note="reserves text and data mining (UrhG 44b); bots may not access, analyse or download content"),
    dict(url_or_host="https://ligue1.com/legal/cgu", status="TERMS_REFUSED", note="personal consultation only; no reproduction without LFP consent"),
    dict(url_or_host="https://eredivisie.nl/algemene-voorwaarden/", status="TERMS_REFUSED", note="data mining, robot, spider and scraper software forbidden; no mass downloading"),
    dict(url_or_host="https://www.uefa.com/termsconditions/", status="TERMS_REFUSED", note="no systematic collection into a database; no robots, spiders or scripts"),
    dict(url_or_host="match.uefa.com / comp.uefa.com", status="RULES_UNKNOWN", note="robots unreadable; not used"),
    dict(url_or_host="https://aleagues.com.au/terms-and-conditions/", status="TERMS_REFUSED", note="personal non-commercial copies only"),
    dict(url_or_host="https://www.mlssoccer.com/legal/terms-of-service", status="TERMS_REFUSED", note="bars spidering, screen scraping and database scraping; stats-api.mlssoccer.com therefore not used"),
    dict(url_or_host="https://www.11v11.com/terms-and-conditions/", status="TERMS_REFUSED", note="download for own personal use only; no copying or redistribution"),
    dict(url_or_host="https://int.soccerway.com/terms-of-use/", status="TERMS_REFUSED", note="no scraping, aggregating or recreating content"),
    dict(url_or_host="https://www.flashscore.com/terms-of-use/", status="TERMS_REFUSED", note="no scraping; database extraction forbidden (livesport.com same operator)"),
    dict(url_or_host="https://www.betexplorer.com/terms-of-service.php", status="TERMS_REFUSED", note="no scraping or database extraction"),
    dict(url_or_host="https://www.fotmob.com/terms", status="TERMS_REFUSED", note="automatic services (robots, crawlers) and systematic use not permitted; fotmob.com/api BLOCKED_FOR_AI"),
    dict(url_or_host="https://www.whoscored.com/TermsOfUse", status="TECHNICAL_FAILURE", note="terms page HTTP 403 to the fetcher; unread terms are not permission"),
    dict(url_or_host="https://www.legaseriea.it/en", status="TECHNICAL_FAILURE", note="HTTP 307 redirect loop to the fetcher; terms unread, not used"),
    dict(url_or_host="https://www.ligaportugal.pt/", status="TECHNICAL_FAILURE", note="terms link not present in the served page (JS app); terms unread, not used"),
    dict(url_or_host="https://www.cbf.com.br/", status="TECHNICAL_FAILURE", note="NO_RULES_FILE but no terms link in the served page; terms unread, not used"),
    dict(url_or_host="https://www.efl.com/", status="RULES_UNKNOWN", note="robots unreadable"),
    dict(url_or_host="https://keepup.com.au/", status="RULES_UNKNOWN", note="robots unreadable"),
    dict(url_or_host="https://ligamx.net/", status="RULES_UNKNOWN", note="robots unreachable (URLError)"),
    dict(url_or_host="https://www.laliga.com/", status="BLOCKED_FOR_AI", note="robots block every AI agent"),
    dict(url_or_host="https://www.football-data.co.uk/", status="BLOCKED_FOR_AI", note="corners/shots source; mirrors not used"),
    dict(url_or_host="https://fbref.com/", status="RULES_UNKNOWN", note="403 on robots"),
    dict(url_or_host="https://understat.com/", status="RULES_UNKNOWN", note="robots unreadable"),
    dict(url_or_host="https://www.transfermarkt.com/", status="BLOCKED_FOR_AI", note=""),
    dict(url_or_host="https://www.worldfootball.net/", status="BLOCKED_FOR_AI", note=""),
    dict(url_or_host="https://www.kicker.de/", status="BLOCKED_FOR_AI", note=""),
    dict(url_or_host="https://www.sofascore.com/", status="RULES_UNKNOWN", note="403 on robots"),
    dict(url_or_host="https://www.footystats.org/", status="RULES_UNKNOWN", note="403 on robots"),
    dict(url_or_host="https://www.besoccer.com/", status="RULES_UNKNOWN", note="406 on robots"),
    dict(url_or_host="https://www.zerozero.pt/", status="RULES_UNKNOWN", note="403 on robots"),
    dict(url_or_host="https://www.espn.com/", status="BLOCKED_FOR_AI", note=""),
    dict(url_or_host="https://www.skysports.com/", status="BLOCKED_FOR_AI", note=""),
    dict(url_or_host="https://www.bbc.com/sport", status="BLOCKED_FOR_AI", note=""),
    dict(url_or_host="http://api.clubelo.com/", status="RULES_UNKNOWN", note="robots unreachable"),
    dict(url_or_host="https://www.football-data.org/", status="LOGIN_OR_KEY", note="API key required"),
    dict(url_or_host="https://www.kaggle.com/", status="LOGIN_OR_KEY", note="login required"),
)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", type=Path, required=True, help="raw cache folder OUTSIDE the repository")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--offline", action="store_true", help="build from the cache only (no network)")
    ap.add_argument("--refresh-current", action="store_true", help="re-download in-progress season files")
    ap.add_argument("--no-wiki", action="store_true")
    a = ap.parse_args(argv)
    refresh = tuple(f"/{s}" for s in CURRENT) + ("getmatchdata", "getbltable") if a.refresh_current else ()
    fx = Fetcher(a.cache, offline=a.offline, refresh=refresh)
    print(json.dumps(build(fx, a.out, wiki=not a.no_wiki), indent=1))


if __name__ == "__main__":
    main()
