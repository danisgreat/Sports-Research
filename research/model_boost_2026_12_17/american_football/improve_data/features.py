"""Pre-game information features for American football (DATA improvement round, 18 Dec 2026).

Pure functions, no network. Inputs are the private clean tables written by build.py
(~/sports_private_data/model_boost_2026_12_17/american_football/improve_data/tables/) and the games table
(../tables/games.csv, one row per game). IMPORTANT: the fold arrays in ../folds/*.npz and ../edge/market.csv `row`
are aligned with `model.load()` (games.csv SORTED by day, pool, home, index reset), so pass `model.load()` as `games`
when you need fold alignment. Every function returns a frame with the same index as the `games` it was given.

Quick use (from improve_model/):
    sys.path.insert(0, "../improve_data"); import features as F
    d = M.load(); X = F.build_all(d)          # or F.college_qb(d), F.nfl_injuries(d), F.openers(d), ...

Stable interface (the MODEL agent imports these):

    load_table(name, priv=PRIV) -> DataFrame | None        name in TABLES
    college_qb(games, starts=None) -> DataFrame             index = games.index, columns CQB_COLS (NaN off-scope)
    college_qb_live(team_id, qb_name, as_of, starts=None)   same columns for one side of a live request (suffix-free)
    college_absent(games, ab=None) -> DataFrame             index = games.index, columns CAB_COLS (ex-post proxy)
    nfl_injuries(games, inj=None) -> DataFrame              index = games.index, columns INJ_COLS
    openers(games, op=None) -> DataFrame                    index = games.index, columns OPEN_COLS (lines, private)
    weather_forecast(games, wx=None) -> DataFrame           index = games.index, columns WXF_COLS
    venue(games, ven=None) -> DataFrame                     index = games.index, columns VEN_COLS
    build_all(games) -> DataFrame                           all of the above side by side
    FEATURES: dict column -> (meaning, when it is knowable before kick-off)

Every feature for a game is computed only from rows dated strictly before that game, except the identity of the
game's own starting QB (known from the inactives / depth chart before kick-off; here taken from the game's play-by-play,
see the timing caveat in FEATURES) and the game's own injury report / forecast / opener, which are pre-game by
construction.
"""
from __future__ import annotations

import os
import re
import unicodedata

import numpy as np
import pandas as pd

PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/american_football/improve_data")
TABLES = {
    "cfb_qb_starts": "cfb_qb_starts.parquet",
    "cfb_absent": "cfb_absent.parquet",
    "nfl_injury_games": "nfl_injury_games.parquet",
    "openers": "openers.parquet",
    "nfl_nfelo_lines": "nfl_nfelo_lines.parquet",
    "weather_forecast": "weather_forecast.parquet",
    "venue": "venue.parquet",
    "cfl_playoffs": "cfl_playoffs.csv",
}
COLLEGE = ("NCAA FBS", "NCAA FCS", "NCAA D2/D3")

# ------------------------------------------------------------------------------------------------ feature dictionary
FEATURES: dict[str, tuple[str, str]] = {}


def _doc(cols, text, when):
    for c in cols:
        FEATURES[c] = (text, when)


CQB_BASE = ["cqb_known", "cqb_change", "cqb_new", "cqb_starts", "cqb_val", "cqb_delta", "cqb_season_start"]
CQB_COLS = [f"{c}_{s}" for s in ("h", "a") for c in CQB_BASE]
_doc([c for c in CQB_COLS if c.startswith("cqb_known")], "1 if the team's starting QB for this game is identified", "inactives")
_doc([c for c in CQB_COLS if c.startswith("cqb_change")],
     "1 if the starter differs from the team's starter in its previous game (any season)",
     "known when the starter is announced/inactives; history uses the first QB dropback in the game's play-by-play "
     "(rule matches the official NFL starter on 96.8% of 1,140 NFL 2023-24 team-games)")
_doc([c for c in CQB_COLS if c.startswith("cqb_new")], "1 if the starter had < 3 earlier starts in the data (from 2014)",
     "as cqb_change")
