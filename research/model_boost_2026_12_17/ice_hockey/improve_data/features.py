"""Ice hockey pre-game feature functions from the improve-round DATA agent (18 Dec 2026). Pure functions, no network.

STABLE INTERFACE (the MODEL agent imports these; signatures will not change, new optional arguments may be added):

  load_arenas(path=None) -> DataFrame
      committed arenas.csv: team, valid_from, valid_to, lat, lon, tz (IANA), source. Home city of every club in the
      17-competition results table (NHL: arena coordinates from ../edge/edge.py). 8 clubs with an unverified home town
      have no coordinates (their travel features are NaN).

  schedule_features(games, arenas=None) -> DataFrame (same index as games)
      games needs columns comp, date ('YYYY-MM-DD', UTC date as in the results table), home, away; ts (UTC epoch) is
      used for ordering if present. Uses ONLY the schedule (dates and venues of earlier games of the same club), never
      results, so every value is known before the game. Columns, for side s in {h, a}:
        rest_s       days since the club's previous game in the same schedule group (NaN for the first game)
        b2b_s        1 if rest_s <= 1
        g4_s         games in the last 4 days including this one (3 = "3 in 4")
        g7_s         games in the last 7 days including this one
        km_s         great-circle km from the previous game's venue to this venue (0 if same city; NaN if unknown)
        km7_s        km travelled over the games of the last 7 days (incl. this trip)
        tz_s         signed time-zone change in hours (this venue minus previous venue, at this date; + = moved east)
        trip_s       consecutive away games including this one (0 for the home side)
        stand_s      consecutive home games including this one (0 for the away side)
        same_opp_s   1 if the previous game was against the same opponent (weekend double-headers in Europe/AHL)
      plus diffs: d_rest, d_km, d_tz_abs (|tz_h|-|tz_a|), d_g4, d_trip; and dist_km (home city to away city).
      Schedule groups: NHL and NHL Preseason share one group; every other competition is its own group. Neutral
      flags in the table are all 0; the venue is the home club's city.

  request_schedule_features(comp, home, away, date, history, arenas=None) -> dict
      the same features for ONE upcoming game, from a history DataFrame of earlier games (comp, date, home, away[, ts]).

  announced_goalies(previews) -> DataFrame
      previews = private tables/nhl_previews.csv (nhl_previews.py). One row per game (date, home, away) with
      home_ann, away_ann (projected starter named by NHL.com), *_ann_backup, published_utc, modified_utc,
      hours_before_mod (puck drop minus last modification), pre_game_ok (1 if last modified before puck drop),
      *_status_confirmed (1 if the status report says the goalie "will start"/"is expected to start").

  load_schedule_features(), load_announced(), load_goalie_features_ann(): read the private precomputed tables.

  match_goalie(name, candidates) -> str | None
      maps an announced name onto a MoneyPuck goalie name (accents, initials and one-letter typos tolerated).

  goalie_quality_features(nhl, goalie_games, announced=None, half_life=730.0, prior=1500.0) -> DataFrame
      the edge round's goalie-quality construction (decayed GSAx per 100 unblocked attempts, games dated before the
      row's UTC date) with an extra ANNOUNCED-starter column: q_ann_s (quality of the NHL.com projected starter,
      falling back to the schedule-predicted starter when there is no usable preview), ann_ok_s (1 if a pre-game
      preview was used), ann_is_act_s (announced == actual, for evaluation only), plus q_act_s, q_pred_s, q_norm_s,
      new_*_s, have_s exactly as in ../edge/edge.py.
"""
from __future__ import annotations

import datetime as _dt
import os
import re
import unicodedata
import zoneinfo

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
_TZC: dict = {}


# ------------------------------------------------------------------ arenas
def load_arenas(path: str | None = None) -> pd.DataFrame:
    a = pd.read_csv(path or os.path.join(HERE, "arenas.csv"), dtype={"valid_from": str, "valid_to": str})
    a["valid_from"] = a.valid_from.fillna("")
    a["valid_to"] = a.valid_to.fillna("")
    a["tz"] = a.tz.fillna("")
    return a


