"""Rugby league bulk stats, 2021-2026 (BULK-v2, repo release v30.1).

Usage (run from the repository root; the cache must sit OUTSIDE the repository):

    python -m ml.bulk.rugby_league --cache ~/sports_bulk_cache/rugby_league download-rlp     [--years 2021,...]
    python -m ml.bulk.rugby_league --cache ~/sports_bulk_cache/rugby_league download-nrlcom  [--years 2021,...]
    python -m ml.bulk.rugby_league --cache ~/sports_bulk_cache/rugby_league build            (offline rebuild)

Every request goes through ``ml.bulk_history.fetch`` (the one checked fetcher: robots for all eight AI agent names, redirect
checks). ``Fetcher`` below adds a url->sha256 index in the cache (a re-run never re-downloads), at least 1.2 s between requests
to one host, and back-off on 429/5xx (30 s, 120 s, then give up and log).

Sources and terms decisions (read through the fetcher on 6 Dec 2026):

- Rugby League Project (www.rugbyleagueproject.org; Shawn Dollin, Andrew Ferguson, Tim Costello). robots ALLOWED. No terms of
  use page exists; /about/ says the aim is information "easily accessible, fast and free for all"; /privacy covers personal
  data only; footer is a plain copyright line. Nothing forbids automated collection or reuse with attribution -> USED for the
  committed tables: results, HT score, scrums and penalties counts, scoresheets (tries, goals made/attempted, field goals,
  sin bins, send-offs per player), full team lists with positions and captains, head coach per match, referee and other
  officials, venue, crowd. Attribution is carried in every row (source column).
- nrl.com (draw JSON ``/draw/data?competition=&season=&round=`` and the match-centre JSON ``<matchCentreUrl>data`` that the
  site's own pages call). robots ALLOWED. Terms of use (https://www.nrl.com/terms-of-use/) allow download "only for their own
  private, non-commercial use" and say no part "may be reproduced, copied, published ... without our prior written consent";
  the draw JSON's own disclaimer says reproduction of the draw "is permitted only with prior written approval of the NRL".
  Repository precedent (TennisMyLife: research use allowed, redistribution not -> only aggregates committed) applies: the
  repository is public, so nrl.com row-level tables (team stats, player stats, timeline, team lists, officials) are written
  ONLY to a private folder in the cache (``<cache>/private_nrlcom_tables/v30.1``) for the owner's own use, and only
  team-season aggregates (TEAM_SEASON_STATS_NRLCOM.csv) enter the repository. Odds fields that the draw JSON can carry are
  never read.

Captured today means known today: these rows are history for future cards and studies, never point-in-time evidence for a
past forecast. Golden point: extra_time is Y when nrl.com's match clock passed
80:00 or the source marks golden point; blank when no source says.
"""
from __future__ import annotations

import argparse
import csv
import html
import io
import json
import re
import time
import urllib.error
import urllib.parse
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

from ml.bulk_history import _write, fetch
from ml.source_access import SourceAccessError

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "research" / "bulk_history" / "rugby_league" / "v30.1"
DEFAULT_CACHE = (Path.home() / "sports_bulk_cache/rugby_league")
YEARS = (2021, 2022, 2023, 2024, 2025, 2026)
RLP = "https://www.rugbyleagueproject.org"
NRL = "https://www.nrl.com"
# a price-like column: odds, spread, price, moneyline, ats, implied, betting, wager, handicap as a name token, or a name ending in
# "line" (totals line, spread line); sporting words such as line_breaks, lineouts and lineups pass
PRICE_WORDS = re.compile(r"(^|_)(odds|spreads?|prices?|moneyline|ats|implied|betting|bets?|wager|handicap|over_under)(_|$)|(^|_)line$",
                         re.I)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ============================================================ fetcher (shared with ml.bulk.rugby_union)
