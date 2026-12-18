"""Baseball pre-game features from the improvement-round DATA agent (18 Dec 2026). Stable interface for the MODEL agent.

No network. Two kinds of functions:

1. Portable pure helpers (run on the owner's machine from committed files; use them on a request's info lines):
   PARK_BEARING, wind_components(), statsapi_wind(), retro_wind(), parse_weather_info()

2. Training-table loaders (read the private parquet tables built by build_improve.py; return an EMPTY frame with the
   documented columns when a table is not built yet, so importing code never breaks):
   load_probables()        MLB: pre-game probable starters with their timestamp, instead of actual starters
   load_pregame_weather()  MLB: day-before forecast temperature + park-relative wind, and the game-day pre-game reading
   load_opening_times()    MLB: when the opening line was posted -- no free source exists; always EMPTY (kept so the
                           interface is stable for a future recorded table)
   load_extra_games()      KBO 2021-2022 and CPBL 2020-2025 results (games.parquet schema)
   load_asia_starters()    NPB starting pitchers (games.parquet gid, home_sp, away_sp); KBO/CPBL: none found
   load_asia_starter_lines() NPB starters' lines (outs, BF, ER, H, BB, K, HR, HBP) for a line-based starter rating
   apply_probables(G)      games.parquet frame -> same frame with home_sp/away_sp replaced by the pre-game probable
                           (where known), plus *_sp_changed flags

Timing of every field (what is knowable when) is in COLUMN_TIMING below and in ../improve_data/REPORT_DATA.md.
Conventions match edge/edge.py: wind_out / wind_in in mph along the home-plate -> centre-field axis (to/from LF or RF
counts 0.7), temperature in F, domes / closed roofs read as 72F and no wind.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

PRIVATE = Path.home() / "sports_private_data/model_boost_2026_12_17/baseball/improve_data"

# ------------------------------------------------------------------------------------------------ portable helpers
# Compass bearing (degrees, 0 = north, clockwise) from home plate towards centre field, per Retrosheet site code.
# Fitted from data (build_improve.py bearings): the bearing that best lines up Open-Meteo hourly wind at the park with
# Retrosheet's park-relative wind direction at first pitch (2016-2025). Filled in by build_improve.py; None = unknown.
PARK_BEARING: dict[str, float] = {"ANA01": 64.5, "ARL02": 128.8, "ATL03": 195.7, "BAL12": 32.9, "BOS07": 50.1, "BUF05": 93.2, "CHI11": 35.4, "CHI12": 135.4, "CIN09": 125.6, "CLE08": 357.0, "DEN02": 359.2, "DET05": 139.7, "HOU03": 1.8, "KAN06": 69.8, "LOS03": 8.0, "MIA02": 126.8, "MIL06": 133.2, "MIN04": 89.1, "NYC20": 46.1, "NYC21": 90.1, "OAK01": 12.5, "PHI13": 12.7, "PHO01": 13.9, "PIT08": 111.2, "SAC01": 45.8, "SAN02": 17.5, "SFO03": 63.4, "STL10": 58.3, "TAM02": 49.3, "TOR02": 0.4, "WAS11": 24.0}

RETRO_DIR = {"tocf": 1.0, "tolf": 0.7, "torf": 0.7, "fromcf": -1.0, "fromlf": -0.7, "fromrf": -0.7,
             "ltor": 0.0, "rtol": 0.0}
_STATSAPI_DIR = {"out to cf": "tocf", "out to lf": "tolf", "out to rf": "torf", "in from cf": "fromcf",
                 "in from lf": "fromlf", "in from rf": "fromrf", "l to r": "ltor", "r to l": "rtol"}


def wind_components(speed_mph: float, dir_from_deg: float, bearing_deg: float) -> tuple[float, float, float]:
    """Meteorological wind (speed, direction it blows FROM) -> (out, in, cross) mph relative to the park axis.
    out = component blowing from home plate towards centre field (>= 0), in = towards home plate (>= 0)."""
    if speed_mph is None or dir_from_deg is None or bearing_deg is None:
        return (float("nan"),) * 3
    if any(isinstance(v, float) and math.isnan(v) for v in (speed_mph, dir_from_deg, bearing_deg)):
        return (float("nan"),) * 3
    toward = (dir_from_deg + 180.0) % 360.0
    a = math.radians(toward - bearing_deg)
    along = speed_mph * math.cos(a)
    return max(along, 0.0), max(-along, 0.0), abs(speed_mph * math.sin(a))


def retro_wind(code: str | None, speed_mph: float | None) -> tuple[float, float, float]:
    """Retrosheet-style park-relative direction code -> (out, in, cross), exactly as edge/edge.py."""
    if code is None or speed_mph is None or (isinstance(speed_mph, float) and math.isnan(speed_mph)):
        return 0.0, 0.0, 0.0
    c = RETRO_DIR.get(code)
    if c is None:
        return 0.0, 0.0, 0.0
    s = max(float(speed_mph), 0.0)
    return max(c, 0.0) * s, max(-c, 0.0) * s, (s if code in ("ltor", "rtol") else 0.0)


def statsapi_wind(text: str | None) -> tuple[float | None, str | None]:
    """MLB statsapi weather.wind text, e.g. '19 mph, Out To CF' -> (19.0, 'tocf'). Calm/None -> (0.0, None)."""
    if not text:
        return None, None
    m = re.match(r"\s*(\d+(?:\.\d+)?)\s*mph\s*,?\s*(.*)$", str(text), re.I)
    if not m:
        return None, None
    spd = float(m.group(1))
    d = _STATSAPI_DIR.get(m.group(2).strip().lower())
    return spd, d


def parse_weather_info(text: str | None) -> dict:
    """A request's `Weather:` line -> {temp_f, wind_mph, wind_out_mph, wind_in_mph, roof_closed}.
    Accepts '12C, wind 15 km/h out to centre', '75F, wind 10 mph in from left', 'left to right', 'roof closed'."""
    out = {"temp_f": None, "wind_mph": None, "wind_out_mph": None, "wind_in_mph": None, "roof_closed": None}
    if not text:
        return out
    t = str(text).lower()
    if re.search(r"roof closed|dome|indoors?", t):
        out.update(roof_closed=True, temp_f=72.0, wind_mph=0.0, wind_out_mph=0.0, wind_in_mph=0.0)
        return out
    if "roof open" in t:
        out["roof_closed"] = False
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*°?\s*([cf])\b", t)
    if m:
        v = float(m.group(1))
        out["temp_f"] = v * 9 / 5 + 32 if m.group(2) == "c" else v
    m = re.search(r"(\d+(?:\.\d+)?)\s*(km/?h|kph|mph|m/s)", t)
    spd = None
    if m:
        v = float(m.group(1))
        spd = v / 1.609 if m.group(2).startswith("k") else (v * 2.237 if m.group(2) == "m/s" else v)
    elif re.search(r"\bcalm\b|no wind", t):
        spd = 0.0
    out["wind_mph"] = spd
    if spd is not None:
        code = None
        if re.search(r"out\b.*(centre|center|cf)", t):
            code = "tocf"
        elif re.search(r"out\b.*(left|lf)", t):
            code = "tolf"
        elif re.search(r"out\b.*(right|rf)", t):
            code = "torf"
        elif re.search(r"in\b.*(centre|center|cf)", t):
            code = "fromcf"
        elif re.search(r"in\b.*(left|lf)", t):
            code = "fromlf"
        elif re.search(r"in\b.*(right|rf)", t):
            code = "fromrf"
        elif re.search(r"left to right|l to r|right to left|r to l|cross", t):
            code = "ltor"
        o, i, _ = retro_wind(code, spd) if code else (None, None, None)
        out["wind_out_mph"], out["wind_in_mph"] = o, i
    return out


# ------------------------------------------------------------------------------------------------ table loaders
COLUMN_TIMING = {
    "home_pre_sp/away_pre_sp": "probable starter as stored by MLB statsapi in the game's FIRST feed state (timestamp "
                               "pre_sp_ts_utc, game day, median ~3 h before first pitch); else the statsapi schedule "
                               "probable (no timestamp, may be back-filled); else the actual starter (flagged)",
    "temp_fc_d1": "Open-Meteo previous-day (day-before run) 2 m temperature at the park and local first-pitch hour",
    "wind_out_fc_d1/wind_in_fc_d1/wind_cross_fc_d1": "Open-Meteo previous-day 10 m wind, projected on PARK_BEARING",
    "temp_gd/wind_out_gd/wind_in_gd": "statsapi first feed state weather (game day, same timestamp as the probables)",
    "open_posted_utc/open_lead_h": "NO free source (ESPN core odds movement history is empty for MLB; the SBR archive "
                                    "and the mirror carry no times): always empty; record forward with record_pregame.py "
                                    "and the request's Opening: ... (posted <time>)",
}

PROB_COLS = ["gid", "home_pre_sp", "away_pre_sp", "pre_sp_source", "pre_sp_ts_utc", "pre_sp_lead_h",
             "home_sp_changed", "away_sp_changed"]
WX_COLS = ["gid", "temp_fc_d1", "wind_mph_fc_d1", "wind_out_fc_d1", "wind_in_fc_d1", "wind_cross_fc_d1", "fc_model",
           "temp_gd", "wind_mph_gd", "wind_out_gd", "wind_in_gd", "wind_cross_gd", "roof_closed_gd", "gd_ts_utc",
           "gd_lead_h"]
OPEN_COLS = ["gid", "open_posted_utc", "open_lead_h", "close_last_utc", "open_source"]
GAME_COLS = ["comp", "season", "date", "home", "away", "hs", "as_", "reg_h", "reg_a", "sched_inn", "innings",
             "h_bat", "a_bat", "home_sp", "away_sp", "park", "stage", "source", "gid", "neutral"]
ASIA_SP_COLS = ["gid", "comp", "home_sp", "away_sp", "sp_basis"]
LINE_COLS = ["gid", "side", "sp", "outs", "bf", "r", "er", "h", "bb", "k", "hr", "hbp"]


def _load(name: str, cols: list[str]):
    import pandas as pd
    p = PRIVATE / name
    if not p.exists():
        return pd.DataFrame(columns=cols)
    d = pd.read_parquet(p)
    for c in cols:
        if c not in d:
            d[c] = None
    return d[cols + [c for c in d.columns if c not in cols]]


def load_probables():
    return _load("probables_clean.parquet", PROB_COLS)


def load_pregame_weather():
    return _load("weather_pregame.parquet", WX_COLS)


def load_opening_times():
    return _load("opening_times.parquet", OPEN_COLS)


def load_extra_games():
    return _load("extra_games.parquet", GAME_COLS)


def load_asia_starters():
    return _load("asia_starters.parquet", ASIA_SP_COLS)


def load_asia_starter_lines():
    """NPB starters' pitching lines in starters.parquet's schema (r is missing before 2026: the /bis/ pages give
    earned runs only; hr counted from the page's home-run list). Keys 'npb:<club>:<name as printed>'."""
    return _load("asia_starter_lines.parquet", LINE_COLS)


def apply_probables(G, require_timestamp: bool = False):
    """Replace home_sp/away_sp in a games.parquet-style frame with the pre-game probable where one is known.
    require_timestamp=True uses only feed-timestamped probables (pre_sp_source == 'feed0')."""
    P = load_probables()
    if require_timestamp:
        P = P[P.pre_sp_source.eq("feed0")]
    P = P[["gid", "home_pre_sp", "away_pre_sp", "pre_sp_source", "home_sp_changed", "away_sp_changed"]]
    out = G.merge(P, on="gid", how="left")
    has = out.home_pre_sp.notna() & out.away_pre_sp.notna()
    out.loc[has, "home_sp"] = out.loc[has, "home_pre_sp"]
    out.loc[has, "away_sp"] = out.loc[has, "away_pre_sp"]
    out["home_sp_changed"] = out.home_sp_changed.fillna(False).astype(bool)
    out["away_sp_changed"] = out.away_sp_changed.fillna(False).astype(bool)
    return out.drop(columns=["home_pre_sp", "away_pre_sp"])