def _arena_index(arenas):
    idx = {}
    for r in arenas.itertuples(index=False):
        idx.setdefault(r.team, []).append((r.valid_from or "0000", r.valid_to or "9999", r.lat, r.lon, r.tz))
    return idx


def _loc(idx, team, date):
    for f, t, lat, lon, tz in idx.get(team, []):
        if f <= date < t:
            if lat != lat:  # NaN: unknown home town
                return None
            return (float(lat), float(lon), tz)
    return None


def _offset_hours(tz, date):
    if not tz:
        return np.nan
    k = (tz, date[:7])
    if k not in _TZC:
        z = zoneinfo.ZoneInfo(tz)
        d = _dt.datetime(int(date[:4]), int(date[5:7]), 15, 12, tzinfo=z)
        _TZC[k] = d.utcoffset().total_seconds() / 3600.0
    return _TZC[k]


def km(a, b):
    if a is None or b is None:
        return np.nan
    la1, lo1, la2, lo2 = map(np.radians, (a[0], a[1], b[0], b[1]))
    h = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
    return float(6371.0 * 2 * np.arcsin(np.sqrt(min(1.0, h))))


def _group(comp):
    return "NHL" if comp in ("NHL", "NHL Preseason") else comp


# ------------------------------------------------------------------ schedule features
_SIDE_COLS = ["rest", "b2b", "g4", "g7", "km", "km7", "tz", "trip", "stand", "same_opp"]


def _side_feats(hist, day, loc, date, home_side, opp):
    """hist: list of (day, loc, date, was_home, opp) of the club's earlier games, oldest first."""
    o = dict.fromkeys(_SIDE_COLS, np.nan)
    if not hist:
        o.update(b2b=0.0, g4=1.0, g7=1.0, trip=0.0 if home_side else 1.0, stand=1.0 if home_side else 0.0,
                 same_opp=0.0, km7=np.nan)
        return o
    pday, ploc, pdate, phome, popp = hist[-1]
    rest = day - pday
    o["rest"] = float(rest)
    o["b2b"] = float(rest <= 1)
    o["g4"] = 1.0 + sum(1 for h in hist[-4:] if day - h[0] <= 3)
    o["g7"] = 1.0 + sum(1 for h in hist[-7:] if day - h[0] <= 6)
    o["km"] = km(ploc, loc)
    if ploc is not None and loc is not None:
        o["tz"] = _offset_hours(loc[2], date) - _offset_hours(ploc[2], date)
    # km over the last 7 days: chain of venues
    chain = [h for h in hist[-7:] if day - h[0] <= 6]
    tot, prev = 0.0, None
    seq = ([hist[-len(chain) - 1][1]] if len(hist) > len(chain) else []) + [h[1] for h in chain] + [loc]
    for v in seq:
        if prev is not None:
            d = km(prev, v)
            tot = np.nan if (d != d or tot != tot) else tot + d
        prev = v
    o["km7"] = tot
    if home_side:
        n = 1
        for h in reversed(hist):
            if not h[3]:
                break
            n += 1
        o["stand"], o["trip"] = float(n), 0.0
    else:
        n = 1
        for h in reversed(hist):
            if h[3]:
                break
            n += 1
        o["trip"], o["stand"] = float(n), 0.0
    o["same_opp"] = float(popp == opp)
    return o


