"""American football bulk stats (BULK-v2, repo release v30.1): NFL, NCAA FBS, NCAA FCS, CFL, UFL, XFL, USFL, ELF.

Sources (every request goes through ``ml.bulk_history.fetch`` -> ``ml.source_access.fetch_bytes``; robots checked for all
eight AI agent names before every request; raw bodies stay in the cache folder outside the repository):

- nflverse/nfldata (Lee Sharpe's own compiled files, committed in-tree, raw.githubusercontent.com = NO_RULES_FILE):
  ``data/games.csv`` (results, OT, stadium, roof, surface, temp, wind, rest days, starting QBs, head coaches, referee),
  ``data/standings.csv`` (computed from his games file), ``data/teams.csv`` (names only). Betting columns in games.csv
  (moneylines, spread_line, spread odds, total_line, over/under odds) and the sportsbook id columns in teams.csv are
  dropped at read by an allow-list. ``rosters.csv``/``draft_picks.csv``/``trades.csv`` are Pro-Football-Reference copies
  (PFR = RULES_UNKNOWN) and are NOT used.
- en.wikipedia.org/wiki/ article pages (ALLOWED; text CC BY-SA 4.0, Wikimedia Terms of Use
  https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use read 6 Dec 2026 -- reuse with attribution; we fetch article
  pages only, one at a time, >= 1.5 s apart; /w/api.php is not used): team-season articles (schedule tables, quarter
  line scores, game-information boxes, college team-statistics tables, player leaders, staff and roster navboxes,
  infobox coaches) and league-season articles (UFL/XFL/USFL/ELF schedules, head-coach tables).
- fftoday.com/stats/ weekly NFL player stats pages (ALLOWED; no terms-of-use page exists -- about/privacy pages read
  6 Dec 2026 contain no bar on automated access or reuse; only the page links the site itself publishes are followed):
  per-player, per-week passing/rushing/receiving (incl. targets), kicking, IDP defense (tackles, assists, sacks, PD, INT,
  FF, FR) and team defense/special teams, plus the player pages those rows link (college, height, weight, birth date,
  draft). Fantasy-point columns are dropped.

Terms refusals (robots allowed but the site's terms bar systematic retrieval/compilation): nfl.com (incl.
operations.nfl.com, static.www.nfl.com), foxsports.com, statmuse.com, cfl.ca, teamrankings.com, ourlads.com.
Mirrors not used: nflverse release assets (github.com releases = BLOCKED_FOR_AI), nflfastR-data/nflverse-pbp
(NFL-feed copies; NFL terms refuse compilation), cfbfastR-data (ESPN/CFBD copies; ESPN blocked, CFBD key-gated).
See research/bulk_history/american_football/v30.1/PROVENANCE.md and SOURCE_ATTEMPTS.csv.

Captured today means known today: rows are history for future cards and studies, never point-in-time evidence for a
past forecast. No odds, lines, spreads, totals-lines or other price-derived fields are stored.

Usage (from the repository root):
    python -m ml.bulk.american_football --cache ~/sports_bulk_cache/american_football download nfldata
    python -m ml.bulk.american_football --cache ... download wiki [--groups nfl,cfl,spring,elf,fbs,fcs]
    python -m ml.bulk.american_football --cache ... download fftoday
    python -m ml.bulk.american_football --cache ... download fftoday-players   (bios of players seen in the weekly pages)
    python -m ml.bulk.american_football --cache ... build          (offline: normalizes cached bodies into CSVs)
Every download step is resumable: a URL already in the cache index is never fetched again.
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

from ml.bulk_history import fetch, _write, ROOT

OUT = ROOT / "research" / "bulk_history" / "american_football" / "v30.1"
CACHE = (Path.home() / "sports_bulk_cache/american_football")
SEASONS = (2021, 2022, 2023, 2024, 2025, 2026)
WIKI = "https://en.wikipedia.org/wiki/"
NFLDATA = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/"
FFT = "https://www.fftoday.com/stats/playerstats.php"
FFT_POS = (10, 20, 30, 40, 80, 99, 50, 60, 70)
MIN_GAP = {"en.wikipedia.org": 1.5, "www.fftoday.com": 1.5}
_LAST: dict[str, float] = {}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _host_key(url: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", urllib.parse.urlparse(url).netloc.lower())


class Getter:
    """Cached, polite access through the one fetcher. One url->sha index and one receipts log per host in the cache folder,
    so downloads for different hosts can run in parallel processes and every run resumes where the last one stopped."""

    def __init__(self, cache: Path = CACHE, offline: bool = False):
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.offline = offline
        self.index: dict[str, str] = {}
        self._loaded: set[str] = set()
        self.failures: list = []
        self._load_all()

    def _load_all(self):
        for p in self.cache.glob("url_index_*.json"):
            self.index.update(json.loads(p.read_text("utf-8")))

    def _save(self, host: str):
        p = self.cache / f"url_index_{host}.json"
        mine = {u: s for u, s in self.index.items() if _host_key(u) == host}
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(mine, indent=0), "utf-8")
        for attempt in range(10):          # Windows may briefly lock the file (indexer/antivirus): wait and retry
            try:
                tmp.replace(p)
                return
            except PermissionError:
                time.sleep(0.5 * (attempt + 1))
        p.write_text(json.dumps(mine, indent=0), "utf-8")

    def has(self, url: str) -> bool:
        sha = self.index.get(url)
        return bool(sha) and (self.cache / sha).exists()

    def body(self, url: str) -> bytes | None:
        return (self.cache / self.index[url]).read_bytes() if self.has(url) else None

    def get(self, url: str, dataset: str = "american_football") -> bytes | None:
        if self.has(url):
            return self.body(url)
        if self.offline:
            return None
        host = urllib.parse.urlparse(url).netloc
        gap = MIN_GAP.get(host, 1.2)
        for backoff in (30, 120, None):
            wait = _LAST.get(host, 0) + gap - time.time()
            if wait > 0:
                time.sleep(wait)
            receipts: list = []
            try:
                _LAST[host] = time.time()
                raw = fetch(url, self.cache, dataset, receipts)
            except Exception as exc:  # noqa: BLE001 -- every failure is logged, never retried another way
                msg = str(exc)
                if backoff and re.search(r"HTTP Error (429|5\d\d)|timed out|Timeout|Connection reset|RemoteDisconnected|10054|forcibly closed|URLError", msg):
                    time.sleep(backoff)
                    continue
                self.failures.append(dict(url=url, error=msg[:200], at=_now()))
                with open(self.cache / f"failures_{_host_key(url)}.jsonl", "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(self.failures[-1]) + "\n")
                return None
            self.index[url] = receipts[-1]["sha256"]
            self._save(_host_key(url))
            with open(self.cache / f"receipts_{_host_key(url)}.jsonl", "a", encoding="utf-8") as fh:
                fh.write(json.dumps(receipts[-1]) + "\n")
            return raw
        return None


# ------------------------------------------------------------------------------------------------ page lists
def wiki_url(title: str) -> str:
    return WIKI + urllib.parse.quote(title.replace(" ", "_"), safe="_()',.-!&")


def wiki_title(href: str) -> str | None:
    """Article title (underscored) from a relative or absolute /wiki/ link; None for other links."""
    href = urllib.parse.unquote(href).split("#")[0].split("?")[0]
    for prefix in ("https://en.wikipedia.org/wiki/", "//en.wikipedia.org/wiki/", "/wiki/"):
        if href.startswith(prefix):
            t = href[len(prefix):]
            return None if ":" in t.split("_")[0] or t.startswith(("File:", "Special:", "Help:", "Template:")) else t
    return None


def _links(raw: bytes, pattern: str, within: str | None = None) -> list[str]:
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(raw, "lxml")
    scope = soup.select(within) if within else [soup]
    out = []
    for node in scope:
        for a in node.find_all("a", href=True):
            href = wiki_title(a["href"])
            if href and re.fullmatch(pattern, href):
                out.append(href)
    return list(dict.fromkeys(out))


LEAGUE_ARTICLES = {
    "nfl": [(s, f"{s} NFL season") for s in SEASONS],
    "cfl": [(s, f"{s} CFL season") for s in SEASONS],
    "spring": [(2022, "2022 USFL season"), (2023, "2023 USFL season"), (2023, "2023 XFL season"),
               (2024, "2024 UFL season"), (2025, "2025 UFL season"), (2026, "2026 UFL season")],
    "elf": [(s, f"{s} European League of Football season") for s in SEASONS],
    "fbs": [(s, f"{s} NCAA Division I FBS football season") for s in SEASONS],
    "fcs": [(s, f"{s} NCAA Division I FCS football season") for s in SEASONS],
}


def team_article_titles(g: Getter, group: str, season: int, league_raw: bytes | None) -> list[str]:
    """Team-season article titles linked from the league-season article (college: standings boxes; pro: by-team navbox)."""
    if league_raw is None:
        return []
    if group in ("fbs", "fcs"):
        return [t for t in _links(league_raw, rf"{season}_.+_football_team", "table.standings-box")]
    if group == "nfl":
        teams = nfl_team_names(g)
        return [f"{season}_{n.replace(' ', '_')}_season" for n in teams.get(season, [])]
    titles = _links(league_raw, rf"{season}_.+_season", "table.navbox-inner")
    league_words = ("CFL", "NFL", "UFL", "XFL", "USFL", "European_League", "ELF_season", "Grey_Cup", "draft", "Bowl")
    return [t for t in titles if not any(w in t for w in league_words)]


def nfl_team_names(g: Getter) -> dict[int, list[str]]:
    import csv
    import io
    raw = g.body(NFLDATA + "teams.csv")
    out: dict[int, list[str]] = {}
    if raw:
        for r in csv.DictReader(io.StringIO(raw.decode("utf-8"))):
            if r["season"].isdigit() and int(r["season"]) in SEASONS:
                out.setdefault(int(r["season"]), []).append(r["full"])
    return out


# ------------------------------------------------------------------------------------------------ downloads
def download_nfldata(g: Getter) -> dict:
    got = {}
    for name in ("games", "standings", "teams"):
        got[name] = g.get(NFLDATA + f"{name}.csv", "nfldata") is not None
    return got


def download_wiki(g: Getter, groups=("nfl", "cfl", "spring", "elf", "fbs", "fcs"), log=print) -> dict:
    counts = {}
    for group in groups:
        n = 0
        for season, title in LEAGUE_ARTICLES[group]:
            raw = g.get(wiki_url(title), "wikipedia")
            n += raw is not None
            for t in team_article_titles(g, group, season, raw):
                if g.get(WIKI + urllib.parse.quote(t, safe="_()',.-!&"), "wikipedia") is not None:
                    n += 1
            log(f"{_now()} wiki {group} {season}: pages so far {n}; failures {len(g.failures)}")
        counts[group] = n
    return counts


def fftoday_url(season, week, pos, page=None) -> str:
    u = f"{FFT}?Season={season}&GameWeek={week}&PosID={pos}&LeagueID=0"
    if page:
        u += f"&order_by=FFPts&sort_order=DESC&cur_page={page}"
    return u


def fftoday_weeks(g: Getter, season: int) -> list[str]:
    """Week codes the site links from its own week-1 page (regular weeks plus its playoff week codes)."""
    raw = g.get(fftoday_url(season, 1, 10), "fftoday")
    if raw is None:
        return []
    weeks = re.findall(rf"Season={season}&(?:amp;)?GameWeek=(\d+)&(?:amp;)?PosID=10", raw.decode("utf-8", "replace"))
    return sorted(set(weeks), key=int)


def fftoday_pages(raw: bytes, season, week, pos) -> list[int]:
    text = raw.decode("utf-8", "replace").replace("&amp;", "&")
    pages = re.findall(rf"Season={season}&GameWeek={week}&PosID={pos}&LeagueID=0&order_by=FFPts&sort_order=DESC&cur_page=(\d+)", text)
    return sorted({int(p) for p in pages})


def download_fftoday(g: Getter, seasons=SEASONS, log=print) -> int:
    n = 0
    for season in seasons:
        for week in fftoday_weeks(g, season):
            for pos in FFT_POS:
                first = g.get(fftoday_url(season, week, pos), "fftoday")
                if first is None:
                    continue
                n += 1
                for page in fftoday_pages(first, season, week, pos):
                    if page >= 1 and g.get(fftoday_url(season, week, pos, page), "fftoday") is not None:
                        n += 1
            log(f"{_now()} fftoday {season} wk {week}: pages {n}; failures {len(g.failures)}")
    return n


def fftoday_player_links(g: Getter) -> dict[str, str]:
    """Player-page links the weekly pages publish: {fftoday id: absolute URL}."""
    out = {}
    for url, sha in list(g.index.items()):
        if not url.startswith(FFT) or not (g.cache / sha).exists():
            continue
        text = (g.cache / sha).read_bytes().decode("utf-8", "replace")
        for pid, slug in re.findall(r'href="/stats/players/(\d+)/([^"?]+)\?LeagueID=0"', text, flags=re.I):
            out.setdefault(pid, f"https://www.fftoday.com/stats/players/{pid}/{slug}?LeagueID=0")
    return out


def download_fftoday_players(g: Getter, log=print) -> int:
    links = fftoday_player_links(g)
    n = 0
    for i, (pid, url) in enumerate(sorted(links.items(), key=lambda kv: int(kv[0]), reverse=True)):
        n += g.get(url, "fftoday-players") is not None
        if i % 200 == 0:
            log(f"{_now()} fftoday players {i}/{len(links)}; failures {len(g.failures)}")
    return n


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--cache", type=Path, default=CACHE)
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("download")
    d.add_argument("what", choices=("nfldata", "wiki", "fftoday", "fftoday-players"))
    d.add_argument("--groups", default="nfl,cfl,spring,elf,fbs,fcs")
    d.add_argument("--seasons", default=",".join(map(str, SEASONS)))
    b = sub.add_parser("build")
    b.add_argument("--out", type=Path, default=OUT)
    args = p.parse_args(argv)
    if args.cmd == "download":
        import os
        host = {"nfldata": "raw_githubusercontent_com", "wiki": "en_wikipedia_org"}.get(args.what, "www_fftoday_com")
        lock = Path(args.cache) / f"download_{host}.lock"      # one downloader per host: keeps the per-host gap honest
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            raise SystemExit(f"another downloader holds {lock}; if no download is running, delete the file and retry")
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        try:
            _download(args)
        finally:
            lock.unlink(missing_ok=True)
    else:
        print(build(args.cache, args.out))


def _download(args):
    g = Getter(args.cache)
    if args.what == "nfldata":
        print(download_nfldata(g))
    elif args.what == "wiki":
        download_nfldata(g)
        print(download_wiki(g, tuple(args.groups.split(","))))
    else:
        if args.what == "fftoday-players":
            print(download_fftoday_players(g))
        else:
            print(download_fftoday(g, tuple(int(s) for s in args.seasons.split(","))))
    print("failures:", len(g.failures))


# ================================================================================================ normalization (offline)
import csv  # noqa: E402
import hashlib  # noqa: E402
import html as _html  # noqa: E402
import io  # noqa: E402
from datetime import date as _date  # noqa: E402

COMP = {"nfl": "American Football/NFL", "cfl": "American Football/CFL", "fbs": "American Football/NCAA FBS",
        "fcs": "American Football/NCAA FCS", "elf": "American Football/ELF", "USFL": "American Football/USFL",
        "XFL": "American Football/XFL", "UFL": "American Football/UFL"}
FALL = {"nfl", "cfl", "fbs", "fcs", "elf"}           # January/February games belong to the next calendar year
MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
# nfldata games.csv: sporting columns kept (allow-list). Every price column is dropped at read.
NFLDATA_GAME_COLS = ("game_id", "season", "game_type", "week", "gameday", "weekday", "gametime", "away_team", "away_score",
                     "home_team", "home_score", "location", "overtime", "away_rest", "home_rest", "div_game", "roof",
                     "surface", "temp", "wind", "away_qb_id", "home_qb_id", "away_qb_name", "home_qb_name", "away_coach",
                     "home_coach", "referee", "stadium_id", "stadium")
STANDINGS_COLS = ("season", "conf", "division", "team", "wins", "losses", "ties", "pct", "div_rank", "scored", "allowed",
                  "net", "sov", "sos", "seed", "playoff")

GAME_FIELDS = ("competition", "season", "game_id", "game_type", "week", "date", "time_local", "away_team", "home_team",
               "away_score", "home_score", "home_margin", "total_points", "overtime", "neutral_site", "venue", "roof",
               "surface", "temp_f", "wind_mph", "weather_text", "attendance", "away_rest", "home_rest", "div_game",
               "away_coach", "home_coach", "away_qb", "home_qb", "away_qb_id", "home_qb_id", "referee", "tv", "game_note",
               "source", "source_url")
LINE_FIELDS = ("competition", "season", "game_id", "team", "side", "q1", "q2", "q3", "q4", "ot", "total", "source_url")
PLAY_FIELDS = ("competition", "season", "game_id", "seq", "period", "team", "clock", "play_type", "description",
               "drive_plays", "drive_yards", "drive_time", "score_after", "source_url")
TGS_FIELDS = ("competition", "season", "game_id", "week", "team", "opponent", "stat", "value", "stat_label", "source", "source_url")
LEADER_FIELDS = ("competition", "season", "game_id", "team", "category", "player", "comp", "att", "yards", "td", "int",
                 "carries", "receptions", "stat_text", "source_url")
PGS_STATS = ("pass_comp", "pass_att", "pass_yds", "pass_td", "pass_int", "rush_att", "rush_yds", "rush_td", "targets",
             "rec", "rec_yds", "rec_td", "fgm", "fga", "xpm", "xpa", "tackles_solo", "tackles_ast", "sacks", "pass_def",
             "def_int", "forced_fum", "fum_rec")
PGS_FIELDS = ("competition", "season", "week", "game_id", "team", "opponent", "player", "fftoday_player_id", "pos_group",
              "games") + PGS_STATS + ("source_url",)
ROSTER_FIELDS = ("competition", "season", "team", "number", "player", "position", "position_group", "class_or_status",
                 "nationality", "roster_section", "source_url")
COACH_FIELDS = ("competition", "season", "team", "role", "name", "source_url")
STAND_FIELDS = ("competition",) + STANDINGS_COLS + ("source_url",)

FFT_COLS = {
    10: ("pass_comp", "pass_att", "pass_yds", "pass_td", "pass_int", "rush_att", "rush_yds", "rush_td"),
    20: ("rush_att", "rush_yds", "rush_td", "targets", "rec", "rec_yds", "rec_td"),
    30: ("targets", "rec", "rec_yds", "rec_td", "rush_att", "rush_yds", "rush_td"),
    40: ("targets", "rec", "rec_yds", "rec_td"),
    80: ("fgm", "fga", None, "xpm", "xpa"),
    50: ("tackles_solo", "tackles_ast", "sacks", "pass_def", "def_int", "forced_fum", "fum_rec"),
    60: ("tackles_solo", "tackles_ast", "sacks", "pass_def", "def_int", "forced_fum", "fum_rec"),
    70: ("tackles_solo", "tackles_ast", "sacks", "pass_def", "def_int", "forced_fum", "fum_rec"),
}
FFT_GROUP = {10: "QB", 20: "RB", 30: "WR", 40: "TE", 80: "K", 50: "DL", 60: "LB", 70: "DB", 99: "DST"}
FFT_DST = ("sacks", "fum_rec", "def_int", "def_td", "points_allowed", "pass_yds_allowed", "rush_yds_allowed", "safeties",
           "kick_ret_td")
FFT_TEAM_ALIAS = {"LAR": "LA", "WSH": "WAS", "JAC": "JAX", "OAK": "LV", "SD": "LAC", "STL": "LA", "ARZ": "ARI", "HST": "HOU",
                  "BLT": "BAL", "CLV": "CLE", "SL": "LA", "KCC": "KC", "GBP": "GB", "NEP": "NE", "NOS": "NO", "SFO": "SF",
                  "TBB": "TB", "LVR": "LV"}


# ------------------------------------------------------------------ wikitext helpers
def _split_top(s: str, sep: str = "|") -> list[str]:
    out, cur, brace, brack, i = [], [], 0, 0, 0
    while i < len(s):
        two = s[i:i + 2]
        if two == "{{":
            brace += 1
            cur.append(two)
            i += 2
            continue
        if two == "}}" and brace:
            brace -= 1
            cur.append(two)
            i += 2
            continue
        if two == "[[":
            brack += 1
            cur.append(two)
            i += 2
            continue
        if two == "]]" and brack:
            brack -= 1
            cur.append(two)
            i += 2
            continue
        if s[i] == sep and not brace and not brack:
            out.append("".join(cur))
            cur = []
            i += 1
            continue
        cur.append(s[i])
        i += 1
    out.append("".join(cur))
    return out


def parse_template_body(body: str):
    pieces = _split_top(body)
    name, params, pos = pieces[0].strip(), {}, 1
    for pc in pieces[1:]:
        m = re.match(r"\s*([^=\{\}\[\]\|<]+?)\s*=(.*)$", pc, re.S)
        if m:
            params[m.group(1).strip()] = m.group(2).strip()
        else:
            params[str(pos)] = pc.strip()
            pos += 1
    return name, params


def find_templates(wt: str):
    """Top-level templates in a wikitext string: yields (name, params)."""
    i, n = 0, len(wt or "")
    while i < n:
        j = wt.find("{{", i)
        if j < 0:
            return
        depth, k = 0, j
        while k < n:
            if wt.startswith("{{", k):
                depth += 1
                k += 2
                continue
            if wt.startswith("}}", k):
                depth -= 1
                k += 2
                if depth == 0:
                    break
                continue
            k += 1
        yield parse_template_body(wt[j + 2:k - 2])
        i = k


_DROP_TPL = ("flag", "efn", "refn", "sfn", "cite", "ref", "color box", "notetag", "dagger", "double-dagger", "clear",
             "citation", "update", "as of", "#tag")


def _tpl_text(m) -> str:
    name, p = parse_template_body(m.group(1))
    low = name.lower().strip()
    pos = [p[k] for k in sorted((k for k in p if k.isdigit()), key=int)]
    if low in ("convert", "cvt"):
        return " ".join(pos[:2])
    if low == "nbsp":
        return " "
    if low in ("snd", "spaced ndash"):
        return " – "
    if low in ("ndash", "mdash", "–"):
        return "–"
    if low.startswith(_DROP_TPL):
        return ""
    if low == "sortname":
        return " ".join(pos[:2])
    return pos[0] if pos else ""


def clean(wt: str | None) -> str:
    if not wt:
        return ""
    s = re.sub(r"<!--.*?-->", "", wt, flags=re.S)
    s = re.sub(r"<ref[^>]*/>", "", s)
    s = re.sub(r"<ref[^>]*>.*?</ref>", "", s, flags=re.S)
    for _ in range(8):
        s2 = re.sub(r"\{\{((?:(?!\{\{|\}\}).)*)\}\}", _tpl_text, s, flags=re.S)
        if s2 == s:
            break
        s = s2
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\[https?://\S+\s+([^\]]*)\]", r"\1", s)
    s = re.sub(r"\[https?://\S+\]", "", s)
    s = re.sub(r"<br\s*/?>", "; ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = s.replace("'''", "").replace("''", "")
    s = _html.unescape(s).replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip()          # one line per value: no embedded newlines in the CSVs


_SKIP_LINK = ("rivalry", "Bowl", "Classic", "_Game", " Game", "Stadium", "Cup", "Series", "Field", "Trophy", "Battle",
              "Dome", "Park", "Center", "Centre", "NCAA", "Division", "FCS", "FBS", "Conference", "conference", "List of",
              "Homecoming", "College GameDay", "Coaches Poll", "AP Poll")


def first_link(wt: str) -> str | None:
    for target in re.findall(r"\[\[([^\]|#]+)", wt or ""):
        if not any(w in target for w in _SKIP_LINK):
            return target.strip()
    return None


def team_key(title_or_text: str) -> str:
    t = urllib.parse.unquote(title_or_text or "").replace("_", " ").strip()
    t = re.sub(r"^\d{4}(–\d{2,4})?\s+", "", t)
    t = re.sub(r"\s+(football team|football|season|team)$", "", t)
    t = re.sub(r"\s*\((?:FCS|FBS|D-?II|D-?III|NAIA|Division [IV]+|[A-Z]{2,5}|\d{4}[^)]*|[^)]*football[^)]*)\)", "", t)
    t = re.sub(r"^(?:No\.|#)\s*\d+\s+", "", t)
    return re.sub(r"\s+", " ", t).strip(" *†‡§#^")


def parse_date(text: str, season: int, fall: bool) -> str:
    text = clean(text) if "{{" in (text or "") or "[[" in (text or "") else (text or "")
    m = None
    for cand in re.finditer(r"([A-Za-z]{3,9})\.?\s+(\d{1,2})(?![\d:.])(?:,?\s+(\d{4}))?", text):
        if cand.group(1)[:3].lower() in MONTHS:
            m = cand
            break
    if re.search(r"\b\d{1,2}\.\s*[A-Za-z]{3,9}", text) or m is None:
        e = re.search(r"(\d{1,2})\.?\s+([A-Za-z]{3,9})\.?(?:,?\s+(\d{4}))?", text)     # European order: "3. June"
        if e and e.group(2)[:3].lower() in MONTHS:
            mon, day = MONTHS[e.group(2)[:3].lower()], int(e.group(1))
            year = int(e.group(3)) if e.group(3) else (season + 1 if fall and mon <= 2 else season)
            try:
                return _date(year, mon, day).isoformat()
            except ValueError:
                return ""
        m2 = re.search(r"(\d{4})-(\d{2})-(\d{2})", text)
        return m2.group(0) if m2 else ""
    mon, day = MONTHS[m.group(1)[:3].lower()], int(m.group(2))
    year = int(m.group(3)) if m.group(3) else (season + 1 if fall and mon <= 2 else season)
    try:
        return _date(year, mon, day).isoformat()
    except ValueError:
        return ""


def _int(s) -> str:
    m = re.search(r"-?\d[\d,]*", str(s or ""))
    return m.group(0).replace(",", "") if m else ""


def weather_fields(text: str) -> tuple[str, str]:
    t = re.search(r"(-?\d+)\s*°?\s*F\b", text)
    w = re.search(r"(\d+)\s*mph", text)
    return (t.group(1) if t else "", w.group(1) if w else "")


# ------------------------------------------------------------------ HTML helpers
def soup_of(raw: bytes):
    from bs4 import BeautifulSoup
    return BeautifulSoup(raw, "lxml")


def iter_templates(soup):
    """(name, params{key: wikitext}, element) for every template recorded in Parsoid's data-mw, in document order."""
    for el in soup.find_all(attrs={"data-mw": True}):
        try:
            d = json.loads(el["data-mw"])
        except (ValueError, TypeError):
            continue
        for p in d.get("parts", []) or []:
            if isinstance(p, dict) and "template" in p:
                t = p["template"]
                name = (t.get("target", {}).get("wt") or "").strip()
                yield name, {k: (v.get("wt") or "") for k, v in (t.get("params") or {}).items()}, el


