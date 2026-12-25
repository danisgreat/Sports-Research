"""Extend the ESPN pickcenter (DraftKings open/close WITH prices) sample for NCAA D-I men, 2025-11-15 .. 2026-12-15.

The closing round fetched a seeded random 2,500-game sample; this fetches the rest of the season's games (owner
override of robots for site.api.espn.com, as in closing.py).  Two workers, request starts >= 1.1 s apart (below 1 request/second).
Raw output is private: ~/sports_private_data/model_boost_2026_12_17/basketball/market/raw/pickcenter_ncaa_extra.jsonl
Lines are used for the market-residual EVALUATION and, per the owner's 18 Dec decision, as model inputs.
"""
import hashlib
import json
import subprocess
import time
from pathlib import Path

import pandas as pd

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball"
OUT = PRIV / "market/raw/pickcenter_ncaa_extra.jsonl"
OLD = PRIV / "closing/espn/pickcenter_mens-college-basketball.jsonl"
NCAA = "Basketball/NCAA Division I Men"


def main(start="2025-11-15", end="2026-12-15"):
    o = pd.read_parquet(PRIV / "tables/oot_ext.parquet", columns=["date", "competition", "game_id"])
    g = o.loc[o.competition.eq(NCAA) & (o.date >= start) & (o.date <= end) & o.game_id.str.startswith("espn:")]
    done = set()
    for f in (OLD, OUT):
        if f.exists():
            for x in f.open():
                r = json.loads(x)
                if "error" not in r:
                    done.add(r["game_id"])
    todo = sorted(set(g.game_id) - done)
    print("to fetch", len(todo), flush=True)
    import threading
    from concurrent.futures import ThreadPoolExecutor
    lock, slot, stop = threading.Lock(), [0.0], [False]

    def one(gid):
        if stop[0]:
            return None
        with lock:                          # request STARTS spaced >= 1.1 s apart: below 1 request/second/host
            w = slot[0] + 1.1 - time.time()
            if w > 0:
                time.sleep(w)
            slot[0] = time.time()
        return fetch(gid, stop)

    with OUT.open("a") as fh, ThreadPoolExecutor(max_workers=2) as ex:
        for i, rec in enumerate(ex.map(one, todo)):
            if rec is None:
                continue
            fh.write(json.dumps(rec) + "\n")
            fh.flush()
            if i % 250 == 0:
                print(i, rec["game_id"], len(rec.get("pickcenter", [])), flush=True)


def fetch(gid, stop):
    if True:
        if True:
            url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event={gid[5:]}"
            r = subprocess.run(["curl", "-sS", "--max-time", "30", "-w", "\n%{http_code}", url], capture_output=True)
            body, _, code = r.stdout.rpartition(b"\n")
            rec = {"game_id": gid, "url": url, "fetched_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                   "http": code.decode(errors="replace"), "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}
            if rec["http"] in ("403", "429"):
                rec["error"] = "http " + rec["http"]
                stop[0] = True
                print("STOP: server refused with", rec["http"], flush=True)
                return rec
            try:
                d = json.loads(body)
                rec["pickcenter"] = d.get("pickcenter") or []
                h = d.get("header", {}).get("competitions", [{}])[0]
                rec["competitors"] = [(c.get("homeAway"), c.get("team", {}).get("displayName"), c.get("score"))
                                      for c in h.get("competitors", [])]
                rec["espn_date"] = h.get("date")
                for p in rec["pickcenter"]:
                    for k in ("links", "link", "header", "footer"):
                        p.pop(k, None)
                    for side in ("awayTeamOdds", "homeTeamOdds"):
                        if isinstance(p.get(side), dict):
                            p[side].pop("team", None)
            except Exception as e:
                rec["error"] = str(e)[:200]
            return rec


if __name__ == "__main__":
    main()