_doc([c for c in CQB_COLS if c.startswith("cqb_starts")], "earlier starts of this QB in the data, capped at 40", "as cqb_change")
_doc([c for c in CQB_COLS if c.startswith("cqb_val")],
     "starter's shrunk adjusted yards per dropback over all his earlier games, minus the league mean "
     "((yds + 20 TD - 45 INT) / dropbacks, prior 150 dropbacks at the mean)", "as cqb_change")
_doc([c for c in CQB_COLS if c.startswith("cqb_delta")],
     "cqb_val minus the mean cqb_val of the team's starters in its last 6 games", "as cqb_change")
_doc([c for c in CQB_COLS if c.startswith("cqb_season_start")], "1 if this is the team's first game of the season",
     "schedule")


def load_table(name, priv=PRIV):
    path = os.path.join(priv, "tables", TABLES[name])
    if not os.path.exists(path):
        return None
    return pd.read_parquet(path) if path.endswith(".parquet") else pd.read_csv(path)


def _espn_id(games):
    ref = games["source_ref"].astype(str)
    return pd.to_numeric(ref.where(ref.str.startswith("espn:")).str[5:], errors="coerce")


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", s)
    return re.sub(r"[^a-z0-9]", "", s)


# --------------------------------------------------------------------------------------------------- college QBs
K_PRIOR = 150.0


def qb_history(starts):
    """Per team-game (chronological) pre-game QB features for the team's actual starter. Returns starts with added
    columns change, new, nstarts, val, delta, season_start (all as of before the game)."""
    s = starts.dropna(subset=["side", "team_id"]).copy()
    s["dt"] = pd.to_datetime(s.start_date, utc=True, errors="coerce", format="ISO8601")
    s = s.dropna(subset=["dt"]).sort_values(["dt", "game_id"]).reset_index(drop=True)
    s["ay"] = s.starter_yds + 20 * s.starter_td - 45 * s.starter_int
    # league mean adjusted yards per dropback from strictly earlier dates (expanding, by date)
    by_day = s.groupby(s.dt.dt.date).agg(ay=("ay", "sum"), db=("starter_db", "sum"))
    cum = by_day.cumsum().shift(1)
    lm = (cum.ay / cum.db).fillna(5.5)
    s["lmean"] = s.dt.dt.date.map(lm).astype(float)
    # QB career sums before this game (shift within QB, same-day games are different QBs anyway)
    g = s.groupby("starter_id")
    s["c_ay"] = g.ay.cumsum() - s.ay
    s["c_db"] = g.starter_db.cumsum() - s.starter_db
    s["nstarts"] = g.cumcount()
    s["val"] = (s.c_ay + K_PRIOR * s.lmean) / (s.c_db + K_PRIOR) - s.lmean
    t = s.groupby("team_id")
    s["prev_starter"] = t.starter_id.shift(1)
    s["prev_season"] = t.season.shift(1)
    s["change"] = ((s.prev_starter.notna()) & (s.prev_starter != s.starter_id)).astype(float)
    s["new"] = (s.nstarts < 3).astype(float)
    s["season_start"] = (s.prev_season.isna() | (s.prev_season != s.season)).astype(float)
    recent = t.val.transform(lambda v: v.shift(1).rolling(6, min_periods=1).mean())
    s["delta"] = (s.val - recent).fillna(0.0)
    return s


def college_qb(games, starts=None):
    """Columns CQB_COLS for the college rows of `games` (others NaN)."""
    if starts is None:
        starts = load_table("cfb_qb_starts")
    out = pd.DataFrame(np.nan, index=games.index, columns=CQB_COLS)
    if starts is None:
        return out
    h = qb_history(starts)
    h = h.drop_duplicates(["game_id", "side"]).set_index(["game_id", "side"])
    eid = _espn_id(games)
    col = games["comp"].isin(COLLEGE) & eid.notna()
    for side, suf in (("home", "h"), ("away", "a")):
        key = pd.MultiIndex.from_arrays([eid[col].astype("int64").values, [side] * int(col.sum())])
        r = h.reindex(key)
        known = r.starter_id.notna().values
        vals = {"cqb_known": known.astype(float), "cqb_change": r.change.values, "cqb_new": r.new.values,
                "cqb_starts": np.minimum(r.nstarts.values, 40), "cqb_val": r.val.values,
                "cqb_delta": r.delta.values, "cqb_season_start": r.season_start.values}
        for k, v in vals.items():
            v = np.where(known, v, 0.0 if k != "cqb_known" else 0.0)
            out.loc[col[col].index, f"{k}_{suf}"] = v
    return out


