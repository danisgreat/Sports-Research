"""Weather at kick-off from hourly station observations with documented timing (Meteostat bulk data).

    python weather.py stations     # choose up to 2 stations within 40 km of each venue (venues.csv), private stations table
    python weather.py fetch        # download each chosen station's hourly file (bulk.meteostat.net/v2/hourly/<id>.csv.gz)
    python weather.py build        # private weather_games_meteostat_private.csv (NOT used: see isd.py, which writes
                                   # weather_games_private.csv, the table features.py reads)

Why this source: Open-Meteo's archive/forecast APIs and NASA POWER disallow AI agents in robots.txt and NOAA's
global-hourly file path does too, so they were not used; Meteostat's bulk files are allowed (robots checked by
ml.source_access). Licence: CC BY-NC 4.0 (research use; credit "Meteostat").

Timing (documented): each row is an observation at a UTC hour (`date`, `hour`); `prcp` is the precipitation total of
the preceding hour in mm, `temp` deg C, `wspd` km/h, `rhum` %, `coco` a weather condition code (7-9 rain, 10-11
freezing rain, 17-18 rain shower, 25-27 thunderstorm). Many synoptic stations report precipitation only every 3 or
6 hours (the total then covers those hours); the builder sums over windows, so that is handled conservatively.
Features per game (UTC kick-off from kickoffs.py):
  pre24_prcp   rain in the 24 hours BEFORE kick-off           -> known before kick-off (legitimate pre-game input)
  pre3_prcp    rain in the 3 hours before kick-off            -> known before kick-off
  game_prcp    rain from kick-off to 2 hours after            -> observed during the game (stands in for a forecast)
  ko_temp, ko_wspd, ko_rhum (at the hour nearest kick-off, else within 2 h), game_rain_code (coco 7-11, 17-18, 25-27
  reported from kick-off to +2 h), station_km. Wet flags: pre_wet = pre24_prcp >= 5 or pre3_prcp >= 1;
  game_wet = game_prcp >= 1 or game_rain_code.
"""
from __future__ import annotations

import gzip
import io
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import net  # noqa: E402

MS = "https://bulk.meteostat.net/v2"
SUB = "meteostat"
COLS = ["date", "hour", "temp", "dwpt", "rhum", "prcp", "snow", "wdir", "wspd", "wpgt", "pres", "tsun", "coco"]
RAIN_CODES = {7, 8, 9, 10, 11, 17, 18, 25, 26, 27}


def hav(la1, lo1, la2, lo2):
    p = math.pi / 180
    a = (math.sin((la2 - la1) * p / 2) ** 2 + math.cos(la1 * p) * math.cos(la2 * p) * math.sin((lo2 - lo1) * p / 2) ** 2)
    return 12742 * math.asin(math.sqrt(a))


def stations(max_km: float = 60.0, k: int = 2):
    S = json.loads(gzip.decompress((net.PRIV / SUB / "stations_lite.json.gz").read_bytes()))
    V = pd.read_csv(HERE / "venues.csv")
    rows = []
    for v in V.itertuples():
        cand = []
        for s in S:
            loc = s.get("location") or {}
            if loc.get("latitude") is None:
                continue
            if abs(loc["latitude"] - v.lat) > 0.6 or abs(loc["longitude"] - v.lon) > 0.8:
                continue
            inv = (s.get("inventory") or {}).get("hourly") or {}
            if not inv.get("start") or not inv.get("end"):
                continue
            d = hav(v.lat, v.lon, loc["latitude"], loc["longitude"])
            if d > max_km:
                continue
            # coverage of 2014-2026 in years (prefer long records), then distance
            cov = max(0.0, (min(pd.Timestamp(inv["end"]), pd.Timestamp("2026-12-01")) -
                            max(pd.Timestamp(inv["start"]), pd.Timestamp("2014-01-01"))).days / 365.25)
            cand.append((-round(cov), d, s["id"], s["name"].get("en"), inv["start"], inv["end"]))
        cand.sort()
        for rank, (c, d, sid, nm, a, b) in enumerate(cand[:k]):
            rows.append(dict(venue_id=v.venue_id, rank=rank, station=sid, station_name=nm, km=round(d, 1),
                             hourly_start=a, hourly_end=b, cover_years=-c))
        if not cand:
            rows.append(dict(venue_id=v.venue_id, rank=-1, station="", station_name="none within %d km" % max_km))
    T = pd.DataFrame(rows)
    T.to_csv(net.PRIV / "weather_stations_private.csv", index=False)
    T[T["rank"] >= 0].to_csv(HERE / "weather_stations.csv", index=False)   # public metadata (ids, distances)
    print(T.to_string())


