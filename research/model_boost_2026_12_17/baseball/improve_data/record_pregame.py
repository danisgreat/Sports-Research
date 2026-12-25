"""Forward recorder (start of the 2027 season): capture, WITH a timestamp, what is known before MLB games.

No free archive keeps (a) the probable pitchers as announced the morning before, (b) the day-before wind forecast
for every park from the default weather blend, or (c) when an opening line was first posted. This script builds that
history going forward. Run it on the owner's machine (or any machine) once or several times a day, e.g. 09:00 and
17:00 US Eastern; every run appends one JSON line per game to ~/sports_private_data/pregame_capture/<date>.jsonl.

    python record_pregame.py            # games today, tomorrow and the day after

Opening prices: no free source records when a line was first posted (ESPN core odds movement history is empty for
MLB, checked 18 Dec 2026). Record them in the request itself: `Opening: ... (posted <time>)`.

Each record: capture_utc, gamePk, officialDate, first pitch (UTC), venue, probable pitchers (MLBAM id + name),
Open-Meteo forecast at the park for the first-pitch hour (temperature, wind speed/direction; previous model run
lead noted), and optionally the odds as listed at capture time. Prices go to the private folder only.
At most 1 request per second per host; a 403/429 stops the run.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

OUT = Path.home() / "sports_private_data/pregame_capture"
UA = "Mozilla/5.0 (research data collection)"
_last: dict[str, float] = {}


def get_json(url: str):
    host = url.split("/")[2]
    wait = 1.05 - (time.time() - _last.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    _last[host] = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            raise SystemExit(f"stopped: {e.code} from {host}")
        return None
    except Exception:
        return None


def before_pitch(game, observed):
    """Only save explicitly pregame games with an unambiguous future UTC start."""
    if game.get("status", {}).get("abstractGameState") != "Preview":
        return False
    try:
        start = datetime.fromisoformat(game["gameDate"].replace("Z", "+00:00"))
    except (AttributeError, KeyError, ValueError):
        return False
    return start.tzinfo is not None and observed < start


def main() -> None:
    now = datetime.now(timezone.utc)
    cap = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    d0 = (now - timedelta(hours=10)).date()
    d1 = d0 + timedelta(days=2)
    sch = get_json(f"https://statsapi.mlb.com/api/v1/schedule?sportId=1&startDate={d0}&endDate={d1}"
                   f"&hydrate=probablePitcher,venue(location)")
    if not sch:
        raise SystemExit("no schedule")
    OUT.mkdir(parents=True, exist_ok=True)
    wx_cache: dict = {}
    n = 0
    with open(OUT / f"{now.date()}.jsonl", "a") as fh:
        for day in sch.get("dates", []):
            for g in day["games"]:
                if not before_pitch(g, datetime.now(timezone.utc)):
                    continue
                t = g["teams"]
                v = g.get("venue", {})
                loc = (v.get("location") or {}).get("defaultCoordinates") or {}
                rec = {"capture_utc": cap, "gamePk": g["gamePk"], "officialDate": g.get("officialDate"),
                       "first_pitch_utc": g.get("gameDate"), "state": g["status"].get("detailedState"),
                       "venue_id": v.get("id"), "venue": v.get("name"),
                       "home": t["home"]["team"]["name"], "away": t["away"]["team"]["name"],
                       "home_probable": t["home"].get("probablePitcher"),
                       "away_probable": t["away"].get("probablePitcher")}
                lat, lon = loc.get("latitude"), loc.get("longitude")
                if lat is not None and lon is not None:
                    key = (round(lat, 2), round(lon, 2))
                    if key not in wx_cache:
                        wx_cache[key] = get_json(
                            f"https://api.open-meteo.com/v1/forecast?latitude={key[0]}&longitude={key[1]}"
                            f"&hourly=temperature_2m,wind_speed_10m,wind_direction_10m,precipitation_probability"
                            f"&temperature_unit=fahrenheit&wind_speed_unit=mph&timezone=UTC&forecast_days=4")
                    w = wx_cache[key]
                    if w and g.get("gameDate"):
                        hk = g["gameDate"][:13] + ":00"
                        h = w["hourly"]
                        if hk in h["time"]:
                            i = h["time"].index(hk)
                            rec["forecast"] = {k: h[k][i] for k in h if k != "time"}
                            rec["forecast"]["model"] = "open-meteo best_match"
                observed = datetime.now(timezone.utc)
                if not before_pitch(g, observed):
                    continue
                rec["capture_utc"] = observed.isoformat(timespec="microseconds").replace("+00:00", "Z")
                fh.write(json.dumps(rec) + "\n")
                n += 1
    print("captured", n, "games at", cap)


if __name__ == "__main__":
    main()