def grid(table) -> list[list]:
    rows, pending = [], {}
    for tr in table.find_all("tr"):
        if tr.find_parent("table") is not table:
            continue
        cells = tr.find_all(["th", "td"], recursive=False)
        row, col, ci = [], 0, 0
        while ci < len(cells) or any(c >= col for c in pending):
            if col in pending:
                rem, cell = pending[col]
                row.append(cell)
                if rem <= 1:
                    del pending[col]
                else:
                    pending[col] = (rem - 1, cell)
                col += 1
                continue
            if ci >= len(cells):
                row.append(None)
                col += 1
                continue
            cell = cells[ci]
            ci += 1
            rs = int(_int(cell.get("rowspan", "1")) or 1)
            cs = min(int(_int(cell.get("colspan", "1")) or 1), 30)
            for _ in range(cs):
                row.append(cell)
                if rs > 1:
                    pending[col] = (rs - 1, cell)
                col += 1
        rows.append(row)
    return rows


def ctext(cell) -> str:
    if cell is None:
        return ""
    for sup in cell.find_all("sup", class_="reference"):
        sup.extract()
    return re.sub(r"\s+", " ", cell.get_text(" ", strip=True).replace("\xa0", " ")).strip()


def section_of(el) -> str:
    h2, h3 = el.find_previous("h2"), el.find_previous("h3")
    t = h2.get_text(" ", strip=True).lower() if h2 else ""
    if h3 is not None and (h2 is None or h2 in h3.find_all_previous("h2")):
        t += " " + h3.get_text(" ", strip=True).lower()
    if "preseason" in t or "exhibition" in t:
        return "PRE"
    if "post" in t or "playoff" in t or "championship" in t or "final" in t:
        return "POST"
    return "REG"