def college_qb_live(team_id, qb_name, as_of, starts=None):
    """Features (CQB_BASE names, no suffix) for one team of a live request: `qb_name` is the request's QB line
    (None = assume the team's most recent starter). Uses only starts dated before `as_of` (YYYY-MM-DD)."""
    if starts is None:
        starts = load_table("cfb_qb_starts")
    base = dict.fromkeys(CQB_BASE, 0.0)
    if starts is None:
        return base
    h = qb_history(starts)
    h = h[h.dt < pd.Timestamp(as_of, tz="UTC")]
    team = h[h.team_id.astype(float) == float(str(team_id).lstrip("e"))]
    if team.empty:
        return base
    last = team.iloc[-1]
    lm = float(h.lmean.iloc[-1]) if len(h) else 5.5
    if qb_name is None:
        qid = last.starter_id
    else:
        nn = norm_name(qb_name)
        cand = team[team.starter_name.map(norm_name) == nn]  # the team's own starters first, then anyone (transfers)
        if cand.empty:
            cand = h[h.starter_name.map(norm_name) == nn]
        qid = cand.starter_id.iloc[-1] if len(cand) else None
    if qid is None:  # unknown QB: a new starter with no record
        nst, val = 0, 0.0
    else:
        q = h[h.starter_id == qid]
        nst = len(q)
        val = (q.ay.sum() + K_PRIOR * lm) / (q.starter_db.sum() + K_PRIOR) - lm
    recent = team.val.tail(6).mean()
    season = pd.Timestamp(as_of).year if pd.Timestamp(as_of).month >= 7 else pd.Timestamp(as_of).year - 1
    return {"cqb_known": 1.0, "cqb_change": float(qid != last.starter_id), "cqb_new": float(nst < 3),
            "cqb_starts": float(min(nst, 40)), "cqb_val": float(val), "cqb_delta": float(val - recent),
            "cqb_season_start": float(int(last.season) != season)}


CAB_COLS = ["cab_absent_share_h", "cab_absent_n_h", "cab_absent_share_a", "cab_absent_n_a"]
_doc(CAB_COLS, "college: summed touch share (and count) of players with >= 10% of the team's touches over its previous "
     "3 games who have no touch or pass in this game",
     "EX-POST proxy for an availability report (college reports exist pre-game only for some conferences since 2025)")


def college_absent(games, ab=None):
    out = pd.DataFrame(np.nan, index=games.index, columns=CAB_COLS)
    if ab is None:
        ab = load_table("cfb_absent")
    if ab is None:
        return out
    t = ab.dropna(subset=["side"]).drop_duplicates(["game_id", "side"]).set_index(["game_id", "side"])
    eid = _espn_id(games)
    col = games["comp"].isin(COLLEGE) & eid.notna()
    for side, suf in (("home", "h"), ("away", "a")):
        r = t.reindex(pd.MultiIndex.from_arrays([eid[col].astype("int64").values, [side] * int(col.sum())]))
        out.loc[col, f"cab_absent_share_{suf}"] = r.absent_share.values  # NaN = no play-by-play for the game
        out.loc[col, f"cab_absent_n_{suf}"] = r.absent_n.values
    return out


# ---------------------------------------------------------------------------------------- other blocks (filled below)


INJ_BASE = ["inj_out_off", "inj_out_def", "inj_q_off", "inj_q_def", "inj_out_starters_off", "inj_out_starters_def",
            "inj_out_qb", "inj_report"]
INJ_COLS = [f"{c}_{s}" for s in ("h", "a") for c in INJ_BASE]
_doc([c for c in INJ_COLS if "out_off" in c or "out_def" in c],
     "sum over players listed Out or Doubtful on the final weekly NFL injury report of their usual offense (defense) "
     "snap share (mean of their last 4 appearances before the game)", "final injury report (Friday; Saturday for MNF)")
_doc([c for c in INJ_COLS if "_q_" in c], "same, players listed Questionable", "final injury report")
_doc([c for c in INJ_COLS if "starters" in c], "count of Out/Doubtful players whose usual snap share is >= 60%",
     "final injury report")
