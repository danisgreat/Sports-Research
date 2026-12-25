#!/usr/bin/env python3
"""Build the improve_data feature table (private) and the committed state for prediction (research only, 18 Dec 2026).

    OMP_NUM_THREADS=1 python3 build_features.py        # -> tables/feature_table.csv, tables/selection_games.csv,
                                                        #    params/feature_state.json, results/coverage.csv

Every feature for a game uses only information dated before the game (results: game date + 1 day; named selections:
the article's publication time, which must precede the bounce). Columns are described in features.FEATURES.
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import date

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
sys.path[:0] = [HERE, SPORT, os.path.join(SPORT, "best")]
import features as F  # noqa: E402
from common import PRIV0, RES, TAB, venue_coords  # noqa: E402

ALIAS = {"Kuwarna": "Adelaide", "Walyalup": "Fremantle", "Narrm": "Melbourne", "Yartapuulti": "Port Adelaide",
         "Euro-Yroke": "St Kilda", "Waalitj Marawar": "West Coast", "Wurundjeri": "Collingwood", "GWS": "Greater Western Sydney",
         "GWS Giants": "Greater Western Sydney", "Brisbane": "Brisbane Lions", "Gold Coast Suns": "Gold Coast",
         "Sydney Swans": "Sydney", "West Coast Eagles": "West Coast", "Adelaide Crows": "Adelaide", "Geelong Cats": "Geelong",
         "Footscray": "Western Bulldogs", "Kangaroos": "North Melbourne", "Giants": "Greater Western Sydney"}


def canon(x: str) -> str:
    x = re.sub(r"\s+", " ", str(x)).strip()
    import data as D
    x = ALIAS.get(x, x)
    return D.canon(x)


def base_games() -> pd.DataFrame:
    import validate as V
    d, _ = V.load()
    d = d.reset_index(drop=True)
    w = pd.read_csv(os.path.join(PRIV0, "folds", "walk_predictions.csv.gz"))
    assert len(w) == len(d) and (w.home.to_numpy() == d.home.to_numpy()).all()
    d["proj_m"], d["proj_t"] = w.boost_m.to_numpy(float), w.boost_t.to_numpy(float)
    return d


# ----------------------------------------------------------------------------------------------- venue
def venue_features(d: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    V, _ = venue_coords()
    d = d.copy()
    d["vkey"] = [f"{V[v][0]:.3f},{V[v][1]:.3f}" if v in V else v for v in d.venue]
    # relative total residual vs the out-of-time projection where it exists, else vs the league mean
    lm = F.league_relative_total(d)
    exp_t = np.where(np.isfinite(d.proj_t), d.proj_t, lm)
    rel_t = d.total.to_numpy(float) / exp_t - 1.0
    d["venue_total_rel"] = F.shrunk_effects(list(d.vkey), rel_t, d.day.to_numpy(), k=25.0)
    # same-competition version (AFLW grounds score differently from AFL ones; pooled effects hurt AFLW out of time)
    d["venue_total_rel_comp"] = F.shrunk_effects([f"{c}|{v}" for c, v in zip(d.comp, d.vkey)], rel_t, d.day.to_numpy(),
                                                 k=40.0)
    rel_m = (d.margin.to_numpy(float) - np.nan_to_num(d.proj_m)) / exp_t
    rel_m = np.where(np.isfinite(d.proj_m), rel_m, np.nan)
    keys_cm = [f"{c}|{v}" for c, v in zip(d.comp, d.vkey)]
    d["venue_margin_rel"] = F.shrunk_effects(keys_cm, rel_m, d.day.to_numpy(), k=40.0)
    # prior game counts at the ground (both comps), home/away team 3-year familiarity (same comp), usual home ground
    # same-day games do not count each other
    n_prior, usual = [], []
    seen, home_hist = {}, {}
    pend: list = []
    days = d.day.to_numpy()
    for i, (c, h, v) in enumerate(zip(d.comp, d.home, d.vkey)):
        while pend and pend[0][0] < days[i]:
            _, cc, hh_, vv = pend.pop(0)
            seen[vv] = seen.get(vv, 0) + 1
            home_hist.setdefault((cc, hh_), []).append(vv)
        n_prior.append(seen.get(v, 0))
        hh = home_hist.get((c, h), [])
        if hh:
            vals, cnt = np.unique(hh[-20:], return_counts=True)
            usual.append(float(vals[np.argmax(cnt)] == v))
        else:
            usual.append(np.nan)
        pend.append((days[i], c, h, v))
    d["venue_n_prior"] = n_prior
    d["venue_is_home_usual"] = usual
    d["venue_home_n3y_h"], d["venue_home_n3y_a"] = d.fam_h, d.fam_a
    # state as of the end of the table (for prediction): effects including every game
    st_tot = {}
    s_, n_ = {}, {}
    for v, r in zip(d.vkey, rel_t):
        if r == r:
            s_[v] = s_.get(v, 0) + r
            n_[v] = n_.get(v, 0) + 1
    for v in s_:
        st_tot[v] = dict(eff=round(s_[v] / (n_[v] + 25.0), 5), n=int(n_[v]))
    st_comp = {}
    s_, n_ = {}, {}
    for c, v, r in zip(d.comp, d.vkey, rel_t):
        if r == r:
            s_[f"{c}|{v}"] = s_.get(f"{c}|{v}", 0) + r
            n_[f"{c}|{v}"] = n_.get(f"{c}|{v}", 0) + 1
    for v in s_:
        st_comp[v] = dict(eff=round(s_[v] / (n_[v] + 40.0), 5), n=int(n_[v]))
    alias = {name: (f"{V[name][0]:.3f},{V[name][1]:.3f}") for name in V}
    hu = {}
    for (c, h), hh in home_hist.items():
        vals, cnt = np.unique(hh[-20:], return_counts=True)
        hu[f"{c}|{h}"] = str(vals[np.argmax(cnt)])
    return d, dict(venue_total_rel=st_tot, venue_total_rel_comp=st_comp, venue_alias=alias, home_usual=hu)


# ----------------------------------------------------------------------------------------------- umpires
def umpire_features(d: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    m = pd.read_csv(os.path.join(PRIV0, "best", "tables", "match_meta.csv"))
    m["key"] = m.date + "|" + m.home + "|" + m.away
    ump = dict(zip(m.key, m.umpires.fillna("").str.split("|")))
    key = d.date + "|" + d.home + "|" + d.away
    lists = [ump.get(k) if c == "AFL" else None for k, c in zip(key, d.comp)]
    lm = F.league_relative_total(d)
    exp_t = np.where(np.isfinite(d.proj_t), d.proj_t, lm)
    rel_t = d.total.to_numpy(float) / exp_t - 1.0
    ok = np.array([x is not None and len(x) > 0 and x != [""] for x in lists])
    idx = np.where(ok)[0]
    keys = [lists[i] for i in idx]
    eff = F.shrunk_effects(keys, rel_t[idx], d.day.to_numpy()[idx], k=60.0)
    out = np.full(len(d), np.nan)
    out[idx] = eff
    # n known (>= 20 earlier games)
    cnt: dict = {}
    nk = np.full(len(d), np.nan)
    pend: list = []
    days = d.day.to_numpy()
    for j, i in enumerate(idx):
        while pend and pend[0][0] < days[i]:
            _, us = pend.pop(0)
            for u in us:
                cnt[u] = cnt.get(u, 0) + 1
        nk[i] = sum(cnt.get(u, 0) >= 20 for u in keys[j])
        pend.append((days[i], keys[j]))
    d = d.copy()
    d["ump_total_rel"], d["ump_n_known"] = out, nk
    s_, n_ = {}, {}
    for j, i in enumerate(idx):
        if rel_t[i] == rel_t[i]:
            for u in keys[j]:
                s_[u] = s_.get(u, 0) + rel_t[i]
                n_[u] = n_.get(u, 0) + 1
    st = {u: dict(eff=round(s_[u] / (n_[u] + 60.0), 5), n=int(n_[u])) for u in s_}
    return d, dict(ump_total_rel=st)


# ----------------------------------------------------------------------------------------------- selections
def _name_key(team: str, s: str):
    """'M.Chol' / 'Le.Young' / 'Marc Pittonet' -> (team, first-letters, surname-lower)."""
    s = s.strip().strip(".").replace("\xa0", " ")
    s = re.sub(r"\s+", " ", s)
    if "." in s:
        a, b = s.split(".", 1)
        return team, a.strip().lower(), b.strip().lower()
    parts = s.split(" ")
    if len(parts) >= 2:
        return team, parts[0][:1].lower(), " ".join(parts[1:]).lower()
    return team, "", s.lower()


def player_value_lookup():
    """For AFL: (team, initial(s), surname) -> list of (date, value_after) from afltables played games."""
    import info_experiments as IE
    pg = pd.read_csv(os.path.join(PRIV0, "best", "tables", "player_games.csv"))
    pg, hist = IE.player_values(pg)
    pg = pg.sort_values(["player_id", "date"]).reset_index(drop=True)
    nxt = pg.groupby("player_id").value_before.shift(-1)
    cur = IE.current_values(hist)
    pg["value_after"] = nxt.fillna(pg.player_id.map(cur))
    lk: dict = {}
    for team, name, dt, v in zip(pg.team, pg.player, pg.date, pg.value_after):
        parts = str(name).split(" ")
        first, sur = parts[0], " ".join(parts[1:])
        for k in ((team, first[:1].lower(), sur.lower()), (team, first[:2].lower(), sur.lower())):
            lk.setdefault(k, []).append((dt, v))
    for k in lk:
        lk[k].sort()
    return lk


def lookup_value(lk, key, before: str, prior: float = 50.0):
    rows = lk.get(key)
    if not rows:
        return prior, 0
    v = None
    for dt, val in rows:
        if dt < before:
            v = val
        else:
            break
    return (prior, 0) if v is None else (v, 1)


def selection_features(d: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    p = os.path.join(TAB, "selection_changes_raw.csv")
    a = pd.read_csv(os.path.join(TAB, "selection_articles.csv"))
    ch = pd.read_csv(p).fillna({"ins": "", "outs": "", "extra": ""})
    ch["h"] = ch.head_home.map(canon)
    ch["a"] = ch.head_away.map(canon)
    ch["pub"] = pd.to_datetime(ch.published_utc, utc=True)
    g = d[["comp", "date", "home", "away", "start_utc", "venue"]].copy()
    g["st"] = pd.to_datetime(g.start_utc, utc=True)
    g = g[g.date >= "2020-01-01"]
    gi = {}
    for i, r in g.iterrows():
        gi.setdefault((r.home, r.away), []).append((r.st, i))
    rows = []
    for _, r in ch.iterrows():
        cands = gi.get((r.h, r.a), [])
        best = None
        for st, i in cands:
            if st is pd.NaT or pd.isna(st):
                continue
            dh = (st - r.pub).total_seconds() / 3600
            if -0.1 < dh < 24 * 9 and (best is None or dh < best[0]):
                best = (dh, i)
        if best is None:
            continue
        rows.append(dict(gidx=best[1], hours_before=best[0], **r.to_dict()))
    m = pd.DataFrame(rows)
    if m.empty:
        return d, m
    lk = player_value_lookup()
    vin, vout, nfound, ntot = [], [], [], []
    for _, r in m.iterrows():
        team = r.h if r.side == "home" else r.a
        gdate = d.date.iat[int(r.gidx)]
        comp = d.comp.iat[int(r.gidx)]
        si, so, nf, nt = 0.0, 0.0, 0, 0
        if comp == "AFL":
            for nm in [x for x in str(r.ins).split(";") if x.strip()]:
                v, f = lookup_value(lk, _name_key(team, nm), gdate)
                si += v; nf += f; nt += 1
            for nm in [x for x in str(r.outs).split(";") if x.strip()]:
                nm = re.sub(r"\(.*?\)", "", nm)
                v, f = lookup_value(lk, _name_key(team, nm), gdate)
                so += v; nf += f; nt += 1
            vin.append(si); vout.append(so)
        else:
            vin.append(np.nan); vout.append(np.nan)
        nfound.append(nf); ntot.append(nt)
    m["val_in"], m["val_out"], m["names_found"], m["names_total"] = vin, vout, nfound, ntot
    m["val_net"] = m.val_in - m.val_out
    m["n_new"] = [len([x for x in re.findall(r"new=([^;]*)", str(e)) for x in x.split(",") if x.strip()]) for e in m.extra]
    m.to_csv(os.path.join(TAB, "selection_games.csv"), index=False)
    # per game: earliest 'teams' article (Thursday sheet) per side; late articles counted separately
    d = d.copy()
    for c in ("sel_pub_hours_before", "sel_n_in_h", "sel_n_in_a", "sel_n_out_inj_h", "sel_n_out_inj_a", "sel_n_out_omit_h",
              "sel_n_out_omit_a", "sel_val_net_h", "sel_val_net_a", "sel_val_net_diff", "sel_n_changes_diff", "sel_late_changes",
              "sel_n_new_h", "sel_n_new_a", "sel_n_named_h", "sel_n_named_a"):
        d[c] = np.nan
    tm = m[m.kind == "teams"].sort_values("hours_before", ascending=False)
    for gidx, gg in tm.groupby("gidx"):
        hh = gg[gg.side == "home"].head(1)
        aa = gg[gg.side == "away"].head(1)
        if hh.empty or aa.empty:
            continue
        hh, aa = hh.iloc[0], aa.iloc[0]
        d.at[gidx, "sel_pub_hours_before"] = max(hh.hours_before, aa.hours_before)
        d.at[gidx, "sel_n_in_h"], d.at[gidx, "sel_n_in_a"] = hh.n_in, aa.n_in
        d.at[gidx, "sel_n_out_inj_h"], d.at[gidx, "sel_n_out_inj_a"] = hh.n_out_injury, aa.n_out_injury
        d.at[gidx, "sel_n_out_omit_h"], d.at[gidx, "sel_n_out_omit_a"] = hh.n_out_omitted, aa.n_out_omitted
        d.at[gidx, "sel_val_net_h"], d.at[gidx, "sel_val_net_a"] = hh.val_net, aa.val_net
        d.at[gidx, "sel_val_net_diff"] = hh.val_net - aa.val_net
        d.at[gidx, "sel_n_changes_diff"] = (hh.n_in + hh.n_out) / 2 - (aa.n_in + aa.n_out) / 2
        d.at[gidx, "sel_n_new_h"], d.at[gidx, "sel_n_new_a"] = hh.n_new, aa.n_new
        if "n_named" in hh and hh.n_named > 0 and aa.n_named > 0:
            d.at[gidx, "sel_n_named_h"], d.at[gidx, "sel_n_named_a"] = hh.n_named, aa.n_named
    lt = m[m.kind == "late"]
    for gidx, gg in lt.groupby("gidx"):
        d.at[gidx, "sel_late_changes"] = float((gg.n_in + gg.n_out).sum() / 2)
    return d, m


# ----------------------------------------------------------------------------------------------- weather
def weather_features(d: pd.DataFrame) -> pd.DataFrame:
    d = d.copy()
    d["wx_rain"], d["wx_wind"], d["wx_source"] = np.nan, np.nan, ""
    wp = os.path.join(PRIV0, "best", "tables", "weather_games.csv")
    if not os.path.exists(wp):
        return d
    w = pd.read_csv(wp).drop_duplicates(["date", "home", "away"])
    w["key"] = w.date + "|" + w.home + "|" + w.away
    key = d.date + "|" + d.home + "|" + d.away
    rain = key.map(w.set_index("key").obs_rain)
    wind = key.map(w.set_index("key").obs_wind)
    roof = key.map(w.set_index("key").roofed).fillna(0) > 0
    d["wx_rain"] = np.where(roof, 0.0, rain)
    d["wx_wind"] = np.where(roof, 0.0, wind)
    d.loc[rain.notna().to_numpy(), "wx_source"] = "obs"
    return d


def weather_forecast_features(d: pd.DataFrame) -> pd.DataFrame:
    """Open-Meteo previous-runs forecasts (2024 on): rain/wind over the 3 hours from the bounce as forecast by the run
    made about 1 day (fc1) and 0-1 day (fc0, the latest run before the hour) earlier. Roofed ground -> 0."""
    d = d.copy()
    for c in ("wxfc1_rain", "wxfc1_wind", "wxfc0_rain", "wxfc0_wind", "wxfc2_rain"):
        d[c] = np.nan
    p = os.path.join(TAB, "weather_forecast_games.csv")
    if not os.path.exists(p):
        return d
    w = pd.read_csv(p).drop_duplicates(["date", "home", "away"])
    w["key"] = w.date + "|" + w.home + "|" + w.away
    w = w.set_index("key")
    key = d.date + "|" + d.home + "|" + d.away
    roof = key.map(w.roofed).fillna(0).to_numpy() > 0
    for src, dst in (("fc1_rain", "wxfc1_rain"), ("fc1_wind", "wxfc1_wind"), ("fc0_rain", "wxfc0_rain"),
                     ("fc0_wind", "wxfc0_wind"), ("fc2_rain", "wxfc2_rain")):
        if src in w:
            v = key.map(w[src]).to_numpy(float)
            d[dst] = np.where(roof & np.isfinite(v), 0.0, v)
    return d


def main():
    d = base_games()
    d, st_v = venue_features(d)
    d, st_u = umpire_features(d)
    d = weather_features(d)
    d = weather_forecast_features(d)
    if os.path.exists(os.path.join(TAB, "selection_changes_raw.csv")):
        d, m = selection_features(d)
    cols = ["comp", "date", "start_utc", "home", "away", "venue", "year", "margin", "total", "proj_m", "proj_t", "vkey"] + \
        [c for c in F.FEATURES if c in d]
    out = d[d.year >= 2012][cols]
    os.makedirs(TAB, exist_ok=True)
    out.to_csv(os.path.join(TAB, "feature_table.csv"), index=False)
    state = dict(as_of=str(d.date.max()), note="effects include every game in the private table up to as_of",
                 **st_v, **st_u)
    os.makedirs(os.path.join(HERE, "params"), exist_ok=True)
    json.dump(state, open(os.path.join(HERE, "params", "feature_state.json"), "w"), separators=(",", ":"))
    # coverage
    cov = []
    for comp in ("AFL", "AFLW"):
        for y in range(2016, 2027):
            g = out[(out.comp == comp) & (out.year == y)]
            if g.empty:
                continue
            row = dict(comp=comp, year=y, games=len(g))
            for c in ("venue_total_rel", "venue_total_rel_comp", "ump_total_rel", "sel_n_in_h", "sel_val_net_diff",
                      "sel_n_named_h", "sel_late_changes", "wx_rain", "wxfc1_rain"):
                if c in g:
                    row[c + "_n"] = int(g[c].notna().sum())
            cov.append(row)
    os.makedirs(RES, exist_ok=True)
    pd.DataFrame(cov).to_csv(os.path.join(RES, "coverage.csv"), index=False)
    print(pd.DataFrame(cov).to_string())


if __name__ == "__main__":
    main()