def cell_link_key(cell) -> str | None:
    if cell is None:
        return None
    for a in cell.find_all("a", href=True):
        t = wiki_title(a["href"])
        if t and not any(w.replace(" ", "_") in t for w in _SKIP_LINK):
            return team_key(t)
    return None


RESULT_RE = re.compile(r"\b([WLT])\s*(\d+)\s*[–\-−]\s*(\d+)\s*(\(?\s*(\d?)\s*OT\)?)?", re.I)


# ------------------------------------------------------------------ team-season page
INFOBOX_ROLES = (("head_coach", "Head coach"), ("coach", "Head coach"), ("interim_coach", "Interim head coach"),
                 ("off_coach", "Offensive coordinator"), ("def_coach", "Defensive coordinator"),
                 ("cooff_coach1", "Co-offensive coordinator"), ("cooff_coach2", "Co-offensive coordinator"),
                 ("codef_coach1", "Co-defensive coordinator"), ("codef_coach2", "Co-defensive coordinator"),
                 ("st_coach", "Special teams coordinator"), ("general_manager", "General manager"))


def _role_lines(text: str):
    for line in text.split("\n"):
        m = re.match(r"\*\s*(.+?)\s+[–—-]\s+(.+)$", line.strip())
        if m:
            yield clean(m.group(1)), clean(m.group(2))


def parse_team_page(title: str, raw: bytes, group: str, season: int) -> dict:
    soup = soup_of(raw)
    url = WIKI + title
    own = team_key(title)
    fall = group in FALL
    res = dict(own=own, url=url, schedule=[], boxes=[], coaches=[], roster=[], infobox={})
    box_els = []
    for name, p, el in iter_templates(soup):
        low = name.lower()
        if low.startswith("infobox"):
            res["infobox"] = {k: clean(v) for k, v in p.items() if k in ("record", "conf_record", "division_place", "stadium", "conference", "playoffs")}
            for key, role in INFOBOX_ROLES:
                for nm in re.split(r";\s*", clean(p.get(key, ""))):
                    nm = re.sub(r"\s*\(.*?\)\s*", " ", nm).strip(" ,")
                    if nm and len(nm) < 60:
                        res["coaches"].append(dict(role=role, name=nm))
        elif low == "cfb schedule":
            for k in sorted((k for k in p if k.isdigit()), key=int):
                for n2, e in find_templates(p[k]):
                    if n2.lower().startswith("cfb schedule entry"):
                        res["schedule"].append(cfb_entry(e, season))
        elif low == "americanfootballbox":
            b = parse_box(p, season, fall)
            b["section"] = section_of(el)
            res["boxes"].append(b)
            box_els.append((el, b))
        elif "staff" in low and "roster" not in low:
            for k, v in p.items():
                if k.lower() in ("year", "teamname", "team"):
                    continue
                for role, nm in _role_lines(v):
                    res["coaches"].append(dict(role=role, name=nm))
        elif re.match(r"(nfl|ufl|xfl|usfl)( final)? roster", low):
            for k, v in p.items():
                kl = k.lower()
                if kl in ("year", "teamname", "active", "inactive", "exempt", "ps", "ps-exempt", "team", "name"):
                    continue
                section = "practice squad" if kl.startswith(("ps", "practice")) else (
                    "reserve" if any(w in kl for w in ("reserve", "injured", "suspended", "inactive", "exempt", "unsigned", "rookie list")) else "active")
                for line in v.split("\n"):
                    for n3, pp in find_templates(line):
                        if n3.lower().endswith("player"):
                            after = clean(re.sub(r"\{\{.*?\}\}", "", line)).strip()
                            res["roster"].append(dict(number=clean(pp.get("1", "")).strip(), player=clean(pp.get("2", "")),
                                                      position=after[:12], position_group=k,
                                                      class_or_status="rookie" if pp.get("rookie") else "", nationality="",
                                                      roster_section=section))
        elif low.startswith("american football roster/header"):
            for k in ("offensive_players", "defensive_players", "special_teams_players"):
                for n3, pp in find_templates(p.get(k, "")):
                    if n3.lower().startswith("american football roster/player"):
                        res["roster"].append(dict(number=clean(pp.get("num", "")),
                                                  player=(clean(pp.get("first", "")) + " " + clean(pp.get("last", ""))).strip(),
                                                  position=clean(pp.get("pos", "")), position_group=k.replace("_players", ""),
                                                  class_or_status=clean(pp.get("class", "")), nationality="", roster_section="active"))
        elif low.startswith("american football roster/footer"):
            for nm in re.findall(r"\*\s*(.+)", p.get("head_coach", "")):
                res["coaches"].append(dict(role="Head coach", name=clean(nm)))
            for nm, role in _role_lines(p.get("asst_coach", "")):
                res["coaches"].append(dict(role=role, name=nm))
        elif low == "cfl player":
            grp = el.find_previous("b")
            res["roster"].append(dict(number=clean(p.get("1", "")), player=clean(p.get("3", "")), position="",
                                      position_group=grp.get_text(" ", strip=True) if grp else "", class_or_status="",
                                      nationality={"I": "American", "N": "National", "G": "Global"}.get(p.get("2", "").strip(), p.get("2", "")),
                                      roster_section="active"))
    # tables following a game box: college team statistics and leaders
    for i, (el, b) in enumerate(box_els):
        stop = box_els[i + 1][0] if i + 1 < len(box_els) else None
        b["stats"], b["leaders_tbl"] = [], []
        for t in el.find_all_next(["table", "h2", "h3", "h4"]):
            if t is stop or t.name in ("h2", "h3", "h4"):
                break
            if t.name != "table" or t is el or el in t.parents:
                continue
            g_ = grid(t)
            if not g_ or not g_[0]:
                continue
            head = [ctext(c) for c in g_[0]]
            if head and head[0].lower().startswith("statistic"):
                b["stats"] = [[ctext(c) for c in r] for r in g_]
            elif [h.lower() for h in head[:3]] == ["team", "category", "player"]:
                b["leaders_tbl"] = [[ctext(c) for c in r] for r in g_[1:]]
    if not res["schedule"]:
        res["schedule"] = html_schedule(soup, season, fall)
    if not any(c["role"] not in ("Head coach", "General manager") for c in res["coaches"]):
        for h in soup.find_all(["h2", "h3"]):
            if re.search(r"staff", h.get_text(" ", strip=True), re.I):
                t = h.find_next("table")
                if t is None:
                    continue
                text = t.get_text("\n", strip=True).replace("\n–", " –").replace("–\n", "– ")
                for line in text.split("\n"):
                    m = re.match(r"(.{3,80}?)\s+[–—]\s+(.{3,60})$", line)
                    if m:
                        res["coaches"].append(dict(role=m.group(1).strip(), name=m.group(2).strip()))
                break
    return res


def cfb_entry(e: dict, season: int) -> dict:
    wl = clean(e.get("w/l", "")).lower()[:1]
    score = clean(e.get("score", ""))
    m = re.search(r"(\d+)\s*[–\-−]\s*(\d+)", score)
    ot = clean(e.get("ot", "") or e.get("overtime", ""))
    opp_link = first_link(e.get("opponent", ""))
    opp_text = team_key(re.sub(r"<.*?>", "", clean(e.get("opponent", ""))))
    away = clean(e.get("away", "")).lower().startswith("y")
    neutral = clean(e.get("neutral", "")).lower().startswith("y")
    wl = {"w": "W", "v": "W", "l": "L", "t": "T"}.get(wl, "")     # the template also writes a win as "v"
    return dict(date=parse_date(e.get("date", ""), season, True), time=clean(e.get("time", "")), result=wl,
                own_score=m.group(1) if m else "", opp_score=m.group(2) if m else "",
                overtime=(ot if ot.isdigit() else "1") if ot else ("1" if re.search(r"OT", score) else "0"),
                opp_key=team_key(opp_link) if opp_link else opp_text, opp_text=opp_text, linked=bool(opp_link),
                site="neutral" if neutral else ("away" if away else "home"),
                venue=", ".join(x for x in (clean(e.get("site_stadium", "") or e.get("stadium", "")),
                                            clean(e.get("site_cityst", "") or e.get("cityst", ""))) if x),
                attendance=_int(clean(e.get("attend", ""))), tv=clean(e.get("tv", "")), note=clean(e.get("gamename", "")),
                week="", section="REG")


