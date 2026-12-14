"""Baseball bulk stats (BULK-v2, repo release v30.1): MLB, NPB, KBO, CPBL, LMB, AAA, WBC 2023, winter leagues, college.

    python -m ml.bulk.baseball --cache ~/sports_bulk_cache/baseball            download what is missing, then build
    python -m ml.bulk.baseball --cache ~/sports_bulk_cache/baseball --offline  rebuild the CSVs from the cache only

Every request goes through ``ml.bulk_history.fetch`` (the one checked fetcher: robots for all eight AI agent names before
every request, redirects checked). Raw bodies stay in the cache outside the repository; a ``url_index.json`` there maps each
URL to its body's SHA-256 so a re-run downloads nothing it already has. At least 1.5 s between requests to one host; 429/5xx
back off 30 s then 120 s, then the failure is logged. Only sporting columns are written to
``research/bulk_history/baseball/v30.1/``. No odds, lines or prices are read (none of these sources carries them).

Sources used (terms read through the fetcher on 6 Dec 2026; see PROVENANCE.md and SOURCE_ATTEMPTS.csv):
- Lahman Baseball Database, 2025 edition (MLB 1871-2025), read from the CRAN package ``Lahman_14.0-0.tar.gz``
  (cran.r-project.org, robots ALLOWED; package GPL, Sean Lahman copyright holder; the database itself is CC BY-SA). The
  SABR download links (sabr.box.com) redirect to a path Box blocks for AI agents, so they are not used.
- Wikipedia article pages (/wiki/ only; robots ALLOWED; CC BY-SA 4.0; Wikimedia Terms of Use read): MLB team-season game
  logs, rosters, coaching staffs and player tables; postseason and international line scores (Template:Linescore
  parameters); standings and managers for NPB, KBO, CPBL, LMB, AAA, winter leagues, WBC 2023; NPB game logs, staffs
  and player tables from Japanese Wikipedia team-season articles.

Refused (never reached another way): retrosheet.org, koreabaseball.com, espn.com, baseball-data.com, statiz, naver,
ncaa.com, cbssports.com (BLOCKED_FOR_AI); baseball-reference.com, stats.ncaa.org, lmp.mx, worldbaseballclassic.com
(RULES_UNKNOWN); statsapi.mlb.com, baseballsavant.mlb.com, mlb.com, milb.com (MLB Terms of Use: personal, non-commercial
use only -- no bulk); npb.jp (footer: secondary use and reproduction of posted information strictly prohibited);
mykbostats.com (terms forbid using its content to help anyone bet -- held for the owner's decision); fangraphs.com (403 to
the fetcher, terms unreadable).

Captured today means known today: these rows are history for future cards and studies, never point-in-time evidence.
"""
from __future__ import annotations

import argparse
import bz2
import csv
import gzip
import hashlib
import io
import json
import lzma
import re
import struct
import tarfile
import time
import urllib.error
import urllib.parse
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from ml.bulk_history import ROOT, _now, _write, fetch

OUT = ROOT / "research" / "bulk_history" / "baseball" / "v30.1"
DEFAULT_CACHE = (Path.home() / "sports_bulk_cache/baseball")
SEASONS = tuple(range(2021, 2027))
WIKI = "https://en.wikipedia.org/wiki/"
JAWIKI = "https://ja.wikipedia.org/wiki/"
LAHMAN_URL = "https://cran.r-project.org/src/contrib/Lahman_14.0-0.tar.gz"
PRICE_WORDS = re.compile(r"odds|line$|spread|price|moneyline|\bats\b|implied|wager|bet", re.I)


# ====================================================================================== polite cached fetcher
def quote_url(url: str) -> str:
    """Percent-encode non-ASCII characters (Japanese/Korean article titles) the way a browser sends them."""
    return urllib.parse.quote(url, safe=":/?&=%#+,;@!$'()*~[]")


class Cache:
    """Resumable wrapper around the one checked fetcher: url -> sha index in the cache folder, >= 1.5 s per host,
    back-off 30 s / 120 s on 429/5xx, three tries, failures logged and never retried another way."""

    def __init__(self, cache: Path = DEFAULT_CACHE, gap: float = 1.5, offline: bool = False):
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.index_path = self.cache / "url_index.json"
        self.index = json.loads(self.index_path.read_text("utf-8")) if self.index_path.exists() else {}
        self.receipts: list = []
        self.failures: list = []
        self.used: set = set()
        self.gap, self.offline = gap, offline
        self.last: dict = {}
        self.fetched = 0

    def save(self):
        tmp = self.index_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.index, indent=0, sort_keys=True, ensure_ascii=False), "utf-8")
        tmp.replace(self.index_path)

    def get(self, url: str, dataset: str, *, refresh: bool = False) -> bytes | None:
        url = quote_url(url)
        e = self.index.get(url)
        if e and not refresh and e.get("sha256") and (self.cache / e["sha256"]).exists():
            self.used.add(url)
            return (self.cache / e["sha256"]).read_bytes()
        if e and e.get("failed") and not refresh:
            return None
        if self.offline:
            return None
        host = urllib.parse.urlparse(url).hostname
        for attempt, pause in enumerate((30, 120, None)):
            wait = self.gap - (time.monotonic() - self.last.get(host, 0))
            if wait > 0:
                time.sleep(wait)
            self.last[host] = time.monotonic()
            try:
                raw = fetch(url, self.cache, dataset, self.receipts)
            except urllib.error.HTTPError as exc:
                if (exc.code == 429 or exc.code >= 500) and pause:
                    time.sleep(pause)
                    continue
                self._fail(url, dataset, f"HTTP {exc.code}")
                return None
            except Exception as exc:  # refused by the source check, timeout, ...: logged, never reached another way
                msg = str(exc)[:160]
                transient = isinstance(exc, (urllib.error.URLError, TimeoutError, ConnectionError))
                if transient and "SOURCE_ACCESS_REFUSED" not in msg and pause and attempt < 2:
                    time.sleep(pause)
                    continue
                self._fail(url, dataset, msg)
                return None
            r = self.receipts[-1]
            self.index[url] = dict(sha256=r["sha256"], retrieved_at=r["retrieved_at"], bytes=r["bytes"], dataset=dataset)
            self.used.add(url)
            self.fetched += 1
            if self.fetched % 20 == 0:
                self.save()
            return raw
        return None

    def _fail(self, url, dataset, error):
        self.failures.append(dict(url=url, dataset=dataset, error=error, at=_now()))
        if error.startswith("HTTP 404"):        # a page that does not exist is remembered, not re-requested
            self.index[url] = dict(failed=error, retrieved_at=_now(), dataset=dataset)

    def soup(self, url: str, dataset: str):
        from bs4 import BeautifulSoup
        raw = self.get(url, dataset)
        return (BeautifulSoup(raw.decode("utf-8", "replace"), "lxml"), quote_url(url)) if raw else (None, quote_url(url))


# ====================================================================================== R data reader (Lahman)
_NA_INT = -2147483648


class _RObj(list):
    def __init__(self, values, attrs):
        super().__init__(values)
        self.attrs = attrs


class _RReader:
    """Minimal reader for R's XDR serialization: enough for the data frames in an R package's data/*.RData files."""

    def __init__(self, buf: bytes):
        self.b, self.p, self.refs = buf, 0, []

    def i(self) -> int:
        v = struct.unpack_from(">i", self.b, self.p)[0]
        self.p += 4
        return v

    def length(self) -> int:
        n = self.i()
        if n == -1:
            hi, lo = self.i(), self.i()
            n = (hi << 32) + lo
        return n

    def item(self):
        flags = self.i()
        t, has_attr, has_tag = flags & 0xFF, bool(flags & (1 << 9)), bool(flags & (1 << 10))
        if t in (254, 253, 252, 251, 250, 242, 241):
            return None
        if t == 255:
            idx = flags >> 8 or self.i()
            return self.refs[idx - 1]
        if t == 1:
            sym = ("SYM", self.item())
            self.refs.append(sym)
            return sym
        if t in (2, 239):
            out = []
            while True:
                if has_attr:
                    self.item()
                tag = self.item() if has_tag else None
                out.append((tag[1] if isinstance(tag, tuple) else tag, self.item()))
                flags = self.i()
                t, has_attr, has_tag = flags & 0xFF, bool(flags & (1 << 9)), bool(flags & (1 << 10))
                if t == 254:
                    return out
                if t not in (2, 239):
                    raise ValueError(f"unexpected pairlist tail type {t}")
        if t == 9:
            n = self.i()
            if n == -1:
                return None
            s = self.b[self.p:self.p + n].decode("utf-8", "replace")
            self.p += n
            return s
        if t in (10, 13):
            n = self.length()
            v = [None if x == _NA_INT else x for x in struct.unpack_from(f">{n}i", self.b, self.p)]
            self.p += 4 * n
        elif t == 14:
            n = self.length()
            v = [None if x != x else x for x in struct.unpack_from(f">{n}d", self.b, self.p)]
            self.p += 8 * n
        elif t in (16, 19):
            v = [self.item() for _ in range(self.length())]
        elif t == 238:
            info, state, attr = self.item(), self.item(), self.item()
            cls = info[0][1][1] if info else ""
            if cls in ("compact_intseq", "compact_realseq"):
                n, start, step = (int(x) for x in state)
                v = [start + k * step for k in range(n)]
            elif cls.startswith("wrap_"):
                v = list(state[0][1] if isinstance(state, list) else state)
            else:
                raise ValueError(f"unsupported ALTREP class {cls}")
            return _RObj(v, dict(attr) if attr else {})
        else:
            raise ValueError(f"unsupported R type {t}")
        attrs = dict(self.item()) if has_attr else {}
        return _RObj(v, attrs) if attrs else v


def _rcolumn(v):
    if isinstance(v, _RObj) and "levels" in v.attrs:
        lev = v.attrs["levels"]
        return [None if x is None else lev[x - 1] for x in v]
    return list(v)


def read_rdata(raw: bytes) -> dict:
    """Every data frame in an .RData file as {name: {column: values}} (factors decoded to their labels)."""
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    elif raw[:3] == b"BZh":
        raw = bz2.decompress(raw)
    elif raw[:6] == b"\xfd7zXZ\x00":
        raw = lzma.decompress(raw)
    if not raw.startswith((b"RDX2\n", b"RDX3\n")) or raw[5:7] != b"X\n":
        raise ValueError("not an XDR RData file")
    r = _RReader(raw)
    r.p = 7
    version = r.i()
    r.i(), r.i()
    if version == 3:
        enc_len = r.i()                 # native-encoding name length, then the name itself
        r.p += enc_len
    out = {}
    for name, obj in r.item():
        if isinstance(obj, _RObj) and "names" in obj.attrs:
            out[name] = {col: _rcolumn(v) for col, v in zip(obj.attrs["names"], obj)}
    return out


def _rows(frame: dict) -> list[dict]:
    cols = list(frame)
    return [dict(zip(cols, vals)) for vals in zip(*(frame[c] for c in cols))]


