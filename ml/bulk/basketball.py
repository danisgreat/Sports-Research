"""Basketball bulk stats, 2020-21 to 2026-27 to date (BULK-v2, v30.1).

Every request goes through ``ml.bulk_history.fetch`` (robots checked for all eight AI agent names before each request,
redirects checked). Raw bodies stay in the cache folder outside the repository with a url -> sha index
(``url_index.jsonl``), so a re-run downloads only what is missing; the tables are rebuilt from the cache with no network.

Sources and terms decisions (details and every refused source in SOURCE_ATTEMPTS / PROVENANCE.md):
- api.pbpstats.com (no robots file, no terms published): NBA 2020-21..2026-27 and WNBA 2021..2026 game lists (score,
  possessions), team game logs (full team box per game), per-game player and per-period stats.
- fibalivestats.dcd.shared.geniussports.com (no robots file; Genius Sports publishes no terms of use): NBL 2020-21..2024-25
  per-game JSON -- box scores, starters, +/-, EFF/PIR, head and assistant coach, referees, attendance. Game IDs from the
  repository's research/data/nbl_results_wide.csv.
- www.warrennolan.com (robots ALLOWED, no terms of use published): NCAA Division I men, every team's schedule page --
  halves, OT, arena, city and both teams' box lines (FG/2P/3P/FT, OREB/DREB, AST, STL, BLK, TOV, PF).
- en.wikipedia.org/wiki/ (CC BY-SA 4.0): EuroLeague, EuroCup, Liga ACB, LBA Serie A, Basketball Champions League,
  Turkish Super League and NBL 2025-26/2026-27 games (basketballbox templates: date, quarters, OT, arena, attendance,
  referees, stat leaders; results grids where no box exists), head coaches, coaching changes, NBA/WNBA rosters (position,
  number, height, weight, birth date) and coaching staffs, NCAA conference head-coach tables.
Refused on terms although robots allow them: acb.com, legabasket.it, FIBA sites (BCL), foxsports.com, statmuse.com,
teamrankings.com (the repository is public; their terms bar copying/redistribution or automated collection).
EuroLeague's API (api-live.euroleague.net) is not used: its owner's terms page could not be read (robots 429).
No odds, lines or prices are read or written; build() refuses to write a price-like column.
Captured today means known today: history for future cards and studies, never point-in-time evidence for a past forecast.

    python -m ml.bulk.basketball --cache ~/sports_bulk_cache/basketball                # rebuild from cache
    python -m ml.bulk.basketball --cache ~/sports_bulk_cache/basketball --download nbl,ncaa,wiki,pbpstats
    (pbpstats-teams / pbpstats-players run one pbpstats phase; pbpstats answers in 20-40 s, so players take days)
"""
from __future__ import annotations

import csv
import html as _html
import json
import re
import threading
import time
import urllib.parse
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

from ml.bulk_history import fetch, _write, _append_receipts, ROOT, RECEIPT_FIELDS  # noqa: F401 (receipts rebuilt from the cache log)

OUT = ROOT / "research" / "bulk_history" / "basketball" / "v30.1"
CACHE = (Path.home() / "sports_bulk_cache/basketball")


class Getter:
    """Cached, polite access through the one fetcher (ml.bulk_history.fetch -> ml.source_access).

    url -> sha index is an append-only JSON-lines file in the cache folder, so a re-run never re-downloads a cached URL.
    Each host keeps its own minimum gap (>= 1.0 s); 429/5xx/timeouts back off 30 s then 120 s and give up after 3 tries.
    Thread-safe so different hosts can download side by side; requests to one host are serialised by a per-host lock."""

    def __init__(self, cache: Path = CACHE, offline: bool = False):
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.index_path = self.cache / "url_index.jsonl"
        self.receipts_path = self.cache / "receipts.jsonl"
        self.fail_path = self.cache / "failures.jsonl"
        self.index: dict[str, str] = {}
        if self.index_path.exists():
            for line in self.index_path.read_text("utf-8").splitlines():
                try:            # a line another download process is still writing is skipped, not fatal
                    d = json.loads(line)
                    self.index[d["url"]] = d["sha"]
                except (ValueError, KeyError):
                    continue
        self.offline = offline
        self._lock = threading.Lock()
        self._host_locks: dict[str, threading.Lock] = {}
        self._last: dict[str, float] = {}
        self.new = 0

    def has(self, url: str) -> bool:
        sha = self.index.get(url)
        return bool(sha) and (self.cache / sha).exists()

    def cached(self, url: str) -> bytes | None:
        return (self.cache / self.index[url]).read_bytes() if self.has(url) else None

    def _hlock(self, host: str) -> threading.Lock:
        with self._lock:
            return self._host_locks.setdefault(host, threading.Lock())

    def get(self, url: str, dataset: str = "basketball", min_gap: float = 1.1) -> bytes | None:
        if self.has(url):
            return (self.cache / self.index[url]).read_bytes()
        if self.offline:
            return None
        host = urllib.parse.urlparse(url).netloc
        with self._hlock(host):
            last_err = ""
            for backoff in (30, 120, None):
                wait = self._last.get(host, 0) + min_gap - time.time()
                if wait > 0:
                    time.sleep(wait)
                receipts: list = []
                try:
                    self._last[host] = time.time()
                    raw = fetch(url, self.cache, dataset, receipts)
                except Exception as exc:  # noqa: BLE001 -- recorded, never hidden
                    self._last[host] = time.time()
                    last_err = f"{type(exc).__name__}: {exc}"[:300]
                    refused = "SOURCE_ACCESS_REFUSED" in last_err or "SOURCE_SCHEME" in last_err
                    low = last_err.lower()
                    retry = not refused and any(c in low for c in (
                        "429", "500", "502", "503", "504", "timed out", "timeout", "connection", "remotedisconnected", "10054",
                        "incompleteread", "eof occurred"))
                    if retry and backoff:
                        time.sleep(backoff)
                        continue
                    break
                with self._lock:
                    sha = receipts[-1]["sha256"]
                    self.index[url] = sha
                    with self.index_path.open("a", encoding="utf-8") as fh:
                        fh.write(json.dumps({"url": url, "sha": sha}) + "\n")
                    with self.receipts_path.open("a", encoding="utf-8") as fh:
                        fh.write(json.dumps(receipts[-1]) + "\n")
                    self.new += 1
                return raw
            with self._lock:
                with self.fail_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps({"url": url, "error": last_err, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}) + "\n")
            return None


# ------------------------------------------------------------------ pbpstats (NBA, WNBA)
PBP = "https://api.pbpstats.com"
PBP_SEASONS = {
    "nba": ["2020-21", "2021-22", "2022-23", "2023-24", "2024-25", "2025-26", "2026-27"],
    "wnba": ["2021", "2022", "2023", "2024", "2025", "2026"],
}
PBP_TYPES = ("Regular Season", "PlayIn", "Playoffs")


def pbp_games_url(league: str, season: str, stype: str) -> str:
    return f"{PBP}/get-games/{league}?Season={season}&SeasonType={urllib.parse.quote(stype)}"


def pbp_game_url(game_id: str) -> str:
    return f"{PBP}/get-game-stats?GameId={game_id}&Type=Player"


def pbp_teamlog_url(league: str, season: str, stype: str, team_id: str) -> str:
    return (f"{PBP}/get-game-logs/{league}?Season={season}&SeasonType={urllib.parse.quote(stype)}"
            f"&EntityId={team_id}&EntityType=Team")


def pbp_lists(g: Getter, leagues=("nba", "wnba"), offline=False):
    """(league, season, stype, games) for every list the cache (or the network) holds."""
    for league in leagues:
        for season in PBP_SEASONS[league]:
            for stype in PBP_TYPES:
                url = pbp_games_url(league, season, stype)
                raw = g.cached(url) if offline else g.get(url, "basketball/pbpstats")
                if raw:
                    yield league, season, stype, json.loads(raw).get("results", [])


def download_pbpstats(g: Getter, phase: str = "all", log=print) -> None:
    """pbpstats answers slowly (often 20-40 s a request), so the order is breadth first: game lists, then one team game
    log per team-season (team box for every game), then per-game player stats, newest seasons first."""
    want = len(PBP_SEASONS["nba"]) * len(PBP_TYPES) + len(PBP_SEASONS["wnba"]) * len(PBP_TYPES)
    for attempt in range(4):      # pbpstats' robots.txt often times out (RULES_UNKNOWN): a refused list is asked again later
        lists = list(pbp_lists(g))
        if len(lists) >= want:
            break
        log(f"lists {len(lists)}/{want}; waiting 120 s before asking again")
        time.sleep(120)
    for league, season, stype, games in lists:
        log(f"{league} {season} {stype}: {len(games)} games")
    if phase in ("all", "teams"):
        for attempt in range(2):
            missing = 0
            newest_first = sorted(lists, key=lambda x: (-int(x[1][:4]) + (1 if x[1] in ("2026-27", "2026") else 0), x[0] != "nba", x[2]))
            for league, season, stype, games in newest_first:
                for tid in sorted({gm["HomeTeamId"] for gm in games} | {gm["AwayTeamId"] for gm in games}):
                    if g.get(pbp_teamlog_url(league, season, stype, tid), "basketball/pbpstats") is None:
                        missing += 1
                        log(f"FAILED team log {league} {season} {stype} {tid}")
                log(f"  team logs done {league} {season} {stype} new={g.new}")
            if not missing:
                break
    if phase in ("all", "players"):
        order = sorted(lists, key=lambda x: (-int(x[1][:4]), x[0] != "nba", x[2]))
        for league, season, stype, games in order:
            for i, gm in enumerate(games):
                if g.get(pbp_game_url(gm["GameId"]), "basketball/pbpstats") is None:
                    log(f"FAILED game {gm['GameId']}")
                if i % 100 == 0:
                    log(f"  players {league} {season} {stype} {i}/{len(games)} new={g.new}")


# ------------------------------------------------------------------ FIBA LiveStats (Genius Sports) per-game JSON
FLS = "https://fibalivestats.dcd.shared.geniussports.com/data/{gid}/data.json"
NBL_IDS_FILE = ROOT / "research" / "data" / "nbl_results_wide.csv"   # numeric match IDs = Genius LiveStats game IDs (to 2024-25)
NBL_FLS_SEASONS = ("2020-2021", "2021-2022", "2022-2023", "2023-2024", "2024-2025")


def nbl_fls_ids() -> list[tuple[str, str]]:
    out = []
    with NBL_IDS_FILE.open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["season"] in NBL_FLS_SEASONS and r["match_id"].isdigit() and r["match_status"] == "COMPLETE":
                out.append((r["season"], r["match_id"]))
    return out


def download_nbl_fls(g: Getter, log=print) -> None:
    ids = nbl_fls_ids()
    log(f"NBL LiveStats ids: {len(ids)}")
    for i, (season, gid) in enumerate(ids):
        if g.get(FLS.format(gid=gid), "basketball/fibalivestats", min_gap=1.0) is None:
            log(f"FAILED {season} {gid}")
        if i % 100 == 0:
            log(f"  NBL {i}/{len(ids)} new={g.new}")