class Fetcher:
    """Cache-first, polite wrapper around ml.bulk_history.fetch (the one checked fetcher).

    url_index.json maps url -> sha256 (or FAILED:<why>) so a re-run never re-downloads; receipts.jsonl keeps every fetch receipt
    across runs; attempts.jsonl keeps refusals and failures. offline=True never touches the network (rebuilds)."""

    def __init__(self, cache: Path, dataset: str, delay: float = 1.2, offline: bool = False, index_name: str = "url_index.json"):
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.dataset, self.delay, self.offline = dataset, delay, offline
        # one index file per concurrent downloader (url_index*.json); every reader sees all of them merged
        self.index_path = self.cache / index_name
        self.index = {}
        for p in sorted(self.cache.glob("url_index*.json")):
            if p != self.index_path:
                self.index.update(json.loads(p.read_text(encoding="utf-8")))
        if self.index_path.exists():
            self.index.update(json.loads(self.index_path.read_text(encoding="utf-8")))
        self.own = json.loads(self.index_path.read_text(encoding="utf-8")) if self.index_path.exists() else {}
        ap = self.cache / "attempts.jsonl"            # older runs stored every refusal alike: mark robots-unreachable ones transient
        if ap.exists():
            for line in ap.read_text(encoding="utf-8").splitlines():
                try:
                    a = json.loads(line)
                except ValueError:
                    continue
                if "RULES_UNKNOWN" in a.get("note", "") and self.index.get(a["url"]) == "FAILED:REFUSED":
                    self.index[a["url"]] = "FAILED:REFUSED:RULES_UNKNOWN"
        rp = self.cache / "receipts.jsonl"           # bodies fetched by a run that stopped before saving its index
        if rp.exists():
            for line in rp.read_text(encoding="utf-8").splitlines():
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if self.index.get(r["url"], "FAILED").startswith("FAILED") and (self.cache / r["sha256"]).exists():
                    self.index[r["url"]] = r["sha256"]
        self.last: dict[str, float] = {}
        self.dirty = 0
        self.fetched = 0
        self.retried: set[str] = set()

    def _save(self, force=False):
        self.dirty += 1
        if force or self.dirty >= 25:
            tmp = self.index_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.own, indent=0), encoding="utf-8")
            tmp.replace(self.index_path)
            self.dirty = 0

    def _log(self, name, row):
        with open(self.cache / name, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")

    def cached(self, url: str) -> bytes | None:
        ent = self.index.get(url)
        if ent and not ent.startswith("FAILED") and (self.cache / ent).exists():
            return (self.cache / ent).read_bytes()
        return None

    def status(self, url: str) -> str:
        return self.index.get(url, "")

    def get(self, url: str, retry_failed: bool = False) -> bytes | None:
        body = self.cached(url)
        if body is not None or self.offline:
            return body
        ent = self.index.get(url, "")
        transient = ent == "FAILED:REFUSED:RULES_UNKNOWN" and url not in self.retried   # robots unreachable once: ask again
        if ent.startswith("FAILED") and not transient and not (retry_failed and not ent.startswith("FAILED:REFUSED")):
            return None
        self.retried.add(url)
        host = urllib.parse.urlparse(url).hostname
        note = ""
        for attempt in range(3):
            wait = self.last.get(host, 0) + self.delay - time.time()
            if wait > 0:
                time.sleep(wait)
            receipts: list = []
            try:
                raw = fetch(url, self.cache, self.dataset, receipts)
            except SourceAccessError as exc:            # refused by robots/rules: never reached another way
                self.last[host] = time.time()
                self.index[url] = self.own[url] = "FAILED:REFUSED:RULES_UNKNOWN" if "RULES_UNKNOWN" in str(exc) else "FAILED:REFUSED"
                self._log("attempts.jsonl", dict(url=url, status="REFUSED", note=str(exc)[:200], at=_now()))
                self._save(True)
                return None
            except urllib.error.HTTPError as exc:
                self.last[host] = time.time()
                if exc.code == 429 or exc.code >= 500:
                    note = f"HTTP{exc.code}"
                    time.sleep((30, 120, 0)[attempt])
                    continue
                self.index[url] = self.own[url] = f"FAILED:HTTP{exc.code}"
                self._log("attempts.jsonl", dict(url=url, status=f"HTTP{exc.code}", note="", at=_now()))
                self._save()
                return None
            except Exception as exc:                    # timeouts, resets: back off, give up after 3 tries
                self.last[host] = time.time()
                note = type(exc).__name__ + ":" + str(exc)[:120]
                time.sleep((30, 120, 0)[attempt])
                continue
            self.last[host] = time.time()
            rec = receipts[-1]
            self._log("receipts.jsonl", rec)
            self.index[url] = self.own[url] = rec["sha256"]
            self.fetched += 1
            self._save()
            return raw
        self.index[url] = self.own[url] = "FAILED:RETRIES"
        self._log("attempts.jsonl", dict(url=url, status="TECHNICAL_FAILURE", note=note, at=_now()))
        self._save(True)
        return None

    def text(self, url: str, **kw) -> str | None:
        b = self.get(url, **kw)
        return None if b is None else b.decode("utf-8", "replace")

    def json(self, url: str, **kw):
        b = self.get(url, **kw)
        if b is None:
            return None
        try:
            return json.loads(b)
        except ValueError:
            return None

    def close(self):
        self._save(True)

    def receipts(self) -> list[dict]:
        p = self.cache / "receipts.jsonl"
        if not p.exists():
            return []
        seen, out = set(), []
        for line in p.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if (r["url"], r["sha256"]) not in seen:
                seen.add((r["url"], r["sha256"]))
                out.append(r)
        return out

    def attempts(self) -> list[dict]:
        p = self.cache / "attempts.jsonl"
        return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []


def write_csv(path: Path, rows: list[dict], fields=None) -> None:
    """UTF-8, \\n endings; header = given fields or union of keys in first-seen order. Refuses price-like columns."""
    if fields is None:
        fields, seen = [], set()
        for r in rows:
            for k in r:
                if k not in seen:
                    seen.add(k)
                    fields.append(k)
    bad = [f for f in fields if PRICE_WORDS.search(f)]
    if bad:
        raise ValueError(f"price-like column(s) refused: {bad}")
    _write(path, fields, rows)


def write_split(out: Path, name: str, rows: list[dict], fields, limit: int = 45_000_000) -> list[str]:
    """<name>.csv, or one <name>_<competition>.csv per competition when the single file would pass ~45 MB (50 MB cap)."""
    for old in out.glob(f"{name}*.csv"):
        old.unlink()
    size = sum(len(",".join(str(r.get(k, "")) for k in fields)) + 1 for r in rows)
    if size < limit:
        write_csv(out / f"{name}.csv", rows, fields)
        return [f"{name}.csv"]
    groups = defaultdict(list)
    for r in rows:
        groups[re.sub(r"\W+", "_", r["competition"].split("/")[-1]).strip("_")].append(r)
    for key, rr in groups.items():
        write_csv(out / f"{name}_{key}.csv", rr, fields)
    return [f"{name}_{k}.csv" for k in groups]


def clean(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = html.unescape(s).replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip()


def num(s):
    s = clean(str(s)).replace(",", "")
    try:
        return int(s)
    except ValueError:
        try:
            return float(s)
        except ValueError:
            return ""


MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august", "september",
                                       "october", "november", "december"], 1)}


def parse_long_date(s: str) -> str:
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+),?\s+(\d{4})", s or "")
    if not m or m.group(2).lower() not in MONTHS:
        return ""
    return date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1))).isoformat()


# ============================================================ Rugby League Project
# (competition label, regex on the calendar's competition name). First match wins; matches are de-duplicated by RLP id, so a
# finals or tour sub-competition only adds games its parent season page lacks.
RLP_TARGETS = (
    ("Rugby League/NRL", r"^Telstra NRL Premiership$|^NRL Finals$"),
    ("Rugby League/NRLW", r"NRLW Premiership"),
    ("Rugby League/State of Origin", r"^Ampol State of Origin$"),
    ("Rugby League/Women's State of Origin", r"Women's State of Origin"),
    ("Rugby League/Super League", r"^Betfred Super League$|^Betfred Super League [XVI]+ Finals$"),
    ("Rugby League/Championship", r"^Betfred Championship$"),
    ("Rugby League/League One", r"^Betfred League (One|1)$"),
    ("Rugby League/Queensland Cup", r"QLD Cup"),
    ("Rugby League/NSW Cup", r"NSW Cup"),
    ("Rugby League/Challenge Cup", r"^Betfred Challenge Cup$"),
    ("Rugby League/Internationals", r"^Senior International Matches$|^World Cup$|^Ashes Series$|^Kangaroos Tour$"),
    ("Rugby League/Women's Super League", r"Women's Super League"),
    ("Rugby League/World Club Challenge", r"World Club Challenge"),
)