# ====================================================================================== text helpers
def clean_wt(s: str) -> str:
    """Wikitext -> plain text (links, bold, small templates, refs)."""
    s = s or ""
    s = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", s, flags=re.S)
    for _ in range(4):                  # innermost templates first
        s = re.sub(r"\{\{convert\|([\d.]+)\|([FC])\|[^{}]*\}\}", r"\1 °\2", s)
        s = re.sub(r"\{\{(?:nbsp|snd|spaced ndash)\}\}", " ", s)
        s = re.sub(r"\{\{(?:small|nowrap|abbr|date|bb|bbicon|flagu|flag|baseball|sort)\|([^{}|]*)[^{}]*\}\}", r"\1", s, flags=re.I)
        s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\[https?://\S+ ([^\]]*)\]", r"\1", s)
    s = re.sub(r"<br\s*/?>", "; ", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = s.replace("'''", "").replace("''", "")
    return re.sub(r"\s+", " ", s).strip(" ;")


def txt(el) -> str:
    if el is None:
        return ""
    for sup in el.find_all("sup", class_="reference"):
        sup.decompose()
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).replace(" ,", ",").strip()


def num(s):
    s = (s or "").replace(",", "").replace("\u2212", "-").strip()
    m = re.match(r"^-?\d+(?:\.\d+)?", s)
    return m.group(0) if m else ""


MONTHS = {m: i for i, m in enumerate(("January", "February", "March", "April", "May", "June", "July", "August",
                                      "September", "October", "November", "December"), 1)}


def en_date(s: str, season: int) -> str:
    m = re.search(r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2})(?:,\s*(\d{4}))?", s or "")
    if not m:
        return ""
    return date(int(m.group(3) or season), MONTHS[m.group(1)], int(m.group(2))).isoformat()


def slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]+", "", s or "")[:24] or "X"


def game_id(competition: str, d: str, away: str, home: str) -> str:
    short = {"Baseball/MLB": "MLB"}.get(competition, competition.split("/")[1].replace(" ", ""))
    return f"{short}-{d}-{slug(MLB_NICK.get(away, away))}-at-{slug(MLB_NICK.get(home, home))}"


def wiki_links(soup, pattern: str) -> list[str]:
    seen, out = set(), []
    for a in soup.find_all("a", href=True):
        href = urllib.parse.urljoin(WIKI, a["href"]).split("#")[0]
        title = urllib.parse.unquote(href)
        if re.search(pattern, title) and href not in seen and "action=edit" not in href and "redlink" not in href:
            seen.add(href)
            out.append(href)
    return out


# ====================================================================================== table schemas
GAME_FIELDS = ("competition", "season", "game_type", "game_id", "date", "start_time_local", "home_team", "away_team",
               "home_score", "away_score", "result", "innings", "scheduled_innings", "extra_innings", "dh_game_number",
               "venue", "attendance", "duration", "weather", "winning_pitcher", "losing_pitcher", "save_pitcher",
               "home_hr", "away_hr", "umpires", "home_record_after", "away_record_after", "perspectives", "score_conflict",
               "source", "source_url")
TEAM_GAME_FIELDS = ("competition", "season", "game_id", "date", "side", "team", "opponent", "runs", "hits", "errors",
                    "innings_line", "home_runs_hitters", "source_url")
STANDING_FIELDS = ("competition", "season", "group", "rank", "team", "games", "wins", "losses", "ties", "pct", "games_behind",
                   "home_record", "road_record", "source_url")
COACH_FIELDS = ("competition", "season", "team", "person", "role", "uniform_number", "order_in_season", "games", "wins",
                "losses", "source", "source_url")
ROSTER_FIELDS = ("competition", "season", "team", "player", "player_id", "uniform_number", "position_group", "note",
                 "games_all", "games_started", "g_p", "g_c", "g_1b", "g_2b", "g_3b", "g_ss", "g_lf", "g_cf", "g_rf", "g_dh",
                 "source", "source_url")
PLAYER_FIELDS = ("player_id", "name_first", "name_last", "name_given", "birth_date", "birth_country", "birth_state",
                 "birth_city", "bats", "throws", "height_in", "weight_lb", "debut", "final_game", "bbref_id", "retro_id",
                 "source")
BAT_FIELDS = ("competition", "season", "team", "player", "player_id", "stint", "G", "PA", "AB", "R", "H", "2B", "3B", "HR",
              "RBI", "SB", "CS", "BB", "SO", "IBB", "HBP", "SH", "SF", "GIDP", "TB", "AVG", "OBP", "SLG", "OPS", "ISO",
              "BABIP", "K_pct", "BB_pct", "source", "source_url")
PIT_FIELDS = ("competition", "season", "team", "player", "player_id", "stint", "W", "L", "G", "GS", "CG", "SHO", "SV", "HLD",
              "IP", "IPouts", "H", "R", "ER", "HR", "BB", "IBB", "HBP", "SO", "WP", "BK", "BFP", "GF", "ERA", "WHIP", "K9",
              "BB9", "HR9", "K_pct", "BB_pct", "K_minus_BB_pct", "FIP", "source", "source_url")
FLD_FIELDS = ("competition", "season", "team", "player_id", "stint", "POS", "G", "GS", "InnOuts", "PO", "A", "E", "DP", "PB",
              "WP", "SB", "CS", "ZR", "source")
TEAM_SEASON_FIELDS = ("competition", "season", "team", "team_id", "league", "division", "rank", "G", "G_home", "W", "L", "R",
                      "AB", "H", "2B", "3B", "HR", "BB", "SO", "SB", "CS", "HBP", "SF", "AVG", "OBP", "SLG", "OPS", "RA", "ER",
                      "ERA", "CG", "SHO", "SV", "IPouts", "HA", "HRA", "BBA", "SOA", "FIP", "E", "DP", "FP", "park",
                      "attendance", "park_factor_batting", "park_factor_pitching", "div_win", "wc_win", "lg_win", "ws_win",
                      "source")