# ------------------------------------------------------------------ WarrenNolan (NCAA Division I men)
WN = "https://www.warrennolan.com/basketball/{y}"
WN_YEARS = (2021, 2022, 2023, 2024, 2025, 2026, 2027)   # season-ending year: 2021 = 2020-21 ... 2027 = 2026-27 to date


def wn_teams(raw: bytes, y: int) -> list[str]:
    return sorted(set(re.findall(rf'/basketball/{y}/schedule/([A-Za-z0-9\-\.&%\']+)', raw.decode("utf-8", "replace"))))


def download_ncaa_wn(g: Getter, log=print) -> None:
    for y in WN_YEARS:
        raw = g.get(WN.format(y=y) + "/net", "basketball/warrennolan")
        if raw is None:
            log(f"FAILED team list {y}")
            continue
        teams = wn_teams(raw, y)
        log(f"NCAA {y}: {len(teams)} teams")
        for i, team in enumerate(teams):
            if g.get(WN.format(y=y) + "/schedule/" + team, "basketball/warrennolan", min_gap=1.2) is None:
                log(f"FAILED {y} {team}")
            if i % 50 == 0:
                log(f"  NCAA {y} {i}/{len(teams)} new={g.new}")


# ------------------------------------------------------------------ Wikipedia (CC BY-SA 4.0): results, game boxes, coaches
WIKI = "https://en.wikipedia.org/wiki/"
SEASONS_SPLIT = ("2020-21", "2021-22", "2022-23", "2023-24", "2024-25", "2025-26", "2026-27")
SEASONS_YEAR = ("2021", "2022", "2023", "2024", "2025", "2026")
WIKI_COMPS = {   # competition -> season-article title pattern ({s} = "2023–24" with an en dash, or "2024")
    "Basketball/EuroLeague": "{s}_EuroLeague",
    "Basketball/EuroCup": "{s}_EuroCup_Basketball",
    "Basketball/Liga ACB": "{s}_ACB_season",
    "Basketball/LBA Serie A": "{s}_LBA_season",
    "Basketball/Basketball Champions League": "{s}_Basketball_Champions_League",
    "Basketball/Turkish Super League": "{s}_Basketbol_Süper_Ligi",
    "Basketball/NBL": "{s}_NBL_season",
    "Basketball/NBA": "{s}_NBA_season",
    "Basketball/WNBA": "{s}_WNBA_season",
    "Basketball/NCAA Division I Men": "{s}_NCAA_Division_I_men's_basketball_season",
}


def wiki_season_label(season: str) -> str:
    return season.replace("-", "–") if "-" in season else season


def wiki_url(title: str) -> str:
    return WIKI + urllib.parse.quote(title.replace(" ", "_"), safe="_()%,'")


def _wiki_links(page: str) -> set[str]:
    return {urllib.parse.unquote(h) for h in re.findall(r'href="https://en\.wikipedia\.org/wiki/([^"#?]+)"', page)}


def wiki_main_links(page: str) -> set[str]:
    """Titles named in 'Main article(s):' hatnotes -- the season's own sub-articles (regular season, playoffs, finals)."""
    out = set()
    for block in re.findall(r'Main articles?:\s*(.*?)</div>', page, re.S):
        out |= _wiki_links(block)
    return out


def wiki_team_season_links(page: str, label: str, comp_title: str) -> set[str]:
    pat = re.compile(rf"^{re.escape(label)}_.+_season$")
    return {t for t in _wiki_links(page) if pat.match(t) and t != comp_title and "NBA_season" not in t and "WNBA_season" not in t}


_NOT_CLUB = re.compile(r"League|Liga|LBA|ACB|NBL|EuroCup|EuroLeague|Süper|Serie|BBL|Pro_A|Élite|Division|Conference|"
                       r"Championship|Cup|NBA|WNBA|BIBL|Korisliiga|LKL|LPB|PLK|LEB|Basket_League|Basketligaen|_A1_|ABA", re.I)


def wiki_seasons(comp: str):
    return SEASONS_YEAR if comp == "Basketball/WNBA" else SEASONS_SPLIT


def wiki_plan(g: Getter, offline=False):
    """(competition, season, kind, title) for every article in scope; downloads as it goes unless offline."""
    for comp, pattern in WIKI_COMPS.items():
        for season in wiki_seasons(comp):
            label = wiki_season_label(season)
            title = pattern.format(s=label)
            url = wiki_url(title)
            raw = g.cached(url) if offline else g.get(url, "basketball/wikipedia")
            if raw is None:
                continue
            yield comp, season, "main", title
            page = raw.decode("utf-8", "replace")
            years = {label[:4], "20" + label[-2:]} if "–" in label else {label}
            for sub in sorted(wiki_main_links(page)):
                if any(y in sub for y in years) and "transactions" not in sub and "draft" not in sub.lower() \
                        and "MVP" not in sub and "All-Star" not in sub and "pre-season" not in sub and "expansion" not in sub:
                    u2 = wiki_url(sub)
                    if (g.cached(u2) if offline else g.get(u2, "basketball/wikipedia")) is not None:
                        yield comp, season, "sub", sub
            if comp == "Basketball/NCAA Division I Men":     # conference season articles: head coach tables
                pat = re.compile(rf"^{re.escape(label)}_.+_men's_basketball_season$")
                for cs in sorted(t for t in _wiki_links(page) if pat.match(t) and t != title):
                    u4 = wiki_url(cs)
                    if (g.cached(u4) if offline else g.get(u4, "basketball/wikipedia")) is not None:
                        yield comp, season, "conf", cs
            if comp not in ("Basketball/NBA", "Basketball/WNBA", "Basketball/NCAA Division I Men", "Basketball/NBL"):
                # club season articles linked from the league article (few exist): infobox coach and squad list
                pat = re.compile(rf"^{re.escape(label)}_.+_season$")
                for cs in sorted(t for t in _wiki_links(page) if pat.match(t) and not _NOT_CLUB.search(t)):
                    u5 = wiki_url(cs)
                    if (g.cached(u5) if offline else g.get(u5, "basketball/wikipedia")) is not None:
                        yield comp, season, "team", cs
            if comp in ("Basketball/NBA", "Basketball/WNBA"):
                for ts in sorted(wiki_team_season_links(page, label.replace(" ", "_"), title)):
                    u3 = wiki_url(ts)
                    if (g.cached(u3) if offline else g.get(u3, "basketball/wikipedia")) is not None:
                        yield comp, season, "team", ts


def download_wiki(g: Getter, log=print) -> None:
    n = 0
    for comp, season, kind, title in wiki_plan(g):
        n += 1
        if n % 25 == 0:
            log(f"wiki {n} pages ({comp} {season} {kind} {title}) new={g.new}")
    log(f"wiki pages in scope: {n}")


# ================================================================== normalisation (offline: reads only the cache)
GAME_FIELDS = ("competition", "season", "phase", "game_id", "date", "time_local", "home_team", "away_team", "home_team_id",
               "away_team_id", "home_pts", "away_pts", "period_format", "home_p1", "home_p2", "home_p3", "home_p4", "away_p1",
               "away_p2", "away_p3", "away_p4", "ot_periods", "home_ot_pts", "away_ot_pts", "home_reg_pts", "away_reg_pts",
               "neutral", "venue", "city", "attendance", "round", "referees", "home_coach", "away_coach",
               "home_possessions", "away_possessions", "leaders", "note", "source", "source_url")
TEAM_FIELDS = ("competition", "season", "phase", "game_id", "date", "team", "team_id", "opponent", "is_home", "pts", "opp_pts",
               "minutes", "fgm", "fga", "fg2m", "fg2a", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "reb", "team_reb", "ast", "stl",
               "blk", "blk_against", "tov", "team_tov", "pf", "fouls_drawn", "pts_off_tov", "pts_fast_break", "pts_paint",
               "pts_second_chance", "pts_bench", "biggest_lead", "biggest_run", "lead_changes", "times_tied", "time_leading_min",
               "possessions", "def_possessions", "pace", "plus_minus", "head_coach", "box_complete", "source", "source_url")
PLAYER_FIELDS = ("competition", "season", "phase", "game_id", "date", "team", "team_id", "opponent", "player_id", "player",
                 "shirt_number", "position", "starter", "minutes", "pts", "fgm", "fga", "fg2m", "fg2a", "fg3m", "fg3a", "ftm", "fta",
                 "oreb", "dreb", "reb", "ast", "stl", "blk", "blk_against", "tov", "pf", "fouls_drawn", "plus_minus",
                 "efficiency", "pir", "pts_second_chance", "pts_fast_break", "pts_paint", "off_poss", "def_poss", "box_complete",
                 "source", "source_url")
PLAYERS_FIELDS = ("competition", "season", "team", "player_id", "player", "position", "shirt_number", "height", "weight",
                  "birth_date", "nationality", "games", "source", "source_url")
COACH_FIELDS = ("competition", "season", "team", "coach", "role", "games", "first_game", "last_game", "note", "source",
                "source_url")
OFFICIAL_FIELDS = ("competition", "season", "game_id", "date", "official", "role", "source", "source_url")
COACH_CHANGE_FIELDS = ("competition", "season", "team", "outgoing", "departure", "vacancy_date", "incoming", "appointment_date",
                       "source", "source_url")


