"""Pre-game information features for Australian rules (AFL, AFLW) - improve_data, 18 December 2026 (research only).

Pure functions, no network. The MODEL agent imports this module. Interface (kept stable):

    FEATURES                         dict name -> plain-English description (all are pre-game, leakage-free)
    load_feature_table(path=None)    DataFrame, one row per game (comp, date, home, away) with the columns in FEATURES;
                                     reads the private table built by build_features.py (NaN = not available)
    game_features(game, as_of=None, state=None) -> dict
                                     the same columns for one request (owner format dict from ml.one_chat_ops.parse_message);
                                     reads game["info"] (Weather, Venue, Out/Lineups, Umpire) plus the committed state
                                     (params/feature_state.json: venue and umpire effects as of 15 Dec 2026)
    parse_weather(text) -> dict      'Weather: 14C, wind 25 km/h, rain 4 mm' -> {temp, wind, rain}
    parse_out(text) -> dict          'Out: Collingwood: Nick Daicos; Carlton: none' -> {team: [players]}
    shrunk_effects(keys, values, k)  helper: shrunk mean per key from earlier rows only (used by the builder)

Column conventions: *_diff = home minus away; *_rel = relative to the competition's league-mean total (0.05 = +5%).
"""
from __future__ import annotations

import json
import math
import os
import re
from collections import defaultdict

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/australian_rules/improve_data")
TABLE = os.path.join(PRIV, "tables", "feature_table.csv")
STATE = os.path.join(HERE, "params", "feature_state.json")

FEATURES = {
    # venue (AFL and AFLW; built from results only, earlier games)
    "venue_total_rel": "shrunk mean relative total residual at the ground (earlier games, both comps pooled on the relative "
                       "scale; k=25 games prior), e.g. +0.04 = grounds where games score 4% above the league mean",
    "venue_total_rel_comp": "as venue_total_rel but from the same competition only (k=40); use this for AFLW",
    "venue_n_prior": "number of earlier games (both comps) at the ground in the table",
    "venue_home_n3y_h": "home team's games at this ground in the previous 3 years (same comp)",
    "venue_home_n3y_a": "away team's games at this ground in the previous 3 years (same comp)",
    "venue_is_home_usual": "1 if the ground is the home team's most used ground over its previous 20 home games (same comp)",
    "venue_margin_rel": "shrunk mean relative home-margin residual at the ground (earlier games, same comp, k=40)",
    # umpires (AFL; field umpires as played, appointed and published on Thursday)
    "ump_total_rel": "mean over the field umpires of each umpire's shrunk relative total residual (earlier games, k=60)",
    "ump_n_known": "number of field umpires with at least 20 earlier games",
    # named selections (TEAMS articles with publication time; AFL 2020+, AFLW where published)
    "sel_pub_hours_before": "hours between publication of the TEAMS article and the bounce",
    "sel_n_in_h": "home team named ins vs its previous game", "sel_n_in_a": "away team named ins",
    "sel_n_out_inj_h": "home team outs for injury/illness", "sel_n_out_inj_a": "away team outs for injury/illness",
    "sel_n_out_omit_h": "home team outs omitted (form)", "sel_n_out_omit_a": "away team outs omitted",
    "sel_val_net_h": "home: sum of player values of ins minus outs (AFL only; values = shrunk decayed fantasy-style rate "
                     "from earlier games; unknown in = 50)",
    "sel_val_net_a": "away: same",
    "sel_val_net_diff": "sel_val_net_h - sel_val_net_a",
    "sel_n_changes_diff": "(ins+outs)/2 home minus away",
    "sel_late_changes": "players changed in 'final teams'/late-change articles (about 60-90 min before the bounce), both teams",
    "sel_n_new_h": "home: players listed as 'New' (debut or first game for the club) in the TEAMS article",
    "sel_n_new_a": "away: same",
    "sel_n_named_h": "home: players named in the article's full line-up (B/HB/C/HF/F/Foll/I-C; mostly AFLW 2021-2022), else NaN",
    "sel_n_named_a": "away: same",
    # weather (forecast from the request; history: observed ERA5 in the best model's table)
    "wx_rain": "rain mm over the game window (0 at a roofed ground)",
    "wx_wind": "mean wind km/h over the game window (0 at a roofed ground)",
    "wx_source": "'obs' (ERA5 archive, an upper bound), 'request' (Weather line) or '' (none)",
    # weather FORECASTS (Open-Meteo previous-runs API, 2024 on; true pre-game model runs, not the archive)
    "wxfc1_rain": "forecast rain mm over the 3 hours from the bounce, model run about 1 day earlier (0 under a roof); "
                  "for a request: the Weather line's rain",
    "wxfc1_wind": "forecast mean wind km/h, run about 1 day earlier (0 under a roof); request: the Weather line's wind",
    "wxfc0_rain": "same from Open-Meteo's 'day 0' series (the latest run for that hour: a run that may be published after "
                  "the bounce, so near-observed; diagnostic only, not a strict pre-game value)",
    "wxfc0_wind": "same, wind (diagnostic only)",
    "wxfc2_rain": "rain from the run about 2 days earlier",
}