def rlp_competitions(f: Fetcher, year: int) -> list[dict]:
    """Target competitions for one calendar year, with their canonical results page."""
    t = f.text(f"{RLP}/calendar/{year}/comps.html")
    out = []
    if not t:
        return out
    for cid, name in re.findall(r'<a href="/competitions/(\d+)">(.*?)</a>', t):
        name = clean(name)
        label = next((lab for lab, rx in RLP_TARGETS if re.search(rx, name, re.I)), None)
        if not label:
            continue
        ct = f.text(f"{RLP}/competitions/{cid}")
        canon = re.findall(r'<link rel="canonical" href="([^"]+)"', ct or "")
        if not canon:
            continue
        out.append(dict(year=year, cid=cid, name=name, competition=label,
                        results_url=canon[0].replace("summary.html", "results.html"), comp_url=f"{RLP}/competitions/{cid}"))
    return out


def rlp_results(page: str) -> list[dict]:
    """(match id, round label, played?) rows from a results.html page, in page order."""
    rows, rnd = [], ""
    for tr in re.findall(r"<tr>(.*?)</tr>", page, re.S):
        h = re.match(r'\s*<th colspan="\d+"><a href="[^"]+">([^<]+)</a></th>\s*$', tr)
        if h:
            rnd = clean(h.group(1))
            continue
        m = re.search(r'class="rlplnk" href="/matches/(\d+)"', tr)
        if m:
            scores = re.findall(r'<td class="(?:pad )?n">([^<]*)</td>', tr)      # some rows pad their cells
            played = len(scores) >= 2 and scores[0].strip().isdigit() and scores[1].strip().isdigit()
            rows.append(dict(rlp_id=m.group(1), round=rnd, played=played))
    return rows


def _title(s: str) -> str:
    """CHERRY-EVANS -> Cherry-Evans, O'NEILL -> O'Neill, McDONALD stays readable."""
    return re.sub(r"[A-Za-z]+", lambda m: m.group(0).capitalize(), s.lower())


def _section(t: str, sid: str) -> str:
    m = re.search(rf'<tbody id="{sid}">(.*?)</tbody>', t, re.S)
    return m.group(1) if m else ""


def _cells(tr: str) -> list[str]:
    return re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)


def _player(cell: str):
    m = re.search(r'href="/(players|coaches)/(\d+)">(.*?)</a>', cell, re.S)
    if not m:
        return None
    first = clean((re.search(r'<span class="fname">(.*?)</span>', m.group(3)) or [None, ""])[1]) if "fname" in m.group(3) else ""
    full = clean(m.group(3))
    last = full[len(first):].strip() if first and full.startswith(first) else full
    last = _title(last) if last.isupper() else last
    return dict(id=m.group(2), name=f"{first} {last}".strip(), first=first, last=last,
                captain="(c)" in cell)


def parse_rlp_match(t: str, rlp_id: str) -> dict | None:
    """One RLP match page -> game dict, team rows, player rows, team-list rows, coach rows."""
    if "match_info" not in t:
        return None
    g = dict(rlp_id=rlp_id)
    g["comp_title"] = clean((re.search(r"<h1>(.*?)</h1>", t, re.S) or [None, ""])[1])
    g["round"] = clean((re.search(r'<div id="content"><h2>(.*?)</h2>', t, re.S) or [None, ""])[1])
    head = re.search(r'<table class="program">.*?</tr>\s*<tr>(.*?)</tr>', t, re.S)
    names, scores = [], []
    if head:
        names = [clean(x) for x in re.findall(r'<span style="font-weight:600;">(.*?)</span></span>', head.group(1), re.S)]
        scores = [clean(x) for x in re.findall(r'font-size:xx-large;font-weight:700;[^"]*">([^<]*)</span>', head.group(1))]
    if len(names) != 2:
        h3 = clean((re.search(r"<h3>(.*?)</h3>", t, re.S) or [None, ""])[1])
        m = re.match(r"(.+?) (\d+)? ?(?:def\.|drew with|lost to|v\.?|vs\.?) (.+?) ?(\d+)?$", h3)
        names = [m.group(1), m.group(3)] if m else ["", ""]
        scores = [m.group(2) or "", m.group(4) or ""] if m else ["", ""]
    g["home_team"], g["away_team"] = names[0], names[1]
    g["home_score"], g["away_score"] = (num(scores[0]) if len(scores) > 0 else ""), (num(scores[1]) if len(scores) > 1 else "")
    g["result_text"] = clean((re.search(r"<h3>(.*?)</h3>", t, re.S) or [None, ""])[1])
    info = {}
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", _section(t, "match_info"), re.S):
        c = _cells(tr)
        if len(c) >= 2:
            info[clean(c[0])] = c[1]
    g["status"] = clean(info.get("Status", ""))
    g["date"] = parse_long_date(clean(info.get("Date", "")))
    g["kickoff_local"] = clean(info.get("Kick Off", "")).replace("(local time)", "").strip()
    g["referee"] = clean(info.get("Referee", ""))
    g["referee_id"] = ",".join(re.findall(r"/officials/(\d+)", info.get("Referee", "")))
    g["touch_judges"] = clean(info.get("Touch Judges", ""))
    g["video_referee"] = clean(info.get("Video Referee", "") or info.get("Video Ref", "") or info.get("Sr. Review", ""))
    v = info.get("Venue", "")
    g["venue"] = clean((re.search(r"<a[^>]*>(.*?)</a>", v) or [None, clean(v)])[1])
    g["venue_city"] = (re.search(r"\(([^)]*)\)\s*$", clean(v)) or [None, ""])[1]
    g["attendance"] = num(info.get("Crowd", ""))
    g["other_info"] = "; ".join(f"{k}={clean(x)}" for k, x in info.items()
                                if k not in ("Match URL", "Status", "Date", "Kick Off", "Referee", "Touch Judges", "Venue", "Crowd",
                                             "Video Referee", "Video Ref", "Sr. Review"))
    stats = {}
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", _section(t, "match_stats"), re.S):
        c = _cells(tr)
        if len(c) >= 4:
            stats[clean(c[0])] = (num(c[1]), num(c[3]))
    g["ht_home"], g["ht_away"] = stats.pop("Halftime Score", ("", ""))
    g["_stats"] = stats
    low = t.lower()
    g["extra_time"] = "Y" if ("golden point" in low or "extra time" in low or "extra-time" in low) else ""
    # scoresheet
    sheet = defaultdict(lambda: defaultdict(lambda: Counter()))       # side -> player id -> counter
    pinfo = {}
    label = ""
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", _section(t, "match_scoresheet"), re.S):
        c = _cells(tr)
        if len(c) != 5:
            continue
        lab = clean(re.sub(r"<abbr title=\"([^\"]+)\">.*?</abbr>", r"\1", c[2]))
        if lab:
            label = lab
        for side, pc, cc in (("home", c[0], c[1]), ("away", c[4], c[3])):
            p = _player(pc)
            if not p or not label:
                continue
            pinfo[(side, p["id"])] = p
            cnt = clean(cc)
            made, att = 1, ""
            m = re.match(r"(\d+)\s*/\s*(\d+)", cnt)
            if m:
                made, att = int(m.group(1)), int(m.group(2))
            elif cnt.isdigit():
                made = int(cnt)
            key = {"Tries": "tries", "T": "tries", "Goals": "goals", "G": "goals", "Field Goals": "field_goals",
                   "FG": "field_goals", "Sin Bin": "sin_bins", "SB": "sin_bins", "Sent Off": "send_offs", "SO": "send_offs",
                   "Penalty Try": "penalty_tries", "2 Point Field Goals": "two_point_field_goals",
                   "Field Goals (2 pt)": "two_point_field_goals", "FG-2": "two_point_field_goals"}.get(label, re.sub(r"\W+", "_", label.lower()))
            sheet[side][p["id"]][key] += made
            if att != "":
                sheet[side][p["id"]][key + "_attempts"] += att
    # team lists
    lists = []
    order = Counter()
    coaches = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", _section(t, "match_teams"), re.S):
        c = _cells(tr)
        if len(c) != 5:
            continue
        pos = clean(re.sub(r"<abbr title=\"([^\"]+)\">.*?</abbr>", r"\1", c[2]))
        if pos in ("HC", "Coach", "AC"):
            for side, pc in (("home", c[0]), ("away", c[4])):
                p = _player(pc)
                if p:
                    coaches.append(dict(side=side, coach_id=p["id"], coach_name=p["name"], role="head coach" if pos != "AC" else "assistant"))
            continue
        for side, pc, nc in (("home", c[0], c[1]), ("away", c[4], c[3])):
            p = _player(pc)
            if not p:
                continue
            order[side] += 1
            role = "interchange" if pos in ("Bench", "Interchange", "B", "I") else ("reserve" if pos in ("Reserve", "R", "Res")
                                                                                     else "starter")
            lists.append(dict(side=side, order=order[side], jersey=num(nc), position=pos, role=role, player_id=p["id"],
                              player_name=p["name"], first_name=p["first"], last_name=p["last"], captain="Y" if p["captain"] else ""))
            pinfo.setdefault((side, p["id"]), p)
    g["_sheet"], g["_lists"], g["_coaches"], g["_pinfo"] = sheet, lists, coaches, pinfo
    return g