def _int(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return ""


def _mins(v) -> str:
    """'MM:SS' or '199:60' -> decimal minutes (2 dp)."""
    if v in (None, ""):
        return ""
    s = str(v)
    if ":" in s:
        m, sec = s.split(":", 1)
        try:
            return f"{int(m) + int(sec) / 60:.2f}"
        except ValueError:
            return ""
    try:
        return f"{float(s):.2f}"
    except ValueError:
        return ""


# ------------------------------------------------------------------ pbpstats parsers
PBP_COMP = {"nba": "Basketball/NBA", "wnba": "Basketball/WNBA"}
PBP_PHASE = {"Regular Season": "regular", "PlayIn": "play-in", "Playoffs": "playoffs"}


def _pbp_box(r: dict) -> dict:
    """pbpstats counting fields -> common box columns (FTM = free-throw points)."""
    fg2m, fg2a, fg3m, fg3a = (_int(r.get(k, 0)) for k in ("FG2M", "FG2A", "FG3M", "FG3A"))
    oreb, dreb = _int(r.get("OffRebounds", 0)), _int(r.get("DefRebounds", 0))
    return dict(pts=_int(r.get("Points", 0)), fg2m=fg2m, fg2a=fg2a, fg3m=fg3m, fg3a=fg3a, fgm=fg2m + fg3m, fga=fg2a + fg3a,
                ftm=_int(r.get("FtPoints", 0)), fta=_int(r.get("FTA", 0)), oreb=oreb, dreb=dreb, reb=oreb + dreb,
                ast=_int(r.get("Assists", 0)), stl=_int(r.get("Steals", 0)), blk=_int(r.get("Blocks", 0)),
                blk_against=_int(r.get("Fg2aBlocked", 0) or 0) + _int(r.get("Fg3aBlocked", 0) or 0),
                tov=_int(r.get("Turnovers", 0)), pf=_int(r.get("Fouls", 0)), fouls_drawn=_int(r.get("FoulsDrawn", 0)),
                pts_second_chance=_int(r.get("SecondChancePoints", 0)), plus_minus=r.get("PlusMinus", ""),
                minutes=_mins(r.get("Minutes")))


def parse_pbpstats(g: Getter, T: dict) -> None:
    lists = list(pbp_lists(g, offline=True))
    meta = {}
    for league, season, stype, games in lists:
        comp, phase, url = PBP_COMP[league], PBP_PHASE[stype], pbp_games_url(league, season, stype)
        for gm in games:
            gid = gm["GameId"]
            meta[gid] = (comp, season, phase, gm)
            row = dict(competition=comp, season=season, phase=phase, game_id=f"{league}:{gid}", date=gm["Date"],
                       home_team=gm["HomeTeamAbbreviation"], away_team=gm["AwayTeamAbbreviation"], home_team_id=gm["HomeTeamId"],
                       away_team_id=gm["AwayTeamId"], home_pts=gm["HomePoints"], away_pts=gm["AwayPoints"], period_format="Q",
                       home_possessions=gm.get("HomePossessions", ""), away_possessions=gm.get("AwayPossessions", ""),
                       source="pbpstats", source_url=url)
            gurl = pbp_game_url(gid)
            raw = g.cached(gurl)
            if raw:
                d = json.loads(raw)
                tr = d.get("team_results", {})
                for side, key in (("home", "Home"), ("away", "Away")):
                    per = tr.get(key, {})
                    ps = {int(p): _int(v.get("Points", 0)) for p, v in per.items() if p.isdigit()}
                    for p in range(1, 5):
                        row[f"{side}_p{p}"] = ps.get(p, "")
                    ot = [v for p, v in ps.items() if p > 4]
                    row[f"{side}_ot_pts"] = sum(ot)
                    row[f"{side}_reg_pts"] = sum(v for p, v in ps.items() if p <= 4)
                    row["ot_periods"] = len(ot)
                row["source_url"] = gurl
                for side, key, opp in (("home", "Home", "Away"), ("away", "Away", "Home")):
                    team = gm[f"{side.capitalize()}TeamAbbreviation"]
                    oteam = gm[f"{opp}TeamAbbreviation"]
                    for p in d.get("stats", {}).get(key, {}).get("FullGame", []):
                        if str(p.get("EntityId")) == "0":
                            continue
                        b = _pbp_box(p)
                        T["players"].append(dict(competition=comp, season=season, phase=phase, game_id=f"{league}:{gid}",
                                                 date=gm["Date"], team=team, team_id=gm[f"{side.capitalize()}TeamId"],
                                                 opponent=oteam, player_id=p.get("EntityId"), player=p.get("Name"),
                                                 off_poss=p.get("OffPoss", ""), def_poss=p.get("DefPoss", ""),
                                                 source="pbpstats", source_url=gurl, **b))
            T["games"].append(row)
    # team box: one game log per team-season (covers every game twice, once per side)
    for league, season, stype, games in lists:
        comp, phase = PBP_COMP[league], PBP_PHASE[stype]
        for tid in sorted({gm["HomeTeamId"] for gm in games} | {gm["AwayTeamId"] for gm in games}):
            url = pbp_teamlog_url(league, season, stype, tid)
            raw = g.cached(url)
            if not raw:
                continue
            for r in json.loads(raw).get("multi_row_table_data", []):
                gid = r.get("GameId")
                gm = meta.get(gid, (None, None, None, {}))[3]
                home = gm.get("HomeTeamId") == tid
                b = _pbp_box(r)
                T["teams"].append(dict(competition=comp, season=season, phase=phase, game_id=f"{league}:{gid}",
                                       date=r.get("Date"), team=(gm.get("HomeTeamAbbreviation") if home else gm.get("AwayTeamAbbreviation")) or "",
                                       team_id=tid, opponent=r.get("Opponent", ""), is_home=int(home) if gm else "",
                                       opp_pts=(gm.get("AwayPoints") if home else gm.get("HomePoints")) if gm else "",
                                       possessions=r.get("OffPoss", ""), def_possessions=r.get("DefPoss", ""),
                                       pace=r.get("Pace", ""), source="pbpstats", source_url=url, **b))


# ------------------------------------------------------------------ FIBA LiveStats parser (NBL to 2024-25)
def _fls_season(season: str) -> str:
    return season[:5] + season[-2:]        # "2023-2024" -> "2023-24"


def parse_nbl_fls(g: Getter, T: dict) -> None:
    with NBL_IDS_FILE.open(encoding="utf-8", newline="") as fh:
        sched = {r["match_id"]: r for r in csv.DictReader(fh)}
    for season_long, gid in nbl_fls_ids():
        url = FLS.format(gid=gid)
        raw = g.cached(url)
        if not raw:
            continue
        d = json.loads(raw)
        s = sched.get(gid, {})
        season = _fls_season(season_long)
        comp = "Basketball/NBL"
        phase = {"REGULAR": "regular", "FINAL": "finals"}.get(s.get("match_type", ""), (s.get("match_type") or "").lower())
        date = (s.get("match_time") or "")[:10]
        tms = d.get("tm", {})
        t1, t2 = tms.get("1", {}), tms.get("2", {})
        # team 1 is the home side in LiveStats; checked against the schedule's home team name
        home_first = not s or s.get("home_team_name", t1.get("name")) == t1.get("name")
        home, away = (t1, t2) if home_first else (t2, t1)
        ot = _int(d.get("period")) if d.get("periodType") == "OVERTIME" else 0
        complete = int(d.get("clock") in ("00:00", "0:00"))   # a feed that stopped early is kept but flagged
        refs = [o.get("name", "") for k, o in sorted((d.get("officials") or {}).items()) if isinstance(o, dict)]
        row = dict(competition=comp, season=season, phase=phase, game_id=f"fls:{gid}", date=date,
                   time_local=(s.get("match_time") or "")[11:16], home_team=home.get("name"), away_team=away.get("name"),
                   home_team_id=s.get("home_team_id", "") if home_first else s.get("away_team_id", ""),
                   away_team_id=s.get("away_team_id", "") if home_first else s.get("home_team_id", ""),
                   home_pts=home.get("full_score"), away_pts=away.get("full_score"), period_format="Q",
                   ot_periods=ot, home_ot_pts=_int(home.get("ot_score") or 0), away_ot_pts=_int(away.get("ot_score") or 0),
                   venue=s.get("venue_name", ""), attendance=d.get("attendance", "") or s.get("attendance", ""),
                   round=s.get("round_number", ""), referees="; ".join(r for r in refs if r),
                   home_coach=home.get("coach", ""), away_coach=away.get("coach", ""), source="fibalivestats", source_url=url,
                   note="" if complete else f"LiveStats feed stopped at period {d.get('period')} {d.get('clock')}: box incomplete")
        for side, t in (("home", home), ("away", away)):
            for p in range(1, 5):
                row[f"{side}_p{p}"] = t.get(f"p{p}_score", "")
            row[f"{side}_reg_pts"] = sum(_int(t.get(f"p{p}_score") or 0) or 0 for p in range(1, 5))
        T["games"].append(row)
        for kind, o in sorted((d.get("officials") or {}).items()):
            if isinstance(o, dict) and o.get("name"):
                T["officials"].append(dict(competition=comp, season=season, game_id=f"fls:{gid}", date=date, official=o["name"],
                                           role=kind, source="fibalivestats", source_url=url))
        for side, t, o in (("home", home, away), ("away", away, home)):
            T["teams"].append(dict(
                competition=comp, season=season, phase=phase, game_id=f"fls:{gid}", date=date, team=t.get("name"),
                team_id=row[f"{side}_team_id"], opponent=o.get("name"), is_home=int(side == "home"), pts=t.get("tot_sPoints"),
                opp_pts=o.get("tot_sPoints"), minutes=_mins(t.get("tot_sMinutes")), fgm=t.get("tot_sFieldGoalsMade"),
                fga=t.get("tot_sFieldGoalsAttempted"), fg2m=t.get("tot_sTwoPointersMade"), fg2a=t.get("tot_sTwoPointersAttempted"),
                fg3m=t.get("tot_sThreePointersMade"), fg3a=t.get("tot_sThreePointersAttempted"), ftm=t.get("tot_sFreeThrowsMade"),
                fta=t.get("tot_sFreeThrowsAttempted"), oreb=t.get("tot_sReboundsOffensive"), dreb=t.get("tot_sReboundsDefensive"),
                reb=t.get("tot_sReboundsTotal"), team_reb=t.get("tot_sReboundsTeam"), ast=t.get("tot_sAssists"),
                stl=t.get("tot_sSteals"), blk=t.get("tot_sBlocks"), blk_against=t.get("tot_sBlocksReceived"),
                tov=t.get("tot_sTurnovers"), team_tov=t.get("tot_sTurnoversTeam"), pf=t.get("tot_sFoulsPersonal"),
                fouls_drawn=t.get("tot_sFoulsOn"), pts_off_tov=t.get("tot_sPointsFromTurnovers"),
                pts_fast_break=t.get("tot_sPointsFastBreak"), pts_paint=t.get("tot_sPointsInThePaint"),
                pts_second_chance=t.get("tot_sPointsSecondChance"), pts_bench=t.get("tot_sBenchPoints"),
                biggest_lead=t.get("tot_sBiggestLead"), biggest_run=t.get("tot_sBiggestScoringRun"),
                lead_changes=t.get("tot_sLeadChanges"), times_tied=t.get("tot_sTimesScoresLevel"),
                time_leading_min=f"{float(t['tot_sTimeLeading']):.2f}" if t.get("tot_sTimeLeading") not in (None, "") else "",
                head_coach=t.get("coach", ""), box_complete=complete, source="fibalivestats", source_url=url))
            for role, key in (("head", "coach"), ("assistant", "assistcoach1"), ("assistant", "assistcoach2")):
                if t.get(key):
                    T["coach_games"].append((comp, season, t.get("name"), t[key], role, date, url))
            for pno, p in sorted((t.get("pl") or {}).items(), key=lambda x: int(x[0]) if x[0].isdigit() else 0):
                name = f"{p.get('firstName', '')} {p.get('familyName', '')}".strip()
                played = p.get("sMinutes") not in (None, "", "0:00", "00:00")
                T["roster_seen"].append(dict(competition=comp, season=season, team=t.get("name"), player=name,
                                             position=p.get("playingPosition", ""), shirt_number=p.get("shirtNumber", ""),
                                             source="fibalivestats", source_url=url))
                if not played:
                    continue
                T["players"].append(dict(
                    competition=comp, season=season, phase=phase, game_id=f"fls:{gid}", date=date, team=t.get("name"),
                    team_id=row[f"{side}_team_id"], opponent=o.get("name"), player_id="", player=name,
                    shirt_number=p.get("shirtNumber", ""), position=p.get("playingPosition", ""), starter=p.get("starter", ""),
                    minutes=_mins(p.get("sMinutes")), pts=p.get("sPoints"), fgm=p.get("sFieldGoalsMade"),
                    fga=p.get("sFieldGoalsAttempted"), fg2m=p.get("sTwoPointersMade"), fg2a=p.get("sTwoPointersAttempted"),
                    fg3m=p.get("sThreePointersMade"), fg3a=p.get("sThreePointersAttempted"), ftm=p.get("sFreeThrowsMade"),
                    fta=p.get("sFreeThrowsAttempted"), oreb=p.get("sReboundsOffensive"), dreb=p.get("sReboundsDefensive"),
                    reb=p.get("sReboundsTotal"), ast=p.get("sAssists"), stl=p.get("sSteals"), blk=p.get("sBlocks"),
                    blk_against=p.get("sBlocksReceived"), tov=p.get("sTurnovers"), pf=p.get("sFoulsPersonal"),
                    fouls_drawn=p.get("sFoulsOn"), plus_minus=p.get("sPlusMinusPoints"), efficiency=p.get("eff_1", ""), pir=p.get("eff_5", ""),
                    pts_second_chance=p.get("sPointsSecondChance"), pts_fast_break=p.get("sPointsFastBreak"),
                    pts_paint=p.get("sPointsInThePaint"), box_complete=complete, source="fibalivestats", source_url=url))


# ------------------------------------------------------------------ WarrenNolan parser (NCAA D1 men)
_MONTHS = {m: i for i, m in enumerate(("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"), 1)}


def _txt(s: str) -> str:
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def parse_wn_page(page: str, y: int, slug: str) -> list[dict]:
    """Every played game on one team's schedule page: periods, location, arena and both teams' box lines."""
    out = []
    events = {gid: _txt(name) for name, gid in re.findall(r'special--start">([^<]+)</li>.*?<div id="(\d+)-schedule-toggle"', page, re.S)}
    for blk in page.split('<div class="team-schedule__game-date')[1:]:
        mon = re.search(r'game-date--month">\s*(\w+)', blk)
        day = re.search(r'game-date--day">\s*(\d+)', blk)
        gid = re.search(r'id="(\d+)-schedule-bottom-wrapper"', blk)
        res = re.search(r'team-schedule__result--(win|loss)[^>]*>\s*(\w)\s*</span>(.*?)</div>', blk, re.S)
        if not (mon and day and gid and res):
            continue
        m = _MONTHS.get(mon.group(1).upper()[:3])
        if not m:
            continue
        year = y - 1 if m >= 7 else y
        loc = re.search(r'<div class="team-schedule__location">(.*?)</div>', blk, re.S)
        loc = _txt(loc.group(1)) if loc else ""
        opp = re.search(r'team-schedule__opp-line[^"]*"[^>]*>(.*?)</span>', blk, re.S)
        opp_name = _txt(opp.group(1)) if opp else ""
        opp_slug = re.search(rf'/basketball/{y}/schedule/([^"]+)"', opp.group(1)) if opp else None
        info = re.findall(r'<span class="team-schedule__info">(.*?)</span>', blk, re.S)
        ot_note = _txt(res.group(3))
        # period table: header cells then two team rows
        ptab = re.search(r'<table class="team-schedule-bottom__box-score">(.*?)</table>', blk, re.S)
        periods = {}
        heads = []
        if ptab:
            heads = [_txt(h) for h in re.findall(r'<th class="team-schedule-bottom__box-score[^"]*">(.*?)</th>', ptab.group(1), re.S)]
            for tr in re.findall(r'<tr>(.*?)</tr>', ptab.group(1), re.S)[1:]:
                cells = [_txt(c) for c in re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S)]
                if cells:
                    periods[cells[0]] = cells[1:]
        stab = re.search(r'<table class="team-schedule-bottom__stat"[^>]*>(.*?)</table>', blk, re.S)
        box = {}
        if stab:
            for tr in re.findall(r'<tr>(.*?)</tr>', stab.group(1), re.S)[1:]:
                cells = [re.sub(r"<b>.*?</b>", "", c) for c in re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S)]
                cells = [_txt(c) for c in cells]
                if cells:
                    box[cells[0]] = cells[1:]
        names = list(periods) or list(box)
        me = next((n for n in names if n != opp_name), None)
        score = re.search(r'(\d+)\s*-\s*(\d+)', ot_note)
        out.append(dict(gid=gid.group(1), date=f"{year:04d}-{m:02d}-{int(day.group(1)):02d}", loc=loc, team_slug=slug,
                        team=me or slug, opp=opp_name, opp_slug=opp_slug.group(1) if opp_slug else "",
                        city=_txt(info[0]) if info else "", arena=_txt(info[1]) if len(info) > 1 else "",
                        event=events.get(gid.group(1), ""), wl=res.group(2), my_pts=int(score.group(1)) if score else "", opp_pts=int(score.group(2)) if score else "",
                        heads=heads, periods=periods, box=box))
    return out