# ====================================================================================== Lahman (MLB seasons)
def build_lahman(c: Cache, out: dict) -> None:
    raw = c.get(LAHMAN_URL, "lahman")
    if raw is None:
        out["notes"].append("Lahman package not available")
        return
    tf = tarfile.open(fileobj=io.BytesIO(raw))
    load = lambda name: _rows(read_rdata(tf.extractfile(f"Lahman/data/{name}.RData").read())[name])  # noqa: E731
    teams = [t for t in load("Teams") if t["yearID"] in SEASONS]
    lahman_name = {"Los Angeles Angels of Anaheim": "Los Angeles Angels"}     # the name the club and Wikipedia use
    for t in teams:
        t["name"] = lahman_name.get(t["name"], t["name"])
    tname = {(t["yearID"], t["teamID"]): t["name"] for t in teams}
    comp = "Baseball/MLB"
    lg = defaultdict(lambda: Counter())
    for t in teams:
        for k in ("HRA", "BBA", "SOA", "IPouts", "ER"):
            lg[t["yearID"]][k] += t[k] or 0
    pitching = [p for p in load("Pitching") if p["yearID"] in SEASONS]
    for p in pitching:
        lg[p["yearID"]]["HBP"] += p["HBP"] or 0
    cfip = {}
    for y, s in lg.items():
        ip = s["IPouts"] / 3
        cfip[y] = 9 * s["ER"] / ip - (13 * s["HRA"] + 3 * (s["BBA"] + s["HBP"]) - 2 * s["SOA"]) / ip
    out["lahman_cfip"] = {y: round(v, 3) for y, v in cfip.items()}

    def rate(a, b, nd=3):
        return round(a / b, nd) if b else ""

    for t in teams:
        h, ab, bb, hbp, sf = t["H"], t["AB"], t["BB"], t["HBP"] or 0, t["SF"] or 0
        tb = h + t["X2B"] + 2 * t["X3B"] + 3 * t["HR"]
        obp = rate(h + bb + hbp, ab + bb + hbp + sf)
        slg = rate(tb, ab)
        ip = t["IPouts"] / 3
        out["TEAM_SEASON_STATS"].append(dict(
            competition=comp, season=t["yearID"], team=t["name"], team_id=t["teamID"], league=t["lgID"], division=t["divID"],
            rank=t["Rank"], G=t["G"], G_home=t["Ghome"], W=t["W"], L=t["L"], R=t["R"], AB=ab, H=h, **{"2B": t["X2B"], "3B": t["X3B"]},
            HR=t["HR"], BB=bb, SO=t["SO"], SB=t["SB"], CS=t["CS"], HBP=hbp, SF=sf, AVG=rate(h, ab), OBP=obp, SLG=slg,
            OPS=round(obp + slg, 3) if obp != "" and slg != "" else "", RA=t["RA"], ER=t["ER"], ERA=t["ERA"], CG=t["CG"],
            SHO=t["SHO"], SV=t["SV"], IPouts=t["IPouts"], HA=t["HA"], HRA=t["HRA"], BBA=t["BBA"], SOA=t["SOA"],
            FIP=round((13 * t["HRA"] + 3 * t["BBA"] - 2 * t["SOA"]) / ip + cfip[t["yearID"]], 2) if ip else "",
            E=t["E"], DP=t["DP"], FP=t["FP"], park=t["park"], attendance=t["attendance"], park_factor_batting=t["BPF"],
            park_factor_pitching=t["PPF"], div_win=t["DivWin"], wc_win=t["WCWin"], lg_win=t["LgWin"], ws_win=t["WSWin"],
            source="lahman_2025"))
    people = {p["playerID"]: p for p in load("People")}
    used_ids = set()
    for b in load("Batting"):
        if b["yearID"] not in SEASONS:
            continue
        used_ids.add(b["playerID"])
        g = lambda k: b.get(k) or 0  # noqa: E731
        ab, h, bb, hbp, sf, sh, so = g("AB"), g("H"), g("BB"), g("HBP"), g("SF"), g("SH"), g("SO")
        pa = ab + bb + hbp + sf + sh
        tb = h + g("X2B") + 2 * g("X3B") + 3 * g("HR")
        obp, slg = rate(h + bb + hbp, ab + bb + hbp + sf), rate(tb, ab)
        p = people.get(b["playerID"], {})
        out["PLAYER_SEASON_BATTING"].append(dict(
            competition=comp, season=b["yearID"], team=tname.get((b["yearID"], b["teamID"]), b["teamID"]),
            player=f"{p.get('nameFirst') or ''} {p.get('nameLast') or ''}".strip(), player_id=b["playerID"], stint=b["stint"],
            G=g("G"), PA=pa, AB=ab, R=g("R"), H=h, **{"2B": g("X2B"), "3B": g("X3B")}, HR=g("HR"), RBI=g("RBI"), SB=g("SB"),
            CS=g("CS"), BB=bb, SO=so, IBB=g("IBB"), HBP=hbp, SH=sh, SF=sf, GIDP=g("GIDP"), TB=tb, AVG=rate(h, ab), OBP=obp,
            SLG=slg, OPS=round(obp + slg, 3) if obp != "" and slg != "" else "", ISO=round(slg - rate(h, ab), 3) if ab else "",
            BABIP=rate(h - g("HR"), ab - so - g("HR") + sf), K_pct=rate(so, pa), BB_pct=rate(bb, pa), source="lahman_2025",
            source_url=LAHMAN_URL))
    for p_ in pitching:
        used_ids.add(p_["playerID"])
        g = lambda k: p_.get(k) or 0  # noqa: E731
        ipo = g("IPouts")
        ip = ipo / 3
        bfp = g("BFP")
        pe = people.get(p_["playerID"], {})
        out["PLAYER_SEASON_PITCHING"].append(dict(
            competition=comp, season=p_["yearID"], team=tname.get((p_["yearID"], p_["teamID"]), p_["teamID"]),
            player=f"{pe.get('nameFirst') or ''} {pe.get('nameLast') or ''}".strip(), player_id=p_["playerID"], stint=p_["stint"],
            W=g("W"), L=g("L"), G=g("G"), GS=g("GS"), CG=g("CG"), SHO=g("SHO"), SV=g("SV"), HLD="", IP=f"{ipo // 3}.{ipo % 3}",
            IPouts=ipo, H=g("H"), R=g("R"), ER=g("ER"), HR=g("HR"), BB=g("BB"), IBB=g("IBB"), HBP=g("HBP"), SO=g("SO"), WP=g("WP"),
            BK=g("BK"), BFP=bfp, GF=g("GF"), ERA=p_["ERA"] if p_["ERA"] is not None else "", WHIP=rate(g("BB") + g("H"), ip, 3),
            K9=rate(9 * g("SO"), ip, 2), BB9=rate(9 * g("BB"), ip, 2), HR9=rate(9 * g("HR"), ip, 2), K_pct=rate(g("SO"), bfp),
            BB_pct=rate(g("BB"), bfp), K_minus_BB_pct=rate(g("SO") - g("BB"), bfp),
            FIP=round((13 * g("HR") + 3 * (g("BB") + g("HBP")) - 2 * g("SO")) / ip + cfip[p_["yearID"]], 2) if ip else "",
            source="lahman_2025", source_url=LAHMAN_URL))
    for f in load("Fielding"):
        if f["yearID"] in SEASONS:
            out["PLAYER_SEASON_FIELDING"].append(dict(
                competition=comp, season=f["yearID"], team=tname.get((f["yearID"], f["teamID"]), f["teamID"]), player_id=f["playerID"],
                stint=f["stint"], POS=f["POS"], G=f["G"], GS=f["GS"] if f["GS"] is not None else "", InnOuts=f["InnOuts"] if f["InnOuts"] is not None else "",
                PO=f["PO"], A=f["A"], E=f["E"], DP=f["DP"], PB=f["PB"] if f["PB"] is not None else "",
                WP=f["WP"] if f["WP"] is not None else "", SB=f["SB"] if f["SB"] is not None else "", CS=f["CS"] if f["CS"] is not None else "",
                ZR=f["ZR"] if f["ZR"] is not None else "", source="lahman_2025"))
    for a in load("Appearances"):
        if a["yearID"] not in SEASONS:
            continue
        p = people.get(a["playerID"], {})
        out["ROSTERS"].append(dict(
            competition=comp, season=a["yearID"], team=tname.get((a["yearID"], a["teamID"]), a["teamID"]),
            player=f"{p.get('nameFirst') or ''} {p.get('nameLast') or ''}".strip(), player_id=a["playerID"], uniform_number="",
            position_group="", note="", games_all=a["G_all"], games_started=a["GS"] if a["GS"] is not None else "",
            g_p=a["G_p"], g_c=a["G_c"], g_1b=a["G_1b"], g_2b=a["G_2b"], g_3b=a["G_3b"], g_ss=a["G_ss"], g_lf=a["G_lf"],
            g_cf=a["G_cf"], g_rf=a["G_rf"], g_dh=a["G_dh"] if a["G_dh"] is not None else "", source="lahman_2025", source_url=LAHMAN_URL))
    for m in load("Managers"):
        if m["yearID"] in SEASONS:
            p = people.get(m["playerID"], {})
            out["COACHES"].append(dict(
                competition=comp, season=m["yearID"], team=tname.get((m["yearID"], m["teamID"]), m["teamID"]),
                person=f"{p.get('nameFirst') or ''} {p.get('nameLast') or ''}".strip(), role="manager", uniform_number="",
                order_in_season=m["inseason"], games=m["G"], wins=m["W"], losses=m["L"], source="lahman_2025", source_url=LAHMAN_URL))
            used_ids.add(m["playerID"])
    for pid in sorted(used_ids):
        p = people.get(pid)
        if not p:
            continue
        bd = ""
        if p.get("birthYear") and p.get("birthMonth") and p.get("birthDay"):
            bd = f"{p['birthYear']:04d}-{p['birthMonth']:02d}-{p['birthDay']:02d}"
        out["PLAYERS"].append(dict(
            player_id=pid, name_first=p.get("nameFirst") or "", name_last=p.get("nameLast") or "", name_given=p.get("nameGiven") or "",
            birth_date=bd, birth_country=p.get("birthCountry") or "", birth_state=p.get("birthState") or "",
            birth_city=p.get("birthCity") or "", bats=p.get("bats") or "", throws=p.get("throws") or "",
            height_in=p.get("height") or "", weight_lb=p.get("weight") or "", debut=p.get("debut") or "",
            final_game=p.get("finalGame") or "", bbref_id=p.get("bbrefID") or "", retro_id=p.get("retroID") or "",
            source="lahman_2025"))


# ====================================================================================== Wikipedia: generic parsers
def parse_linescores(soup, competition: str, season: int, url: str, game_type: str, out: dict, team_map=None) -> int:
    """Games written with Template:Linescore: the template's own parameters (Parsoid data-mw) are read."""
    n = 0
    for t in soup.find_all("table", attrs={"data-mw": True}):
        try:
            mw = json.loads(t["data-mw"])
        except ValueError:
            continue
        for part in mw.get("parts", []):
            tpl = part.get("template") if isinstance(part, dict) else None
            if not tpl or tpl.get("target", {}).get("wt", "").strip().lower() != "linescore":
                continue
            p = {k: v.get("wt", "") for k, v in tpl.get("params", {}).items()}
            road, home = clean_wt(p.get("Road", "")), clean_wt(p.get("Home", ""))
            if team_map:
                road = team_map(p.get("RoadAbr", ""), road)
                home = team_map(p.get("HomeAbr", ""), home)
            rr, hr_ = num(clean_wt(p.get("RR", ""))), num(clean_wt(p.get("HR", "")))
            if not road or not home or rr == "" or hr_ == "":
                continue
            r_line = [clean_wt(p.get(f"R{i}", "")) for i in range(1, 30)]
            h_line = [clean_wt(p.get(f"H{i}", "")) for i in range(1, 30)]
            last = max([i for i, v in enumerate(r_line) if v != ""] + [i for i, v in enumerate(h_line) if v != ""] + [-1]) + 1
            r_line, h_line = r_line[:last], h_line[:last]
            d = en_date(clean_wt(p.get("Date", "")), season)
            if not d:                      # a composite (series total) line score has no date
                continue
            gid = game_id(competition, d, road, home)
            note = clean_wt(p.get("Note", "") or p.get("Notes", ""))
            sched = 9
            m_sched = re.search(r"(\d+)[- ]inning", note)
            if m_sched:
                sched = int(m_sched.group(1))
            hs, as_ = int(hr_), int(rr)
            out["GAMES"].append(dict(
                competition=competition, season=season, game_type=game_type, game_id=gid, date=d,
                start_time_local=clean_wt(p.get("Time", "")), home_team=home, away_team=road, home_score=hs, away_score=as_,
                result="H" if hs > as_ else "A" if as_ > hs else "T", innings=last or "", scheduled_innings=sched,
                extra_innings=int(bool(last and last > sched)), dh_game_number="", venue=clean_wt(p.get("Location", "") or p.get("Stadium", "")),
                attendance=num(clean_wt(p.get("Attendance", ""))), duration=clean_wt(p.get("TimeOfGame", "") or p.get("Duration", "")),
                weather=clean_wt(p.get("Other", "") or p.get("Weather", "")), winning_pitcher=clean_wt(p.get("WP", "")),
                losing_pitcher=clean_wt(p.get("LP", "")), save_pitcher=clean_wt(p.get("SV", "") or p.get("Sv", "")),
                home_hr=clean_wt(p.get("HomeHR", "")), away_hr=clean_wt(p.get("RoadHR", "")),
                umpires=clean_wt(p.get("Umpires", "") or p.get("Umpire", "")), perspectives=1, score_conflict=0,
                source="wikipedia_linescore", source_url=url))
            for side, team, opp, line, runs, hits, errs, hrs in (
                    ("away", road, home, r_line, rr, p.get("RH", ""), p.get("RE", ""), p.get("RoadHR", "")),
                    ("home", home, road, h_line, hr_, p.get("HH", ""), p.get("HE", ""), p.get("HomeHR", ""))):
                out["TEAM_GAME_STATS"].append(dict(
                    competition=competition, season=season, game_id=gid, date=d, side=side, team=team, opponent=opp, runs=runs,
                    hits=num(clean_wt(hits)), errors=num(clean_wt(errs)), innings_line="|".join(line),
                    home_runs_hitters=clean_wt(hrs), source_url=url))
            n += 1
    return n


def parse_series_tables(soup, competition: str, season: int, url: str, game_type: str, out: dict) -> int:
    """Series summary tables (Game | Date | Score | Location | Time | Attendance): used only where no line scores exist."""
    n = 0
    for t in soup.find_all("table", class_="wikitable"):
        rows = t.find_all("tr")
        if not rows:
            continue
        head = [txt(c).lower() for c in rows[0].find_all(["th", "td"])]
        if not head or head[0] != "game" or "score" not in head or "date" not in head:
            continue
        col = {h: i for i, h in enumerate(head)}
        for r in rows[1:]:
            cells = [txt(c) for c in r.find_all(["th", "td"])]
            if len(cells) < len(head):
                continue
            sc = cells[col["score"]]
            m = re.match(r"^(.+?)\s*[–-]\s*(\d+)\s*,\s*(.+?)\s*[–-]\s*(\d+)\s*(?:\((\d+)(?: innings)?\))?", sc)
            if not m:
                continue
            road, rs, home, hs, inn = m.group(1).strip(), int(m.group(2)), m.group(3).strip(), int(m.group(4)), m.group(5)
            d = en_date(cells[col["date"]], season)
            if not d:
                continue
            gid = game_id(competition, d, road, home)
            loc = cells[col.get("location", col.get("venue", -1))] if ("location" in col or "venue" in col) else ""
            out["GAMES"].append(dict(
                competition=competition, season=season, game_type=game_type, game_id=gid, date=d,
                start_time_local=cells[col["time"]] if "time" in col and "duration" in col else "",
                home_team=home, away_team=road, home_score=hs, away_score=rs, result="H" if hs > rs else "A" if rs > hs else "T",
                innings=inn or "", scheduled_innings=9, extra_innings=int(bool(inn and int(inn) > 9)), dh_game_number="",
                venue=loc, attendance=num(cells[col["attendance"]]) if "attendance" in col else "",
                duration=cells[col["duration"]] if "duration" in col else (cells[col["time"]] if "time" in col else ""),
                weather="", winning_pitcher="", losing_pitcher="", save_pitcher="", home_hr="", away_hr="", umpires="",
                perspectives=1, score_conflict=0, source="wikipedia_series_summary", source_url=url))
            n += 1
    return n


