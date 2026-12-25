"""Kick-off weather for outdoor / open-roof NFL games from the Open-Meteo historical archive (ERA5 reanalysis, free,
no key). Evaluation round 18 Dec 2026 (beat-the-book, information features).

    python fetch_weather.py nfl      one request per outdoor game (single day, hourly temperature, wind, gusts, rain)

Timing: this is the weather that actually happened at the stadium, used as a stand-in for the kick-off forecast (a
1-day-ahead forecast of temperature and wind is close to the outcome; the closing line is set at kick-off when the
forecast is known). It is NOT knowable when the opening line is posted (6+ days before), so the opener test never uses it.
Stadium coordinates are written here (nflverse stadium_id -> lat, lon, rounded to 0.01 deg). Domes and closed roofs get no
weather (indoor flag). Raw JSON per game: ~/sports_private_data/model_boost_2026_12_17/american_football/edge/raw/openmeteo/.
At most one request per 1.1 s; a 403/429 stops the run (never retried round a refusal). Receipts in raw/receipts_openmeteo.csv.
Run of 18 Dec 2026: Open-Meteo answered 429 at 04:03 UTC after 1,559 of 2,913 games (2012 to October 2019); the fetch
stopped and was not resumed. edge.py uses nflverse's own kick-off temp/wind first and Open-Meteo only to fill gaps.
"""
import csv
import datetime as dt
import hashlib
import json
import os
import sys
import time
from zoneinfo import ZoneInfo

import pandas as pd
import requests

PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/american_football")
OUT = os.path.join(PRIV, "edge/raw/openmeteo")
NFLVERSE = os.path.join(PRIV, "closing/nflverse_games_full.csv")  # nflverse games.csv (read-only copy)
URL = "https://archive-api.open-meteo.com/v1/archive"
STADIUM = {
    "ATL00": (33.76, -84.40), "ATL97": (33.76, -84.40), "BAL00": (39.28, -76.62), "BOS00": (42.09, -71.26),
    "BUF00": (42.77, -78.79), "BUF01": (43.64, -79.39), "CAR00": (35.23, -80.85), "CHI98": (41.86, -87.62),
    "CIN00": (39.10, -84.52), "CLE00": (41.51, -81.70), "DAL00": (32.75, -97.09), "DEN00": (39.74, -105.02),
    "DET00": (42.34, -83.05), "FRA00": (50.07, 8.65), "GER00": (48.22, 11.62), "GNB00": (44.50, -88.06),
    "HOU00": (29.68, -95.41), "IND00": (39.76, -86.16), "JAX00": (30.32, -81.64), "KAN00": (39.05, -94.48),
    "LAX01": (33.95, -118.34), "LAX97": (33.86, -118.26), "LAX99": (34.01, -118.29), "LON00": (51.56, -0.28),
    "LON01": (51.46, -0.34), "LON02": (51.60, -0.07), "MAD01": (40.45, -3.69), "MEL00": (-37.82, 144.98),
    "MEX00": (19.30, -99.15), "MIA00": (25.96, -80.24), "MIN00": (44.97, -93.26), "MIN01": (44.97, -93.26),
    "MIN98": (44.98, -93.22), "MUN01": (48.22, 11.62), "NAS00": (36.17, -86.77), "NOR00": (29.95, -90.08),
    "NYC01": (40.81, -74.07), "OAK00": (37.75, -122.20), "PAR00": (48.92, 2.36), "PHI00": (39.90, -75.17),
    "PHO00": (33.53, -112.26), "PIT00": (40.45, -80.02), "RIO00": (-22.91, -43.23), "SAO00": (-23.55, -46.47),
    "SDG00": (32.78, -117.12), "SEA00": (47.60, -122.33), "SFO00": (37.71, -122.39), "SFO01": (37.40, -121.97),
    "STL00": (38.63, -90.19), "TAM00": (27.98, -82.50), "VEG00": (36.09, -115.18), "WAS00": (38.91, -76.86),
}
ET = ZoneInfo("America/New_York")


def kickoff_utc(gameday, gametime):
    h, m = (int(x) for x in str(gametime).split(":")[:2])
    d = dt.datetime.fromisoformat(gameday).replace(hour=h, minute=m, tzinfo=ET)
    return d.astimezone(dt.timezone.utc)


def nfl_targets():
    g = pd.read_csv(NFLVERSE, low_memory=False)
    g = g[(g.season >= 2012) & g.home_score.notna() & g.roof.isin(["outdoors", "open"])]
    return g


def fetch_nfl(workers=2):
    """Two worker threads share one limiter: request STARTS are at least 1.1 s apart (<= 1 request/s to the host)."""
    import threading
    from concurrent.futures import ThreadPoolExecutor
    os.makedirs(OUT, exist_ok=True)
    rc = os.path.join(OUT, "receipts_openmeteo.csv")
    g = nfl_targets()
    todo = [r for r in g.itertuples() if not os.path.exists(os.path.join(OUT, f"nfl_{r.game_id}.json"))]
    lock = threading.Lock()
    state = dict(last=0.0, n=0, stop=False)

    def one(r):
        if state["stop"]:
            return
        lat, lon = STADIUM[r.stadium_id]
        k = kickoff_utc(r.gameday, r.gametime)
        params = dict(latitude=lat, longitude=lon, start_date=k.date().isoformat(),
                      end_date=(k + dt.timedelta(hours=4)).date().isoformat(), timezone="UTC",
                      hourly="temperature_2m,wind_speed_10m,wind_gusts_10m,precipitation,snowfall",
                      wind_speed_unit="mph", temperature_unit="fahrenheit")
        with lock:
            wait = 1.1 - (time.time() - state["last"])
            if wait > 0:
                time.sleep(wait)
            state["last"] = time.time()
        try:
            resp = requests.get(URL, params=params, timeout=20)
        except requests.RequestException as exc:  # timeouts are not refusals; the run is resumable
            print("error", r.game_id, type(exc).__name__, flush=True)
            return
        with lock:
            with open(rc, "a", newline="") as f:
                csv.writer(f).writerow([resp.url, resp.status_code, len(resp.content),
                                        hashlib.sha256(resp.content).hexdigest(),
                                        dt.datetime.now(dt.timezone.utc).isoformat()])
        if resp.status_code in (403, 429):
            print("refused", resp.status_code, "- stopping", flush=True)
            state["stop"] = True
            return
        if resp.status_code != 200:
            print("status", resp.status_code, r.game_id, flush=True)
            return
        j = resp.json()
        j["_kickoff_utc"] = k.isoformat()
        j["_game_id"] = r.game_id
        json.dump(j, open(os.path.join(OUT, f"nfl_{r.game_id}.json"), "w"))
        state["n"] += 1
        if state["n"] % 200 == 0:
            print(state["n"], r.game_id, flush=True)

    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, todo))
    print("done", state["n"], "of", len(todo), flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "nfl":
        fetch_nfl()
