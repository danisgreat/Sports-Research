"""Cricket bulk stats from Cricsheet ball-by-ball JSON (BULK-v2, release v30.1).

Sources (each checked with ``python -m ml source-audit`` and fetched only through ``ml.bulk_history.fetch``):
- Cricsheet match archives ``https://cricsheet.org/downloads/<stem>_json.zip`` (the stems are the ones the downloads page
  links), the people register ``https://cricsheet.org/register/people.csv``, the downloads, licensing and missing-matches
  pages. Licence read at https://cricsheet.org/licensing/ : Open Data Commons Attribution 1.0 ("free to share, create,
  adapt ... as long as you attribute"). Attribution: Data from Cricsheet (cricsheet.org).
- Head coaches: English Wikipedia article pages ``https://en.wikipedia.org/wiki/<title>`` (robots ALLOWED for /wiki/;
  ``/w/api.php`` is never used). Wikimedia Terms of Use read at https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use :
  text is CC BY-SA 4.0, reuse allowed with attribution; only the coach's name and the page URL are kept.
- Refused / not used: cricbuzz.com (BLOCKED_FOR_AI), www.espncricinfo.com (RULES_UNKNOWN, its terms cannot be read through
  the fetcher, so stats.espncricinfo.com is not used either), CPL site (RULES_UNKNOWN).

No odds, lines or prices exist in these sources; the writers keep an allow-list of sporting columns only.
Captured today means known today: these rows are history for future cards and studies, never point-in-time evidence.

Usage (from the repository root):
    python -m ml.bulk.cricket --cache ~/sports_bulk_cache/cricket            # download what is missing, then build
    python -m ml.bulk.cricket --cache ~/sports_bulk_cache/cricket --offline  # rebuild from the cache only
    python -m ml.bulk.cricket --cache ... --refresh                                        # re-download the match archives
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import io
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

from ml.bulk_history import ROOT, _append_receipts, _write, fetch

OUT = ROOT / "research" / "bulk_history" / "cricket" / "v30.1"
SOURCE = "cricsheet"
SINCE = "2021-01-01"
DOWNLOADS = "https://cricsheet.org/downloads/"
PEOPLE = "https://cricsheet.org/register/people.csv"
INFO_PAGES = ("https://cricsheet.org/licensing/", "https://cricsheet.org/missing/", "https://cricsheet.org/register/",
              "https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use")
MAX_BYTES = 45_000_000            # split a table by competition above this (hard limit is 50 MB)

# Cricsheet JSON archive stem -> repository competition name ("Cricket/<name>")
ARCHIVES = (
    ("tests_male", "Cricket/Men's Test"), ("tests_female", "Cricket/Women's Test"),
    ("odis_male", "Cricket/Men's ODI"), ("odis_female", "Cricket/Women's ODI"),
    ("t20s_male", "Cricket/Men's T20I"), ("t20s_female", "Cricket/Women's T20I"),
    ("ipl_male", "Cricket/IPL"), ("bbl_male", "Cricket/BBL"), ("wbb_female", "Cricket/WBBL"), ("psl_male", "Cricket/PSL"),
    ("cpl_male", "Cricket/CPL"), ("ntb_male", "Cricket/T20 Blast"), ("sat_male", "Cricket/SA20"), ("ilt_male", "Cricket/ILT20"),
    ("bpl_male", "Cricket/BPL"), ("lpl_male", "Cricket/LPL"), ("mlc_male", "Cricket/MLC"), ("wpl_female", "Cricket/WPL"),
    ("hnd_male", "Cricket/The Hundred Men"), ("hnd_female", "Cricket/The Hundred Women"),
    ("ssh_male", "Cricket/Sheffield Shield"), ("cch_male", "Cricket/County Championship"),
)

# ------------------------------------------------------------------ polite, resumable fetching through the one fetcher
_last_hit: dict[str, float] = {}


class Cache:
    """url -> receipt index kept beside the raw bodies, so a re-run never re-downloads what it already holds."""

    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.index_path = self.folder / "url_index.json"
        self.index = json.loads(self.index_path.read_text(encoding="utf-8")) if self.index_path.exists() else {}
        self.new_receipts: list[dict] = []
        self.failures: list[dict] = []

    def _save(self):
        self.index_path.write_text(json.dumps(self.index, indent=1, sort_keys=True), encoding="utf-8")

    def has(self, url: str) -> bool:
        r = self.index.get(url)
        return bool(r) and (self.folder / r["cache_file"]).exists()

    def read(self, url: str) -> bytes | None:
        if not self.has(url):
            return None
        r = self.index[url]
        raw = (self.folder / r["cache_file"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != r["sha256"]:
            raise ValueError("cached body hash differs from its receipt: " + url)
        return raw

    def get(self, url: str, dataset: str = "cricket", *, refresh: bool = False, offline: bool = False,
            min_gap: float = 1.5) -> bytes | None:
        if not refresh and self.has(url):
            return self.read(url)
        if offline:
            return None
        host = urllib.parse.urlparse(url).netloc
        for attempt, backoff in enumerate((30, 120, None)):
            wait = _last_hit.get(host, 0) + min_gap - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            _last_hit[host] = time.monotonic()
            receipts: list = []
            try:
                raw = fetch(url, self.folder, dataset, receipts)
            except urllib.error.HTTPError as exc:
                if exc.code in (429, 500, 502, 503, 504) and backoff:
                    time.sleep(backoff)
                    continue
                self.failures.append(dict(url=url, error=f"HTTP {exc.code}"))
                return None
            except Exception as exc:  # refused by the fetcher (robots) or a network failure: logged, never worked around
                if backoff and "SOURCE_ACCESS_REFUSED" not in str(exc) and "HTTP Error 404" not in str(exc):
                    time.sleep(backoff)
                    continue
                self.failures.append(dict(url=url, error=str(exc)[:200]))
                return None
            self.index[url] = receipts[0]
            self.new_receipts.extend(receipts)
            self._save()
            return raw
        self.failures.append(dict(url=url, error="gave up after 3 tries"))
        return None


def download(cache: Cache, *, refresh: bool = False, log=print) -> None:
    """Downloads page (its links name the archives), info pages, people register and every listed archive."""
    page = cache.get(DOWNLOADS, refresh=refresh)
    linked = set(re.findall(r'href="/downloads/([a-z0-9_]+)_json\.zip"', page.decode("utf-8", "replace"))) if page else set()
    for url in INFO_PAGES:
        cache.get(url, refresh=refresh)
    cache.get(PEOPLE, refresh=refresh)
    for stem, comp in ARCHIVES:
        if linked and stem not in linked:
            cache.failures.append(dict(url=f"{DOWNLOADS}{stem}_json.zip", error="NOT_LINKED_ON_DOWNLOADS_PAGE"))
            continue
        t0 = time.time()
        raw = cache.get(f"{DOWNLOADS}{stem}_json.zip", refresh=refresh)
        log(f"{comp}: {len(raw) if raw else 'FAILED'} bytes in {time.time() - t0:.1f}s")


# ------------------------------------------------------------------ parsing Cricsheet JSON (no network)
NOT_OUT_KINDS = {"retired hurt", "retired not out"}          # not a dismissal; the batter stays not out
BOWLER_KINDS = {"bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"}
FORMATS = {"Test": "Test", "MDM": "First-class", "ODI": "ODI", "ODM": "List A", "T20": "T20", "IT20": "T20I"}

MATCH_FIELDS = ("competition", "format", "match_type", "gender", "team_type", "season", "match_id", "match_type_number", "start_date",
                "end_date", "days", "dates", "event_name", "match_number", "event_stage", "event_group", "venue", "city", "team1",
                "team2", "toss_winner", "toss_decision", "toss_uncontested", "scheduled_overs", "balls_per_over", "result",
                "winner", "win_by_runs", "win_by_wickets", "win_by_innings", "method", "eliminator", "bowl_out", "player_of_match",
                "player_of_match_ids", "umpires", "tv_umpires", "reserve_umpires", "match_referees", "team1_innings_runs",
                "team2_innings_runs", "innings_count", "super_over", "missing_note", "data_version", "data_created",
                "data_revision", "source", "source_url", "source_sha256")
_PHASE = ("p1", "p2", "p3")
INNINGS_FIELDS = ("competition", "format", "season", "match_id", "start_date", "innings", "super_over", "batting_team", "bowling_team",
                  "runs", "wickets", "legal_balls", "overs", "balls_per_over", "all_out", "declared", "forfeited", "extras", "byes",
                  "legbyes", "wides", "noballs", "penalty", "penalty_pre", "penalty_post", "fours", "sixes", "dots",
                  "target_runs", "target_overs", "pp_overs", "pp_runs", "pp_wickets",
                  *(f"{p}_{k}" for p in _PHASE for k in ("label", "runs", "wickets", "legal_balls")),
                  "absent_hurt", "source", "source_url", "source_sha256")
BAT_FIELDS = ("competition", "format", "season", "match_id", "start_date", "innings", "team", "opponent", "batting_position", "player",
              "player_id", "runs", "balls", "fours", "sixes", "strike_rate", "dots", "dismissed", "not_out", "dismissal_kind",
              "bowler", "fielders", "fall_score", "fall_over", "source", "source_key")
BOWL_FIELDS = ("competition", "format", "season", "match_id", "start_date", "innings", "team", "opponent", "bowling_order", "player",
               "player_id", "legal_balls", "overs", "maidens", "runs_conceded", "wickets", "economy", "dots", "fours_conceded",
               "sixes_conceded", "wides", "wide_runs", "noballs", "noball_runs", "byes_while_bowling", "legbyes_while_bowling",
               "source", "source_key")
FIELD_FIELDS = ("competition", "format", "season", "match_id", "start_date", "innings", "team", "player", "player_id", "catches",
                "caught_and_bowled", "stumpings", "run_out_involvements", "as_substitute_events", "source", "source_key")
FOW_FIELDS = ("competition", "format", "season", "match_id", "start_date", "innings", "batting_team", "wicket_number", "player_out",
              "player_out_id", "kind", "score", "over_ball", "legal_balls_at_fall", "bowler", "fielders", "source", "source_key")
PART_FIELDS = ("competition", "format", "season", "match_id", "start_date", "innings", "batting_team", "wicket", "batter1", "batter2",
               "runs", "legal_balls", "batter1_runs", "batter2_runs", "extras", "ended_by", "unbroken", "source", "source_key")
OVER_FIELDS = ("competition", "format", "season", "match_id", "start_date", "innings", "batting_team", "over", "bowler", "runs",
               "wickets", "legal_balls", "extras", "fours", "sixes", "dots", "score_end", "wickets_end", "source", "source_key")
XI_FIELDS = ("competition", "season", "match_id", "start_date", "team", "player", "player_id", "list_order", "role", "replaced",
             "reason", "source", "source_key")


def _phase_bounds(fmt: str, hundred: bool):
    """(label, unit, ranges): unit 'over' uses 0-based over index, 'ball' uses the innings' legal-ball number."""
    if hundred:
        return "ball", (("balls 1-25", 1, 25), ("balls 26-75", 26, 75), ("balls 76-100", 76, 100))
    if fmt in ("T20", "T20I"):
        return "over", (("overs 1-6", 0, 5), ("overs 7-15", 6, 14), ("overs 16-20", 15, 19))
    if fmt in ("ODI", "List A"):
        return "over", (("overs 1-10", 0, 9), ("overs 11-40", 10, 39), ("overs 41-50", 40, 49))
    return None, ()


