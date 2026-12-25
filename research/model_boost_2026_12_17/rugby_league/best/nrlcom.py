"""NRL.com match-centre facts for 2021-2026 NRL games: weather, ground conditions, referee, kick-off, team lists.

    python nrlcom.py fetch 2021 2026      # private nrlcom_private.jsonl (one line per match, selected fields only)

Source: www.nrl.com draw listing (/draw/data?competition=111&season=Y&round=R) and match-centre data
(<matchCentreUrl>data). robots.txt allows these paths; every request goes through ml.source_access, at least 1.2 s
apart, with receipts. Only the fields below are kept (no odds or tips are read or stored).
Timing caveat: "weather" and "groundConditions" are filled in by the match centre on the day; whether they are set
before kick-off or corrected after it is not documented, so a test on them is an upper bound on their value.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_league/best"
UA = "sports-results-research/1.0"
NRL = "https://www.nrl.com"
_last = [0.0]


def get(url):
    from ml import source_access
    wait = 1.2 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.time()
    status, body = "200", b""
    try:
        body, _ = source_access.fetch(url, user_agent=UA, timeout=60)
    except Exception as exc:
        status = "ERR:" + type(exc).__name__ + ":" + str(exc)[:120].replace("\n", " ")
    rec = PRIV / "nrlcom_receipts.csv"
    new = not rec.exists()
    with rec.open("a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["url", "status", "bytes", "sha256", "retrieved_at"])
        w.writerow([url, status, len(body), hashlib.sha256(body).hexdigest() if body else "",
                    datetime.now(timezone.utc).isoformat(timespec="seconds")])
    if not body:
        if "403" in status or "429" in status or "REFUSED" in status:
            raise SystemExit("stopped: " + status)
        return None
    return json.loads(body)


def fetch(y0, y1):
    out = PRIV / "nrlcom_private.jsonl"
    done = set()
    if out.exists():
        done = {json.loads(l)["url"] for l in out.open()}
    for Y in range(y0, y1 + 1):
        for R in range(1, 32):
            d = get(f"{NRL}/draw/data?competition=111&season={Y}&round={R}")
            if not d:
                continue
            for fx in d.get("fixtures", []):
                u = fx.get("matchCentreUrl")
                if fx.get("type") != "Match" or not u or u in done:
                    continue
                m = get(NRL + u + "data")
                if not m:
                    continue
                keep = dict(url=u, season=Y, round=R, roundTitle=m.get("roundTitle"), startTime=m.get("startTime"),
                            venue=m.get("venue"), venueCity=m.get("venueCity"), weather=m.get("weather"),
                            groundConditions=m.get("groundConditions"),
                            officials=[(o.get("firstName"), o.get("lastName"), o.get("position")) for o in m.get("officials", [])],
                            home=m.get("homeTeam", {}).get("nickName"), away=m.get("awayTeam", {}).get("nickName"),
                            home_score=m.get("homeTeam", {}).get("score"), away_score=m.get("awayTeam", {}).get("score"),
                            home_players=[(p.get("firstName"), p.get("lastName"), p.get("position"), p.get("number"))
                                          for p in m.get("homeTeam", {}).get("players", [])],
                            away_players=[(p.get("firstName"), p.get("lastName"), p.get("position"), p.get("number"))
                                          for p in m.get("awayTeam", {}).get("players", [])])
                with out.open("a") as fh:
                    fh.write(json.dumps(keep) + "\n")
                done.add(u)
        print("season", Y, "matches so far", len(done), flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "fetch":
        fetch(int(sys.argv[2]), int(sys.argv[3]))
