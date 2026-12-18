#!/usr/bin/env python3
"""Pre-game information inputs for the best Australian rules model (research only, 18 December 2026).

    python3 build_inputs.py players     # afltables match pages (already crawled, private raw) -> player-game table
    python3 build_inputs.py weather     # Open-Meteo archive (ERA5 reanalysis) + historical forecasts by venue -> game weather
    python3 build_inputs.py all

Outputs are private (~/sports_private_data/model_boost_2026_12_17/australian_rules/best/tables/):
  player_games.csv  one row per player per AFL game 2013-2026 (date, team, player_id, fantasy-style score, %game, umpires)
  weather_games.csv one row per game 2014-2026 (AFL and AFLW): rain mm and wind/temperature over the game window, from the
                    ERA5 archive ("observed") and, where it exists, the archived pre-game forecast ("forecast")

Team selections: the match pages list the 22 (23 with the substitute from 2021) who actually played. AFL teams are named
on Thursday evening and finalised 60-90 minutes before the bounce; late changes are rare, so the played list is used as the
selected list (a small look-ahead that the report states).
Weather: Open-Meteo is free and needs no key. Roofed ground: Docklands (Marvel Stadium) roof is closed for rain, so its
games get rain 0.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(SPORT, "../../.."))
sys.path[:0] = [SPORT, ROOT]
PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/australian_rules")
BEST = os.path.join(PRIV, "best")
RAW_AT = os.path.join(PRIV, "raw", "afltables")
TAB = os.path.join(BEST, "tables")
RAW_W = os.path.join(BEST, "raw", "openmeteo")

# Venue coordinates (ground centre, 3 decimals). Names as they appear in the games table (afltables and the AFL API).
VENUES = {
    "M.C.G.": (-37.820, 144.983), "MCG": (-37.820, 144.983),
    "Docklands": (-37.816, 144.948), "Marvel Stadium": (-37.816, 144.948),
    "Kardinia Park": (-38.158, 144.355), "GMHBA Stadium": (-38.158, 144.355),
    "Adelaide Oval": (-34.916, 138.596), "Football Park": (-34.880, 138.496),
    "Perth Stadium": (-31.951, 115.889), "Optus Stadium": (-31.951, 115.889), "Subiaco": (-31.944, 115.830),
    "Gabba": (-27.486, 153.038), "Carrara": (-28.006, 153.367), "People First Stadium": (-28.006, 153.367),
    "Heritage Bank Stadium": (-28.006, 153.367),
    "S.C.G.": (-33.892, 151.225), "SCG": (-33.892, 151.225), "Sydney Showground": (-33.847, 151.067),
    "ENGIE Stadium": (-33.847, 151.067), "GIANTS Stadium": (-33.847, 151.067), "Stadium Australia": (-33.847, 151.063),
    "Accor Stadium": (-33.847, 151.063),
    "Bellerive Oval": (-42.877, 147.373), "Blundstone Arena": (-42.877, 147.373), "Ninja Stadium": (-42.877, 147.373),
    "York Park": (-41.426, 147.139), "UTAS Stadium": (-41.426, 147.139), "University of Tasmania Stadium": (-41.426, 147.139),
    "Manuka Oval": (-35.318, 149.135), "Corroboree Group Oval Manuka": (-35.318, 149.135),
    "Marrara Oval": (-12.399, 130.887), "TIO Stadium": (-12.399, 130.887), "Traeger Park": (-23.708, 133.872),
    "TIO Traeger Park": (-23.708, 133.872),
    "Eureka Stadium": (-37.540, 143.846), "Mars Stadium": (-37.540, 143.846),
    "Cazaly's Stadium": (-16.936, 145.749), "Cazalys Stadium": (-16.936, 145.749),
    "Riverway Stadium": (-19.317, 146.731), "Norwood Oval": (-34.920, 138.632), "Jiangwan Stadium": (31.305, 121.507),
    "Adelaide Arena at Jiangwan Stadium": (31.305, 121.507), "Wellington": (-41.273, 174.786),
    "Barossa Park": (-34.596, 138.967), "Summit Sports Park": (-34.890, 138.980),
    "Princes Park": (-37.784, 144.962), "IKON Park": (-37.784, 144.962), "Ikon Park": (-37.784, 144.962),
    "Whitten Oval": (-37.800, 144.886), "Mission Whitten Oval": (-37.800, 144.886),
    "Victoria Park": (-37.797, 144.996), "Arden St": (-37.799, 144.946), "Arden Street Oval": (-37.799, 144.946),
    "RSEA Park": (-37.932, 145.123), "Moorabbin Oval": (-37.932, 145.123),
    "Casey Fields": (-38.103, 145.330), "Morwell Recreation Reserve": (-38.236, 146.393),
    "Kinetic Stadium": (-38.236, 146.393),
    "Box Hill City Oval": (-37.822, 145.124), "Kinetic Stadium Box Hill": (-37.822, 145.124),
    "ETU Stadium": (-37.866, 144.990), "Peter Motley Oval": (-38.155, 144.361), "Deakin University Elite Sports Precinct": (-38.198, 144.298),
    "Swinburne Centre": (-37.812, 145.035), "Punt Road Oval": (-37.823, 144.981), "Victoria Park, Melbourne": (-37.797, 144.996),
    "Metricon Stadium": (-28.006, 153.367), "Fremantle Oval": (-32.058, 115.750), "Fremantle Community Bank Oval": (-32.058, 115.750),
    "Mineral Resources Park": (-31.932, 115.910), "Lathlain Park": (-31.932, 115.910), "Hands Oval": (-33.328, 115.636),
    "Leederville Oval": (-31.938, 115.836), "Pentanet Stadium": (-31.873, 115.800), "Rushton Park": (-32.530, 115.743),
    "Hickey Park": (-31.937, 115.903),
    "Alberton Oval": (-34.860, 138.520), "Hisense Stadium": (-34.860, 138.520), "Unley Oval": (-34.950, 138.607),
    "Thebarton Oval": (-34.919, 138.570), "Coopers Stadium": (-34.906, 138.577), "Flinders University Stadium": (-35.022, 138.567),
    "Richmond Oval": (-34.930, 138.574), "Maroondah Sports Complex": (-37.810, 145.250), "Norwood": (-34.920, 138.632),
    "Blacktown International Sportspark": (-33.769, 150.861), "Henson Park": (-33.907, 151.166), "Drummoyne Oval": (-33.852, 151.152),
    "Tramway Oval": (-33.774, 151.181), "North Sydney Oval": (-33.835, 151.208),
    "Great Barrier Reef Arena": (-21.164, 149.136), "Brighton Homes Arena": (-27.615, 152.762), "Springfield Central Stadium": (-27.615, 152.762),
    "Hickinbotham Oval": (-35.183, 138.497), "Fremantle": (-32.058, 115.750),
    "Bendigo Bank Stadium": (-36.778, 144.287), "Queen Elizabeth Oval": (-36.778, 144.287),
    "Kingston Twin Ovals": (-42.988, 147.312), "Twin Ovals": (-42.988, 147.312),
    "Avalon Airport Oval": (-38.032, 144.476), "Werribee": (-37.899, 144.661), "Mars Stadium Ballarat": (-37.540, 143.846),
    "Hobart": (-42.877, 147.373), "Launceston": (-41.426, 147.139),
    "Windy Hill": (-37.749, 144.918), "Blacktown ISP": (-33.769, 150.861), "North Hobart Oval": (-42.873, 147.318),
    "Domain Stadium": (-31.944, 115.830), "Olympic Park Oval": (-37.823, 144.985), "Reid Oval Warrnambool": (-38.380, 142.483),
}
ROOFED = {"Docklands", "Marvel Stadium"}


def _get(url: str, path: str, gap: float = 1.1) -> str:
    if os.path.exists(path) and os.path.getsize(path) > 50:
        return path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    import urllib.error
    for attempt in range(6):   # Open-Meteo's free tier limits request weight per minute/hour: wait as told, never evade
        time.sleep(gap)
        req = urllib.request.Request(url, headers={"User-Agent": "research-client/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                body = r.read()
            break
        except urllib.error.HTTPError as exc:
            if exc.code != 429 or attempt == 5:
                raise
            wait = int(exc.headers.get("Retry-After") or 0) or 120 * (attempt + 1)
            if wait > 600:   # daily quota used up: stop asking (no evasion); the caller skips this source
                raise
            print(f"429 from {url.split('?')[0]}: waiting {wait}s", flush=True)
            time.sleep(wait)
    open(path, "wb").write(body)
    with open(os.path.join(os.path.dirname(path), "receipts.tsv"), "a") as fh:
        fh.write(f"{url}\t{len(body)}\t{datetime.now(timezone.utc).isoformat()}\t{os.path.basename(path)}\n")
    return path


# ----------------------------------------------------------------------------------------------- players
FANTASY = dict(kicks=3, handballs=2, marks=3, tackles=4, frees_for=1, frees_against=-3, hitouts=1, goals=6, behinds=1)


def players() -> pd.DataFrame:
    import data as D
    from ml.bulk.private_afl import parse_at_match, parse_at_season
    rows, gmeta = [], []
    for year in range(2013, 2027):
        p = os.path.join(RAW_AT, f"seas_{year}.html")
        if not os.path.exists(p):
            continue
        url = f"https://afltables.com/afl/seas/{year}.html"
        for g in parse_at_season(open(p, encoding="latin-1").read(), url):
            if not g["match_url"]:
                continue
            mp = os.path.join(RAW_AT, g["match_url"].split("/afl/", 1)[1].replace("/", "_"))
            if not os.path.exists(mp):
                continue
            m = parse_at_match(open(mp, encoding="latin-1").read())
            if not m or len(m["teams"]) != 2:
                continue
            home, away = D.canon(g["home"]), D.canon(g["away"])
            gmeta.append(dict(date=g["date"], home=home, away=away, umpires="|".join(m["umpires"]), time_local=m["time_local"],
                              venue_at=m["venue"], ref=os.path.basename(mp)))
            for pl in m["players"]:
                fs = sum(w * (pl.get(k) or 0) for k, w in FANTASY.items())
                rows.append(dict(date=g["date"], home=home, away=away, team=D.canon(pl["team"]), player_id=pl["player_id"],
                                 player=pl["player"], fantasy=fs, pct=pl.get("pct_game_played") or 0,
                                 sub_on=pl.get("subbed_on", ""), sub_off=pl.get("subbed_off", ""),
                                 career_incl=pl.get("career_games_incl_this", "")))
    d = pd.DataFrame(rows)
    os.makedirs(TAB, exist_ok=True)
    d.to_csv(os.path.join(TAB, "player_games.csv"), index=False)
    pd.DataFrame(gmeta).to_csv(os.path.join(TAB, "match_meta.csv"), index=False)
    print("player rows", len(d), "games", len(gmeta), d.date.min(), d.date.max())
    return d


# ----------------------------------------------------------------------------------------------- weather
def _venue_xy(v: str):
    return VENUES.get(v)   # exact names only: a partial match could put a game at the wrong ground


def weather() -> pd.DataFrame:
    g = pd.read_csv(os.path.join(PRIV, "tables", "games.csv"))
    g = g[(g.season >= 2014) & g.start_utc.notna()].copy()
    g["xy"] = g.venue.map(_venue_xy)
    miss = g[g.xy.isna()].venue.value_counts()
    if len(miss):
        print("venues without coordinates:", miss.to_dict())
    g = g[g.xy.notna()]
    out = []
    for xy, gg in g.groupby("xy"):
        lat, lon = xy
        y0, y1 = gg.date.min()[:4], gg.date.max()[:4]
        frames = {}
        # ERA5 archive (reanalysis): what actually happened; an upper bound on what a pre-game forecast gives
        url = (f"https://archive-api.open-meteo.com/v1/archive?latitude={lat}&longitude={lon}&start_date={y0}-01-01"
               f"&end_date={min(int(y1), 2026)}-12-10&hourly=precipitation,temperature_2m,wind_speed_10m&timezone=UTC")
        try:
            frames["obs"] = _get(url, os.path.join(RAW_W, f"archive_{lat}_{lon}_{y0}_{y1}.json"), gap=8.0)
        except Exception as exc:  # noqa: BLE001
            print("archive failed", xy, exc, flush=True)
        # Archived forecasts (what a bettor could have seen; Open-Meteo has them from 2021 on)
        if int(y1) >= 2021:
            f0 = max(int(y0), 2021)
            url = (f"https://historical-forecast-api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
                   f"&start_date={f0}-01-01&end_date=2026-12-10&hourly=precipitation,temperature_2m,wind_speed_10m&timezone=UTC")
            try:
                frames["fc"] = _get(url, os.path.join(RAW_W, f"fcst_{lat}_{lon}_{f0}_2026.json"), gap=8.0)
            except Exception as exc:  # noqa: BLE001
                print("forecast failed", xy, exc)
        hourly = {}
        for k, p in frames.items():
            j = json.load(open(p))
            h = pd.DataFrame(j["hourly"])
            h["time"] = pd.to_datetime(h["time"], utc=True)
            hourly[k] = h.set_index("time")
        for _, r in gg.iterrows():
            st = pd.Timestamp(r.start_utc).floor("h")
            rec = dict(comp=r.comp, date=r.date, home=r.home, away=r.away, venue=r.venue, start_utc=r.start_utc,
                       roofed=int(r.venue in ROOFED))
            for k, h in hourly.items():
                w = h.loc[st: st + timedelta(hours=2)]
                pre = h.loc[st - timedelta(hours=6): st - timedelta(hours=1)]
                if len(w) == 0 or w.precipitation.isna().all():
                    continue
                rec[f"{k}_rain"] = float(w.precipitation.sum())
                rec[f"{k}_rain_pre"] = float(pre.precipitation.sum())
                rec[f"{k}_wind"] = float(w.wind_speed_10m.mean())
                rec[f"{k}_temp"] = float(w.temperature_2m.mean())
            out.append(rec)
        print(xy, len(gg), flush=True)
    d = pd.DataFrame(out)
    d.to_csv(os.path.join(TAB, "weather_games.csv"), index=False)
    print("weather rows", len(d))
    return d


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what in ("players", "all"):
        players()
    if what in ("weather", "all"):
        weather()
