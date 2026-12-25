"""Feature module for the rugby league MODEL agent (improve_data, 18 December 2026). Pure functions, no network.

Import:
    sys.path.insert(0, ".../rugby_league/improve_data"); import features as FX
    W = FX.weather_table()          # one row per RLP match_id (NRL, NRLW, Origin, women's Origin, Super League, 2014-2026)
    L = FX.lineup_table()           # one row per match_id: final-17 team-list features (walk-forward, earlier games only)
    T = FX.teamlist_table()         # one row per match_id: NRL.com article list vs final 17 (possibly updated!)
    G = FX.game_features()          # the three joined on match_id (left join on the kick-off table)
    FX.AVAILABLE                    # column -> when the value is known relative to kick-off
    FX.info_weather("Weather: rain, 12C, wind 20 km/h")   # request line -> the same columns as weather_table (live use)
    FX.recent_final17(team_key, "2027-03-05"); FX.lineup_from_names(hist, names); FX.experience_from_names(names, date)

Keys: `match_id` is the rugbyleagueproject.org match id used by the results table
(~/sports_private_data/model_boost_2026_12_17/rugby_league/tables/GAMES.csv and model.load_table()).
Every table is private (built by the scripts in this folder from free public sources, receipts in the private folder);
missing files give empty frames with the documented columns, so imports never fail.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_league/improve_data"

WEATHER_COLS = ["match_id", "kickoff_utc", "kickoff_basis", "station", "station_km", "pre24_prcp", "pre3_prcp",
                "game_prcp", "ko_temp", "ko_wspd", "ko_rhum", "game_rain_code", "pre_wet", "game_wet"]
LINEUP_SIDE = ["out_reg", "out_spine", "new_spine", "exp17", "cont17", "n_hist"]
LINEUP_COLS = (["match_id", "pool"] + [f"{s}_{c}" for s in ("home", "away") for c in LINEUP_SIDE] +
               ["d_out", "d_spine", "d_new_spine", "d_exp", "d_cont"])
TEAMLIST_COLS = ["match_id", "tl_era", "tl_possibly_updated", "tl_published_utc", "tl_home_named17_not_final",
                 "tl_away_named17_not_final", "tl_home_final_not_named", "tl_away_final_not_named", "tl_any_change"]

AVAILABLE = {
    "pre24_prcp": "before kick-off (station rain in the 24 h before the UTC kick-off hour)",
    "pre3_prcp": "before kick-off (3 h before)",
    "pre_wet": "before kick-off (pre24_prcp >= 5 mm or pre3_prcp >= 1 mm)",
    "ko_temp": "at kick-off (observed; a same-day forecast is close)",
    "ko_wspd": "at kick-off (observed)",
    "ko_rhum": "at kick-off (observed)",
    "game_prcp": "DURING the game (observed 0-2 h after kick-off): use only as a stand-in for a forecast",
    "game_rain_code": "DURING the game (observed)",
    "game_wet": "DURING the game (observed): stand-in for a forecast of rain",
    "nrlcom_wet": "UNDOCUMENTED (NRL.com match centre field, may be set after kick-off)",
    "lineup_*": "about 1 hour before kick-off (final 17 who took the field; RLP match pages)",
    "tl_*": "UNKNOWN: NRL.com article state when fetched (18 Dec 2026); may be Tuesday, 24-hour or final list",
}

SPINE = {"FB", "FE", "HB", "HK"}


def _read(name: str, cols: list[str] | None = None) -> pd.DataFrame:
    p = PRIV / name
    if not p.exists():
        return pd.DataFrame(columns=cols or [])
    return pd.read_csv(p)


# ------------------------------------------------------------------ weather
def weather_table(pools: list[str] | None = None) -> pd.DataFrame:
    """Station weather (NOAA ISD, 2014-2025; WEATHER_COLS) plus, appended, nrlcom_wet: NRL.com match-centre rain or
    wet/heavy/soft ground (NRL 2021-2026, NRLW 2018-2026 where filled; timing undocumented, possibly after kick-off).
    2026 has no station rows (ISD had none in Dec 2026): use nrlcom_wet there or treat as missing."""
    W = _read("weather_games_private.csv", WEATHER_COLS)
    N = _read("nrlcom_weather_private.csv", ["match_id", "nrlcom_wet"])
    if len(N):
        W = W.merge(N[["match_id", "nrlcom_wet"]], on="match_id", how="outer")
    if pools is not None and len(W):
        K = _read("kickoffs_private.csv")
        W = W[W.match_id.isin(K[K.pool.isin(pools)].match_id)]
    for c in WEATHER_COLS + ["nrlcom_wet"]:
        if c not in W:
            W[c] = np.nan
    return W[WEATHER_COLS + ["nrlcom_wet"]].reset_index(drop=True)


_WET = re.compile(r"\b(rain|raining|rainy|shower|showers|storm|storms|thunder|drizzle|wet|heavy|soft|downpour)\b", re.I)
_DRY = re.compile(r"\b(fine|dry|clear|sunny|no rain)\b", re.I)


def info_weather(text: str | list | None) -> dict:
    """A request's Weather line -> {game_wet, pre_wet, ko_temp, ko_wspd} (NaN when not stated). 'rain'/'wet ground' etc.
    -> game_wet 1, 'fine'/'dry' -> 0 (a forecast at bet time; the history column it matches is game_wet). A wet/heavy
    ground or rain 'earlier/overnight' -> pre_wet 1 (the history column: rain in the 24 h before kick-off)."""
    if isinstance(text, (list, tuple)):
        text = " ".join(str(t) for t in text)
    out = dict(game_wet=np.nan, pre_wet=np.nan, ko_temp=np.nan, ko_wspd=np.nan)
    if not text:
        return out
    t = str(text)
    if _WET.search(t):
        out["game_wet"] = 1.0
    elif _DRY.search(t):
        out["game_wet"] = 0.0
    if re.search(r"\b(wet|heavy|soft|sodden|greasy)\b.{0,12}\b(ground|track|field|surface|pitch)\b|"
                 r"\b(ground|track|field|surface|pitch)\b.{0,12}\b(wet|heavy|soft|sodden|greasy)\b|"
                 r"\b(rain|showers?)\b.{0,20}\b(earlier|overnight|all day|this morning|before)\b", t, re.I):
        out["pre_wet"] = 1.0
    elif out["game_wet"] == 0.0:
        out["pre_wet"] = 0.0
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*(?:°\s*)?C\b", t)
    if m:
        out["ko_temp"] = float(m.group(1))
    m = re.search(r"wind\D{0,12}(\d+(?:\.\d+)?)\s*(km/?h|kph|kmh|mph|knots?|kn|kt)?", t, re.I)
    if m:
        v, u = float(m.group(1)), (m.group(2) or "km/h").lower()
        out["ko_wspd"] = v * (1.609 if u == "mph" else 1.852 if u.startswith("kn") or u == "kt" else 1.0)
    return out


# ------------------------------------------------------------------ final-17 team lists (RLP)
def lineup_table(pools: list[str] | None = None, window: int = 5, min_share: int = 3) -> pd.DataFrame:
    """Per game and side, using only the team's EARLIER games in the RLP final-17 table (any pool the team plays in):
    out_reg   regulars missing (>= min_share of the previous `window` games, not in today's 17; spine counts double)
    out_spine spine regulars missing (fullback, five-eighth, halfback, hooker by the position last played)
    new_spine today's starting spine players with no game in the previous `window`
    exp17     mean earlier games in the table of today's 17 (capped at 100)
    cont17    players of today's 17 who played the team's previous game (0-17)
    n_hist    earlier games of the team in the table (features need >= 3 to be meaningful)
    d_* = home minus away (d_exp divided by 50, d_cont divided by 17)."""
    L = _read("rlp_players_private.csv")
    if not len(L):
        return pd.DataFrame(columns=LINEUP_COLS)
    if pools is not None:
        L = L[L.pool.isin(pools)]
    L = L.sort_values(["date", "match_id"])
    team_hist: dict = {}
    player_n: dict = {}
    out = []
    for (mid, date), G in L.groupby(["match_id", "date"], sort=False):
        rec = dict(match_id=mid, pool=G.pool.iloc[0])
        for side, T in G.groupby("side"):
            team = T.team_key.iloc[0]
            allh = team_hist.get(team, [])
            hist = allh[-window:]
            today = set(T.player_id)
            cnt, lastpos = {}, {}
            for ids_pos in hist:
                for pid, pos in ids_pos:
                    cnt[pid] = cnt.get(pid, 0) + 1
                    lastpos[pid] = pos
            miss = [p for p, c in cnt.items() if c >= min_share and p not in today]
            rec[f"{side}_out_reg"] = sum(2 if lastpos[p] in SPINE else 1 for p in miss) if hist else np.nan
            rec[f"{side}_out_spine"] = sum(lastpos[p] in SPINE for p in miss) if hist else np.nan
            sp = T[T.pos.isin(SPINE) & (T.jersey.fillna(99) <= 13)].player_id
            rec[f"{side}_new_spine"] = sum(cnt.get(p, 0) == 0 for p in sp) if hist else np.nan
            rec[f"{side}_exp17"] = float(np.mean([min(player_n.get(p, 0), 100) for p in today]))
            rec[f"{side}_cont17"] = len(today & {p for p, _ in allh[-1]}) if allh else np.nan
            rec[f"{side}_n_hist"] = len(allh)
        for side, T in G.groupby("side"):
            team_hist.setdefault(T.team_key.iloc[0], []).append(list(zip(T.player_id, T.pos)))
            for p in set(T.player_id):
                player_n[p] = player_n.get(p, 0) + 1
        out.append(rec)
    F = pd.DataFrame(out)
    for s in ("home", "away"):
        for c in LINEUP_SIDE:
            if f"{s}_{c}" not in F:
                F[f"{s}_{c}"] = np.nan
    F["d_out"] = F.home_out_reg - F.away_out_reg
    F["d_spine"] = F.home_out_spine - F.away_out_spine
    F["d_new_spine"] = F.home_new_spine - F.away_new_spine
    F["d_exp"] = (F.home_exp17 - F.away_exp17) / 50.0
    F["d_cont"] = (F.home_cont17 - F.away_cont17) / 17.0
    return F[LINEUP_COLS].reset_index(drop=True)


def experience_from_names(names: list[str], before_date: str, cap: int = 100) -> float:
    """Mean earlier appearances (any pool in the RLP final-17 table, capped) of the named players before a date: the
    live counterpart of exp17 (names matched on letters only)."""
    L = _read("rlp_players_private.csv")
    if not len(L) or not names:
        return np.nan
    norm = lambda s: re.sub(r"[^a-z]", "", str(s).lower())  # noqa: E731
    c = L[L.date < before_date].player.map(norm).value_counts()
    return float(np.mean([min(int(c.get(norm(n), 0)), cap) for n in names]))


def lineup_from_names(team_hist_names: list[list[str]], today: list[str]) -> dict:
    """Live use: the same out_reg / cont17 idea from player NAMES (a request's Lineups line) and the team's recent
    final 17s as name lists (oldest first). Spine is not known from a name list, so out_spine/new_spine are NaN."""
    norm = lambda s: re.sub(r"[^a-z]", "", str(s).lower())  # noqa: E731
    td = {norm(x) for x in today}
    hist = [{norm(x) for x in h} for h in team_hist_names][-5:]
    cnt: dict = {}
    for h in hist:
        for p in h:
            cnt[p] = cnt.get(p, 0) + 1
    return dict(out_reg=float(sum(1 for p, c in cnt.items() if c >= 3 and p not in td)) if hist else np.nan,
                cont17=float(len(td & hist[-1])) if hist else np.nan, out_spine=np.nan, new_spine=np.nan)


def recent_final17(team_key: str, before_date: str, n: int = 5) -> list[list[str]]:
    """The team's last `n` final 17s (player names, oldest first) strictly before `before_date` (YYYY-MM-DD), from the
    RLP table; feed to lineup_from_names together with a request's Lineups line."""
    L = _read("rlp_players_private.csv")
    if not len(L):
        return []
    L = L[(L.team_key.astype(str) == str(team_key)) & (L.date < before_date)]
    out = []
    for _, G in L.sort_values(["date", "match_id"]).groupby(["date", "match_id"], sort=False):
        out.append([re.sub(r"\s+", " ", p).strip() for p in G.player])
    return out[-n:]


# ------------------------------------------------------------------ NRL.com articles vs final 17
def teamlist_table() -> pd.DataFrame:
    T = _read("tl_games_private.csv", TEAMLIST_COLS)
    for c in TEAMLIST_COLS:
        if c not in T:
            T[c] = np.nan
    return T[TEAMLIST_COLS].reset_index(drop=True)


# ------------------------------------------------------------------ all together
def game_features(pools: list[str] | None = None) -> pd.DataFrame:
    K = _read("kickoffs_private.csv", ["match_id", "pool", "season", "date", "venue_id"])
    if pools is not None and len(K):
        K = K[K.pool.isin(pools)]
    K = K[["match_id", "pool", "season", "date", "venue_id"]]
    W = weather_table().drop(columns=[], errors="ignore")
    L = lineup_table().drop(columns=["pool"])
    T = teamlist_table()
    return K.merge(W, on="match_id", how="left").merge(L, on="match_id", how="left").merge(T, on="match_id", how="left")