_doc([c for c in INJ_COLS if "out_qb" in c], "1 if a QB with usual snap share >= 60% is Out/Doubtful", "final injury report")
_doc([c for c in INJ_COLS if "inj_report" in c], "1 if an injury report exists for that season (2009+; snap roles 2013+)",
     "always")


def nfl_injuries(games, inj=None):
    """Columns INJ_COLS for the NFL rows of `games` (source_ref = nflverse game_id); others NaN."""
    out = pd.DataFrame(np.nan, index=games.index, columns=INJ_COLS)
    if inj is None:
        inj = load_table("nfl_injury_games")
    if inj is None:
        return out
    t = inj.drop_duplicates(["game_id", "side"]).set_index(["game_id", "side"])
    nfl = games["comp"].eq("NFL")
    gid = games.loc[nfl, "source_ref"].astype(str).values
    for side, suf in (("home", "h"), ("away", "a")):
        r = t.reindex(pd.MultiIndex.from_arrays([gid, [side] * len(gid)]))
        rep = r.report_season.fillna(False).astype(bool).values
        for c in INJ_BASE[:-1]:
            out.loc[nfl, f"{c}_{suf}"] = np.where(rep, r[c[4:]].fillna(0.0).values, 0.0)
        out.loc[nfl, f"inj_report_{suf}"] = rep.astype(float)
    return out


_LINE = ["spread_home", "total", "spread_price_home", "spread_price_away", "over_price", "under_price", "ml_home",
         "ml_away"]
OPEN_COLS = ([f"op_{c}" for c in _LINE] + ["op_hours_before", "op_src"] + [f"cl_{c}" for c in _LINE] +
             ["la_spread_home", "la_total", "la_hours_before"])
_doc([c for c in OPEN_COLS if c.startswith("op_")],
     "opening line and prices (spread from the home side, negative = home favoured; American odds). op_src: "
     "1 = ESPN core API book open (DraftKings > ESPN BET > other books; no posted time), 2 = timestamped line "
     "movement (NFL 2022, teamrankings: first line within 8 days of kick-off; op_hours_before = hours before kick-off), "
     "3 = edge round's market table (cfbfastR-data mirror / sportsbookreviewsonline openers, no prices or times), "
     "4 = greerreNFL/nfelo opener (NFL 2009-2026; prices mostly 2022+, totals 2024+; book and time not stated). "
     "Chain: 2 > 1 > 3 > 4 (market and nfelo only when passed / present)",
     "when the book first posts (NFL: Sunday/Monday of the week before; college: Sunday-Monday)")
_doc([c for c in OPEN_COLS if c.startswith("cl_")], "closing line and prices, same sources (edge market table first)",
     "kick-off")
_doc([c for c in OPEN_COLS if c.startswith("la_")], "NFL 2022 look-ahead line (first line of all, often May)",
     "months ahead")
_BOOK_ORDER = ["DraftKings", "ESPN BET", "Caesars Sportsbook", "MGM", "FanDuel", "Bet 365", "consensus", "teamrankings"]


_NFL_CODE = {"SD": "LAC", "STL": "LA", "LAR": "LA", "OAK": "LV"}


def nfl_key(game_id):
    """nflverse/nfelo game id with relocated-team codes unified (SD->LAC, STL/LAR->LA, OAK->LV)."""
    p = str(game_id).split("_")
    if len(p) != 4:
        return str(game_id)
    return "_".join(p[:2] + [_NFL_CODE.get(p[2], p[2]), _NFL_CODE.get(p[3], p[3])])


def _nfl_espn_map():
    path = os.path.join(os.path.dirname(PRIV), "closing", "nflverse_games_full.csv")
    if not os.path.exists(path):
        return {}
    nv = pd.read_csv(path, usecols=["game_id", "espn"], low_memory=False).dropna()
    return dict(zip(nv.game_id, nv.espn.astype("int64")))


