"""Tennis improvement round, DATA agent (18 December 2026): feature module for the MODEL agent.

Pure functions, no network. Everything private is read from
~/sports_private_data/model_boost_2026_12_17/tennis/improve_data/ (built by build_table.py in this folder).

Stable interface (the MODEL agent imports these; names and meanings will not change):

    load_table(improved=True, exact_dates=False)  -> training table, same columns as ../table.parquet (as returned by
        ../validate.py load_table(): mtb flags, day_ord, known_ord, sorted by day_ord,row_id) plus
        new_row (bool: added by this round), src_new (source of an added row), indoor (1/0/NaN),
        indoor_basis, minutes (match minutes where a source has them, else NaN), exact_day (YYYY-MM-DD or None).
        improved=False gives the committed table with the extra columns only.
        exact_dates=True moves rows that have an exact match date (exact_day) to day = exact_day and
        known = exact_day + 1 (+2 for TennisDB dates, which are off by a day on 4-7% of rows) (date_kind
        'MATCH_EXACT'); off by default, so the 21-day rule is unchanged unless asked. exact_src says where the date
        came from (committed_match_date = ESPN-dated committed rows, flashscore, tennisdb; a TennisDB source x
        main-draw/qualifying is used only where it matched >= 90% of ESPN's dates exactly, results/crosscheck_sources.csv).
        surface_basis: source (as committed) / tennisdb / same_event / same_name / "" (still unknown): surfaces this
        round filled in on rows that had none (conservative bases only). surface_guess: for rows still unknown, the
        ../surfaces.csv name-token lookup's guess (about 90% right out of time, results/surface_lookup_accuracy.csv);
        it is NOT written to surface.
    coverage(t)                 -> DataFrame: last playing day per tour x level group (results freshness)
    coverage_end(t, strict=True) -> {"M|0": "2026-12-17", ...}: the day each tour x level group's results reach, keyed
                                   like ../edge params_v2.json. strict (default since 18 Dec 15:50): last day whose
                                   trailing 7 days hold >= half the group's 2025 weekly mean of rows, so a trickle of
                                   rows is not taken for fresh data; strict=False: last day with any row
    event_flags(t)              -> DataFrame aligned to t: indoor (1/0/NaN), indoor_known, carpet
    schedule_features(t)        -> DataFrame aligned to t, columns a_<f>, b_<f> for f in SCHED_FEATURES (below);
                                   only the player's own earlier matches (strictly earlier playing day, or the same
                                   day and an earlier round) enter, never the row itself
    match_features(t)           -> event_flags + schedule_features + row_id in one frame (aligned to t)
    player_recent(t, key, day)  -> the same features for one player key ("M|<normalised name>") at a playing day,
                                   for live requests (day as a date ordinal)
    FEATURE_COLUMNS             -> list of the per-row numeric columns match_features() returns (except row_id)
    extra_design(fr, market)    -> (Z, names): the new-fact columns of the measured "v2 + new facts" layer
    apply_v2_plus_new(fr, market, mi, p) -> corrected p with that layer's frozen 2016-2022 coefficients
                                   (results/features_beta.json; tested once on 2023-2026: handicap -0.00031)

SCHED_FEATURES (per player):
    rest_d          days since the player's previous match (capped at 60; 60 if none in the window)
    rest_exact      1 if both this and the previous match have exact match dates
    n7, n14, n30    matches played in the last 7 / 14 / 30 days (walkovers excluded)
    g7              games played in the last 7 days
    min7            match minutes in the last 7 days (rows with minutes only; see min7_known)
    min7_known      share of the last-7-day matches whose minutes are known
    ret_prev        the player's previous match ended with HIM retiring or defaulting
    wo_prev         the player's previous match was a walkover HE gave
    opp_ret_prev    the previous match ended with the OPPONENT retiring (short match, fewer games)
    ret_days        days since the player last retired/defaulted/gave a walkover (capped at 365)
    ret365          number of retirements/defaults/walkovers given in the last 365 days
    surf_switch     1 if the previous match (within 14 days) was on another surface
    indoor_switch   1 if the previous match (within 14 days) was indoor and this one outdoor or vice versa
                    (both known)
    weeks_streak    consecutive 7-day blocks ending at the playing day with at least one match (0-8)
    surf_days       days since the player's last match on this surface (capped at 365)
"""
from __future__ import annotations