def _label_from_title(title: str, page_label: str):
    """A UK club season page also lists its clubs' cup ties: the match page's own competition title decides the label."""
    name = re.sub(r"\b(19|20)\d{2}\b", "", title).strip()
    if re.search(r"1895 Cup|Women's Challenge Cup|Warm-?ups?|Friendl|Pre-?Season|Charity Shield|All Stars", name, re.I):
        return None
    if re.search(r"(^|\s)Challenge Cup$", name) and "Women" not in name:
        return "Rugby League/Challenge Cup"
    if "World Club Challenge" in name:
        return "Rugby League/World Club Challenge"
    return page_label


def download_rlp(f: Fetcher, years=YEARS, log=print) -> dict:
    n_comp = n_match = 0
    comps = [c for y in years for c in rlp_competitions(f, y)]
    prio = [lab for lab, _ in RLP_TARGETS]
    prio = prio[:1] + ["Rugby League/Super League", "Rugby League/State of Origin", "Rugby League/Championship",
                       "Rugby League/Challenge Cup", "Rugby League/Internationals"] + prio[1:]
    comps.sort(key=lambda c: (prio.index(c["competition"]), c["year"]))
    for c in comps:
        y = c["year"]
        if True:
            n_comp += 1
            page = f.text(c["results_url"])
            rows = rlp_results(page or "")
            if not rows:                                       # some competitions have no results page: use their own list
                page = f.text(c["comp_url"]) or ""
                rows = [dict(rlp_id=i, round="", played=True) for i in dict.fromkeys(re.findall(r'href="/matches/(\d+)"', page))]
            todo = [r for r in rows if r["played"]]
            log(f"{y} {c['competition']} {c['name']}: {len(todo)} played of {len(rows)} -> {c['results_url']}")
            for r in todo:
                f.get(f"{RLP}/matches/{r['rlp_id']}")
                n_match += 1
            f.close()
    return dict(competitions=n_comp, matches=n_match, fetched=f.fetched)