def _ncaa_phase(event: str) -> str:
    e = event.lower()
    if e.startswith("ncaa - ") or e.startswith("ncaa tournament") or "first four" in e:
        return "ncaa-tournament"
    if e.startswith(("nit", "cbi", "cit", "the basketball classic", "crown")):
        return "postseason-other"
    if "tournament" in e and "-" in e:
        return "conference-tournament"
    return "regular"


def _mk(s: str):
    a, _, b = s.partition("-")
    return _int(a), _int(b)


def parse_ncaa_wn(g: Getter, T: dict) -> None:
    comp = "Basketball/NCAA Division I Men"
    for y in WN_YEARS:
        season = f"{y - 1}-{str(y)[2:]}"
        lst = g.cached(WN.format(y=y) + "/net")
        if not lst:
            continue
        seen = {}
        for slug in wn_teams(lst, y):
            url = WN.format(y=y) + "/schedule/" + slug
            raw = g.cached(url)
            if not raw:
                continue
            for r in parse_wn_page(raw.decode("utf-8", "replace"), y, slug):
                gid = f"wn{y}:{r['gid']}"
                T["ncaa_pairs"].append((comp, season, gid, r["date"], tuple(sorted((r["my_pts"] or 0, r["opp_pts"] or 0)))))
                me_home = r["loc"] == ""          # blank = home, AT = away, VS = neutral site
                neutral = r["loc"].upper() == "VS"
                for name, line in r["box"].items():
                    if not line or len(line) < 12:
                        continue
                    mine = name == r["team"]
                    fgm, fga = _mk(line[0]); fg2m, fg2a = _mk(line[1]); fg3m, fg3a = _mk(line[2]); ftm, fta = _mk(line[4])
                    key = (gid, name)
                    if key in seen:
                        continue
                    seen[key] = 1
                    pts = r["my_pts"] if mine else r["opp_pts"]
                    T["teams"].append(dict(
                        competition=comp, season=season, phase=_ncaa_phase(r["event"]), game_id=gid, date=r["date"], team=name,
                        team_id=r["team_slug"] if mine else r["opp_slug"], opponent=r["opp"] if mine else r["team"],
                        is_home=("" if neutral else int(me_home if mine else not me_home)), pts=pts,
                        opp_pts=r["opp_pts"] if mine else r["my_pts"], fgm=fgm, fga=fga, fg2m=fg2m, fg2a=fg2a, fg3m=fg3m,
                        fg3a=fg3a, ftm=ftm, fta=fta, oreb=_int(line[5]), dreb=_int(line[6]),
                        reb=(_int(line[5]) or 0) + (_int(line[6]) or 0), ast=_int(line[7]), stl=_int(line[8]),
                        blk=_int(line[9]), tov=_int(line[10]), pf=_int(line[11]), source="warrennolan", source_url=url))
                if gid in seen:
                    continue
                seen[gid] = 1
                heads = [h for h in r["heads"] if h]
                home_name, away_name = (r["team"], r["opp"]) if me_home or neutral else (r["opp"], r["team"])
                hs, as_ = (r["my_pts"], r["opp_pts"]) if me_home or neutral else (r["opp_pts"], r["my_pts"])
                hp, ap = r["periods"].get(home_name, []), r["periods"].get(away_name, [])
                n_ot = sum(1 for h in heads if h.upper().startswith("OT"))
                row = dict(competition=comp, season=season, phase=_ncaa_phase(r["event"]), game_id=gid, date=r["date"],
                           round=r["event"], home_team=home_name,
                           away_team=away_name, home_team_id=r["team_slug"] if (me_home or neutral) else r["opp_slug"],
                           away_team_id=r["opp_slug"] if (me_home or neutral) else r["team_slug"], home_pts=hs, away_pts=as_,
                           period_format="H", neutral=int(neutral), venue=r["arena"], city=r["city"], ot_periods=n_ot,
                           source="warrennolan", source_url=url)
                for side, vals in (("home", hp), ("away", ap)):
                    for i, h in enumerate(heads):
                        if h in ("1", "2") and i < len(vals):
                            row[f"{side}_p{h}"] = _int(vals[i])
                    ots = [_int(vals[i]) for i, h in enumerate(heads) if h.upper().startswith("OT") and i < len(vals)]
                    row[f"{side}_ot_pts"] = sum(v or 0 for v in ots) if heads else ""
                    if heads:
                        row[f"{side}_reg_pts"] = (row.get(f"{side}_p1") or 0) + (row.get(f"{side}_p2") or 0)
                T["games"].append(row)


# ------------------------------------------------------------------ Wikipedia parsers