STAND_KEYS = {"team": ("team", "club", "球団", "구단", "teams"), "w": ("w", "wins", "勝", "승"), "l": ("l", "losses", "敗", "패"),
              "t": ("t", "d", "ties", "draws", "分", "무"), "pct": ("pct", "pct.", "%", "勝率", "승률", "wpct"),
              "gb": ("gb", "差", "게임차"), "g": ("g", "gp", "games", "試合", "경기"), "home": ("home",), "road": ("road", "away"),
              "rank": ("rank", "pos", "pos.", "順位", "순위", "#")}


def parse_standings(soup, competition: str, season: int, url: str, out: dict, min_rows: int = 3) -> int:
    n = 0
    for t in soup.find_all("table", class_="wikitable"):
        rows = t.find_all("tr")
        hdr_i = next((i for i, r in enumerate(rows[:3]) if len(r.find_all(["th", "td"])) >= 4), None)
        if hdr_i is None:
            continue
        head = [txt(c).lower().replace(" ", "") for c in rows[hdr_i].find_all(["th", "td"])]
        idx = {}
        for k, names in STAND_KEYS.items():
            for i, h in enumerate(head):
                if h in names and k not in idx:
                    idx[k] = i
        if not {"team", "w", "l"} <= set(idx):
            continue
        cap = t.find("caption")
        group = txt(cap) if cap else txt(rows[0]) if hdr_i > 0 else ""
        if not group:
            h = t.find_previous(["h2", "h3", "h4"])
            group = txt(h) if h else ""
        body = []
        for r in rows[hdr_i + 1:]:
            cells = [txt(c) for c in r.find_all(["th", "td"])]
            if len(cells) < len(head) - 1 or len(cells) <= max(idx.values()):
                continue
            off = len(cells) - len(head) if len(cells) > len(head) else 0
            get = lambda k: cells[idx[k] + off] if k in idx and idx[k] + off < len(cells) else ""  # noqa: E731
            team = re.sub(r"\s*\((?:[A-Z]{1,3}|[a-z]|\d)\)$", "", get("team")).strip(" *†‡§¤")
            w, l_ = num(get("w")), num(get("l"))
            if not team or w == "" or l_ == "":
                continue
            body.append(dict(competition=competition, season=season, group=group[:80], rank=num(get("rank")), team=team,
                             games=num(get("g")), wins=w, losses=l_, ties=num(get("t")), pct=get("pct"), games_behind=get("gb"),
                             home_record=get("home"), road_record=get("road"), source_url=url))
        if len(body) >= min_rows:
            out["STANDINGS"].extend(body)
            n += len(body)
    return n


def parse_manager_tables(soup, competition: str, season: int, url: str, out: dict) -> int:
    n = 0
    for t in soup.find_all("table", class_="wikitable"):
        rows = t.find_all("tr")
        if not rows:
            continue
        head = [txt(c).lower() for c in rows[0].find_all(["th", "td"])]
        if not any(h in ("team", "club") for h in head) or not any(h.startswith(("manager", "head coach")) for h in head):
            continue
        ti = next(i for i, h in enumerate(head) if h in ("team", "club"))
        mi = next(i for i, h in enumerate(head) if h.startswith(("manager", "head coach")))
        for r in rows[1:]:
            cells = [txt(c) for c in r.find_all(["th", "td"])]
            if len(cells) == len(head) and cells[mi]:
                out["COACHES"].append(dict(competition=competition, season=season, team=cells[ti], person=cells[mi], role="manager",
                                           source="wikipedia_season_table", source_url=url))
                n += 1
    return n


# ====================================================================================== Wikipedia: MLB team seasons
MLB_NICK = {"Arizona Diamondbacks": "Diamondbacks", "Atlanta Braves": "Braves", "Baltimore Orioles": "Orioles",
            "Boston Red Sox": "Red Sox", "Chicago Cubs": "Cubs", "Chicago White Sox": "White Sox", "Cincinnati Reds": "Reds",
            "Cleveland Indians": "Indians", "Cleveland Guardians": "Guardians", "Colorado Rockies": "Rockies",
            "Detroit Tigers": "Tigers", "Houston Astros": "Astros", "Kansas City Royals": "Royals", "Los Angeles Angels": "Angels",
            "Los Angeles Dodgers": "Dodgers", "Miami Marlins": "Marlins", "Milwaukee Brewers": "Brewers",
            "Minnesota Twins": "Twins", "New York Mets": "Mets", "New York Yankees": "Yankees", "Oakland Athletics": "Athletics",
            "Athletics": "Athletics", "Philadelphia Phillies": "Phillies", "Pittsburgh Pirates": "Pirates",
            "San Diego Padres": "Padres", "San Francisco Giants": "Giants", "Seattle Mariners": "Mariners",
            "St. Louis Cardinals": "Cardinals", "Tampa Bay Rays": "Rays", "Texas Rangers": "Rangers",
            "Toronto Blue Jays": "Blue Jays", "Washington Nationals": "Nationals"}
NICK_ALIAS = {"D-backs": "Diamondbacks", "Dbacks": "Diamondbacks", "A's": "Athletics", "As": "Athletics"}
MLB_ABBR = {"ARI": "Diamondbacks", "AZ": "Diamondbacks", "ATL": "Braves", "BAL": "Orioles", "BOS": "Red Sox", "CHC": "Cubs",
            "CWS": "White Sox", "CHW": "White Sox", "CIN": "Reds", "CLE": "Guardians", "COL": "Rockies", "DET": "Tigers",
            "HOU": "Astros", "KC": "Royals", "KCR": "Royals", "LAA": "Angels", "LAD": "Dodgers", "MIA": "Marlins",
            "MIL": "Brewers", "MIN": "Twins", "NYM": "Mets", "NYY": "Yankees", "OAK": "Athletics", "ATH": "Athletics",
            "PHI": "Phillies", "PIT": "Pirates", "SD": "Padres", "SDP": "Padres", "SF": "Giants", "SFG": "Giants",
            "SEA": "Mariners", "STL": "Cardinals", "TB": "Rays", "TBR": "Rays", "TEX": "Rangers", "TOR": "Blue Jays",
            "WSH": "Nationals", "WAS": "Nationals", "WSN": "Nationals"}
LOG_KEYS = {"date": ("date",), "opp": ("opponent",), "score": ("score", "box score", "result"), "win": ("win",), "loss": ("loss",), "save": ("save",),
            "venue": ("stadium", "location", "ballpark", "venue", "stadium (attendance)", "location (attendance)"),
            "att": ("attendance", "att.", "att"), "record": ("record",), "time": ("time",)}


def mlb_team_seasons(c: Cache, season: int) -> tuple[list, object]:
    soup, url = c.soup(f"{WIKI}{season}_Major_League_Baseball_season", "mlb_wiki")
    if soup is None:
        return [], None
    links = []
    for full in MLB_NICK:
        pat = rf"/wiki/{season}_{re.escape(full.replace(' ', '_'))}_season$"
        links += wiki_links(soup, pat)
    return sorted(set(links)), soup


def parse_mlb_team_page(soup, season: int, team: str, url: str, out: dict, nick_to_team: dict) -> None:
    comp = "Baseball/MLB"
    # infobox: manager(s)
    ib = soup.find("table", class_="infobox")
    if ib:
        for r in ib.find_all("tr"):
            th, td = r.find("th"), r.find("td")
            if th and td and txt(th).lower().startswith("manager"):
                for k, name in enumerate([a.get_text(strip=True) for a in td.find_all("a")] or [txt(td)], 1):
                    out["COACHES"].append(dict(competition=comp, season=season, team=team, person=name, role="manager",
                                               order_in_season=k, source="wikipedia_infobox", source_url=url))
    # roster template: players by group, manager and coaches with uniform numbers
    roster = soup.find("table", class_="toccolours")
    if roster:
        for td in roster.find_all("td", attrs={"valign": "top"}):
            group = ""
            for el in td.descendants:
                if getattr(el, "name", None) == "b":
                    group = txt(el)
                elif getattr(el, "name", None) == "li":
                    span = el.find("span")
                    a = el.find("a")
                    number = txt(span) if span else ""
                    person = a.get_text(strip=True) if a else txt(el)
                    note = txt(el).replace(number, "", 1).replace(person, "", 1).strip(" ()")
                    if group.lower() in ("manager", "managers"):
                        out["COACHES"].append(dict(competition=comp, season=season, team=team, person=person, role="manager",
                                                   uniform_number=number, source="wikipedia_roster", source_url=url))
                    elif group.lower().startswith("coach"):
                        out["COACHES"].append(dict(competition=comp, season=season, team=team, person=person,
                                                   role=f"coach: {note}" if note else "coach", uniform_number=number,
                                                   source="wikipedia_roster", source_url=url))
                    elif group:
                        out["ROSTERS"].append(dict(competition=comp, season=season, team=team, player=person, uniform_number=number,
                                                   position_group=group, note=note, source="wikipedia_roster_final", source_url=url))
    # game logs (regular season and postseason containers)
    for gl in soup.find_all("table", class_="game-log"):
        title = txt(gl.find("tr")).lower() if gl.find("tr") else ""
        game_type = "postseason" if "postseason" in title or "playoff" in title else "regular"
        if "roster" in title:
            continue
        for t in gl.find_all("table", class_="wikitable"):
            rows = t.find_all("tr")
            if not rows:
                continue
            head = [txt(cell).lower() for cell in rows[0].find_all(["th", "td"])]
            col = {}
            for k, names in LOG_KEYS.items():
                for i, h in enumerate(head):
                    if h in names and k not in col:
                        col[k] = i
            if not {"date", "opp", "score"} <= set(col):
                continue
            for r in rows[1:]:
                cells = [txt(x) for x in r.find_all(["td", "th"])]
                if len(cells) < len(head) - 1:
                    continue
                m = re.match(r"^(?:([WLT])\s+)?(\d+)\s*[–-]\s*(\d+)(?:\s*\((\d+)\))?", cells[col["score"]])
                if not m:
                    continue
                opp_txt = cells[col["opp"]]
                away = opp_txt.startswith("@")
                opp_n = re.sub(r"^(@|vs\.?)\s*", "", opp_txt).strip()
                opp_n = re.sub(r"\s*\((?:game\s*)?\d\)|\s*\([^)]*\)\s*$", "", opp_n)   # (1)/(game 2) DH marks, (ESPN), (Field of Dreams game)
                opp_n = re.sub(r"\s*[\*†‡§#^]+$|\s*\[[^\]]*\]$", "", opp_n).strip()
                opp_n = NICK_ALIAS.get(opp_n, opp_n)
                opp = nick_to_team.get(opp_n)
                if not opp:
                    out["unmatched"].append((season, team, opp_txt))
                    continue
                us, them = int(m.group(2)), int(m.group(3))
                if (m.group(1) == "W" and us < them) or (m.group(1) == "L" and us > them):
                    us, them = them, us          # a page that writes the winner's runs first
                venue_cell = cells[col["venue"]] if "venue" in col and col["venue"] < len(cells) else ""
                att = cells[col["att"]] if "att" in col and col["att"] < len(cells) else ""
                vm = re.match(r"^(.*?)\s*\(([\d,]+)\)\s*$", venue_cell)
                if vm:
                    venue_cell, att = vm.group(1), vm.group(2)
                rec = cells[col["record"]] if "record" in col and col["record"] < len(cells) else ""
                out["_mlb_logs"].append(dict(
                    season=season, game_type=game_type, team=team, opp=opp, date=en_date(cells[col["date"]], season),
                    home=opp if away else team, away=team if away else opp, us=us, them=them,
                    innings=int(m.group(4)) if m.group(4) else None, venue=venue_cell, attendance=re.sub(r"\D", "", att),
                    win=cells[col["win"]] if "win" in col else "", loss=cells[col["loss"]] if "loss" in col else "",
                    save=cells[col["save"]] if "save" in col else "", record=rec, url=url))
    # player season tables (used for seasons the Lahman edition does not hold)
    if season not in out["lahman_seasons"]:
        parse_player_tables(soup, comp, season, team, url, out)