def build_rlp(f: Fetcher, years=YEARS) -> dict:
    games, teams, players, lists, coaches, gaps = [], [], [], [], [], []
    seen = set()
    for y in years:
        for c in rlp_competitions(f, y):
            page = f.text(c["results_url"])
            rows = rlp_results(page or "")
            if not rows:
                page = f.text(c["comp_url"]) or ""
                rows = [dict(rlp_id=i, round="", played=True) for i in dict.fromkeys(re.findall(r'href="/matches/(\d+)"', page))]
            for r in rows:
                if not r["played"] or r["rlp_id"] in seen:
                    continue
                url = f"{RLP}/matches/{r['rlp_id']}"
                t = f.text(url)
                g = parse_rlp_match(t, r["rlp_id"]) if t else None
                if not g:
                    gaps.append(dict(competition=c["competition"], season=y, url=url, why=f.status(url) or "not downloaded"))
                    continue
                seen.add(r["rlp_id"])
                label = _label_from_title(g["comp_title"], c["competition"])
                if label is None:                 # 1895 Cup, women's cup, warm-ups ... listed on a club season page
                    continue
                gid = f"rlp:{r['rlp_id']}"
                rnd = g["round"] or r["round"]
                stats = g.pop("_stats")
                sheet, tl, co, pinfo = g.pop("_sheet"), g.pop("_lists"), g.pop("_coaches"), g.pop("_pinfo")
                base = dict(competition=label, season=str(y), game_id=gid)
                games.append(dict(base, competition_title=g["comp_title"], sub_competition=c["name"], round=rnd, date=g["date"],
                                  kickoff_local=g["kickoff_local"], home_team=g["home_team"], away_team=g["away_team"],
                                  home_score=g["home_score"], away_score=g["away_score"], ht_home=g["ht_home"], ht_away=g["ht_away"],
                                  extra_time=g["extra_time"], status=g["status"], result_text=g["result_text"], venue=g["venue"],
                                  venue_city=g["venue_city"], attendance=g["attendance"], referee=g["referee"],
                                  referee_id=g["referee_id"], touch_judges=g["touch_judges"], video_referee=g["video_referee"],
                                  other_info=g["other_info"], source="Rugby League Project", source_url=url))
                for side, team, opp, pts, ht in (("home", g["home_team"], g["away_team"], g["home_score"], g["ht_home"]),
                                                 ("away", g["away_team"], g["home_team"], g["away_score"], g["ht_away"])):
                    tot = Counter()
                    for cnt in sheet[side].values():
                        tot.update(cnt)
                    row = dict(base, team=team, opponent=opp, side=side, points=pts, ht_points=ht,
                               tries=tot["tries"], goals=tot["goals"], goal_attempts=tot.get("goals_attempts", ""),
                               field_goals=tot["field_goals"], two_point_field_goals=tot["two_point_field_goals"],
                               penalty_tries=tot["penalty_tries"], sin_bins=tot["sin_bins"], send_offs=tot["send_offs"],
                               scoresheet_listed="Y" if sheet else "N")
                    derived = 4 * (tot["tries"] + tot["penalty_tries"]) + 2 * tot["goals"] + tot["field_goals"] + 2 * tot["two_point_field_goals"]
                    row["scoring_reconciles"] = "Y" if pts != "" and derived == pts else ("N" if sheet else "")
                    for k, (hv, av) in stats.items():
                        row[re.sub(r"\W+", "_", k.lower()).strip("_") + ("_awarded" if k == "Penalties" else "")] = hv if side == "home" else av
                    row.update(source="Rugby League Project", source_url=url)
                    teams.append(row)
                    listed = {x["player_id"] for x in tl if x["side"] == side}
                    for x in tl:
                        if x["side"] != side:
                            continue
                        cnt = sheet[side].get(x["player_id"], Counter())
                        lists.append(dict(base, team=team, side=side, order=x["order"], jersey=x["jersey"], position=x["position"],
                                          role=x["role"], captain=x["captain"], player_id=f"rlp:{x['player_id']}",
                                          player_name=x["player_name"], source="Rugby League Project", source_url=url))
                        players.append(dict(base, team=team, opponent=opp, player_id=f"rlp:{x['player_id']}", player_name=x["player_name"],
                                            jersey=x["jersey"], position=x["position"], role=x["role"], captain=x["captain"],
                                            tries=cnt["tries"], goals=cnt["goals"], goal_attempts=cnt.get("goals_attempts", ""),
                                            field_goals=cnt["field_goals"], two_point_field_goals=cnt["two_point_field_goals"],
                                            sin_bins=cnt["sin_bins"], send_offs=cnt["send_offs"],
                                            source="Rugby League Project", source_url=url))
                    for pid, cnt in sheet[side].items():               # scorers missing from the team list (rare)
                        if pid not in listed:
                            p = pinfo.get((side, pid), {})
                            players.append(dict(base, team=team, opponent=opp, player_id=f"rlp:{pid}", player_name=p.get("name", ""),
                                                jersey="", position="", role="not in listed side", captain="",
                                                tries=cnt["tries"], goals=cnt["goals"], goal_attempts=cnt.get("goals_attempts", ""),
                                                field_goals=cnt["field_goals"], two_point_field_goals=cnt["two_point_field_goals"],
                                                sin_bins=cnt["sin_bins"], send_offs=cnt["send_offs"],
                                                source="Rugby League Project", source_url=url))
                    for x in co:
                        if x["side"] == side:
                            coaches.append(dict(base, team=team, coach_id=f"rlp:{x['coach_id']}", coach_name=x["coach_name"],
                                                role=x["role"], date=g["date"]))
    return dict(games=games, teams=teams, players=players, lists=lists, coach_games=coaches, gaps=gaps)


# ============================================================ nrl.com (private tables only; see module docstring)
NRL_COMPS = {111: "Rugby League/NRL", 161: "Rugby League/NRLW", 116: "Rugby League/State of Origin",
             156: "Rugby League/Women's State of Origin", 113: "Rugby League/NSW Cup", 114: "Rugby League/Queensland Cup",
             133: "Rugby League/Internationals", 195: "Rugby League/Internationals", 131: "Rugby League/Internationals",
             134: "Rugby League/World Club Challenge"}
NRL_PLAYER_DROP = {"fantasyPointsTotal", "headImage", "bodyImage", "url"}


def nrl_draw(f: Fetcher, comp: int, season: int, rnd: int | None = None):
    q = f"competition={comp}&season={season}" + (f"&round={rnd}" if rnd is not None else "")
    return f.json(f"{NRL}/draw/data?{q}")


def nrl_fixtures(f: Fetcher, comp: int, season: int) -> list[dict]:
    first = nrl_draw(f, comp, season)
    if not first or str(first.get("selectedSeasonId")) != str(season) or str(first.get("selectedCompetitionId")) != str(comp):
        return []
    out = []
    rounds = sorted(x["value"] for x in first.get("filterRounds", []))
    draws = [nrl_draw(f, comp, season, r) for r in rounds] if rounds else [first]   # Origin/tests: one page, no rounds
    for d in draws:
        for fx in (d or {}).get("fixtures", []):
            if fx.get("type") == "Match" and fx.get("matchCentreUrl"):
                out.append(dict(round=fx.get("roundTitle", ""), url=fx["matchCentreUrl"], state=fx.get("matchState", ""),
                                mode=fx.get("matchMode", "")))
    return out


def _mc(path: str) -> str:
    """Match-centre data URL; NSW Cup and Queensland Cup fixtures point at the state sites (nswrl.com.au, qrl.com.au)."""
    return (path if path.startswith("http") else NRL + path) + "data"


def download_nrlcom(f: Fetcher, years=YEARS, log=print) -> dict:
    n = 0
    for y in years:
        for comp in NRL_COMPS:
            fx = nrl_fixtures(f, comp, y)
            done = [x for x in fx if x["mode"] == "Post" or x["state"] == "FullTime"]
            log(f"nrl.com {y} {comp} {NRL_COMPS[comp]}: {len(done)} completed of {len(fx)}")
            for x in done:
                f.get(_mc(x["url"]))
                n += 1
            f.close()
    return dict(matches=n, fetched=f.fetched)


def _snake(s: str) -> str:
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", s.lower())).strip("_")