import math
import sys
from collections import deque
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
TENNIS = HERE.parent
PRIVATE = Path.home() / "sports_private_data/model_boost_2026_12_17/tennis"
IMP = PRIVATE / "improve_data"
TABLE_IMPROVED = IMP / "table_improved.parquet"
EVENTS = IMP / "events.parquet"
EXTRA = IMP / "row_extras.parquet"  # row_id -> indoor, indoor_basis, minutes, exact_day for the committed rows

SCHED_FEATURES = ["rest_d", "rest_exact", "n7", "n14", "n30", "g7", "min7", "min7_known", "ret_prev", "wo_prev",
                  "opp_ret_prev", "ret_days", "ret365", "surf_switch", "indoor_switch", "weeks_streak", "surf_days"]
EVENT_FEATURES = ["indoor", "indoor_known", "carpet"]
FEATURE_COLUMNS = EVENT_FEATURES + [f"{s}_{f}" for s in ("a", "b") for f in SCHED_FEATURES]
LEVEL_GROUP = {"ITF": 0, "UTR": 0, "CH": 1, "CHQ": 1, "W125": 1, "W125Q": 1, "T": 2, "TQ": 2, "GQ": 2, "D": 2,
               "F": 2, "O": 2, "G": 3}
ROUND_RANK = {"Q1": 0, "Q2": 1, "Q3": 2, "Q4": 3, "R128": 4, "R64": 5, "R32": 6, "R16": 7, "QF": 8, "SF": 9, "F": 10,
              "RR": 6, "BR": 9, "ER": 4}


def _validate_module():
    if str(TENNIS) not in sys.path:
        sys.path.insert(0, str(TENNIS))
    import validate as V  # noqa: E402
    return V


def _prepare(t: pd.DataFrame) -> pd.DataFrame:
    V = _validate_module()
    t = t.copy()
    t["mtb"], t["mtb_event"] = V.mtb_flags(t)
    return V.M.prepare(t)


def load_table(improved: bool = True, exact_dates: bool = False) -> pd.DataFrame:
    """The training table (see module doc). Falls back to the committed table if the improved one is not built."""
    if improved and TABLE_IMPROVED.exists():
        t = pd.read_parquet(TABLE_IMPROVED)
    else:
        t = pd.read_parquet(PRIVATE / "table.parquet")
        t["new_row"] = False
        t["src_new"] = ""
        if EXTRA.exists():
            t = t.merge(pd.read_parquet(EXTRA), on="row_id", how="left")
    for c, v in (("indoor", np.nan), ("indoor_basis", ""), ("minutes", np.nan), ("exact_day", None)):
        if c not in t:
            t[c] = v
    if exact_dates:
        ex = t["exact_day"].notna()
        d = pd.to_datetime(t.loc[ex, "exact_day"])
        t.loc[ex, "day"] = d
        lag = np.where(t.loc[ex, "exact_src"].astype(str).eq("tennisdb"), 2, 1) if "exact_src" in t else 1
        t.loc[ex, "known"] = d + pd.to_timedelta(lag, unit="D")
        t.loc[ex, "date_kind"] = np.where(t.loc[ex, "date_kind"].eq("MATCH"), "MATCH", "MATCH_EXACT")
    return _prepare(t)


def coverage(t: pd.DataFrame) -> pd.DataFrame:
    lg = t["level"].map(LEVEL_GROUP).fillna(1).astype(int)
    day = pd.to_datetime(t["day"])
    g = pd.DataFrame({"tour": t["tour"], "lg": lg, "day": day, "new": t.get("new_row", False)})
    out = g.groupby(["tour", "lg"]).agg(last_day=("day", "max"), rows=("day", "size"), new_rows=("new", "sum"))
    return out.reset_index()


def coverage_end(t: pd.DataFrame, strict: bool = True) -> dict:
    """{"M|0": "YYYY-MM-DD", ...}: the day the results of each tour x level group reach.
    strict (default): the last day with rows whose trailing 7 days hold at least half of that group's 2025 weekly mean,
    so a trickle of rows after a source stops (men's ITF in the committed table: a few rows a week from June to
    December) does not pass for fresh data. strict=False: the last day with any row."""
    if not strict:
        c = coverage(t)
        return {f"{r.tour}|{r.lg}": r.last_day.strftime("%Y-%m-%d") for r in c.itertuples()}
    return coverage_end_detail(t)[0]