class _Tables(HTMLParser):
    """All tables of a page as grids of cells {text, links}; rowspan/colspan expanded; nested tables kept separately.
    Each table also records the nearest preceding heading (h2/h3/h4)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self.stack, self.heading, self.in_h, self.htext, self.skip = [], [], "", False, "", 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("style", "script", "sup"):      # sup: footnote markers would glue onto scores
            self.skip += 1
        if tag in ("h2", "h3", "h4"):
            self.in_h, self.htext = True, ""
        if tag == "table":
            self.stack.append(dict(rows=[], row=None, cell=None, heading=self.heading, cls=a.get("class", "")))
        if not self.stack:
            return
        t = self.stack[-1]
        if tag == "tr":
            t["row"] = []
        elif tag in ("td", "th") and t["row"] is not None:
            t["cell"] = dict(text="", links=[], th=tag == "th", rs=_int(a.get("rowspan") or 1) or 1,
                             cs=_int(a.get("colspan") or 1) or 1)
        elif tag == "a" and t["cell"] is not None and a.get("href", "").startswith("https://en.wikipedia.org/wiki/"):
            t["cell"]["links"].append(urllib.parse.unquote(a["href"].split("/wiki/", 1)[1].split("#")[0]))
        elif tag == "br" and t["cell"] is not None:
            t["cell"]["text"] += "\n"
        elif tag == "li" and t["cell"] is not None:
            t["cell"]["text"] += "\n"

    def handle_endtag(self, tag):
        if tag in ("style", "script", "sup"):
            self.skip = max(0, self.skip - 1)
        if tag in ("h2", "h3", "h4") and self.in_h:
            self.in_h, self.heading = False, re.sub(r"\s+", " ", self.htext).strip()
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
            done = self.stack.pop()
            self.tables.append(dict(heading=done["heading"], cls=done["cls"], grid=_expand(done["rows"])))

    def handle_data(self, data):
        if self.skip:
            return
        if self.in_h:
            self.htext += data
        if self.stack and self.stack[-1]["cell"] is not None:
            self.stack[-1]["cell"]["text"] += data


def _expand(rows):
    grid, carry = [], {}
    for row in rows:
        out, col, it = [], 0, iter(row)
        pending = list(row)
        while pending or col in carry:
            if col in carry:
                cell, left = carry[col]
                out.append(cell)
                if left > 1:
                    carry[col] = (cell, left - 1)
                else:
                    del carry[col]
                col += 1
                continue
            cell = pending.pop(0)
            clean = dict(text=re.sub(r"[ \t\r\f\v]+", " ", cell["text"]).strip(), links=cell["links"], th=cell["th"])
            for _ in range(min(cell["cs"], 50)):
                out.append(clean)
                if cell["rs"] > 1:
                    carry[col] = (clean, cell["rs"] - 1)
                col += 1
        grid.append(out)
    return grid


def wiki_tables(page: str) -> list[dict]:
    p = _Tables()
    p.feed(page)
    return p.tables


def _wt_plain(wt: str) -> str:
    """Wikitext value -> plain text (links to their label, templates and markup removed)."""
    s = _html.unescape(wt or "")
    s = re.sub(r"<ref[^>]*/>|<ref.*?</ref>", "", s, flags=re.S)
    s = re.sub(r"\{\{\s*(?:nowrap|nobr)\s*\|([^{}]*)\}\}", r"\1", s, flags=re.I)
    for _ in range(3):
        s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\[https?://\S+\s*([^\]]*)\]", r"\1", s)
    s = re.sub(r"<br\s*/?>", "; ", s)
    s = re.sub(r"<[^>]+>", "", s).replace("'''", "").replace("''", "")
    return re.sub(r"\s+", " ", s).strip(" ;,")


def _wt_link(wt: str) -> str:
    m = re.search(r"\[\[([^|\]]+)", wt or "")
    return m.group(1).strip().replace(" ", "_") if m else ""


def wiki_boxes(page: str) -> list[dict]:
    """Every {{basketballbox}} on a Parsoid page, read from its data-mw template parameters, with the heading above it."""
    out = []
    heads = [(m.start(), int(m.group(1)), _txt(m.group(2))) for m in re.finditer(r"<h([234])[^>]*>(.*?)</h[234]>", page, re.S)]
    for m in re.finditer(r"data-mw='(\{&quot;parts&quot;.*?|\{\"parts\".*?)'", page, re.S):
        try:
            d = json.loads(_html.unescape(m.group(1)))
        except ValueError:
            continue
        for part in d.get("parts", []):
            if not isinstance(part, dict) or "template" not in part:
                continue
            name = part["template"]["target"].get("wt", "").strip().lower()
            if "basketballbox" not in name and "basketball box" not in name:
                continue
            prm = {k: v.get("wt", "") for k, v in part["template"].get("params", {}).items()}
            ctx = {}
            for pos, lvl, h in heads:      # the section path above the box: h2 > h3 > h4
                if pos >= m.start():
                    break
                ctx[lvl] = h
                for deeper in (3, 4):
                    if deeper > lvl:
                        ctx.pop(deeper, None)
            head = " / ".join(ctx[k] for k in sorted(ctx))
            out.append(dict(params=prm, heading=head))
    return out


_QSCORE = re.compile(r"(\d+)\s*[–\-−]\s*(\d+)")


def _phase_of(text: str) -> str:
    t = text.lower()
    if "play-in" in t or "play in" in t:
        return "play-in"
    if any(k in t for k in ("playoff", "final", "quarterfinal", "semifinal", "eighthfinal", "knockout", "top 16 play", "series")):
        return "playoffs"
    return "regular"


def _date_iso(s: str) -> str:
    s = re.sub(r"\(.*?\)", "", s or "").strip()
    for fmt in ("%d %B %Y", "%B %d, %Y", "%Y-%m-%d", "%d %b %Y", "%b %d, %Y", "%B %d %Y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    return ""


def box_game(comp, season, prm, heading, title, url) -> dict | None:
    a, b = prm.get("teamA") or prm.get("team1") or "", prm.get("teamB") or prm.get("team2") or ""
    sa, sb = _int(_wt_plain(prm.get("scoreA") or prm.get("score1") or "")), _int(_wt_plain(prm.get("scoreB") or prm.get("score2") or ""))
    if sa == "" and prm.get("score"):
        mm = _QSCORE.search(_wt_plain(prm["score"]))
        if mm:
            sa, sb = int(mm.group(1)), int(mm.group(2))
    if sa == "" or sb == "" or not a or not b:
        return None
    row = dict(competition=comp, season=season, phase=_phase_of(heading + " " + title.replace("_", " ")),
               date=_date_iso(_wt_plain(prm.get("date", ""))), time_local=_wt_plain(prm.get("time", ""))[:20],
               home_team=_wt_plain(a), away_team=_wt_plain(b), home_team_id=_wt_link(a), away_team_id=_wt_link(b),
               home_pts=sa, away_pts=sb, period_format="Q", venue=_wt_plain(prm.get("arena") or prm.get("stadium") or ""),
               city=_wt_plain(prm.get("place") or prm.get("location") or ""),
               attendance=_int(_wt_plain(prm.get("attendance", "")).replace(",", "")),
               referees=_wt_plain(prm.get("referee") or prm.get("referees") or ""), round=heading,
               source="wikipedia", source_url=url)
    reg_h = reg_a = 0
    ok = True
    for q in range(1, 5):
        mm = _QSCORE.search(_wt_plain(prm.get(f"Q{q}", "")))
        if mm:
            row[f"home_p{q}"], row[f"away_p{q}"] = int(mm.group(1)), int(mm.group(2))
            reg_h += int(mm.group(1)); reg_a += int(mm.group(2))
        else:
            ok = False
    ots = []
    for k in sorted(prm):
        if re.fullmatch(r"OT\d*", k):
            mm = _QSCORE.search(_wt_plain(prm[k]))
            if mm:
                ots.append((int(mm.group(1)), int(mm.group(2))))
    note = ""
    if ok:
        row.update(home_reg_pts=reg_h, away_reg_pts=reg_a)
        if not ots and (reg_h != sa or reg_a != sb):
            if reg_h == reg_a and sa >= reg_h and sb >= reg_a:
                ots = [(sa - reg_h, sb - reg_a)]  # tied after four quarters, OT not itemised: the difference is overtime
            else:
                ok, note = False, f"quarter scores ({reg_h}-{reg_a}) do not add to the final; quarters kept as published"
    if ots and sum(x for x, _ in ots) + reg_h != sa:
        note = "OT lines do not add to the final"
    row.update(ot_periods=len(ots) if ok else "", home_ot_pts=sum(x for x, _ in ots) if ok else "",
               away_ot_pts=sum(y for _, y in ots) if ok else "", note=note)
    leaders = []
    for side, n in (("home", "1"), ("away", "2")):
        for stat in ("points", "rebounds", "assist", "rating"):
            v = _wt_plain(prm.get(stat + n, ""))
            if v:
                leaders.append(f"{side} {stat}: {v}")
    row["leaders"] = " | ".join(leaders)
    return row


def combined_grid_games(comp, season, table, url) -> list[dict]:
    """A group table that holds the standings and, to their right, the results grid: columns are team abbreviations in the
    order of the rows, the row's team is at home, and the diagonal is a dash (EuroCup 2026-27)."""
    g0 = table["grid"]
    if len(g0) < 5 or len(g0[0]) < 12 or not re.fullmatch(r"Pos\.?", g0[0][0]["text"].strip()):
        return []
    n = len(g0) - 1
    start = len(g0[0]) - n
    labels = [c["text"].strip() for c in g0[0][start:]]
    if start < 9 or not all(re.fullmatch(r"[A-Z0-9]{2,5}", x) for x in labels):
        return []
    rows = g0[1:]
    if not all(rows[i][start + i]["text"].strip() in ("\u2014", "-", "\u2013", "") for i in range(n)):
        return []
    names = [r[1]["text"].split("\n")[0].strip() for r in rows]
    out = []
    for i, r in enumerate(rows):
        for j in range(n):
            if i == j:
                continue
            for mm in _QSCORE.finditer(r[start + j]["text"]):
                out.append(dict(competition=comp, season=season, phase="regular", home_team=names[i], away_team=names[j],
                                home_team_id=names[i], away_team_id=names[j], home_pts=int(mm.group(1)), away_pts=int(mm.group(2)),
                                period_format="Q", round="results grid (no date): " + table["heading"],
                                source="wikipedia", source_url=url))
    return out


def grid_games(comp, season, table, url) -> list[dict]:
    g0 = table["grid"]
    if g0 and g0[0] and not re.search(r"home|away", g0[0][0]["text"], re.I):
        return combined_grid_games(comp, season, table, url)
    if not g0 or not g0[0] or not re.search(r"home|away", g0[0][0]["text"], re.I):
        return []
    cols = [(c["links"][0] if c["links"] else c["text"]) for c in g0[0][1:]]
    out = []
    for r in g0[1:]:
        if not r:
            continue
        home = r[0]
        hkey = home["links"][0] if home["links"] else home["text"]
        for j, c in enumerate(r[1:]):
            if j >= len(cols):
                break
            for mm in _QSCORE.finditer(c["text"]):     # a cell may hold two legs
                out.append(dict(competition=comp, season=season, phase="regular", home_team=home["text"],
                                away_team=cols[j].replace("_", " "), home_team_id=hkey, away_team_id=cols[j],
                                home_pts=int(mm.group(1)), away_pts=int(mm.group(2)), period_format="Q",
                                round="results grid (no date)", source="wikipedia", source_url=url))
    return out


def _hdr(table) -> list[str]:
    return [c["text"].lower() for c in (table["grid"][0] if table["grid"] else [])]


def parse_wiki(g: Getter, T: dict) -> None:
    by_cs: dict = {}
    for comp, season, kind, title in wiki_plan(g, offline=True):
        by_cs.setdefault((comp, season), []).append((kind, title))
    for (comp, season), pages in sorted(by_cs.items()):
        boxes, grids, seen = [], [], set()
        for kind, title in pages:
            url = wiki_url(title)
            page = g.cached(url).decode("utf-8", "replace")
            if kind == "team":
                _wiki_team_page(comp, season, title, page, url, T)
                continue
            if comp in ("Basketball/NBA", "Basketball/WNBA", "Basketball/NCAA Division I Men"):
                tables = wiki_tables(page)
                _wiki_coach_tables(comp, season, tables, url, T)
                continue          # NBA/WNBA/NCAA games come from pbpstats/WarrenNolan; only coaching tables are read here
            for b in wiki_boxes(page):
                row = box_game(comp, season, b["params"], b["heading"], title, url)
                if not row:
                    continue
                key = (row["date"], row["home_team_id"] or row["home_team"], row["away_team_id"] or row["away_team"],
                       row["home_pts"], row["away_pts"])
                if key in seen:
                    continue
                seen.add(key)
                boxes.append(row)
            tables = wiki_tables(page)
            for t in tables:
                grids += grid_games(comp, season, t, url)
            _wiki_coach_tables(comp, season, tables, url, T)
        # a results-grid game (regular season, undated) is added only when no dated box holds that pairing and score;
        # a box that matches a grid game is a regular-season game (playoff articles also show earlier head-to-heads)
        have = {}
        for r in boxes:
            have.setdefault((r["home_pts"], r["away_pts"], r["home_team_id"]), r)
            have.setdefault((r["home_pts"], r["away_pts"], r["away_team_id"]), r)
        gseen = set()
        for r in grids:
            k = (r["home_team_id"], r["away_team_id"], r["home_pts"], r["away_pts"])
            if k in gseen:
                continue
            gseen.add(k)
            b = have.get((r["home_pts"], r["away_pts"], r["home_team_id"])) or have.get((r["home_pts"], r["away_pts"], r["away_team_id"]))
            if b is not None:
                b["phase"] = "regular"
                continue
            boxes.append(r)
        for i, r in enumerate(sorted(boxes, key=lambda x: (x.get("date") or "9999", x["home_team"]))):
            r["game_id"] = f"wiki:{comp.split('/')[1]}:{season}:{i + 1:04d}"
            T["games"].append(r)
            for off in [x.strip() for x in re.split(r"[;,]", r.get("referees") or "") if x.strip()]:
                T["officials"].append(dict(competition=comp, season=season, game_id=r["game_id"], date=r.get("date", ""),
                                           official=off, role="referee", source="wikipedia", source_url=r["source_url"]))