def html_schedule(soup, season: int, fall: bool) -> list[dict]:
    out = []
    for t in soup.select("table.wikitable"):
        g_ = grid(t)
        if len(g_) < 2:
            continue
        nhead = 0
        while nhead < len(g_) and all(c is None or c.name == "th" for c in g_[nhead]):
            nhead += 1
        nhead = max(nhead, 1)                 # some tables write their header row with <td> cells
        width = max(len(r) for r in g_)
        labels = []
        for ci in range(width):
            parts = []
            for r in g_[:nhead]:
                if ci < len(r) and r[ci] is not None:
                    tx = ctext(r[ci])
                    if tx and tx not in parts:
                        parts.append(tx)
            labels.append(" ".join(parts).lower())

        def col(words, exclude=()):
            for ci, lab in enumerate(labels):
                if any(w in lab for w in words) and not any(x in lab for x in exclude):
                    return ci
            return None
        c_opp, c_res = col(("opponent",)), col(("result", "score"), exclude=("record",))
        if c_opp is None or c_res is None:
            continue
        c_date, c_week = col(("date",)), col(("week", "game"))
        c_venue, c_att = col(("venue", "site", "stadium", "location")), col(("attendance",))
        c_time, c_tv = col(("time", "kickoff")), col(("tv", "network"))
        sec = section_of(t)
        for r in g_[nhead:]:
            def cx(ci):
                return ctext(r[ci]) if ci is not None and ci < len(r) else ""
            rowtext = " ".join(ctext(c) for c in r if c is not None)
            m = RESULT_RE.search(cx(c_res))
            opp_t = cx(c_opp)
            if not m or not opp_t or re.search(r"\bbye\b", rowtext, re.I):
                continue
            site = "away" if re.match(r"(at|@)\s", opp_t) else "home"
            if re.match(r"vs\.?\s", opp_t, re.I) and c_venue is not None and "neutral" in cx(c_venue).lower():
                site = "neutral"
            opp_clean = team_key(re.sub(r"^(at|vs\.?|@)\s+", "", opp_t, flags=re.I))
            out.append(dict(date=parse_date(cx(c_date), season, fall), time=cx(c_time), result=m.group(1).upper(),
                            own_score=m.group(2), opp_score=m.group(3),
                            overtime=(m.group(5) or "1") if m.group(4) else "0",
                            opp_key=cell_link_key(r[c_opp]) or opp_clean, opp_text=opp_clean, site=site,
                            linked=cell_link_key(r[c_opp]) is not None,
                            venue=cx(c_venue), attendance=_int(cx(c_att)), tv=cx(c_tv), note="", week=cx(c_week), section=sec))
    return out


def parse_box(p: dict, season: int, fall: bool) -> dict:
    def q(prefix):
        vals = {}
        for k, v in p.items():
            m = re.fullmatch(prefix + r"(\d|OT\d?)", k)
            if m:
                vals[m.group(1)] = _int(clean(v))
        return vals
    weather = clean(p.get("weather", ""))
    temp, wind = weather_fields(weather)
    return dict(title=clean(p.get("title", "")), date=parse_date(p.get("date", ""), season, fall), time=clean(p.get("time", "")),
                road=team_key(re.sub(r"\(.*?\)", "", clean(p.get("road", "")))),
                home=team_key(re.sub(r"\(.*?\)", "", clean(p.get("home", "")))),
                rq=q("R"), hq=q("H"), stadium=clean(p.get("stadium", "")), attendance=_int(clean(p.get("attendance", ""))),
                weather=weather, temp=temp, wind=wind, referee=clean(p.get("referee", "")), tv=clean(p.get("TV", "")),
                scoring=p.get("scoring", ""), leaders=p.get("stats", ""))


def _sum(qs: dict):
    vals = [int(v) for v in qs.values() if v not in ("", None)]
    return sum(vals) if vals else None


def scoring_plays(wt: str) -> list[dict]:
    out, period = [], ""
    for line in (wt or "").split("\n"):
        txt = clean(line).strip()
        if not txt:
            continue
        if not line.lstrip().startswith("*"):
            if re.search(r"quarter|overtime|half|\bOT\b", txt, re.I):
                period = txt.strip(": ")
            continue
        body = txt.lstrip("* ").strip()
        clock = ""
        mc = re.match(r"\((\d{1,2}:\d{2})\)\s*", body)
        if mc:
            clock, body = mc.group(1), body[mc.end():]
        mt = re.match(r"(.{1,40}?)\s+[–—-]\s+(.*)$", body)
        team, desc = (mt.group(1), mt.group(2)) if mt else ("", body)
        if not clock:
            mc2 = re.search(r",\s*(\d{0,2}:\d{2})\.", desc)
            clock = mc2.group(1) if mc2 else ""
        md = re.search(r"Drive:\s*(\d+)\s*plays?,\s*(-?\d+)\s*yards?,\s*(\d*:\d{2})", desc)
        ms = re.search(r"([A-Z][\w.'&-]*(?:\s[A-Z][\w.'&-]*){0,3}|Tied)\s+(\d+)\s*[–-]\s*(\d+)", desc.split("Drive:")[0][-60:] + " " + (desc.split(";")[-1] if ";" in desc else ""))
        low = desc.lower()
        ptype = ("safety" if "safety" in low else "field goal" if "field goal" in low else
                 "interception return" if "interception return" in low else "fumble return" if "fumble return" in low else
                 "punt return" if "punt return" in low else "kickoff return" if "kick" in low and "return" in low else
                 "pass" if " pass from " in low else "rush" if re.search(r"\b(run|rush)\b", low) else
                 "two-point" if "two-point" in low or "2-point" in low else "other")
        out.append(dict(period=period, team=team.strip(), clock=clock, play_type=ptype, description=desc[:400],
                        drive_plays=md.group(1) if md else "", drive_yards=md.group(2) if md else "",
                        drive_time=md.group(3) if md else "",
                        score_after=f"{ms.group(1)} {ms.group(2)}–{ms.group(3)}" if ms else ""))
    return out


def parse_statline(category: str, text: str) -> dict:
    t = text.lower()
    out = dict(comp="", att="", yards="", td="", int="", carries="", receptions="")
    if category.startswith("pass"):
        m = re.search(r"(\d+)\s*/\s*(\d+)", t) or re.search(r"(\d+)\s*(?:of|-|–)\s*(\d+)", t)
        if m:
            out["comp"], out["att"] = m.group(1), m.group(2)
        m = re.search(r"(\d+)?\s*(?:int|interceptions?)\b", t)
        out["int"] = (m.group(1) or "1") if m else "0"
    m = re.search(r"(-?\d+)\s*(?:yards|yds|yd)", t)
    out["yards"] = m.group(1) if m else ""
    m = re.search(r"(\d+)?\s*(?:td|tds|touchdowns?)\b", t)
    out["td"] = (m.group(1) or "1") if m else "0"
    if category.startswith("rush"):
        m = re.search(r"(\d+)\s*(?:rushes|carries|rush|car|att)", t)
        out["carries"] = m.group(1) if m else ""
    if category.startswith("rec"):
        m = re.search(r"(\d+)\s*(?:receptions|catches|rec)", t)
        out["receptions"] = m.group(1) if m else ""
    return out


CATEGORY = {"passer": "passing", "passers": "passing", "rusher": "rushing", "rushers": "rushing", "receiver": "receiving",
            "receivers": "receiving", "tackler": "tackles", "tacklers": "tackles", "tackling": "tackles"}


def box_leaders(b: dict) -> list[dict]:
    out = _box_leaders(b)
    for r in out:
        r["category"] = CATEGORY.get(r["category"], r["category"]) or "unlabelled"
    return out


def _box_leaders(b: dict) -> list[dict]:
    out, cat = [], ""
    for line in (b.get("leaders") or "").split("\n"):
        txt = clean(line)
        if not txt:
            continue
        if not line.lstrip().startswith("*"):
            m = re.search(r"top\s+(\w+)", txt, re.I)
            if m:
                cat = {"passers": "passing", "rushers": "rushing", "receivers": "receiving", "tacklers": "tackles"}.get(m.group(1).lower(), m.group(1).lower())
            continue
        parts = re.split(r"\s+[–—-]\s+", txt.lstrip("* "), maxsplit=2)
        if len(parts) == 3:
            team, player, stat = parts
            out.append(dict(team=team, category=cat, player=player, stat_text=stat, **parse_statline(cat, stat)))
    team = ""
    for row in b.get("leaders_tbl") or []:
        if len(row) >= 4:
            team = row[0] or team
            cat = row[1].lower()
            out.append(dict(team=team, category=cat, player=row[2], stat_text=row[3], **parse_statline(cat, row[3])))
    return out


STAT_NAMES = {
    "first downs": ["first_downs"], "total yards": ["total_yards"], "total offense": ["total_yards"],
    "rushing yards": ["rush_yds"], "rushes–yards": ["rush_att", "rush_yds"], "rushing: att–yds": ["rush_att", "rush_yds"],
    "rushing: att–yards": ["rush_att", "rush_yds"], "rushes–yards–td": ["rush_att", "rush_yds", "rush_td"],
    "passing yards": ["pass_yds"], "net passing yards": ["pass_yds"], "net yards passing": ["pass_yds"],
    "passing: comp–att–int": ["pass_comp", "pass_att", "pass_int"], "comp–att–int": ["pass_comp", "pass_att", "pass_int"],
    "passing: comp–att–yds": ["pass_comp", "pass_att", "pass_yds"], "time of possession": ["time_of_possession"],
    "turnovers": ["turnovers"], "penalties–yards": ["penalties", "penalty_yds"], "penalties": ["penalties"],
    "fumbles–lost": ["fumbles", "fumbles_lost"], "punts–yards": ["punts", "punt_yds"], "punts–average": ["punts", "punt_avg"],
    "3rd down efficiency": ["third_down_conv", "third_down_att"], "third down efficiency": ["third_down_conv", "third_down_att"],
    "third down conversions": ["third_down_conv", "third_down_att"], "3rd down conversions": ["third_down_conv", "third_down_att"],
    "4th down efficiency": ["fourth_down_conv", "fourth_down_att"], "fourth down efficiency": ["fourth_down_conv", "fourth_down_att"],
    "4th down conversions": ["fourth_down_conv", "fourth_down_att"], "sacks–yards": ["sacks", "sack_yds"],
    "sacks–yards lost": ["sacks", "sack_yds"], "red zone": ["red_zone_scores", "red_zone_trips"],
    "red zone efficiency": ["red_zone_scores", "red_zone_trips"], "interceptions thrown": ["pass_int"],
    "fumbles lost": ["fumbles_lost"], "total plays": ["plays"], "yards per play": ["yards_per_play"],
    "rushing attempts": ["rush_att"], "yards per rush": ["yards_per_rush"], "yards per pass": ["yards_per_pass"],
    "interceptions": ["pass_int"], "sacks": ["sacks"], "plays–yards": ["plays", "total_yards"],
    "passing: comp–att–yds–td–int": ["pass_comp", "pass_att", "pass_yds", "pass_td", "pass_int"],
    "comp–att–yds": ["pass_comp", "pass_att", "pass_yds"], "rush–yds": ["rush_att", "rush_yds"],
    "return yards": ["return_yds"], "punt returns–yards": ["punt_returns", "punt_return_yds"],
    "kickoff returns–yards": ["kick_returns", "kick_return_yds"], "fumbles–fumbles lost": ["fumbles", "fumbles_lost"],
    "penalties–yds": ["penalties", "penalty_yds"], "third downs": ["third_down_conv", "third_down_att"],
    "fourth downs": ["fourth_down_conv", "fourth_down_att"], "3rd down conv": ["third_down_conv", "third_down_att"],
    "4th down conv": ["fourth_down_conv", "fourth_down_att"],
}


_DASH = "\\-\u2010\u2011\u2012\u2013\u2014\u2015\u2212"      # every dash-like character, escaped for a [...] class