def build_nrlcom(f: Fetcher, years=YEARS) -> dict:
    games, teamstats, players, lists, timeline, officials, coaches = [], [], [], [], [], [], []
    seen = set()
    for y in years:
        for comp, label in NRL_COMPS.items():
            for x in nrl_fixtures(f, comp, y):
                url = _mc(x["url"])
                m = f.json(url)
                if not m or not m.get("matchId") or m["matchId"] in seen:
                    continue
                seen.add(m["matchId"])
                gid = f"nrlcom:{m['matchId']}"
                base = dict(competition=label, season=str(y), game_id=gid)
                h, a = m.get("homeTeam", {}), m.get("awayTeam", {})
                secs = m.get("gameSeconds") or 0
                et = "Y" if secs and secs > (m.get("segmentCount") or 2) * (m.get("segmentDuration") or 2400) else "N"
                games.append(dict(base, nrl_competition=(m.get("competition") or {}).get("name", ""), round=m.get("roundTitle", ""),
                                  start_utc=m.get("startTime", ""), home_team=h.get("name", ""), away_team=a.get("name", ""),
                                  home_score=h.get("score", ""), away_score=a.get("score", ""),
                                  ht_home=((h.get("scoring") or {}).get("halfTimeScore", "")),
                                  ht_away=((a.get("scoring") or {}).get("halfTimeScore", "")), game_seconds=secs, extra_time=et,
                                  match_state=m.get("matchState", ""), venue=m.get("venue", ""), venue_city=m.get("venueCity", ""),
                                  attendance=m.get("attendance", ""), ground_conditions=m.get("groundConditions", ""),
                                  weather=m.get("weather") or "", referee=", ".join(f"{o.get('firstName','')} {o.get('lastName','')}"
                                                                                  for o in m.get("officials", []) if o.get("position") == "Referee"),
                                  source="nrl.com match centre", source_url=url))
                for o in m.get("officials", []):
                    officials.append(dict(base, position=o.get("position", ""), official_id=o.get("profileId", ""),
                                          name=f"{o.get('firstName', '')} {o.get('lastName', '')}".strip()))
                tid = {h.get("teamId"): h.get("name", ""), a.get("teamId"): a.get("name", "")}
                pname = {}
                for side, team in (("home", h), ("away", a)):
                    for c in team.get("coaches", []) or []:
                        coaches.append(dict(base, team=team.get("name", ""), coach_id=c.get("profileId", ""),
                                            coach_name=f"{c.get('firstName', '')} {c.get('lastName', '')}".strip(),
                                            role=c.get("position", ""), date=m.get("startTime", "")[:10]))
                    for i, p in enumerate(team.get("players", []) or [], 1):
                        pname[p.get("playerId")] = f"{p.get('firstName', '')} {p.get('lastName', '')}".strip()
                        lists.append(dict(base, team=team.get("name", ""), side=side, order=i, jersey=p.get("number", ""),
                                          position=p.get("position", ""), player_id=f"nrlcom:{p.get('playerId', '')}",
                                          player_name=pname[p.get("playerId")],
                                          captain="Y" if p.get("playerId") == team.get("captainPlayerId") else ""))
                st = m.get("stats") or {}
                for grp in st.get("groups", []) or []:
                    for s in grp.get("stats", []) or []:
                        for side, team, key in (("home", h, "homeValue"), ("away", a, "awayValue")):
                            v = s.get(key) or {}
                            name = _snake(s.get("title", ""))
                            if PRICE_WORDS.search(name):
                                continue
                            teamstats.append(dict(base, team=team.get("name", ""), side=side, group=grp.get("title", ""),
                                                  stat=name, value=v.get("value", ""), numerator=v.get("numerator", ""),
                                                  denominator=v.get("denominator", "")))
                for side, team, key in (("home", h, "homeTeam"), ("away", a, "awayTeam")):
                    for p in (st.get("players") or {}).get(key, []) or []:
                        row = dict(base, team=team.get("name", ""), side=side, player_id=f"nrlcom:{p.get('playerId', '')}",
                                   player_name=pname.get(p.get("playerId"), ""))
                        row.update({_snake(k): v for k, v in p.items() if k not in NRL_PLAYER_DROP and k != "playerId"
                                    and not isinstance(v, (dict, list))})
                        players.append(row)
                score = {"home": 0, "away": 0}
                for ev in m.get("timeline", []) or []:
                    typ = ev.get("type", "")
                    if typ in ("Interchange", "GameTime") and typ != "GameTime":
                        pass
                    timeline.append(dict(base, game_seconds=ev.get("gameSeconds", ""), minute=(ev.get("gameSeconds") or 0) // 60 + 1
                                         if ev.get("gameSeconds") else 0, event_type=typ, title=ev.get("title", ""),
                                         team=tid.get(ev.get("teamId"), ""), player_id=f"nrlcom:{ev['playerId']}" if ev.get("playerId") else "",
                                         player_name=pname.get(ev.get("playerId"), ""), home_score=ev.get("homeScore", ""),
                                         away_score=ev.get("awayScore", "")))
    return dict(games=games, teamstats=teamstats, players=players, lists=lists, timeline=timeline, officials=officials,
                coaches=coaches)


def nrlcom_team_season(nrl: dict) -> list[dict]:
    """Team-season means of every nrl.com team stat: the only nrl.com-derived rows committed (aggregates; see docstring)."""
    acc = defaultdict(lambda: defaultdict(list))
    for r in nrl["teamstats"]:
        if r["value"] == "":
            continue
        acc[(r["competition"], r["season"], r["team"])][r["stat"]].append(float(r["value"]))
    out = []
    for (comp, season, team), d in sorted(acc.items()):
        games = max(len(v) for v in d.values())
        row = dict(competition=comp, season=season, team=team, games_with_stats=games)
        for k, v in sorted(d.items()):
            row[f"mean_{k}"] = round(sum(v) / len(v), 3)
        row.update(source="nrl.com match centre (team-season aggregate only)", source_url=f"{NRL}/draw/")
        out.append(row)
    return out


# ============================================================ build
def _season_coaches(coach_games: list[dict], source: str) -> list[dict]:
    by = defaultdict(Counter)
    first, last = {}, {}
    for r in coach_games:
        if r["role"] not in ("head coach", "Coach", "Head Coach"):
            continue
        k = (r["competition"], r["season"], r["team"], r["coach_id"], r["coach_name"])
        by[(r["competition"], r["season"], r["team"])][k] += 1
        first[k] = min(first.get(k, "9999"), r["date"] or "9999")
        last[k] = max(last.get(k, ""), r["date"] or "")
    out = []
    for (comp, season, team), cnt in sorted(by.items()):
        top = cnt.most_common(1)[0][0]
        for k, n in cnt.most_common():
            out.append(dict(competition=comp, season=season, team=team, coach_id=k[3], coach_name=k[4], role="head coach",
                            games=n, first_game=first[k], last_game=last[k], main_coach="Y" if k == top else "", source=source))
    return out