def _wiki_coach_tables(comp, season, tables, url, T) -> None:
    for t in tables:
        h = _hdr(t)
        if not h:
            continue
        hj = " | ".join(h)
        if "outgoing" in hj and ("replaced" in hj or "incoming" in hj):
            ix = {k: next((i for i, x in enumerate(h) if k in x), None) for k in
                  ("team", "outgoing", "manner", "vacancy", "replaced", "incoming", "appointment")}
            if ix["team"] is None:
                ix["team"] = next((i for i, x in enumerate(h) if "club" in x), 0)
            inc = ix["replaced"] if ix["replaced"] is not None else ix["incoming"]
            for r in t["grid"][1:]:
                def cell(i):
                    return r[i]["text"].replace("\n", " ").strip() if i is not None and i < len(r) else ""
                if not cell(ix["outgoing"]):
                    continue
                T["coach_changes"].append(dict(competition=comp, season=season, team=cell(ix["team"]),
                                               outgoing=re.sub(r"\[.*?\]", "", cell(ix["outgoing"])),
                                               departure=cell(ix["manner"]), vacancy_date=cell(ix["vacancy"]),
                                               incoming=re.sub(r"\[.*?\]", "", cell(inc)),
                                               appointment_date=cell(ix["appointment"]), source="wikipedia", source_url=url))
            continue
        if re.search(r"of the|award|month|round|week|mvp|statistic", t["heading"], re.I):
            continue                      # award tables name a coach but are not team-season staff lists
        ci = next((i for i, x in enumerate(h) if x in ("head coach", "coach", "head coach(es)", "coaches", "manager")), None)
        ti = next((i for i, x in enumerate(h) if x in ("team", "club", "teams")), None)
        if ci is None or ti is None or ci == ti:
            continue
        for r in t["grid"][1:]:
            if len(r) <= max(ci, ti) or r[ci]["th"] and r[ti]["th"] and r[ci]["text"].lower() == h[ci]:
                continue
            team, coach = r[ti]["text"].replace("\n", " ").strip(), r[ci]["text"].strip()
            if not team or not coach or coach in ("—", "-"):
                continue
            for c in [x.strip() for x in re.split(r"\n|;", re.sub(r"\[.*?\]", "", coach)) if x.strip()]:
                T["coaches_wiki"].append(dict(competition=comp, season=season, team=team, coach=c, role="head",
                                              note="season article team table", source="wikipedia", source_url=url))


def _dob(text: str) -> str:
    m = re.search(r"(\d{4}-\d{2}-\d{2})", text or "")
    if m:
        return m.group(1)
    m = re.search(r"\(?(\d{1,2} [A-Z][a-z]+ \d{4}|[A-Z][a-z]+ \d{1,2}, \d{4})\)?", text or "")
    return _date_iso(m.group(1)) if m else (text or "")


def _nat(row, i) -> str:
    """Nationality from a flag cell: the linked national team or federation article."""
    if i is None or i >= len(row) or not row[i]["links"]:
        return ""
    t = row[i]["links"][0].replace("_", " ")
    t = re.sub(r"(?i)\s*(men's )?national (basketball )?team|basketball federation of (the )?|federation of basketball", "", t)
    return t.strip()


def _wiki_team_page(comp, season, title, page, url, T) -> None:
    team = title.split("_", 1)[1].rsplit("_season", 1)[0].replace("_", " ")
    m = re.search(r'>Head coach</a></th><td class="infobox-data[^"]*">(.*?)</td>', page, re.S) or \
        re.search(r'>Head coach</th><td class="infobox-data[^"]*">(.*?)</td>', page, re.S)
    if m:
        cell = _html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>|</li>", "\n", m.group(1))))
        for c in [x.strip() for x in cell.split("\n") if x.strip()]:
            name = re.sub(r"\(.*?\)|\[.*?\]", "", c).strip()
            if name:
                T["coaches_wiki"].append(dict(competition=comp, season=season, team=team, coach=name, role="head",
                                              note="team-season infobox", source="wikipedia", source_url=url))
    for t in wiki_tables(page):
        h = _hdr(t)
        if "date" in h and "score" in h and "game" in h and "preseason" not in t["heading"].lower():
            di, si = h.index("date"), h.index("score")
            for r in t["grid"][1:]:
                if len(r) <= max(di, si):
                    continue
                mm = _QSCORE.search(r[si]["text"])
                md = re.match(r"([A-Za-z]+)\s+(\d{1,2})", r[di]["text"])
                if not mm or not md:
                    continue
                try:
                    mon = datetime.strptime(md.group(1)[:3], "%b").month
                except ValueError:
                    continue
                yr = int(season[:4]) + (1 if "-" in season and mon < 7 else 0)
                T["wiki_gamelog"].append(dict(competition=comp, season=season, team=team, date=f"{yr:04d}-{mon:02d}-{int(md.group(2)):02d}",
                                              pts=tuple(sorted((int(mm.group(1)), int(mm.group(2))))), source_url=url))
        if ("player" in h or "name" in h) and ("height" in h or "ht." in h) and any(x.startswith("pos") for x in h):
            ix = {k: next((i for i, x in enumerate(h) if x.startswith(k)), None) for k in
                  ("pos", "no", "player", "name", "height", "ht", "weight", "wt", "dob", "age", "from", "nat")}
            ix["player"] = ix["player"] if ix["player"] is not None else ix["name"]
            ix["height"] = ix["height"] if ix["height"] is not None else ix["ht"]
            ix["weight"] = ix["weight"] if ix["weight"] is not None else ix["wt"]
            ix["dob"] = ix["dob"] if ix["dob"] is not None else ix["age"]
            for r in t["grid"][1:]:
                def cell(k):
                    i = ix[k]
                    return r[i]["text"].replace("\n", " ").strip() if i is not None and i < len(r) else ""
                if not cell("player") or cell("player").lower() == "player":
                    continue
                T["roster_wiki"].append(dict(competition=comp, season=season, team=team,
                                             player=re.sub(r"\s*\((?:TW|DP|FA|S|GL|L|C)\)", "", cell("player")).strip(),
                                             position=cell("pos"), shirt_number=cell("no"), height=cell("height"),
                                             weight=cell("weight"), birth_date=_dob(cell("dob")),
                                             nationality=cell("nat") or _nat(r, ix["nat"]),
                                             source="wikipedia", source_url=url))
    k = page.find(">Coaches</th>")
    if k > 0:
        seg = page[k:k + 30000]
        seg = seg[:seg.find("<b>Legend</b>")] if "<b>Legend</b>" in seg else seg
        for label, ul in re.findall(r"<b>(Head coach(?:es)?|Assistant(?:\(s\)|s)?[^<]*)</b></div>\s*<ul>(.*?)</ul>", seg, re.S):
            role = "head" if label.lower().startswith("head") else "assistant"
            for li in re.findall(r"<li>(.*?)</li>", ul, re.S):
                name = re.sub(r"\(.*?\)|\[.*?\]", "", _txt(li)).strip()
                if name and len(name) < 60:
                    T["coaches_wiki"].append(dict(competition=comp, season=season, team=team, coach=name, role=role,
                                                  note="team-season roster template", source="wikipedia", source_url=url))