def team_stat_rows(stats: list[list[str]]):
    """[(canonical stat, value, label, column index 0=road/1=home)] from a college 'Statistics' table."""
    out = []
    for r in stats[1:]:
        if len(r) < 3:
            continue
        label = r[0].strip()
        low = re.sub(rf"\s*[{_DASH}]\s*", "–", label.lower())
        low = re.sub(r"\s*:\s*", ": ", re.sub(r"\s+", " ", low)).strip(" :")
        names = STAT_NAMES.get(low) or STAT_NAMES.get(low.replace(": ", ":"))
        for ci in (1, 2):
            val = r[ci].strip()
            parts = re.split(rf"\s*[{_DASH}/]\s*", val) if names and len(names) > 1 else [val]
            if names and len(parts) == len(names):
                for nm, pv in zip(names, parts):
                    out.append((nm, pv, label, ci - 1))
            elif names and len(parts) == 1 and len(names) == 2 and names[1].endswith(("_yds", "yards")) and re.fullmatch(r"-?\d+", val):
                out.append((names[1], val, label, ci - 1))      # "Rushes–yards: 100" -- only the yards were written
            else:
                out.append((re.sub(r"[^a-z0-9]+", "_", low).strip("_"), val, label, ci - 1))
    return out


# ------------------------------------------------------------------ league-season page (spring leagues, ELF)
def parse_league_page(raw: bytes, season: int, fall: bool) -> dict:
    soup = soup_of(raw)
    games, coaches = [], []
    for t in soup.select("table.wikitable"):
        g_ = grid(t)
        if len(g_) < 2:
            continue
        hdr_idx = None
        for i, r in enumerate(g_[:3]):
            labs = [ctext(c).lower() for c in r]
            if any(re.match(r"(away|visitor|road)", x) for x in labs) and any(x.startswith("home") for x in labs):
                hdr_idx = i
                break
        if hdr_idx is not None:
            labs = [ctext(c).lower() for c in g_[hdr_idx]]
            ca = next(i for i, x in enumerate(labs) if re.match(r"(away|visitor|road)", x))
            ch = next(i for i, x in enumerate(labs) if x.startswith("home"))
            cd = next((i for i, x in enumerate(labs) if x.startswith("date")), None)
            cv = next((i for i, x in enumerate(labs) if re.match(r"(stadium|venue|site|location)", x)), None)
            cat = next((i for i, x in enumerate(labs) if x.startswith("attendance")), None)
            wk = t.find_previous(["h3", "h4"])
            week = re.sub(r"\[.*?\]", "", wk.get_text(" ", strip=True)) if wk else ""
            sec = "REG" if re.search(r"week|round \d", week, re.I) else section_of(t)
            for r in g_[hdr_idx + 1:]:
                if len(r) <= max(ca, ch) or r[ca] is r[ch] or r[ca] is None or r[ch] is None:
                    continue
                between = [ctext(c) for c in r[min(ca, ch) + 1:max(ca, ch)]]
                nums = [re.match(r"\d+", x).group(0) for x in between if re.fullmatch(r"\d+\s*(\(\s*\d?\s*OT\s*\))?", x)]
                if len(nums) < 2:
                    m = re.search(r"(\d+)\s*[–\-]\s*(\d+)", " ".join(between))
                    if not m:
                        continue
                    nums = [m.group(1), m.group(2)]
                a_sc, h_sc = (nums[0], nums[1]) if ca < ch else (nums[1], nums[0])
                games.append(dict(date=parse_date(ctext(r[cd]) if cd is not None and cd < len(r) else "", season, fall),
                                  away=cell_link_key(r[ca]) or team_key(ctext(r[ca])),
                                  home=cell_link_key(r[ch]) or team_key(ctext(r[ch])),
                                  away_score=a_sc, home_score=h_sc,
                                  overtime="1" if re.search(r"\bOT\b", " ".join(between)) else "0",
                                  venue=ctext(r[cv]) if cv is not None and cv < len(r) else "",
                                  attendance=_int(ctext(r[cat])) if cat is not None and cat < len(r) else "",
                                  section=sec, week=week))
        else:
            labs = [ctext(c).lower() for c in g_[0]]
            if "team" in labs and any("coach" in x for x in labs):
                ct = labs.index("team")
                cc = [i for i, x in enumerate(labs) if "coach" in x]
                for r in g_[1:]:
                    if len(r) > max(cc + [ct]) and r[ct] is not None:
                        nm = re.sub(r"\(.*?\)", "", ctext(r[cc[-1]])).strip()
                        team = cell_link_key(r[ct]) or team_key(ctext(r[ct]))
                        if nm and len(nm) < 60 and nm != ctext(r[ct]) and "division" not in nm.lower():
                            coaches.append(dict(team=team, role="Head coach", name=nm))
    return dict(games=games, coaches=coaches)


# ------------------------------------------------------------------ assembly
def _slug(s: str) -> str:
    """Accent-, case- and word-order-free key: "Panthers Wrocław" == "Wroclaw Panthers", "Féhervár" == "Fehérvár"."""
    import unicodedata
    t = unicodedata.normalize("NFKD", (s or "").replace("ł", "l").replace("Ł", "L"))
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return "".join(sorted(re.findall(r"[a-z0-9]+", t)))


def _rslug(s: str) -> str:
    """Readable id part: accents stripped, lower-case letters and digits in the original word order."""
    import unicodedata
    t = unicodedata.normalize("NFKD", (s or "").replace("ł", "l").replace("Ł", "L"))
    return re.sub(r"[^a-z0-9]+", "", "".join(c for c in t if not unicodedata.combining(c)).lower())


def canonical_names(st: "Store") -> None:
    """One display name per team key and competition-season (the most used spelling) across every table."""
    from collections import Counter
    use: dict[tuple, Counter] = {}
    for g in st.games.values():
        if g["competition"].endswith("NFL"):
            continue
        for k in ("home_team", "away_team"):
            use.setdefault((g["competition"], g["season"], _slug(g[k])), Counter())[g[k]] += 1
    best = {k: c.most_common(1)[0][0] for k, c in use.items()}
    def fix(rows, fields):
        for r in rows:
            for f in fields:
                v = r.get(f)
                if v:
                    r[f] = best.get((r["competition"], r["season"], _slug(v)), v)
    fix(st.games.values(), ("home_team", "away_team"))
    fix(st.lines, ("team",))
    fix(st.tgs, ("team", "opponent"))
    fix(st.leaders, ("team",))
    fix(st.roster, ("team",))
    fix(st.coaches, ("team",))


def _csv_rows(raw: bytes) -> list[dict]:
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))


def _nick_match(nick: str, key: str) -> bool:
    nick, key = _slug(nick), _slug(key)
    return bool(nick) and (key.endswith(nick) or nick in key)


class Store:
    """Accumulates normalized rows; one game is written once whichever team article it was first found in."""

    def __init__(self):
        self.games: dict[str, dict] = {}
        self.by_team_date: dict[tuple, str] = {}
        self.lines, self.plays, self.tgs, self.leaders, self.pgs = [], [], [], [], []
        self.roster, self.coaches, self.standings = [], [], []
        self.boxed: set[str] = set()
        self.conflicts: list[dict] = []
        self.expected: dict[tuple, int] = {}

    def add_game(self, comp, season, date, home, away, hs, as_, **extra) -> str:
        if not date or not home or not away:
            return ""
        a, b = sorted((_rslug(home), _rslug(away)))
        gid = extra.pop("game_id", None) or f"{comp.split('/')[-1].replace(' ', '')}_{date}_{a}_{b}"
        for k in ((date, _slug(home)), (date, _slug(away))):
            if k in self.by_team_date and self.by_team_date[k] in self.games and not extra.get("_force"):
                old = self.games[self.by_team_date[k]]
                if old["competition"].split("/")[-1].startswith("NCAA") == comp.split("/")[-1].startswith("NCAA"):
                    gid = self.by_team_date[k]
                    break
        extra.pop("_force", None)
        row = self.games.get(gid)
        new = dict(competition=comp, season=season, game_id=gid, date=date, home_team=home, away_team=away,
                   home_score=hs, away_score=as_, **extra)
        if row is None:
            self.games[gid] = new
        else:
            if {str(row.get("home_score")), str(row.get("away_score"))} != {str(hs), str(as_)} and hs != "" and row.get("home_score", "") != "":
                self.conflicts.append(dict(game_id=gid, first=f"{row['away_team']} {row['away_score']} @ {row['home_team']} {row['home_score']}",
                                           second=f"{away} {as_} @ {home} {hs}", second_source=extra.get("source_url", "")))
            if comp.endswith("FBS") and row["competition"].endswith("FCS"):
                row["competition"] = comp
            for k, v in new.items():
                if v not in ("", None) and row.get(k) in ("", None):
                    row[k] = v
        self.by_team_date[(date, _slug(home))] = gid
        self.by_team_date[(date, _slug(away))] = gid
        return gid

    def find(self, date: str, team: str) -> str | None:
        for d in (date,):
            gid = self.by_team_date.get((d, _slug(team)))
            if gid:
                return gid
        return None

    def add_box(self, gid: str, b: dict, url: str, road_team: str, home_team: str, week=""):
        if not gid or gid in self.boxed:
            return
        self.boxed.add(gid)
        g = self.games[gid]
        comp, season = g["competition"], g["season"]
        for side, team, qs in (("away", road_team, b["rq"]), ("home", home_team, b["hq"])):
            if qs:
                ot = sum(int(v) for k, v in qs.items() if v and k not in ("1", "2", "3", "4"))
                self.lines.append(dict(competition=comp, season=season, game_id=gid, team=team, side=side,
                                       q1=qs.get("1", ""), q2=qs.get("2", ""), q3=qs.get("3", ""), q4=qs.get("4", ""),
                                       ot=ot if any(k not in ("1", "2", "3", "4") for k in qs) else "",
                                       total=_sum(qs), source_url=url))
        for i, pl in enumerate(scoring_plays(b.get("scoring", "")), 1):
            self.plays.append(dict(competition=comp, season=season, game_id=gid, seq=i, source_url=url, **pl))
        for ld in box_leaders(b):
            t = ld.pop("team")
            team = next((x for x in (road_team, home_team) if _slug(t) and (_slug(x).startswith(_slug(t)) or _slug(t) == _slug(x))), t)
            self.leaders.append(dict(competition=comp, season=season, game_id=gid, team=team, source_url=url, **ld))
        for stat, val, label, ci in team_stat_rows(b.get("stats") or []):
            team, opp = (road_team, home_team) if ci == 0 else (home_team, road_team)
            self.tgs.append(dict(competition=comp, season=season, game_id=gid, week=week, team=team, opponent=opp, stat=stat,
                                 value=val, stat_label=label, source="wikipedia", source_url=url))
        for k, v in (("attendance", b.get("attendance")), ("weather_text", b.get("weather")), ("temp_f", b.get("temp")),
                     ("wind_mph", b.get("wind")), ("referee", b.get("referee")), ("tv", b.get("tv")), ("venue", b.get("stadium")),
                     ("time_local", b.get("time"))):
            if v and not g.get(k):
                g[k] = v


def _box_sides(b: dict, g: dict) -> tuple[str, str]:
    road, home = g["away_team"], g["home_team"]
    if _nick_match(b["home"], road) and not _nick_match(b["home"], home):
        road, home = home, road
    return road, home


GROUP_POS = {"quarterbacks": "QB", "running backs": "RB", "wide receivers": "WR", "tight ends": "TE", "kickers": "K",
             "punters": "P", "long snappers": "LS"}


def derived_team_totals(st: Store) -> int:
    """Team-game sums of fftoday player rows (passing/rushing/receiving/kicking/defense). Labelled as derived: fftoday lists
    the players it publishes per position page, so a total can miss a non-listed player (e.g. a punter's pass)."""
    sums: dict[tuple, dict] = {}
    for r in st.pgs:
        k = (r["season"], r["week"], r["game_id"], r["team"], r["opponent"])
        d = sums.setdefault(k, {})
        for f in PGS_STATS:
            v = r.get(f, "")
            if v not in ("", None):
                try:
                    d[f] = d.get(f, 0) + float(v)
                except ValueError:
                    pass
    n = 0
    for (season, week, gid, team, opp), d in sums.items():
        for f, v in sorted(d.items()):
            st.tgs.append(dict(competition=COMP["nfl"], season=season, game_id=gid, week=week, team=team, opponent=opp,
                               stat="sum_players_" + f, value=(int(v) if float(v).is_integer() else round(v, 1)),
                               stat_label="sum of fftoday player rows", source="derived:fftoday", source_url=""))
            n += 1
    return n


