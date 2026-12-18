"""Downloads for the American football DATA improvement round (18 Dec 2026).

    python fetch.py <job> [args]

Every response is cached under ~/sports_private_data/model_boost_2026_12_17/american_football/improve_data/raw/ and
logged in raw/receipts.csv (url, http status, bytes, sha256, UTC time). At most one request per 1.1 s per host,
sequential. A 403 or 429 from a host stops the job for that host (never retried, never worked round).
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import os
import sys
import time

import requests

PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/american_football/improve_data")
RAW = os.path.join(PRIV, "raw")
UA = {"User-Agent": "sports-research-client/1.0"}
_last: dict = {}
BLOCKED: set = set()


class Refused(Exception):
    pass


def get(url, path=None, params=None, min_gap=1.1, timeout=120):
    """Fetch url (cached at path if given). Returns bytes or None (404 etc). Raises Refused on 403/429."""
    if path and os.path.exists(path):
        return open(path, "rb").read()
    host = url.split("/")[2]
    if host in BLOCKED:
        raise Refused(host)
    wait = min_gap - (time.time() - _last.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    _last[host] = time.time()
    r = None
    for attempt in range(3):
        try:
            r = requests.get(url, params=params, timeout=timeout, headers=UA)
            break
        except requests.RequestException:
            time.sleep(5 * (attempt + 1))
    if r is None:
        return None
    os.makedirs(RAW, exist_ok=True)
    with open(os.path.join(RAW, "receipts.csv"), "a", newline="") as f:
        csv.writer(f).writerow([r.url, r.status_code, len(r.content), hashlib.sha256(r.content).hexdigest(),
                                dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")])
    if r.status_code in (403, 429):
        BLOCKED.add(host)
        raise Refused(f"{r.status_code} from {host}")
    if r.status_code != 200:
        return None
    if path:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "wb").write(r.content)
    return r.content


CFBR = "https://raw.githubusercontent.com/sportsdataverse/cfbfastR-data/main/"
SDV = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/"
NFLV = "https://github.com/nflverse/nflverse-data/releases/download/"


def cfb_player_stats():
    for y in range(2005, 2027):
        b = get(CFBR + f"player_stats/parquet/player_stats_{y}.parquet", os.path.join(RAW, "cfbr_ps", f"player_stats_{y}.parquet"))
        print(y, None if b is None else len(b), flush=True)


def cfb_schedules():
    for y in range(2005, 2027):
        b = get(CFBR + f"schedules/parquet/cfb_schedules_{y}.parquet", os.path.join(RAW, "cfbr_sched", f"cfb_schedules_{y}.parquet"))
        print(y, None if b is None else len(b), flush=True)


def cfb_rosters():
    for y in range(2005, 2027):
        b = get(CFBR + f"rosters/parquet/cfb_rosters_{y}.parquet", os.path.join(RAW, "cfbr_rosters", f"cfb_rosters_{y}.parquet"))
        print(y, None if b is None else len(b), flush=True)


def nfl_injuries():
    for y in range(2009, 2027):
        b = get(NFLV + f"injuries/injuries_{y}.csv", os.path.join(RAW, "nflv_injuries", f"injuries_{y}.csv"))
        print(y, None if b is None else len(b), flush=True)


def nfl_snaps():
    for y in range(2012, 2027):
        b = get(NFLV + f"snap_counts/snap_counts_{y}.csv", os.path.join(RAW, "nflv_snaps", f"snap_counts_{y}.csv"))
        print(y, None if b is None else len(b), flush=True)



# ------------------------------------------------------------------ ESPN core API odds (openers, prices, timestamps)
CORE = "https://sports.core.api.espn.com/v2/sports/football/leagues/{lg}/events/{e}/competitions/{e}/odds"
BOOST = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/american_football")


def espn_odds_jobs():
    """Job list, highest priority first: NFL 2022 timestamped movement (teamrankings, provider 1002), NFL 2023-2026 and
    preseason 2022-2026 odds lists (open/close per book), college 2026, 2025, 2024, 2023 odds lists."""
    import pandas as pd
    nv = pd.read_csv(os.path.join(BOOST, "closing", "nflverse_games_full.csv"), low_memory=False)
    g = pd.read_csv(os.path.join(BOOST, "tables", "games.csv"), low_memory=False)
    jobs = []
    n22 = nv[(nv.season == 2022) & nv.espn.notna()]
    for e in n22.espn.astype(int):
        for h in (1, 2, 0):
            jobs.append(("nfl", e, f"/1002/history/{h}/movement", {"limit": 300}))
    for s in (2024, 2025, 2026):
        for e in nv[(nv.season == s) & nv.espn.notna()].espn.astype(int):
            jobs.append(("nfl", e, "", {}))
    pre = g[(g.comp == "NFL Preseason") & (g.season >= 2022)]
    for e in pre.source_ref.str.replace("espn:", "").astype(int):
        jobs.append(("nfl", e, "", {}))

    def college(s):
        c = g[g.comp.isin(["NCAA FBS", "NCAA FCS"]) & (g.season == s) & g.source_ref.str.startswith("espn:")]
        c = c.assign(fbs=c.comp.eq("NCAA FBS")).sort_values(["fbs", "date"], ascending=[False, True])
        for e in c.source_ref.str.replace("espn:", "").astype(int):
            jobs.append(("college-football", e, "", {}))
    college(2026)
    jobs.append(("MARK", 0, "end_college_2026", {}))
    college(2025)
    for e in nv[(nv.season == 2023) & nv.espn.notna()].espn.astype(int):
        jobs.append(("nfl", e, "", {}))
    college(2024)
    college(2023)
    return jobs


def espn_odds(stop_at=None):
    """stop_at: a MARK name (e.g. end_college_2026) to stop there."""
    out = os.path.join(RAW, "espn_core_odds")
    jobs = espn_odds_jobs()
    if stop_at:
        jobs = jobs[:[j[2] for j in jobs].index(stop_at)]
    jobs = [j for j in jobs if j[0] != "MARK"]
    print(len(jobs), "jobs", flush=True)
    done = 0
    for lg, e, suffix, params in jobs:
        tag = f"{lg.replace('-', '')}_{e}{suffix.replace('/', '_')}.json"
        try:
            b = get(CORE.format(lg=lg, e=e) + suffix, os.path.join(out, tag), params=params, min_gap=1.2)
        except Refused as r:
            print("STOPPED", r, flush=True)
            return
        if b is None:  # 404 etc: write an empty marker so it is not fetched again
            os.makedirs(out, exist_ok=True)
            open(os.path.join(out, tag), "w").write("{}")
        done += 1
        if done % 200 == 0:
            print(done, tag, flush=True)
    print("finished", done, flush=True)


def nfl_pbp_check(*years):
    """nflverse play-by-play and weekly rosters, only to measure the cfb starter rule on NFL games (official starters)."""
    for y in years or (2023, 2024):
        get(NFLV + f"pbp/play_by_play_{y}.parquet", os.path.join(RAW, "nflv_pbp", f"play_by_play_{y}.parquet"))
        get(NFLV + f"weekly_rosters/roster_weekly_{y}.csv", os.path.join(RAW, "nflv_rosters", f"roster_weekly_{y}.csv"))
        print(y, flush=True)


# ------------------------------------------------------------------ Open-Meteo archived forecasts (NFL outdoor stadiums)
PREV = "https://previous-runs-api.open-meteo.com/v1/forecast"
HIST = "https://historical-forecast-api.open-meteo.com/v1/forecast"
WX_VARS = ("temperature_2m", "wind_speed_10m", "wind_gusts_10m", "precipitation")


def weather():
    """One request per (outdoor/open-roof stadium, season): 2024-2026 previous-runs API (forecasts issued 1 and 2 days
    before, plus the current-day run); 2022-2023 historical-forecast API (stitched short-lead forecasts)."""
    import pandas as pd
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "edge"))
    from fetch_weather import STADIUM
    nv = pd.read_csv(os.path.join(BOOST, "closing", "nflverse_games_full.csv"), low_memory=False)
    nv = nv[(nv.season >= 2022) & nv.roof.isin(["outdoors", "open", "retractable"]) & nv.stadium_id.isin(STADIUM)]
    out = os.path.join(RAW, "openmeteo_fc")
    for (sid, season), grp in nv.groupby(["stadium_id", "season"]):
        lat, lon = STADIUM[sid]
        start = min(grp.gameday)
        end = (pd.Timestamp(max(grp.gameday)) + pd.Timedelta(days=1)).date().isoformat()
        if season >= 2024:
            url, tag = PREV, "prev"
            hourly = ",".join(v + suf for v in WX_VARS for suf in ("", "_previous_day1", "_previous_day2"))
        else:
            url, tag = HIST, "hist"
            hourly = ",".join(WX_VARS)
        params = dict(latitude=lat, longitude=lon, start_date=start, end_date=end, hourly=hourly, timezone="UTC",
                      wind_speed_unit="mph", temperature_unit="fahrenheit")
        try:
            b = get(url, os.path.join(out, f"{tag}_{sid}_{season}.json"), params=params, min_gap=2.0)
        except Refused as r:
            print("STOPPED", r, flush=True)
            return
        print(sid, season, tag, None if b is None else len(b), flush=True)


# ------------------------------------------------------------------ NOAA GFS MOS forecasts (Iowa Environmental Mesonet)
MOS = "https://mesonet.agron.iastate.edu/cgi-bin/request/mos.py"
MOS_STATION = {  # stadium -> nearest US MOS (ASOS) station
    "ATL97": "KATL", "BAL00": "KBWI", "BOS00": "KOWD", "BUF00": "KBUF", "CAR00": "KCLT", "CHI98": "KMDW",
    "CIN00": "KLUK", "CLE00": "KBKL", "DAL00": "KGPM", "DEN00": "KDEN", "GNB00": "KGRB", "HOU00": "KHOU",
    "IND00": "KIND", "JAX00": "KJAX", "KAN00": "KMKC", "LAX97": "KTOA", "LAX99": "KCQT", "MIA00": "KOPF",
    "MIN98": "KMSP", "NAS00": "KBNA", "NYC01": "KTEB", "OAK00": "KOAK", "PHI00": "KPHL", "PHO00": "KPHX",
    "PIT00": "KAGC", "SDG00": "KSAN", "SEA00": "KBFI", "SFO00": "KSFO", "SFO01": "KSJC", "TAM00": "KTPA",
    "WAS00": "KADW",
}


def mos():
    """GFS MOS (MAV) runs for each outdoor/open NFL stadium-season 2012-2026: one request per station-season
    covering 4 days before the season's first outdoor game to its last."""
    import pandas as pd
    nv = pd.read_csv(os.path.join(BOOST, "closing", "nflverse_games_full.csv"), low_memory=False)
    nv = nv[(nv.season >= 2012) & nv.roof.isin(["outdoors", "open"]) & nv.stadium_id.isin(MOS_STATION)]
    out = os.path.join(RAW, "mos")
    for (sid, season), grp in nv.groupby(["stadium_id", "season"]):
        st = MOS_STATION[sid]
        sts = (pd.Timestamp(min(grp.gameday)) - pd.Timedelta(days=4)).strftime("%Y-%m-%dT00:00Z")
        ets = (pd.Timestamp(max(grp.gameday)) + pd.Timedelta(days=2)).strftime("%Y-%m-%dT00:00Z")
        params = dict(station=st, model="GFS", sts=sts, ets=ets, format="csv")
        try:
            b = get(MOS, os.path.join(out, f"{st}_{season}.csv"), params=params, min_gap=1.5, timeout=300)
        except Refused as r:
            print("STOPPED", r, flush=True)
            return
        print(sid, st, season, None if b is None else len(b), flush=True)


