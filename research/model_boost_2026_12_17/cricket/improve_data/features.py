"""Cricket improvement-round features (DATA agent, 18 December 2026; research only).

Pure functions and table loaders: no network, no fitting on import. The MODEL agent imports this module.

    import sys; sys.path.insert(0, ".../cricket/improve_data")
    import features as F
    X = F.attach(table)                     # left-join every feature onto a table with (match_id, inns)
    X = F.attach(table, groups=["toss_pre", "venue"])
    q = F.p_bats_first(0.30, 0.45)          # pre-toss P(side A bats first) from both sides' choose-to-bat rates
    p = F.mix_pre_toss(p_first, p_chase, q) # pre-toss contract probability with the toss prior instead of 0.5

Tables (private, built by build_features.py / weather.py / afghanistan.py in this folder):
    ~/sports_private_data/model_boost_2026_12_17/cricket/improve_data/features_improve.parquet
        one row per (match_id, inns), the same rows as ../innings.parquet / features.parquet
    ~/sports_private_data/model_boost_2026_12_17/cricket/improve_data/afghanistan_innings.parquet
        Afghanistan men's T20I/ODI innings (Wikipedia scorecards; Cricsheet withholds them): load_afghanistan()
    ~/sports_private_data/model_boost_2026_12_17/cricket/improve_data/wiki_daynight.parquet
        start time / day-night flag for Cricsheet internationals found on those pages: load_daynight()

Every feature is strictly lagged: a game on day D uses only matches dated before D, except the columns whose TIMING is
"at_toss" (known at the toss: the toss itself and the announced XI) and "weather" (observed weather at the ground on the
day; at bet time a forecast stands in for it). Columns and their timing are listed in COLUMNS; the interface (names of
functions, groups and columns) is kept stable for the MODEL agent; new columns may be added, none removed.

Committed parameter tables for prediction time (params/, as of the last Cricsheet date):
    params/toss_tendencies.json   per team key: decayed toss wins and choose-to-bat counts; per competition and venue
    params/venues_meta.json       per venue key: name, city, country, lat, lon, weather station, lagged scoring history
"""
from __future__ import annotations