def parse_player_tables(soup, comp, season, team, url, out, source="wikipedia_team_stats"):
    for t in soup.find_all("table", class_="wikitable"):
        rows = t.find_all("tr")
        if not rows:
            continue
        head = [txt(c) for c in rows[0].find_all(["th", "td"])]
        if not head or head[0] not in ("Player", "選手"):
            continue
        hs = [re.sub(r"\s+", "", h) for h in head]
        bat = {"AB", "打数"} & set(hs) and not ({"IP", "投球回", "ERA"} & set(hs))
        pit = {"IP", "投球回"} & set(hs)
        if not bat and not pit:
            continue
        ja = {"試合": "G", "打席": "PA", "打数": "AB", "得点": "R", "安打": "H", "二塁打": "2B", "三塁打": "3B", "本塁打": "HR",
              "塁打": "TB", "打点": "RBI", "盗塁": "SB", "盗塁死": "CS", "犠打": "SH", "犠飛": "SF", "四球": "BB", "死球": "HBP",
              "三振": "SO", "併殺打": "GIDP", "打率": "AVG", "出塁率": "OBP", "長打率": "SLG", "登板": "G", "完投": "CG",
              "完封": "SHO", "勝利": "W", "敗戦": "L", "ホールド": "HLD", "セーブ": "SV", "投球回": "IP", "被安打": "H",
              "被本塁打": "HR", "与四球": "BB", "与死球": "HBP", "奪三振": "SO", "失点": "R", "自責点": "ER", "防御率": "ERA",
              "暴投": "WP", "ボーク": "BK", "Pitcher": "player", "ホルド": "HLD", "セブ": "SV", "勝率": "WPCT",
              "HP": "HLD", "完了": "GF", "打者": "BFP", "四死球": "BB_HBP", "OPS": "OPS"}
        keys = [ja.get(h.replace("丨", "").replace("|", ""), h.upper() if h not in ("Player", "選手") else "player") for h in hs]
        keys = [{"K": "SO", "BA": "AVG"}.get(k, k) for k in keys]
        for r in rows[1:]:
            cells = [txt(c) for c in r.find_all(["th", "td"])]
            if len(cells) != len(keys) or not cells[0] or cells[0].lower().startswith(("team total", "totals", "合計", "チーム")):
                continue
            rec = dict(competition=comp, season=season, team=team, player=re.sub(r"^[ぁ-んー]+/\s*", "", cells[0]).strip(" *†"),
                       source=source, source_url=url)
            for k, v in zip(keys[1:], cells[1:]):
                rec[k] = v.replace(",", "")
            (out["PLAYER_SEASON_BATTING"] if bat else out["PLAYER_SEASON_PITCHING"]).append(rec)


def first(views, key) -> str:
    """The first non-blank value of a field across the clubs' views of one game (each log names only some pitchers)."""
    for v in views:
        val = (v.get(key) or "").strip()
        if val and val not in ("—", "-", "–", "‐", "－"):
            return val
    return ""


def merge_mlb_logs(out: dict) -> None:
    """Each MLB game appears in both teams' logs: pair them, number doubleheaders, flag score disagreements."""
    by_key = defaultdict(lambda: defaultdict(list))
    for g in out["_mlb_logs"]:
        by_key[(g["season"], g["game_type"], g["date"], g["home"], g["away"])][g["team"]].append(g)
    for (season, gtype, d, home, away), persp in sorted(by_key.items()):
        n = max(len(v) for v in persp.values())
        for k in range(n):
            views = [v[k] for v in persp.values() if k < len(v)]
            hv = next((v for v in views if v["team"] == home), None)
            av = next((v for v in views if v["team"] == away), None)
            base = hv or av
            hs = base["us"] if base is hv else base["them"]
            as_ = base["them"] if base is hv else base["us"]
            conflict = 0
            if hv and av and (hv["us"], hv["them"]) != (av["them"], av["us"]):
                conflict = 1
            dh = k + 1 if n > 1 else 0
            sched = 7 if (season == 2021 and dh) else 9
            innings = (hv or {}).get("innings") or (av or {}).get("innings") or sched
            gid = game_id("Baseball/MLB", d, away, home) + (f"-{dh}" if dh else "")
            out["GAMES"].append(dict(
                competition="Baseball/MLB", season=season, game_type=gtype, game_id=gid, date=d, start_time_local="",
                home_team=home, away_team=away, home_score=hs, away_score=as_, result="H" if hs > as_ else "A" if as_ > hs else "T",
                innings=innings, scheduled_innings=sched, extra_innings=int(innings > sched), dh_game_number=dh,
                venue=first(views, "venue"), attendance=(hv or {}).get("attendance") or (av or {}).get("attendance") or "",
                duration="", weather="", winning_pitcher=first(views, "win"), losing_pitcher=first(views, "loss"),
                save_pitcher=first(views, "save"), home_hr="", away_hr="", umpires="",
                home_record_after=hv["record"] if hv else "", away_record_after=av["record"] if av else "",
                perspectives=len(views), score_conflict=conflict, source="wikipedia_team_game_logs",
                source_url=" ".join(sorted({v["url"] for v in views}))))
    # one game written on different dates (suspended/resumed) or with a different designated home team by the two clubs:
    # two single-view rows of the same pair, one from each club's page, within a day and with the same team scores -> one row
    singles = defaultdict(list)
    for g in out["GAMES"]:
        if g["competition"] == "Baseball/MLB" and g["source"] == "wikipedia_team_game_logs" and g["perspectives"] == 1:
            singles[(g["season"], g["game_type"], frozenset((g["home_team"], g["away_team"])))].append(g)
    drop = set()
    for rows in singles.values():
        for i, a in enumerate(rows):
            for b in rows[i + 1:]:
                if id(a) in drop or id(b) in drop or a["source_url"] == b["source_url"]:
                    continue
                gap = abs((date.fromisoformat(a["date"]) - date.fromisoformat(b["date"])).days)
                ta = {a["home_team"]: a["home_score"], a["away_team"]: a["away_score"]}
                tb = {b["home_team"]: b["home_score"], b["away_team"]: b["away_score"]}
                if gap <= 1 and ta == tb:
                    a["perspectives"] = 2
                    a["source"] = "wikipedia_team_game_logs|clubs_disagree_on_date_or_home"
                    a["source_url"] = f"{a['source_url']} {b['source_url']}"
                    drop.add(id(b))
    out["GAMES"][:] = [g for g in out["GAMES"] if id(g) not in drop]


# ====================================================================================== Wikipedia (ja): NPB team seasons
NPB_TEAMS = {"巨人": "Yomiuri Giants", "読売ジャイアンツ": "Yomiuri Giants", "阪神": "Hanshin Tigers", "阪神タイガース": "Hanshin Tigers",
             "中日": "Chunichi Dragons", "中日ドラゴンズ": "Chunichi Dragons", "DeNA": "Yokohama DeNA BayStars",
             "横浜DeNAベイスターズ": "Yokohama DeNA BayStars", "広島": "Hiroshima Toyo Carp", "広島東洋カープ": "Hiroshima Toyo Carp",
             "ヤクルト": "Tokyo Yakult Swallows", "東京ヤクルトスワローズ": "Tokyo Yakult Swallows",
             "ソフトバンク": "Fukuoka SoftBank Hawks", "福岡ソフトバンクホークス": "Fukuoka SoftBank Hawks",
             "日本ハム": "Hokkaido Nippon-Ham Fighters", "北海道日本ハムファイターズ": "Hokkaido Nippon-Ham Fighters",
             "オリックス": "Orix Buffaloes", "オリックス・バファローズ": "Orix Buffaloes", "楽天": "Tohoku Rakuten Golden Eagles",
             "東北楽天ゴールデンイーグルス": "Tohoku Rakuten Golden Eagles", "西武": "Saitama Seibu Lions",
             "埼玉西武ライオンズ": "Saitama Seibu Lions", "ロッテ": "Chiba Lotte Marines", "千葉ロッテマリーンズ": "Chiba Lotte Marines"}
# each club's main park(s) as written in the game logs (substring match); a regional park leaves the home side unknown
NPB_PARKS = (("東京ドーム", "Yomiuri Giants"), ("甲子園", "Hanshin Tigers"), ("バンテリン", "Chunichi Dragons"),
             ("ナゴヤドーム", "Chunichi Dragons"), ("横浜", "Yokohama DeNA BayStars"), ("マツダ", "Hiroshima Toyo Carp"),
             ("神宮", "Tokyo Yakult Swallows"), ("PayPay", "Fukuoka SoftBank Hawks"), ("ペイペイ", "Fukuoka SoftBank Hawks"),
             ("エスコン", "Hokkaido Nippon-Ham Fighters"), ("札幌ドーム", "Hokkaido Nippon-Ham Fighters"),
             ("京セラ", "Orix Buffaloes"), ("ほっと神戸", "Orix Buffaloes"), ("楽天", "Tohoku Rakuten Golden Eagles"),
             ("ベルーナ", "Saitama Seibu Lions"), ("メットライフ", "Saitama Seibu Lions"), ("西武ドーム", "Saitama Seibu Lions"),
             ("ZOZO", "Chiba Lotte Marines"))