def build_nfl(gt: Getter, st: Store) -> dict:
    games = _csv_rows(gt.body(NFLDATA + "games.csv"))
    for r in games:
        drop = [k for k in r if k not in NFLDATA_GAME_COLS]
        for k in drop:
            r.pop(k)          # price columns never leave this function
    teams = _csv_rows(gt.body(NFLDATA + "teams.csv"))
    nick = {(int(t["season"]), t["nickname"]): t["team"] for t in teams if t["season"].isdigit()}
    full = {(int(t["season"]), t["full"]): t["team"] for t in teams if t["season"].isdigit()}
    idx_date, idx_week, expected = {}, {}, {}
    for r in games:
        if r["season"].isdigit() and int(r["season"]) in SEASONS:
            expected[int(r["season"])] = expected.get(int(r["season"]), 0) + 1
    url = NFLDATA + "games.csv"
    for r in games:
        s = int(r["season"])
        if s not in SEASONS or r["home_score"] == "":
            continue
        hs, as_ = int(r["home_score"]), int(r["away_score"])
        gid = st.add_game(COMP["nfl"], s, r["gameday"], r["home_team"], r["away_team"], r["home_score"], r["away_score"],
                          game_id=r["game_id"], _force=True, game_type="REG" if r["game_type"] == "REG" else "POST",
                          week=r["week"], time_local=r["gametime"], home_margin=hs - as_, total_points=hs + as_,
                          overtime=r["overtime"], neutral_site="1" if r["location"] == "Neutral" else "0",
                          venue=r["stadium"], roof=r["roof"], surface=r["surface"], temp_f=r["temp"], wind_mph=r["wind"],
                          away_rest=r["away_rest"], home_rest=r["home_rest"], div_game=r["div_game"],
                          away_coach=r["away_coach"], home_coach=r["home_coach"], away_qb=r["away_qb_name"],
                          home_qb=r["home_qb_name"], away_qb_id=r["away_qb_id"], home_qb_id=r["home_qb_id"],
                          referee=r["referee"], game_note=r["game_type"], source="nflverse/nfldata games.csv", source_url=url)
        idx_date[(r["gameday"], r["home_team"], r["away_team"])] = gid
        idx_week[(s, int(r["week"]), r["home_team"])] = (gid, r["away_team"])
        idx_week[(s, int(r["week"]), r["away_team"])] = (gid, r["home_team"])
    for r in _csv_rows(gt.body(NFLDATA + "standings.csv")):
        if r["season"].isdigit() and int(r["season"]) in SEASONS:
            st.standings.append(dict(competition=COMP["nfl"], source_url=NFLDATA + "standings.csv", **{k: r.get(k, "") for k in STANDINGS_COLS}))
    # Wikipedia team-season pages: quarter scores, scoring plays, leaders, attendance, roster, staff
    wiki_check = dict(matched=0, score_mismatch=0)
    for season in SEASONS:
        for title in team_article_titles(gt, "nfl", season, b""):
            raw = gt.body(WIKI + urllib.parse.quote(title, safe="_()',.-!&"))
            if raw is None:
                continue
            page = parse_team_page(title, raw, "nfl", season)
            abbr = full.get((season, page["own"].replace("_", " ")), page["own"])
            for c in page["coaches"]:
                st.coaches.append(dict(competition=COMP["nfl"], season=season, team=abbr, source_url=page["url"], **c))
            for p in page["roster"]:
                if not p["position"]:
                    p["position"] = GROUP_POS.get(p["position_group"].lower(), "")
                st.roster.append(dict(competition=COMP["nfl"], season=season, team=abbr, source_url=page["url"], **p))
            for b in page["boxes"]:
                h, a = nick.get((season, b["home"])), nick.get((season, b["road"]))
                gid = idx_date.get((b["date"], h, a))
                if not gid:
                    continue
                g = st.games[gid]
                rt, ht = _sum(b["rq"]), _sum(b["hq"])
                wiki_check["matched"] += 1
                if (rt, ht) != (int(g["away_score"]), int(g["home_score"])):
                    wiki_check["score_mismatch"] += 1
                    st.conflicts.append(dict(game_id=gid, first=f"nfldata {g['away_score']}-{g['home_score']}",
                                             second=f"wikipedia box {rt}-{ht}", second_source=page["url"]))
                st.add_box(gid, b, page["url"], a, h, week=g.get("week", ""))
    # fftoday weekly player stats
    fft = build_fftoday(gt, st, idx_week, nick)
    fft["derived_team_rows"] = derived_team_totals(st)
    st.expected.update({(COMP["nfl"], s): n for s, n in expected.items()})
    return dict(wiki_check=wiki_check, **fft)


def build_fftoday(gt: Getter, st: Store, idx_week: dict, nick: dict) -> dict:
    unmatched, n = 0, 0
    for season in SEASONS:
        raw1 = gt.body(fftoday_url(season, 1, 10))
        if raw1 is None:
            continue
        weeks = sorted(set(re.findall(rf"Season={season}&(?:amp;)?GameWeek=(\d+)&(?:amp;)?PosID=10", raw1.decode("utf-8", "replace"))), key=int)
        for week in weeks:
            nfl_week = int(week) - 2 if int(week) > 20 else int(week)
            for pos in FFT_POS:
                first = gt.body(fftoday_url(season, week, pos))
                if first is None:
                    continue
                urls = [fftoday_url(season, week, pos)] + [fftoday_url(season, week, pos, p) for p in fftoday_pages(first, season, week, pos) if p >= 1]
                seen = set()
                for u in urls:
                    body = gt.body(u)
                    if body is None:
                        continue
                    for tr in soup_of(body).find_all("tr"):
                        if tr.find("table"):
                            continue
                        tds = tr.find_all("td")
                        if len(tds) < 6:
                            continue
                        name = tds[0].get_text(" ", strip=True)
                        m = re.match(r"\d+\.\s+(.+)$", name)
                        if not m:
                            continue
                        vals = [td.get_text(" ", strip=True) for td in tds]
                        if pos == 99:
                            team = nick.get((season, m.group(1)), m.group(1))
                            stats = vals[2:2 + len(FFT_DST)]
                            key = (team, "DST")
                            if key in seen:
                                continue
                            seen.add(key)
                            gm = idx_week.get((season, nfl_week, team))
                            if not gm:
                                unmatched += 1
                                continue
                            for nm, v in zip(FFT_DST, stats):
                                if nm.endswith("allowed") and nm.startswith(("pass", "rush")):
                                    v = v.split(".")[0] if v.endswith(".0") else v
                                st.tgs.append(dict(competition=COMP["nfl"], season=season, game_id=gm[0], week=nfl_week, team=team,
                                                   opponent=gm[1], stat="dst_" + nm, value=v, stat_label="fftoday DEF/ST " + nm,
                                                   source="fftoday", source_url=u))
                            continue
                        link = tds[0].find("a", href=True)
                        pid = re.search(r"/players/(\d+)/", link["href"]).group(1) if link and "/players/" in link["href"] else ""
                        team = FFT_TEAM_ALIAS.get(vals[1], vals[1])
                        key = (pid or m.group(1), team)
                        if key in seen:
                            continue
                        seen.add(key)
                        gm = idx_week.get((season, nfl_week, team))
                        if not gm:
                            unmatched += 1
                            continue
                        row = dict(competition=COMP["nfl"], season=season, week=nfl_week, game_id=gm[0], team=team, opponent=gm[1],
                                   player=m.group(1), fftoday_player_id=pid, pos_group=FFT_GROUP[pos], games=vals[2], source_url=u)
                        for nm, v in zip(FFT_COLS[pos], vals[3:]):
                            if nm:
                                row[nm] = v
                        st.pgs.append(row)
                        n += 1
    return dict(fftoday_rows=n, fftoday_unmatched=unmatched)


def build_team_group(gt: Getter, st: Store, group: str, comp_of=None) -> dict:
    """College and CFL: team-season articles hold every game; a game seen from both teams is stored once."""
    fall = group in FALL
    pages = 0
    parsed = []
    for season, league_title in LEAGUE_ARTICLES[group]:
        league_raw = gt.body(wiki_url(league_title))
        for title in team_article_titles(gt, group, season, league_raw):
            raw = gt.body(WIKI + urllib.parse.quote(title, safe="_()',.-!&"))
            if raw is None:
                continue
            pages += 1
            parsed.append((season, title, parse_team_page(title, raw, group, season)))
    return dict(pages=pages, parsed=parsed)


def ingest_team_pages(st: Store, parsed: list, comp_for, canonical: dict):
    for season, title, page in parsed:
        comp = comp_for(season, page["own"])
        own = page["own"]
        for c in page["coaches"]:
            st.coaches.append(dict(competition=comp, season=season, team=own, source_url=page["url"], **c))
        for p in page["roster"]:
            st.roster.append(dict(competition=comp, season=season, team=own, source_url=page["url"], **p))
        for s in page["schedule"]:
            if s["section"] == "PRE" or s["own_score"] == "" or s["result"] not in ("W", "L", "T"):
                continue
            if s.get("linked"):
                opp = canonical.get((season, s["opp_key"])) or s["opp_key"]
            else:
                opp = canonical.get((season, s["opp_text"])) or s["opp_key"]
            if s["site"] == "away":
                home, away, hs, as_ = opp, own, s["opp_score"], s["own_score"]
            else:
                home, away, hs, as_ = own, opp, s["own_score"], s["opp_score"]
            gcomp = comp if comp.endswith(("FBS", "CFL")) else comp_for(season, opp) if comp_for(season, opp).endswith("FBS") else comp
            note = s.get("note", "")
            gtype = "POST" if (s["section"] == "POST" or re.search(r"Bowl|Playoff|CFP|Semi-?Final|Quarterfinal|First Round|Second Round|NCAA Division I.*Championship|Grey Cup|Division Final", note + " " + s.get("week", ""), re.I)) else "REG"
            st.add_game(gcomp, season, s["date"], home, away, hs, as_, game_type=gtype, week=s.get("week", ""),
                        time_local=s.get("time", ""), home_margin=int(hs) - int(as_), total_points=int(hs) + int(as_),
                        overtime=s["overtime"], neutral_site="1" if s["site"] == "neutral" else "0", venue=s.get("venue", ""),
                        attendance=s.get("attendance", ""), tv=s.get("tv", ""), game_note=note, source="wikipedia",
                        source_url=page["url"])
        for b in page["boxes"]:
            gid = st.find(b["date"], own)
            if gid:
                road, home = _box_sides(b, st.games[gid])
                st.add_box(gid, b, page["url"], road, home)


def build_spring(gt: Getter, st: Store) -> dict:
    out = {}
    for season, league_title in LEAGUE_ARTICLES["spring"] + LEAGUE_ARTICLES["elf"]:
        raw = gt.body(wiki_url(league_title))
        if raw is None:
            continue
        lg = "ELF" if "European" in league_title else league_title.split()[1]
        comp = COMP.get(lg, COMP["elf"]) if lg != "ELF" else COMP["elf"]
        fall = lg == "ELF"
        page = parse_league_page(raw, season, fall)
        n = 0
        for g in page["games"]:
            if not g["date"]:
                continue
            hs, as_ = int(g["home_score"]), int(g["away_score"])
            if st.add_game(comp, season, g["date"], g["home"], g["away"], g["home_score"], g["away_score"],
                           game_type=g["section"] if g["section"] != "PRE" else "PRE", week=g["week"],
                           home_margin=hs - as_, total_points=hs + as_, overtime=g["overtime"], venue=g["venue"],
                           attendance=g["attendance"], neutral_site="", source="wikipedia", source_url=wiki_url(league_title)):
                n += 1
        for c in page["coaches"]:
            st.coaches.append(dict(competition=comp, season=season, source_url=wiki_url(league_title), **c))
        # team-season articles: boxes, rosters, staff
        for title in team_article_titles(gt, "spring" if lg != "ELF" else "elf", season, raw):
            traw = gt.body(WIKI + urllib.parse.quote(title, safe="_()',.-!&"))
            if traw is None:
                continue
            tp = parse_team_page(title, traw, "spring", season)
            own = tp["own"]
            if lg != "ELF" and not any(_slug(own) in (_slug(x["home"]), _slug(x["away"])) for x in page["games"]):
                continue          # a team article of the other league in a two-league year
            for c in tp["coaches"]:
                st.coaches.append(dict(competition=comp, season=season, team=own, source_url=tp["url"], **c))
            for p in tp["roster"]:
                st.roster.append(dict(competition=comp, season=season, team=own, source_url=tp["url"], **p))
            if lg == "ELF":     # ELF league pages miss some seasons' results: team schedules fill them (deduped)
                ingest_team_pages(st, [(season, title, dict(tp, coaches=[], roster=[], boxes=[]))], lambda s_, t_: comp, {})
            for b in tp["boxes"]:
                gid = st.find(b["date"], own)
                if gid:
                    road, home = _box_sides(b, st.games[gid])
                    st.add_box(gid, b, tp["url"], road, home)
        out[f"{lg} {season}"] = n
    return out