import json
import math
import os
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PRIV = Path(os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/cricket/improve_data"))
FEATURE_FILE = PRIV / "features_improve.parquet"
AFG_FILE = PRIV / "afghanistan_innings.parquet"
PARAMS = HERE / "params"

# column -> (group, timing, description). timing: "pre_toss" (known when fixtures are known), "at_toss" (toss / XI),
# "weather" (observed on the day; a forecast at bet time), "label" (outcome, never a feature).
COLUMNS = {
    # --- toss and batting order -------------------------------------------------------------------------------------
    "tos_p_bat_first": ("toss_pre", "pre_toss", "P(this innings' batting side bats first), from both sides' lagged "
                        "choose-to-bat rates and the competition/venue context; inns 2 rows give the chaser's P"),
    "tos_bat_choose_bat": ("toss_pre", "pre_toss", "batting side: shrunk lagged P(choose to bat | wins toss)"),
    "tos_bowl_choose_bat": ("toss_pre", "pre_toss", "bowling side: shrunk lagged P(choose to bat | wins toss)"),
    "tos_ctx_choose_bat": ("toss_pre", "pre_toss", "competition x venue context P(choose to bat | wins toss)"),
    "tos_bat_n": ("toss_pre", "pre_toss", "batting side: decayed number of toss wins seen"),
    "tos_bowl_n": ("toss_pre", "pre_toss", "bowling side: decayed number of toss wins seen"),
    "tos_ven_bat1_win": ("toss_pre", "pre_toss", "shrunk lagged share of decided matches at the venue won batting first"),
    "toss_won_bat": ("toss_known", "at_toss", "1 if this innings' batting side won the toss"),
    "toss_chose_bat": ("toss_known", "at_toss", "1 if the toss winner chose to bat"),
    "bats_first": ("toss_known", "at_toss", "1 for inns 1 rows (the batting order itself)"),
    # --- venue / pitch history -------------------------------------------------------------------------------------
    "vh_n": ("venue", "pre_toss", "decayed number of first innings at the venue (all limited-overs formats)"),
    "vh_tot_rel": ("venue", "pre_toss", "shrunk mean first-innings total / competition level - 1, at the venue"),
    "vh_tot_rel_recent": ("venue", "pre_toss", "same, last 365 days only (pitch relaid / re-laid squares)"),
    "vh_p_rel": ("venue", "pre_toss", "shrunk mean early-overs runs / level - 1 (T20 over 6, Hundred 25 b, ODI over 10)"),
    "vh_sd_rel": ("venue", "pre_toss", "shrunk sd of the relative first-innings total at the venue"),
    "vh_wk_rel": ("venue", "pre_toss", "shrunk mean wickets lost in first innings minus the competition's"),
    "vh_chase_rel": ("venue", "pre_toss", "shrunk mean (second-innings run rate / first-innings run rate) - 1"),
    "vh_days_since": ("venue", "pre_toss", "days since the venue's previous limited-overs match (capped 400)"),
    "vh_n_last10d": ("venue", "pre_toss", "matches at the venue in the previous 10 days (pitch wear)"),
    "vh_lat": ("venue", "pre_toss", "venue latitude (Wikipedia coordinates; city fallback)"),
    "vh_lon": ("venue", "pre_toss", "venue longitude"),
    "vh_home_bat": ("venue", "pre_toss", "1 if the venue's country is the batting side's country (internationals)"),
    "vh_home_bowl": ("venue", "pre_toss", "1 if the venue's country is the bowling side's country (internationals)"),
    # --- playing XI with roles (Cricsheet XI; roles from lagged history) ----------------------------------------------
    "xr_bat_n_bowlers": ("xi_roles", "at_toss", "batting XI: players who bowl >= 2 overs a match (lagged usage)"),
    "xr_bat_depth": ("xi_roles", "at_toss", "batting XI: shrunk lagged runs per ball of the batters at 7-11 / level"),
    "xr_bat_top_sr": ("xi_roles", "at_toss", "batting XI: shrunk lagged strike rate of the usual top 3 / level"),
    "xr_bat_new": ("xi_roles", "at_toss", "batting XI: players with fewer than 3 earlier matches in the format"),
    "xr_bat_exp": ("xi_roles", "at_toss", "batting XI: log(1 + median earlier matches in the format)"),
    "xr_bat_changes": ("xi_roles", "at_toss", "batting XI: players not on the side's last team sheet"),
    "xr_bowl_n_bowlers": ("xi_roles", "at_toss", "bowling XI: players who bowl >= 2 overs a match"),
    "xr_bowl_top5_econ": ("xi_roles", "at_toss", "bowling XI: shrunk lagged economy of the 5 most-used bowlers / level"),
    "xr_bowl_pp_econ": ("xi_roles", "at_toss", "bowling XI: shrunk lagged early-overs economy of the usual new-ball pair"),
    "xr_bowl_new": ("xi_roles", "at_toss", "bowling XI: players with fewer than 3 earlier matches in the format"),
    "xr_bowl_changes": ("xi_roles", "at_toss", "bowling XI: players not on the side's last team sheet"),
    # --- the same roles on each side's LAST team sheet (known before the toss) ---------------------------------------
    "xl_bat_n_bowlers": ("xi_roles_last", "pre_toss", "batting side's last team sheet: bowling options"),
    "xl_bat_depth": ("xi_roles_last", "pre_toss", "batting side's last team sheet: batting depth (7-11) / level"),
    "xl_bat_top_sr": ("xi_roles_last", "pre_toss", "batting side's last team sheet: top-3 strike rate / level"),
    "xl_bowl_n_bowlers": ("xi_roles_last", "pre_toss", "bowling side's last team sheet: bowling options"),
    "xl_bowl_top5_econ": ("xi_roles_last", "pre_toss", "bowling side's last team sheet: top-5 economy / level"),
    "xl_bowl_pp_econ": ("xi_roles_last", "pre_toss", "bowling side's last team sheet: new-ball pair economy / level"),
    # --- weather (Meteostat bulk hourly station data; NOAA ISD via NCEI for 2025 gaps; observed) -----------------------
    "wx_temp_aft": ("weather", "weather", "temperature C, mean 13:00-17:00 local"),
    "wx_temp_eve": ("weather", "weather", "temperature C, mean 19:00-23:00 local"),
    "wx_rh_eve": ("weather", "weather", "relative humidity %, mean 19:00-23:00 local"),
    "wx_dewspread_eve": ("weather", "weather", "temperature minus dew point C, mean 19:00-23:00 local (dew when small)"),
    "wx_dew_eve": ("weather", "weather", "1 if the 19:00-23:00 dew-point spread is <= 3 C"),
    "wx_rh_aft": ("weather", "weather", "relative humidity %, mean 13:00-17:00 local"),
    "wx_wind": ("weather", "weather", "wind km/h, mean 13:00-23:00 local"),
    "wx_prcp": ("weather", "weather", "precipitation mm, 10:00-23:00 local"),
    "wx_station_km": ("weather", "weather", "distance from the venue to the weather station, km"),
}
GROUPS = {}
for _c, (_g, _t, _d) in COLUMNS.items():
    GROUPS.setdefault(_g, []).append(_c)
TIMING = {c: t for c, (g, t, d) in COLUMNS.items()}


# --------------------------------------------------------------------------------------------------------------------
# Loaders
# --------------------------------------------------------------------------------------------------------------------
def available() -> bool:
    return FEATURE_FILE.exists()


def load(cols=None, groups=None):
    """Feature table keyed by (match_id, inns). Missing file -> empty frame with the key and requested columns."""
    import pandas as pd
    want = list(cols or [])
    for g in groups or []:
        want += GROUPS[g]
    if not want:
        want = list(COLUMNS)
    if not FEATURE_FILE.exists():
        return pd.DataFrame(columns=["match_id", "inns", *want])
    import pyarrow.parquet as pq
    have = set(pq.read_schema(FEATURE_FILE).names)
    use = [c for c in want if c in have]
    df = pd.read_parquet(FEATURE_FILE, columns=["match_id", "inns", *use])
    for c in want:
        if c not in df:
            df[c] = np.nan
    return df


def attach(table, cols=None, groups=None):
    """Left-join features onto any table carrying match_id and inns (row order kept)."""
    f = load(cols, groups)
    f = f.astype({"match_id": table["match_id"].dtype, "inns": table["inns"].dtype}, errors="ignore")
    drop = [c for c in f.columns if c in table.columns and c not in ("match_id", "inns")]
    out = table.drop(columns=drop).merge(f, on=["match_id", "inns"], how="left", validate="many_to_one")
    assert len(out) == len(table)
    return out


def load_afghanistan():
    """Afghanistan men's innings from Wikipedia scorecards (date, comp, venue, bat, bowl, inns, total, wkts, overs...)."""
    import pandas as pd
    return pd.read_parquet(AFG_FILE) if AFG_FILE.exists() else pd.DataFrame()


def load_daynight():
    """Start time / day-night flag for the Cricsheet men's internationals found on cached Wikipedia scorecards
    (match_id, date, time, daynight); a small subset of matches (see results/wiki_crosscheck.csv)."""
    import pandas as pd
    f = PRIV / "wiki_daynight.parquet"
    return pd.read_parquet(f) if f.exists() else pd.DataFrame(columns=["match_id", "date", "time", "daynight"])


@lru_cache(maxsize=None)
def params(name: str) -> dict:
    """Committed parameter table: 'toss_tendencies' or 'venues_meta'."""
    f = PARAMS / f"{name}.json"
    return json.loads(f.read_text()) if f.exists() else {}


# --------------------------------------------------------------------------------------------------------------------
# Toss and batting order
# --------------------------------------------------------------------------------------------------------------------
def _logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def _expit(x):
    return 1 / (1 + np.exp(-np.asarray(x, float)))


def shrink_rate(k, n, prior, m):
    """Beta-binomial shrinkage: (k + m * prior) / (n + m)."""
    return (np.asarray(k, float) + m * np.asarray(prior, float)) / (np.asarray(n, float) + m)


def choose_bat_prob(ctx, team_k, team_n, m):
    """P(team chooses to bat | wins toss): the context rate shifted by the team's own shrunk log-odds deviation.

    ctx      context rate (competition x venue) at the time
    team_k   decayed count of the team's 'bat' decisions minus the context rate at each of those decisions summed
             (i.e. sum over the team's toss wins of [chose bat] - ctx_then)
    team_n   decayed number of the team's toss wins
    """
    ctx = np.asarray(ctx, float)
    dev = np.asarray(team_k, float) / (np.asarray(team_n, float) + m)
    return np.clip(ctx + dev, 0.01, 0.99)


def p_bats_first(a_choose_bat, b_choose_bat, p_a_wins_toss=0.5):
    """Pre-toss P(side A bats first) = P(A wins toss) P(A bats | wins) + P(B wins toss) (1 - P(B bats | wins))."""
    a, b = np.asarray(a_choose_bat, float), np.asarray(b_choose_bat, float)
    return p_a_wins_toss * a + (1 - p_a_wins_toss) * (1 - b)


def mix_pre_toss(p_first, p_chase, q):
    """Pre-toss probability for a contract on side A: q P(. | A bats first) + (1 - q) P(. | A chases)."""
    q = np.asarray(q, float)
    return q * np.asarray(p_first, float) + (1 - q) * np.asarray(p_chase, float)


def toss_prior_for(team: str, opp: str, fmt: str, gender: str, comp: str = "", venue: str = "", pr: dict | None = None):
    """Pre-toss P(team bats first) from the committed toss_tendencies.json (current state). 0.5 when unknown.

    team/opp names as in Cricsheet; fmt 'T20' | 'HUN' | 'ODI'; gender 'male' | 'female'."""
    pr = pr or params("toss_tendencies")
    if not pr:
        return 0.5
    alias = pr.get("aliases", {})
    fk = "T20" if fmt == "HUN" else fmt
    c = pr["comp"].get(comp)
    rate_c = c["rate"] if c else (pr["fg"].get(f"{fk}|{gender}") or {"rate": 0.4})["rate"]
    v = pr["venue"].get(f"{venue_key(venue)}|{fk}") if venue else None
    ctx = float(np.clip(rate_c + (v["s"] / (v["n"] + pr["m_v"]) if v else 0.0), 0.02, 0.98))

    def rate(t):
        s_ = pr["team"].get(f"{alias.get(t, t)}|{fk}|{gender}")
        if not s_:
            return ctx
        return float(choose_bat_prob(ctx, s_["k"], s_["n"], pr["m_t"]))

    return float(p_bats_first(rate(team), rate(opp)))


# --------------------------------------------------------------------------------------------------------------------
# Venue
# --------------------------------------------------------------------------------------------------------------------
def venue_key(v: str) -> str:
    """The base model's venue key (../model.py venue_key), repeated here so this module has no imports."""
    import re
    v = (v or "").split(",")[0].lower()
    v = re.sub(r"[^a-z0-9 ]", " ", v)
    v = re.sub(r"\b(the|cricket|ground|stadium|international|oval|park)\b", " ", v)
    return " ".join(v.split()) or "?"


def venue_meta(venue: str, pr: dict | None = None) -> dict:
    """Committed metadata for a ground (name, city, country, lat, lon, station, lagged history); {} if unknown."""
    pr = pr or params("venues_meta")
    return (pr.get("venues") or {}).get(venue_key(venue), {})


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp, dl = p2 - p1, np.radians(np.asarray(lon2, float) - np.asarray(lon1, float))
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * r * np.arcsin(np.sqrt(a))


# --------------------------------------------------------------------------------------------------------------------
# Weather
# --------------------------------------------------------------------------------------------------------------------
def dew_point_c(temp_c, rh):
    """Magnus formula dew point (C) from temperature (C) and relative humidity (%)."""
    a, b = 17.62, 243.12
    t = np.asarray(temp_c, float)
    g = np.log(np.clip(np.asarray(rh, float), 1, 100) / 100) + a * t / (b + t)
    return b * g / (a - g)


def rel_humidity(temp_c, dew_c):
    a, b = 17.62, 243.12
    t, d = np.asarray(temp_c, float), np.asarray(dew_c, float)
    return 100 * np.exp(a * d / (b + d) - a * t / (b + t))


def dew_flag(temp_c, dew_c, spread=3.0):
    """1 when the dew-point spread is at most `spread` C (heavy dew likely on the outfield at night)."""
    return (np.asarray(temp_c, float) - np.asarray(dew_c, float) <= spread).astype(float)


def parse_weather_line(text: str) -> dict:
    """Read a request's 'Weather:' line: '24C, wind 10 km/h, dew' -> {'temp': 24.0, 'wind': 10.0, 'dew': 1.0, ...}."""
    import re
    out = {}
    t = (text or "").lower()
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*(?:°\s*)?c\b", t)
    if m:
        out["temp"] = float(m[1])
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*(?:°\s*)?f\b", t)
    if m and "temp" not in out:
        out["temp"] = (float(m[1]) - 32) * 5 / 9
    m = re.search(r"wind\s*(\d+(?:\.\d+)?)\s*(km/h|kph|mph)?", t)
    if m:
        out["wind"] = float(m[1]) * (1.609 if m[2] == "mph" else 1.0)
    m = re.search(r"(\d+(?:\.\d+)?)\s*%\s*(?:rh|humidity)?", t)
    if m:
        out["rh"] = float(m[1])
    if re.search(r"\bno dew\b|dew\s*(?:no|none)\b", t):
        out["dew"] = 0.0
    elif "dew" in t:
        out["dew"] = 1.0
    m = re.search(r"(\d+(?:\.\d+)?)\s*mm", t)
    if m:
        out["prcp"] = float(m[1])
    return out