def npb_ja_team_links(c: Cache, season: int) -> list:
    """Japanese team-season articles reached by links: en NPB season article -> its ja interlanguage page -> team links."""
    soup, _ = c.soup(f"{WIKI}{season}_Nippon_Professional_Baseball_season", "npb_wiki")
    ja_url = None
    if soup is not None:
        a = soup.find("a", attrs={"lang": "ja"}, href=True) or soup.find("a", class_="interlanguage-link-target", hreflang="ja")
        if a:
            ja_url = a["href"]
    if not ja_url:
        return []
    jsoup, _ = c.soup(ja_url, "npb_jawiki")
    if jsoup is None:
        return []
    names = "|".join(re.escape(t) for t in NPB_TEAMS if len(t) > 4)
    return wiki_links(jsoup, rf"/wiki/{season}年の({names})$")


def parse_npb_ja_team_page(soup, season: int, team: str, url: str, out: dict) -> None:
    comp = "Baseball/NPB"
    # staff navbox: 監督 / 一軍コーチ / 二軍監督・コーチ
    for nb in soup.find_all("table", class_="navbox-inner"):
        for r in nb.find_all("tr"):
            th, td = r.find("th"), r.find("td")
            if not th or not td:
                continue
            role = txt(th)
            if role not in ("監督", "一軍コーチ", "二軍監督・コーチ", "コーチ", "ヘッドコーチ"):
                continue
            text = txt(td)
            for m in re.finditer(r"(\d{1,3})\s+([^\s（(]+(?:\s[^\s（(0-9]+)?)\s*(?:[（(]([^）)]*)[）)])?", text):
                out["COACHES"].append(dict(competition=comp, season=season, team=team, person=m.group(2),
                                           role={"監督": "manager"}.get(role, f"{role}: {m.group(3) or ''}".strip(": ")),
                                           uniform_number=m.group(1), source="jawiki_navbox", source_url=url))
    # game logs: # | 日付 | 対戦相手 | スコア | 勝利投手 | 敗戦投手 | セーブ | 本塁打 | 球場 | 勝敗
    for t in soup.find_all("table", class_="wikitable"):
        rows = t.find_all("tr")
        if not rows:
            continue
        head = [txt(c) for c in rows[0].find_all(["th", "td"])]
        if "スコア" not in head or "日付" not in head:
            continue
        col = {h: i for i, h in enumerate(head)}
        sec = t.find_previous(["h2", "h3", "h4"])
        sec_t = txt(sec) if sec else ""
        holder = t.find_parent("table", class_="toccolours")
        if holder is not None and holder.find("tr"):
            sec_t += " " + txt(holder.find("tr"))
        game_type = "postseason" if re.search(r"ポストシーズン|クライマックス|日本シリーズ", sec_t) else "regular"
        vis = next((h for h in head if h.startswith("ビジター")), None)
        hom = next((h for h in head if h.startswith("ホーム")), None)
        if "対戦相手" not in col:
            if vis and hom:
                parse_npb_explicit_table(rows, col, vis, hom, season, sec_t, url, out)
            continue
        for r in rows[1:]:
            cells = [txt(x) for x in r.find_all(["td", "th"])]
            if len(cells) < len(head):
                continue
            sc = cells[col["スコア"]].replace("‐", "-").replace("－", "-")
            m = re.match(r"^(\d+)(x?)\s*-\s*(\d+)(x?)", sc)
            md = re.match(r"(\d{1,2})月(\d{1,2})日", cells[col["日付"]])
            if not m or not md:
                continue
            opp = NPB_TEAMS.get(re.sub(r"\s.*$", "", cells[col["対戦相手"]]))
            if not opp:
                out["unmatched"].append((season, team, cells[col["対戦相手"]]))
                continue
            pick = lambda k: cells[col[k]] if k in col else ""  # noqa: E731
            out["_npb_logs"].append(dict(
                season=season, game_type=game_type, team=team, opp=opp, date=date(season, int(md.group(1)), int(md.group(2))).isoformat(),
                us=int(m.group(1)), them=int(m.group(3)), walkoff_us=bool(m.group(2)), walkoff_them=bool(m.group(4)),
                venue=pick("球場"), win=pick("勝利投手"), loss=pick("敗戦投手"), save=pick("セーブ"), hr=pick("本塁打"),
                record=pick("勝敗"), url=url))
    parse_player_tables(soup, comp, season, team, url, out, source="jawiki_team_stats")


def parse_npb_explicit_table(rows, col, vis, hom, season, section, url, out) -> None:
    """Series tables that name the visiting (top) and home (bottom) club: 日付 | 試合 | ビジター球団（先攻） | スコア | ホーム球団（後攻） | 開催球場."""
    for r in rows[1:]:
        cells = [txt(x) for x in r.find_all(["td", "th"])]
        if len(cells) < len(col):
            continue
        md = re.match(r"(\d{1,2})月(\d{1,2})日", cells[col["日付"]])
        m = re.match(r"^(\d+)x?\s*[-‐－]\s*(\d+)x?", cells[col["スコア"]])
        away = NPB_TEAMS.get(re.sub(r"[（(].*$", "", cells[col[vis]]).strip())
        home = NPB_TEAMS.get(re.sub(r"[（(].*$", "", cells[col[hom]]).strip())
        if not (md and m and away and home):
            continue
        d = date(season, int(md.group(1)), int(md.group(2))).isoformat()
        as_, hs = int(m.group(1)), int(m.group(2))
        inn = re.search(r"延長(\d+)回", " ".join(cells))
        out["GAMES"].append(dict(
            competition="Baseball/NPB", season=season, game_type="postseason", game_id=game_id("Baseball/NPB", d, away, home), date=d,
            start_time_local="", home_team=home, away_team=away, home_score=hs, away_score=as_,
            result="H" if hs > as_ else "A" if as_ > hs else "T", innings=int(inn.group(1)) if inn else "", scheduled_innings=9,
            extra_innings=1 if inn else "", dh_game_number=0, venue=cells[col["開催球場"]] if "開催球場" in col else "",
            attendance="", duration="", weather="", winning_pitcher="", losing_pitcher="", save_pitcher="", home_hr="",
            away_hr="", umpires="", perspectives=1, score_conflict=0, source="jawiki_series_table", source_url=url))


def merge_npb_logs(out: dict) -> None:
    logs = out["_npb_logs"]
    seen = Counter()                     # a club plays 143 regular-season games: later rows on its page are postseason
    for g in logs:
        if g["game_type"] == "regular":
            seen[(g["season"], g["team"])] += 1
            if seen[(g["season"], g["team"])] > 143:
                g["game_type"] = "postseason"
    venue_count = defaultdict(Counter)           # venue -> team -> games listed there
    for g in logs:
        venue_count[g["venue"]][g["team"]] += 1
    owner = {}
    for v, cnt in venue_count.items():
        (t1, n1), *rest = cnt.most_common() + [(None, 0)]
        owner[v] = t1 if n1 >= 30 else None     # a club's main park appears 60+ times in its own log
    groups = defaultdict(list)
    for g in logs:
        pair = tuple(sorted((g["team"], g["opp"])))
        groups[(g["season"], g["date"], pair)].append(g)
    for (season, d, pair), views in sorted(groups.items()):
        by_team = defaultdict(list)
        for v in views:
            by_team[v["team"]].append(v)
        n = max(len(x) for x in by_team.values())
        for k in range(n):
            vs = [x[k] for x in by_team.values() if k < len(x)]
            base = vs[0]
            venue = base["venue"]
            home = None
            fixed = [t for v, t in NPB_PARKS if v in venue]
            if fixed and fixed[0] in pair:
                home = fixed[0]
            elif "京セラ" in venue and "Hanshin Tigers" in pair:     # Hanshin's August home games at Osaka Dome
                home = "Hanshin Tigers"
            elif owner.get(venue) in pair:
                home = owner[venue]
            elif base["walkoff_us"]:
                home = base["team"]
            elif base["walkoff_them"]:
                home = base["opp"]
            team_score = {base["team"]: base["us"], base["opp"]: base["them"]}
            conflict = int(any({v["team"]: v["us"], v["opp"]: v["them"]} != team_score for v in vs))
            known = bool(home)
            if home:
                away = pair[1] if home == pair[0] else pair[0]
            else:
                home, away = base["team"], base["opp"]      # listed as team/opponent; home side unknown (see note)
            hs, as_ = team_score[home], team_score[away]
            gid = game_id("Baseball/NPB", d, away, home) + (f"-{k + 1}" if n > 1 else "")
            out["GAMES"].append(dict(
                competition="Baseball/NPB", season=season, game_type=base["game_type"], game_id=gid, date=d, start_time_local="",
                home_team=home, away_team=away, home_score=hs, away_score=as_, result="H" if hs > as_ else "A" if as_ > hs else "T",
                innings="", scheduled_innings=9, extra_innings="", dh_game_number=k + 1 if n > 1 else 0, venue=venue, attendance="",
                duration="", weather="", winning_pitcher=first(vs, "win"), losing_pitcher=first(vs, "loss"),
                save_pitcher=first(vs, "save"), home_hr="", away_hr="", umpires="",
                home_record_after=next((v["record"] for v in vs if v["team"] == home), ""),
                away_record_after=next((v["record"] for v in vs if v["team"] == away), ""),
                perspectives=len(vs), score_conflict=conflict,
                source="jawiki_team_game_logs" + ("" if known else "|home_side_unknown"),
                source_url=" ".join(sorted({v["url"] for v in vs}))))


# ====================================================================================== other competitions (season articles)
OTHER = (
    # (competition, hub article, season-article regex with {y}, game_type of linescores)
    ("Baseball/NPB", "Nippon_Professional_Baseball", r"/wiki/{y}_(Nippon_Professional_Baseball_season|Japan_Series|Pacific_League_Climax_Series|Central_League_Climax_Series)$", "postseason"),
    ("Baseball/KBO", "KBO_League", r"/wiki/{y}_(KBO_League_season|Korean_Series)$", "postseason"),
    ("Baseball/CPBL", "Chinese_Professional_Baseball_League", r"/wiki/{y}_(CPBL_season|Chinese_Professional_Baseball_League_season|Taiwan_Series)$", "postseason"),
    ("Baseball/LMB", "Mexican_League", r"/wiki/{y}_(Mexican_League_season|Serie_del_Rey)$", "postseason"),
    ("Baseball/AAA International League", "International_League", r"/wiki/{y}_International_League_season$", "postseason"),
    ("Baseball/AAA Pacific Coast League", "Pacific_Coast_League", r"/wiki/{y}_Pacific_Coast_League_season$", "postseason"),
    ("Baseball/Caribbean Series", "Caribbean_Series", r"/wiki/{y}_Caribbean_Series$", "tournament"),
    ("Baseball/NCAA Division I", "College_World_Series", r"/wiki/{y}_(NCAA_Division_I_baseball_tournament|Men's_College_World_Series)$", "tournament"),
)
SEASON_TITLES = {"Baseball/LMB": "{y}_Mexican_League_season", "Baseball/AAA International League": "{y}_International_League_season",
                 "Baseball/AAA Pacific Coast League": "{y}_Pacific_Coast_League_season", "Baseball/CPBL": "{y}_CPBL_season",
                 "Baseball/KBO": "{y}_KBO_League_season"}
