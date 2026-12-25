"""Daily cache for prediction-time NBA availability (improvement round, DATA agent, 18 Dec 2026).

    python refresh_daily.py                    # boxes through yesterday (ET) + today's newest official injury report
    python refresh_daily.py --date 2026-12-18  # as if run on that day (ET); --no-report / --no-boxes to skip a part
    python refresh_daily.py --backfill-days 3  # (default) also the last report of each of the 3 previous days if missing
    python refresh_daily.py --cache DIR        # default: $BB_IMPROVE_CACHE or ~/sports_private_data/.../improve_data/cache

What it writes to the cache (features.py reads it; nothing here is needed at prediction time except these files):
  nba_acc_<D>.json.gz       accumulator state after every NBA game dated <= D (ET), D = last complete game day
  nba_players_<D>.json.gz   the same state in best/params/players_nba.json.gz format
  nba_injury_<YYYY-MM-DD>_<HHMM>.json   newest official NBA injury report issued so far today (ET issue time in the
                            name, rows: game date, matchup, team, player, status, w_avail) + its PDF next to it
  refresh_log.csv           one line per run: what was fetched, sha256 receipts
Sources, all public, at most 1 request per second per host, stop on 403/429 except the injury-report S3 bucket where a
not-yet-issued report answers 403 'no such key' (a not-found, as in edge/fetch.py):
  * sportsdataverse-data release espn_nba_player_boxscores/player_box_<season>.parquet (updated daily);
  * ESPN site API NBA scoreboard + summary for game days the release does not have yet (owner override of robots);
  * ak-static.cms.nba.com/referee/injury/Injury-Report_<date>_<HH_MM><AM|PM>.pdf (15-minute slots since Dec 2025).
Leakage: a box enters the state only after its game day is complete; the state's date is that day, so features.py
uses it only for games dated after it.  A report's ET issue time is in its file name; features.py uses a report
only for games on its day or the next day, and only if issued before as_of when as_of is given.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import nba_state as NS  # noqa: E402

ET = ZoneInfo("America/New_York")
PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball/improve_data"
SDV = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_player_boxscores/"
ESPN = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/"
NBACMS = "https://ak-static.cms.nba.com/referee/injury/"
UA = "Mozilla/5.0 (research; basketball model evaluation)"
_last = {}


def get(url, host):
    import requests
    w = _last.get(host, 0) + 1.05 - time.time()
    if w > 0:
        time.sleep(w)
    _last[host] = time.time()
    for k in range(3):
        try:
            return requests.get(url, timeout=40, headers={"User-Agent": UA})
        except Exception:
            time.sleep(3 * (k + 1))
    return None


def log(cache, what, url, data, status):
    with open(cache / "refresh_log.csv", "a") as f:
        f.write(f"{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')},{what},{url},{status},"
                f"{len(data) if data else 0},{hashlib.sha256(data).hexdigest() if data else ''}\n")


def load_acc(cache):
    files = sorted(cache.glob("nba_acc_*.json.gz")) + sorted((HERE / "params").glob("nba_acc_state_*.json.gz"))

    def d(f):
        return f.name.split("_")[-1][:10]
    files.sort(key=d)
    with gzip.open(files[-1], "rt", encoding="utf8") as fh:
        return json.load(fh), files[-1].name


# ------------------------------------------------------------------------------------------------ boxes
def sdv_games(season, after, upto, cache):
    """team-games from the sportsdataverse release, dates in (after, upto]; returns {date: [(t, gid, tid, tname, box)]}"""
    import pandas as pd
    url = f"{SDV}player_box_{season}.parquet"
    r = get(url, "github")
    log(cache, "sdv_player_box", url, r.content if r is not None and r.status_code == 200 else b"",
        r.status_code if r is not None else -1)
    if r is None or r.status_code != 200:
        return {}, None
    d = pd.read_parquet(io.BytesIO(r.content))
    d = d.loc[d.season_type.isin([2, 3, 5]) & d.athlete_id.notna()]
    d["date"] = d.game_date.astype(str).str[:10]
    mx = d.date.max()
    d = d.loc[(d.date > after) & (d.date <= upto)]
    d = d.drop_duplicates(["game_id", "athlete_id"])
    d["t"] = pd.to_datetime(d.game_date_time, utc=True, errors="coerce")
    out = {}
    for (gid, tid), g in d.groupby(["game_id", "team_id"], sort=False):
        box = []
        for x in g.itertuples(index=False):
            def f(v):
                try:
                    return None if pd.isna(v) else float(v)
                except (TypeError, ValueError):
                    return None
            pm = str(x.plus_minus).replace("+", "") if x.plus_minus is not None else None
            box.append({"athlete_id": str(int(float(x.athlete_id))), "name": x.athlete_display_name,
                        "minutes": f(x.minutes) or 0.0, "points": f(x.points), "fgm": f(x.field_goals_made),
                        "fga": f(x.field_goals_attempted), "ftm": f(x.free_throws_made),
                        "fta": f(x.free_throws_attempted), "oreb": f(x.offensive_rebounds),
                        "dreb": f(x.defensive_rebounds), "ast": f(x.assists), "stl": f(x.steals),
                        "blk": f(x.blocks), "tov": f(x.turnovers), "pf": f(x.fouls), "plus_minus": f(pm)})
        t = g.t.iloc[0]
        out.setdefault(g.date.iloc[0], []).append((t.strftime("%Y-%m-%dT%H:%M:%S"), "espn:" + str(gid),
                                                   str(int(tid)), g.team_display_name.iloc[0], box))
    return out, mx


def espn_day(day, cache):
    """team-games of one ET day from ESPN; None if any game of the day is not final"""
    r = get(f"{ESPN}scoreboard?dates={day.replace('-', '')}", "espn")
    if r is None or r.status_code != 200:
        if r is not None and r.status_code in (403, 429):
            raise SystemExit(f"ESPN answered {r.status_code}; stopping")
        return None
    log(cache, "espn_scoreboard", day, r.content, r.status_code)
    evs = r.json().get("events", [])
    if any(not e["status"]["type"]["completed"] for e in evs
           if e["status"]["type"].get("name") not in ("STATUS_POSTPONED", "STATUS_CANCELED")):
        return None
    out = []
    for e in evs:
        if not e["status"]["type"]["completed"] or e.get("season", {}).get("type") not in (2, 3, 5):
            continue
        s = get(f"{ESPN}summary?event={e['id']}", "espn")
        if s is None or s.status_code != 200:
            if s is not None and s.status_code in (403, 429):
                raise SystemExit(f"ESPN answered {s.status_code}; stopping")
            return None
        log(cache, "espn_summary", e["id"], s.content, s.status_code)
        t = datetime.fromisoformat(e["date"].replace("Z", "+00:00")).strftime("%Y-%m-%dT%H:%M:%S")
        for tp in s.json()["boxscore"]["players"]:
            st = tp["statistics"][0]
            keys = st["keys"]
            box = []
            for a in st["athletes"]:
                v = dict(zip(keys, a.get("stats") or []))

                def num(k):
                    try:
                        return float(str(v.get(k)).replace("+", ""))
                    except (TypeError, ValueError):
                        return None

                def pair(k, i):
                    try:
                        return float(str(v.get(k)).split("-")[i])
                    except (TypeError, ValueError, IndexError):
                        return None
                mins = num("minutes") if not a.get("didNotPlay") else 0.0
                box.append({"athlete_id": str(a["athlete"]["id"]), "name": a["athlete"]["displayName"],
                            "minutes": mins or 0.0, "points": num("points"),
                            "fgm": pair("fieldGoalsMade-fieldGoalsAttempted", 0),
                            "fga": pair("fieldGoalsMade-fieldGoalsAttempted", 1),
                            "ftm": pair("freeThrowsMade-freeThrowsAttempted", 0),
                            "fta": pair("freeThrowsMade-freeThrowsAttempted", 1),
                            "oreb": num("offensiveRebounds"), "dreb": num("defensiveRebounds"),
                            "ast": num("assists"), "stl": num("steals"), "blk": num("blocks"),
                            "tov": num("turnovers"), "pf": num("fouls"), "plus_minus": num("plusMinus")})
            out.append((t, "espn:" + str(e["id"]), str(tp["team"]["id"]), tp["team"]["displayName"], box))
    return out


def refresh_boxes(cache, today):
    st, src = load_acc(cache)
    after = st["state_date"]
    upto = (date.fromisoformat(today) - timedelta(days=1)).isoformat()
    if after >= upto:
        print(f"boxes: state {after} already through {upto}")
        return st, False
    season = int(today[:4]) + (1 if today[5:7] >= "08" else 0)
    days, sdv_max = sdv_games(season, after, upto, cache)
    d = (date.fromisoformat(sdv_max) if sdv_max else date.fromisoformat(after)) + timedelta(days=1)
    d = max(d, date.fromisoformat(after) + timedelta(days=1))
    if sdv_max and sdv_max in days:
        days.pop(sdv_max)                # the release may hold a partial last day: take that day from ESPN
        d = date.fromisoformat(sdv_max)
    while d.isoformat() <= upto:
        x = espn_day(d.isoformat(), cache)
        if x is None:
            print(f"boxes: {d} not complete on ESPN; stopping at the previous day")
            break
        days[d.isoformat()] = x
        d += timedelta(days=1)
    applied = 0
    for day in sorted(days):
        if day <= after:
            continue
        if day > upto:
            break
        for t, gid, tid, tname, box in sorted(days[day], key=lambda g: (g[0], g[1])):
            NS.apply_team_game(st, tid, tname, gid, t, day, box)
            applied += 1
        st["state_date"] = day
    st["built_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    st["source"] = f"{src} + {applied} team-games (sportsdataverse release / ESPN summaries) via refresh_daily.py"
    print(f"boxes: {applied} team-games applied, state now {st['state_date']}")
    return st, applied > 0


# ------------------------------------------------------------------------------------------------ injury report
def slots(day, now_et):
    """report names for `day`, newest first, not after now"""
    out = []
    t = datetime.combine(date.fromisoformat(day), datetime.min.time()).replace(hour=23, minute=45, tzinfo=ET)
    while t.date().isoformat() == day:
        if t <= now_et:
            out.append((t, f"{day}_{t.strftime('%I_%M%p')}"))
        t -= timedelta(minutes=15)
    return out


def refresh_report(cache, today, now_et, max_tries=40):
    """newest official report issued today (or, failing that, yesterday evening) -> cache"""
    tried = 0
    for day in (today, (date.fromisoformat(today) - timedelta(days=1)).isoformat()):
        for t, nm in slots(day, now_et):
            if tried >= max_tries:
                return None
            out = cache / f"nba_injury_{day}_{t.strftime('%H%M')}.json"
            if out.exists():
                print(f"report: newest already cached {out.name}")
                return out
            tried += 1
            url = f"{NBACMS}Injury-Report_{nm}.pdf"
            r = get(url, "nbacms")
            if r is None:
                continue
            if r.status_code == 200 and r.content[:4] == b"%PDF":
                pdf = cache / f"Injury-Report_{nm}.pdf"
                pdf.write_bytes(r.content)
                log(cache, "nba_injury_pdf", url, r.content, 200)
                rows = parse_report(pdf)
                teams_by_date = {}
                for x in rows:
                    teams_by_date.setdefault(x["gdate"], set()).add(x["team"])
                rep = {"issued_et": t.strftime("%Y-%m-%dT%H:%M"), "url": url,
                       "sha256": hashlib.sha256(r.content).hexdigest(), "rows": rows,
                       "teams_by_date": {k: sorted(v) for k, v in teams_by_date.items()}}
                out.write_text(json.dumps(rep, indent=0))
                print(f"report: {out.name} rows {len(rows)}")
                return out
            if r.status_code == 429:
                raise SystemExit("429 from the NBA report host; stopping")
    return None


def parse_report(pdf):
    """edge/injury.py parser (pymupdf) -> list of dicts; game dates as YYYY-MM-DD"""
    sys.path.insert(0, str(HERE.parent / "edge"))
    import injury as I
    d = I.parse_pdf(pdf)
    if not len(d):
        return []
    w = {"Out": 0.0, "Doubtful": 0.0, "Questionable": 0.5, "Probable": 1.0, "Available": 1.0}
    out = []
    for r in d.itertuples(index=False):
        try:
            gd = datetime.strptime(r.gdate, "%m/%d/%Y").date().isoformat()
        except (TypeError, ValueError):
            continue
        out.append({"gdate": gd, "gtime": r.gtime, "matchup": r.match, "team": r.team, "player": r.player,
                    "status": r.status, "w_avail": w[r.status]})
    return out


def mark_listed_from_report(st, rep_file):
    """players listed on a report get last_listed = the report's game date (edge rule input)"""
    import features as F
    rep = json.loads(Path(rep_file).read_text())
    by_team = {}
    for a, p in st["players"].items():
        by_team.setdefault(p["team"], []).append((a, p))
    tnames = {tid: tm["name"] for tid, tm in st["teams"].items()}
    n = 0
    for r in rep["rows"]:
        tid = next((k for k, v in tnames.items() if F.team_match(r["team"], [v])), None)
        if tid is None:
            continue
        nm = F.report_name(r["player"])
        hit = [a for a, p in by_team.get(tid, []) if F.norm_name(p["name"]) == nm]
        if len(hit) == 1 and r["gdate"] <= st["state_date"]:
            NS.mark_listed(st, hit[0], r["gdate"])
            n += 1
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date")
    ap.add_argument("--cache", default=os.environ.get("BB_IMPROVE_CACHE", str(PRIV / "cache")))
    ap.add_argument("--no-report", action="store_true")
    ap.add_argument("--no-boxes", action="store_true")
    ap.add_argument("--backfill-days", type=int, default=3, help="also cache the last report of each of these days")
    a = ap.parse_args()
    cache = Path(a.cache)
    cache.mkdir(parents=True, exist_ok=True)
    now_et = datetime.now(ET)
    today = a.date or now_et.date().isoformat()
    if a.date and a.date < now_et.date().isoformat():
        now_et = datetime.combine(date.fromisoformat(a.date), datetime.min.time()).replace(hour=23, minute=59,
                                                                                            tzinfo=ET)
    if not a.no_report and a.backfill_days > 0:
        # the last report of each recent day the cache misses (keeps 'last_listed', the back-from-injury input, current)
        for k in range(a.backfill_days, 0, -1):
            day = (date.fromisoformat(today) - timedelta(days=k)).isoformat()
            if not list(cache.glob(f"nba_injury_{day}_*.json")):
                end = datetime.combine(date.fromisoformat(day), datetime.min.time()).replace(hour=23, minute=59,
                                                                                               tzinfo=ET)
                refresh_report(cache, day, end)
    if not a.no_boxes:
        st, changed = refresh_boxes(cache, today)
        # listings from cached reports for days already in the state keep 'last_listed' current
        for f in sorted(cache.glob("nba_injury_*.json")):
            mark_listed_from_report(st, f)
        sd = st["state_date"]
        with gzip.open(cache / f"nba_acc_{sd}.json.gz", "wt", encoding="utf8") as fh:
            json.dump(st, fh, separators=(",", ":"))
        with gzip.open(cache / f"nba_players_{sd}.json.gz", "wt", encoding="utf8") as fh:
            json.dump(NS.export_players_nba(st), fh, separators=(",", ":"))
    if not a.no_report:
        refresh_report(cache, today, now_et)


if __name__ == "__main__":
    main()