def schedule_features(games: pd.DataFrame, arenas: pd.DataFrame | None = None) -> pd.DataFrame:
    arenas = load_arenas() if arenas is None else arenas
    idx = _arena_index(arenas)
    g = games
    order = np.lexsort((g.ts.to_numpy() if "ts" in g else np.zeros(len(g)), g.date.to_numpy()))
    days = pd.to_datetime(g.date).map(pd.Timestamp.toordinal).to_numpy()
    comps, homes, aways, dates = g.comp.to_numpy(), g.home.to_numpy(), g.away.to_numpy(), g.date.to_numpy()
    hist: dict = {}
    res = {f"{c}_{s}": np.full(len(g), np.nan) for c in _SIDE_COLS for s in ("h", "a")}
    dist = np.full(len(g), np.nan)
    pend_day, pend = None, []
    for j in order:
        day = days[j]
        if pend_day is not None and day != pend_day:  # same-day games never see each other
            for key, item in pend:
                hist.setdefault(key, []).append(item)
            pend = []
        pend_day = day
        grp, h, a, dt = _group(comps[j]), homes[j], aways[j], dates[j]
        loc = _loc(idx, h, dt)
        dist[j] = km(loc, _loc(idx, a, dt))
        for side, t, opp, hs in (("h", h, a, True), ("a", a, h, False)):
            o = _side_feats(hist.get((grp, t), [])[-12:], day, loc, dt, hs, opp)
            for c in _SIDE_COLS:
                res[f"{c}_{side}"][j] = o[c]
            pend.append(((grp, t), (day, loc, dt, hs, opp)))
    out = pd.DataFrame(res, index=g.index)
    out["d_rest"] = out.rest_h - out.rest_a
    out["d_km"] = out.km_h - out.km_a
    out["d_tz_abs"] = out.tz_h.abs() - out.tz_a.abs()
    out["d_g4"] = out.g4_h - out.g4_a
    out["d_trip"] = out.trip_h - out.trip_a
    out["dist_km"] = dist
    return out


def request_schedule_features(comp, home, away, date, history: pd.DataFrame, arenas=None) -> dict:
    h = history[(history.date < date)]
    grp = _group(comp)
    h = h[h.comp.map(_group) == grp]
    h = h[(h.home.isin([home, away])) | (h.away.isin([home, away]))]
    row = pd.DataFrame([dict(comp=comp, date=date, home=home, away=away, ts=0)])
    cols = ["comp", "date", "home", "away"] + (["ts"] if "ts" in h else [])
    allg = pd.concat([h[cols], row[cols]], ignore_index=True)
    if "ts" not in allg:
        allg["ts"] = 0
    f = schedule_features(allg, arenas)
    return {k: (None if v != v else float(v)) for k, v in f.iloc[-1].items()}


# ------------------------------------------------------------------ announced goalies
def _norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", "", s.replace("-", " ")).strip()


def _lev1(a, b):
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    return a[i + 1:] == b[i + 1:] or a[i + 1:] == b[i:] or a[i:] == b[i + 1:]


def match_goalie(name, candidates):
    """Return the candidate that is the same person as `name` (same last name; first name equal, initial-equal or
    one edit apart), else None."""
    if not isinstance(name, str) or not name:
        return None
    n = _norm_name(name).split()
    if not n:
        return None
    best = None
    for c in candidates:
        m = _norm_name(c).split()
        if not m:
            continue
        if _lev1(n[-1], m[-1]) and (n[0] == m[0] or n[0][0] == m[0][0] and (_lev1(n[0], m[0]) or len(n[0]) <= 2)):
            if n[-1] == m[-1] and n[0] == m[0]:
                return c
            best = best or c
    if best is None:  # last name alone if unique
        hits = [c for c in candidates if _norm_name(c).split()[-1:] == n[-1:]]
        if len(set(hits)) == 1:
            best = hits[0]
    return best


_CONF = re.compile(r"\b(will start|is expected to start|will make (his|the) .{0,40}start|expected to make (his|the) "
                   r".{0,40}start|gets the start|will be in goal|confirmed .{0,30}start)", re.I)