def build(cache: Path = DEFAULT_CACHE, out: Path = OUT, years=YEARS) -> dict:
    f = Fetcher(cache, "rugby_league", offline=True)
    r = build_rlp(f, years)
    # the same match entered twice in RLP under two ids (same date, teams and score): keep the lower id everywhere
    first, drop = {}, set()
    for g in sorted(r["games"], key=lambda x: int(x["game_id"].split(":")[1])):
        k = (g["date"], g["home_team"], g["away_team"], g["home_score"], g["away_score"])
        if k in first:
            drop.add(g["game_id"])
        else:
            first[k] = g["game_id"]
    for key in ("games", "teams", "players", "lists", "coach_games"):
        r[key] = [x for x in r[key] if x["game_id"] not in drop]
    games = sorted(r["games"], key=lambda x: (x["competition"], x["date"], x["game_id"]))
    # golden point / extra time from nrl.com's match clock where the same game is there (private source used only as a flag)
    nrl = build_nrlcom(f, years)
    et = {}
    for g in nrl["games"]:
        et[(g["competition"], g["start_utc"][:10])] = et.get((g["competition"], g["start_utc"][:10]), []) + [g]
    for g in games:
        for cand in et.get((g["competition"], g["date"]), []) + et.get((g["competition"], _shift(g["date"], -1)), []):
            if (cand["home_score"], cand["away_score"]) == (g["home_score"], g["away_score"]):
                if not g["extra_time"]:
                    g["extra_time"] = cand["extra_time"]
                g["extra_time_source"] = "nrl.com match clock" if cand["extra_time"] else ""
                break
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "GAMES.csv", games, GAME_FIELDS)
    write_csv(out / "TEAM_GAME_STATS.csv", sorted(r["teams"], key=lambda x: (x["competition"], x["game_id"], x["side"])), TEAM_FIELDS)
    pl = sorted(r["players"], key=lambda x: (x["competition"], x["season"], x["game_id"], x["team"], str(x["jersey"])))
    write_split(out, "PLAYER_GAME_STATS", pl, PLAYER_FIELDS)
    write_split(out, "TEAM_LISTS", sorted(r["lists"], key=lambda x: (x["competition"], x["season"], x["game_id"], x["side"], x["order"])),
                LIST_FIELDS)
    coaches = _season_coaches(r["coach_games"], "Rugby League Project (head coach named on each match page)")
    write_csv(out / "COACHES.csv", coaches)
    players = defaultdict(lambda: dict(games=0, comps=set(), teams=set(), first="9999", last="", name="", positions=Counter()))
    gdate = {g["game_id"]: g["date"] for g in games}
    for x in r["lists"]:
        p = players[x["player_id"]]
        p["name"] = x["player_name"]
        p["games"] += 1
        p["comps"].add(x["competition"])
        p["teams"].add(x["team"])
        p["positions"][x["position"]] += 1
        d = gdate.get(x["game_id"], "")
        p["first"], p["last"] = min(p["first"], d or "9999"), max(p["last"], d)
    write_csv(out / "PLAYERS.csv", [dict(player_id=k, player_name=v["name"], games_2021_2026=v["games"],
                                         main_position=v["positions"].most_common(1)[0][0] if v["positions"] else "",
                                         first_game=v["first"], last_game=v["last"], competitions="|".join(sorted(v["comps"])),
                                         teams="|".join(sorted(v["teams"])), source="Rugby League Project",
                                         source_url=f"{RLP}/players/{k.split(':')[1]}") for k, v in sorted(players.items())])
    agg = nrlcom_team_season(nrl)
    write_csv(out / "TEAM_SEASON_STATS_NRLCOM.csv", agg)
    # private nrl.com row-level tables (outside the repository)
    priv = Path(cache) / "private_nrlcom_tables" / "v30.1"
    priv.mkdir(parents=True, exist_ok=True)
    for name, rows in (("GAMES", nrl["games"]), ("TEAM_GAME_STATS_LONG", nrl["teamstats"]), ("PLAYER_GAME_STATS", nrl["players"]),
                       ("TEAM_LISTS", nrl["lists"]), ("TIMELINE", nrl["timeline"]), ("OFFICIALS", nrl["officials"]),
                       ("COACH_GAMES", nrl["coaches"])):
        write_csv(priv / f"{name}.csv", rows)
    write_csv(priv / "COACHES.csv", _season_coaches([dict(c, role="head coach") for c in nrl["coaches"] if c["role"] == "Coach"],
                                                     "nrl.com match centre"))
    coverage = _coverage(games, r, nrl)
    write_csv(out / "COVERAGE.csv", coverage)
    write_csv(out / "RECEIPTS.csv", f.receipts(), ("dataset", "url", "retrieved_at", "bytes", "sha256", "cache_file"))
    write_csv(out / "GAPS.csv", r["gaps"], ("competition", "season", "url", "why"))
    write_csv(out / "SOURCE_ATTEMPTS.csv", source_attempts(f), ("url_or_host", "status", "note"))
    return dict(games=len(games), team_rows=len(r["teams"]), player_rows=len(pl), list_rows=len(r["lists"]), coaches=len(coaches),
                players=len(players), nrlcom_games=len(nrl["games"]), nrlcom_player_rows=len(nrl["players"]),
                nrlcom_team_season_rows=len(agg), gaps=len(r["gaps"]))


def _shift(d: str, days: int) -> str:
    try:
        return date.fromordinal(date.fromisoformat(d).toordinal() + days).isoformat()
    except ValueError:
        return ""


def _pct(rows, key) -> str:
    return f"{100 * sum(1 for r in rows if str(r.get(key, '')).strip() != '') / len(rows):.0f}" if rows else ""