def openers(games, op=None, market=None, nfelo="load"):
    """Columns OPEN_COLS (plus 'op_book'). Pass `market` (edge/market.csv) only when `games` is model.load().
    nfelo: table nfl_nfelo_lines ("load" = from disk, None = do not use)."""
    out = pd.DataFrame(np.nan, index=games.index, columns=OPEN_COLS)
    out["op_book"] = None
    if op is None:
        op = load_table("openers")
    eid = _espn_id(games)
    nfl = games["comp"].eq("NFL")
    if nfl.any():
        mp = _nfl_espn_map()
        eid = eid.where(~nfl, games["source_ref"].map(mp))
    if op is not None and len(op):
        op = op.copy()
        op["rank"] = op.book.map({b: i for i, b in enumerate(_BOOK_ORDER)}).fillna(len(_BOOK_ORDER) - 2)
        op = op.sort_values(["espn_id", "kind", "rank"])
        first = op.drop_duplicates(["espn_id", "kind"]).set_index(["espn_id", "kind"])
        key = eid.dropna().astype("int64")
        for kind, pre in (("open", "op_"), ("close", "cl_"), ("lookahead", "la_")):
            r = first.reindex(pd.MultiIndex.from_arrays([key.values, [kind] * len(key)]))
            r.index = key.index
            for c in _LINE:
                if f"{pre}{c}" in out and c in r:
                    out.loc[key.index, f"{pre}{c}"] = pd.to_numeric(r[c], errors="coerce").values
            if kind in ("open", "lookahead") and "hours_before" in r:
                out.loc[key.index, f"{pre}hours_before"] = pd.to_numeric(r.hours_before, errors="coerce").values
            if kind == "open":
                has = r.book.notna().values
                out.loc[key.index[has], "op_src"] = np.where(r.source[has] == "espn_core_movement", 2.0, 1.0)
                out.loc[key.index[has], "op_book"] = r.book[has].values
    if market is not None:
        mk = market.set_index("row")
        idx = games.index.intersection(mk.index)
        fill = idx[out.loc[idx, "op_spread_home"].isna().values & mk.loc[idx, "open_spread_home"].notna().values]
        out.loc[fill, "op_spread_home"] = mk.loc[fill, "open_spread_home"].values
        out.loc[fill, "op_total"] = mk.loc[fill, "open_total"].values
        out.loc[fill, "op_src"] = 3.0
        out.loc[fill, "op_book"] = mk.loc[fill, "open_src"].values
        for a, b in (("cl_spread_home", "close_spread_home"), ("cl_total", "close_total"),
                     ("cl_spread_price_home", "px_home"), ("cl_spread_price_away", "px_away"),
                     ("cl_over_price", "px_over"), ("cl_under_price", "px_under"), ("cl_ml_home", "ml_home"),
                     ("cl_ml_away", "ml_away")):
            v = mk.loc[idx, b]
            out.loc[idx[v.notna().values], a] = v[v.notna()].values
    if isinstance(nfelo, str):
        nfelo = load_table("nfl_nfelo_lines")
    if nfelo is not None and nfl.any():
        t = nfelo.assign(k=nfelo.game_id.map(nfl_key)).drop_duplicates("k").set_index("k")
        r = t.reindex(games.loc[nfl, "source_ref"].map(nfl_key).values)
        r.index = games.index[nfl]
        fill = r.index[out.loc[r.index, "op_spread_home"].isna().values & r.spread_home_open.notna().values]
        for a, b in (("op_spread_home", "spread_home_open"), ("op_total", "total_open"),
                     ("op_spread_price_home", "spread_price_home_open"), ("op_spread_price_away", "spread_price_away_open"),
                     ("op_over_price", "over_price_open"), ("op_under_price", "under_price_open")):
            out.loc[fill, a] = r.loc[fill, b].values
        out.loc[fill, "op_src"] = 4.0
        out.loc[fill, "op_book"] = "nfelo"
        for a, b in (("cl_spread_home", "spread_home_close"), ("cl_total", "total_close"),
                     ("cl_spread_price_home", "spread_price_home_close"), ("cl_spread_price_away", "spread_price_away_close"),
                     ("cl_over_price", "over_price_close"), ("cl_under_price", "under_price_close")):
            f2 = r.index[out.loc[r.index, a].isna().values & r[b].notna().values]
            out.loc[f2, a] = r.loc[f2, b].values
    return out