def announced_goalies(previews: pd.DataFrame) -> pd.DataFrame:
    p = previews.copy()
    rows = []
    for (date, home, away), d in p.groupby(["date", "home", "away"], sort=False):
        r = dict(date=date, home=home, away=away)
        st = str(d.status_report.iloc[0]) if "status_report" in d else ""
        sents = re.split(r"(?<=[.!?…])\s+", st)
        for side in ("home", "away"):
            x = d[d.side == side]
            k = side[0]
            if x.empty:
                r[f"{side}_ann"] = None
                continue
            x = x.iloc[0]
            r[f"{side}_ann"] = x.proj_starter if isinstance(x.proj_starter, str) else None
            r[f"{side}_ann_backup"] = x.proj_backup if isinstance(x.proj_backup, str) else None
            last = _norm_name(r[f"{side}_ann"] or "").split()[-1:] or ["~"]
            r[f"{k}_status_confirmed"] = float(any(last[0] in _norm_name(s) and _CONF.search(s) for s in sents))
        x = d.iloc[0]
        r.update(published_utc=x.published_utc, modified_utc=x.modified_utc, hours_before_pub=x.hours_before_pub,
                 hours_before_mod=x.hours_before_mod, pre_game_ok=int(x.pre_game_ok))
        rows.append(r)
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ goalie quality with announced starters
def goalie_quality_features(nhl: pd.DataFrame, goalie_games: pd.DataFrame, announced: pd.DataFrame | None = None,
                            half_life: float = 730.0, prior: float = 1500.0) -> pd.DataFrame:
    """nhl: NHL rows (date UTC, home, away; ts optional) in any order. goalie_games: edge tables/goalie_games.csv.
    announced: output of announced_goalies (optional). Everything uses games dated before the row's UTC date."""
    gg = goalie_games.copy()
    gg["day"] = pd.to_datetime(gg.date).map(pd.Timestamp.toordinal)
    names = dict(zip(gg.starter_id.astype(np.int64), gg.starter))
    key = {}
    for i, r in enumerate(gg.itertuples(index=False)):
        key.setdefault((r.team, r.opp), []).append(i)
    gday = gg.day.to_numpy()
    nday = pd.to_datetime(nhl.date).map(pd.Timestamp.toordinal).to_numpy()
    rows = {"h": np.full(len(nhl), -1), "a": np.full(len(nhl), -1)}
    for j, (h, a, dd) in enumerate(zip(nhl.home.to_numpy(), nhl.away.to_numpy(), nday)):
        for side, t, o in (("h", h, a), ("a", a, h)):
            best = None
            for i in key.get((t, o), []):
                dlt = dd - gday[i]
                if 0 <= dlt <= 1 and (best is None or dlt < best[0]):
                    best = (dlt, i)
            if best is not None:
                rows[side][j] = best[1]
    ann = {}
    if announced is not None and len(announced):
        for r in announced.itertuples(index=False):
            if int(getattr(r, "pre_game_ok", 0)) == 1:
                ann[(r.date, r.home, r.away)] = (r.home_ann, r.away_ann)
    sid = gg.starter_id.to_numpy(np.int64)
    fa = gg.fa.to_numpy(float)
    sv = (gg.xga - gg.ga).to_numpy(float)
    lam = np.log(2) / half_life
    S, team_hist, team_goalies = {}, {}, {}

    def q_of(g, day):
        if g not in S:
            return 0.0, 0
        s, w, d0, n = S[g]
        dec = np.exp(-lam * (day - d0))
        return 100.0 * s * dec / (w * dec + prior), n

    cols = [f"{c}_{s}" for c in ("q_act", "q_pred", "q_ann", "q_norm", "new_act", "new_pred", "new_ann", "yday_act",
                                 "yday_ann", "pred_ok", "ann_ok", "ann_is_act", "have") for s in ("h", "a")]
    out = {c: np.full(len(nhl), np.nan) for c in cols}
    order = np.argsort(nday, kind="stable")
    pending, cur = [], None
    dates, homes, aways = nhl.date.to_numpy(), nhl.home.to_numpy(), nhl.away.to_numpy()
    for j in order:
        dd = nday[j]
        if cur is not None and dd != cur:
            for gi_, t_, day_ in pending:
                g = sid[gi_]
                s, w, d0, n = S.get(g, [0.0, 0.0, day_, 0])
                dec = np.exp(-lam * (day_ - d0))
                S[g] = [s * dec + sv[gi_], w * dec + fa[gi_], day_, n + 1]
                team_hist.setdefault(t_, []).append((day_, g))
                team_goalies.setdefault(t_, {})[names.get(g, "")] = g
            pending = []
        cur = dd
        a_pair = ann.get((dates[j], homes[j], aways[j]))
        for side, t, r in (("h", homes[j], rows["h"][j]), ("a", aways[j], rows["a"][j])):
            hist = team_hist.get(t, [])[-20:]
            pred = None
            if hist:
                gs = [g for _, g in hist]
                out["q_norm_" + side][j] = np.mean([q_of(g, dd)[0] for g in gs])
                last10 = [g for _, g in hist[-10:]]
                vals, cnt = np.unique(last10, return_counts=True)
                no1 = vals[np.argmax(cnt)]
                pred = no1
                if hist[-1][0] >= dd - 1 and hist[-1][1] == no1:
                    others = [g for g in gs if g != no1]
                    if others:
                        v2, c2 = np.unique(others, return_counts=True)
                        pred = v2[np.argmax(c2)]
                qp, npd = q_of(pred, dd)
                out["q_pred_" + side][j], out["new_pred_" + side][j] = qp, float(npd < 10)
            else:
                out["q_norm_" + side][j], out["q_pred_" + side][j], out["new_pred_" + side][j] = 0.0, 0.0, 1.0
            # announced starter -> goalie id (team's own earlier goalies first, then any known goalie)
            ag = None
            if a_pair is not None:
                nm = a_pair[0] if side == "h" else a_pair[1]
                cand = team_goalies.get(t, {})
                m = match_goalie(nm, list(cand))
                if m is not None:
                    ag = cand[m]
                else:
                    allc = {names[g]: g for g in S if g in names}
                    m = match_goalie(nm, list(allc))
                    ag = allc[m] if m is not None else (-1 if isinstance(nm, str) and nm else None)
            if ag is not None:
                qa_, na_ = q_of(ag, dd) if ag != -1 else (0.0, 0)
                out["q_ann_" + side][j], out["new_ann_" + side][j], out["ann_ok_" + side][j] = qa_, float(na_ < 10), 1.0
                th = team_hist.get(t, [])
                out["yday_ann_" + side][j] = float(bool(th) and th[-1][0] >= dd - 1 and th[-1][1] == ag)
            else:
                out["q_ann_" + side][j] = out["q_pred_" + side][j]
                out["new_ann_" + side][j] = out["new_pred_" + side][j]
                th = team_hist.get(t, [])
                out["yday_ann_" + side][j] = float(bool(th) and th[-1][0] >= dd - 1 and pred is not None
                                                   and th[-1][1] == pred)
                out["ann_ok_" + side][j] = 0.0
            if r >= 0:
                g = sid[r]
                qa, na = q_of(g, dd)
                out["q_act_" + side][j], out["new_act_" + side][j] = qa, float(na < 10)
                th = team_hist.get(t, [])
                out["yday_act_" + side][j] = float(bool(th) and th[-1][0] >= dd - 1 and th[-1][1] == g)
                out["pred_ok_" + side][j] = float(pred is not None and pred == g)
                out["ann_is_act_" + side][j] = float(ag == g) if ag is not None else np.nan
                out["have_" + side][j] = 1.0
                pending.append((r, t, gday[r]))
            else:
                out["have_" + side][j] = 0.0
    return pd.DataFrame(out, index=nhl.index)


# ------------------------------------------------------------------ loaders for the private tables (no network)
PRIV_TABLES = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/ice_hockey/improve_data/tables")


def load_schedule_features(path: str | None = None) -> pd.DataFrame:
    """Precomputed schedule_features for every row of the results table (row order of tables/games.csv), with
    comp, stage, ts, date, home, away for joining."""
    return pd.read_csv(path or os.path.join(PRIV_TABLES, "schedule_features.csv.gz"))


def load_announced(path: str | None = None) -> pd.DataFrame:
    """announced_goalies() applied to the private NHL.com preview table (2023-10 to 2026-12)."""
    return announced_goalies(pd.read_csv(path or os.path.join(PRIV_TABLES, "nhl_previews.csv")))


def load_goalie_features_ann(path: str | None = None) -> pd.DataFrame:
    """goalie_quality_features() for the edge round's NHL rows (base_inputs.pkl order, 2013-2026) with date, ts,
    home, away; written by eval_goalies.py (half-life 365 d, prior 1,500 attempts as frozen by the edge round)."""
    return pd.read_csv(path or os.path.join(PRIV_TABLES, "goalie_features_ann.csv"))
