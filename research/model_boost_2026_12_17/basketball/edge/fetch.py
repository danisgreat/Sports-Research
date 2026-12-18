"""Edge round (18 Dec 2026) - fetchers for the basketball beat-the-book test. One process, hosts interleaved,
at most 1 request per second per host. Everything raw goes to the private folder; nothing here is committed data.

  python fetch.py all        # player boxes (sportsdataverse), ESPN core odds (open/close), NBA injury-report PDFs

Sources and what each is for:
- sportsdataverse-data releases espn_nba_player_boxscores/player_box_{y}.parquet  (and WNBA) - player minutes,
  plus-minus and box lines, used LAGGED to value players (a game's own box never enters its own forecast).
- sports.core.api.espn.com .../events/{id}/competitions/{id}/odds - per-provider OPEN and CLOSE spread/total with
  prices. EVALUATION ONLY (owner rule: never a model input). ESPN robots: owner override recorded in BOOST_SPEC.
- ak-static.cms.nba.com/referee/injury/Injury-Report_{date}_{hh}{AM|PM}.pdf - the NBA's official injury report.
  Two snapshots per game day D: the evening report of D-1 (08PM slot = 8:30 PM ET; teams must file by 5 PM local the
  day before) and the 05PM slot of D (5:30 PM ET, before almost every tip). The timestamp printed on each PDF is
  the pre-game timing receipt. A missing report answers 403 (S3 'no such key'), which is a not-found, not a block.
"""
import gzip
import hashlib
import json
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball"
EP = PRIV / "edge"
RAW = EP / "raw"
UA = "Mozilla/5.0 (research; basketball model evaluation)"
SDV = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/"
S = requests.Session()
S.headers["User-Agent"] = UA
_last = {}


import threading
_lock = threading.Lock()


def polite(host):
    """global per-host spacing of request STARTS >= 1.05 s, shared by all threads"""
    with _lock:
        t = _last.get(host, 0)
        start = max(time.time(), t + 1.05)
        _last[host] = start
    w = start - time.time()
    if w > 0:
        time.sleep(w)


def receipt(url, path, data, status):
    with open(EP / "receipts.csv", "a") as f:
        f.write(f"{url},{path},{hashlib.sha256(data).hexdigest() if data else ''},{len(data) if data else 0},"
                f"{status},{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}\n")


def get(url, host):
    polite(host)
    for k in range(3):
        try:
            r = S.get(url, timeout=40)
            if r.status_code == 429:
                raise SystemExit(f"429 from {host}; stopping (never get round a rate limit)")
            return r
        except requests.RequestException:
            time.sleep(5 * (k + 1))
    return None


def player_boxes():
    d = RAW / "sdv"
    d.mkdir(parents=True, exist_ok=True)
    for lg, yrs in (("nba", range(2008, 2028)), ("wnba", range(2008, 2027))):
        for y in yrs:
            p = d / f"{lg}_player_box_{y}.parquet"
            if p.exists():
                continue
            url = f"{SDV}espn_{lg}_player_boxscores/player_box_{y}.parquet"
            r = get(url, "github")
            if r is not None and r.status_code == 200:
                p.write_bytes(r.content)
            receipt(url, str(p), r.content if r is not None else b"", r.status_code if r is not None else -1)


def game_list():
    o = pd.read_parquet(PRIV / "tables/oot_ext.parquet", columns=["date", "competition", "game_id"])
    out = []
    lg = {"Basketball/NBA": "nba", "Basketball/NBL": "nbl", "Basketball/WNBA": "wnba"}
    # ESPN carries per-book OPEN lines only from the 2023-24 season on (earlier items hold 'current' only)
    order = [("Basketball/NBA", "2023-07-01", "2026-12-15"), ("Basketball/NBA", "2023-01-01", "2023-06-30"),
             ("Basketball/NBL", "2022-09-01", "2026-12-15"), ("Basketball/WNBA", "2023-01-01", "2026-12-15"),
             ("Basketball/WNBA", "2021-05-01", "2022-12-31"), ("Basketball/NBA", "2021-10-01", "2022-12-31")]
    for c, a, b in order:
        x = o.loc[o.competition.eq(c) & (o.date >= a) & (o.date <= b) & o.game_id.str.startswith("espn:")]
        out += [(lg[c], g[5:]) for g in x.sort_values("date").game_id]
    return out