ROOFED = {"Docklands", "Marvel Stadium"}


# ----------------------------------------------------------------------------------------------- parsing
def parse_weather(text: str | None) -> dict:
    """'14C, wind 25 km/h, rain 4 mm' -> {'temp': 14.0, 'wind': 25.0, 'rain': 4.0}; missing parts absent."""
    out: dict = {}
    if not text:
        return out
    t = str(text).lower()
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*°?\s*c\b", t)
    if m:
        out["temp"] = float(m.group(1))
    m = re.search(r"wind[^0-9]{0,12}(\d+(?:\.\d+)?)\s*(km/?h|kph|kmh|m/s|mph)?", t)
    if m:
        v = float(m.group(1))
        unit = m.group(2) or "km/h"
        out["wind"] = v * 3.6 if unit == "m/s" else v * 1.609 if unit == "mph" else v
    m = re.search(r"(\d+(?:\.\d+)?)\s*mm", t)
    if m:
        out["rain"] = float(m.group(1))
    elif re.search(r"\b(dry|fine|clear|sunny|no rain)\b", t):
        out["rain"] = 0.0
    elif re.search(r"\b(heavy rain|downpour|storm)\b", t):
        out["rain"] = 5.0
    elif re.search(r"\b(rain|showers|wet|drizzle)\b", t):
        out["rain"] = 1.0
    return out


def parse_out(text: str | None) -> dict:
    """'Collingwood: Nick Daicos, Darcy Moore; Carlton: none' -> {'Collingwood': ['Nick Daicos', 'Darcy Moore'], 'Carlton': []}."""
    out: dict = {}
    if not text:
        return out
    for part in str(text).split(";"):
        if ":" not in part:
            continue
        team, players = part.split(":", 1)
        ps = [p.strip() for p in players.split(",") if p.strip()]
        out[team.strip()] = [] if len(ps) == 1 and ps[0].lower() in ("none", "nil", "-", "no changes") else ps
    return out


def _info(game: dict, *keys: str) -> str | None:
    info = game.get("info") or {}
    for k in keys:
        v = info.get(k.lower())
        if v:
            return "; ".join(v) if isinstance(v, (list, tuple)) else str(v)
    return None


# ----------------------------------------------------------------------------------------------- builders (pure)
def shrunk_effects(keys, values, days, k: float, prior: float = 0.0, lag_days: int = 1) -> np.ndarray:
    """For row i: shrunk mean of values over earlier rows (day < day_i - lag_days + 1) with the same key.

    keys: sequence of hashables (or lists of hashables: the row's effect is the mean over its keys)
    values: sequence of floats (NaN rows contribute nothing); days: ordinal day per row (sorted ascending not required).
    Returns array of effects (the key's shrunk mean, averaged over the row's keys)."""
    order = np.argsort(np.asarray(days), kind="stable")
    s: dict = defaultdict(float)
    n: dict = defaultdict(float)
    out = np.full(len(order), np.nan)
    pending: list = []
    days = np.asarray(days)
    for i in order:
        while pending and pending[0][0] <= days[i] - lag_days:
            _, ks, v = pending.pop(0)
            for kk in ks:
                s[kk] += v
                n[kk] += 1
        ks = keys[i] if isinstance(keys[i], (list, tuple)) else [keys[i]]
        ks = [kk for kk in ks if kk is not None and kk == kk]
        if ks:
            out[i] = float(np.mean([(s[kk] + k * prior) / (n[kk] + k) for kk in ks]))
        v = values[i]
        if v == v and ks:
            pending.append((days[i], ks, float(v)))
    return out


def league_relative_total(d: pd.DataFrame, half_games: float = 150.0) -> np.ndarray:
    """Expected total per row = exponentially weighted mean of earlier totals in the same comp (no look-ahead)."""
    exp = np.full(len(d), np.nan)
    for comp, gi in d.groupby("comp").groups.items():
        idx = np.array(sorted(gi, key=lambda i: d.day.iat[i] if hasattr(d.day, "iat") else d.day[i]))
        tot = d.total.to_numpy(float)[idx]
        a = 1.0 / half_games
        m, seen = np.nan, 0
        days = d.day.to_numpy()[idx]
        buf = []
        for j, (t, dy) in enumerate(zip(tot, days)):
            while buf and buf[0][0] < dy:
                _, tv = buf.pop(0)
                m = tv if m != m else (1 - a) * m + a * tv
                seen += 1
            exp[idx[j]] = m
            buf.append((dy, t))
    return exp


