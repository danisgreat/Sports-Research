"""Improvement round (18 Dec 2026), DATA agent - NCAA D-I men's lines 2021-22 .. 2024-25 (and the first three weeks of
2025-26 the market round did not cover) from ESPN core odds, one request per game.

    python fetch_lines.py ncaa            # resumable; request starts >= 1.05 s apart (below 1 request/second/host)

Source: sports.core.api.espn.com/v2/sports/basketball/leagues/mens-college-basketball/events/{id}/competitions/{id}/odds
(owner override of ESPN robots, recorded in BOOST_SPEC.md).  What it holds, verified on probes 18 Dec 2026:
  * 2021-22 and 2022-23: each book's CURRENT line only (closing-type: the last line before tip), spread and total,
    10-14 books plus 'consensus'.  No opener.
  * 2023-24 onwards: each book's OPEN and CLOSE spread/total with prices and moneylines.
A 403/429 stops the run (never get round a refusal).  Raw bodies are private (gzip JSON lines with '$ref' links removed);
the sha256 of the full body is the receipt.  Prices are private; only aggregates are committed.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball"
OUT = PRIV / "improve_data"
RAW = OUT / "raw"
NCAA = "Basketball/NCAA Division I Men"
UA = "Mozilla/5.0 (research; basketball model evaluation)"
S = requests.Session()
S.headers["User-Agent"] = UA


def strip(x):
    if isinstance(x, dict):
        return {k: strip(v) for k, v in x.items() if k not in ("$ref", "links", "link")}
    if isinstance(x, list):
        return [strip(v) for v in x]
    return x


def receipt(url, n, sha, status):
    with open(OUT / "receipts.csv", "a") as f:
        f.write(f"{url},{n},{sha},{status},{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}\n")


def ncaa_games():
    o = pd.read_parquet(PRIV / "tables/oot_ext.parquet", columns=["date", "competition", "game_id"])
    n = o.loc[o.competition.eq(NCAA) & o.game_id.str.startswith("espn:")]
    order = [("2024-08-01", "2025-07-31"), ("2023-08-01", "2024-07-31"), ("2025-08-01", "2025-11-23"),
             ("2022-08-01", "2023-07-31"), ("2021-08-01", "2022-07-31")]
    out = []
    for a, b in order[3:]:            # a 40-game sample of the two current-line-only seasons first (parser check)
        x = n.loc[(n.date >= a) & (n.date <= b)].sort_values("date")
        out += list(x.game_id.str[5:].iloc[len(x) // 2: len(x) // 2 + 40])
    for a, b in order:
        x = n.loc[(n.date >= a) & (n.date <= b)].sort_values("date")
        out += [g for g in x.game_id.str[5:] if g not in out[:80]]
    return out


def run_ncaa():
    RAW.mkdir(parents=True, exist_ok=True)
    f = RAW / "espn_core_odds_ncaa.jsonl.gz"
    done = set()
    if f.exists():
        try:
            with gzip.open(f, "rt") as fh:
                for line in fh:
                    try:
                        done.add(json.loads(line)["event"])
                    except Exception:
                        pass
        except EOFError:
            pass
    todo = [g for g in ncaa_games() if g not in done]
    print(f"todo {len(todo)} (done {len(done)})", flush=True)
    import threading
    from concurrent.futures import ThreadPoolExecutor
    lock, wlock, slot, stop = threading.Lock(), threading.Lock(), [0.0], [None]

    def one(ev):
        if stop[0]:
            return None
        with lock:                      # request STARTS >= 1.05 s apart across both workers (< 1 request/second)
            w = slot[0] + 1.05 - time.time()
            if w > 0:
                time.sleep(w)
            slot[0] = time.time()
        url = (f"https://sports.core.api.espn.com/v2/sports/basketball/leagues/mens-college-basketball/events/{ev}/"
               f"competitions/{ev}/odds?limit=50")
        r = None
        for k in range(3):
            try:
                r = S.get(url, timeout=40)
                break
            except requests.RequestException:
                time.sleep(5 * (k + 1))
        if r is None:
            return None
        if r.status_code in (403, 429):
            receipt(url, 0, "", r.status_code)
            stop[0] = f"{r.status_code} from ESPN core; stopped (never get round a refusal)"
            return None
        sha = hashlib.sha256(r.content).hexdigest()
        rec = {"league": "mens-college-basketball", "event": ev, "status": r.status_code, "sha256": sha,
               "fetched_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "body": strip(r.json()) if r.status_code == 200 else None}
        with wlock, open(f, "ab") as fo:
            fo.write(gzip.compress((json.dumps(rec, separators=(",", ":")) + "\n").encode()))
        return (url, len(r.content), sha, r.status_code)

    with ThreadPoolExecutor(max_workers=3) as ex:   # starts still >= 1.05 s apart; 3 cover ~3 s latency
        for i, res in enumerate(ex.map(one, todo), 1):
            if res is not None and i % 100 == 0:
                receipt(*res)
                print(f"{i}/{len(todo)} {res[0].split('/events/')[1][:9]} {res[3]}", flush=True)
    if stop[0]:
        raise SystemExit(stop[0])

# ------------------------------------------------------------------------------------------------ NBL (betexplorer)
BEX = "https://www.betexplorer.com"
BEX_SEASONS = {"2026-27": "/basketball/australia/nbl/results/", "2025-26": "/basketball/australia/nbl-2025-2026/results/"}
_bex_last = [0.0]


def bex_get(path, ajax=False, referer=None):
    w = _bex_last[0] + 1.1 - time.time()
    if w > 0:
        time.sleep(w)
    _bex_last[0] = time.time()
    h = {"X-Requested-With": "XMLHttpRequest", "Referer": referer} if ajax else {}
    for k in range(4):
        try:
            r = S.get(BEX + path, timeout=40, headers=h)
            break
        except requests.RequestException:
            time.sleep(5 * (k + 1))
    else:
        raise SystemExit("betexplorer connection keeps failing; stopping")
    if r.status_code in (403, 429):
        receipt(BEX + path, 0, "", r.status_code)
        raise SystemExit(f"{r.status_code} from betexplorer; stopping (never get round a refusal)")
    receipt(BEX + path, len(r.content), hashlib.sha256(r.content).hexdigest(), r.status_code)
    return r


def run_nbl():
    """NBL closing handicap/total ladders (one book, BetMGM.us as shown) from betexplorer.com, which serves them in
    plain HTML/JSON without login (robots.txt: none).  Per match: the match page (date, full team names, score) and
    the 'ah' and 'ou' odds tables.  Raw JSON lines private."""
    import re
    out = RAW / "betexplorer_nbl.jsonl"
    done = set()
    if out.exists():
        done = {json.loads(l)["mid"] for l in out.open() if l.strip()}
    for season, path in BEX_SEASONS.items():
        r = bex_get(path)
        links = list(dict.fromkeys(re.findall(r'href="(/basketball/australia/nbl[^"]*/([A-Za-z0-9]{8})/)" class="in-match"',
                                              r.text)))
        print(season, "matches listed", len(links), flush=True)
        for href, mid in links:
            if mid in done:
                continue
            m = bex_get(href)
            dt = re.search(r'data-dt="([^"]*)"', m.text)
            teams = re.findall(r'list-details__item__title"><a[^>]*>([^<]*)</a>', m.text)
            score = re.search(r'id="js-score">([^<]*)<', m.text)
            fin = re.search(r'id="isFinished"\s*/?>|value="1" id="isFinished"', m.text)
            rec = {"mid": mid, "season": season, "href": href, "dt": dt.group(1) if dt else None, "teams": teams,
                   "score": score.group(1) if score else None, "finished": bool(fin),
                   "fetched_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
            for bt in ("ah", "ou", "ha"):
                x = bex_get(f"/match-odds/{mid}/1/{bt}/odds/?lang=en", ajax=True, referer=BEX + href)
                rows = []
                try:
                    h = x.json().get("odds", "")
                except Exception:
                    h = ""
                for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
                    bk = re.search(r'data-bookie="([^"]*)"', tr)
                    par = re.search(r'table-main__doubleparameter">([^<]*)<', tr)
                    odds = re.findall(r'data-odd="([0-9.]+)"\s*data-created="([0-9,]+)"', tr)
                    if bk and odds:
                        rows.append({"book": bk.group(1), "line": par.group(1).strip() if par else None,
                                     "odds": [o for o, _ in odds], "created": [c for _, c in odds]})
                rec[bt] = rows
            with out.open("a") as fo:
                fo.write(json.dumps(rec) + "\n")
            done.add(mid)


if __name__ == "__main__":
    if sys.argv[1:2] == ["ncaa"]:
        run_ncaa()
    elif sys.argv[1:2] == ["nbl"]:
        run_nbl()