def pdf_list():
    o = pd.read_parquet(PRIV / "tables/oot_ext.parquet", columns=["date", "competition"])
    days = sorted(o.loc[o.competition.eq("Basketball/NBA") & (o.date >= "2021-10-19") & (o.date <= "2026-12-15")].date.unique())
    # test years first, then development years
    days = [d for d in days if d >= "2023-01-01"] + [d for d in days if d < "2023-01-01"]
    out = []
    for d in days:
        dd = date.fromisoformat(d)
        # from 22 Dec 2025 the NBA names reports HH_MM (every 15 minutes); before, HH (the :30 report)
        new = d >= "2025-12-22"
        out.append(("day", d, [f"{d}_05_30PM", f"{d}_05_00PM", f"{d}_04_30PM", f"{d}_06_00PM"] if new else
                    [f"{d}_05PM", f"{d}_04PM", f"{d}_06PM", f"{d}_01PM"]))
        prev = (dd - timedelta(days=1)).isoformat()
        out.append(("eve", d, [f"{prev}_08_30PM", f"{prev}_08_00PM", f"{prev}_09_00PM", f"{prev}_07_30PM"]
                    if prev >= "2025-12-22" else [f"{prev}_08PM", f"{prev}_07PM", f"{prev}_09PM", f"{prev}_06PM"]))
    return out


def run_all():
    (EP / "odds").mkdir(parents=True, exist_ok=True)
    (RAW / "injury_pdf").mkdir(parents=True, exist_ok=True)
    player_boxes()
    games = game_list()
    pdfs = pdf_list()
    odds_f = EP / "odds" / "espn_core_odds.jsonl.gz"
    done = set()
    if odds_f.exists():
        with gzip.open(odds_f, "rt") as f:
            try:
                for line in f:
                    try:
                        done.add(json.loads(line)["event"])
                    except Exception:
                        pass
            except EOFError:
                raise SystemExit("odds file truncated: repair it (rewrite the readable lines) before resuming")
    games = [g for g in games if g[1] not in done]
    pmap_f = EP / "pdf_map.csv"
    mapped = set()
    if pmap_f.exists():
        mapped = set(tuple(l.strip().split(",")[:2]) for l in open(pmap_f) if l.strip().split(",")[2:3] != [""])
    pdfs = [p for p in pdfs if (p[0], p[1]) not in mapped]
    print(f"todo: {len(games)} odds, {len(pdfs)} report slots", flush=True)
    import threading

    wlock = threading.Lock()

    def odds_worker(part):
        if True:
            for gi, (lg, ev) in enumerate(games, 1):
                if gi % 2 != part:
                    continue
                url = (f"https://sports.core.api.espn.com/v2/sports/basketball/leagues/{lg}/events/{ev}/"
                       f"competitions/{ev}/odds?limit=50")
                r = get(url, "espncore")
                if r is not None and r.status_code in (200, 404):
                    rec = {"league": lg, "event": ev, "status": r.status_code,
                           "fetched_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                           "sha256": hashlib.sha256(r.content).hexdigest(),
                           "body": r.json() if r.status_code == 200 else None}
                    blob = gzip.compress((json.dumps(rec) + "\n").encode())
                    with wlock, open(odds_f, "ab") as fo:
                        fo.write(blob)
                elif r is not None and r.status_code == 403:
                    print("403 from ESPN core; stopping odds", flush=True)
                    return
                if gi % 200 == 0:
                    print(f"odds {gi}/{len(games)}", flush=True)

    def pdf_worker():
        for pi, (kind, d, cands) in enumerate(pdfs, 1):
            got = ""
            for c in cands:
                name = f"Injury-Report_{c}.pdf"
                p = RAW / "injury_pdf" / name
                if p.exists():
                    got = name
                    break
                url = f"https://ak-static.cms.nba.com/referee/injury/{name}"
                r = get(url, "nbacms")
                if r is not None and r.status_code == 200 and r.content[:4] == b"%PDF":
                    p.write_bytes(r.content)
                    receipt(url, str(p), r.content, 200)
                    got = name
                    break
            with open(pmap_f, "a") as f:
                f.write(f"{kind},{d},{got}\n")
            if pi % 200 == 0:
                print(f"pdf {pi}/{len(pdfs)}", flush=True)

    th = [threading.Thread(target=odds_worker, args=(0,)), threading.Thread(target=odds_worker, args=(1,)),
          threading.Thread(target=pdf_worker)]
    for t in th:
        t.start()
    for t in th:
        t.join()
    print("done", flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["all"]:
        run_all()