def _coverage(games, r, nrl) -> list[dict]:
    by = defaultdict(list)
    for g in games:
        by[(g["competition"], g["season"])].append(g)
    tl = defaultdict(set)
    for x in r["lists"]:
        tl[(x["competition"], x["season"])].add(x["game_id"])
    co = defaultdict(set)
    for x in r["coach_games"]:
        co[(x["competition"], x["season"])].add(x["game_id"])
    sc = defaultdict(set)
    for x in r["teams"]:
        if x["scoresheet_listed"] == "Y":
            sc[(x["competition"], x["season"])].add(x["game_id"])
    nrlg = Counter((g["competition"], g["season"]) for g in nrl["games"])
    gaps = Counter((x["competition"], str(x["season"])) for x in r["gaps"])
    out = []
    for (comp, season), gs in sorted(by.items()):
        n = len(gs)
        k = (comp, season)
        out.append(dict(competition=comp, season=season, table="GAMES", rows=n, games_expected=n + gaps.get(k, 0), games_found=n,
                        pct_score=_pct(gs, "home_score"), pct_ht_score=_pct(gs, "ht_home"), pct_date=_pct(gs, "date"),
                        pct_venue=_pct(gs, "venue"), pct_attendance=_pct(gs, "attendance"), pct_referee=_pct(gs, "referee"),
                        pct_extra_time_flag=_pct(gs, "extra_time"),
                        pct_scoresheet=f"{100 * len(sc[k]) / n:.0f}", pct_team_lists=f"{100 * len(tl[k]) / n:.0f}",
                        pct_head_coach=f"{100 * len(co[k]) / n:.0f}",
                        nrlcom_detailed_games_private=nrlg.get(k, 0),
                        completeness_note=("games expected = played games listed on the RLP results page; " +
                                           (f"{gaps[k]} listed game(s) not parsed/downloaded (see GAPS.csv)" if gaps.get(k) else "all parsed") +
                                           ("; nrl.com team/player stats, timeline and minutes held privately (terms)" if nrlg.get(k) else
                                            "; no permitted public source of possession/run-metre/tackle stats found for this competition"))))
    return out


SOURCE_LOG = (
    ("www.rugbyleagueproject.org", "ALLOWED", "USED for every committed table; no terms page; /about (free for all) and /privacy read "
     "6 Dec 2026; human-curated database, not a mirror"),
    ("www.nrl.com /draw/data + match-centre /data", "ALLOWED", "robots ALLOWED; terms https://www.nrl.com/terms-of-use/ = private "
     "non-commercial use only, no reproduction -> downloaded for the owner's private use, row-level kept OUTSIDE the repo, "
     "team-season aggregates committed (TennisMyLife precedent)"),
    ("www.nrl.com/terms-of-use/", "TERMS_REFUSED", "redistribution of row-level data refused (public repo); draw JSON disclaimer: "
     "reproduction of the draw only with written approval"),
    ("www.nswrl.com.au (NSW Cup match centre)", "TERMS_REFUSED", "same NRL Network terms (https://www.nswrl.com.au/terms-of-use/): private use only"),
    ("www.qrl.com.au (Queensland Cup match centre)", "TERMS_REFUSED", "same NRL Network terms (https://www.qrl.com.au/terms-of-use/): private use only"),
    ("www.superleague.co.uk", "TERMS_REFUSED", "robots ALLOWED; terms https://www.superleague.co.uk/terms: personal non-commercial "
     "licence, reproduction/distribution prohibited; match centre is HTMX-loaded, not integrated"),
    ("www.loverugbyleague.com", "NO_DATA", "robots ALLOWED; news site, results already complete from RLP; no structured box stats found"),
    ("www.rugby-league.com", "NO_RULES_FILE", "RFL site; not needed for results (RLP complete); no structured stats feed examined"),
    ("www.statbunker.com", "BLOCKED_FOR_AI", "robots block ClaudeBot/anthropic-ai/GPTBot"),
    ("www.espn.com / espn.com.au", "BLOCKED_FOR_AI", "robots"),
    ("www.bbc.com/sport", "BLOCKED_FOR_AI", "robots"),
    ("www.skysports.com", "BLOCKED_FOR_AI", "robots (GPTBot)"),
    ("www.rugbyleague.co.nz", "RULES_UNKNOWN", "robots unreachable (URLError)"),
    ("www.rugbyfootballleague.co.uk", "RULES_UNKNOWN", "robots unreachable (URLError)"),
)


def source_attempts(f: Fetcher) -> list[dict]:
    rows = [dict(url_or_host=h, status=s, note=n) for h, s, n in SOURCE_LOG]
    agg = Counter()
    for a in f.attempts():
        if f.cached(a["url"]) is not None:     # a transient failure that a later run fetched
            continue
        if "http" in a["url"][8:]:          # a malformed URL from a since-fixed bug (state-site paths prefixed twice): not a source
            continue
        host = urllib.parse.urlparse(a["url"]).hostname or a["url"]
        st = {"REFUSED": "BLOCKED_FOR_AI"}.get(a["status"], "TECHNICAL_FAILURE" if a["status"] == "TECHNICAL_FAILURE" else "NO_DATA")
        agg[(host, st, a["status"])] += 1
    for (host, st, raw), n in sorted(agg.items()):
        rows.append(dict(url_or_host=host, status=st, note=f"{n} request(s) ended {raw} during the bulk run (see cache attempts.jsonl)"))
    return rows


GAME_FIELDS = ("competition", "season", "game_id", "competition_title", "sub_competition", "round", "date", "kickoff_local", "home_team",
               "away_team", "home_score", "away_score", "ht_home", "ht_away", "extra_time", "extra_time_source", "status", "result_text",
               "venue", "venue_city", "attendance", "referee", "referee_id", "touch_judges", "video_referee", "other_info", "source",
               "source_url")
TEAM_FIELDS = ("competition", "season", "game_id", "team", "opponent", "side", "points", "ht_points", "tries", "goals", "goal_attempts",
               "field_goals", "two_point_field_goals", "penalty_tries", "sin_bins", "send_offs", "penalties_awarded", "scrums",
               "scoresheet_listed", "scoring_reconciles", "source", "source_url")
PLAYER_FIELDS = ("competition", "season", "game_id", "team", "opponent", "player_id", "player_name", "jersey", "position", "role",
                 "captain", "tries", "goals", "goal_attempts", "field_goals", "two_point_field_goals", "sin_bins", "send_offs", "source")
LIST_FIELDS = ("competition", "season", "game_id", "team", "side", "order", "jersey", "position", "role", "captain", "player_id",
               "player_name", "source")          # game_id rlp:<n> is the source key: https://www.rugbyleagueproject.org/matches/<n>


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--years", default=",".join(map(str, YEARS)))
    ap.add_argument("stage", choices=("download-rlp", "download-nrlcom", "build", "all"))
    a = ap.parse_args(argv)
    years = tuple(int(y) for y in a.years.split(","))
    t0 = time.time()
    if a.stage in ("download-rlp", "all"):
        f = Fetcher(a.cache, "rugby_league", delay=1.5)
        print(download_rlp(f, years, log=lambda s: print(s, flush=True)), flush=True)
        f.close()
    if a.stage in ("download-nrlcom", "all"):
        f = Fetcher(a.cache, "rugby_league", delay=1.5, index_name="url_index_nrlcom.json")
        print(download_nrlcom(f, years, log=lambda s: print(s, flush=True)), flush=True)
        f.close()
    if a.stage in ("build", "all"):
        print(build(a.cache, a.out, years), flush=True)
    print(f"elapsed {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