# ------------------------------------------------------------------ outputs
SOURCE_ATTEMPTS = [
    ("raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv", "NO_RULES_FILE", "USED: NFL games, roof/surface/temp/wind, rest, QBs, coaches, referee; price columns dropped at read"),
    ("raw.githubusercontent.com/nflverse/nfldata/master/data/standings.csv", "NO_RULES_FILE", "USED: NFL standings (computed by the author from his games file)"),
    ("raw.githubusercontent.com/nflverse/nfldata/master/data/teams.csv", "NO_RULES_FILE", "USED for names only; sportsbook id columns dropped"),
    ("raw.githubusercontent.com/nflverse/nfldata/master/data/rosters.csv|draft_picks.csv|trades.csv", "NO_DATA", "Pro-Football-Reference copies (pfr ids; PFR = RULES_UNKNOWN) and rosters end 2019: not used"),
    ("raw.githubusercontent.com/nflverse/nfldata/master/data/players.csv|coaches.csv", "NO_DATA", "404: no such file"),
    ("github.com/nflverse/nfldata/tree/master/data", "BLOCKED_FOR_AI", "directory listing blocked; files tried by name on raw.githubusercontent.com instead; api.github.com listing not used (same content another way)"),
    ("github.com/nflverse/nflverse-data/releases/download/...", "BLOCKED_FOR_AI", "player_stats, rosters, pbp, snap counts, depth charts, injuries: not fetched by any route"),
    ("github.com/nflverse/nflfastR-data (in-tree pbp)", "TERMS_REFUSED", "copy of the NFL game feed; nfl.com terms bar systematic retrieval/compilation -> mirror not used; README says data moved to releases"),
    ("github.com/sportsdataverse/cfbfastR-data", "TERMS_REFUSED", "README: ESPN- and CFBD-derived (ESPN BLOCKED_FOR_AI, CFBD key-gated) -> mirror not used"),
    ("api.collegefootballdata.com", "LOGIN_OR_KEY", "API key required"),
    ("www.pro-football-reference.com", "RULES_UNKNOWN", "robots 403"),
    ("www.sports-reference.com/cfb/", "RULES_UNKNOWN", "robots 403"),
    ("www.espn.com/nfl/", "BLOCKED_FOR_AI", "anthropic-ai;GPTBot;ChatGPT-User"),
    ("www.nfl.com/stats/, /games/, /injuries/ (+ operations.nfl.com, static.www.nfl.com game books)", "TERMS_REFUSED", "robots allow; https://www.nfl.com/legal/terms/ s.1.3: 'Systematic retrieval of data ... to create or compile ... a collection, compilation, database ... is prohibited'"),
    ("www.foxsports.com box scores", "TERMS_REFUSED", "robots allow; https://www.foxsports.com/terms-of-use: personal non-commercial only, no scrape/download/data mining of Content"),
    ("api.foxsports.com (bifrost)", "BLOCKED_FOR_AI", "lead audit"),
    ("www.statmuse.com/nfl", "TERMS_REFUSED", "robots allow; https://www.statmuse.com/terms 1.2(iii),(vi),(xvi): no automated scraping or systematic compilation"),
    ("www.cfl.ca (schedule, stats)", "TERMS_REFUSED", "robots allow; https://www.cfl.ca/terms-of-use/: systematic retrieval to compile a database prohibited"),
    ("api.cfl.ca", "LOGIN_OR_KEY", "robots unreachable (URLError) and the CFL API needs a key"),
    ("www.cfldb.ca", "BLOCKED_FOR_AI", "all eight agents"),
    ("www.tsn.ca/cfl", "BLOCKED_FOR_AI", "Claude-Web;anthropic-ai;GPTBot;OAI-SearchBot;ChatGPT-User"),
    ("www.teamrankings.com/nfl/", "TERMS_REFUSED", "https://www.teamrankings.com/terms-of-service/: no reproduce/store; no access except through its interface"),
    ("www.ourlads.com/nfldepthcharts/", "TERMS_REFUSED", "https://www.ourlads.com/tc/: 'Automated Access and Scraping Prohibited' (depth charts unavailable)"),
    ("www.nflweather.com", "NO_DATA", "terms allow reuse with attribution, but it publishes pre-game forecasts, not observed game weather; nfldata temp/wind used instead"),
    ("www.fftoday.com/stats/playerstats.php", "ALLOWED", "USED: weekly NFL player stats (QB/RB/WR/TE/K/DL/LB/DB) and team DEF/ST; no terms page exists (about/privacy read: no restriction); fantasy points dropped"),
    ("en.wikipedia.org/wiki/ (team-season and league-season articles)", "ALLOWED", "USED: CC BY-SA 4.0 (https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use); /w/api.php not used"),
    ("www.masseyratings.com/scores.php", "BLOCKED_FOR_AI", "all eight agents"),
    ("prwolfe.bol.ucla.edu/cfootball/scores.htm", "RULES_UNKNOWN", "robots unreachable (URLError)"),
    ("www.ncaa.com/scoreboard/football/fbs", "BLOCKED_FOR_AI", "ClaudeBot;Claude-Web;anthropic-ai;GPTBot;ChatGPT-User"),
    ("stats.ncaa.org", "RULES_UNKNOWN", "robots 403"),
    ("www.cfbstats.com", "RULES_UNKNOWN", "robots unreachable (URLError)"),
    ("www.cbssports.com/nfl/scoreboard/", "BLOCKED_FOR_AI", "GPTBot"),
    ("www.footballdb.com", "BLOCKED_FOR_AI", "ClaudeBot;Claude-Web;anthropic-ai;GPTBot"),
    ("nflsavant.com", "BLOCKED_FOR_AI", "ClaudeBot;Claude-Web;anthropic-ai;GPTBot"),
    ("www.spotrac.com/nfl/", "RULES_UNKNOWN", "robots 403"),
    ("www.thepowerrank.com", "RULES_UNKNOWN", "robots 403"),
    ("www.pfref.com", "RULES_UNKNOWN", "robots 403"),
    ("www.europeanleague.football", "RULES_UNKNOWN", "robots unreachable (URLError)"),
    ("www.uflstats.com", "RULES_UNKNOWN", "robots unreachable (URLError)"),
    ("www.theufl.com/stats", "TERMS_REFUSED", "robots allow, but no terms page could be read (/terms-of-use 404): unread site rules are not permission"),
    ("www.nflpenalties.com", "NO_DATA", "robots allow; no terms page found; not used this round (penalty-by-crew aggregates only) -- candidate for a later round after its rules are read"),
    ("www.footballzebras.com", "NO_DATA", "robots allow; officiating news articles, crews only in prose; not used"),
    ("www.fantasypros.com / www.rotowire.com / www.lineups.com / www.pro-football-history.com", "NO_DATA", "robots allow; not needed once fftoday covered weekly player stats; terms not read so not used"),
    ("www.covers.com", "NO_DATA", "betting-focused site; not used (no-price rule)"),
]


def coverage(st: Store, games: list[dict]) -> list[dict]:
    rows = []
    by = {}
    for g in games:
        by.setdefault((g["competition"], g["season"]), []).append(g)
    expected = {(c, s): n for (c, s), n in st.expected.items()}
    for s in SEASONS:                 # league formats (regular season + playoffs) for seasons already completed
        expected.setdefault((COMP["cfl"], s), 68 if s == 2021 else 86)
    for c, s in ((COMP["USFL"], 2022), (COMP["USFL"], 2023), (COMP["XFL"], 2023), (COMP["UFL"], 2024), (COMP["UFL"], 2025), (COMP["UFL"], 2026)):
        expected[(c, s)] = 43
    for (comp, season), gs in by.items():
        gids = {g["game_id"] for g in gs}
        def pct(field):
            return round(100 * sum(1 for g in gs if str(g.get(field, "")).strip() not in ("", "None")) / len(gs), 1)
        def share(rowlist, key="game_id"):
            have = {r[key] for r in rowlist if r["competition"] == comp and r["season"] == season}
            return round(100 * len(have & gids) / len(gids), 1)
        fields = "; ".join(f"{f}={pct(f)}%" for f in ("date", "venue", "attendance", "overtime", "temp_f", "wind_mph", "weather_text",
                                                        "roof", "surface", "referee", "home_coach", "home_qb", "home_rest", "tv"))
        rows.append(dict(competition=comp, season=season, table="GAMES", rows=len(gs), games_expected=expected.get((comp, season), ""),
                         games_found=len(gids), completeness_note="", field_completeness=fields))
        for name, lst in (("LINE_SCORES", st.lines), ("SCORING_PLAYS", st.plays), ("TEAM_GAME_STATS", st.tgs),
                          ("PLAYER_GAME_LEADERS", st.leaders), ("PLAYER_GAME_STATS", st.pgs)):
            n = sum(1 for r in lst if r["competition"] == comp and r["season"] == season)
            stats = sorted({r["stat"] for r in lst if name == "TEAM_GAME_STATS" and r["competition"] == comp and r["season"] == season})
            extra = ""
            if name == "TEAM_GAME_STATS" and stats:
                cnt = {}
                for r in lst:
                    if r["competition"] == comp and r["season"] == season:
                        cnt.setdefault(r["stat"], set()).add(r["game_id"])
                top = sorted(cnt.items(), key=lambda kv: -len(kv[1]))[:14]
                extra = "; ".join(f"{k}={round(100 * len(v & gids) / len(gids), 1)}%" for k, v in top)
            rows.append(dict(competition=comp, season=season, table=name, rows=n, games_expected="", games_found=len({r["game_id"] for r in lst if r["competition"] == comp and r["season"] == season} & gids),
                             completeness_note=f"games covered {share(lst)}%", field_completeness=extra))
        teams = {g["home_team"] for g in gs} | {g["away_team"] for g in gs}
        for name, lst in (("ROSTERS", st.roster), ("COACHES", st.coaches)):
            have = {r["team"] for r in lst if r["competition"] == comp and r["season"] == season}
            n = sum(1 for r in lst if r["competition"] == comp and r["season"] == season)
            extra = ""
            if name == "COACHES":
                def role_share(pat):
                    t = {r["team"] for r in lst if r["competition"] == comp and r["season"] == season and re.search(pat, r["role"], re.I)}
                    return len(t)
                extra = f"teams_with_head_coach={role_share(r'^(interim )?head coach')}; with_offensive_coordinator={role_share('offensive coordinator')}; with_defensive_coordinator={role_share('defensive coordinator')}"
            rows.append(dict(competition=comp, season=season, table=name, rows=n, games_expected="", games_found="",
                             completeness_note=f"teams with rows {len(have)} (teams in games incl. non-members: {len(teams)})", field_completeness=extra))
    return rows


def _split_write(out: Path, name: str, fields, rows, limit_mb=45):
    est = sum(len(",".join(str(r.get(f, "")) for f in fields)) + 1 for r in rows)
    if est < limit_mb * 1024 * 1024:
        _write(out / f"{name}.csv", fields, rows)
        return [f"{name}.csv"]
    files = []
    for season in sorted({r["season"] for r in rows}):
        part = [r for r in rows if r["season"] == season]
        _write(out / f"{name}_{season}.csv", fields, part)
        files.append(f"{name}_{season}.csv")
    return files