# ------------------------------------------------------------------ sources, terms decisions, coverage, build
SOURCE_ATTEMPTS = (   # url_or_host, status, note -- every source considered for this sport (robots audit 6 Dec 2026)
    ("api.pbpstats.com", "NO_RULES_FILE", "USED: NBA and WNBA game lists, per-game player/period stats, team game logs. No terms page exists "
     "(www.pbpstats.com is a single-page app; its bundle holds only a donate note). Stats are pbpstats' own parse of league "
     "play-by-play, not a copy of a refused site. Slow (20-40 s a request) and robots.txt sometimes times out -> RULES_UNKNOWN "
     "refusals that a re-run retries. G League seasons on pbpstats stop at 2020-21, so G League is not covered."),
    ("www.pbpstats.com", "NO_RULES_FILE", "terms looked for: none published"),
    ("fibalivestats.dcd.shared.geniussports.com", "NO_RULES_FILE", "USED: NBL per-game data.json 2020-21..2024-25 (box, players, "
     "starters, +/-, coaches, assistant coach, referees, attendance). Game IDs from research/data/nbl_results_wide.csv. "
     "geniussports.com has no terms-of-use page (only cookie/privacy policies)."),
    ("www.warrennolan.com", "ALLOWED", "USED: NCAA D1 men team schedule pages (every game: halves, OT, arena, city, both team box lines). "
     "No terms of use published (footer: corrections, privacy policy, copyright notice only)."),
    ("en.wikipedia.org/wiki/", "ALLOWED", "USED: CC BY-SA 4.0 (https://en.wikipedia.org/wiki/Wikipedia:Text_of_the_Creative_Commons_"
     "Attribution-ShareAlike_4.0_International_License). Game boxes, results grids, coaches, coaching changes, NBA/WNBA rosters."),
    ("en.wikipedia.org/w/api.php", "BLOCKED_FOR_AI", "not used (lead's audit)"),
    ("api-live.euroleague.net", "NO_RULES_FILE", "NOT USED: the owner's terms live on www.euroleaguebasketball.net, whose robots.txt "
     "answered 429 on every check today (RULES_UNKNOWN), so the terms could not be read; the API's swagger declares an ApiKey "
     "scheme and lists no public paths. EuroLeague/EuroCup games taken from Wikipedia instead. Re-check and decide."),
    ("www.euroleaguebasketball.net", "RULES_UNKNOWN", "robots.txt 429 (checked 4 times 6 Dec 2026)"),
    ("www.euroleague.net", "RULES_UNKNOWN", "robots.txt 429"),
    ("www.eurocupbasketball.com", "RULES_UNKNOWN", "robots.txt 429"),
    ("feeds.incrowdsports.com", "RULES_UNKNOWN", "robots.txt 502"),
    ("www.acb.com", "TERMS_REFUSED", "robots ALLOWED; https://www.acb.com/es/liga/aviso-legal allows private reproduction for personal "
     "use only and forbids distribution/transformation; the repository is public, so no ACB rows are committed. Wikipedia used."),
    ("live.acb.com", "TERMS_REFUSED", "same owner and terms as acb.com"),
    ("www.legabasket.it", "TERMS_REFUSED", "robots ALLOWED; https://www.legabasket.it/termini-e-condizioni: no copying/distribution "
     "without written authorisation except personal non-commercial use; public repository -> not used. Wikipedia used."),
    ("api-lba.procne.cloud", "TERMS_REFUSED", "LBA's data API; same LBA terms"),
    ("www.nbl.com.au", "ALLOWED", "schedule is an embedded widget from schedule.nbl.com.au (RULES_UNKNOWN 403); no game data in the page"),
    ("schedule.nbl.com.au", "RULES_UNKNOWN", "403 on robots.txt"),
    ("cms.nbl.com.au", "BLOCKED_FOR_AI", "all eight tokens blocked"),
    ("eapi.web.prod.cloud.atriumsports.com", "RULES_UNKNOWN", "403; NBL's 2025-26 onward stats provider"),
    ("api.atriumsports.com", "RULES_UNKNOWN", "no answer"),
    ("www.championsleague.basketball", "TERMS_REFUSED", "robots ALLOWED; footer: 'No portion of FIBA.basketball may be duplicated, "
     "redistributed or manipulated in any form'. BCL from Wikipedia only."),
    ("www.fiba.basketball", "TERMS_REFUSED", "same FIBA notice"),
    ("www.foxsports.com", "TERMS_REFUSED", "https://www.foxsports.com/terms-of-use forbids copy/download/scrape of content"),
    ("www.statmuse.com", "TERMS_REFUSED", "https://www.statmuse.com/terms forbids automated data gathering and compiling a database"),
    ("www.teamrankings.com", "TERMS_REFUSED", "terms of service: no reproduce/store without written consent; also a price site"),
    ("www.nbastuffer.com", "ALLOWED", "not needed (season aggregates only); not used"),
    ("api.collegebasketballdata.com", "LOGIN_OR_KEY", "needs an API key"),
    ("data.ncaa.com", "NO_RULES_FILE", "NOT USED: the feed behind www.ncaa.com, which blocks AI agents (BLOCKED_FOR_AI); not reached another way"),
    ("www.ncaa.com", "BLOCKED_FOR_AI", "ClaudeBot;Claude-Web;anthropic-ai;GPTBot;ChatGPT-User"),
    ("stats.ncaa.org", "RULES_UNKNOWN", "403"),
    ("www.sports-reference.com/cbb", "RULES_UNKNOWN", "403"),
    ("www.basketball-reference.com", "BLOCKED_FOR_AI", "GPTBot"),
    ("www.nba.com / stats.nba.com / cdn.nba.com", "BLOCKED_FOR_AI", "nba.com blocks AI; stats.nba.com excluded on NBA terms; cdn 403"),
    ("www.wnba.com", "BLOCKED_FOR_AI", "lead's audit"),
    ("gleague.nba.com", "TERMS_REFUSED", "robots ALLOWED but NBA property under NBA terms (automated retrieval barred)"),
    ("espn.com / site.api.espn.com", "BLOCKED_FOR_AI", "lead's audit; hoopR/wehoop are ESPN-derived mirrors -> excluded"),
    ("www.proballers.com", "BLOCKED_FOR_AI", "lead's audit"),
    ("www.realgm.com", "RULES_UNKNOWN", "403"),
    ("www.lnb.fr", "RULES_UNKNOWN", "France LNB not covered"),
    ("www.tbf.org.tr", "RULES_UNKNOWN", "403; Turkish league from Wikipedia only"),
    ("www.bsl.org.tr", "RULES_UNKNOWN", "no answer"),
    ("www.easycredit-bbl.de", "BLOCKED_FOR_AI", "lead's audit"),
    ("www.basketball.eurobasket.com", "RULES_UNKNOWN", "no answer"),
    ("www.cbaleague.com", "NO_RULES_FILE", "not used (China CBA not in the chosen ten)"),
    ("www.aba-liga.com / www.vtb-league.com", "ALLOWED", "not used this round (terms not read; Turkish league and BCL chosen)"),
)

EXPECTED_RS = {   # regular-season games where the format is known (none for the to-date 2026-27 / 2026 seasons)
    ("Basketball/NBA", "2020-21"): 1080, **{("Basketball/NBA", s): 1230 for s in ("2021-22", "2022-23", "2023-24", "2024-25", "2025-26")},
    ("Basketball/WNBA", "2021"): 192, ("Basketball/WNBA", "2022"): 216, ("Basketball/WNBA", "2023"): 240,
    ("Basketball/WNBA", "2024"): 240, ("Basketball/WNBA", "2025"): 286,
    **{("Basketball/EuroLeague", s): 306 for s in ("2020-21", "2022-23", "2023-24", "2024-25")},
    ("Basketball/EuroLeague", "2025-26"): 380,
    ("Basketball/NBL", "2020-21"): 162, ("Basketball/NBL", "2021-22"): 140, ("Basketball/NBL", "2022-23"): 140,
    ("Basketball/NBL", "2023-24"): 140, ("Basketball/NBL", "2024-25"): 145,
    ("Basketball/Liga ACB", "2020-21"): 380, **{("Basketball/Liga ACB", s): 306 for s in ("2021-22", "2022-23", "2023-24", "2024-25", "2025-26")},
    **{("Basketball/LBA Serie A", s): 240 for s in ("2021-22", "2022-23", "2023-24", "2024-25", "2025-26")},
    **{("Basketball/Turkish Super League", s): 240 for s in ("2021-22", "2022-23", "2023-24", "2024-25", "2025-26")},
}
COVERAGE_FIELDS = ("competition", "season", "table", "rows", "games_expected", "games_found", "completeness_note", "field_completeness")
FIELD_PCT_FIELDS = ("competition", "season", "table", "field", "rows", "pct_filled")
PRICE_WORDS = re.compile(r"odds|line|spread|price|moneyline|\bats\b|implied|cover|total_line|over_under", re.I)


def _patch_incomplete_nbl(T) -> None:
    """A LiveStats game whose feed stopped before the end keeps its partial box (box_complete=0); its final, quarters and
    OT come from the Wikipedia box for the same home team within a day, when one exists."""
    from datetime import date as _d
    wiki = {}
    for w in T["wiki_nbl"]:
        if w.get("date"):
            wiki.setdefault(w["home_team"].lower(), []).append(w)
    for r in T["games"]:
        if r["source"] != "fibalivestats" or not r.get("note", "").startswith("LiveStats feed stopped"):
            continue
        d0 = _d.fromisoformat(r["date"])
        cand = [w for w in wiki.get(r["home_team"].lower(), []) if abs((_d.fromisoformat(w["date"]) - d0).days) <= 1
                and w["away_team"].lower() == r["away_team"].lower()]
        if len(cand) != 1:
            r["home_pts"] = r["away_pts"] = ""
            r["note"] += "; no matching Wikipedia box, final left blank"
            continue
        w = cand[0]
        for k in ("home_pts", "away_pts", "home_p1", "home_p2", "home_p3", "home_p4", "away_p1", "away_p2", "away_p3", "away_p4",
                  "ot_periods", "home_ot_pts", "away_ot_pts", "home_reg_pts", "away_reg_pts"):
            r[k] = w.get(k, "")
        r["note"] += f"; final and quarters from Wikipedia ({w['source_url']})"


SPOT_FIELDS = ("competition", "season", "checked_source", "against_source", "games_checked", "matched", "unmatched",
               "examples_unmatched")


def spot_checks(T) -> list[dict]:
    """Second-source checks: pbpstats NBA/WNBA finals against Wikipedia team-season game logs (date +-1 day, same score
    pair), and NBL LiveStats finals against Wikipedia NBL game boxes."""
    from datetime import date as _d, timedelta
    out = []
    idx = {}
    for r in T["games"]:
        if r["source"] in ("pbpstats", "fibalivestats") and r.get("date"):
            idx.setdefault((r["competition"], r["date"], tuple(sorted((_int(r["home_pts"]), _int(r["away_pts"]))))), []).append(r)

    def hit(comp, day, pts):
        d0 = _d.fromisoformat(day)
        return any((comp, (d0 + timedelta(days=k)).isoformat(), pts) in idx for k in (-1, 0, 1))
    groups = {}
    for w in T["wiki_gamelog"]:
        groups.setdefault((w["competition"], w["season"], "pbpstats", "wikipedia team-season game logs"), []).append(
            (w["date"], w["pts"], w["team"]))
    for w in T["wiki_nbl"]:
        if w.get("date"):
            groups.setdefault((w["competition"], w["season"], "fibalivestats", "wikipedia NBL season boxes"), []).append(
                (w["date"], tuple(sorted((_int(w["home_pts"]), _int(w["away_pts"])))), w["home_team"]))
    have_cs = {(r["competition"], r["season"]) for r in T["games"] if r["source"] in ("pbpstats", "fibalivestats")}
    pairs = {}
    for comp, season, gid, day, pts in T["ncaa_pairs"]:
        pairs.setdefault((comp, season, gid), []).append((day, pts))
    by_cs = {}
    for (comp, season, gid), v in pairs.items():
        if len(v) >= 2:
            by_cs.setdefault((comp, season), []).append((gid, v))
    for (comp, season), items in sorted(by_cs.items()):
        bad = [(gid, v) for gid, v in items if len({x for x in v}) > 1]
        out.append(dict(competition=comp, season=season, checked_source="warrennolan (team A page)",
                        against_source="warrennolan (team B page; same site, not independent)", games_checked=len(items),
                        matched=len(items) - len(bad), unmatched=len(bad),
                        examples_unmatched="; ".join(f"{g} {v}" for g, v in bad[:3])))
    for (comp, season, src, against), items in sorted(groups.items()):
        if (comp, season) not in have_cs:
            continue
        miss = [i for i in items if not hit(comp, i[0], i[1])]
        out.append(dict(competition=comp, season=season, checked_source=src, against_source=against, games_checked=len(items),
                        matched=len(items) - len(miss), unmatched=len(miss),
                        examples_unmatched="; ".join(f"{d} {t} {p[0]}-{p[1]}" for d, p, t in miss[:5])))
    return out


SCHED_FIELDS = ("competition", "season", "phase", "game_id", "date", "team", "team_id", "opponent", "is_home", "neutral",
                "rest_days", "back_to_back", "games_last_7_days", "game_number")