def _ov(legal: int, bpo: int) -> str:
    return f"{legal // bpo}.{legal % bpo}" if legal % bpo else str(legal // bpo)


def _ppl(info: dict) -> str:
    return info.get("registry", {}).get("people", {})


def parse_match(d: dict, match_id: str, competition: str, hundred: bool, src: dict) -> dict:
    """One Cricsheet JSON match -> rows for every table. ``src`` = dict(source, source_url, source_sha256)."""
    info = d["info"]
    ids = _ppl(info)
    fmt = "Hundred" if hundred else FORMATS.get(info.get("match_type", ""), info.get("match_type", ""))
    dates = info.get("dates", [])
    season = str(info.get("season", ""))
    teams = info.get("teams", [])
    base = dict(competition=competition, format=fmt, season=season, match_id=match_id, start_date=dates[0] if dates else "")
    s_short = dict(source=src["source"])
    bpo = int(info.get("balls_per_over", 6) or 6)
    out = {k: [] for k in ("innings", "bat", "bowl", "field", "fow", "part", "overs", "xi")}
    unit, phases = _phase_bounds(fmt, hundred)
    inn_totals = defaultdict(list)
    super_over_any = False
    for n, inn in enumerate(d.get("innings", []), 1):
        team = inn.get("team", "")
        opp = next((t for t in teams if t != team), "")
        so = bool(inn.get("super_over"))
        super_over_any |= so
        tot = dict(runs=0, wickets=0, legal=0, extras=0, byes=0, legbyes=0, wides=0, noballs=0, penalty=0, fours=0, sixes=0, dots=0)
        pen = inn.get("penalty_runs", {}) or {}
        pre, post = int(pen.get("pre", 0) or 0), int(pen.get("post", 0) or 0)
        tot["runs"] = pre
        pp = next((p for p in inn.get("powerplays", []) if p.get("type") == "mandatory"), None)
        pp_rng = (int(float(pp["from"])), int(float(pp["to"]))) if pp else None
        pp_runs = pp_wk = 0
        ph = [dict(runs=0, wickets=0, legal=0) for _ in phases]
        bat, bowl, field = {}, {}, {}
        order = []
        fow, parts = [], []
        cur_part = None
        bowl_order = []

        def batter(name):
            if name not in bat:
                bat[name] = dict(runs=0, balls=0, fours=0, sixes=0, dots=0, out=None)
                order.append(name)
            return bat[name]

        def fielder(name, key, sub):
            f = field.setdefault(name, dict(catches=0, caught_and_bowled=0, stumpings=0, run_out_involvements=0, as_substitute_events=0))
            f[key] += 1
            f["as_substitute_events"] += bool(sub)

        for ov in inn.get("overs", []):
            o = int(ov.get("over", 0))
            orow = dict(runs=0, wickets=0, legal=0, extras=0, fours=0, sixes=0, dots=0, bowlers=[])
            for dlv in ov.get("deliveries", []):
                r = dlv.get("runs", {})
                ex = dlv.get("extras", {}) or {}
                rb, rt, re_ = int(r.get("batter", 0)), int(r.get("total", 0)), int(r.get("extras", 0))
                wd, nb = int(ex.get("wides", 0) or 0), int(ex.get("noballs", 0) or 0)
                by, lb, pe = int(ex.get("byes", 0) or 0), int(ex.get("legbyes", 0) or 0), int(ex.get("penalty", 0) or 0)
                legal = "wides" not in ex and "noballs" not in ex
                four = rb == 4 and not r.get("non_boundary")
                six = rb == 6 and not r.get("non_boundary")
                striker, ns, bw = dlv.get("batter", ""), dlv.get("non_striker", ""), dlv.get("bowler", "")
                if not so:
                    b = batter(striker)
                    for nm in (striker, ns):           # back after retiring hurt: no longer out of the innings
                        if batter(nm)["out"] and bat[nm]["out"]["kind"] in NOT_OUT_KINDS:
                            bat[nm]["out"] = None
                    if "wides" not in ex:
                        b["balls"] += 1
                        b["dots"] += rb == 0
                    b["runs"] += rb
                    b["fours"] += four
                    b["sixes"] += six
                    if bw not in bowl:
                        bowl[bw] = dict(legal=0, runs=0, wickets=0, dots=0, fours=0, sixes=0, wides=0, wide_runs=0, noballs=0,
                                        noball_runs=0, byes=0, legbyes=0, overs={})
                        bowl_order.append(bw)
                    w = bowl[bw]
                    conceded = rb + wd + nb
                    w["runs"] += conceded
                    w["legal"] += legal
                    w["dots"] += legal and conceded == 0
                    w["fours"] += four
                    w["sixes"] += six
                    w["wides"] += "wides" in ex
                    w["wide_runs"] += wd
                    w["noballs"] += "noballs" in ex
                    w["noball_runs"] += nb
                    w["byes"] += by
                    w["legbyes"] += lb
                    mo = w["overs"].setdefault(o, [0, 0, True])          # legal balls, conceded, only this bowler
                    mo[0] += legal
                    mo[1] += conceded
                    pair = frozenset((striker, ns))
                    if cur_part is not None and cur_part["pair"] != pair:
                        cur_part["ended_by"] = "pair changed without a wicket (retirement)"
                        parts.append(cur_part)
                        cur_part = None
                    if cur_part is None:
                        cur_part = dict(pair=pair, b=[striker, ns], runs=0, legal=0, br=defaultdict(int), extras=0,
                                        wicket=len(fow) + 1, ended_by="")
                    cur_part["runs"] += rt
                    cur_part["legal"] += legal
                    cur_part["br"][striker] += rb
                    cur_part["extras"] += re_
                if bw not in orow["bowlers"]:
                    orow["bowlers"].append(bw)
                tot["runs"] += rt
                tot["extras"] += re_
                tot["byes"] += by
                tot["legbyes"] += lb
                tot["wides"] += wd
                tot["noballs"] += nb
                tot["penalty"] += pe
                tot["legal"] += legal
                tot["fours"] += four
                tot["sixes"] += six
                tot["dots"] += legal and rt == 0
                orow["runs"] += rt
                orow["extras"] += re_
                orow["legal"] += legal
                orow["fours"] += four
                orow["sixes"] += six
                orow["dots"] += legal and rt == 0
                ball_no = tot["legal"] if legal else tot["legal"] + 1
                pi = next((i for i, (_, lo, hi) in enumerate(phases) if lo <= (ball_no if unit == "ball" else o) <= hi), None)
                in_pp = pp_rng is not None and pp_rng[0] <= o <= pp_rng[1]
                if pi is not None:
                    ph[pi]["runs"] += rt
                    ph[pi]["legal"] += legal
                if in_pp:
                    pp_runs += rt
                for wk in dlv.get("wickets", []) or []:
                    kind = wk.get("kind", "")
                    pout = wk.get("player_out", "")
                    fl = [f.get("name", "") + (" (sub)" if f.get("substitute") else "") for f in wk.get("fielders", []) or []]
                    if kind not in NOT_OUT_KINDS:
                        tot["wickets"] += 1
                        orow["wickets"] += 1
                        if pi is not None:
                            ph[pi]["wickets"] += 1
                        if in_pp:
                            pp_wk += 1
                        if not so:
                            fow.append(dict(base, innings=n, batting_team=team, wicket_number=tot["wickets"], player_out=pout,
                                            player_out_id=ids.get(pout, ""), kind=kind, score=tot["runs"],
                                            over_ball=f"{o}.{orow['legal']}",
                                            legal_balls_at_fall=tot["legal"], bowler=bw if kind in BOWLER_KINDS else "",
                                            fielders="; ".join(fl), source=src["source"]))
                    if so:
                        continue
                    pb = batter(pout)
                    pb["out"] = dict(kind=kind, bowler=bw if kind in BOWLER_KINDS else "", fielders="; ".join(fl),
                                     score=tot["runs"] if kind not in NOT_OUT_KINDS else "",
                                     over=f"{o}.{orow['legal']}" if kind not in NOT_OUT_KINDS else "")
                    if kind in BOWLER_KINDS:
                        bowl[bw]["wickets"] += 1
                    for f in wk.get("fielders", []) or []:
                        nm, sub = f.get("name", ""), f.get("substitute")
                        if not nm:
                            continue
                        if kind == "caught":
                            fielder(nm, "catches", sub)
                        elif kind == "stumped":
                            fielder(nm, "stumpings", sub)
                        elif kind == "run out":
                            fielder(nm, "run_out_involvements", sub)
                    if kind == "caught and bowled":
                        fielder(bw, "caught_and_bowled", False)
                    if cur_part is not None and kind not in NOT_OUT_KINDS:
                        cur_part["ended_by"] = f"{pout} {kind}"
                        parts.append(cur_part)
                        cur_part = None
            if not so:
                for bw in orow["bowlers"]:
                    if len(orow["bowlers"]) > 1 and bw in bowl and o in bowl[bw]["overs"]:
                        bowl[bw]["overs"][o][2] = False
                out["overs"].append(dict(base, innings=n, batting_team=team, over=o + 1, bowler="; ".join(orow["bowlers"]),
                                         runs=orow["runs"], wickets=orow["wickets"], legal_balls=orow["legal"],
                                         extras=orow["extras"], fours=orow["fours"], sixes=orow["sixes"], dots=orow["dots"],
                                         score_end=tot["runs"], wickets_end=tot["wickets"], source=src["source"]))
        if cur_part is not None:
            cur_part["unbroken"] = True
            parts.append(cur_part)
        tot["runs"] += post
        tgt = inn.get("target", {}) or {}
        prow = {}
        for i, (label, _, _) in enumerate(phases):
            prow.update({f"{_PHASE[i]}_label": label, f"{_PHASE[i]}_runs": ph[i]["runs"], f"{_PHASE[i]}_wickets": ph[i]["wickets"],
                         f"{_PHASE[i]}_legal_balls": ph[i]["legal"]})
        out["innings"].append(dict(
            base, **prow, innings=n, super_over="Y" if so else "N", batting_team=team, bowling_team=opp, runs=tot["runs"],
            wickets=tot["wickets"], legal_balls=tot["legal"], overs=_ov(tot["legal"], bpo), balls_per_over=bpo,
            all_out="Y" if tot["wickets"] >= 10 else "N", declared="Y" if inn.get("declared") else "N",
            forfeited="Y" if inn.get("forfeited") else "N", extras=tot["extras"] + pre + post, byes=tot["byes"],
            legbyes=tot["legbyes"], wides=tot["wides"], noballs=tot["noballs"], penalty=tot["penalty"], penalty_pre=pre,
            penalty_post=post, fours=tot["fours"], sixes=tot["sixes"], dots=tot["dots"], target_runs=tgt.get("runs", ""),
            target_overs=tgt.get("overs", ""), pp_overs=f"{pp_rng[0] + 1}-{pp_rng[1] + 1}" if pp_rng else "",
            pp_runs=pp_runs if pp_rng else "", pp_wickets=pp_wk if pp_rng else "",
            absent_hurt="; ".join(inn.get("absent_hurt", []) or []), **src))
        if not so:
            inn_totals[team].append(str(tot["runs"]) + ("/" + str(tot["wickets"]) if tot["wickets"] < 10 else "") +
                                    ("d" if inn.get("declared") else ""))
        if so:
            continue
        for pos, name in enumerate(order, 1):
            b = bat[name]
            o_ = b["out"]
            dismissed = bool(o_) and o_["kind"] not in NOT_OUT_KINDS
            out["bat"].append(dict(base, innings=n, team=team, opponent=opp, batting_position=pos, player=name,
                                   player_id=ids.get(name, ""), runs=b["runs"], balls=b["balls"], fours=b["fours"], sixes=b["sixes"],
                                   strike_rate=round(100 * b["runs"] / b["balls"], 2) if b["balls"] else "", dots=b["dots"],
                                   dismissed="Y" if dismissed else "N", not_out="N" if dismissed else "Y",
                                   dismissal_kind=o_["kind"] if o_ else "", bowler=o_["bowler"] if o_ else "",
                                   fielders=o_["fielders"] if o_ else "", fall_score=o_["score"] if o_ else "",
                                   fall_over=o_["over"] if o_ else "", **s_short))
        for pos, name in enumerate(bowl_order, 1):
            w = bowl[name]
            maidens = sum(1 for lg, c, alone in w["overs"].values() if alone and lg >= bpo and c == 0)
            out["bowl"].append(dict(base, innings=n, team=opp, opponent=team, bowling_order=pos, player=name, player_id=ids.get(name, ""),
                                    legal_balls=w["legal"], overs=_ov(w["legal"], bpo), maidens=maidens, runs_conceded=w["runs"],
                                    wickets=w["wickets"], economy=round(w["runs"] * bpo / w["legal"], 2) if w["legal"] else "",
                                    dots=w["dots"], fours_conceded=w["fours"], sixes_conceded=w["sixes"], wides=w["wides"],
                                    wide_runs=w["wide_runs"], noballs=w["noballs"], noball_runs=w["noball_runs"],
                                    byes_while_bowling=w["byes"], legbyes_while_bowling=w["legbyes"], **s_short))
        for name, f in field.items():
            out["field"].append(dict(base, innings=n, team=opp, player=name, player_id=ids.get(name, ""), **f, **s_short))
        out["fow"].extend(fow)
        for p in parts:
            b1, b2 = p["b"]
            out["part"].append(dict(base, innings=n, batting_team=team, wicket=p["wicket"], batter1=b1, batter2=b2, runs=p["runs"],
                                    legal_balls=p["legal"], batter1_runs=p["br"][b1], batter2_runs=p["br"][b2], extras=p["extras"],
                                    ended_by=p["ended_by"], unbroken="Y" if p.get("unbroken") else "N", source=src["source"]))
    # playing XIs, substitutes and impact players
    for team, names in (info.get("players") or {}).items():
        for i, name in enumerate(names, 1):
            out["xi"].append(dict(competition=competition, season=season, match_id=match_id, start_date=base["start_date"], team=team,
                                  player=name, player_id=ids.get(name, ""), list_order=i, role="listed", replaced="", reason="",
                                  source=src["source"]))
    for inn in d.get("innings", []):
        for ov in inn.get("overs", []):
            for dlv in ov.get("deliveries", []):
                for kind, reps in (dlv.get("replacements") or {}).items():
                    for rp in reps:
                        out["xi"].append(dict(competition=competition, season=season, match_id=match_id, start_date=base["start_date"],
                                              team=rp.get("team", inn.get("team", "")), player=rp.get("in", ""),
                                              player_id=ids.get(rp.get("in", ""), ""), list_order="",
                                              role=f"replacement_{kind}" + (f"_{rp.get('role')}" if rp.get("role") else ""),
                                              replaced=rp.get("out", ""), reason=rp.get("reason", ""), source=src["source"]))
    oc = info.get("outcome", {}) or {}
    by = oc.get("by", {}) or {}
    off = info.get("officials", {}) or {}
    toss = info.get("toss", {}) or {}
    ev = info.get("event", {}) or {}
    meta = d.get("meta", {}) or {}
    result = oc.get("result") or ("win" if oc.get("winner") else "")
    if oc.get("result") == "tie" and oc.get("eliminator"):
        result = "tie"
    pom = info.get("player_of_match", []) or []
    t1, t2 = (teams + ["", ""])[:2]
    match = dict(base, match_type=info.get("match_type", ""), gender=info.get("gender", ""), team_type=info.get("team_type", ""),
                 match_type_number=info.get("match_type_number", ""), end_date=dates[-1] if dates else "", days=len(dates),
                 dates="; ".join(dates), event_name=ev.get("name", ""), match_number=ev.get("match_number", ""),
                 event_stage=ev.get("stage", ""), event_group=ev.get("group", ""), venue=info.get("venue", ""),
                 city=info.get("city", ""), team1=t1, team2=t2, toss_winner=toss.get("winner", ""),
                 toss_decision=toss.get("decision", ""), toss_uncontested="Y" if toss.get("uncontested") else "",
                 scheduled_overs=info.get("overs", ""), balls_per_over=bpo, result=result, winner=oc.get("winner", ""),
                 win_by_runs=by.get("runs", ""), win_by_wickets=by.get("wickets", ""), win_by_innings=by.get("innings", ""),
                 method=oc.get("method", ""), eliminator=oc.get("eliminator", ""), bowl_out=oc.get("bowl_out", ""),
                 player_of_match="; ".join(pom), player_of_match_ids="; ".join(ids.get(p, "") for p in pom),
                 umpires="; ".join(off.get("umpires", []) or []), tv_umpires="; ".join(off.get("tv_umpires", []) or []),
                 reserve_umpires="; ".join(off.get("reserve_umpires", []) or []),
                 match_referees="; ".join(off.get("match_referees", []) or []),
                 team1_innings_runs=" & ".join(inn_totals.get(t1, [])), team2_innings_runs=" & ".join(inn_totals.get(t2, [])),
                 innings_count=sum(1 for i in d.get("innings", []) if not i.get("super_over")),
                 super_over="Y" if super_over_any else "N", missing_note=json.dumps(info.get("missing", ""))[:300] if info.get("missing") else "",
                 data_version=meta.get("data_version", ""), data_created=meta.get("created", ""), data_revision=meta.get("revision", ""),
                 **src)
    out["match"] = match
    out["officials"] = {k: off.get(k, []) or [] for k in ("umpires", "tv_umpires", "reserve_umpires", "match_referees")}
    out["people"] = {n: ids.get(n, "") for n in ids}
    return out


# ------------------------------------------------------------------ building the tables from the cache
TABLES = {  # key -> (file stem, fields, fields whose completeness is reported)
    "match": ("MATCHES", MATCH_FIELDS, ("venue", "city", "toss_winner", "winner", "player_of_match", "umpires", "tv_umpires",
                                         "reserve_umpires", "match_referees", "event_stage", "match_number")),
    "innings": ("INNINGS", INNINGS_FIELDS, ("runs", "legal_balls", "pp_runs", "p1_runs", "target_runs")),
    "bat": ("PLAYER_BATTING", BAT_FIELDS, ("player_id", "dismissal_kind")),
    "bowl": ("PLAYER_BOWLING", BOWL_FIELDS, ("player_id",)),
    "field": ("PLAYER_FIELDING", FIELD_FIELDS, ("player_id",)),
    "fow": ("FALL_OF_WICKETS", FOW_FIELDS, ("player_out_id",)),
    "part": ("PARTNERSHIPS", PART_FIELDS, ()),
    "overs": ("OVERS", OVER_FIELDS, ()),
    "xi": ("PLAYING_XI", XI_FIELDS, ("player_id",)),
}
PLAYER_EXTRA = ("matches_in_set", "first_match_date", "last_match_date", "competitions", "roles")


def _slug(comp: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", comp.split("/", 1)[-1]).strip("_")


def write_table(out: Path, stem: str, fields, rows: list) -> list[str]:
    """One file when it fits under MAX_BYTES; otherwise one file per competition (and per season when still too big)."""
    for old in out.glob(f"{stem}*.csv"):
        if re.fullmatch(rf"{stem}(_.+)?\.csv", old.name):
            old.unlink()
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=list(fields), lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    if len(buf.getvalue().encode("utf-8")) <= MAX_BYTES:
        _write(out / f"{stem}.csv", fields, rows)
        return [f"{stem}.csv"]
    names = []
    by_comp = defaultdict(list)
    for r in rows:
        by_comp[r["competition"]].append(r)
    for comp, rs in sorted(by_comp.items()):
        name = f"{stem}_{_slug(comp)}.csv"
        _write(out / name, fields, rs)
        if (out / name).stat().st_size > MAX_BYTES:
            (out / name).unlink()
            by_season = defaultdict(list)
            for r in rs:
                by_season[r["start_date"][:4]].append(r)
            for yr, rr in sorted(by_season.items()):
                _write(out / f"{stem}_{_slug(comp)}_{yr}.csv", fields, rr)
                names.append(f"{stem}_{_slug(comp)}_{yr}.csv")
        else:
            names.append(name)
    return names


def parse_missing(page: bytes) -> dict:
    """Cricsheet's missing-matches page -> {(section, gender): [(date, fixture)]}."""
    t = page.decode("utf-8", "replace")
    res, sec, gen = defaultdict(list), "", ""
    for m in re.finditer(r"<h5>(.*?)</h5>|<h6>(.*?)</h6>|<dt>(.*?)</dt>\s*(?:<dd>(.*?)</dd>\s*)+", t, re.S):
        if m.group(1):
            sec = html.unescape(m.group(1)).replace(" Matches", "").strip().lower()
        elif m.group(2):
            gen = "female" if "Female" in m.group(2) else "male"
        else:
            block = m.group(0)
            for dd in re.findall(r"<dd>(.*?)</dd>", block, re.S):
                res[(sec, gen)].append((m.group(3).strip(), html.unescape(dd).strip()))
    return res


MISSING_SECTIONS = {  # competition -> (missing-page section, gender)
    "Cricket/Men's Test": ("test", "male"), "Cricket/Women's Test": ("test", "female"), "Cricket/Men's ODI": ("odi", "male"),
    "Cricket/Women's ODI": ("odi", "female"), "Cricket/BBL": ("big bash league", "male"),
    "Cricket/BPL": ("bangladesh premier league", "male"), "Cricket/County Championship": ("county championship", "male"),
    "Cricket/CPL": ("caribbean premier league", "male"), "Cricket/T20 Blast": ("t20 blast", "male"),
    "Cricket/PSL": ("pakistan super league", "male"), "Cricket/Sheffield Shield": ("sheffield shield", "male"),
}


def build(
    cache: Cache, out: Path = OUT, since: str = SINCE, log=print, *, until: str | None = None,
    include_seasons: tuple[str, ...] = (),
    archives: tuple[tuple[str, str], ...] = ARCHIVES,
) -> dict:
    """Build by match start date, with optional earlier source-season records."""
    if until is not None and until <= since:
        raise ValueError("The exclusive end date must follow the start date")
    out.mkdir(parents=True, exist_ok=True)
    rows = {k: [] for k in TABLES}
    excluded, used_urls, appear = [], [DOWNLOADS, PEOPLE, *INFO_PAGES], defaultdict(lambda: dict(m=set(), d=[], c=set(), r=set()))
    archive_counts = {}
    for stem, comp in archives:
        url = f"{DOWNLOADS}{stem}_json.zip"
        raw = cache.read(url)
        if raw is None:
            log(f"{comp}: archive not in cache")
            continue
        used_urls.append(url)
        src = dict(source=SOURCE, source_url=url, source_sha256=cache.index[url]["sha256"])
        kept = total = 0
        with zipfile.ZipFile(io.BytesIO(raw)) as zf:
            for name in sorted(zf.namelist()):
                if not name.endswith(".json"):
                    continue
                if not re.fullmatch(r"[0-9]+\.json", name):       # v24.15 fix: only numeric per-match members
                    excluded.append(dict(archive=url, member=name, reason="NOT_AN_INDIVIDUAL_NUMERIC_MATCH_FILE"))
                    continue
                total += 1
                d = json.loads(zf.read(name))
                info = d.get("info", {})
                dates = info.get("dates", [])
                if not dates or (until is not None and dates[0] >= until):
                    continue
                if dates[0] < since and str(info.get("season")) not in include_seasons:
                    continue
                res = parse_match(d, name[:-5], comp, stem.startswith("hnd_"), src)
                kept += 1
                rows["match"].append(res["match"])
                for k in TABLES:
                    if k not in ("match", "innings"):
                        for r in res[k]:
                            r["source_key"] = f"{stem}_json.zip#{name}"
                    if k != "match":
                        rows[k].extend(res[k])
                for role, names in res["officials"].items():
                    for nm in names:
                        appear[res["people"].get(nm) or "name:" + nm]["r"].add("official")
                for r in res["xi"]:
                    a = appear[r["player_id"] or "name:" + r["player"]]
                    a["m"].add(r["match_id"]); a["d"].append(r["start_date"]); a["c"].add(comp); a["r"].add("player")
        archive_counts[comp] = (total, kept)
        log(f"{comp}: {kept} selected matches (of {total} in archive)")
    # duplicates (a match in two archives would be a bug: each archive is one competition)
    keys = [(r["competition"], r["match_id"]) for r in rows["match"]]
    assert len(keys) == len(set(keys)), "duplicate match rows"
    files = {}
    for k, (stem, fields, _) in TABLES.items():
        rows[k].sort(key=lambda r: (r["competition"], r.get("start_date", ""), r["match_id"]))
        files[stem] = write_table(out, stem, fields, rows[k])
    # PLAYERS: the Cricsheet people register, subset to everyone appearing in these matches
    people_raw = cache.read(PEOPLE)
    reg = list(csv.DictReader(io.StringIO(people_raw.decode("utf-8")))) if people_raw else []
    reg_fields = list(reg[0].keys()) if reg else ["identifier", "name"]
    players = []
    for p in reg:
        a = appear.get(p["identifier"])
        if a:
            d = sorted(a["d"])
            players.append(dict(p, matches_in_set=len(a["m"]), first_match_date=d[0] if d else "", last_match_date=d[-1] if d else "",
                                competitions="; ".join(sorted(a["c"])), roles="; ".join(sorted(a["r"])),
                                source=SOURCE, source_url=PEOPLE))
    no_id = sorted(k[5:] for k in appear if k.startswith("name:"))
    for nm in no_id:
        players.append(dict(identifier="", name=nm, matches_in_set=len(appear["name:" + nm]["m"]), roles="; ".join(appear["name:" + nm]["r"]),
                            competitions="; ".join(sorted(appear["name:" + nm]["c"])), source=SOURCE, source_url=""))
    _write(out / "PLAYERS.csv", (*reg_fields, *PLAYER_EXTRA, "source", "source_url"), players)
    _write(out / "EXCLUDED_MEMBERS.csv", ("archive", "member", "reason"), excluded)
    coverage = _coverage(rows, cache, archive_counts, since, until=until, include_seasons=include_seasons)
    _write(out / "COVERAGE.csv", ("competition", "season", "table", "rows", "games_expected", "games_found", "completeness_note",
                                  "field_completeness_pct"), coverage)
    return dict(files=files, players=len(players), players_without_register_id=len(no_id), excluded=len(excluded),
                **{TABLES[k][0]: len(v) for k, v in rows.items()})


def _pct(rs, f):
    return round(100 * sum(1 for r in rs if str(r.get(f, "")).strip() != "") / len(rs), 1) if rs else ""


def _coverage(
    rows: dict, cache: Cache, archive_counts: dict, since: str, *,
    until: str | None = None, include_seasons: tuple[str, ...] = (),
) -> list[dict]:
    missing_page = cache.read("https://cricsheet.org/missing/")
    missing = parse_missing(missing_page) if missing_page else {}
    by = defaultdict(lambda: defaultdict(list))
    for k, rs in rows.items():
        for r in rs:
            by[(r["competition"], r["season"])][k].append(r)
    # season of each missing match = season of the nearest found match in that competition
    miss_count = defaultdict(int)
    miss_list = defaultdict(list)
    for comp, key in MISSING_SECTIONS.items():
        found = sorted((r["start_date"], r["season"]) for r in rows["match"] if r["competition"] == comp)
        for date, fixture in missing.get(key, []):
            if not found or (until is not None and date >= until):
                continue
            season = min(found, key=lambda x: abs(datetime.fromisoformat(x[0]) - datetime.fromisoformat(date)))[1]
            if date < since and season not in include_seasons:
                continue
            miss_count[(comp, season)] += 1
            miss_list[(comp, season)].append(f"{date} {fixture}")
    cov = []
    for (comp, season), tabs in sorted(by.items()):
        games = len(tabs["match"])
        exp = games + miss_count.get((comp, season), 0)
        no_balls = sum(1 for m in tabs["match"] if m["innings_count"] == 0)
        for k, (stem, _, cfields) in TABLES.items():
            rs = tabs.get(k, [])
            note = []
            if k == "match":
                if miss_count.get((comp, season)):
                    note.append(f"Cricsheet lists {miss_count[(comp, season)]} missing: " + "; ".join(miss_list[(comp, season)][:6]))
                if no_balls:
                    note.append(f"{no_balls} matches without ball-by-ball (abandoned/no play)")
                if season.startswith("2020") and season not in include_seasons:
                    note.append(f"season began before {since}: only matches from {since} are kept")
                if until is not None:
                    note.append(f"selection excludes matches starting on or after {until}")
                if comp in ("Cricket/Men's Test", "Cricket/Men's ODI", "Cricket/Men's T20I", "Cricket/Women's ODI",
                            "Cricket/Women's T20I"):
                    note.append("matches involving Afghanistan are withheld by Cricsheet")
            cov.append(dict(competition=comp, season=season, table=stem, rows=len(rs),
                            games_expected=exp if comp in MISSING_SECTIONS else "",
                            games_found=len({r["match_id"] for r in rs}), completeness_note=" | ".join(note),
                            field_completeness_pct="; ".join(f"{f}={_pct(rs, f)}" for f in cfields) if rs else ""))
    return cov


def write_receipts(cache: Cache, out: Path, urls_prefixes=("https://cricsheet.org/", "https://en.wikipedia.org/",
                                                             "https://foundation.wikimedia.org/")) -> int:
    rec = [r for u, r in sorted(cache.index.items()) if u.startswith(urls_prefixes)]
    _write(out / "RECEIPTS.csv", ("dataset", "url", "retrieved_at", "bytes", "sha256", "cache_file"), rec)
    return len(rec)


# ------------------------------------------------------------------ head coaches from Wikipedia /wiki/ article pages
WIKI = "https://en.wikipedia.org/wiki/"
LEAGUE_ARTICLES = {  # competition -> (main article, token every season article title carries)
    "Cricket/IPL": ("Indian_Premier_League", "Indian_Premier_League"), "Cricket/BBL": ("Big_Bash_League", "Big_Bash_League_season"),
    "Cricket/WBBL": ("Women%27s_Big_Bash_League", "Women%27s_Big_Bash_League_season"),
    "Cricket/PSL": ("Pakistan_Super_League", "Pakistan_Super_League"), "Cricket/CPL": ("Caribbean_Premier_League", "Caribbean_Premier_League"),
    "Cricket/T20 Blast": ("T20_Blast", "T20_Blast"), "Cricket/SA20": ("SA20", "SA20"),
    "Cricket/ILT20": ("International_League_T20", "International_League_T20"),
    "Cricket/BPL": ("Bangladesh_Premier_League", "Bangladesh_Premier_League"), "Cricket/LPL": ("Lanka_Premier_League", "Lanka_Premier_League"),
    "Cricket/MLC": ("Major_League_Cricket", "Major_League_Cricket"), "Cricket/WPL": ("Women%27s_Premier_League_(cricket)", "Women%27s_Premier_League"),
    "Cricket/The Hundred Men": ("The_Hundred_(cricket)", "The_Hundred"), "Cricket/The Hundred Women": ("The_Hundred_(cricket)", "The_Hundred"),
}
NATIONAL_COMPS = ("Cricket/Men's Test", "Cricket/Men's ODI", "Cricket/Men's T20I", "Cricket/Women's ODI", "Cricket/Women's T20I")
COACH_FIELDS = ("competition", "season", "season_wikipedia", "team", "team_cricsheet", "head_coach", "basis", "source", "source_url", "note")
YEARS = range(2021, 2027)
WIKI_TEAM_ALIAS = {"United States of America": "United States"}


class WikiTables(HTMLParser):
    """Every table as rows of (tag, text, colspan); citations, styles and scripts dropped."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self.stack, self.cell, self.skip = [], [], None, 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("style", "script", "sup"):
            self.skip += 1
        if tag == "table":
            self.stack.append(dict(rows=[], cls=a.get("class", "") or ""))
        elif tag == "tr" and self.stack:
            self.stack[-1]["rows"].append([])
        elif tag in ("td", "th") and self.stack and self.stack[-1]["rows"]:
            self.cell = [tag, "", int(re.sub(r"\D", "", a.get("colspan", "1") or "1") or 1)]
        elif tag == "br" and self.cell:
            self.cell[1] += "; "

    def handle_endtag(self, tag):
        if tag in ("style", "script", "sup"):
            self.skip = max(0, self.skip - 1)
        if tag in ("td", "th") and self.cell and self.stack:
            self.stack[-1]["rows"][-1].append((self.cell[0], re.sub(r"\s+", " ", self.cell[1]).strip(" ;"), self.cell[2]))
            self.cell = None
        if tag == "table" and self.stack:
            self.tables.append(self.stack.pop())

    def handle_data(self, data):
        if not self.skip and self.cell is not None:
            self.cell[1] += data


def _tables(page: bytes):
    p = WikiTables()
    p.feed(page.decode("utf-8", "replace"))
    return p.tables


def _clean_name(s: str) -> str:
    s = re.sub(r"\[[^\]]*\]|\([^)]*\)", "", s)
    return re.sub(r"\s+", " ", s).strip(" ;,*†‡")


def infobox_coach(page: bytes) -> str:
    for t in _tables(page):
        if "infobox" not in t["cls"]:
            continue
        for row in t["rows"]:
            if len(row) >= 2 and re.fullmatch(r"(?i)(head )?coach", row[0][1].strip()):
                return _clean_name(row[1][1])
    return ""


def season_coach_table(page: bytes, gender: str | None = None) -> list[tuple[str, str]]:
    """(team, coach) pairs from a season article's teams table that has a coach column (gender picks a men's or
    women's coach column when the table has both)."""
    found = []
    for t in _tables(page):
        rows = [r for r in t["rows"] if r]
        if not rows:
            continue
        head = [c[1] for c in rows[0]]
        cols = [i for i, h in enumerate(head) if re.search(r"(?i)\bcoach\b", h) and not re.search(r"(?i)assistant|batting|bowling", h)]
        if gender and len(cols) > 1:
            cols = [i for i in cols if bool(re.search(r"(?i)women", head[i])) == (gender == "women")] or cols
        ci = cols[0] if cols else None
        ti = next((i for i, h in enumerate(head) if re.search(r"(?i)^(team|franchise|club|side|teams)$", h.strip())), None)
        if ci is None or ti is None:
            continue
        for r in rows[1:]:
            cells = [c[1] for c in r]
            off = len(head) - len(cells)        # cells spanned from the rows above sit on the left
            team = cells[ti - off] if 0 <= ti - off < len(cells) else ""
            coach = cells[ci - off] if 0 <= ci - off < len(cells) else ""
            if team and coach and not re.search(r"(?i)coach", coach):
                found.append((_clean_name(team), _clean_name(coach)))
    return found


def coaching_history(page: bytes) -> list[tuple[int, int, str]]:
    """'YYYY–YYYY: Name' / 'YYYY–present: Name' lines in a coaching-history section -> (from, to, name)."""
    t = page.decode("utf-8", "replace")
    m = re.search(r'id="(Coaching_history|Coaches|Head_coaches|Head_coach_history|Coaching_staff_history|Past_coaches|List_of_coaches|Coaching_records)"', t)
    if not m:
        return []
    seg = t[m.start(): m.start() + 120000]
    nxt = re.search(r"<h[23]", seg[10:])
    seg = seg[: nxt.start() + 10] if nxt else seg
    txt = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(style|sup|script).*?</\1>", "", seg)))
    txt = re.sub(r"\s+", " ", txt)
    out = []
    for a, b, name in re.findall(r"((?:19|20)\d\d)(?:\s*[–-]\s*((?:19|20)\d\d|present))?\s*:?\s*([A-Z][\w'’.\-]*(?:\s+(?:(?:du|de|van|der|den|da|von|le|la|ul|al)\s+)?[A-Z][\w'’.\-]*){0,3})", txt):
        name = re.sub(r"\s+(Test|ODI|T20I|Records|See|Main|Further|References|Team|Coaching|Current|Name|Tenure)$", "", name.strip())
        if name:
            out.append((int(a), int(b) if b.isdigit() else 2026 if b else int(a), _clean_name(name)))
    return out


def wiki_links(page: bytes) -> set[str]:
    """Article titles the page links (relative, /wiki/ or full en.wikipedia URLs); red links and namespaces dropped."""
    out = set()
    for h in re.findall(r'href="([^"]+)"', page.decode("utf-8", "replace")):
        if "redlink=1" in h or "action=edit" in h:
            continue
        m = re.match(r"(?:\./|/wiki/|https://en\.wikipedia\.org/wiki/)([^#?]+)", html.unescape(h))
        if m and ":" not in m.group(1):
            out.add(urllib.parse.quote(urllib.parse.unquote(m.group(1)), safe="()_,.-!"))
    return out


def _season_from_title(title: str):
    t = urllib.parse.unquote(title)
    m = re.match(r"(20\d\d)[–-](\d\d)_", t)
    if m:
        return f"{m.group(1)}/{m.group(2)}", int(m.group(1))
    m = re.match(r"(20\d\d)_", t)
    return (m.group(1), int(m.group(1))) if m else (None, None)


def _match_team(name: str, teams: set[str]) -> str:
    n = name.lower().replace("women", "").strip()
    for t in teams:
        if t.lower() == name.lower():
            return t
    for t in sorted(teams, key=len, reverse=True):
        tl = t.lower()
        if tl in name.lower() or n in tl or tl.split()[-1] == n.split()[-1] and len(n.split()[-1]) > 4:
            return t
    return ""


def coaches(cache: Cache, out: Path = OUT, offline: bool = False, log=print) -> dict:
    matches = []
    for f in sorted(out.glob("MATCHES*.csv")):
        matches += list(csv.DictReader(f.open(encoding="utf-8")))
    teams_by = defaultdict(set)
    for m in matches:
        teams_by[(m["competition"], m["season"])].update((m["team1"], m["team2"]))
        teams_by[m["competition"]].update((m["team1"], m["team2"]))
    year_seasons = defaultdict(set)
    for m in matches:
        year_seasons[(m["competition"], m["start_date"][:4])].add(m["season"])

    def cs_season(comp, wiki_season):
        """Wikipedia's season label -> Cricsheet's (PSL 2023 is Cricsheet 2022/23): same label, else the one Cricsheet
        season with matches in that calendar year."""
        if (comp, wiki_season) in teams_by or "/" in wiki_season:
            return wiki_season
        cands = year_seasons.get((comp, wiki_season), set())
        return next(iter(cands)) if len(cands) == 1 else wiki_season
    rows, gaps = [], []
    get = lambda title: cache.get(WIKI + title, offline=offline)            # noqa: E731
    for comp, (main, token) in LEAGUE_ARTICLES.items():
        page = get(main)
        if page is None:
            gaps.append(dict(competition=comp, season="", team="", note="main article not fetched: " + main))
            continue
        main_links = wiki_links(page)
        women = "Women" in comp or comp == "Cricket/WBBL"
        seasons, seen = [], set()
        for l in sorted(main_links):
            season, year = _season_from_title(l)
            if season and re.search(re.escape(token.lower()) + r"(_season|_\(cricket\))?$", l.lower()):
                if 2020 <= year <= 2026 and not (year == 2020 and "/" not in season):
                    if comp == "Cricket/BBL" and "Women" in l:
                        continue
                    seasons.append((season, l))
        for wiki_season, title in seasons:
            season = cs_season(comp, wiki_season)
            sp = get(title)
            if sp is None:
                gaps.append(dict(competition=comp, season=season, team="", note="season article not fetched: " + title))
                continue
            cs = teams_by.get((comp, season)) or teams_by.get(comp, set())
            found = [(t, c, WIKI + title, "season article teams table")
                     for t, c in season_coach_table(sp, "women" if women else "men" if "Hundred" in comp else None)]
            covered = {_match_team(t, cs) for t, *_ in found} - {""}
            # team-season articles ("<season>_<Team>_season" or "<Team>_in_<season>") linked from the season or main article
            prefix = title.split("_", 1)[0]
            for ts in sorted(wiki_links(sp) | main_links):
                if ts.startswith(prefix + "_") and ts.endswith("_season"):
                    team = urllib.parse.unquote(ts)[len(urllib.parse.unquote(prefix)) + 1:-len("_season")]
                elif ts.endswith("_in_" + prefix):
                    team = urllib.parse.unquote(ts)[: -len("_in_" + urllib.parse.unquote(prefix))]
                else:
                    continue
                if ts == title or token.lower() in ts.lower() or re.search(r"(?i)shield|one-day|cup|premier_league$|league_season", ts):
                    continue
                if ("WBBL" in ts or "(WPL)" in urllib.parse.unquote(ts)) != (comp in ("Cricket/WBBL", "Cricket/WPL")):
                    continue
                team = re.sub(r"_?\((WBBL|WPL)\)|_WBBL", "", team).replace("_", " ").strip()
                mt = _match_team(team, cs)
                if not mt or mt in covered:
                    continue
                tp = get(ts)
                c = infobox_coach(tp) if tp else ""
                if c:
                    found.append((team, c, WIKI + ts, "team-season article infobox"))
                    covered.add(mt)
            for team, coach, url, basis in found:
                mt = _match_team(team, cs)
                if re.fullmatch(r"(?i)tb[ad]|tbc|vacant|-|–|", coach) or (comp, season, mt or team) in seen:
                    continue
                seen.add((comp, season, mt or team))
                rows.append(dict(competition=comp, season=season, season_wikipedia=wiki_season, team=team, team_cricsheet=mt,
                                 head_coach=coach, basis=basis, source="wikipedia", source_url=url,
                                 note="" if mt else "team not matched to a Cricsheet team in this season"))
            got = {r["team_cricsheet"] for r in rows if r["competition"] == comp and r["season"] == season}
            for t in sorted(teams_by.get((comp, season), set()) - got):
                gaps.append(dict(competition=comp, season=season, team=t, note="no head coach found on permitted Wikipedia pages"))
        # current head coach from each team article the main article links (captured today)
        for t in sorted(teams_by.get(comp, set())):
            names = (t + " (WBBL)", t + " (WPL)", t + " (women)") if women else (t,)    # a plain title is the men's side
            cands = sorted(l for l in main_links if urllib.parse.unquote(l).replace("_", " ") in names)
            for l in cands[:1]:
                tp = get(l)
                c = infobox_coach(tp) if tp else ""
                if c and not re.fullmatch(r"(?i)tb[ad]|tbc|vacant", c):
                    rows.append(dict(competition=comp, season="current (captured today)", team=t, team_cricsheet=t, head_coach=c,
                                     basis="team article infobox", source="wikipedia", source_url=WIKI + l, note=""))
        for (c_, s_), ts_ in sorted((k, v) for k, v in teams_by.items() if isinstance(k, tuple) and k[0] == comp):
            if s_ not in {cs_season(comp, s) for s, _ in seasons}:
                gaps.append(dict(competition=comp, season=s_, team="(all)", note="no season article linked from " + WIKI + main))
        log(f"coaches {comp}: {sum(1 for r in rows if r['competition'] == comp)} rows from {len(seasons)} season articles")
    # national teams: coaching-history section (tenure years) or the infobox (current coach, captured today)
    counts = defaultdict(int)
    for m in matches:
        if m["competition"] in NATIONAL_COMPS:
            for t in (m["team1"], m["team2"]):
                counts[(m["competition"].split("'")[0], t)] += 1
    nat = sorted({k for k, v in counts.items() if v >= 15 and (k[1] != "Afghanistan")})
    for gender, team in nat:
        women = gender == "Cricket/Women"
        t_ = WIKI_TEAM_ALIAS.get(team, team).replace(" ", "_")
        cands = ([f"{t_}_women%27s_national_cricket_team", f"{t_}_women%27s_cricket_team"] if women else
                 [f"{t_}_national_cricket_team", f"{t_}_cricket_team"])
        page = title = None
        for c in cands:
            page = get(c)
            if page:
                title = c
                break
        comp = "Cricket/Women's internationals" if women else "Cricket/Men's internationals"
        if not page:
            gaps.append(dict(competition=comp, season="", team=team, note="no team article fetched: " + ", ".join(cands)))
            continue
        hist = coaching_history(page)
        current = infobox_coach(page)
        for y in YEARS:
            names = [n for a, b, n in hist if a <= y <= b and n.lower() not in (team.lower(), "present", "interim")]
            if names:
                rows.append(dict(competition=comp, season=str(y), team=team, team_cricsheet=team, head_coach="; ".join(dict.fromkeys(names)),
                                 basis="team article coaching-history section (tenure years; interim coaches may be missing)",
                                 source="wikipedia", source_url=WIKI + title, note="" if len(names) == 1 else "more than one coach that year"))
        if current:
            rows.append(dict(competition=comp, season="current (captured today)", team=team, team_cricsheet=team, head_coach=current,
                             basis="team article infobox", source="wikipedia", source_url=WIKI + title, note=""))
        if not hist:
            gaps.append(dict(competition=comp, season="2021-2026", team=team, note="no coaching-history list on the team article; only the current coach" if current else "no coach on the team article"))
    _write(out / "COACHES.csv", COACH_FIELDS, rows)
    cov_path = out / "COVERAGE.csv"
    if cov_path.exists():           # one COACHES row per competition-season: share of teams with a head coach
        cov = [r for r in csv.DictReader(cov_path.open(encoding="utf-8")) if r["table"] != "COACHES"]
        got = defaultdict(set)
        for r in rows:
            if r["team_cricsheet"]:
                got[(r["competition"], r["season"])].add(r["team_cricsheet"])
        nat = {"Cricket/Men's internationals": "Cricket/Men's", "Cricket/Women's internationals": "Cricket/Women's"}
        for (comp, season), teams in sorted((k, v) for k, v in teams_by.items() if isinstance(k, tuple)):
            if comp in ("Cricket/Sheffield Shield", "Cricket/County Championship"):
                continue
            src = next((n for n, pre in nat.items() if comp.startswith(pre) and comp in NATIONAL_COMPS), comp)
            key = (src, season[:4]) if src != comp else (comp, season)
            n = len(got.get(key, set()) & teams)
            cov.append(dict(competition=comp, season=season, table="COACHES", rows=n, games_expected="", games_found="",
                            completeness_note="head coach per team-season from Wikipedia /wiki/ pages; national teams by calendar year",
                            field_completeness_pct=f"teams_with_head_coach={round(100 * n / len(teams), 1) if teams else ''}"))
        _write(cov_path, ("competition", "season", "table", "rows", "games_expected", "games_found", "completeness_note",
                          "field_completeness_pct"), cov)
    _write(out / "COACH_GAPS.csv", ("competition", "season", "team", "note"), gaps)
    return dict(coach_rows=len(rows), coach_gaps=len(gaps))


# ------------------------------------------------------------------ source attempts (audited 6 Dec 2026 with ml source-audit)
SOURCE_ATTEMPTS = (
    ("https://cricsheet.org/downloads/<stem>_json.zip", "ALLOWED", "USED: 22 match archives (JSON; csv2 not needed, JSON carries more)"),
    ("https://cricsheet.org/register/people.csv", "ALLOWED", "USED: people register -> PLAYERS.csv"),
    ("https://cricsheet.org/licensing/", "ALLOWED", "READ: Open Data Commons Attribution 1.0; attribute Cricsheet"),
    ("https://cricsheet.org/missing/", "ALLOWED", "USED: matches Cricsheet knows it lacks -> games_expected in COVERAGE"),
    ("https://cricsheet.org/downloads/ (Afghanistan matches)", "NO_DATA",
     "Cricsheet withholds every match involving Afghanistan (388 overall); no permitted ball-by-ball alternate found"),
    ("https://en.wikipedia.org/wiki/<article>", "ALLOWED", "USED: head coaches (season teams tables, team-season and team infoboxes, coaching-history sections) and the 5-match spot check"),
    ("https://en.wikipedia.org/w/api.php", "BLOCKED_FOR_AI", "not used (lead's audit)"),
    ("https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use", "ALLOWED", "READ: CC BY-SA 4.0 text; facts reusable; no abusive automated use -> polite page reads only"),
    ("https://stats.espncricinfo.com/", "TERMS_REFUSED",
     "robots ALLOWED, but its terms page redirects to www.espncricinfo.com (RULES_UNKNOWN) and ESPN's terms page is BLOCKED_FOR_AI: terms unread, so not used"),
    ("https://www.espncricinfo.com/", "RULES_UNKNOWN", "HTTP 403 on robots; not used"),
    ("https://www.cricbuzz.com/", "BLOCKED_FOR_AI", "robots names every AI agent; not used"),
    ("https://www.cplt20.com/", "RULES_UNKNOWN", "not used"),
    ("https://www.thehundred.com/", "NO_RULES_FILE", "not needed: Cricsheet covers The Hundred ball by ball"),
    ("https://www.ecb.co.uk/", "NO_RULES_FILE", "not needed"),
    ("https://www.iplt20.com/", "ALLOWED", "not used: scorecards are script-rendered from feeds the brief forbids guessing; Wikipedia used for the spot check"),
    ("https://www.bigbash.com.au/ https://www.cricket.com.au/ https://www.icc-cricket.com/ https://www.psl-t20.com/ https://www.sa20.co.za/",
     "ALLOWED", "robots allow; not needed (no extra fields beyond Cricsheet; no coach history pages found)"),
)


def write_source_attempts(cache: Cache, out: Path) -> None:
    path = out / "SOURCE_ATTEMPTS.csv"
    failures = []
    fail = out / "FETCH_FAILURES.csv"
    if fail.exists():
        failures = list(csv.DictReader(fail.open(encoding="utf-8")))
    rows = [dict(url_or_host=u, status=s, note=n) for u, s, n in SOURCE_ATTEMPTS]
    seen = set()
    for f in failures + cache.failures:
        if f["url"] in seen:
            continue
        seen.add(f["url"])
        st = "NO_DATA" if "404" in f["error"] else "BLOCKED_FOR_AI" if "BLOCKED" in f["error"] else (
            "RULES_UNKNOWN" if "RULES_UNKNOWN" in f["error"] else "TECHNICAL_FAILURE")
        rows.append(dict(url_or_host=f["url"], status=st, note=f["error"]))
    _write(path, ("url_or_host", "status", "note"), rows)


# ------------------------------------------------------------------ command line
def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--cache", type=Path, required=True, help="folder OUTSIDE the repository for raw bodies")
    p.add_argument("--out", type=Path, default=OUT)
    p.add_argument("--since", default=SINCE)
    p.add_argument("--until", help="exclusive match start date")
    p.add_argument("--include-season", action="append", default=[], help="also include earlier matches with this season label")
    p.add_argument("--offline", action="store_true", help="build from the cache only; no network")
    p.add_argument("--refresh", action="store_true", help="re-download the match archives and people register")
    p.add_argument("--skip-coaches", action="store_true")
    a = p.parse_args(argv)
    t0 = time.time()
    log = lambda s: print(s, flush=True)       # noqa: E731
    cache = Cache(a.cache)
    if not a.offline:
        download(cache, refresh=a.refresh, log=log)
    log(str(build(cache, a.out, a.since, log=log, until=a.until, include_seasons=tuple(a.include_season))))
    if not a.skip_coaches:
        log(str(coaches(cache, a.out, offline=a.offline, log=log)))
    log(f"receipts: {write_receipts(cache, a.out)}")
    if cache.failures:
        fail = a.out / "FETCH_FAILURES.csv"
        old = list(csv.DictReader(fail.open(encoding="utf-8"))) if fail.exists() else []
        _write(fail, ("url", "error", "logged_at"), old + [dict(f, logged_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
                                                         for f in cache.failures])
    write_source_attempts(cache, a.out)
    log(f"failures: {len(cache.failures)}; elapsed {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