WBC_PAGES = ("2023_World_Baseball_Classic", "2023_World_Baseball_Classic_Pool_A", "2023_World_Baseball_Classic_Pool_B",
             "2023_World_Baseball_Classic_Pool_C", "2023_World_Baseball_Classic_Pool_D",
             "2023_World_Baseball_Classic_knockout_stage", "2023_World_Baseball_Classic_championship_game")


def build_wikipedia(c: Cache, out: dict) -> None:
    # ---- MLB: season articles (standings, postseason links) and the 30 team-season articles each year
    for season in SEASONS:
        teams, ssoup = mlb_team_seasons(c, season)
        if ssoup is None:
            out["notes"].append(f"MLB {season}: season article unavailable")
            continue
        parse_standings(ssoup, "Baseball/MLB", season, quote_url(f"{WIKI}{season}_Major_League_Baseball_season"), out, min_rows=4)
        names = {}
        for u in teams:
            full = urllib.parse.unquote(u).split("/wiki/")[1][5:-7].replace("_", " ")
            names[u] = full
        nick_to_team = {MLB_NICK[f]: f for f in names.values()}
        for u, full in names.items():
            soup, qu = c.soup(u, "mlb_wiki")
            if soup is not None:
                parse_mlb_team_page(soup, season, full, qu, out, nick_to_team)
        out["mlb_team_pages"][season] = len(names)
        post = wiki_links(ssoup, rf"/wiki/{season}_(American_League|National_League)_(Wild_Card_(Game|Series)|Division_Series|Championship_Series)$|/wiki/{season}_World_Series$")
        abbr = lambda a, name: next((f for f in names.values() if MLB_NICK[f] == MLB_ABBR.get(clean_wt(a).upper())), name)  # noqa: E731
        for u in post:
            soup, qu = c.soup(u, "mlb_wiki_post")
            if soup is not None:
                parse_linescores(soup, "Baseball/MLB", season, qu, "postseason", out, team_map=abbr)
        c.save()
    merge_mlb_logs(out)
    # ---- NPB: Japanese team-season articles
    for season in SEASONS:
        for u in npb_ja_team_links(c, season):
            name_ja = urllib.parse.unquote(u).split("年の", 1)[1]
            soup, qu = c.soup(u, "npb_jawiki")
            if soup is not None:
                before = len(out["_npb_logs"])
                parse_npb_ja_team_page(soup, season, NPB_TEAMS.get(name_ja, name_ja), qu, out)
                out["npb_team_pages"][(season, NPB_TEAMS.get(name_ja, name_ja))] = len(out["_npb_logs"]) - before
        c.save()
    merge_npb_logs(out)
    # ---- other competitions: season articles reached from each hub article
    for comp, hub, pat, gtype in OTHER:
        hsoup, _ = c.soup(WIKI + hub, "other_wiki")
        if hsoup is None:
            out["notes"].append(f"{comp}: hub article unavailable")
            continue
        for season in SEASONS:
            links = wiki_links(hsoup, pat.format(y=season))
            if not links and comp in SEASON_TITLES:     # hub does not link it: the standard article title (a 404 is logged)
                links = [WIKI + SEASON_TITLES[comp].format(y=season)]
            if not links:
                out["notes"].append(f"{comp} {season}: no season article linked from {hub}")
            for u in links:
                soup, qu = c.soup(u, "other_wiki")
                if soup is None:
                    continue
                if comp != "Baseball/NPB" or "season" in u:
                    parse_standings(soup, comp, season, qu, out)
                    parse_manager_tables(soup, comp, season, qu, out)
                n = parse_linescores(soup, comp, season, qu, gtype, out)
                if n == 0:
                    parse_series_tables(soup, comp, season, qu, gtype, out)
        c.save()
    for page in WBC_PAGES:
        soup, qu = c.soup(WIKI + page, "wbc_wiki")
        if soup is None:
            continue
        gtype = "pool" if "Pool" in page else "knockout"
        parse_linescores(soup, "Baseball/World Baseball Classic", 2023, qu, gtype, out)
        if "Pool" in page:
            parse_standings(soup, "Baseball/World Baseball Classic", 2023, qu, out)


# ====================================================================================== source attempts (6 Dec 2026)
# status per the brief: ALLOWED / NO_RULES_FILE / BLOCKED_FOR_AI / RULES_UNKNOWN / TERMS_REFUSED / TECHNICAL_FAILURE /
# LOGIN_OR_KEY / NO_DATA. Robots statuses are from `python -m ml source-audit`; terms decisions name the page read.
SOURCE_ATTEMPTS = (
    ("cran.r-project.org/src/contrib/Lahman_14.0-0.tar.gz", "ALLOWED", "USED: Lahman database 2025 edition (MLB through 2025) in the CRAN Lahman package; GPL package, Sean Lahman copyright holder, database CC BY-SA"),
    ("en.wikipedia.org/wiki/", "ALLOWED", "USED: article pages only; CC BY-SA 4.0; Wikimedia Terms of Use read (foundation.wikimedia.org/wiki/Policy:Terms_of_Use): no abusive/disruptive automated use; 1.5 s per request"),
    ("ja.wikipedia.org/wiki/", "ALLOWED", "USED: NPB team-season articles (game logs, staff, player tables); CC BY-SA 4.0"),
    ("en.wikipedia.org/w/api.php", "BLOCKED_FOR_AI", "not used"),
    ("sabr.org/lahman-database/", "ALLOWED", "Lahman home; read for edition and links only"),
    ("sabr.box.com/shared/static/...", "BLOCKED_FOR_AI", "Lahman download links redirect to sabr.box.com/public/static/ which Box blocks for AI agents; not used (CRAN copy used instead)"),
    ("github.com/chadwickbureau/baseballdatabank", "NO_DATA", "HTTP 404: repository no longer available"),
    ("github.com/chadwickbureau/retrosheet", "ALLOWED", "not used: a copy of Retrosheet, which blocks AI agents (mirror rule)"),
    ("www.retrosheet.org", "BLOCKED_FOR_AI", "all eight agents blocked; game logs/box scores not reachable"),
    ("statsapi.mlb.com", "TERMS_REFUSED", "robots NO_RULES_FILE; MLBAM copyright notice: individual, non-commercial, non-bulk use (repo standing decision)"),
    ("baseballsavant.mlb.com", "TERMS_REFUSED", "robots ALLOWED; page footer: (c) MLB Advanced Media, links to MLB Terms of Use (www.mlb.com/official-information/terms-of-use): personal, non-commercial home use; no reproduction/derivative works without written permission"),
    ("www.mlb.com", "TERMS_REFUSED", "robots ALLOWED; MLB Terms of Use (read) cover MLB.com, club sites and all MLBAM products"),
    ("www.milb.com", "TERMS_REFUSED", "robots ALLOWED; MLB Terms of Use expressly cover MiLB.com (AAA International League / Pacific Coast League box scores)"),
    ("gdx.mlb.com/components/copyright.txt", "RULES_UNKNOWN", "403 on robots; notice not re-read"),
    ("www.worldbaseballclassic.com", "RULES_UNKNOWN", "not used; WBC 2023 games taken from Wikipedia line scores"),
    ("www.fangraphs.com (pages and /api/leaders/)", "TECHNICAL_FAILURE", "robots ALLOWED but HTTP 403 to the fetcher, so the terms page could not be read; not used (wOBA/wRC+/xFIP stay missing)"),
    ("www.baseball-reference.com", "RULES_UNKNOWN", "403 on robots.txt"),
    ("www.baseball-reference.com/register/", "RULES_UNKNOWN", "403 on robots.txt"),
    ("npb.jp", "TERMS_REFUSED", "robots NO_RULES_FILE; footer on npb.jp: secondary use and unauthorised reproduction of posted information strictly prohibited; /policy/ is a privacy policy only"),
    ("www.koreabaseball.com", "BLOCKED_FOR_AI", "all eight agents blocked"),
    ("eng.koreabaseball.com", "TECHNICAL_FAILURE", "robots ALLOWED, but scoreboard/date navigation is ASP.NET postback (POST only); the KBO blocks AI on its main site; not used"),
    ("mykbostats.com", "TERMS_REFUSED", "robots NO_RULES_FILE; terms (mykbostats.com/tos, read) allow automated tools but forbid using the content to run or promote sports betting or help others bet -- held for the owner's decision, not downloaded"),
    ("www.statiz.co.kr", "BLOCKED_FOR_AI", ""), ("statiz.sporki.com", "RULES_UNKNOWN", "URLError"),
    ("sports.news.naver.com/kbaseball/", "BLOCKED_FOR_AI", ""), ("www.kbreport.com", "RULES_UNKNOWN", "URLError"),
    ("www.cpbl.com.tw", "TECHNICAL_FAILURE", "robots NO_RULES_FILE; footer: all rights reserved; schedule/box data loaded by POST with an anti-forgery token; not used"),
    ("en.cpbl.com.tw", "NO_RULES_FILE", "same platform as www.cpbl.com.tw; not used"),
    ("twbsball.dils.tku.edu.tw", "ALLOWED", "Taiwan baseball wiki; not used in this round (terms not reviewed)"),
    ("www.rebas.tw", "ALLOWED", "not used in this round (terms not reviewed)"),
    ("www.lmb.com.mx", "TECHNICAL_FAILURE", "robots ALLOWED; pages render client-side and the data feed is not in the page; images from mlbstatic (MLB-powered stats); not used"),
    ("www.lmp.mx", "RULES_UNKNOWN", "403"), ("www.lidom.com", "ALLOWED", "not used: winter-league stats pages are client-rendered"),
    ("www.lvbp.com", "ALLOWED", "not used in this round"),
    ("baseball.yahoo.co.jp", "NO_RULES_FILE", "not used: commercial portal; terms not reviewed"),
    ("baseball-data.com", "BLOCKED_FOR_AI", ""), ("www.nikkansports.com", "BLOCKED_FOR_AI", ""),
    ("www.baseball-lab.jp", "RULES_UNKNOWN", "URLError"), ("www.mlbpro.jp", "RULES_UNKNOWN", "URLError"),
    ("www.espn.com", "BLOCKED_FOR_AI", ""), ("www.cbssports.com", "BLOCKED_FOR_AI", "GPTBot"),
    ("www.ncaa.com", "BLOCKED_FOR_AI", ""), ("stats.ncaa.org", "RULES_UNKNOWN", "403"),
    ("www.proballers.com", "BLOCKED_FOR_AI", ""),
    ("www.baseball-almanac.com", "TECHNICAL_FAILURE", "robots ALLOWED; /box-scores/ returns HTTP 403 to the fetcher"),
    ("www.thebaseballcube.com/terms.asp", "TECHNICAL_FAILURE", "robots ALLOWED; terms page returned no readable text; not used"),
    ("www.statscrew.com", "ALLOWED", "terms (statscrew.com/termsofservice) read: arbitration terms, no scraping clause found; not used in this round (minor-league standings only)"),
    ("www.rotowire.com", "TERMS_REFUSED", "terms (rotowire.com/termsandconditions.php): automated access / scraping prohibited without written consent (injuries)"),
    ("www.spotrac.com", "RULES_UNKNOWN", "403 (injured list)"), ("www.prosportstransactions.com", "RULES_UNKNOWN", "403 (injured list)"),
    ("umpscorecards.com", "NO_RULES_FILE", "not used: umpire data derived from MLBAM Statcast feeds (MLBAM terms)"),
    ("www.wbsc.org", "ALLOWED", "terms page /en/terms-of-use returned 404; not used (WBC 2023 from Wikipedia)"),
    ("www.flashscore.com / www.livesport.com", "ALLOWED", "not used: score sites that carry prices"),
    ("www.sofascore.com", "RULES_UNKNOWN", "403"),
    ("www.statmuse.com/mlb", "ALLOWED", "not used for bulk: question-answer pages, one query per page"),
)

