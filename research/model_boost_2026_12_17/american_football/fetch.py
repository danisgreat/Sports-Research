"""Download American football results from public original sources (model boost, 17 Dec 2026).

    python fetch.py [espn_cfb|espn_nfl|nflverse|all]

Writes only to ~/sports_private_data/model_boost_2026_12_17/american_football/raw/:
  espn_<league>_<season>_<seasontype>_<week>_<group>.json   parsed game rows only (no odds, no prices)
  nflverse_games.csv                                        nflverse games.csv with every odds/line column dropped at read
  receipts.csv                                              url, http status, bytes, sha256 of the response, UTC time

ESPN site API scoreboards are used under the owner's override (17 Dec 2026). The scoreboard JSON carries an "odds" block on
recent games; it is never parsed or written: only ids, dates, teams, scores, quarters, venue and neutral flags are kept.
nflverse games.csv carries spread/total/moneyline columns; they are dropped before anything is written.
At most one request per second per host. Cached responses are not fetched again.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import json
import os
import sys
import threading
import time

import requests

RAW = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/american_football/raw")
ESPN = "https://site.api.espn.com/apis/site/v2/sports/football/{league}/scoreboard"
NFLVERSE = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"
ODDS_COLS = {"away_moneyline", "home_moneyline", "spread_line", "away_spread_odds", "home_spread_odds", "total_line",
             "under_odds", "over_odds"}
_last = {}


_lock = threading.Lock()


def _get(url, params=None):
    host = url.split("/")[2]
    for attempt in range(3):
        with _lock:  # at most one request start per 1.1 s per host, whatever the number of threads
            wait = 1.1 - (time.time() - _last.get(host, 0))
            if wait > 0:
                time.sleep(wait)
            _last[host] = time.time()
        try:
            r = requests.get(url, params=params, timeout=90, headers={"User-Agent": "research-client/1.0"})
            break
        except requests.RequestException:
            time.sleep(5 * (attempt + 1))
    else:
        raise RuntimeError("failed " + url)
    with _lock, open(os.path.join(RAW, "receipts.csv"), "a", newline="") as f:
        csv.writer(f).writerow([r.url, r.status_code, len(r.content), hashlib.sha256(r.content).hexdigest(),
                                dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")])
    if r.status_code in (403, 429):
        raise SystemExit(f"stopped: {r.status_code} from {host} (never get round a refusal)")
    return r


def parse_events(js, meta):
    rows = []
    for e in js.get("events", []):
        for c in e.get("competitions", []):
            comp = {t.get("homeAway"): t for t in c.get("competitors", [])}
            if set(comp) != {"home", "away"}:
                continue
            st = c.get("status", {}).get("type", {})
            row = dict(meta, event_id=e.get("id"), date_utc=c.get("date") or e.get("date"),
                       season=(e.get("season") or {}).get("year"), season_type=(e.get("season") or {}).get("type"),
                       status=st.get("name"), completed=st.get("completed"), neutral=c.get("neutralSite"),
                       conference_game=c.get("conferenceCompetition"),
                       venue=(c.get("venue") or {}).get("fullName"),
                       venue_city=((c.get("venue") or {}).get("address") or {}).get("city"),
                       venue_state=((c.get("venue") or {}).get("address") or {}).get("state"),
                       note="; ".join(n.get("headline", "") for n in c.get("notes", []) if n.get("headline")))
            for side in ("home", "away"):
                t = comp[side]
                tm = t.get("team", {})
                ls = [x.get("value") for x in (t.get("linescores") or [])]
                row.update({f"{side}_id": tm.get("id"), f"{side}_name": tm.get("displayName"),
                            f"{side}_abbr": tm.get("abbreviation"), f"{side}_location": tm.get("location"),
                            f"{side}_conf": tm.get("conferenceId"), f"{side}_score": t.get("score"),
                            f"{side}_periods": ls})
            rows.append(row)
    return rows


def espn(league, season, seasontype, week, group=None):
    tag = f"espn_{league.replace('-', '')}_{season}_{seasontype}_{week}_{group or 'all'}"
    path = os.path.join(RAW, tag + ".json")
    if os.path.exists(path):
        return json.load(open(path))
    params = {"dates": season, "seasontype": seasontype, "week": week, "limit": 1000}
    if group:
        params["groups"] = group
    r = _get(ESPN.format(league=league), params)
    if r.status_code != 200:
        return None
    js = r.json()
    cal = []
    for lg in js.get("leagues", []):
        for ent in lg.get("calendar", []):
            if isinstance(ent, dict):
                cal.append({"value": ent.get("value"),
                            "weeks": [w.get("value") for w in ent.get("entries", [])]})
    out = {"meta": {"league": league, "season": season, "seasontype": seasontype, "week": week, "group": group,
                    "url": r.url}, "calendar": cal,
           "rows": parse_events(js, {"league": league, "req_week": week, "req_seasontype": seasontype,
                                     "group": group})}
    json.dump(out, open(path, "w"))
    return out


CHECK_DAYS = ["20111008", "20121117", "20130914", "20141025", "20150919", "20161105", "20170930", "20181013",
              "20190907", "20201010", "20211002", "20221119", "20230923", "20241012", "20251101", "20260912",
              "20261003", "20261121", "20261205", "20261213"]


def espn_day(league, day, group=None):
    path = os.path.join(RAW, f"espnday_{league.replace('-', '')}_{day}_{group or 'all'}.json")
    if os.path.exists(path):
        return json.load(open(path))
    params = {"dates": day, "limit": 1000}
    if group:
        params["groups"] = group
    r = _get(ESPN.format(league=league), params)
    if r.status_code != 200:
        return None
    out = {"meta": {"league": league, "day": day, "group": group, "url": r.url},
           "rows": parse_events(r.json(), {"league": league, "day": day, "group": group})}
    json.dump(out, open(path, "w"))
    return out


def espn_season(league, season, group=None, types=(2, 3)):
    first = espn(league, season, types[0], 1, group)
    if first is None:
        return
    weeks = {}
    for ent in first["calendar"]:
        try:
            weeks[int(ent["value"])] = [int(w) for w in ent["weeks"] if w is not None]
        except (TypeError, ValueError):
            pass
    for stype in types:
        for w in weeks.get(stype, [1]):
            espn(league, season, stype, w, group)


def nflverse():
    path = os.path.join(RAW, "nflverse_games.csv")
    r = _get(NFLVERSE)
    r.raise_for_status()
    rd = csv.DictReader(io.StringIO(r.content.decode("utf8")))
    keep = [c for c in rd.fieldnames if c not in ODDS_COLS]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, keep, extrasaction="ignore")
        w.writeheader()
        for row in rd:
            w.writerow({k: row[k] for k in keep})


def main(what):
    os.makedirs(RAW, exist_ok=True)
    if what in ("nflverse", "all"):
        nflverse()
    if what in ("espn_nfl", "all"):
        for season in range(2009, 2027):
            espn_season("nfl", season, None, types=(1,))
        for season in (2025, 2026):
            espn_season("nfl", season, None, types=(2, 3))
    if what == "espn_cfb_days":
        # Every calendar day (US Eastern) that has an FBS or FCS game in the schedule mirror, newest first.
        # 2021-2026 days were checked complete in the mirror; fetch the older seasons (game days before 1 Mar 2021).
        days = [x.strip() for x in open(sys.argv[2]) if x.strip() and x.strip() < "20210301"]
        jobs = [(day, g) for day in sorted(days, reverse=True) for g in (80, 81)]
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(4) as ex:  # request starts stay >= 1.1 s apart (lock in _get)
            list(ex.map(lambda j: espn_day("college-football", j[0], j[1]), jobs))
    if what in ("espn_cfb", "all"):
        # Cross-check sample for the ESPN-id schedule mirror: whole days, FBS (80) and FCS (81) groups.
        for day in CHECK_DAYS:
            for group in (80, 81):
                espn_day("college-football", day, group)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "all")