def team_schedule(games) -> list[dict]:
    """Rest days and back-to-backs derived from the dated GAMES rows (one row per team per game, within a competition)."""
    from datetime import date as _d
    by = {}
    for r in games:
        if not r.get("date"):
            continue
        for side, other in (("home", "away"), ("away", "home")):
            key = (r["competition"], r[f"{side}_team_id"] or r[f"{side}_team"])
            by.setdefault(key, []).append(dict(
                competition=r["competition"], season=r["season"], phase=r.get("phase", ""), game_id=r["game_id"],
                date=r["date"], team=r[f"{side}_team"], team_id=r[f"{side}_team_id"], opponent=r[f"{other}_team"],
                is_home=int(side == "home") if str(r.get("neutral", "")) != "1" else "", neutral=r.get("neutral", "")))
    out = []
    for key, rows in by.items():
        rows.sort(key=lambda x: (x["date"], x["game_id"]))
        days = [_d.fromisoformat(x["date"]) for x in rows]
        n_by_season = {}
        for i, x in enumerate(rows):
            n_by_season[x["season"]] = n_by_season.get(x["season"], 0) + 1
            x["game_number"] = n_by_season[x["season"]]
            prev = days[i - 1] if i and rows[i - 1]["season"] == x["season"] else None
            x["rest_days"] = (days[i] - prev).days - 1 if prev else ""
            x["back_to_back"] = int((days[i] - prev).days == 1) if prev else ""
            x["games_last_7_days"] = sum(1 for j in range(max(0, i - 10), i) if 0 < (days[i] - days[j]).days <= 7)
            out.append(x)
    out.sort(key=lambda x: (x["competition"], x["season"], x["date"], x["game_id"], x["team"]))
    return out


def _completeness(rows, fields):
    n = len(rows)
    return {f: (round(100 * sum(1 for r in rows if r.get(f) not in (None, "")) / n, 1) if n else 0.0) for f in fields}


def _safe(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", s.split("/", 1)[-1]).strip("_")


def build(cache: Path = CACHE, out: Path = OUT) -> dict:
    """Rebuild every table from the cache (no network)."""
    g = Getter(cache, offline=True)
    T = {k: [] for k in ("games", "teams", "players", "officials", "coach_games", "roster_seen", "coaches_wiki",
                         "coach_changes", "roster_wiki", "wiki_gamelog", "wiki_nbl", "ncaa_pairs")}
    parse_pbpstats(g, T)
    parse_nbl_fls(g, T)
    parse_ncaa_wn(g, T)
    parse_wiki(g, T)
    # a game the league sources hold is not repeated from Wikipedia (NBL 2020-21..2024-25 come from LiveStats)
    fls_seasons = {r["season"] for r in T["games"] if r["source"] == "fibalivestats"}
    T["wiki_nbl"] = [r for r in T["games"] if r["competition"] == "Basketball/NBL" and r["source"] == "wikipedia"]
    _patch_incomplete_nbl(T)
    checks = spot_checks(T)
    T["games"] = [r for r in T["games"] if not (r["competition"] == "Basketball/NBL" and r["source"] == "wikipedia"
                                                  and r["season"] in fls_seasons)]
    games = sorted(T["games"], key=lambda r: (r["competition"], r["season"], r.get("date") or "", str(r["game_id"])))
    out.mkdir(parents=True, exist_ok=True)
    written = {}
    _write(out / "GAMES.csv", GAME_FIELDS, games); written["GAMES"] = len(games)
    for name, rows, fields in (("TEAM_GAME_STATS", T["teams"], TEAM_FIELDS), ("PLAYER_GAME_STATS", T["players"], PLAYER_FIELDS)):
        for old in out.glob(f"{name}*.csv"):
            old.unlink()
        by = {}
        for r in rows:
            by.setdefault(r["competition"], []).append(r)
        for comp, rs in by.items():
            rs.sort(key=lambda r: (r["season"], r.get("date") or "", str(r["game_id"]), str(r.get("team")), str(r.get("player", ""))))
            if len(rs) > 120000:
                for season in sorted({r["season"] for r in rs}):
                    part = [r for r in rs if r["season"] == season]
                    _write(out / f"{name}_{_safe(comp)}_{season}.csv", fields, part)
            else:
                _write(out / f"{name}_{_safe(comp)}.csv", fields, rs)
        written[name] = len(rows)
    # PLAYERS: one row per competition-season-team-player, with the richest fields any source gives
    players = {}
    for r in T["roster_wiki"]:
        players[(r["competition"], r["season"], r["team"], r["player"])] = dict(r, games="")
    counts = {}
    for r in T["players"]:
        k = (r["competition"], r["season"], r["team"], r["player"])
        counts[k] = counts.get(k, 0) + 1
        if k not in players:
            players[k] = dict(competition=r["competition"], season=r["season"], team=r["team"], player_id=r.get("player_id", ""),
                              player=r["player"], position=r.get("position", ""), shirt_number=r.get("shirt_number", ""),
                              source=r["source"], source_url=r["source_url"])
    for r in T["roster_seen"]:
        k = (r["competition"], r["season"], r["team"], r["player"])
        players.setdefault(k, dict(r))
    for k, v in players.items():
        v["games"] = counts.get(k, v.get("games", "") or 0)
    prow = sorted(players.values(), key=lambda r: (r["competition"], r["season"], r["team"], r["player"]))
    _write(out / "PLAYERS.csv", PLAYERS_FIELDS, prow); written["PLAYERS"] = len(prow)
    # COACHES: per-game coach fields aggregated to team-season spells + Wikipedia tables
    agg = {}
    for comp, season, team, coach, role, date, url in T["coach_games"]:
        a = agg.setdefault((comp, season, team, coach, role), dict(games=0, first=date, last=date, url=url))
        a["games"] += 1
        a["first"], a["last"] = min(a["first"], date), max(a["last"], date)
    for r in T["games"]:
        if r.get("source") == "pbpstats":
            continue
    crow = [dict(competition=c, season=s, team=t, coach=co, role=ro, games=a["games"], first_game=a["first"], last_game=a["last"],
                 note="from per-game box score", source="fibalivestats", source_url=a["url"]) for (c, s, t, co, ro), a in agg.items()]
    have = {(r["competition"], r["season"], r["team"], r["coach"], r["role"]) for r in crow}
    for r in T["coaches_wiki"]:
        k = (r["competition"], r["season"], r["team"], r["coach"], r["role"])
        if k not in have:
            have.add(k)
            crow.append(r)
    crow.sort(key=lambda r: (r["competition"], r["season"], r["team"], r["role"] != "head", r["coach"]))
    _write(out / "COACHES.csv", COACH_FIELDS, crow); written["COACHES"] = len(crow)
    ch = sorted(T["coach_changes"], key=lambda r: (r["competition"], r["season"], r["team"]))
    _write(out / "COACH_CHANGES.csv", COACH_CHANGE_FIELDS, ch); written["COACH_CHANGES"] = len(ch)
    offs = sorted(T["officials"], key=lambda r: (r["competition"], r["season"], r["date"], r["game_id"], r["role"]))
    _write(out / "OFFICIALS.csv", OFFICIAL_FIELDS, offs); written["OFFICIALS"] = len(offs)
    sched = team_schedule(games)
    _write(out / "TEAM_SCHEDULE.csv", SCHED_FIELDS, sched); written["TEAM_SCHEDULE"] = len(sched)
    # coverage and field completeness
    cov, fpct = [], []
    key_fields = {
        "GAMES": [f for f in GAME_FIELDS if f not in ("competition", "season", "source", "source_url", "game_id")],
        "TEAM_GAME_STATS": [f for f in TEAM_FIELDS if f not in ("competition", "season", "source", "source_url", "game_id")],
        "PLAYER_GAME_STATS": [f for f in PLAYER_FIELDS if f not in ("competition", "season", "source", "source_url", "game_id")],
        "PLAYERS": ["position", "shirt_number", "height", "weight", "birth_date", "nationality", "games"],
        "COACHES": ["coach", "role", "games"],
        "OFFICIALS": ["official"],
    }
    tables = dict(GAMES=games, TEAM_GAME_STATS=T["teams"], PLAYER_GAME_STATS=T["players"], PLAYERS=prow, COACHES=crow,
                  OFFICIALS=offs)
    cs_all = sorted({(r["competition"], r["season"]) for r in games} | {(r["competition"], r["season"]) for r in crow})
    grouped = {}
    for tname, rows in tables.items():
        for r in rows:
            grouped.setdefault((tname, r["competition"], r["season"]), []).append(r)
    for comp, season in cs_all:
        gs = grouped.get(("GAMES", comp, season), [])
        reg = [r for r in gs if r.get("phase") == "regular"]
        for tname in tables:
            rs = grouped.get((tname, comp, season), [])
            pct = _completeness(rs, key_fields[tname])
            note = ""
            if tname == "GAMES":
                exp = EXPECTED_RS.get((comp, season), "")
                note = f"regular-season games found {len(reg)}" + (f" of {exp}" if exp else "") + \
                       f"; all phases {len(gs)}; sources {sorted({r['source'] for r in gs})}"
            gids = len({r["game_id"] for r in rs}) if tname in ("TEAM_GAME_STATS", "PLAYER_GAME_STATS", "OFFICIALS") else len(gs)
            cov.append(dict(competition=comp, season=season, table=tname, rows=len(rs),
                            games_expected=EXPECTED_RS.get((comp, season), "") if tname == "GAMES" else "",
                            games_found=gids, completeness_note=note,
                            field_completeness=";".join(f"{f}={v:g}" for f, v in pct.items())))
            fpct += [dict(competition=comp, season=season, table=tname, field=f, rows=len(rs), pct_filled=v) for f, v in pct.items()]
    _write(out / "COVERAGE.csv", COVERAGE_FIELDS, cov)
    _write(out / "SPOT_CHECKS.csv", SPOT_FIELDS, checks)
    _write(out / "FIELD_COMPLETENESS.csv", FIELD_PCT_FIELDS, fpct)
    _write(out / "SOURCE_ATTEMPTS.csv", ("url_or_host", "status", "note"),
           [dict(url_or_host=a, status=b, note=c) for a, b, c in SOURCE_ATTEMPTS])
    # receipts: every body in the cache that a table can come from
    recs = []
    if g.receipts_path.exists():
        for line in g.receipts_path.read_text("utf-8").splitlines():
            try:
                recs.append(json.loads(line))
            except ValueError:
                continue
    _write(out / "RECEIPTS.csv", RECEIPT_FIELDS, recs)
    # no price-like column may exist in any written header
    for f in out.glob("*.csv"):
        head = f.open(encoding="utf-8").readline().strip().split(",")
        bad = [h for h in head if PRICE_WORDS.search(h) and h not in ("lead_changes",)]
        if bad:
            raise ValueError(f"price-like column in {f.name}: {bad}")
    return written


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", type=Path, default=CACHE, help="raw cache folder OUTSIDE the repository")
    ap.add_argument("--download", default="", help="comma list of: pbpstats, pbpstats-teams, pbpstats-players, nbl, ncaa, wiki")
    ap.add_argument("--no-build", action="store_true")
    a = ap.parse_args(argv)
    g = Getter(a.cache)
    log = lambda s: print(time.strftime("%H:%M:%S"), s, flush=True)  # noqa: E731
    jobs = dict(pbpstats=lambda: download_pbpstats(g, "all", log=log),
                **{"pbpstats-teams": lambda: download_pbpstats(g, "teams", log=log),
                   "pbpstats-players": lambda: download_pbpstats(g, "players", log=log)},
                nbl=lambda: download_nbl_fls(g, log=log), ncaa=lambda: download_ncaa_wn(g, log=log),
                wiki=lambda: download_wiki(g, log=log))
    for j in [x for x in a.download.split(",") if x]:
        jobs[j]()
    if not a.no_build:
        print(build(a.cache))


if __name__ == "__main__":
    main()