# ----------------------------------------------------------------------------------------------- tables
def load_feature_table(path: str | None = None) -> pd.DataFrame:
    """The private per-game feature table (built by build_features.py). Key columns: comp, date, home, away."""
    p = path or TABLE
    if not os.path.exists(p):
        return pd.DataFrame(columns=["comp", "date", "home", "away", *FEATURES])
    return pd.read_csv(p)


def load_state(path: str | None = None) -> dict:
    p = path or STATE
    if os.path.exists(p):
        return json.load(open(p))
    return {}


def game_features(game: dict, as_of: str | None = None, state: dict | None = None) -> dict:
    """Features for one request. Uses only the committed state (effects as of its date) and game['info']."""
    st = state if state is not None else load_state()
    ctext = str(game.get("competition") or game.get("comp") or "").upper()
    comp = "AFLW" if ("AFLW" in ctext or "WOMEN" in ctext) else "AFL"
    home = game.get("home") or game.get("team1") or ""
    away = game.get("away") or game.get("team2") or ""
    out = {k: np.nan for k in FEATURES}
    out["wx_source"] = ""
    venue = _info(game, "venue")
    vname = None
    if venue:
        vname = re.sub(r"\(.*?\)", "", venue).strip()
    vmap = st.get("venue_alias", {})
    vkey = vmap.get(vname, vname) if vname else st.get("home_usual", {}).get(f"{comp}|{home}")
    ve = st.get("venue_total_rel", {})
    if vkey in ve:
        out["venue_total_rel"] = ve[vkey]["eff"]
        out["venue_n_prior"] = ve[vkey]["n"]
    elif vkey:
        out["venue_total_rel"] = 0.0
        out["venue_n_prior"] = 0
    vc = st.get("venue_total_rel_comp", {})
    if vkey and f"{comp}|{vkey}" in vc:
        out["venue_total_rel_comp"] = vc[f"{comp}|{vkey}"]["eff"]
    elif vkey:
        out["venue_total_rel_comp"] = 0.0
    if vkey:
        out["venue_is_home_usual"] = float(st.get("home_usual", {}).get(f"{comp}|{home}") == vkey)
    # weather from the request
    wx = parse_weather(_info(game, "weather"))
    roof_keys = set(ROOFED) | {vmap[r] for r in ROOFED if r in vmap}
    roofed = bool(vkey) and (vkey in roof_keys or vname in ROOFED)
    if wx or roofed:
        out["wx_rain"] = 0.0 if roofed else wx.get("rain", np.nan)
        out["wx_wind"] = 0.0 if roofed else wx.get("wind", np.nan)
        out["wx_source"] = "request" if wx else "roof"
        for lead in ("1", "0"):
            out[f"wxfc{lead}_rain"], out[f"wxfc{lead}_wind"] = out["wx_rain"], out["wx_wind"]
    # umpires
    ump = _info(game, "umpire", "referee", "umpires")
    if ump:
        ue = st.get("ump_total_rel", {})
        names = [u.strip() for u in re.split(r"[;,/|]", ump) if u.strip()]
        known = [ue[u] for u in names if u in ue and ue[u]["n"] >= 20]
        out["ump_n_known"] = len(known)
        if known:
            out["ump_total_rel"] = float(np.mean([u["eff"] for u in known]))
    # selections from Out lines (counts only: values need the player table, which is private)
    outs = parse_out(_info(game, "out", "injuries"))
    if outs:
        for side, team in (("h", home), ("a", away)):
            for t, ps in outs.items():
                if t.lower() == str(team).lower() or (t.lower() in str(team).lower()) or (str(team).lower() in t.lower()):
                    out[f"sel_n_out_inj_{side}"] = len(ps)
    return out


def _selftest():
    assert parse_weather("14C, wind 25 km/h, rain 4 mm") == {"temp": 14.0, "wind": 25.0, "rain": 4.0}
    assert parse_out("Collingwood: Nick Daicos; Carlton: none") == {"Collingwood": ["Nick Daicos"], "Carlton": []}
    e = shrunk_effects(["a", "a", "a"], [1.0, 1.0, 1.0], [1, 2, 3], k=1.0)
    assert np.isnan(e).sum() == 0 and e[0] == 0.0 and math.isclose(e[2], 2 / 3)
    return True


if __name__ == "__main__":
    print(_selftest())