# ====================================================================================== outputs
SOURCE_RANK = {"wikipedia_linescore": 0, "wikipedia_team_game_logs": 1, "jawiki_team_game_logs": 1, "jawiki_series_table": 2,
               "wikipedia_series_summary": 2}


def dedupe_games(rows: list) -> list:
    """One row per (competition, game_id): the richest source wins and blank fields are filled from the others."""
    best = {}
    for r in rows:
        k = (r["competition"], r["game_id"])
        if k not in best:
            best[k] = dict(r)
            continue
        a, b = best[k], r
        if SOURCE_RANK.get(b["source"].split("|")[0], 3) < SOURCE_RANK.get(a["source"].split("|")[0], 3):
            a, b = dict(b), a
        for f, v in b.items():
            if str(a.get(f, "")).strip() == "" and str(v).strip() != "":
                a[f] = v
        if a["source_url"] != b["source_url"]:
            a["source_url"] = " ".join(sorted(set(a["source_url"].split()) | set(b["source_url"].split())))
            a["perspectives"] = max(int(a.get("perspectives") or 1), int(b.get("perspectives") or 1))
        if (a["home_score"], a["away_score"]) != (b["home_score"], b["away_score"]):
            a["score_conflict"] = 1
        best[k] = a
    return list(best.values())


def dedupe_coaches(rows: list) -> list:
    best = {}
    for r in rows:
        k = (r["competition"], r["season"], r["team"], r["person"], r["role"])
        if k in best:
            for f, v in r.items():
                if str(best[k].get(f, "")).strip() == "" and str(v).strip() != "":
                    best[k][f] = v
            if r["source"] not in best[k]["source"]:
                best[k]["source"] += "|" + r["source"]
        else:
            best[k] = dict(r)
    return list(best.values())


EXPECTED = {"Baseball/MLB": 2430, "Baseball/NPB": 858, "Baseball/KBO": 720}
KEY_FIELDS = {
    "GAMES": ("date", "home_team", "away_team", "home_score", "away_score", "innings", "extra_innings", "dh_game_number", "venue",
              "attendance", "start_time_local", "weather", "umpires", "winning_pitcher", "losing_pitcher", "save_pitcher"),
    "TEAM_GAME_STATS": ("runs", "hits", "errors", "innings_line", "home_runs_hitters"),
    "PLAYER_SEASON_BATTING": ("PA", "AB", "H", "HR", "BB", "SO", "SB", "OBP", "SLG", "K_pct", "BB_pct"),
    "PLAYER_SEASON_PITCHING": ("IP", "ER", "SO", "BB", "HR", "BFP", "ERA", "FIP", "K_pct", "BB_pct"),
    "ROSTERS": ("player", "uniform_number", "position_group", "games_all"),
    "COACHES": ("person", "role"),
    "STANDINGS": ("wins", "losses", "pct", "games_behind"),
    "TEAM_SEASON_STATS": ("R", "RA", "E", "DP", "park_factor_batting", "attendance", "FIP"),
    "PLAYER_SEASON_FIELDING": ("POS", "G", "PO", "A", "E", "DP"),
}


def coverage(tables: dict) -> list:
    out = []
    for name, rows in tables.items():
        if name not in KEY_FIELDS or name == "PLAYERS":
            continue
        groups = defaultdict(list)
        for r in rows:
            groups[(r.get("competition", ""), r.get("season", ""))].append(r)
        for (comp, season), rs in sorted(groups.items(), key=lambda x: (x[0][0], str(x[0][1]))):
            exp = found = ""
            note = ""
            if name == "GAMES":
                reg = [r for r in rs if r["game_type"] == "regular"]
                found = len(reg) if reg else len(rs)
                exp = EXPECTED.get(comp, "") if reg else ""
                if comp == "Baseball/MLB" and reg:
                    two = sum(1 for r in reg if int(r["perspectives"]) == 2)
                    note = (f"regular {len(reg)} + postseason {len(rs) - len(reg)}; {two} games confirmed by both teams' logs; "
                            f"{sum(int(r['score_conflict']) for r in reg)} score conflicts")
                elif comp == "Baseball/NPB" and reg:
                    unk = sum(1 for r in reg if "home_side_unknown" in r["source"])
                    note = f"regular {len(reg)} from team pages that carry game logs; home side unknown for {unk}"
                else:
                    note = "postseason/tournament games only (line scores or series tables)"
            out.append(dict(competition=comp, season=season, table=name, field="*", rows=len(rs), filled_pct="",
                            games_expected=exp, games_found=found, completeness_note=note))
            for f in KEY_FIELDS[name]:
                filled = sum(1 for r in rs if str(r.get(f, "")).strip() not in ("", "None"))
                out.append(dict(competition=comp, season=season, table=name, field=f, rows=len(rs),
                                filled_pct=round(100 * filled / len(rs), 1) if rs else 0, games_expected="", games_found="",
                                completeness_note=""))
    return out


def write_all(c: Cache, out: dict, folder: Path = OUT) -> dict:
    folder.mkdir(parents=True, exist_ok=True)
    out["GAMES"] = dedupe_games(out["GAMES"])
    out["COACHES"] = dedupe_coaches(out["COACHES"])
    gids = {(r["competition"], r["game_id"]) for r in out["GAMES"]}
    seen_tg, tgs = set(), []
    for r in out["TEAM_GAME_STATS"]:
        k = (r["competition"], r["game_id"], r["side"])
        if k not in seen_tg and (r["competition"], r["game_id"]) in gids:
            seen_tg.add(k)
            tgs.append(r)
    out["TEAM_GAME_STATS"] = tgs
    bat_fields = list(BAT_FIELDS) + sorted({k for r in out["PLAYER_SEASON_BATTING"] for k in r} - set(BAT_FIELDS))
    pit_fields = list(PIT_FIELDS) + sorted({k for r in out["PLAYER_SEASON_PITCHING"] for k in r} - set(PIT_FIELDS))
    specs = {"GAMES": GAME_FIELDS, "TEAM_GAME_STATS": TEAM_GAME_FIELDS, "STANDINGS": STANDING_FIELDS, "COACHES": COACH_FIELDS,
             "ROSTERS": ROSTER_FIELDS, "PLAYERS": PLAYER_FIELDS, "PLAYER_SEASON_BATTING": bat_fields,
             "PLAYER_SEASON_PITCHING": pit_fields, "PLAYER_SEASON_FIELDING": FLD_FIELDS, "TEAM_SEASON_STATS": TEAM_SEASON_FIELDS}
    counts = {}
    for name, fields in specs.items():
        fields = [f for f in fields if not PRICE_WORDS.search(f) or f in ("innings_line",)]
        rows = out[name]
        rows.sort(key=lambda r: tuple(str(r.get(k, "")) for k in ("competition", "season", "date", "team", "game_id", "player_id")))
        _write(folder / f"{name}.csv", fields, rows)
        counts[name] = len(rows)
    _write(folder / "COVERAGE.csv", ("competition", "season", "table", "field", "rows", "filled_pct", "games_expected",
                                     "games_found", "completeness_note"), coverage({k: out[k] for k in specs}))
    # receipts: every cached body this build read (URL, retrieval time, SHA-256), new or from earlier runs
    rec_path = folder / "RECEIPTS.csv"
    old = []
    if rec_path.exists():
        with open(rec_path, newline="", encoding="utf-8") as fh:
            old = list(csv.DictReader(fh))
    have = {(r["url"], r["sha256"]) for r in old}
    for u in sorted(c.used):
        e = c.index.get(u, {})
        if e.get("sha256") and (u, e["sha256"]) not in have:
            old.append(dict(dataset=e.get("dataset", ""), url=u, retrieved_at=e["retrieved_at"], bytes=e["bytes"],
                            sha256=e["sha256"], cache_file=e["sha256"]))
            have.add((u, e["sha256"]))
    _write(rec_path, ("dataset", "url", "retrieved_at", "bytes", "sha256", "cache_file"), old)
    _write(folder / "SOURCE_ATTEMPTS.csv", ("url_or_host", "status", "note"),
           [dict(url_or_host=a, status=b, note=n) for a, b, n in SOURCE_ATTEMPTS])
    remembered = [dict(url=u, dataset=e.get("dataset", ""), error=e["failed"], at=e.get("retrieved_at", ""))
                  for u, e in sorted(c.index.items()) if e.get("failed") and u not in {f["url"] for f in c.failures}]
    _write(folder / "FETCH_FAILURES.csv", ("url", "dataset", "error", "at"), c.failures + remembered)
    _write(folder / "UNMATCHED_OPPONENTS.csv", ("season", "team", "text"),
           [dict(season=a, team=b, text=t) for a, b, t in sorted(set(out["unmatched"]))])
    _write(folder / "NORMALIZATION_RECEIPT.csv", ("normalized_at", "code_sha256", "lahman_fip_constants", "notes"),
           [dict(normalized_at=_now(), code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                 lahman_fip_constants=json.dumps(out.get("lahman_cfip", {})), notes=" | ".join(out["notes"])[:2000])])
    return counts


def build(cache: Path = DEFAULT_CACHE, offline: bool = False, folder: Path = OUT) -> dict:
    c = Cache(cache, offline=offline)
    out = defaultdict(list)
    out["notes"], out["mlb_team_pages"], out["npb_team_pages"] = [], {}, {}
    build_lahman(c, out)
    out["lahman_seasons"] = sorted({r["season"] for r in out["TEAM_SEASON_STATS"]})
    try:
        build_wikipedia(c, out)
    finally:
        c.save()
    counts = write_all(c, out, folder)
    counts["fetched_now"] = c.fetched
    counts["failures"] = len(c.failures)
    counts["mlb_team_pages"] = out["mlb_team_pages"]
    counts["npb_team_pages_with_logs"] = sum(1 for v in out["npb_team_pages"].values() if v)
    counts["npb_team_pages"] = len(out["npb_team_pages"])
    return counts


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", type=Path, default=DEFAULT_CACHE, help="folder OUTSIDE the repository for raw bodies")
    ap.add_argument("--offline", action="store_true", help="rebuild from cached bodies only")
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args(argv)
    print(json.dumps(build(a.cache, a.offline, a.out), default=str, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