def coverage_end_detail(t: pd.DataFrame):
    """(strict coverage_end dict, {group: {"weekly_rows_2025", "last_row_day"}})."""
    lg = t["level"].map(LEVEL_GROUP).fillna(1).astype(int)
    d = pd.DataFrame({"k": t["tour"] + "|" + lg.astype(str), "day": pd.to_datetime(t["day"])})
    out, detail = {}, {}
    for k, g in d.groupby("k"):
        wk = ((g.day >= "2025-01-01") & (g.day < "2026-01-01")).sum() / 52.0
        daily = g.day.value_counts().sort_index()
        detail[k] = {"weekly_rows_2025": round(float(wk), 1), "last_row_day": daily.index.max().strftime("%Y-%m-%d")}
        rec = daily[daily.index >= "2026-01-01"]
        if rec.empty or wk <= 0:
            out[k] = daily.index.max().strftime("%Y-%m-%d")
            continue
        dd = rec.reindex(pd.date_range(rec.index.min(), rec.index.max()), fill_value=0)
        r = dd.rolling(7, min_periods=1).sum()
        ok = r[(r >= 0.5 * wk) & (dd > 0)]
        out[k] = ok.index.max().strftime("%Y-%m-%d") if len(ok) else rec.index.min().strftime("%Y-%m-%d")
    return out, detail


def event_flags(t: pd.DataFrame) -> pd.DataFrame:
    ind = pd.to_numeric(t["indoor"], errors="coerce") if "indoor" in t else pd.Series(np.nan, index=t.index)
    carpet = t["surface"].eq("Carpet").astype(float)
    return pd.DataFrame({"indoor": ind.to_numpy(), "indoor_known": ind.notna().astype(float).to_numpy(),
                         "carpet": carpet.to_numpy()}, index=t.index)


def _day_ord(t):
    if "day_ord" in t:
        return t["day_ord"].to_numpy()
    return pd.to_datetime(t["day"]).map(pd.Timestamp.toordinal).astype(int).to_numpy()


def _history_arrays(t):
    n = len(t)
    key = np.concatenate([(t.tour + "|" + t.pa).to_numpy(), (t.tour + "|" + t.pb).to_numpy()])
    opp = np.concatenate([(t.tour + "|" + t.pb).to_numpy(), (t.tour + "|" + t.pa).to_numpy()])
    day = np.r_[_day_ord(t), _day_ord(t)]
    rr = t["round"].map(ROUND_RANK).fillna(6).to_numpy()
    rr = np.r_[rr, rr]
    ga = pd.to_numeric(t.ga, errors="coerce").fillna(0).to_numpy()
    gb = pd.to_numeric(t.gb, errors="coerce").fillna(0).to_numpy()
    g = np.r_[ga + gb, ga + gb].astype(float)
    won = np.r_[t.a_won.to_numpy(), 1 - t.a_won.to_numpy()].astype(float)
    st = t.status.astype(str).to_numpy()
    gave = np.isin(st, ["RET", "WO", "DEF"])
    gave_up = np.r_[gave, gave] & (won == 0)
    opp_gave = np.r_[gave, gave] & (won == 1) & np.r_[st != "WO", st != "WO"]
    wo = np.r_[st == "WO", st == "WO"]
    surf = np.r_[t.surface.fillna("").to_numpy(), t.surface.fillna("").to_numpy()]
    ind = pd.to_numeric(t["indoor"], errors="coerce").to_numpy() if "indoor" in t else np.full(n, np.nan)
    ind = np.r_[ind, ind]
    mins = pd.to_numeric(t["minutes"], errors="coerce").to_numpy() if "minutes" in t else np.full(n, np.nan)
    mins = np.r_[mins, mins]
    exact = t["exact_day"].notna().to_numpy() if "exact_day" in t else (t.date_kind.astype(str) == "MATCH").to_numpy()
    exact = exact | (t.date_kind.astype(str).isin(["MATCH", "MATCH_EXACT"]).to_numpy())
    exact = np.r_[exact, exact]
    idx = np.r_[np.arange(n), np.arange(n)]
    return dict(key=key, opp=opp, day=day, rr=rr, g=g, won=won, gave_up=gave_up, opp_gave=opp_gave, wo=wo,
                surf=surf, ind=ind, mins=mins, exact=exact, idx=idx)