# ------------------------------------------------------------------ CFL playoffs (Wikipedia)
WIKI = "https://en.wikipedia.org/w/api.php"


def cfl_wiki():
    import json as _j
    out = os.path.join(RAW, "wiki_cfl")
    for y in range(2021, 2027):
        b = get(WIKI, os.path.join(out, f"season_{y}_sections.json"),
                params=dict(action="parse", page=f"{y}_CFL_season", prop="sections", format="json"))
        if b is None:
            print(y, "no page"); continue
        secs = _j.loads(b).get("parse", {}).get("sections", [])
        idx = [s["index"] for s in secs if s["line"].strip().lower() in ("playoff bracket", "postseason", "playoffs")]
        for i in idx:
            get(WIKI, os.path.join(out, f"season_{y}_sec{i}.json"),
                params=dict(action="parse", page=f"{y}_CFL_season", prop="wikitext", section=i, format="json"))
        n = y - 1913  # 2021 -> 108th Grey Cup
        suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
        get(WIKI, os.path.join(out, f"greycup_{y}.json"),
            params=dict(action="parse", page=f"{n}{suf}_Grey_Cup", prop="wikitext", section=0, format="json"))
        print(y, idx, flush=True)


# ------------------------------------------------------------------ CFL schedules incl. playoffs (cfl.ca public API)
CFL_SEASON_ID = {2016: 27, 2017: 28, 2018: 29, 2019: 30, 2021: 32, 2022: 1, 2023: 2, 2024: 33, 2025: 34, 2026: 75}