_WX = ["mos_d1_temp", "mos_d1_wind", "mos_d1_pop6", "mos_d1_lead_h", "mos_d0_temp", "mos_d0_wind", "mos_d0_pop6",
       "om_d1_temp", "om_d1_wind", "om_d1_gust", "om_d1_precip", "om_d2_temp", "om_d2_wind", "om_hist_temp",
       "om_hist_wind"]
WXF_COLS = ["wxf_" + c for c in _WX]
_doc([c for c in WXF_COLS if "mos_d1" in c],
     "NOAA GFS MOS forecast for kick-off from the latest run issued >= 24 h before (temp F, wind mph, 6-h precip "
     "probability %, lead hours); outdoor/open NFL games at BAL, BOS (Foxborough), BUF, ATL (open roof) only",
     "the day before")
_doc([c for c in WXF_COLS if "mos_d0" in c], "same, latest run issued >= 3 h before kick-off", "3 h before")
_doc([c for c in WXF_COLS if "om_d" in c],
     "Open-Meteo forecast issued 1 (d1) or 2 (d2) days before, at kick-off; few stadium-seasons (host answered 429)",
     "1-2 days before")
_doc([c for c in WXF_COLS if "om_hist" in c], "Open-Meteo historical-forecast (stitched short-lead runs), 2022-23",
     "hours before")


def weather_forecast(games, wx=None):
    """Columns WXF_COLS for NFL rows (source_ref = nflverse game_id); NaN where no forecast was fetched."""
    out = pd.DataFrame(np.nan, index=games.index, columns=WXF_COLS)
    if wx is None:
        wx = load_table("weather_forecast")
    if wx is None:
        return out
    w = wx.drop_duplicates("game_id").set_index("game_id")
    nfl = games["comp"].eq("NFL")
    r = w.reindex(games.loc[nfl, "source_ref"].astype(str).values)
    for c in _WX:
        if c in r:
            out.loc[nfl, "wxf_" + c] = r[c].values
    return out


VEN_COLS = ["ven_neutral_espn", "ven_neutral_cfbd", "ven_neutral_agree", "ven_at_usual", "ven_home_swapped",
            "ven_neutral_any"]
_doc(VEN_COLS[:2], "neutral-site flag from ESPN (games table) / from the cfbfastR (CFBD) schedule", "schedule")
_doc(["ven_neutral_agree"], "1 if both sources agree (NaN when CFBD has no row)", "schedule")
_doc(["ven_neutral_any"], "1 if either source calls the game neutral", "schedule")
_doc(["ven_at_usual"], "1 if the game is at the home team's most frequent earlier home venue (CFBD venue ids)",
     "schedule")
_doc(["ven_home_swapped"], "1 if CFBD lists the other team as home", "schedule")


def venue(games, ven=None):
    """Columns VEN_COLS for college rows (ESPN ids)."""
    out = pd.DataFrame(np.nan, index=games.index, columns=VEN_COLS)
    if ven is None:
        ven = load_table("venue")
    if ven is None:
        return out
    v = ven.drop_duplicates("game_id").set_index("game_id")
    eid = _espn_id(games)
    col = games["comp"].isin(COLLEGE) & eid.notna()
    r = v.reindex(eid[col].astype("int64").values)
    out.loc[col, "ven_neutral_espn"] = r.espn_neutral.astype(float).values
    out.loc[col, "ven_neutral_cfbd"] = r.cfbd_neutral.astype("Float64").astype(float).values
    out.loc[col, "ven_neutral_agree"] = pd.to_numeric(r.agree, errors="coerce").values
    out.loc[col, "ven_at_usual"] = pd.to_numeric(r.at_usual_venue, errors="coerce").values
    out.loc[col, "ven_home_swapped"] = pd.to_numeric(r.home_swapped, errors="coerce").values
    out.loc[col, "ven_neutral_any"] = np.fmax(out.loc[col, "ven_neutral_espn"].values,
                                              np.nan_to_num(out.loc[col, "ven_neutral_cfbd"].values.astype(float)))
    return out


def build_all(games):
    return pd.concat([college_qb(games), college_absent(games), nfl_injuries(games), openers(games), weather_forecast(games),
                      venue(games)], axis=1)
