"""Rugby union training table for the 17 Dec 2026 model boost (private output, receipts kept).

Usage (repository root):
    python3 research/model_boost_2026_12_17/rugby_union/data.py download   # ESPN scoreboards, cached, >= 1.1 s per request
    python3 research/model_boost_2026_12_17/rugby_union/wiki_extra.py      # Wikipedia articles for non-ESPN competitions
    python3 research/model_boost_2026_12_17/rugby_union/data.py build      # offline: raw -> games.csv

Sources
- ESPN site API rugby scoreboards, site.api.espn.com/apis/site/v2/sports/rugby/<league>/scoreboard?dates=<YYYY>&limit=1000.
  robots for this host is unreadable (RULES_UNKNOWN in research/source_routes); used under the owner's typed override of
  17 Dec 2026 ("If the stats are good and accurate then include them"), with a measured cross-check against the
  independent gap-fill rows (Wikipedia / GitHub international results) reported by `build`.
- Gap-fill rows ~/sports_private_data/audit_20261217/gap_fill/combined.csv (fit_allowed=1 only): NPC, Bledisloe, SuperSevens.
- Wikipedia season articles (CC BY-SA 4.0) parsed with the repository's checked parser by wiki_extra.py: Japan Top League /
  League One, Currie Cup 2023+, Pro D2 (competitions ESPN does not carry).
- Japan Rugby League One Division 1 2022-2026-27 from the league's own schedule pages (league_one.py, league-one.jp;
  replaces the thin Wikipedia rows for those seasons; cross-checked on the overlapping play-off games).
- GitHub international results (parker-torgersen/Rugby-Statistics-App results.csv, pinned commit, already in the gap-fill raw
  folder) for test matches before ESPN coverage.
One source per competition-year: ESPN first; another source fills only competition-years ESPN lacks.

Scores are 80-minute scores. ESPN games whose linescores have more than two periods, or whose status detail says extra
time ("AET"), are flagged extra_time=1 and excluded from fitting (the 80-minute score is not separately recorded).
No bookmaker prices are read or stored anywhere.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_union"
RAW = PRIV / "raw/espn"
RECEIPTS = PRIV / "raw/receipts.csv"
GAPFILL = Path.home() / "sports_private_data/audit_20261217/gap_fill/combined.csv"
INTL = Path.home() / "sports_private_data/audit_20261217/gap_fill/afl_rugby/raw/gh_intl_rugby_results/results.csv"
OUT = PRIV / "games.csv"

# ESPN league id -> (competition label used in this lane, lane)
LEAGUES = {
    "267979": ("Premiership", "15s"),
    "270557": ("United Rugby Championship", "15s"),
    "270559": ("Top 14", "15s"),
    "242041": ("Super Rugby", "15s"),
    "289271": ("Super Rugby", "15s"),          # 2020-21 Super Rugby Aotearoa
    "289272": ("Super Rugby", "15s"),          # 2020-21 Super Rugby AU
    "289277": ("Super Rugby", "15s"),          # 2021 Trans-Tasman
    "271937": ("Champions Cup", "15s"),
    "272073": ("Challenge Cup", "15s"),
    "180659": ("Six Nations", "15s"),
    "244293": ("The Rugby Championship", "15s"),
    "289274": ("The Rugby Championship", "15s"),  # 2020 Tri Nations
    "289234": ("Tests", "15s"),
    "268565": ("Tests", "15s"),                # British and Irish Lions tours
    "17567": ("Tests", "15s"),                 # Nations Championship (2026)
    "164205": ("Rugby World Cup", "15s"),
    "270555": ("Currie Cup", "15s"),
    "270563": ("NPC", "15s"),
    "236461": ("Anglo-Welsh Cup", "15s"),
    "289262": ("Major League Rugby", "15s"),
    "282": ("Olympic Sevens", "7s"),
}
YEARS = range(2005, 2027)
UA = "Mozilla/5.0 (research script; results only)"


def _receipt(row):
    new = not RECEIPTS.exists()
    RECEIPTS.parent.mkdir(parents=True, exist_ok=True)
    with RECEIPTS.open("a", newline="") as fp:
        w = csv.writer(fp)
        if new:
            w.writerow(["source", "url", "file", "status", "bytes", "sha256", "fetched_utc"])
        w.writerow(row)


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    for lg in LEAGUES:
        for y in YEARS:
            f = RAW / f"{lg}_{y}.json.gz"
            if f.exists():
                continue
            url = f"https://site.api.espn.com/apis/site/v2/sports/rugby/{lg}/scoreboard?dates={y}&limit=1000"
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
            status, body = 0, b""
            for attempt in range(3):
                try:
                    with urllib.request.urlopen(req, timeout=60) as r:
                        status, body = r.status, r.read()
                        if r.headers.get("Content-Encoding") == "gzip":
                            body = gzip.decompress(body)
                    break
                except urllib.error.HTTPError as e:
                    status = e.code
                    if e.code in (403, 429):
                        print("STOP: refusal", e.code, url, flush=True)
                        _receipt(["espn", url, "", status, 0, "", datetime.now(timezone.utc).isoformat()])
                        return
                    if e.code < 500:
                        break
                except Exception as e:  # network hiccup
                    print("retry", url, e, flush=True)
                time.sleep(5 * (attempt + 1))
            time.sleep(1.1)
            sha = hashlib.sha256(body).hexdigest() if body else ""
            if status == 200 and body:
                f.write_bytes(gzip.compress(body, mtime=0))
            _receipt(["espn", url, f.name if status == 200 else "", status, len(body), sha,
                      datetime.now(timezone.utc).isoformat()])
            n = len(json.loads(body).get("events", [])) if status == 200 and body else 0
            print(lg, y, status, n, flush=True)


def _espn_rows():
    rows = []
    for f in sorted(RAW.glob("*.json.gz")):
        lg, y = f.name.split(".")[0].split("_")
        comp, lane = LEAGUES[lg]
        d = json.loads(gzip.decompress(f.read_bytes()))
        for e in d.get("events", []):
            if not e.get("competitions"):
                continue
            c = e["competitions"][0]
            st = c.get("status", e.get("status", {}))["type"]
            if not st.get("completed") or st.get("name") != "STATUS_FINAL":
                continue
            cs = c["competitors"]
            if len(cs) != 2:
                continue
            home = next((x for x in cs if x.get("homeAway") == "home"), cs[0])
            away = next((x for x in cs if x is not home), cs[1])
            try:
                hs, as_ = float(home["score"]), float(away["score"])
            except (KeyError, TypeError, ValueError):
                continue
            nper = max(len(home.get("linescores", []) or []), len(away.get("linescores", []) or []))
            detail = (st.get("detail") or "") + " " + (st.get("shortDetail") or "")
            # "FT/OT", "FT/2OT" (golden point / knockout extra time), "AET": the 80-minute score is not the final score
            et = int(nper > 2 or any(k in detail.upper() for k in ("AET", "EXTRA", "/OT", "2OT")))
            tries = {home["team"]["id"]: 0, away["team"]["id"]: 0}
            cons, pens, drops = dict.fromkeys(tries, 0), dict.fromkeys(tries, 0), dict.fromkeys(tries, 0)
            has_det = False
            for det in c.get("details", []) or []:
                t = det.get("type", {}).get("text", "")
                tid = (det.get("team") or {}).get("id")
                if tid not in tries:
                    continue
                has_det = True
                if t in ("try", "penalty try"):
                    tries[tid] += 1
                elif t == "conversion":
                    cons[tid] += 1
                elif t == "penalty goal":
                    pens[tid] += 1
                elif t == "drop goal":
                    drops[tid] += 1
            h1 = [ls.get("value") for ls in (home.get("linescores") or [])][:1]
            a1 = [ls.get("value") for ls in (away.get("linescores") or [])][:1]
            hid, aid = home["team"]["id"], away["team"]["id"]
            rows.append(dict(
                source="espn", source_ref=f"espn:{lg}:{e['id']}", league_id=lg, competition=comp, lane=lane,
                season_label=(e.get("season") or {}).get("year", y), kickoff_utc=e["date"], date=e["date"][:10],
                home=home["team"]["displayName"], away=away["team"]["displayName"], home_id=hid, away_id=aid,
                home_score=hs, away_score=as_, neutral=int(bool(c.get("neutralSite"))), extra_time=et,
                venue=(c.get("venue") or {}).get("fullName", ""),
                ht_home=h1[0] if h1 else np.nan, ht_away=a1[0] if a1 else np.nan,
                tries_home=tries[hid] if has_det else np.nan, tries_away=tries[aid] if has_det else np.nan,
                pens_home=pens[hid] if has_det else np.nan, pens_away=pens[aid] if has_det else np.nan,
            ))
    d = pd.DataFrame(rows)
    # Same event can be listed under two league ids (e.g. a Lions test in both feeds): keep one.
    d["eid"] = d.source_ref.str.split(":").str[-1]
    d = d.sort_values(["eid", "competition"]).drop_duplicates("eid", keep="first").drop(columns="eid")
    return d


INTL_MAP = {"Six Nations": ["Six Nations", "Five Nations", "Home Nations"], "The Rugby Championship": ["Rugby Championship",
            "Tri Nations", "Tri-Nations"], "Rugby World Cup": ["World Cup"]}


def _intl_rows():
    g = pd.read_csv(INTL)
    comp = np.where(g.world_cup.astype(str).eq("True"), "Rugby World Cup", "Tests")
    for k, pats in INTL_MAP.items():
        for p in pats:
            comp = np.where(g.competition.str.contains(p, case=False, na=False) & (comp == "Tests"), k, comp)
    return pd.DataFrame(dict(
        source="gh_intl", source_ref="gh_intl:" + g.index.astype(str), league_id="", competition=comp, lane="15s",
        season_label=g.date.str[:4], kickoff_utc="", date=g.date, home=g.home_team, away=g.away_team, home_id="",
        away_id="", home_score=g.home_score.astype(float), away_score=g.away_score.astype(float),
        neutral=g.neutral.astype(str).eq("True").astype(int), extra_time=0, venue=g.stadium))


def _gapfill_rows():
    g = pd.read_csv(GAPFILL, low_memory=False)
    g = g[g.sport.eq("Rugby Union") & g.fit_allowed.eq(1)]
    comp = g.scope.str.split("/").str[1].replace({"Bledisloe Cup": "Tests", "In Extenso SuperSevens": "SuperSevens"})
    lane = np.where(comp.eq("SuperSevens"), "7s", "15s")
    return pd.DataFrame(dict(
        source="gapfill:" + g.source_id.astype(str), source_ref=g.source_ref.astype(str), league_id="", competition=comp,
        lane=lane, season_label=g.season.astype(str), kickoff_utc="", date=g.date, home=g.home, away=g.away, home_id="",
        away_id="", home_score=g.home_score.astype(float), away_score=g.away_score.astype(float),
        neutral=pd.to_numeric(g.neutral, errors="coerce").fillna(0).astype(int),
        extra_time=g.endpoint.astype(str).isin(["AET", "UNKNOWN_ET"]).astype(int), venue=""))


WIKI = PRIV / "wiki_games.csv"


def _wiki_rows():
    """Wikipedia season articles parsed by wiki_extra.py (Japan Top League/League One, Currie Cup 2023+, Pro D2)."""
    if not WIKI.exists():
        return pd.DataFrame()
    g = pd.read_csv(WIKI)
    g = g[g.status.eq("played") & g.date.notna() & g.home_score.notna() & g.away_score.notna()]

    def clean(s):
        return s.astype(str).str.replace("'" * 3, "", regex=False).str.strip()

    return pd.DataFrame(dict(
        source="wikipedia", source_ref=g.source_url.astype(str) + "#" + g.game_id.astype(str), league_id="",
        competition=g.competition.str.split("/").str[1], lane="15s", season_label=g.season.astype(str), kickoff_utc="",
        date=g.date, home=clean(g.home_team), away=clean(g.away_team), home_id="", away_id="",
        home_score=g.home_score.astype(float), away_score=g.away_score.astype(float), neutral=0,
        extra_time=g.extra_time.astype(str).str.upper().isin(["Y", "1", "TRUE"]).astype(int), venue=g.venue))


L1 = PRIV / "league_one_games.csv"
L1_NAMES = {
    "BlackRams Tokyo": "Black Rams Tokyo", "GREEN ROCKETS TOKATSU": "Green Rockets Tokatsu",
    "HANAZONO KINTETSU LINERS": "Hanazono Liners", "KOBELCO KOBE STEELERS": "Kobe Steelers", "Kubota Spears": "Kubota Spears",
    "MIE Honda HEAT": "Mie Heat", "TOCHIGI Honda HEAT": "Mie Heat", "Mitsubishi Sagamihara Dynaboars": "Sagamihara DynaBoars",
    "NTTdocomo RedHurricanes Osaka": "Red Hurricanes Osaka", "SAITAMA WILD KNIGHTS": "Saitama Wild Knights",
    "SHIZUOKA BlueRevs": "Shizuoka Blue Revs", "YAMAHA SHIZUOKA BlueRevs": "Shizuoka Blue Revs",
    "ShiningArcs TOKYO-BAY URAYASU": "Urayasu D-Rocks", "URAYASU D-Rocks": "Urayasu D-Rocks",
    "TOKYO SUNGOLIATH": "Tokyo Sungoliath", "TOSHIBA BRAVE LUPUS TOKYO": "Toshiba Brave Lupus",
    "TOSHIBA BRAVE LUPUS MUSASHI": "Toshiba Brave Lupus", "TOYOTA VERBLITZ": "Toyota Verblitz",
    "YOKOHAMA CANON EAGLES": "Yokohama Eagles",
}


def _league_one_rows():
    """Japan Rugby League One Division 1 from league-one.jp (league_one.py): 2022 to 2026-27 seasons."""
    if not L1.exists():
        return pd.DataFrame()
    g = pd.read_csv(L1)
    return pd.DataFrame(dict(
        source="league-one.jp", source_ref="league-one.jp:" + g.match_id.astype(str), league_id="",
        competition="Japan League One", lane="15s", season_label=g.season.astype(str), kickoff_utc="", date=g.date,
        home=g.home.map(L1_NAMES).fillna(g.home), away=g.away.map(L1_NAMES).fillna(g.away), home_id="", away_id="",
        home_score=g.home_score.astype(float), away_score=g.away_score.astype(float), neutral=0, extra_time=0, venue=""))


# Team name harmonisation across sources (applied to non-ESPN sources; ESPN names are canonical).
ALIASES = {
    "Counties Manukau": "Counties Manukau", "Hawke's Bay": "Hawke's Bay", "Manawatu": "Manawatu",
    "USA": "United States", "United States of America": "United States",
    # Japan: Top League names -> League One names (2022 rebrand), so one club keeps one rating
    "Suntory Sungoliath": "Tokyo Sungoliath", "Panasonic Wild Knights": "Saitama Wild Knights",
    "Kobelco Steelers": "Kobe Steelers", "Toshiba Brave Lupus Tokyo": "Toshiba Brave Lupus",
    "Brave Lupus Tokyo": "Toshiba Brave Lupus", "Kubota SpearsTokyo": "Kubota Spears", "Spears Tokyo Bay": "Kubota Spears",
    "Yamaha Júbilo": "Shizuoka Blue Revs", "Yamaha Jubilo": "Shizuoka Blue Revs", "Ricoh Black Rams": "Black Rams Tokyo",
    "Canon Eagles": "Yokohama Eagles", "NTT Com Shining Arcs": "Urayasu D-Rocks",
    "NTT Communications Shining Arcs": "Urayasu D-Rocks", "Shining Arcs": "Urayasu D-Rocks",
    "Mitsubishi Sagamihara DynaBoars": "Sagamihara DynaBoars", "Mitsubishi Sagamihara Dynaboars": "Sagamihara DynaBoars",
    "Mitsubishi DynaBoars": "Sagamihara DynaBoars", "Toyota Industries Shuttles": "Toyota Industries Shuttles Aichi",
    "Shuttles Aichi": "Toyota Industries Shuttles Aichi", "Shimizu Blue Sharks": "Shimizu Koto Blue Sharks",
    "Honda Heat": "Mie Heat", "Kintetsu Liners": "Hanazono Liners", "NEC Green Rockets": "Green Rockets Tokatsu",
    "Green Rockets": "Green Rockets Tokatsu", "NTT DoCoMo Red Hurricanes": "Red Hurricanes Osaka",
}


def _norm(s):
    return s.str.strip().replace(ALIASES)


def build():
    espn = _espn_rows()
    l1 = _league_one_rows()
    wk = _wiki_rows()
    if len(l1) and len(wk):
        # one source per competition-year: league-one.jp replaces Wikipedia for League One from 2022; cross-check first
        wk_l1 = wk[wk.competition.eq("Japan League One") & (wk.date >= "2022-01-01")].copy()
        for c in ("home", "away"):
            wk_l1[c] = _norm(wk_l1[c])
        x = l1.merge(wk_l1, on=["date", "home", "away"], suffixes=("", "_w"))
        print(f"cross-check league-one.jp vs Wikipedia: {len(x)} matched, "
              f"{(x.home_score.eq(x.home_score_w) & x.away_score.eq(x.away_score_w)).sum()} agree", flush=True)
        wk = wk[~(wk.competition.eq("Japan League One") & (wk.date >= "2022-01-01"))]
    other = pd.concat([_intl_rows(), _gapfill_rows(), l1, wk], ignore_index=True)
    for c in ("home", "away"):
        other[c] = _norm(other[c])
    # Cross-check: ESPN vs independent rows on the same date and team pair.
    m = espn.merge(other, on=["date", "home", "away"], suffixes=("", "_o"))
    agree = (m.home_score.eq(m.home_score_o) & m.away_score.eq(m.away_score_o))
    print(f"cross-check ESPN vs independent: {len(m)} matched games, {agree.mean():.4f} agree", flush=True)
    xc = m.loc[~agree, ["date", "home", "away", "home_score", "away_score", "home_score_o", "away_score_o", "source_o"]]
    xc.to_csv(PRIV / "crosscheck_disagreements.csv", index=False)
    # Where ESPN disagrees with an independent source on the same date and pair, the independent score is used
    # (spot checks of the disagreements found ESPN carrying a stale in-play score, e.g. Scotland v Wales 2013-03-09 18-28).
    fix = m.loc[~agree, ["source_ref", "home_score_o", "away_score_o", "source_o"]].drop_duplicates("source_ref")
    espn = espn.merge(fix, on="source_ref", how="left")
    hit = espn.home_score_o.notna()
    espn.loc[hit, "home_score"] = espn.loc[hit, "home_score_o"]
    espn.loc[hit, "away_score"] = espn.loc[hit, "away_score_o"]
    espn.loc[hit, "tries_home"] = np.nan
    espn.loc[hit, "tries_away"] = np.nan
    espn["score_note"] = np.where(hit, "score from " + espn.source_o.astype(str) + " (ESPN disagreed)", "")
    espn = espn.drop(columns=["home_score_o", "away_score_o", "source_o"])
    pd.DataFrame([{"matched": len(m), "agree": int(agree.sum()), "rate": float(agree.mean()) if len(m) else np.nan}]).to_csv(
        PRIV / "crosscheck_summary.csv", index=False)
    # One source per competition-year: other rows only where ESPN has no rows for that competition-year,
    # and never a game ESPN already has (same date and unordered pair).
    espn["year"] = espn.date.str[:4]
    other["year"] = other.date.str[:4]
    have = set(zip(espn.competition, espn.year))
    other = other[[(c, y) not in have for c, y in zip(other.competition, other.year)]]
    key = lambda d: d.date + "|" + np.minimum(d.home, d.away) + "|" + np.maximum(d.home, d.away)
    other = other[~key(other).isin(set(key(espn)))]
    other = other[~key(other).duplicated(keep="first")]
    # Tests from gh_intl only before ESPN's first test year.
    d = pd.concat([espn, other], ignore_index=True)
    d = d[d.home_score.notna() & d.away_score.notna() & (d.home != d.away)]
    d = d.sort_values(["date", "kickoff_utc", "source_ref"]).reset_index(drop=True)
    d["fit_ok"] = ((d.extra_time == 0) & (d.home_score + d.away_score > 0)).astype(int)
    d.to_csv(OUT, index=False)
    s = d.groupby(["lane", "competition", "source"]).agg(n=("date", "size"), first=("date", "min"), last=("date", "max"))
    s.to_csv(PRIV / "coverage_by_source.csv")
    print(s.to_string())
    y = d[d.date >= "2011-12-16"].assign(year=lambda x: x.date.str[:4]).pivot_table(
        index="competition", columns="year", values="date", aggfunc="size", fill_value=0)
    y.to_csv(Path(__file__).with_name("results") / "data_rows_by_competition_year.csv")
    print(len(d), "rows written to", OUT)
    return d


if __name__ == "__main__":
    {"download": download, "build": build}[sys.argv[1]]()