def cfl_api():
    """cfl.ca/api/v1/content/data/schedule?seasonId=<id> (robots.txt allows all; ids as used by
    armstjc/cfl-data-repository get_schedules.py). One request per season."""
    for y, sid in CFL_SEASON_ID.items():
        try:
            b = get("https://cfl.ca/api/v1/content/data/schedule", os.path.join(RAW, "cfl_api", f"schedule_{y}.json"),
                    params={"seasonId": sid}, min_gap=2.0)
        except Refused as r:
            print("STOPPED", r)
            return
        print(y, None if b is None else len(b), flush=True)


def espn_odds_sample_2025(n="250"):
    """Cross-check sample: the first n college 2025 jobs (FBS, by date) after the 2026 mark."""
    out = os.path.join(RAW, "espn_core_odds")
    jobs = espn_odds_jobs()
    i = [j[2] for j in jobs].index("end_college_2026")
    for lg, e, suffix, params in jobs[i + 1:i + 1 + int(n)]:
        tag = f"{lg.replace('-', '')}_{e}{suffix.replace('/', '_')}.json"
        try:
            b = get(CORE.format(lg=lg, e=e) + suffix, os.path.join(out, tag), params=params, min_gap=1.2)
        except Refused as r:
            print("STOPPED", r, flush=True)
            return
        if b is None:
            open(os.path.join(out, tag), "w").write("{}")
    print("done", flush=True)


if __name__ == "__main__":
    globals()[sys.argv[1]](*sys.argv[2:])