def fetch():
    T = pd.read_csv(net.PRIV / "weather_stations_private.csv").dropna(subset=["station"])
    for sid in sorted(set(T.station.astype(str))):
        if not sid or sid == "nan":
            continue
        b = net.get(f"{MS}/hourly/{sid}.csv.gz", SUB, f"hourly_{sid}", gap=1.5, timeout=180)
        print(sid, None if b is None else len(b), flush=True)


_cache: dict = {}


def hourly(sid: str) -> pd.DataFrame | None:
    if sid in _cache:
        return _cache[sid]
    p = net.cache_path(SUB, f"hourly_{sid}")
    if not p.exists():
        _cache[sid] = None
        return None
    raw = gzip.decompress(p.read_bytes())          # cached body is the station's .csv.gz itself
    try:
        raw = gzip.decompress(raw)
    except OSError:
        pass
    H = pd.read_csv(io.BytesIO(raw), header=None, names=COLS)
    H = H[H.date >= "2013-12-01"]
    H["ts"] = pd.to_datetime(H.date) + pd.to_timedelta(H.hour, unit="h")
    H = H.set_index("ts").sort_index()
    _cache[sid] = H
    return H


def game_weather(H: pd.DataFrame, ko: pd.Timestamp) -> dict:
    """ko: UTC kick-off (naive). Windows on observation hours (prcp = total of the preceding hour)."""
    def ssum(a, b):           # rain falling in (ko+a, ko+b] hours
        w = H.loc[ko + pd.Timedelta(hours=a) + pd.Timedelta(minutes=1): ko + pd.Timedelta(hours=b), "prcp"]
        return float(w.sum()) if w.notna().any() else np.nan

    out = dict(pre24_prcp=ssum(-24, 0), pre3_prcp=ssum(-3, 0), game_prcp=ssum(0, 2))
    near = H.loc[ko - pd.Timedelta(hours=2): ko + pd.Timedelta(hours=2)]
    for c in ("temp", "wspd", "rhum"):
        s = near[c].dropna()
        out["ko_" + c] = float(s.iloc[np.argmin(np.abs((s.index - ko).total_seconds()))]) if len(s) else np.nan
    cc = H.loc[ko: ko + pd.Timedelta(hours=2), "coco"].dropna()
    out["game_rain_code"] = float(cc.isin(RAIN_CODES).any()) if len(cc) else np.nan
    return out


def build():
    K = pd.read_csv(net.PRIV / "kickoffs_private.csv")           # match_id, pool, season, venue_id, kickoff_utc, ...
    T = pd.read_csv(net.PRIV / "weather_stations_private.csv")
    T = T[T["rank"] >= 0]
    st = {v: list(zip(G.station.astype(str), G.km)) for v, G in T.sort_values("rank").groupby("venue_id")}
    rows = []
    for r in K.itertuples():
        ko = pd.Timestamp(r.kickoff_utc).tz_localize(None) if isinstance(r.kickoff_utc, str) else None
        rec = dict(match_id=r.match_id, kickoff_utc=r.kickoff_utc, kickoff_basis=r.kickoff_basis)
        if ko is None or r.venue_id not in st:
            rows.append(rec)
            continue
        best = None
        for sid, km in st[r.venue_id]:
            H = hourly(sid)
            if H is None:
                continue
            w = game_weather(H, ko)
            if np.isfinite(w["pre24_prcp"]) or np.isfinite(w["game_prcp"]):
                best = dict(w, station=sid, station_km=km)
                break
            if best is None and np.isfinite(w.get("ko_temp", np.nan)):
                best = dict(w, station=sid, station_km=km)
        if best:
            rec.update(best)
        rows.append(rec)
    W = pd.DataFrame(rows)
    W["pre_wet"] = np.where(W.pre24_prcp.notna() | W.pre3_prcp.notna(),
                            ((W.pre24_prcp.fillna(0) >= 5) | (W.pre3_prcp.fillna(0) >= 1)).astype(float), np.nan)
    W["game_wet"] = np.where(W.game_prcp.notna() | W.game_rain_code.notna(),
                             ((W.game_prcp.fillna(0) >= 1) | (W.game_rain_code.fillna(0) > 0)).astype(float), np.nan)
    W.to_csv(net.PRIV / "weather_games_meteostat_private.csv", index=False)   # tried first; not used (see isd.py)
    print("games", len(W), "with any weather", int(W.station.notna().sum()) if "station" in W else 0)
    return W


if __name__ == "__main__":
    {"stations": stations, "fetch": fetch, "build": build}[sys.argv[1]]()