def _feat(hh, d, surf_now, ind_now, exact_now, last_ret, n_ret, surf_last):
    """Features from a player's earlier matches hh (list of tuples, oldest first)."""
    rest_d, rest_exact = 60.0, 0.0
    ret_prev = wo_prev = opp_ret_prev = surf_switch = indoor_switch = 0.0
    if hh:
        h = hh[-1]
        rest_d = float(min(d - h[0], 60))
        rest_exact = float(bool(h[8]) and bool(exact_now))
        ret_prev, wo_prev, opp_ret_prev = float(h[3] and not h[4]), float(h[3] and h[4]), float(h[5])
        if d - h[0] <= 14:
            surf_switch = float(bool(surf_now) and bool(h[6]) and h[6] != surf_now)
            if not (math.isnan(h[7]) or math.isnan(ind_now)):
                indoor_switch = float(h[7] != ind_now)
    n7 = n14 = n30 = 0
    g7 = m7 = 0.0
    k7 = 0
    weeks = set()
    for h in hh:
        dd = d - h[0]
        if h[4]:  # walkover: no match played
            continue
        if dd <= 30:
            n30 += 1
        if dd <= 14:
            n14 += 1
        if dd <= 7:
            n7 += 1
            g7 += h[1]
            if not math.isnan(h[2]):
                m7 += h[2]
                k7 += 1
        if dd <= 56:
            weeks.add(dd // 7)
    streak = 0
    while streak in weeks and streak < 8:
        streak += 1
    ret_days = float(min(d - last_ret, 365))
    sd = surf_last.get(surf_now)
    surf_days = float(min(d - sd, 365)) if sd is not None else 365.0
    return (rest_d, rest_exact, n7, n14, n30, g7, m7, (k7 / n7) if n7 else 0.0, ret_prev, wo_prev, opp_ret_prev,
            ret_days, float(n_ret), surf_switch, indoor_switch, float(streak), surf_days)


def schedule_features(t: pd.DataFrame, pseudo=None) -> pd.DataFrame:
    """Per row and side, from the player's own earlier matches only. pseudo: optional bool array (len(t)); such rows
    are read but never added to anyone's history (query rows for live/book-line requests)."""
    n = len(t)
    A = _history_arrays(t)
    key, opp, day, rr, idx = A["key"], A["opp"], A["day"], A["rr"], A["idx"]
    order = np.lexsort((idx, rr, day, key))
    out = np.zeros((2 * n, len(SCHED_FEATURES)))
    prev_key = None
    hist: deque = deque()
    rets: deque = deque()
    surf_last: dict = {}
    last_ret = -10 ** 9
    for o in order:
        k = key[o]
        d = day[o]
        if k != prev_key:
            hist, rets, surf_last, last_ret, prev_key = deque(), deque(), {}, -10 ** 9, k
        while hist and hist[0][0] < d - 60:
            hist.popleft()
        while rets and rets[0] < d - 365:
            rets.popleft()
        # rows of the same day and an earlier/equal round are earlier matches only if strictly earlier round
        hh = [h for h in hist if (h[0] < d or h[10] < rr[o]) and not (h[9] == opp[o] and d - h[0] <= 3)]
        out[o] = _feat(hh, d, A["surf"][o], A["ind"][o], A["exact"][o], last_ret, len(rets), surf_last)
        if pseudo is not None and pseudo[o % n]:
            continue
        hist.append((d, A["g"][o], A["mins"][o], bool(A["gave_up"][o]), bool(A["wo"][o]), bool(A["opp_gave"][o]),
                     A["surf"][o], A["ind"][o], bool(A["exact"][o]), opp[o], rr[o]))
        if A["surf"][o]:
            surf_last[A["surf"][o]] = d
        if A["gave_up"][o]:
            last_ret = d
            rets.append(d)
    a, b = out[:n], out[n:]
    cols = [f"a_{c}" for c in SCHED_FEATURES] + [f"b_{c}" for c in SCHED_FEATURES]
    return pd.DataFrame(np.c_[a, b], columns=cols, index=t.index)


def match_features(t: pd.DataFrame, pseudo=None) -> pd.DataFrame:
    E = event_flags(t)
    S = schedule_features(t, pseudo)
    out = pd.concat([E, S], axis=1)
    out.insert(0, "row_id", t["row_id"].to_numpy())
    return out


def player_recent(t: pd.DataFrame, key: str, day: int, surface: str = "", indoor: float = float("nan")) -> dict:
    """Schedule features for one player key at a playing day (ordinal), from rows strictly before that day."""
    tour, name = key.split("|", 1)
    d0 = _day_ord(t)
    m = (t.tour.to_numpy() == tour) & ((t.pa.to_numpy() == name) | (t.pb.to_numpy() == name)) & (d0 < day)
    q = {"tour": tour, "pa": name, "pb": "__query__", "day_ord": day, "round": "R32", "ga": 0, "gb": 0, "a_won": 1,
         "status": "OK", "surface": surface, "indoor": indoor, "minutes": np.nan, "exact_day": None,
         "date_kind": "MATCH", "row_id": -1}
    sub = t.loc[m, [c for c in q if c in t.columns]].copy()
    sub = pd.concat([sub, pd.DataFrame([q])], ignore_index=True)
    pseudo = np.zeros(len(sub), bool)
    pseudo[-1] = True
    f = schedule_features(sub, pseudo).iloc[-1]
    return {c: float(f[f"a_{c}"]) for c in SCHED_FEATURES}


# ------------------------------------------------------------------ the measured "v2 + new facts" layer
# One pre-declared variant (compare_features.py): the frozen v2 design (../edge cal_all) plus these columns, fitted on
# 2016-2022 held-out base predictions; tested once on 2023-2026 (results/features_compare.csv): handicap log loss
# -0.00031 (-0.00039, -0.00022), totals +0.00002 (-0.00002, +0.00006).
NEW_FACTS = ["ret_prev", "wo_prev", "opp_ret_prev", "ret_recent", "ret365", "surf_switch", "indoor_switch",
             "weeks_streak", "min7"]
NEW_SCALE = {"ret365": 2.0, "weeks_streak": 4.0, "min7": 120.0}
FROZEN_EXTRA = HERE / "results/features_beta.json"


def add_derived(fr: pd.DataFrame) -> pd.DataFrame:
    """ret_recent = exp(-ret_days / 30) per side (needed by extra_design)."""
    for s in ("a", "b"):
        if f"{s}_ret_days" in fr and f"{s}_ret_recent" not in fr:
            fr[f"{s}_ret_recent"] = np.exp(-fr[f"{s}_ret_days"] / 30.0)
    return fr


def extra_design(fr: pd.DataFrame, market: str):
    """Per-match columns of the new facts. market 'm' (handicap: a-b) or 't' (total: a+b, plus event flags)."""
    fr = add_derived(fr)
    cols, names = [], []
    for c in NEW_FACTS:
        a = fr[f"a_{c}"].to_numpy(float) / NEW_SCALE.get(c, 1.0)
        b = fr[f"b_{c}"].to_numpy(float) / NEW_SCALE.get(c, 1.0)
        cols.append(a - b if market == "m" else a + b)
        names.append(("d_" if market == "m" else "s_") + c)
    if market == "t":
        ind = fr["indoor"].fillna(0).to_numpy(float)
        cols += [ind, fr["indoor_known"].to_numpy(float) - ind, fr["carpet"].to_numpy(float)]
        names += ["indoor", "outdoor_known", "carpet"]
    return np.column_stack(cols), names


def apply_v2_plus_new(fr: pd.DataFrame, market: str, mi: np.ndarray, p: np.ndarray) -> np.ndarray:
    """Corrected probabilities for (match index mi, base p) cells with the frozen 2016-2022 'v2 + new facts' fit.
    fr needs the ../edge frame columns (v2 a_/b_ schedule features, sv/rt dev, lg) and match_features() columns."""
    import json
    if str(TENNIS / "edge") not in sys.path:
        sys.path.insert(0, str(TENNIS / "edge"))
    import edge as E  # noqa: E402
    beta = json.loads(FROZEN_EXTRA.read_text())["betas"][f"test 2023-2026|{market}"]
    off, D, names = E.design(fr, market, E.VARIANTS["cal_all"], mi, p)
    Z, zn = extra_design(fr, market)
    b = np.array([beta[n] for n in names + zn])
    return E.predict_logit(off, np.c_[D, Z[mi]], b)


def asof_ord(s: str) -> int:
    return date.fromisoformat(str(s)[:10]).toordinal()