def build(cache: Path = CACHE, out: Path = OUT) -> dict:
    gt = Getter(cache, offline=True)
    st = Store()
    summary = {"nfl": build_nfl(gt, st)}
    # college: FBS and FCS member lists first, so a game is filed under FBS when an FBS team played it
    groups = {g: build_team_group(gt, st, g) for g in ("fbs", "fcs", "cfl")}
    members = {}
    for g in ("fbs", "fcs"):
        for season, title, page in groups[g]["parsed"]:
            members.setdefault((season, page["own"]), g)
    canonical = {}
    for (season, own) in members:
        canonical[(season, own)] = own
    by_season_prefix = {}
    for (season, own) in members:
        by_season_prefix.setdefault(season, []).append(own)
    for season, owns in by_season_prefix.items():
        for g in ("fbs", "fcs"):
            for _, _, page in [x for x in groups[g]["parsed"] if x[0] == season]:
                for s in page["schedule"]:
                    if s.get("linked"):
                        continue
                    for key in (s["opp_text"],):
                        if (season, key) in canonical or len(key) < 4:
                            continue
                        hits = [o for o in owns if o.startswith(key + " ")]
                        if len(hits) == 1:
                            canonical[(season, key)] = hits[0]

    def comp_college(season, team):
        return COMP[members.get((season, team), "fcs")]
    ingest_team_pages(st, groups["fbs"]["parsed"] + groups["fcs"]["parsed"], comp_college, canonical)
    ingest_team_pages(st, groups["cfl"]["parsed"], lambda s, t: COMP["cfl"], {})
    summary.update({g: groups[g]["pages"] for g in groups})
    summary["spring_elf"] = build_spring(gt, st)
    canonical_names(st)
    # head coach per team-season (first listed head coach in the team article) for games without a per-game coach
    hc = {}
    for c in st.coaches:
        if re.fullmatch(r"(interim )?head coach", c.get("role", "").strip(), re.I) and c.get("team"):
            hc.setdefault((c["competition"], c["season"], _slug(c["team"])), c["name"])
    hc_any = {(s_, t_): v for (c_, s_, t_), v in hc.items()}
    for g in st.games.values():
        for side in ("home", "away"):
            if not g.get(f"{side}_coach"):
                name = hc.get((g["competition"], g["season"], _slug(g[f"{side}_team"])))
                if name is None:   # FBS-vs-FCS games: the coach is filed under the team's own division
                    name = hc_any.get((g["season"], _slug(g[f"{side}_team"])))
                if name:
                    g[f"{side}_coach"] = name
    for c in st.conflicts:
        g = st.games.get(c["game_id"])
        if g is not None and "wikipedia" in g.get("source", ""):
            g["game_note"] = (g.get("game_note", "") + " | SCORE_CONFLICT: other team article says " + c["second"]).strip(" |")
    games = sorted(st.games.values(), key=lambda g: (g["competition"], g["season"], g["date"], g["game_id"]))
    for g in games:
        for k in ("home_margin", "total_points"):
            if g.get(k) in ("", None) and str(g.get("home_score", "")).isdigit() and str(g.get("away_score", "")).isdigit():
                hs, as_ = int(g["home_score"]), int(g["away_score"])
                g[k] = hs - as_ if k == "home_margin" else hs + as_
    out.mkdir(parents=True, exist_ok=True)
    written = {}
    written["GAMES"] = _split_write(out, "GAMES", GAME_FIELDS, games)
    written["LINE_SCORES"] = _split_write(out, "LINE_SCORES", LINE_FIELDS, st.lines)
    written["SCORING_PLAYS"] = _split_write(out, "SCORING_PLAYS", PLAY_FIELDS, st.plays)
    written["TEAM_GAME_STATS"] = _split_write(out, "TEAM_GAME_STATS", TGS_FIELDS, st.tgs)
    written["PLAYER_GAME_LEADERS"] = _split_write(out, "PLAYER_GAME_LEADERS", LEADER_FIELDS, st.leaders)
    written["PLAYER_GAME_STATS"] = _split_write(out, "PLAYER_GAME_STATS", PGS_FIELDS, st.pgs)
    roster = list({(r["competition"], r["season"], r["team"], r["player"], r["roster_section"]): r for r in st.roster}.values())
    coaches = list({(r["competition"], r["season"], r["team"], r["role"].lower(), r["name"]): r for r in st.coaches if r.get("team")}.values())
    written["ROSTERS"] = _split_write(out, "ROSTERS", ROSTER_FIELDS, roster)
    written["COACHES"] = _split_write(out, "COACHES", COACH_FIELDS, coaches)
    written["STANDINGS"] = _split_write(out, "STANDINGS", STAND_FIELDS, st.standings)
    players = build_players(gt, st)
    written["PLAYERS"] = _split_write(out, "PLAYERS", PLAYER_FIELDS, players)
    summary["players"] = len(players)
    summary["players_with_bio"] = sum(1 for p in players if p["source_url"])
    st.roster, st.coaches = roster, coaches
    _write(out / "COVERAGE.csv", ("competition", "season", "table", "rows", "games_expected", "games_found", "completeness_note",
                                   "field_completeness"), coverage(st, games))
    _write(out / "CHECKS_SCORE_CONFLICTS.csv", ("game_id", "first", "second", "second_source"), st.conflicts)
    _write(out / "CHECKS_SUMMARY.csv", ("check", "compared", "agree", "note"), cross_checks(st, summary["nfl"]["wiki_check"]))
    _write(out / "SOURCE_ATTEMPTS.csv", ("url_or_host", "status", "note"),
           [dict(url_or_host=a, status=b, note=c) for a, b, c in SOURCE_ATTEMPTS] + failure_rows(cache))
    receipts = []
    for p in sorted(Path(cache).glob("receipts_*.jsonl")):
        for line in p.read_text("utf-8").splitlines():
            if line.strip():
                receipts.append(json.loads(line))
    seen, uniq = set(), []
    for r in receipts:
        k = (r["url"], r["sha256"])
        if k not in seen:
            seen.add(k)
            uniq.append(r)
    from ml.bulk_history import RECEIPT_FIELDS
    _write(out / "RECEIPTS.csv", RECEIPT_FIELDS, uniq)
    _write(out / "NORMALIZATION_RECEIPT.csv", ("normalized_at", "code_sha256", "games", "receipts"),
           [dict(normalized_at=_now(), code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), games=len(games), receipts=len(uniq))])
    summary.update(games=len(games), lines=len(st.lines), plays=len(st.plays), team_stats=len(st.tgs), leaders=len(st.leaders),
                   player_game_stats=len(st.pgs), roster=len(roster), coaches=len(coaches), conflicts=len(st.conflicts), files=written)
    return summary


def _pname(n: str) -> str:
    n = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", "", (n or "").lower())
    return re.sub(r"[^a-z]", "", n)


def cross_checks(st: Store, nfl_wiki: dict) -> list[dict]:
    """Independent-source spot checks: Wikipedia game boxes vs nfldata scores; Wikipedia NFL leader lines vs fftoday rows."""
    rows = [dict(check="NFL final score: Wikipedia game box vs nfldata games.csv", compared=nfl_wiki.get("matched", 0),
                 agree=nfl_wiki.get("matched", 0) - nfl_wiki.get("score_mismatch", 0), note="every box seen in both teams' articles")]
    fft = {}
    for r in st.pgs:
        fft[(r["game_id"], r["team"], _pname(r["player"]))] = r
    for cat, (wf, ff) in {"passing": ("yards", "pass_yds"), "rushing": ("yards", "rush_yds"), "receiving": ("yards", "rec_yds")}.items():
        n = agree = 0
        for ld in st.leaders:
            if not ld["competition"].endswith("NFL") or ld["category"] != cat or not ld.get(wf):
                continue
            r = fft.get((ld["game_id"], ld["team"], _pname(ld["player"])))
            if r is None or r.get(ff, "") == "":
                continue
            n += 1
            agree += str(r[ff]) == str(ld[wf])
        rows.append(dict(check=f"NFL {cat} yards: Wikipedia top-{cat} line vs fftoday weekly row", compared=n, agree=agree,
                         note="same game, team and player name"))
    games = {}
    for c in st.conflicts:
        games[c["game_id"]] = c
    rows.append(dict(check="Score disagreements between two Wikipedia team articles or box vs schedule (college, CFL, spring)",
                     compared="", agree="", note=f"{sum(1 for c in st.conflicts if 'nfldata' not in c['first'])} games; listed in CHECKS_SCORE_CONFLICTS.csv and flagged in GAMES.game_note"))
    return rows


PLAYER_FIELDS = ("competition", "fftoday_player_id", "player", "position", "team_now", "college", "height_in", "weight_lb",
                 "birth_date", "draft_year", "draft_round", "draft_pick", "first_season_seen", "last_season_seen", "source_url")


def parse_fft_player(raw: bytes) -> dict:
    lines = [x.strip() for x in soup_of(raw).get_text("\n", strip=True).split("\n") if x.strip()]
    out = {}
    for i, x in enumerate(lines[:-1]):
        nxt = lines[i + 1]
        if x == "Draft:" and "draft_year" not in out:
            m = re.match(r"(\d{4})(?:\s+Round\s+(\d+)\s*\((\d+)\))?", nxt)
            if m:
                out.update(draft_year=m.group(1), draft_round=m.group(2) or "", draft_pick=m.group(3) or "")
            else:
                out.update(draft_year="", draft_round="", draft_pick="")
                out["draft_note"] = nxt
        elif x == "College:" and "college" not in out:
            out["college"] = nxt
        elif x == "Ht:" and "height_in" not in out:
            m = re.match(r"(\d)\D+(\d{1,2})", nxt)
            out["height_in"] = str(int(m.group(1)) * 12 + int(m.group(2))) if m else ""
        elif x == "Wt:" and "weight_lb" not in out:
            out["weight_lb"] = _int(nxt)
        elif x == "DOB:" and "birth_date" not in out:
            out["birth_date"] = nxt if re.fullmatch(r"\d{4}-\d{2}-\d{2}", nxt) else ""
        elif x == "Stats" and i + 3 < len(lines) and lines[i + 1].startswith(">") and "," in lines[i + 3]:
            out["player"] = lines[i + 2]
            pos, _, team = lines[i + 3].partition(",")
            out["position"], out["team_now"] = pos.strip(), team.strip()
    return out


def build_players(gt: Getter, st: Store) -> list[dict]:
    seen = {}
    for r in st.pgs:
        pid = r.get("fftoday_player_id")
        if pid:
            a = seen.setdefault(pid, [r["season"], r["season"], r["player"]])
            a[0], a[1] = min(a[0], r["season"]), max(a[1], r["season"])
    links = fftoday_player_links(gt)
    out = []
    for pid, (first, last, name) in sorted(seen.items(), key=lambda kv: int(kv[0])):
        url = links.get(pid, "")
        raw = gt.body(url) if url else None
        info = parse_fft_player(raw) if raw else {}
        out.append(dict(competition=COMP["nfl"], fftoday_player_id=pid, player=info.get("player") or name,
                        position=info.get("position", ""), team_now=info.get("team_now", ""), college=info.get("college", ""),
                        height_in=info.get("height_in", ""), weight_lb=info.get("weight_lb", ""), birth_date=info.get("birth_date", ""),
                        draft_year=info.get("draft_year", ""), draft_round=info.get("draft_round", ""), draft_pick=info.get("draft_pick", ""),
                        first_season_seen=first, last_season_seen=last, source_url=url if raw else ""))
    return out


def failure_rows(cache: Path) -> list[dict]:
    """Failed requests that were never fetched later (a later successful retry removes the failure)."""
    fetched = Getter(cache, offline=True).index
    out = {}
    for p in Path(cache).glob("failures_*.jsonl"):
        for line in p.read_text("utf-8").splitlines():
            if not line.strip():
                continue
            f = json.loads(line)
            if f["url"] in fetched:
                continue
            status = "BLOCKED_FOR_AI" if "BLOCKED" in f["error"] else "RULES_UNKNOWN" if "RULES_UNKNOWN" in f["error"] else (
                "NO_DATA" if "404" in f["error"] else "TECHNICAL_FAILURE")
            out[f["url"]] = dict(url_or_host=f["url"], status=status, note=("transient: " if status != "NO_DATA" and
                                 "BLOCKED" not in f["error"] else "") + f["error"][:160])
    return list(out.values())


if __name__ == "__main__":
    main()
