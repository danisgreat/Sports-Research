#!/usr/bin/env python3
"""Pre-game weather FORECASTS for AFL and AFLW games, 2024 on (research only, 18 December 2026).

    python3 fetch_weather_fc.py fetch     # Open-Meteo previous-runs API, one small request per ground and game day
    python3 fetch_weather_fc.py fetch_months   # the rest: one request per ground and month (faster; used after 18 Dec)
    python3 fetch_weather_fc.py build     # -> tables/weather_forecast_games.csv

Open-Meteo's "previous runs" API keeps, for every hour, the value forecast by the model run made 0, 1, 2, 3 days earlier
(`precipitation` = latest run, `precipitation_previous_day1` = the run 24-48 h before, ...). It has data from early 2024.
Unlike the "historical forecast" series (which equals the archive hour for hour), these are true pre-game forecasts.
Source note: previous-runs-api.open-meteo.com robots.txt disallows all agents; fetched under the owner's 17 December 2026
override for public historical data (no 403/429/CAPTCHA got round; on a daily-quota 429 the run stops and can be resumed).
Game window: the 3 hours from the bounce (UTC). Docklands/Marvel Stadium has a roof: rain set to 0 in the features.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import timedelta

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import PRIV0, RAW, TAB, Refused, get, venue_coords  # noqa: E402

VARS = ["precipitation", "precipitation_previous_day1", "precipitation_previous_day2", "precipitation_previous_day3",
        "wind_speed_10m", "wind_speed_10m_previous_day1", "wind_speed_10m_previous_day2",
        "temperature_2m_previous_day1", "wind_gusts_10m_previous_day1"]
RAWW = os.path.join(RAW, "openmeteo_prev")


def games() -> pd.DataFrame:
    g = pd.read_csv(os.path.join(PRIV0, "tables", "games.csv"))
    g = g[(g.date >= "2024-01-15") & g.start_utc.notna()].copy()
    V, roof = venue_coords()
    g["xy"] = g.venue.map(V)
    g["roofed"] = g.venue.isin(roof).astype(int)
    miss = g[g.xy.isna()].venue.value_counts()
    if len(miss):
        print("no coordinates:", miss.to_dict())
    return g[g.xy.notna()].reset_index(drop=True)


def fetch():
    g = games()
    g["st"] = pd.to_datetime(g.start_utc, utc=True)
    jobs = {}
    for _, r in g.iterrows():
        d0 = (r.st - timedelta(hours=3)).strftime("%Y-%m-%d")
        d1 = (r.st + timedelta(hours=4)).strftime("%Y-%m-%d")
        jobs[(r.xy, d0, d1)] = 1
    print("requests", len(jobs), flush=True)
    done = 0
    for (xy, d0, d1) in sorted(jobs, key=lambda k: k[1]):
        lat, lon = xy
        url = (f"https://previous-runs-api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&start_date={d0}"
               f"&end_date={d1}&hourly={','.join(VARS)}&timezone=UTC")
        path = os.path.join(RAWW, f"prev_{lat}_{lon}_{d0}_{d1}.json")
        try:
            get(url, path, gap=1.2)
        except Refused as exc:
            print("STOP (refused/quota):", exc, flush=True)
            return
        except Exception as exc:  # noqa: BLE001
            print("failed", url, exc, flush=True)
        done += 1
        if done % 50 == 0:
            print(done, d0, flush=True)
    print("fetch complete", done)


def month_path(lat, lon, ym: str) -> str:
    return os.path.join(RAWW, f"month_{lat}_{lon}_{ym}.json")


def fetch_months():
    """Same data, one request per ground and calendar month (about 3x fewer requests than one per game; the provider
    weights a request by its days x variables, so the quota use is about the same). Skips games already fetched."""
    g = games()
    g["st"] = pd.to_datetime(g.start_utc, utc=True)
    jobs = {}
    for _, r in g.iterrows():
        d0 = (r.st - timedelta(hours=3)).strftime("%Y-%m-%d")
        d1 = (r.st + timedelta(hours=4)).strftime("%Y-%m-%d")
        if os.path.exists(os.path.join(RAWW, f"prev_{r.xy[0]}_{r.xy[1]}_{d0}_{d1}.json")):
            continue
        for d in {d0, d1}:
            jobs[(r.xy, d[:7])] = 1
    print("month requests", len(jobs), flush=True)
    done = 0
    for (xy, ym) in sorted(jobs, key=lambda k: k[1]):
        lat, lon = xy
        start = pd.Timestamp(ym + "-01")
        end = min(start + pd.offsets.MonthEnd(0), pd.Timestamp("2026-12-16"))
        url = (f"https://previous-runs-api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
               f"&start_date={start:%Y-%m-%d}&end_date={end:%Y-%m-%d}&hourly={','.join(VARS)}&timezone=UTC")
        try:
            get(url, month_path(lat, lon, ym), gap=1.2)
        except Refused as exc:
            print("STOP (refused/quota):", exc, flush=True)
            return
        except Exception as exc:  # noqa: BLE001
            print("failed", url, exc, flush=True)
        done += 1
        if done % 25 == 0:
            print(done, ym, flush=True)
    print("fetch complete", done)


def _hourly(path: str):
    j = json.load(open(path))
    h = pd.DataFrame(j.get("hourly", {}))
    if len(h):
        h["time"] = pd.to_datetime(h["time"], utc=True)
        h = h.set_index("time")
    return h


def build() -> pd.DataFrame:
    g = games()
    g["st"] = pd.to_datetime(g.start_utc, utc=True)
    out = []
    for _, r in g.iterrows():
        lat, lon = r.xy
        d0 = (r.st - timedelta(hours=3)).strftime("%Y-%m-%d")
        d1 = (r.st + timedelta(hours=4)).strftime("%Y-%m-%d")
        path = os.path.join(RAWW, f"prev_{lat}_{lon}_{d0}_{d1}.json")
        paths = [path] if os.path.exists(path) else sorted({month_path(lat, lon, d0[:7]), month_path(lat, lon, d1[:7])})
        paths = [p for p in paths if os.path.exists(p)]
        rec = dict(comp=r.comp, date=r.date, home=r.home, away=r.away, venue=r.venue, start_utc=r.start_utc,
                   roofed=int(r.roofed), lat=lat, lon=lon)
        if paths:
            h = pd.concat([_hourly(p) for p in paths]).sort_index() if len(paths) > 1 else _hourly(paths[0])
            h = h[~h.index.duplicated()] if len(h) else h
            if len(h):
                st = r.st.floor("h")
                win = h.loc[st: st + timedelta(hours=2)]
                for lead, sfx in ((0, ""), (1, "_previous_day1"), (2, "_previous_day2"), (3, "_previous_day3")):
                    pc = f"precipitation{sfx}"
                    if pc in win and win[pc].notna().any():
                        rec[f"fc{lead}_rain"] = float(win[pc].sum())
                    wc = f"wind_speed_10m{sfx}"
                    if wc in win and win[wc].notna().any():
                        rec[f"fc{lead}_wind"] = float(win[wc].mean())
                if "temperature_2m_previous_day1" in win and win["temperature_2m_previous_day1"].notna().any():
                    rec["fc1_temp"] = float(win["temperature_2m_previous_day1"].mean())
                if "wind_gusts_10m_previous_day1" in win and win["wind_gusts_10m_previous_day1"].notna().any():
                    rec["fc1_gust"] = float(win["wind_gusts_10m_previous_day1"].max())
                rec["src_ref"] = "|".join(os.path.basename(p) for p in paths)
        out.append(rec)
    d = pd.DataFrame(out)
    # observed (ERA5 archive) from the best model's private table, for the cross-check
    wp = os.path.join(PRIV0, "best", "tables", "weather_games.csv")
    if os.path.exists(wp):
        w = pd.read_csv(wp)[["date", "home", "away", "obs_rain", "obs_wind", "obs_temp"]].drop_duplicates(["date", "home", "away"])
        d = d.merge(w, on=["date", "home", "away"], how="left")
    os.makedirs(TAB, exist_ok=True)
    d.to_csv(os.path.join(TAB, "weather_forecast_games.csv"), index=False)
    print(len(d), "games;", d.filter(like="fc1_rain").notna().sum().to_dict())
    return d


if __name__ == "__main__":
    {"fetch": fetch, "fetch_months": fetch_months, "build": build}[sys.argv[1]]()
