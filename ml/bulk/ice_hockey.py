"""Ice hockey bulk stats (BULK-v2, repo release v30.1).

    python -m ml.bulk.ice_hockey --cache ~/sports_bulk_cache/ice_hockey            download everything missing, then build
    python -m ml.bulk.ice_hockey --cache ... --download liiga,sweden                          resume one or more downloads only
    python -m ml.bulk.ice_hockey --cache ... --build                                          rebuild the CSVs from the cache (no network)

Every request goes through ml.bulk_history.fetch (the one checked fetcher: robots.txt for all eight AI agent names, redirect
checks). Raw bodies stay in the cache outside the repository, indexed by URL in url_index.json, so a re-run only downloads what is
missing. At least 1.2 s between requests to one host; 429/5xx back off 30 s then 120 s and give up after three tries (failures.jsonl).
Output: research/bulk_history/ice_hockey/v30.1/. Captured today means known today: history for future cards and studies, never
point-in-time evidence for a past forecast. No odds, lines (betting), totals or prices are read or stored ("line" columns here are
hockey line combinations; "linesmen" are on-ice officials).

Sources and terms decisions (details in PROVENANCE.md and SOURCE_ATTEMPTS.csv):
- NHL: MoneyPuck (moneypuck.com/data.htm, files on peter-tanner.com/moneypuck/downloads). Data page: "free to use for
  non-commercial purposes ... Please clearly credit MoneyPuck.com"; only the files the page lists are fetched.
- Liiga: liiga.fi/api/v2 endpoints that liiga.fi's own JavaScript calls (games list, game detail, game stats). robots.txt is blank;
  the terms page renders only through builder.io with an embedded key, so it could not be read (flagged TERMS_UNREAD).
- SHL, HockeyAllsvenskan: stats.swehockey.se (Swedish Ice Hockey Association), server-rendered pages; no terms page, copyright
  footer only.
- KHL, Czech Extraliga, National League, DEL, ICE Hockey League, Slovak Extraliga, Metal Ligaen, Norway, IIHF WC, Champions Hockey
  League: results with period scores from hockeyarchives.info (the author's own compilation; no terms page).
- Head coaches: en.wikipedia.org/wiki/ pages (CC BY-SA 4.0); Swedish coaches (head + assistants) from swehockey game line-ups.
Refused: NHL API hosts (blocked for scripts), hockey-reference, hockeydb, Natural Stat Trick, QuantHockey, eurohockey,
khl.ru/shl.se/hokej.cz/iihf.com (rules unknown), HockeyTech feed for AHL/ECHL/PWHL/CHL (client key), SIHF (Firebase key),
penny-del.org (Impressum: copies for private non-commercial use only, distribution needs consent).
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import time
import urllib.error
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

from ml.bulk_history import fetch, _write, _append_receipts, ROOT

OUT = ROOT / "research" / "bulk_history" / "ice_hockey" / "v30.1"
DEFAULT_CACHE = (Path.home() / "sports_bulk_cache/ice_hockey")
SEASONS = ("2020-21", "2021-22", "2022-23", "2023-24", "2024-25", "2025-26", "2026-27")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Fetcher:
    """Cached, polite wrapper around ml.bulk_history.fetch (the one checked fetcher).

    The cache keeps every raw body under its SHA-256 and a small url->receipt index (url_index.json), so a re-run never
    downloads a URL it already holds. At least ``gap`` seconds pass between two requests to the same host; 429/5xx back off
    30 s then 120 s and give up after 3 tries (logged in ``failures``)."""

    def __init__(self, cache: Path, gap: float = 1.2, offline: bool = False):
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.index_path = self.cache / "url_index.json"
        self.index = json.loads(self.index_path.read_text(encoding="utf-8")) if self.index_path.exists() else {}
        self.gap, self.offline = gap, offline
        self.last: dict[str, float] = {}
        self.receipts: list[dict] = []
        self.failures: list[dict] = []
        self.new_since_save = 0

    def has(self, url: str) -> bool:
        rec = self.index.get(url)
        return bool(rec) and (self.cache / rec["sha256"]).exists()

    def body(self, url: str) -> bytes | None:
        """Cached body only (no network)."""
        rec = self.index.get(url)
        if rec and (self.cache / rec["sha256"]).exists():
            return (self.cache / rec["sha256"]).read_bytes()
        return None

    def get(self, url: str, dataset: str) -> bytes | None:
        cached = self.body(url)
        if cached is not None or self.offline:
            return cached
        host = urllib.parse.urlparse(url).netloc
        for attempt, wait in enumerate((30, 120, None)):
            pause = self.gap - (time.monotonic() - self.last.get(host, 0.0))
            if pause > 0:
                time.sleep(pause)
            self.last[host] = time.monotonic()
            got: list = []
            try:
                raw = fetch(url, self.cache, dataset, got)
            except urllib.error.HTTPError as exc:
                if exc.code in (429, 500, 502, 503, 504) and wait:
                    time.sleep(wait)
                    continue
                self.failures.append(dict(url=url, error=f"HTTP {exc.code}", at=_now()))
                return None
            except Exception as exc:  # refused by the source check, timeouts, etc.: logged, never worked around
                msg = str(exc)[:160]
                if ("timed out" in msg or "Connection" in msg) and wait:
                    time.sleep(wait)
                    continue
                self.failures.append(dict(url=url, error=type(exc).__name__ + ": " + msg, at=_now()))
                return None
            rec = got[0]
            self.index[url] = rec
            self.receipts.append(rec)
            self.new_since_save += 1
            if self.new_since_save >= 20:
                self.save()
            return raw
        self.failures.append(dict(url=url, error="gave up after 3 tries", at=_now()))
        return None

    def save(self) -> None:
        if self.index_path.exists():  # merge with what another run (or an earlier session) wrote meanwhile
            try:
                disk = json.loads(self.index_path.read_text(encoding="utf-8"))
                disk.update(self.index)
                self.index = disk
            except ValueError:
                pass
        tmp = self.index_path.with_suffix(f".{id(self)}.tmp")
        tmp.write_text(json.dumps(self.index, indent=0), encoding="utf-8")
        for _ in range(20):           # Windows: another run may hold the index open for a moment
            try:
                tmp.replace(self.index_path)
                break
            except PermissionError:
                time.sleep(0.5)
        else:
            tmp.unlink(missing_ok=True)   # the next save retries; bodies are already on disk under their hash
        self.new_since_save = 0
        if self.failures:
            with open(self.cache / "failures.jsonl", "a", encoding="utf-8") as fh:
                for f in self.failures:
                    fh.write(json.dumps(f) + "\n")
            self.failures = []


# ------------------------------------------------------------------ NHL (MoneyPuck)
MP = "https://moneypuck.com/moneypuck/playerData"
PT = "https://peter-tanner.com/moneypuck/downloads"
MP_YEARS = (2020, 2021, 2022, 2023, 2024, 2025, 2026)   # MoneyPuck season 2020 = 2020-21


def nhl_urls() -> list[str]:
    urls = [f"{MP}/careers/gameByGame/all_teams.csv", f"{MP}/playerBios/allPlayersLookup.csv",
            f"{PT}/MoneyPuckDataDictionaryForPlayers.csv", f"{PT}/MoneyPuck_Shot_Data_Dictionary.csv"]
    for y in MP_YEARS:
        urls += [f"{PT}/shots_{y}.zip"] + [f"{PT}/seasonPlayersSummary/{k}/{y}.zip" for k in ("skaters", "goalies", "lines")]
        urls += [f"{MP}/seasonSummary/{y}/regular/{k}.csv" for k in ("skaters", "goalies", "teams", "lines")]
    return urls


def download_nhl(f: Fetcher) -> None:
    for url in nhl_urls():
        f.get(url, "ice_hockey/NHL")
    f.save()


# ------------------------------------------------------------------ Liiga (liiga.fi, the league's own site API)
LIIGA = "https://liiga.fi/api/v2"
LIIGA_SEASONS = (2021, 2022, 2023, 2024, 2025, 2026, 2027)      # Liiga season 2021 = 2020-21
LIIGA_TOURNAMENTS = ("runkosarja", "playoffs")


def liiga_schedule_url(season: int, tournament: str) -> str:
    return f"{LIIGA}/games?tournament={tournament}&season={season}"


def download_liiga(f: Fetcher, refresh_current: bool = False) -> None:
    for season in LIIGA_SEASONS:
        for tour in LIIGA_TOURNAMENTS:
            url = liiga_schedule_url(season, tour)
            if refresh_current and season == LIIGA_SEASONS[-1]:
                f.index.pop(url, None)
            raw = f.get(url, "ice_hockey/Liiga")
            if not raw:
                continue
            for g in json.loads(raw):
                if not g.get("ended"):
                    continue
                f.get(f"{LIIGA}/games/{season}/{g['id']}", "ice_hockey/Liiga")
                f.get(f"{LIIGA}/games/stats/{season}/{g['id']}", "ice_hockey/Liiga")
        f.save()


# ------------------------------------------------------------------ Sweden (stats.swehockey.se, Swedish Ice Hockey Association)
SWE = "https://stats.swehockey.se"
# league -> (season label -> root event id), read from the season selector on each league's schedule page
SWE_ROOTS = {"SHL": 20961, "HockeyAllsvenskan": 20962}


def _swe_options(html: str, kind: str = "Overview") -> list[tuple[str, int]]:
    import re
    out = []
    for block in re.findall(r"<select[^>]*>(.*?)</select>", html, re.S):
        out.append([(lab.strip(), int(i)) for i, lab in re.findall(
            rf'<option[^>]*value="/ScheduleAndResults/(?:{kind}|Schedule|Live)/(\d+)"[^>]*>([^<]+)</option>', block)])
    return out


def swe_game_ids(html: str) -> list[int]:
    import re
    return sorted({int(x) for x in re.findall(r"/Game/Events/(\d+)", html)})


def download_sweden(f: Fetcher, leagues=("SHL", "HockeyAllsvenskan")) -> None:
    """SHL events + line-ups, then HockeyAllsvenskan events, then HockeyAllsvenskan line-ups (most important first)."""
    _download_sweden(f, ("SHL",), ("Events", "LineUps"))
    _download_sweden(f, ("HockeyAllsvenskan",), ("Events",))
    _download_sweden(f, ("HockeyAllsvenskan",), ("LineUps",))


def _download_sweden(f: Fetcher, leagues, pages) -> None:
    import re
    for league in leagues:
        root = f.get(f"{SWE}/ScheduleAndResults/Schedule/{SWE_ROOTS[league]}", "ice_hockey/Sweden")
        if not root:
            continue
        seasons = [(lab, i) for lab, i in _swe_options(root.decode("utf-8", "replace"))[0] if re.fullmatch(r"20\d\d-\d\d", lab)]
        for label, sid in seasons:
            if label < "2020-21":
                continue
            html = f.get(f"{SWE}/ScheduleAndResults/Schedule/{sid}", "ice_hockey/Sweden")
            if not html:
                continue
            events = [sid] + [i for lab, i in _swe_options(html.decode("utf-8", "replace"))[1] if i != sid]
            for ev in events:
                page = html if ev == sid else f.get(f"{SWE}/ScheduleAndResults/Schedule/{ev}", "ice_hockey/Sweden")
                if not page:
                    continue
                for gid in swe_game_ids(page.decode("utf-8", "replace")):
                    for kind in pages:
                        f.get(f"{SWE}/Game/{kind}/{gid}", "ice_hockey/Sweden")
            f.save()


# ------------------------------------------------------------------ Hockey Archives (hockeyarchives.info, results with periods)
HA = "https://www.hockeyarchives.info"
# page stem -> competitions read from it (section matching in the parser)
HA_PAGES = ("Russie", "Tcheque", "Suisse", "Allemagne", "Autriche", "Norvege", "Slovaquie", "Danemark", "mondial", "CHL")
HA_YEARS = (2021, 2022, 2023, 2024, 2025, 2026, 2027)             # page year 2021 = season 2020-21


def download_hockeyarchives(f: Fetcher) -> None:
    for y in HA_YEARS:
        for stem in HA_PAGES:
            f.get(f"{HA}/{stem}{y}.htm", "ice_hockey/HockeyArchives")
    f.save()


# ------------------------------------------------------------------ Wikipedia (season articles; CC BY-SA 4.0; /wiki/ pages only)
WIKI = "https://en.wikipedia.org/wiki/"
WIKI_LEAGUES = {   # competition -> article pattern ({s} = "2023–24", {y} = end year)
    "Ice Hockey/NHL": "{s}_NHL_season", "Ice Hockey/AHL": "{s}_AHL_season", "Ice Hockey/KHL": "{s}_KHL_season",
    "Ice Hockey/SHL": "{s}_SHL_season", "Ice Hockey/Liiga": "{s}_Liiga_season", "Ice Hockey/DEL": "{s}_DEL_season",
    "Ice Hockey/National League": "{s}_National_League_(ice_hockey)_season", "Ice Hockey/Czech Extraliga": "{s}_Czech_Extraliga_season",
    "Ice Hockey/ICE Hockey League": "{s}_ICE_Hockey_League_season", "Ice Hockey/HockeyAllsvenskan": "{s}_HockeyAllsvenskan_season",
    "Ice Hockey/PWHL": "{s}_PWHL_season", "Ice Hockey/Champions Hockey League": "{s}_Champions_Hockey_League",
    "Ice Hockey/IIHF World Championship": "{y}_IIHF_World_Championship",
}


def _season_label(start_year: int) -> str:
    return f"{start_year}–{str(start_year + 1)[2:]}"


def wiki_url(title: str) -> str:
    return WIKI + urllib.parse.quote(title, safe="_()'")


def download_wikipedia(f: Fetcher) -> None:
    import re
    for start in range(2020, 2027):
        s = _season_label(start)
        for comp, pat in WIKI_LEAGUES.items():
            f.get(wiki_url(pat.format(s=s, y=start + 1)), "ice_hockey/Wikipedia")
        # NHL team-season articles (head coach in the infobox)
        for code in NHL_TEAMS:
            name = nhl_team_name(code, start)
            if name:
                f.get(wiki_url(f"{s}_{name.replace(' ', '_')}_season"), "ice_hockey/Wikipedia")
        f.save()


NHL_TEAMS = {"ANA": "Anaheim Ducks", "ARI": "Arizona Coyotes", "BOS": "Boston Bruins", "BUF": "Buffalo Sabres", "CAR": "Carolina Hurricanes",
             "CBJ": "Columbus Blue Jackets", "CGY": "Calgary Flames", "CHI": "Chicago Blackhawks", "COL": "Colorado Avalanche",
             "DAL": "Dallas Stars", "DET": "Detroit Red Wings", "EDM": "Edmonton Oilers", "FLA": "Florida Panthers", "LAK": "Los Angeles Kings",
             "MIN": "Minnesota Wild", "MTL": "Montreal Canadiens", "NJD": "New Jersey Devils", "NSH": "Nashville Predators",
             "NYI": "New York Islanders", "NYR": "New York Rangers", "OTT": "Ottawa Senators", "PHI": "Philadelphia Flyers",
             "PIT": "Pittsburgh Penguins", "SJS": "San Jose Sharks", "SEA": "Seattle Kraken", "STL": "St. Louis Blues",
             "TBL": "Tampa Bay Lightning", "TOR": "Toronto Maple Leafs", "UTA": "Utah Hockey Club", "VAN": "Vancouver Canucks",
             "VGK": "Vegas Golden Knights", "WPG": "Winnipeg Jets", "WSH": "Washington Capitals"}


def nhl_team_name(code: str, start: int) -> str:
    if code == "ARI":
        return "Arizona Coyotes" if start <= 2023 else ""
    if code == "UTA":
        return "" if start <= 2023 else ("Utah Hockey Club" if start == 2024 else "Utah Mammoth")
    if code == "SEA" and start < 2021:
        return ""
    return NHL_TEAMS[code]


# ================================================================== BUILD (offline: cached raw bodies -> tidy CSVs)
import re
import html as _html
import zipfile
from collections import defaultdict, Counter

GAME_FIELDS = ("competition", "season", "game_id", "date", "start_time", "stage", "home_team", "away_team", "home_score", "away_score",
               "decided_in", "home_reg", "away_reg", "p1_home", "p1_away", "p2_home", "p2_away", "p3_home", "p3_away", "ot_home", "ot_away",
               "ot_periods", "so_home", "so_away", "periods_raw", "attendance", "venue", "referees", "linesmen", "note", "source", "source_url")
TEAM_FIELDS = ("competition", "season", "game_id", "date", "team", "opponent", "home_away", "situation", "toi_sec", "goals_for", "goals_against",
               "shots_for", "shots_against", "shots_by_period", "shot_attempts_for", "shot_attempts_against", "unblocked_attempts_for",
               "unblocked_attempts_against", "missed_shots_for", "blocked_by_opponent", "shots_blocked", "xg_for", "xg_against",
               "hd_shots_for", "hd_shots_against", "hd_xg_for", "hd_xg_against", "hd_goals_for", "hd_goals_against", "pp_goals",
               "pp_opportunities", "pp_pct", "pp_time", "sh_goals", "penalties", "penalties_drawn", "pim", "faceoffs_won", "faceoffs_lost",
               "hits", "hits_against", "takeaways", "giveaways", "empty_net_goals_for", "saves", "save_pct", "expected_goals_source", "source")
PLAYER_FIELDS = ("competition", "season", "game_id", "date", "player_id", "player", "team", "opponent", "home_away", "position", "jersey",
                 "line", "situation", "toi_sec", "shifts", "goals", "assists", "primary_assists", "secondary_assists", "points", "plus_minus",
                 "shots_on_goal", "shot_attempts", "missed_shots", "shots_blocked_by_opp", "ixg", "hd_shots", "pim", "penalties",
                 "penalties_drawn", "faceoffs_won", "faceoffs_lost", "hits", "takeaways", "giveaways", "shots_blocked", "pp_goals",
                 "sh_goals", "en_goals", "gw_goal", "onice_gf", "onice_ga", "onice_sf", "onice_sa", "onice_cf", "onice_ca", "onice_xgf",
                 "onice_xga", "office_xgf", "office_xga", "oz_starts", "dz_starts", "distance_m", "game_score", "source")
GOALIE_FIELDS = ("competition", "season", "game_id", "date", "player_id", "player", "team", "opponent", "home_away", "situation", "started",
                 "played_most", "toi_sec", "shots_against", "saves", "goals_against", "save_pct", "xga", "gsax", "hd_shots_against",
                 "hd_goals_against", "hd_xga", "unblocked_against", "rebounds", "source")
PLAYERS_FIELDS = ("competition", "player_id", "player", "position", "shoots", "height_cm", "weight_kg", "birth_date", "nationality",
                  "birth_place", "source")
ROSTER_FIELDS = ("competition", "season", "team", "player_id", "player", "position", "jersey", "games", "source")
LINEUP_FIELDS = ("competition", "season", "game_id", "team", "player_id", "player", "jersey", "position", "line", "captain", "source")
COACH_FIELDS = ("competition", "season", "team", "role", "name", "games", "first_game", "last_game", "source", "source_url")
SHOT_FIELDS = ("competition", "season", "game_id", "shot_id", "period", "time_sec", "team", "is_home", "event", "shooter_id", "shooter",
               "goalie_id", "goalie", "shot_type", "distance", "angle", "x", "y", "xg", "home_skaters", "away_skaters", "empty_net",
               "rebound", "rush", "home_goals_before", "away_goals_before", "playoff")
LINE_FIELDS = ("competition", "season", "team", "line_id", "line_name", "position", "situation", "games", "toi_sec", "xgf", "xga", "gf", "ga",
               "cf", "ca", "sf", "sa", "source")

PRICE_WORDS = re.compile(r"odds|line_?s?$|spread|price|moneyline|\bats\b|implied|probab|bet", re.I)


def _f(x, nd=3):
    """number cleanup: '12.0' -> 12, '' stays ''"""
    if x is None or x == "":
        return ""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return x
    return int(v) if v == int(v) else round(v, nd)


def _season_of(start_year: int) -> str:
    return f"{start_year}-{str(start_year + 1)[2:]}"


def _csv_rows(raw: bytes):
    return csv.DictReader(io.StringIO(raw.decode("utf-8-sig", "replace")))


def _zip_csv(raw: bytes):
    z = zipfile.ZipFile(io.BytesIO(raw))
    name = [n for n in z.namelist() if n.endswith(".csv")][0]
    return csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8", errors="replace"))


class Tables:
    def __init__(self):
        self.t = defaultdict(list)
        self.coverage_notes = {}

    def add(self, table, row):
        self.t[table].append(row)


# ------------------------------------------------------------------ NHL build
NHL = "Ice Hockey/NHL"
MP_SITUATIONS = ("all", "5on5", "5on4", "4on5", "other")


def _ft_in_to_cm(s: str):
    m = re.match(r"(\d+)' ?(\d+)", s or "")
    return round((int(m.group(1)) * 12 + int(m.group(2))) * 2.54) if m else ""


MP_CODES = {"T.B": "TBL", "N.J": "NJD", "L.A": "LAK", "S.J": "SJS"}   # MoneyPuck writes both forms across seasons


def _nc(code: str) -> str:
    return MP_CODES.get(code, code)


def build_nhl(f: Fetcher, T: Tables) -> None:
    src = "MoneyPuck.com (credit MoneyPuck.com; non-commercial)"
    url_teams = f"{MP}/careers/gameByGame/all_teams.csv"
    raw = f.body(url_teams)
    if not raw:
        return
    games = {}
    team_rows = []
    for r in _csv_rows(raw):
        if int(r["season"]) not in MP_YEARS or r["position"] != "Team Level":
            continue
        season = _season_of(int(r["season"]))
        gid = r["gameId"]
        home = r["home_or_away"] == "HOME"
        d = r["gameDate"]
        date = f"{d[:4]}-{d[4:6]}-{d[6:8]}"
        if r["situation"] == "all":
            g = games.setdefault(gid, dict(competition=NHL, season=season, game_id=gid, date=date, stage="playoffs" if r["playoffGame"] == "1" else "regular",
                                           source=src, source_url=url_teams))
            g["home_team" if home else "away_team"] = _nc(r["playerTeam"])
        a = lambda k: _f(r.get(k))
        team_rows.append(dict(
            competition=NHL, season=season, game_id=gid, date=date, team=_nc(r["playerTeam"]), opponent=_nc(r["opposingTeam"]),
            home_away="home" if home else "away", situation=r["situation"], toi_sec=a("iceTime"), goals_for=a("goalsFor"),
            goals_against=a("goalsAgainst"), shots_for=a("shotsOnGoalFor"), shots_against=a("shotsOnGoalAgainst"),
            shot_attempts_for=a("shotAttemptsFor"), shot_attempts_against=a("shotAttemptsAgainst"),
            unblocked_attempts_for=a("unblockedShotAttemptsFor"), unblocked_attempts_against=a("unblockedShotAttemptsAgainst"),
            missed_shots_for=a("missedShotsFor"), blocked_by_opponent=a("blockedShotAttemptsFor"), shots_blocked=a("blockedShotAttemptsAgainst"),
            xg_for=a("xGoalsFor"), xg_against=a("xGoalsAgainst"), hd_shots_for=a("highDangerShotsFor"), hd_shots_against=a("highDangerShotsAgainst"),
            hd_xg_for=a("highDangerxGoalsFor"), hd_xg_against=a("highDangerxGoalsAgainst"), hd_goals_for=a("highDangerGoalsFor"),
            hd_goals_against=a("highDangerGoalsAgainst"), penalties=a("penaltiesFor"), penalties_drawn=a("penaltiesAgainst"),
            pim=a("penalityMinutesFor"), faceoffs_won=a("faceOffsWonFor"), faceoffs_lost=a("faceOffsWonAgainst"), hits=a("hitsFor"),
            hits_against=a("hitsAgainst"), takeaways=a("takeawaysFor"), giveaways=a("giveawaysFor"),
            saves=_f(float(r["shotsOnGoalAgainst"] or 0) - float(r["goalsAgainst"] or 0)), expected_goals_source="MoneyPuck xG", source=src))
    # shots: period scores, OT/SO, empty-net goals, trimmed shot table
    per = defaultdict(lambda: defaultdict(int))      # gid -> (period, side) -> goals
    en = defaultdict(int)                             # (gid, team) -> empty-net goals
    won = {}
    meta = {}
    for y in MP_YEARS:
        raw = f.body(f"{PT}/shots_{y}.zip")
        if not raw:
            continue
        season = _season_of(y)
        shots = []
        for s in _zip_csv(raw):
            gid = f"{s['season']}{int(s['game_id']):06d}"
            side = "home" if s["team"] == "HOME" else "away"
            period = int(s["period"])
            if s["event"] == "GOAL":
                per[gid][(period, side)] += 1
                if s.get("shotOnEmptyNet") == "1":
                    en[(gid, _nc(s["teamCode"]))] += 1
            if s.get("homeTeamWon") in ("0", "1"):
                won[gid] = s["homeTeamWon"]
            meta[gid] = (_nc(s["homeTeamCode"]), _nc(s["awayTeamCode"]))
            shots.append(dict(
                competition=NHL, season=season, game_id=gid, shot_id=s["shotID"], period=period, time_sec=s["time"], team=_nc(s["teamCode"]),
                is_home=1 if side == "home" else 0, event=s["event"], shooter_id=s["shooterPlayerId"], shooter=s["shooterName"],
                goalie_id=s["goalieIdForShot"], goalie=s["goalieNameForShot"], shot_type=s["shotType"], distance=_f(s["arenaAdjustedShotDistance"], 1),
                angle=_f(s["shotAngleAdjusted"], 1), x=s["arenaAdjustedXCord"], y=s["arenaAdjustedYCord"], xg=_f(s["xGoal"], 4),
                home_skaters=s["homeSkatersOnIce"], away_skaters=s["awaySkatersOnIce"], empty_net=s["shotOnEmptyNet"],
                rebound=s["shotRebound"], rush=s["shotRush"], home_goals_before=s["homeTeamGoals"], away_goals_before=s["awayTeamGoals"],
                playoff=s["isPlayoffGame"]))
        T.t[f"SHOTS_NHL_{season}"] = shots
    for gid, g in games.items():
        p = per.get(gid, {})
        for i in (1, 2, 3):
            g[f"p{i}_home"], g[f"p{i}_away"] = p.get((i, "home"), 0), p.get((i, "away"), 0)
        reg_h = sum(p.get((i, "home"), 0) for i in (1, 2, 3))
        reg_a = sum(p.get((i, "away"), 0) for i in (1, 2, 3))
        maxp = max([k[0] for k in p] + [3])
        reg_season = g["stage"] == "regular"
        ot_periods = [k for k in range(4, maxp + 1) if not (reg_season and k >= 5)]
        ot_h = sum(p.get((k, "home"), 0) for k in ot_periods)
        ot_a = sum(p.get((k, "away"), 0) for k in ot_periods)
        g.update(home_reg=reg_h, away_reg=reg_a, ot_home=ot_h if maxp > 3 or reg_h == reg_a else "", ot_away=ot_a if maxp > 3 or reg_h == reg_a else "")
        g["ot_periods"] = len(ot_periods) if ot_periods else (1 if reg_h == reg_a else 0)
        h, a = reg_h + ot_h, reg_a + ot_a
        if reg_h != reg_a:
            g["decided_in"] = "REG"
        elif h != a:
            g["decided_in"] = "OT"
        else:
            g["decided_in"] = "SO"
            hw = won.get(gid)
            g["so_home"], g["so_away"] = ("1", "0") if hw == "1" else ("0", "1") if hw == "0" else ("", "")
            g["note"] = "shootout winner from MoneyPuck homeTeamWon; SO goal counted as 1 in the final score"
            if hw in ("0", "1"):
                h, a = h + (hw == "1"), a + (hw == "0")
        g["home_score"], g["away_score"] = h, a
        g["periods_raw"] = ",".join(f"{p.get((i, 'home'), 0)}-{p.get((i, 'away'), 0)}" for i in range(1, maxp + 1))
        if gid not in per and gid not in meta:
            g["note"] = "no shot rows for this game; period scores unknown"
            for k in ("p1_home", "p1_away", "p2_home", "p2_away", "p3_home", "p3_away", "home_reg", "away_reg", "home_score", "away_score",
                      "decided_in", "periods_raw", "ot_home", "ot_away", "ot_periods"):
                g[k] = ""
    tg = {(r["game_id"], r["team"]): r["goals_for"] for r in team_rows if r["situation"] == "all"}
    for gid, g in games.items():      # the team game file is the check on the shot-derived totals
        th, ta = tg.get((gid, g.get("home_team"))), tg.get((gid, g.get("away_team")))
        if th == "" or th is None:
            continue
        if g["home_score"] == "":
            g["home_score"], g["away_score"] = th, ta
            continue
        so_h = 1 if g["decided_in"] == "SO" and g.get("so_home") == "1" else 0
        so_a = 1 if g["decided_in"] == "SO" and g.get("so_away") == "1" else 0
        if (th, ta) not in ((g["home_score"] - so_h, g["away_score"] - so_a), (g["home_score"], g["away_score"])):
            miss = (th + ta) - (g["home_score"] - so_h + g["away_score"] - so_a)
            g["note"] = (f"MoneyPuck team file has {th}-{ta} without shootout; shot rows give {g['periods_raw']} ({miss:+d} goal(s) "
                         "missing from the shot rows); final score from the team file, period split incomplete")
            g["home_score"], g["away_score"] = th + so_h, ta + so_a
    for r in team_rows:
        if r["situation"] == "all":
            r["empty_net_goals_for"] = en.get((r["game_id"], r["team"]), 0)
        if r["situation"] == "5on4":
            r["pp_goals"] = r["goals_for"]
        if r["situation"] == "4on5":
            r["sh_goals"] = r["goals_for"]
    T.t["GAMES"] += sorted(games.values(), key=lambda g: (g["date"], g["game_id"]))
    T.t["TEAM_GAME_STATS"] += team_rows
    # skaters / goalies game by game
    for y in MP_YEARS:
        season = _season_of(y)
        raw = f.body(f"{PT}/seasonPlayersSummary/skaters/{y}.zip")
        rows = []
        if raw:
            for r in _zip_csv(raw):
                if r["situation"] not in ("all", "5on5", "5on4", "4on5"):
                    continue
                if r["situation"] != "all" and not float(r["icetime"] or 0):
                    continue          # no time in that strength state: the row carries nothing
                a = lambda k: _f(r.get(k))
                d = r["gameDate"]
                rows.append(dict(
                    competition=NHL, season=season, game_id=r["gameId"], date=f"{d[:4]}-{d[4:6]}-{d[6:8]}", player_id=r["playerId"], player=r["name"],
                    team=_nc(r["playerTeam"]), opponent=_nc(r["opposingTeam"]), home_away=r["home_or_away"].lower(), position=r["position"],
                    situation=r["situation"], toi_sec=a("icetime"), shifts=a("shifts"), goals=a("I_F_goals"),
                    assists=_f(float(r["I_F_primaryAssists"] or 0) + float(r["I_F_secondaryAssists"] or 0)), primary_assists=a("I_F_primaryAssists"),
                    secondary_assists=a("I_F_secondaryAssists"), points=a("I_F_points"), shots_on_goal=a("I_F_shotsOnGoal"),
                    shot_attempts=a("I_F_shotAttempts"), missed_shots=a("I_F_missedShots"), shots_blocked_by_opp=a("I_F_blockedShotAttempts"),
                    ixg=a("I_F_xGoals"), hd_shots=a("I_F_highDangerShots"), pim=a("penalityMinutes"), penalties=a("penalties"),
                    penalties_drawn=a("penaltiesDrawn"), faceoffs_won=a("faceoffsWon"), faceoffs_lost=a("faceoffsLost"), hits=a("I_F_hits"),
                    takeaways=a("I_F_takeaways"), giveaways=a("I_F_giveaways"), shots_blocked=a("shotsBlockedByPlayer"),
                    onice_gf=a("OnIce_F_goals"), onice_ga=a("OnIce_A_goals"), onice_sf=a("OnIce_F_shotsOnGoal"), onice_sa=a("OnIce_A_shotsOnGoal"),
                    onice_cf=a("OnIce_F_shotAttempts"), onice_ca=a("OnIce_A_shotAttempts"), onice_xgf=a("OnIce_F_xGoals"),
                    onice_xga=a("OnIce_A_xGoals"), office_xgf=a("OffIce_F_xGoals"), office_xga=a("OffIce_A_xGoals"),
                    plus_minus=_f(float(r["OnIce_F_goals"] or 0) - float(r["OnIce_A_goals"] or 0)) if r["situation"] == "all" else "",
                    oz_starts=a("I_F_oZoneShiftStarts"), dz_starts=a("I_F_dZoneShiftStarts"), game_score=a("gameScore"), source=src))
        T.t[f"PLAYER_GAME_STATS_NHL_{season}"] = rows
        raw = f.body(f"{PT}/seasonPlayersSummary/goalies/{y}.zip")
        if raw:
            grows = []
            for r in _zip_csv(raw):
                if r["situation"] not in ("all", "5on5", "5on4", "4on5"):
                    continue
                if r["situation"] != "all" and not float(r["icetime"] or 0):
                    continue
                a = lambda k: _f(r.get(k))
                d = r["gameDate"]
                sa, ga = float(r["ongoal"] or 0), float(r["goals"] or 0)
                grows.append(dict(
                    competition=NHL, season=season, game_id=r["gameId"], date=f"{d[:4]}-{d[4:6]}-{d[6:8]}", player_id=r["playerId"], player=r["name"],
                    team=_nc(r["playerTeam"]), opponent=_nc(r["opposingTeam"]), home_away=r["home_or_away"].lower(), situation=r["situation"],
                    toi_sec=a("icetime"), shots_against=_f(sa), saves=_f(sa - ga), goals_against=_f(ga),
                    save_pct=round((sa - ga) / sa, 4) if sa else "", xga=a("xGoals"), gsax=_f(float(r["xGoals"] or 0) - ga),
                    hd_shots_against=a("highDangerShots"), hd_goals_against=a("highDangerGoals"), hd_xga=a("highDangerxGoals"),
                    unblocked_against=a("unblocked_shot_attempts"), rebounds=a("rebounds"), source=src))
            best = {}
            for g in grows:
                if g["situation"] == "all":
                    k = (g["game_id"], g["team"])
                    if k not in best or float(g["toi_sec"] or 0) > float(best[k]["toi_sec"] or 0):
                        best[k] = g
            for g in grows:
                if g["situation"] == "all":
                    g["played_most"] = 1 if best[(g["game_id"], g["team"])] is g else 0
            T.t["GOALIE_GAME_STATS"] += grows
        raw = f.body(f"{MP}/seasonSummary/{y}/regular/lines.csv")
        if raw:
            for r in _csv_rows(raw):
                if r["situation"] not in ("all", "5on5", "5on4", "4on5"):
                    continue
                a = lambda k: _f(r.get(k))
                T.add("LINES_SEASON", dict(competition=NHL, season=season, team=_nc(r["team"]), line_id=r["lineId"], line_name=r["name"],
                                           position=r["position"], situation=r["situation"], games=a("games_played"), toi_sec=a("icetime"),
                                           xgf=a("xGoalsFor"), xga=a("xGoalsAgainst"), gf=a("goalsFor"), ga=a("goalsAgainst"),
                                           cf=a("shotAttemptsFor"), ca=a("shotAttemptsAgainst"), sf=a("shotsOnGoalFor"),
                                           sa=a("shotsOnGoalAgainst"), source=src + " regular season"))
    raw = f.body(f"{MP}/playerBios/allPlayersLookup.csv")
    if raw:
        for r in _csv_rows(raw):
            w = r.get("weight") or ""
            T.add("PLAYERS", dict(competition=NHL, player_id=r["playerId"], player=r["name"], position=r["position"], shoots=r["shootsCatches"],
                                  height_cm=_ft_in_to_cm(r["height"]), weight_kg=round(float(w) * 0.45359) if w else "",
                                  birth_date=r["birthDate"], nationality=r["nationality"], source=src))


# ------------------------------------------------------------------ Liiga build
LIIGA_COMP = "Ice Hockey/Liiga"
LIIGA_POS = {"KH": "C", "VL": "LW", "OL": "RW", "VP": "D", "OP": "D", "MV": "G", "H": "F", "P": "D"}


def _liiga_name(p) -> str:
    return f"{p.get('firstName', '')} {p.get('lastName', '')}".strip()


def build_liiga(f: Fetcher, T: Tables) -> None:
    src = "liiga.fi (league site API)"
    for season_n in LIIGA_SEASONS:
        season = _season_of(season_n - 1)
        prow = []
        for tour in LIIGA_TOURNAMENTS:
            url = liiga_schedule_url(season_n, tour)
            raw = f.body(url)
            if not raw:
                continue
            for g in json.loads(raw):
                if not g.get("ended"):
                    continue
                gid = f"{season_n}-{g['id']}"
                H, A = g["homeTeam"], g["awayTeam"]
                periods = sorted(g.get("periods") or [], key=lambda p: p["index"])
                normal = [p for p in periods if p["category"] == "NORMAL"]
                ots = [p for p in periods if p["category"] == "OVERTIME"]
                so = [p for p in periods if p["category"] == "WINNING_SHOT_COMPETITION"]
                ft = g.get("finishedType", "")
                decided = {"ENDED_DURING_REGULAR_GAME_TIME": "REG", "ENDED_DURING_EXTENDED_GAME_TIME": "OT",
                           "ENDED_DURING_WINNING_SHOT_COMPETITION": "SO"}.get(ft, ft)
                row = dict(competition=LIIGA_COMP, season=season, game_id=gid, date=(g.get("gameStartDateTime") or g["start"])[:10],
                           start_time=(H.get("gameStartDateTime") or "")[11:16], stage="regular" if tour == "runkosarja" else "playoffs",
                           home_team=H["teamName"], away_team=A["teamName"], home_score=H["goals"], away_score=A["goals"], decided_in=decided,
                           home_reg=sum(p["homeTeamGoals"] for p in normal), away_reg=sum(p["awayTeamGoals"] for p in normal),
                           ot_periods=len([p for p in ots if decided in ("OT", "SO")]) if decided != "REG" else 0,
                           periods_raw=",".join(f"{p['homeTeamGoals']}-{p['awayTeamGoals']}" for p in periods if
                                                p["category"] == "NORMAL" or (p["category"] == "OVERTIME" and decided in ("OT", "SO"))
                                                or (p["category"] == "WINNING_SHOT_COMPETITION" and decided == "SO")),
                           attendance=g.get("spectators") or "", venue=(g.get("iceRink") or {}).get("name", ""), source=src, source_url=url)
                for i, p in enumerate(normal[:3], 1):
                    row[f"p{i}_home"], row[f"p{i}_away"] = p["homeTeamGoals"], p["awayTeamGoals"]
                if decided in ("OT", "SO"):
                    row["ot_home"], row["ot_away"] = sum(p["homeTeamGoals"] for p in ots), sum(p["awayTeamGoals"] for p in ots)
                if decided == "SO" and so:
                    row["so_home"], row["so_away"] = so[0]["homeTeamGoals"], so[0]["awayTeamGoals"]
                    row["note"] = "so_home/so_away = shootout decider as listed by the league (1-0); final score counts it as one goal"
                det_url = f"{LIIGA}/games/{season_n}/{g['id']}"
                det = f.body(det_url)
                players = {}
                if det:
                    dj = json.loads(det)
                    refs = (dj.get("game") or {}).get("referees") or []
                    row["referees"] = "; ".join(_liiga_name(r) for r in refs if r.get("roleAbbrv") == "PT")
                    row["linesmen"] = "; ".join(_liiga_name(r) for r in refs if r.get("roleAbbrv") == "LT")
                    for side, key in (("home", "homeTeamPlayers"), ("away", "awayTeamPlayers")):
                        team = H["teamName"] if side == "home" else A["teamName"]
                        for p in dj.get(key) or []:
                            pos = LIIGA_POS.get(p.get("roleCode", ""), p.get("role", ""))
                            players[p["id"]] = (team, side, pos, p)
                            T.add("GAME_LINEUPS", dict(competition=LIIGA_COMP, season=season, game_id=gid, team=team, player_id=p["id"],
                                                       player=_liiga_name(p), jersey=p.get("jersey", ""), position=pos, line=p.get("line", ""),
                                                       captain="C" if p.get("captain") else "A" if p.get("alternateCaptain") else "", source=src))
                            T.add("PLAYERS", dict(competition=LIIGA_COMP, player_id=p["id"], player=_liiga_name(p), position=pos,
                                                  shoots={"LEFT": "L", "RIGHT": "R"}.get(p.get("handedness") or "", ""), height_cm=p.get("height") or "",
                                                  weight_kg=p.get("weight") or "", birth_date=p.get("dateOfBirth") or "",
                                                  nationality=p.get("nationality") or "", birth_place=p.get("placeOfBirth") or "", source=src))
                        starters = {e.get("playerId") for e in ((dj.get("game") or {}).get(f"{side}Team") or {}).get("goalKeeperEvents", [])
                                    if e.get("beginTime") == 0 and not e.get("emptyNet")}
                        players[("starters", side)] = starters
                T.add("GAMES", row)
                st_url = f"{LIIGA}/games/stats/{season_n}/{g['id']}"
                st = f.body(st_url)
                if not st:
                    continue
                sj = json.loads(st)
                team_tot = {}
                for side in ("home", "away"):
                    team = H["teamName"] if side == "home" else A["teamName"]
                    per_rows = sj.get(f"{side}Team") or []
                    agg = Counter()
                    sbp = []
                    pl = defaultdict(Counter)
                    gl = defaultdict(Counter)
                    for pr in per_rows:
                        for k in ("goals", "shots", "powerPlayGoals", "shortHandedGoalsAgainst", "penaltyMinutes", "faceOffWins",
                                  "twoMinutePenalties", "fiveMinutePenalties", "tenMinutePenalties", "twentyMinutePenalties"):
                            agg[k] += pr.get(k) or 0
                        agg["pp_inst"] += len(pr.get("powerPlayInstances") or [])
                        agg["sh_inst"] += len(pr.get("shortHandedInstances") or [])
                        agg["distance"] += pr.get("totalDistanceTravelled") or 0
                        sbp.append(str(pr.get("shots") or 0))
                        for ps in pr.get("periodPlayerStats") or []:
                            c = pl[ps["playerId"]]
                            per = ps.get("period") or {}
                            for k, v in per.items():
                                if isinstance(v, bool):
                                    c[k] += int(v)
                                elif isinstance(v, (int, float)):
                                    c[k] += v if k != "period" else 0
                            for k in ("expectedGoalsPlayer", "expectedGoalsTeam", "expectedGoalsAgainst", "distance"):
                                c[k] += ps.get(k) or 0
                            c["jersey"] = ps.get("jerseyId") or c["jersey"]
                        for gs in pr.get("goaliePeriodStats") or []:
                            c = gl[gs["playerId"]]
                            per = gs.get("period") or {}
                            for k in ("timeofice", "saves", "goalsAllowed", "shotsOnGoal"):
                                c[k] += per.get(k) or 0
                            if (pr.get("period") or per.get("period")) == 1:
                                c["p1_toi"] += per.get("timeofice") or 0
                            c["xga"] += gs.get("expectedGoalsAgainst") or 0
                            c["xga_sog"] += gs.get("expectedGoalsAgainstShotOnGoal") or 0
                    team_tot[side] = (team, agg, sbp, pl, gl)
                for side, other in (("home", "away"), ("away", "home")):
                    team, agg, sbp, pl, gl = team_tot[side]
                    oteam, oagg, _, opl, _ = team_tot[other]
                    xg = (H if side == "home" else A).get("expectedGoals")
                    oxg = (A if side == "home" else H).get("expectedGoals")
                    gf, ga = (row["home_score"], row["away_score"]) if side == "home" else (row["away_score"], row["home_score"])
                    if decided == "SO":
                        so_w = 1 if (gf > ga) else 0
                        gf, ga = gf - so_w, ga - (1 - so_w)
                    T.add("TEAM_GAME_STATS", dict(
                        competition=LIIGA_COMP, season=season, game_id=gid, date=row["date"], team=team, opponent=oteam, home_away=side,
                        situation="all", goals_for=gf, goals_against=ga, shots_for=agg["shots"], shots_against=oagg["shots"],
                        shots_by_period=":".join(sbp), xg_for=_f(xg), xg_against=_f(oxg), pp_goals=agg["powerPlayGoals"],
                        pp_opportunities=agg["pp_inst"], pp_pct=round(agg["powerPlayGoals"] / agg["pp_inst"], 4) if agg["pp_inst"] else "",
                        sh_goals=sum(c["shortHandedGoals"] for c in pl.values()), penalties=agg["twoMinutePenalties"] + agg["fiveMinutePenalties"] +
                        agg["tenMinutePenalties"] + agg["twentyMinutePenalties"], penalties_drawn=oagg["twoMinutePenalties"] + oagg["fiveMinutePenalties"]
                        + oagg["tenMinutePenalties"] + oagg["twentyMinutePenalties"], pim=agg["penaltyMinutes"], faceoffs_won=agg["faceOffWins"] if agg["faceOffWins"] or oagg["faceOffWins"] else "",
                        faceoffs_lost=oagg["faceOffWins"] if agg["faceOffWins"] or oagg["faceOffWins"] else "", shots_blocked=sum(c["blockedShots"] for c in pl.values()),
                        empty_net_goals_for=sum(c["goalsToEmptyGoal"] for c in pl.values()), saves=oagg["shots"] - ga if oagg["shots"] else "",
                        save_pct=round((oagg["shots"] - ga) / oagg["shots"], 4) if oagg["shots"] else "", expected_goals_source="Liiga xG",
                        source=src))
                    for pid, c in pl.items():
                        info = players.get(pid, (team, side, "", {}))
                        p = info[3]
                        prow.append(dict(
                            competition=LIIGA_COMP, season=season, game_id=gid, date=row["date"], player_id=pid, player=_liiga_name(p), team=team,
                            opponent=oteam, home_away=side, position=info[2], jersey=c["jersey"] or p.get("jersey", ""), line=p.get("line", ""),
                            situation="all", toi_sec=c["timeofice"], goals=c["goals"], assists=c["assists"], points=c["points"],
                            plus_minus=c["plusminus"], shots_on_goal=c["shots"], ixg=_f(c["expectedGoalsPlayer"]), pim=c["penaltyminutes"],
                            faceoffs_won=c["faceoffsWon"], faceoffs_lost=c["faceoffsTotal"] - c["faceoffsWon"], shots_blocked=c["blockedShots"],
                            pp_goals=c["powerplayGoals"], sh_goals=c["shortHandedGoals"], en_goals=c["goalsToEmptyGoal"], gw_goal=c["winningGoal"],
                            onice_gf=c["fsTeamGoals"], onice_ga=c["fsTeamGoalsAgainst"], onice_sf=c["fsTeamShots"], onice_sa=c["fsTeamShotsAgainst"],
                            onice_cf=c["corsiFor"], onice_ca=c["corsiAgainst"], onice_xgf=_f(c["expectedGoalsTeam"]),
                            onice_xga=_f(c["expectedGoalsAgainst"]), oz_starts=c["fsZoneStartsOz"], dz_starts=c["fsZoneStartsDz"],
                            distance_m=_f(c["distance"], 1), source=src))
                    starters = players.get(("starters", side), set())
                    played = [pid for pid, c in gl.items() if c["timeofice"]]
                    if played and not sum(gl[pid]["shotsOnGoal"] for pid in played) and oagg["shots"] and len(played) == 1:
                        en_against = sum(c["goalsToEmptyGoal"] for c in opl.values())    # older seasons: goalie lines are blank
                        c = gl[played[0]]
                        c["shotsOnGoal"], c["goalsAllowed"] = oagg["shots"] - en_against, ga - en_against
                        c["saves"] = c["shotsOnGoal"] - c["goalsAllowed"]
                        c["derived"] = 1
                    elif played and not sum(gl[pid]["shotsOnGoal"] for pid in played):
                        for pid in played:
                            gl[pid]["unknown"] = 1
                    best = max(gl.items(), key=lambda kv: kv[1]["timeofice"])[0] if gl else None
                    for pid, c in gl.items():
                        if not c["timeofice"]:
                            continue
                        p = players.get(pid, (team, side, "G", {}))[3]
                        T.add("GOALIE_GAME_STATS", dict(
                            competition=LIIGA_COMP, season=season, game_id=gid, date=row["date"], player_id=pid, player=_liiga_name(p), team=team,
                            opponent=oteam, home_away=side, situation="all", started=(1 if pid in starters else 0) if starters else (
                                1 if c["p1_toi"] and c["p1_toi"] == max(x["p1_toi"] for x in gl.values()) else 0),
                            played_most=1 if pid == best else 0, toi_sec=c["timeofice"],
                            shots_against="" if c["unknown"] else c["shotsOnGoal"], saves="" if c["unknown"] else c["saves"],
                            goals_against="" if c["unknown"] else c["goalsAllowed"],
                            save_pct=round(c["saves"] / c["shotsOnGoal"], 4) if c["shotsOnGoal"] else "",
                            xga=_f(c["xga"]) if c["xga"] else "", gsax=_f(c["xga"] - c["goalsAllowed"]) if c["xga"] and not c["unknown"] else "",
                            source=src + ("; shots/saves derived from team totals (single goalie)" if c["derived"] else "")))
        T.t[f"PLAYER_GAME_STATS_Liiga_{season}"] = prow


# ------------------------------------------------------------------ Sweden build (stats.swehockey.se)
def _clean(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", _html.unescape(s)).strip()


def _pnum(s: str):
    s = (s or "").strip().replace("%", "").replace(",", ".")
    try:
        v = float(s)
        return int(v) if v == int(v) else v
    except ValueError:
        return ""


def _mmss(s: str):
    m = re.match(r"(\d+):(\d+)", s or "")
    return int(m.group(1)) * 60 + int(m.group(2)) if m else ""


def _swe_person(s: str):
    """'21. Puistola, Patrik' -> (21, 'Patrik Puistola')"""
    m = re.match(r"\s*(\d+)\.\s*([^,]+),\s*(.+?)\s*$", s)
    if not m:
        return "", s.strip()
    return int(m.group(1)), f"{m.group(3).strip()} {m.group(2).strip()}"


def parse_swe_events(html: str) -> dict:
    out = {}
    html = html.replace("\xa0", " ").replace("&nbsp;", " ")
    html = html.replace(" ", " ").replace("&nbsp;", " ")
    m = re.search(r"<h2>([^<]+?) - ([^<]+?)</h2>", html)
    if not m:
        return out
    out["home_team"], out["away_team"] = _clean(m.group(1)), _clean(m.group(2))
    h3 = [_clean(x) for x in re.findall(r"<h3[^>]*>(.*?)</h3>", html, re.S)]
    if len(h3) >= 3:
        dt = h3[0].split()
        out["date"], out["start_time"] = dt[0], dt[1] if len(dt) > 1 else ""
        out["league"], out["venue"] = h3[1], h3[2]
    info = re.search(r'class="tdInfoArea".*?</td>', html, re.S)
    if info:
        it = _clean(info.group(0))
        sm = re.search(r"(\d+) - (\d+)", it)
        if sm:
            out["home_score"], out["away_score"] = int(sm.group(1)), int(sm.group(2))
        pm = re.search(r"\(([\d\-, ]+)\)", it)
        out["periods"] = [tuple(int(x) for x in p.strip().split("-")) for p in pm.group(1).split(",")] if pm else []
        am = re.search(r"Spectators:\s*(\d+)", it)
        out["attendance"] = int(am.group(1)) if am else ""
        out["status"] = "final" if "Final" in it else it[:40]
    stats = re.findall(r"<td class=\"tdOdd ?\">\s*(Shots|Saves|PIM|PP)\s*</td><td class=\"tdOdd ?\"><strong>([^<]*)</strong></td>"
                       r"<td class=\"tdOdd\s+leftPad\">\s*\(([^)]*)\)", html)
    seen = Counter()
    for k, v, par in stats:
        side = "home" if seen[k] == 0 else "away"
        seen[k] += 1
        out[f"{side}_{k}"] = (_pnum(v), par.strip())
    abbr = re.search(r"<title>\s*([^<]+?) - ([^<(]+?)\s*\(", html)
    out["abbr"] = (abbr.group(1).strip(), abbr.group(2).strip()) if abbr else ("", "")
    # goalkeeper summary
    out["gk"] = []
    for team, who, pct, sv, sa in re.findall(r'<td class="tdOdd">([^<]{2,6})</td><td class="tdOdd">([^<]+)</td><td class="tdOdd"><strong>([^<]*)</strong>\s*\((\d+)/(\d+)\)', html):
        out["gk"].append((team.strip(), _swe_person(_clean(who)), int(sv), int(sa)))
    # events
    ev = []
    period = 0
    for row in re.split(r"<tr>|<tr ", html):
        hm = re.search(r"<h3>([^<]*period|Overtime[^<]*|Game Winning Shots|GWS|Penalty shots[^<]*)</h3>", row, re.I)
        if hm:
            label = hm.group(1).lower()
            period = int(label[0]) if label[0].isdigit() else (4 if "overtime" in label else 5)
            continue
        cells = re.findall(r'<td class="tdOdd"[^>]*>(.*?)(?=<td class="tdOdd"|</tr>|$)', row, re.S)
        if len(cells) < 3:
            continue
        t, kind, team = _clean(cells[0]), _clean(cells[1]), _clean(cells[2])
        if not re.fullmatch(r"\d+:\d+", t):
            continue
        rest = cells[3] if len(cells) > 3 else ""
        e = dict(period=period, time=t, kind=kind, team=team)
        gm = re.fullmatch(r"(\d+)-(\d+)\s*\(([^)]*)\)", kind)
        if gm:
            e["type"] = "goal"
            e["score"] = (int(gm.group(1)), int(gm.group(2)))
            e["strength"] = gm.group(3)
            scorer_html = re.split(r"<span", rest, maxsplit=1)[0]
            e["scorer"] = _swe_person(_clean(scorer_html))
            e["assists"] = [_swe_person(_clean(a)) for a in re.findall(r'<div style="padding-left[^>]*>(.*?)</div>', rest, re.S)]
            pos = re.search(r"Pos\. Part\.:(.*?)(?:<br|Neg|$)", rest, re.S)
            neg = re.search(r"Neg\. Part\.:(.*?)(?:</td|$)", rest, re.S)
            e["pos"] = [int(x) for x in re.findall(r"\d+", _clean(pos.group(1)))] if pos else []
            e["neg"] = [int(x) for x in re.findall(r"\d+", _clean(neg.group(1)))] if neg else []
        elif re.match(r"\d+ min", kind):
            e["type"] = "penalty"
            e["minutes"] = int(kind.split()[0])
            e["who"] = _swe_person(_clean(re.split(r"<td", rest, maxsplit=1)[0]))
        elif kind in ("GK In", "GK Out"):
            e["type"] = kind
            e["who"] = _swe_person(_clean(rest))
        else:
            e["type"] = kind
            e["who"] = _swe_person(_clean(rest)) if rest else ("", "")
        ev.append(e)
    out["events"] = ev
    return out


def parse_swe_lineups(html: str) -> dict:
    out = {"teams": []}
    html = html.replace("\xa0", " ").replace("&nbsp;", " ")
    html = html.replace(" ", " ").replace("&nbsp;", " ")
    rm = re.search(r"<strong>Referee\(s\)</strong></td><td[^>]*>([^<]*)</td>", html)
    lm = re.search(r"<strong>Linesmen</strong></td><td[^>]*>([^<]*)</td>", html)
    out["referees"] = _clean(rm.group(1)) if rm else ""
    out["linesmen"] = _clean(lm.group(1)) if lm else ""
    blocks = re.split(r'<th class="tdSubTitle" colspan="\d+"><h3>', html)[1:]
    for b in blocks:
        name = re.match(r"([^<]+?)\s*(?:\([^)]*\))?\s*</h3>", b)
        if not name:
            continue
        team = dict(team=_clean(name.group(1)), head=[], assistant=[], players=[])
        for role, who in re.findall(r"<strong>(Head Coach|Assistant Coach):\s*</strong>\s*([^<]+)", b):
            for person in [w for w in re.split(r";", who) if w.strip()]:
                last, _, first = person.partition(",")
                team["head" if role == "Head Coach" else "assistant"].append(f"{first.strip()} {last.strip()}".strip())
        sections = re.split(r"<strong>(Goalies|\d(?:st|nd|rd|th) Line|Extra Players)</strong>", b)
        for i in range(1, len(sections) - 1, 2):
            label, body = sections[i], sections[i + 1]
            line = int(label[0]) if label[0].isdigit() else ("G" if label == "Goalies" else "X")
            for rowhtml in re.split(r"<tr>", body):
                slots = re.findall(r'<td colspan="(\d)" class="tdOdd"[^>]*style="text-align: (right|center|left);?[^"]*"\s*(/>|>(.*?)</td>)', rowhtml, re.S)
                players = re.findall(r'<div class="lineUpPlayer( red)?">([^<]*)</div>', rowhtml)
                if not players:
                    continue
                if line == "G":
                    for red, txt in players:
                        j, n = _swe_person(_clean(txt))
                        team["players"].append(dict(jersey=j, player=n, position="G", line="G", started=1 if red else 0))
                elif line == "X":
                    for red, txt in players:
                        pm = re.match(r"(.*?)\s*\((\w+)\)\s*$", _clean(txt))
                        j, n = _swe_person(pm.group(1) if pm else _clean(txt))
                        team["players"].append(dict(jersey=j, player=n, position=pm.group(2) if pm else "", line="extra", started=0))
                else:
                    two = [s for s in slots if s[0] == "2"]
                    fwd_row = len(two) == 3
                    for slot, (colspan, align, _, inner) in enumerate(two):
                        pm = re.search(r'<div class="lineUpPlayer( red)?">([^<]*)</div>', inner or "")
                        if not pm:
                            continue
                        j, n = _swe_person(_clean(pm.group(2)))
                        pos = ("C" if slot == 1 else "W") if fwd_row else "D"   # three slots = wing, centre, wing; two = defence pair
                        team["players"].append(dict(jersey=j, player=n, position=pos, line=line, started=1 if pm.group(1) else 0))
        out["teams"].append(team)
    return out


SWE_COMP = {"SHL": "Ice Hockey/SHL", "HockeyAllsvenskan": "Ice Hockey/HockeyAllsvenskan"}


def build_sweden(f: Fetcher, T: Tables) -> None:
    src = "stats.swehockey.se (Swedish Ice Hockey Association)"
    for league, root in SWE_ROOTS.items():
        comp = SWE_COMP[league]
        rootraw = f.body(f"{SWE}/ScheduleAndResults/Schedule/{root}")
        if not rootraw:
            continue
        seasons = [(lab, i) for lab, i in _swe_options(rootraw.decode("utf-8", "replace"))[0] if re.fullmatch(r"20\d\d-\d\d", lab) and lab >= "2020-21"]
        coach_games = defaultdict(list)
        for label, sid in seasons:
            html = f.body(f"{SWE}/ScheduleAndResults/Schedule/{sid}")
            if not html:
                continue
            opts = _swe_options(html.decode("utf-8", "replace"))
            listed = opts[1] if len(opts) > 1 else []
            events = listed if any(i == sid for _, i in listed) else [(league, sid)] + listed
            prow, roster = [], defaultdict(Counter)
            for ev_label, ev in events:
                page = f.body(f"{SWE}/ScheduleAndResults/Schedule/{ev}")
                if not page:
                    continue
                lab = ev_label.strip()
                stage = "regular" if lab.lower() == league.lower() else ("playoffs" if re.search(r"slutspel|playoff|final", lab, re.I) else
                                                                        re.sub(r"\s+", "_", lab.lower()))
                for gid in swe_game_ids(page.decode("utf-8", "replace")):
                    e_url, l_url = f"{SWE}/Game/Events/{gid}", f"{SWE}/Game/LineUps/{gid}"
                    eraw = f.body(e_url)
                    if not eraw:
                        continue
                    E = parse_swe_events(eraw.decode("utf-8", "replace"))
                    if "home_score" not in E:
                        continue
                    L = parse_swe_lineups(f.body(l_url).decode("utf-8", "replace")) if f.has(l_url) else {"teams": []}
                    per = E.get("periods", [])
                    h, a = E["home_score"], E["away_score"]
                    reg = per[:3]
                    reg_h, reg_a = sum(p[0] for p in reg), sum(p[1] for p in reg)
                    extra = per[3:]
                    if reg_h != reg_a or not extra:
                        decided = "REG" if reg_h != reg_a else ""
                    elif reg_h + sum(p[0] for p in extra) == h and reg_a + sum(p[1] for p in extra) == a and \
                            not any(e.get("strength") in ("GWS", "PS") and e.get("period", 0) >= 5 for e in E["events"]):
                        decided = "OT"
                    else:
                        decided = "SO"
                    if decided == "OT" and len(extra) >= 1 and stage == "regular" and extra[-1] in ((1, 0), (0, 1)) and len(extra) == 2:
                        decided = "SO"     # regular season: one OT period then the shootout decider
                    gidc = f"swe-{gid}"
                    row = dict(competition=comp, season=label, game_id=gidc, date=E.get("date", ""), start_time=E.get("start_time", ""),
                               stage=stage, home_team=E["home_team"], away_team=E["away_team"], home_score=h, away_score=a, decided_in=decided,
                               home_reg=reg_h, away_reg=reg_a, periods_raw=",".join(f"{x}-{y}" for x, y in per), attendance=E.get("attendance", ""),
                               venue=E.get("venue", ""), referees=L.get("referees", ""), linesmen=L.get("linesmen", ""), source=src, source_url=e_url)
                    for i, p in enumerate(reg, 1):
                        row[f"p{i}_home"], row[f"p{i}_away"] = p
                    if decided in ("OT", "SO"):
                        ots = extra[:-1] if decided == "SO" else extra
                        row["ot_home"], row["ot_away"] = sum(p[0] for p in ots), sum(p[1] for p in ots)
                        row["ot_periods"] = len(ots)
                        if decided == "SO":
                            row["so_home"], row["so_away"] = extra[-1]
                    T.add("GAMES", row)
                    ab_h, ab_a = E["abbr"]
                    side_of = {ab_h: "home", ab_a: "away"}
                    teams = {"home": E["home_team"], "away": E["away_team"]}
                    # lineups, coaches, jerseys
                    jersey_map = {"home": {}, "away": {}}
                    for tm in L.get("teams", []):
                        side = "home" if tm["team"] == E["home_team"] else "away" if tm["team"] == E["away_team"] else None
                        if not side:
                            continue
                        for role, names in (("head", tm["head"]), ("assistant", tm["assistant"])):
                            for n in names:
                                coach_games[(label, teams[side], role, n)].append(row["date"])
                        for p in tm["players"]:
                            jersey_map[side][p["jersey"]] = p
                            T.add("GAME_LINEUPS", dict(competition=comp, season=label, game_id=gidc, team=teams[side], player=p["player"],
                                                       jersey=p["jersey"], position=p["position"], line=p["line"], source=src))
                    # per-player and team counts from the events
                    pc = {"home": defaultdict(Counter), "away": defaultdict(Counter)}
                    tc = {"home": Counter(), "away": Counter()}
                    starters = {"home": set(), "away": set()}
                    for e in E["events"]:
                        side = side_of.get(e["team"])
                        if not side:
                            continue
                        other = "away" if side == "home" else "home"
                        if e["type"] == "goal" and e.get("period", 0) < 5 and e.get("strength") not in ("GWS",):
                            j = e["scorer"][0]
                            pc[side][j]["goals"] += 1
                            st = e.get("strength", "")
                            if st.startswith("PP"):
                                pc[side][j]["pp_goals"] += 1
                                tc[side]["pp_goals"] += 1
                            if st.startswith("SH"):
                                pc[side][j]["sh_goals"] += 1
                                tc[side]["sh_goals"] += 1
                            if "EN" in st:
                                pc[side][j]["en_goals"] += 1
                                tc[side]["en_goals"] += 1
                            for k, (aj, _) in enumerate(e["assists"]):
                                pc[side][aj]["assists"] += 1
                                pc[side][aj]["primary_assists" if k == 0 else "secondary_assists"] += 1
                            for jj in e["pos"]:
                                pc[side][jj]["plus"] += 1
                            for jj in e["neg"]:
                                pc[other][jj]["minus"] += 1
                        elif e["type"] == "penalty":
                            j = e["who"][0]
                            if j != "":
                                pc[side][j]["pim"] += e["minutes"]
                                pc[side][j]["penalties"] += 1
                            tc[side]["penalties"] += 1
                            if e["minutes"] == 2:
                                tc[side]["minors"] += 1
                        elif e["type"] == "GK In" and e["time"] == "00:00" and e.get("period") == 1:
                            starters[side].add(e["who"][0])
                    for side in ("home", "away"):
                        other = "away" if side == "home" else "home"
                        sh, sv, pim, pp = (E.get(f"{side}_{k}") for k in ("Shots", "Saves", "PIM", "PP"))
                        osh = E.get(f"{other}_Shots")
                        gf, ga = (h, a) if side == "home" else (a, h)
                        if decided == "SO":
                            w = 1 if gf > ga else 0
                            gf, ga = gf - w, ga - (1 - w)
                        T.add("TEAM_GAME_STATS", dict(
                            competition=comp, season=label, game_id=gidc, date=row["date"], team=teams[side], opponent=teams[other], home_away=side,
                            situation="all", goals_for=gf, goals_against=ga, shots_for=sh[0] if sh else "", shots_against=osh[0] if osh else "",
                            shots_by_period=sh[1] if sh else "", pp_goals=tc[side]["pp_goals"], pp_pct=round(pp[0] / 100, 4) if pp and pp[0] != "" else "",
                            pp_opportunities=round(tc[side]["pp_goals"] / (pp[0] / 100)) if pp and pp[0] not in ("", 0) else "",
                            pp_time=_mmss(pp[1]) if pp else "", sh_goals=tc[side]["sh_goals"], penalties=tc[side]["penalties"],
                            penalties_drawn=tc[other]["penalties"], pim=pim[0] if pim else "", empty_net_goals_for=tc[side]["en_goals"],
                            saves=sv[0] if sv else "", save_pct=round(sv[0] / osh[0], 4) if sv and osh and osh[0] else "", source=src))
                        jm = jersey_map[side]
                        for j, p in jm.items():
                            c = pc[side].get(j, Counter())
                            roster[(teams[side], p["player"])][(j, p["position"])] += 1
                            if p["position"] == "G":
                                continue
                            prow.append(dict(
                                competition=comp, season=label, game_id=gidc, date=row["date"], player=p["player"], team=teams[side],
                                opponent=teams[other], home_away=side, position=p["position"], jersey=j, line=p["line"], situation="all",
                                goals=c["goals"], assists=c["assists"], primary_assists=c["primary_assists"], secondary_assists=c["secondary_assists"],
                                points=c["goals"] + c["assists"], plus_minus=c["plus"] - c["minus"], pim=c["pim"], penalties=c["penalties"],
                                pp_goals=c["pp_goals"], sh_goals=c["sh_goals"], en_goals=c["en_goals"], source=src + " (counted from game events)"))
                    gk_by_team = defaultdict(list)
                    for ab, (j, n), sv_, sa_ in E.get("gk", []):
                        gk_by_team[side_of.get(ab)].append((j, n, sv_, sa_))
                    for side, lst in gk_by_team.items():
                        if side is None:
                            continue
                        other = "away" if side == "home" else "home"
                        red = {p["jersey"] for p in jersey_map[side].values() if p["position"] == "G" and p.get("started")}
                        best = max(lst, key=lambda x: x[3])[0] if lst else None
                        for j, n, sv_, sa_ in lst:
                            st = starters[side] or red
                            T.add("GOALIE_GAME_STATS", dict(
                                competition=comp, season=label, game_id=gidc, date=row["date"], player=n, team=teams[side], opponent=teams[other],
                                home_away=side, situation="all", started=(1 if j in st else 0) if st else "", played_most=1 if j == best else 0,
                                shots_against=sa_, saves=sv_, goals_against=sa_ - sv_, save_pct=round(sv_ / sa_, 4) if sa_ else "", source=src))
            T.t[f"PLAYER_GAME_STATS_{league}_{label}"] = prow
            for (team, player), js in roster.items():
                pos = Counter()
                for (j, ps), n in js.items():
                    pos[ps] += n
                T.add("ROSTERS", dict(competition=comp, season=label, team=team, player=player, position=pos.most_common(1)[0][0],
                                      jersey=js.most_common(1)[0][0][0], games=sum(js.values()), source=src + " (game line-ups)"))
        for (label, team, role, name), dates in coach_games.items():
            T.add("COACHES", dict(competition=comp, season=label, team=team, role="head_coach" if role == "head" else "assistant_coach",
                                  name=name, games=len(dates), first_game=min(dates), last_game=max(dates), source=src + " (game line-ups)",
                                  source_url=f"{SWE}/Game/LineUps/<game>"))


# ------------------------------------------------------------------ Hockey Archives build (results with period scores)
# page stem -> list of (competition, start heading, end headings). Headings are whole lines on the page.
HA_SECTIONS = {
    "Russie": [("Ice Hockey/KHL", ("KHL",), ("VHL", "VHL-B", "MHL", "Matches et tournois amicaux"))],
    "Tcheque": [("Ice Hockey/Czech Extraliga", ("Extraliga",), ("I. liga", "1. liga", "Chance Liga"))],
    "Suisse": [("Ice Hockey/National League", ('"National League" (Ligue A)', "National League", "National League (Ligue A)"),
                ('"Swiss League" (Ligue B)', "Swiss League", "Swiss League (Ligue B)", "MyHockey League", "Matches amicaux"))],
    "Allemagne": [("Ice Hockey/DEL", ("DEL",), ("DEL2", "Oberliga", "Les matches amicaux", "Matches amicaux"))],
    "Autriche": [("Ice Hockey/ICE Hockey League", ("ICE-HL", "ICE Hockey League", "EBEL", "EBEL (Bundesliga)", "ICEHL", "win2day ICE Hockey League"),
                  ("Alps Hockey League", "AlpsHL", "Matches amicaux"))],
    "Norvege": [("Ice Hockey/Norway Eliteserien", ("Eliteserien", "EliteHockey Ligaen", "Fjordkraft-ligaen", "EliteHockey Ligaen (EHL)"),
                 ("Division 1", "1. divisjon", "Matches amicaux", "Classement (6 matches)", "Qualification", "Qualifications"))],
    "Slovaquie": [("Ice Hockey/Slovak Extraliga", ("Extraliga", "Tipos Extraliga", "Tipsport Liga", "Niké Extraliga"),
                   ("1. liga", "I. liga", "Matches amicaux"))],
    "Danemark": [("Ice Hockey/Denmark Metal Ligaen", ("Metal Ligaen", "Superisligaen", "Metal ligaen"), ("1. division", "Division 1", "Matches amicaux"))],
    "mondial": [("Ice Hockey/IIHF World Championship", None, ("Bilan des championnats du monde", "Bilan et analyse des championnats du monde", "Division I", "Division IA", "Division I A", "Division I - Groupe A",
                                                             "Championnat du monde division I"))],
    "CHL": [("Ice Hockey/Champions Hockey League", None, ())],
}
FR_MONTHS = {"janvier": 1, "février": 2, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7, "août": 8, "aout": 8,
             "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12, "decembre": 12}
HA_GAME = re.compile(r"^(?:(?P<dd>\d{2})/(?P<mm>\d{2})/(?P<yy>\d{4}) )?(?P<home>.+?) - (?P<away>.+?) (?P<h>\d+)-(?P<a>\d+)(?P<star>\*)?(?P<ext> a\.p\.| t\.a\.b\.| a\.p| t\.a\.b| ap| tab)?"
                     r"\s*\((?P<per>[0-9,\-/ ]+)\)\s*(?:\[(?P<when>[^\]]*)\])?")
HA_FORFEIT = re.compile(r"^(?:\d{2}/\d{2}/\d{4} )?(?P<home>.+?) - (?P<away>.+?) (?P<h>\d+)-(?P<a>\d+) par forfait")
HA_DATE = re.compile(r"(\d{1,2})(?:er| er)? (" + "|".join(FR_MONTHS) + r")(?: (\d{4}))?", re.I)
HA_STAGE = re.compile(r"play-?offs?|huiti[èe]mes|quarts? de finale|demi-finales?|finale|pré-?play|barrage|relégation|promotion|qualification|"
                      r"play-?in|play-?out|tour de classement|match pour la|groupe|poule|tour préliminaire|placement", re.I)


def _ha_lines(raw: bytes) -> list[str]:
    t = raw.decode("utf-8", "replace")
    t = re.sub(r"(?i)<br\s*/?>|</p>|<p[^>]*>|</tr>|</h\d>|<h\d[^>]*>|</li>|</td>", "\n", t)
    t = _html.unescape(re.sub(r"<[^>]+>", "", t))
    return [re.sub(r"[ \t\xa0]+", " ", l).strip() for l in t.split("\n") if l.strip()]


def parse_hockeyarchives(lines: list[str], season_start: int, comp: str, starts, ends) -> list[dict]:
    """Game lines in one competition section of a Hockey Archives season page. starts=None: whole page until an end heading."""
    out = []
    seen = set()
    inside = starts is None
    stage = "regular"
    date = ""
    several = re.compile(r"\b\d{1,2}(?:er)?\s*(?:,|et\b|&|/|\u00e0)\s*(?:le\s+)?\d{1,2}", re.I)   # "22 et 24 septembre"

    def mkdate(day, month, year):
        m = FR_MONTHS[month.lower()]
        y = int(year) if year else (season_start if m >= 7 else season_start + 1)
        return f"{y:04d}-{m:02d}-{int(day):02d}"

    for ln in lines:
        if not inside:
            if starts and ln in starts:
                inside = True
            continue
        if ends and (ln in ends or any(ln.startswith(e + " (") or (ln.startswith(e + " ") and len(ln) < len(e) + 30 and ":" not in ln)
                                       for e in ends if len(e) > 6)):
            break
        g = HA_GAME.match(ln)
        if g:
            per = g.group("per").replace(" ", "")
            when = g.group("when")
            d = f"{g.group('yy')}-{g.group('mm')}-{g.group('dd')}" if g.group("yy") else date
            if when:
                dm = HA_DATE.search(when)
                if dm:
                    d = mkdate(dm.group(1), dm.group(2), dm.group(3))
            key = (g.group("home").strip(), g.group("away").strip(), g.group("h"), g.group("a"), per, d)
            if d and per and key in seen:      # the same result printed again, e.g. in a recap of the head-to-heads
                continue
            seen.add(key)
            out.append(dict(home=g.group("home").strip(), away=g.group("away").strip(), h=int(g.group("h")), a=int(g.group("a")),
                            ext=(g.group("ext") or "").strip(), per=per, date=d, stage=stage, star=bool(g.group("star"))))
            continue
        fm = HA_FORFEIT.match(ln)
        if fm:
            out.append(dict(home=fm.group("home").strip(), away=fm.group("away").strip(), h=int(fm.group("h")), a=int(fm.group("a")),
                            ext="forfeit", per="", date=date, stage=stage, star=False))
            continue
        if len(ln) < 80 and HA_STAGE.match(ln) and not re.search(r" - .+\d+-\d+", ln) and not ln.endswith("."):
            stage = re.sub(r"\s+", "_", ln.split("(")[0].strip().lower())
            dm = HA_DATE.search(ln)
            if several.search(ln):
                date = ""
            elif dm:
                date = mkdate(dm.group(1), dm.group(2), dm.group(3))
            continue
        dm = HA_DATE.search(ln)
        if dm and len(ln) < 70 and not re.search(r" - .+\d+-\d+", ln):
            date = "" if several.search(ln) else mkdate(dm.group(1), dm.group(2), dm.group(3))
            if "journée" in ln or "tour" in ln.lower():
                pass
            continue
        if len(ln) < 45 and HA_STAGE.search(ln) and not re.search(r"\d+-\d+", ln) and ":" not in ln and not ln.endswith("."):
            stage = re.sub(r"\s+", "_", ln.lower())
            if stage.startswith(("classement", "meilleur")):
                stage = "regular"
    return out


def build_hockeyarchives(f: Fetcher, T: Tables, skip=()) -> None:
    for stem, sections in HA_SECTIONS.items():
        for y in HA_YEARS:
            url = f"{HA}/{stem}{y}.htm"
            raw = f.body(url)
            if not raw:
                continue
            lines = _ha_lines(raw)
            season = _season_of(y - 1) if stem != "mondial" else str(y)
            for comp, starts, ends in sections:
                if comp in skip:
                    continue
                n = 0
                for g in parse_hockeyarchives(lines, y - 1, comp, starts, ends):
                    n += 1
                    parts = [p for p in g["per"].split(",") if p]
                    regs = []
                    for p in parts[:3]:
                        m = re.fullmatch(r"(\d+)-(\d+)", p)
                        regs.append((int(m.group(1)), int(m.group(2))) if m else None)
                    row = dict(competition=comp, season=season, game_id=f"ha-{stem}{y}-{n:04d}", date=g["date"], stage=g["stage"],
                               home_team=g["home"], away_team=g["away"], home_score=g["h"], away_score=g["a"], periods_raw=g["per"],
                               decided_in={"a.p.": "OT", "a.p": "OT", "ap": "OT", "t.a.b.": "SO", "t.a.b": "SO", "tab": "SO",
                                           "forfeit": "FORFEIT"}.get(g["ext"], "REG"),
                               note="result marked * on the source page" if g["star"] else "",
                               source="hockeyarchives.info (Hockey Archives, results compilation)", source_url=url)
                    if len(regs) == 3 and all(regs):
                        for i, (x, z) in enumerate(regs, 1):
                            row[f"p{i}_home"], row[f"p{i}_away"] = x, z
                        row["home_reg"], row["away_reg"] = sum(r[0] for r in regs), sum(r[1] for r in regs)
                    rest = parts[3:]
                    if row["decided_in"] in ("OT", "SO") and rest:
                        ot_h = ot_a = 0
                        so = None
                        for k, p in enumerate(rest):
                            if "/" in p:                       # "0-0/2-1": overtime score / shootout score
                                o, s = p.split("/", 1)
                                oh, oa = (int(x) for x in o.split("-"))
                                ot_h, ot_a = ot_h + oh, ot_a + oa
                                so = tuple(int(x) for x in s.split("-"))
                            elif row["decided_in"] == "SO" and k == len(rest) - 1 and len(rest) >= 2:
                                so = tuple(int(x) for x in p.split("-"))     # last entry = shootout decider
                            else:
                                oh, oa = (int(x) for x in p.split("-"))
                                ot_h, ot_a = ot_h + oh, ot_a + oa
                        row["ot_home"], row["ot_away"] = ot_h, ot_a
                        row["ot_periods"] = len([p for p in rest if "/" not in p]) - (1 if row["decided_in"] == "SO" and so and
                                                                                      not any("/" in p for p in rest) else 0) + \
                            (1 if any("/" in p for p in rest) else 0)
                        if so:
                            row["so_home"], row["so_away"] = so
                    T.add("GAMES", row)


# ------------------------------------------------------------------ Wikipedia build (head coaches)
_TAG = r"<(?:[^<>'\"]|'[^']*'|\"[^\"]*\")*>"


def _wiki_text(s: str) -> str:
    s = re.sub(r"<sup(?:[^<>'\"]|'[^']*'|\"[^\"]*\")*>.*?</sup>", "", s, flags=re.S)
    s = re.sub(r"<style.*?</style>", "", s, flags=re.S)
    s = re.sub(r"<br\s*/?>|</p>|</div>|</li>|<small(?:[^<>'\"]|'[^']*'|\"[^\"]*\")*>|</small>", "\n", s)
    s = _html.unescape(re.sub(_TAG, "", s))
    s = re.sub(r"\b\d{1,2}\.\d{1,2}\.\d{4}\b", "\n", s)             # 'name 12.3.2021 name': coaching change dates
    return "\n".join(x.strip() for x in s.split("\n") if x.strip())


def _wiki_tables(html: str):
    for tb in re.findall(r'<table class="[^"]*wikitable[^"]*".*?</table>', html, re.S):
        rows = re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S)
        if not rows:
            continue
        attrs = r"(?:[^<>'\"]|'[^']*'|\"[^\"]*\")*"
        head = [_wiki_text(c) for c in re.findall(r"<th" + attrs + r">(.*?)</th>", rows[0], re.S)]
        body = []
        for r in rows[1:]:
            cells = [_wiki_text(c) for c in re.findall(r"<t[dh]" + attrs + r">(.*?)</t[dh]>", r, re.S)]
            body.append(cells)
        yield head, body


def build_wikipedia(f: Fetcher, T: Tables) -> None:
    src = "en.wikipedia.org (CC BY-SA 4.0)"
    for start in range(2020, 2027):
        s = _season_label(start)
        season = _season_of(start)
        # NHL: team-season infobox
        for code in NHL_TEAMS:
            name = nhl_team_name(code, start)
            if not name:
                continue
            url = wiki_url(f"{s}_{name.replace(' ', '_')}_season")
            raw = f.body(url)
            if not raw:
                continue
            h = raw.decode("utf-8", "replace")
            m = re.search(r'<th[^>]*class="infobox-label"[^>]*>\s*(?:<a[^>]*>)?(?:Head )?[Cc]oach(?:es)?(?:</a>)?\s*</th>\s*<td[^>]*>(.*?)</td>', h, re.S)
            if not m:
                continue
            for nm in [x.strip() for x in re.split(r"\n|,(?![^()]*\))", _wiki_text(m.group(1))) if x.strip()]:
                role = "interim_head_coach" if "interim" in nm.lower() else "head_coach"
                nm = re.sub(r"\s*\(.*?\)\s*", " ", nm).strip()
                T.add("COACHES", dict(competition=NHL, season=season, team=code, role=role, name=nm, source=src + f" ({name} season infobox)",
                                      source_url=url))
        # other leagues: a season-article table with a head-coach column
        for comp, pat in WIKI_LEAGUES.items():
            if comp in (NHL, "Ice Hockey/IIHF World Championship", "Ice Hockey/SHL", "Ice Hockey/HockeyAllsvenskan"):
                continue          # NHL from team articles; Swedish leagues from the game line-ups
            url = wiki_url(pat.format(s=s, y=start + 1))
            raw = f.body(url)
            if not raw:
                continue
            for head, body in _wiki_tables(raw.decode("utf-8", "replace")):
                hl = [x.lower() for x in head]
                ci = next((i for i, x in enumerate(hl) if "coach" in x), None)
                ti = next((i for i, x in enumerate(hl) if x in ("team", "club", "teams")), None)
                if ci is None or ti is None:
                    continue
                for cells in body:
                    if len(cells) != len(head):
                        continue
                    team, coach = cells[ti].strip(), cells[ci].strip()
                    if not team or not coach or coach in ("—", "-"):
                        continue
                    for line in [x for x in re.split(r"\n| and ", coach) if x.strip()]:
                        nm = re.sub(r"^[^\w]+", "", line).split("(")[0].strip(" ,;")
                        if len(nm) < 4:
                            continue
                        T.add("COACHES", dict(competition=comp, season=season, team=team.split("\n")[0],
                                              role="interim_head_coach" if "interim" in line.lower() else "head_coach",
                                              name=nm, source=src + " (season article teams table)", source_url=url))
                break


STANDING_FIELDS = ("competition", "season", "group", "team", "gp", "w", "otw", "l", "otl", "sol", "pts", "gf", "ga", "source", "source_url")
EN_MONTHS = {m: i for i, m in enumerate(("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                                         "November", "December"), 1)}


def build_wiki_leagues(f: Fetcher, T: Tables) -> None:
    """AHL and PWHL: no permitted game-level source, so the Wikipedia season article gives standings (both), the PWHL game list
    (schedule tables) and AHL coaching changes."""
    src = "en.wikipedia.org (CC BY-SA 4.0)"
    for start in range(2020, 2027):
        s, season = _season_label(start), _season_of(start)
        for comp in ("Ice Hockey/AHL", "Ice Hockey/PWHL"):
            url = wiki_url(WIKI_LEAGUES[comp].format(s=s, y=start + 1))
            raw = f.body(url)
            if not raw:
                continue
            h = raw.decode("utf-8", "replace")
            n = 0
            for tm in re.finditer(r'<table class="[^"]*wikitable[^"]*".*?</table>', h, re.S):
                heads = re.findall(r"<h[23][^>]*>(.*?)</h[23]>", h[:tm.start()], re.S)
                section = _wiki_text(heads[-1]) if heads else ""
                (head, body), = list(_wiki_tables(tm.group(0))) or [([], [])]
                hl = [x.split("\n")[-1].strip().lower() for x in head]
                if {"w", "l", "pts"} <= set(hl) and ("gp" in hl or "pld" in hl):
                    ti = 1 if hl[0] == "pos" else 0
                    for cells in body:
                        if len(cells) != len(head):
                            continue
                        row = dict(competition=comp, season=season, group=head[0] if ti == 0 else section, source=src, source_url=url,
                                   team=re.sub(r"^[a-z\*]+\s*[–-]\s*|\s*\([A-Z]+\)$|\s*\([A-Z]\)$", "", cells[ti].split("\n")[0]).strip())
                        for k, col in (("gp", "gp"), ("gp", "pld"), ("w", "w"), ("otw", "otw"), ("l", "l"), ("otl", "otl"), ("sol", "sol"),
                                       ("pts", "pts"), ("gf", "gf"), ("ga", "ga")):
                            if col in hl:
                                row[k] = cells[hl.index(col)].replace(",", "")
                        T.add("STANDINGS", row)
                    continue
                if comp == "Ice Hockey/PWHL" and hl[:5] == ["date", "time", "visitor", "score", "home"]:
                    date = ""
                    stage = "playoffs" if re.search(r"playoff|final|semifinal", section, re.I) else "regular"
                    for cells in body:
                        if len(cells) == len(head) - 1:
                            cells = [date] + cells
                        if len(cells) != len(head):
                            continue
                        date = cells[0] or date
                        dm = re.match(r"([A-Z][a-z]+) (\d{1,2})", date)
                        sm = re.match(r"(\d+)\s*[–-]\s*(\d+)", cells[3])
                        if not dm or not sm or dm.group(1) not in EN_MONTHS:
                            continue
                        mo = EN_MONTHS[dm.group(1)]
                        yr = start if mo >= 7 else start + 1
                        n += 1
                        ext = cells[5].strip().upper()
                        T.add("GAMES", dict(competition=comp, season=season, game_id=f"wiki-pwhl-{start}-{n:04d}", date=f"{yr}-{mo:02d}-{int(dm.group(2)):02d}",
                                            start_time=cells[1], stage=stage, home_team=cells[4], away_team=cells[2], home_score=int(sm.group(2)),
                                            away_score=int(sm.group(1)), decided_in="SO" if ext.startswith("SO") else "OT" if ext.startswith(("OT", "2OT", "3OT", "4OT")) else "REG",
                                            ot_periods=(int(ext[0]) if ext[:1].isdigit() else 1) if "OT" in ext else "",
                                            note=cells[6].replace("\n", "; ") if len(cells) > 6 else "", source=src + " (season schedule tables)",
                                            source_url=url))
                    continue
                if comp == "Ice Hockey/AHL" and head and head[0].lower().startswith("off") and body and body[0][:1] == ["Team"]:
                    cols = [c.lower() for c in body[0]]
                    ci = next((i for i, c in enumerate(cols) if c.startswith(s.lower()) and "coach" in c), None)
                    if ci is None:
                        continue
                    for cells in body[1:]:
                        if len(cells) == len(cols) and cells[ci].strip():
                            for line in re.split(r"\n", cells[ci]):
                                nm = line.split("(")[0].strip()
                                if len(nm) > 3:
                                    T.add("COACHES", dict(competition=comp, season=season, team=cells[0], name=nm,
                                                          role="interim_head_coach" if "interim" in line.lower() else "head_coach",
                                                          source=src + " (off-season coaching changes table: changed teams only)", source_url=url))


# ------------------------------------------------------------------ write
TABLE_FIELDS = {"GAMES": GAME_FIELDS, "TEAM_GAME_STATS": TEAM_FIELDS, "GOALIE_GAME_STATS": GOALIE_FIELDS, "PLAYERS": PLAYERS_FIELDS,
                "ROSTERS": ROSTER_FIELDS, "GAME_LINEUPS": LINEUP_FIELDS, "COACHES": COACH_FIELDS, "LINES_SEASON": LINE_FIELDS,
                "STANDINGS": STANDING_FIELDS}
EXPECTED_REGULAR = {("Ice Hockey/NHL", "2020-21"): 868, **{("Ice Hockey/NHL", s): 1312 for s in SEASONS[1:6]},
                    **{("Ice Hockey/SHL", s): 364 for s in SEASONS[:6]}, **{("Ice Hockey/HockeyAllsvenskan", s): 364 for s in SEASONS[:6]},
                    **{("Ice Hockey/Liiga", s): 450 for s in SEASONS[:4]}, **{("Ice Hockey/Liiga", s): 480 for s in SEASONS[4:6]}}
KEY_FIELDS = {
    "GAMES": ("date", "home_score", "away_score", "decided_in", "p1_home", "attendance", "venue", "referees"),
    "TEAM_GAME_STATS": ("shots_for", "shot_attempts_for", "unblocked_attempts_for", "xg_for", "hd_shots_for", "pp_goals", "pp_opportunities",
                        "pim", "faceoffs_won", "hits", "shots_blocked", "giveaways", "takeaways", "empty_net_goals_for", "saves"),
    "PLAYER_GAME_STATS": ("player_id", "position", "toi_sec", "goals", "assists", "plus_minus", "shots_on_goal", "ixg", "hits",
                          "shots_blocked", "faceoffs_won", "onice_xgf", "pim"),
    "GOALIE_GAME_STATS": ("started", "toi_sec", "shots_against", "saves", "xga", "gsax", "hd_shots_against"),
}


def _derive(T: Tables) -> None:
    # rosters from game rows (NHL, Liiga); Sweden adds its own from line-ups
    agg = {}
    for name, rows in list(T.t.items()):
        if not name.startswith("PLAYER_GAME_STATS_") or "_SHL_" in name or "_HockeyAllsvenskan_" in name:
            continue
        for r in rows:
            if r.get("situation") != "all":
                continue
            k = (r["competition"], r["season"], r["team"], r["player_id"])
            a = agg.setdefault(k, dict(competition=r["competition"], season=r["season"], team=r["team"], player_id=r["player_id"],
                                       player=r["player"], position=r["position"], jersey=r.get("jersey", ""), games=0, source=r["source"]))
            a["games"] += 1
    for r in T.t.get("GOALIE_GAME_STATS", []):
        if r.get("situation") != "all" or r["competition"] not in (NHL, LIIGA_COMP) or not r.get("player_id"):
            continue
        k = (r["competition"], r["season"], r["team"], r["player_id"])
        a = agg.setdefault(k, dict(competition=r["competition"], season=r["season"], team=r["team"], player_id=r["player_id"], player=r["player"],
                                   position="G", games=0, source=r["source"]))
        a["games"] += 1
    T.t["ROSTERS"] += list(agg.values())
    seen = {}
    for p in T.t.get("PLAYERS", []):
        seen[(p["competition"], p["player_id"])] = p           # the latest appearance wins
    T.t["PLAYERS"] = list(seen.values())


def _write_table(out: Path, name: str, fields, rows, written: list) -> None:
    bad = [c for c in fields if re.search(r"odds|spread|price|moneyline|implied|probab|\bbet", c, re.I)]
    if bad:
        raise ValueError(f"price-like column in {name}: {bad}")
    path = out / f"{name}.csv"
    _write(path, fields, rows)
    if path.stat().st_size > 48_000_000:                  # keep every file under 50 MB: split by competition, then season
        path.unlink()
        groups = defaultdict(list)
        for r in rows:
            groups[(r.get("competition", "").split("/")[-1].replace(" ", "_"), r.get("season", ""))].append(r)
        for (c, s), rs in groups.items():
            p = out / f"{name}_{c}_{s}.csv"
            _write(p, fields, rs)
            written.append((p.name, len(rs)))
        return
    written.append((path.name, len(rows)))


def _completeness(rows, fields) -> str:
    if not rows:
        return ""
    parts = []
    for k in fields:
        n = sum(1 for r in rows if r.get(k) not in ("", None))
        parts.append(f"{k}={round(100 * n / len(rows))}%")
    return ";".join(parts)


def write_all(f: Fetcher, T: Tables, out: Path = OUT) -> list:
    out.mkdir(parents=True, exist_ok=True)
    _derive(T)
    written = []
    for name, rows in T.t.items():
        if name.startswith("PLAYER_GAME_STATS_"):
            fields = PLAYER_FIELDS
        elif name.startswith("SHOTS_"):
            fields = SHOT_FIELDS
        else:
            fields = TABLE_FIELDS[name]
        if name == "GAMES":
            rows.sort(key=lambda r: (r["competition"], r["season"], r.get("date", ""), r["game_id"]))
            ids = Counter((r["competition"], r["game_id"]) for r in rows)
            dup = [k for k, v in ids.items() if v > 1]
            if dup:
                raise ValueError(f"duplicate game ids: {dup[:5]}")
        if rows:
            _write_table(out, name, fields, rows, written)
    # coverage
    cov = []
    games = defaultdict(list)
    for g in T.t["GAMES"]:
        games[(g["competition"], g["season"])].append(g)
    by_table = defaultdict(lambda: defaultdict(list))
    for name, rows in T.t.items():
        base = "PLAYER_GAME_STATS" if name.startswith("PLAYER_GAME_STATS_") else "SHOTS" if name.startswith("SHOTS_") else name
        for r in rows:
            by_table[base][(r.get("competition", ""), r.get("season", ""))].append(r)
    for (comp, season), gl in sorted(games.items()):
        reg = [g for g in gl if g.get("stage") == "regular"]
        exp = EXPECTED_REGULAR.get((comp, season), "")
        for base in ("GAMES", "TEAM_GAME_STATS", "PLAYER_GAME_STATS", "GOALIE_GAME_STATS", "SHOTS", "GAME_LINEUPS", "ROSTERS", "COACHES",
                     "LINES_SEASON", "STANDINGS"):
            rows = by_table[base].get((comp, season), [])
            if base != "GAMES" and not rows:
                continue
            sub = [r for r in rows if r.get("situation", "all") in ("all", "")]
            gids = {r.get("game_id") for r in rows if r.get("game_id")}
            note = ""
            if base == "GAMES":
                note = f"regular season games {len(reg)}" + (f" of {exp} scheduled" if exp else "") + (
                    "; season in progress (captured 2026-12-06)" if season in ("2026-27",) else "")
            cov.append(dict(competition=comp, season=season, table=base, rows=len(rows),
                            games_expected=exp if base == "GAMES" else "", games_found=len(gids) if gids else "",
                            field_completeness=_completeness(sub, KEY_FIELDS.get(base, ())), completeness_note=note))
    _write(out / "COVERAGE.csv", ("competition", "season", "table", "rows", "games_expected", "games_found", "field_completeness",
                                  "completeness_note"), cov)
    # receipts: every body the fetcher saved (url_index), sporting sources and terms pages alike
    rec = sorted(f.index.values(), key=lambda r: r["retrieved_at"])
    _write(out / "RECEIPTS.csv", ("dataset", "url", "retrieved_at", "bytes", "sha256", "cache_file"), rec)
    _write(out / "SOURCE_ATTEMPTS.csv", ("url_or_host", "status", "note"), SOURCE_ATTEMPTS)
    return written


SOURCE_ATTEMPTS = [
    dict(url_or_host="moneypuck.com/data.htm + peter-tanner.com/moneypuck/downloads", status="ALLOWED",
         note="USED (NHL). data.htm: free for non-commercial use, credit MoneyPuck.com; only files listed on the page fetched (no scraping beyond)"),
    dict(url_or_host="liiga.fi/api/v2 (games, games/{season}/{id}, games/stats/{season}/{id})", status="ALLOWED",
         note="USED (Liiga). Endpoints the site's own JS calls; robots.txt blank. Terms page /kayttoehdot renders only with JS via builder.io "
              "(embedded key) so it could not be read through the fetcher: TERMS_UNREAD - lead to confirm"),
    dict(url_or_host="stats.swehockey.se", status="NO_RULES_FILE",
         note="USED (SHL, HockeyAllsvenskan). Server-rendered official stats; no terms page found, footer '(c) Svenska Ishockeyforbundet'"),
    dict(url_or_host="www.hockeyarchives.info", status="ALLOWED",
         note="USED (results + period scores: KHL, Czech, NL, DEL, ICEHL, Slovakia, Denmark, Norway, IIHF WC, CHL). Author's own compilation; no terms page"),
    dict(url_or_host="en.wikipedia.org/wiki/", status="ALLOWED", note="USED (head coaches: NHL team-season infoboxes, Liiga + ICEHL season tables). CC BY-SA 4.0"),
    dict(url_or_host="api-web.nhle.com / api.nhle.com", status="BLOCKED_FOR_AI", note="script reader blocked (ClaudeBot/GPTBot etc.); not used"),
    dict(url_or_host="records.nhl.com", status="RULES_UNKNOWN", note="not used"),
    dict(url_or_host="www.nhl.com/scores, /stats, /gamecenter", status="ALLOWED",
         note="NO_DATA: pages render client-side from the blocked api-web.nhle.com; not used"),
    dict(url_or_host="www.hockey-reference.com", status="BLOCKED_FOR_AI", note="GPTBot disallowed"),
    dict(url_or_host="www.hockeydb.com", status="BLOCKED_FOR_AI", note=""),
    dict(url_or_host="www.naturalstattrick.com", status="BLOCKED_FOR_AI", note=""),
    dict(url_or_host="www.quanthockey.com", status="BLOCKED_FOR_AI", note=""),
    dict(url_or_host="puckpedia.com", status="BLOCKED_FOR_AI", note="(lead audit)"),
    dict(url_or_host="www.eurohockey.com", status="BLOCKED_FOR_AI", note=""),
    dict(url_or_host="www.hockeyviz.com", status="BLOCKED_FOR_AI", note=""),
    dict(url_or_host="www.ice.hockey (ICEHL)", status="BLOCKED_FOR_AI", note="ICEHL official site; results taken from Hockey Archives instead"),
    dict(url_or_host="www.hockeyslovakia.sk", status="BLOCKED_FOR_AI", note=""),
    dict(url_or_host="www.cbssports.com/nhl", status="BLOCKED_FOR_AI", note=""),
    dict(url_or_host="www.khl.ru / en.khl.ru", status="RULES_UNKNOWN", note="403 on robots.txt; KHL results from Hockey Archives instead"),
    dict(url_or_host="www.shl.se", status="RULES_UNKNOWN", note="SHL taken from stats.swehockey.se instead"),
    dict(url_or_host="www.hockeyallsvenskan.se", status="RULES_UNKNOWN", note=""),
    dict(url_or_host="www.hokej.cz", status="RULES_UNKNOWN", note="403; Czech Extraliga results from Hockey Archives instead"),
    dict(url_or_host="www.iihf.com", status="RULES_UNKNOWN", note="429 on robots.txt; WC results from Hockey Archives instead"),
    dict(url_or_host="chl.ca / ontariohockeyleague.com / whl.ca / theqmjhl.ca", status="RULES_UNKNOWN", note="403; CHL junior leagues not covered"),
    dict(url_or_host="www.tilastopalvelu.fi / www.hockeyczech.cz / www.uk-icehockey.co.uk / www.allthreezone.com / hockey-statistics.com",
         status="RULES_UNKNOWN", note="connection error on robots.txt"),
    dict(url_or_host="lscluster.hockeytech.com (AHL, ECHL, PWHL, CHL feed)", status="LOGIN_OR_KEY",
         note="needs a client key in the URL; theahl.com and thepwhl.com pages render from it client-side -> AHL/PWHL game data not covered"),
    dict(url_or_host="theahl.com/stats/schedule", status="NO_DATA", note="robots ALLOWED but no server-rendered data (keyed feed)"),
    dict(url_or_host="www.thepwhl.com", status="NO_DATA", note="robots ALLOWED but data from the keyed feed"),
    dict(url_or_host="www.echl.com", status="NO_DATA", note="NO_RULES_FILE; hockeytech keyed feed"),
    dict(url_or_host="www.sihf.ch game-center / data.sihf.ch", status="LOGIN_OR_KEY",
         note="game centre loads from Firebase (keyed); data.sihf.ch query paths not linked by the current site -> not guessed (rule 6); NL results from Hockey Archives"),
    dict(url_or_host="www.nationalleague.ch", status="NO_DATA", note="robots ALLOWED; client-side app shell only"),
    dict(url_or_host="www.penny-del.org", status="TERMS_REFUSED",
         note="robots ALLOWED and pages server-rendered, but Impressum: copies only for private non-commercial use; reproduction/distribution "
              "needs written consent -> not bulk-downloaded; DEL results from Hockey Archives"),
    dict(url_or_host="www.eliteprospects.com", status="TECHNICAL_FAILURE",
         note="robots ALLOWED but /terms answers HTTP 403 to the script reader, so its terms could not be read; site sells a data API; not used"),
    dict(url_or_host="evolving-hockey.com", status="LOGIN_OR_KEY", note="NO_RULES_FILE; paid subscription"),
    dict(url_or_host="www.dailyfaceoff.com", status="NO_DATA", note="ALLOWED; current line combos only, no history; not used in bulk"),
    dict(url_or_host="www.flashscore.com / www.livesport.com", status="ALLOWED", note="robots ALLOWED; not tried for bulk (results covered elsewhere)"),
    dict(url_or_host="www.statmuse.com/nhl", status="ALLOWED", note="robots ALLOWED; not tried for bulk (NHL covered by MoneyPuck)"),
    dict(url_or_host="www.foxsports.com/nhl/scores / www.scoresandstats.com", status="NO_DATA", note="not needed (NHL covered by MoneyPuck)"),
    dict(url_or_host="www.passionhockey.com / www.hockeyfans.ch / www.championshockeyleague.com / www.del.org / www.hockey.no / www.eliteleague.co.uk",
         status="ALLOWED", note="robots ALLOWED; not needed after Hockey Archives covered results"),
    dict(url_or_host="sportsdataverse fastRhockey", status="BLOCKED_FOR_AI", note="mirror of the blocked NHL feed -> excluded (rule 2)"),
    dict(url_or_host="en.wikipedia.org/w/api.php", status="BLOCKED_FOR_AI", note="not used; /wiki/ pages only"),
]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    p.add_argument("--download", default="", help="comma list: " + ",".join(DOWNLOADERS) + " (or 'all')")
    p.add_argument("--build", action="store_true", help="normalise the cached raw bodies into the CSV tables (no network)")
    p.add_argument("--out", type=Path, default=OUT)
    args = p.parse_args(argv)
    if not args.download and not args.build:
        args.download, args.build = "all", True
    f = Fetcher(args.cache)
    try:
        todo = list(DOWNLOADERS) if args.download == "all" else [s for s in args.download.split(",") if s]
        for src in todo:
            DOWNLOADERS[src](f)
    finally:
        f.save()
        print("new downloads:", len(f.receipts))
    if args.build:
        f = Fetcher(args.cache, offline=True)
        T = Tables()
        for b in (build_nhl, build_liiga, build_sweden, build_hockeyarchives, build_wikipedia, build_wiki_leagues):
            b(f, T)
        for name, n in write_all(f, T, args.out):
            print(f"{name}: {n} rows")


DOWNLOADERS = {"nhl": download_nhl, "hockeyarchives": lambda f: download_hockeyarchives(f), "wikipedia": lambda f: download_wikipedia(f),
               "liiga": lambda f: download_liiga(f), "sweden": lambda f: download_sweden(f)}


if __name__ == "__main__":
    main()
