"""Beat-the-book round for MLB (18 December 2026): pre-game information the score history does not contain,
tested against OPENING and closing prices, with closing-line value (CLV).

Usage (from this folder; OMP_NUM_THREADS=1):
    python3 edge.py features   # Retrosheet season CSVs -> pre-game feature table (private edge/features.parquet)
    python3 edge.py lines      # opening + closing moneylines and totals (SBR 2010-21, mirror 2022-Aug 2025, ESPN after)
    python3 edge.py fit        # walk-forward residual models on top of the 17 Dec ratings model (v1 -> v2 means)
    python3 edge.py probs      # per-game score distributions for v1 and v2 (private)
    python3 edge.py dev        # betting rules on development years only (<= 2022), multiple-comparison count
    python3 edge.py test       # frozen rule(s) once on 2023-01-01 .. 2026-12-15; writes results/edge_*.csv

Owner rule: bookmaker lines/prices are for EVALUATION only. No line or price enters any feature, fit or model choice;
the residual model is fitted on runs only. Prices are used to score betting rules (development years to choose the
rule, test years once).

Pre-game timing of each field (what an owner could know before first pitch):
  starting pitchers   announced the day before (probable pitchers); Retrosheet actual starters stand in for them.
  bullpen fatigue     relief outs / batters faced in the previous 1-3 days: finished box scores, known before the game.
  lineup strength     batting orders are posted 2-4 hours before first pitch (AFTER the opening line, before close);
                      player rates use only games on earlier dates.
  weather             Retrosheet records temperature, wind speed and wind direction relative to the park (to/from CF,
                      LF, RF, crosswinds, dome) AT FIRST PITCH. A forecast a few hours earlier is close but not equal:
                      this is an upper bound on what a forecast would give (stated in REPORT_EDGE.md).
  home-plate umpire   crews and the HP rotation are public before the game; the umpire's effect uses only his
                      games on earlier dates (residual runs vs the out-of-time model, shrunk).
"""

from __future__ import annotations

import io
import json
import os
import sys
import time
import zipfile
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BB = HERE.parent
sys.path.insert(0, str(BB))
PRIV0 = Path.home() / "sports_private_data/model_boost_2026_12_17/baseball"
PRIV = PRIV0 / "edge"
RES = HERE / "results"
RAWRS = PRIV0 / "raw/retrosheet"
CRAW = PRIV0 / "closing/raw"
RNG = np.random.default_rng(20261218)
DEV_END = "2022-12-31"
TEST_START, TEST_END = "2023-01-01", "2026-12-15"
STAGES = {"regular", "wildcard", "divisionseries", "lcs", "worldseries"}

WIND = {"tocf": 1.0, "tolf": 0.7, "torf": 0.7, "fromcf": -1.0, "fromlf": -0.7, "fromrf": -0.7, "ltor": 0.0, "rtol": 0.0}


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ===================================================================================================== features
def _read(z, y, name):
    with zipfile.ZipFile(z) as f:
        return pd.read_csv(io.BytesIO(f.read(f"{y}{name}.csv")), low_memory=False)


def _ew_before(t, x, tau):
    """For one player's chronological rows: exponentially decayed sum of x over rows strictly before each row's day.
    Rows on the same day are excluded together (t in days)."""
    w = np.exp((t - t.max()) / tau)
    cs = np.cumsum(x * w)
    # index of the last row with day < t_i
    first_same = np.searchsorted(t, t, side="left")
    prev = np.where(first_same > 0, cs[np.maximum(first_same - 1, 0)], 0.0)
    return prev / w


def features():
    t0 = time.time()
    gis, pis, bas, tss = [], [], [], []
    for z in sorted(RAWRS.glob("*csvs.zip")):
        y = int(z.name[:4])
        if y < 2008:
            continue
        gi = _read(z, y, "gameinfo")
        gi = gi.loc[gi.gametype.isin(STAGES)]
        gis.append(gi[["gid", "visteam", "hometeam", "site", "date", "number", "starttime", "daynight", "sky",
                       "temp", "winddir", "windspeed", "umphome", "season"]])
        pi = _read(z, y, "pitching")
        pi = pi.loc[pi.gid.isin(gi.gid)]
        pis.append(pi[["gid", "id", "team", "p_ipouts", "p_bfp", "p_gs", "date", "number", "vishome"]])
        ba = _read(z, y, "batting")
        ba = ba.loc[ba.gid.isin(gi.gid) & ba.stattype.eq("value")]
        bas.append(ba[["gid", "id", "b_pa", "b_h", "b_d", "b_t", "b_hr", "b_w", "b_iw", "b_hbp", "date"]])
        ts = _read(z, y, "teamstats")
        ts = ts.loc[ts.gid.isin(gi.gid)]
        if "stattype" in ts:
            ts = ts.loc[ts.stattype.eq("value")]
        tss.append(ts[["gid", "team"] + [f"start_l{i}" for i in range(1, 10)]].drop_duplicates(["gid", "team"]))
        log("read", y, round(time.time() - t0))
    gi = pd.concat(gis, ignore_index=True)
    pi = pd.concat(pis, ignore_index=True)
    ba = pd.concat(bas, ignore_index=True)
    ts = pd.concat(tss, ignore_index=True)
    gi["dt"] = pd.to_datetime(gi.date.astype(str))
    gi["day"] = (gi.dt - pd.Timestamp("2000-01-01")).dt.days
    gi["number"] = gi.number.fillna(0).astype(int)

    # ---- weather at first pitch (park-relative wind) and dome
    dome = gi.sky.eq("dome").to_numpy()
    comp = gi.winddir.map(WIND).fillna(0.0).to_numpy()
    spd = pd.to_numeric(gi.windspeed, errors="coerce").clip(lower=0).fillna(0).to_numpy()
    temp = pd.to_numeric(gi.temp, errors="coerce").to_numpy()
    temp = np.where((temp <= 0) | ~np.isfinite(temp), np.nan, temp)
    F = pd.DataFrame({"rs_gid": gi.gid, "season": gi.season.astype(int), "date": gi.dt.dt.strftime("%Y-%m-%d"),
                      "number": gi.number, "home_code": gi.hometeam, "away_code": gi.visteam, "site": gi.site,
                      "umphome": gi.umphome.fillna("unknown"), "night": gi.daynight.eq("night").astype(float),
                      "dome": dome.astype(float)})
    F["temp_f"] = np.where(dome, 72.0, temp)
    F["temp_known"] = np.isfinite(F.temp_f).astype(float)
    F["temp_f"] = F.temp_f.fillna(72.0)
    F["wind_out"] = np.where(dome, 0.0, np.clip(comp, 0, None) * spd)
    F["wind_in"] = np.where(dome, 0.0, np.clip(-comp, 0, None) * spd)
    F["wind_cross"] = np.where(dome | (comp != 0) | ~gi.winddir.isin(["ltor", "rtol"]).to_numpy(), 0.0, spd)

    # ---- bullpen fatigue: relief outs and batters faced by each team in the previous 1-3 days
    rel = pi.loc[pi.p_gs.ne(1)].copy()
    rel["dt"] = pd.to_datetime(rel.date.astype(str))
    rel["number"] = rel.number.fillna(0).astype(int)
    tg = rel.groupby(["team", "dt", "number"], as_index=False).agg(outs=("p_ipouts", "sum"), bf=("p_bfp", "sum"),
                                                                   n_rel=("id", "nunique"))
    td = tg.groupby(["team", "dt"], as_index=False).agg(outs=("outs", "sum"), bf=("bf", "sum"), n_rel=("n_rel", "sum"))
    # relievers who pitched on each of the previous two days ("back-to-back" arms unavailable today)
    rd = rel.groupby(["team", "id", "dt"], as_index=False).p_ipouts.sum()
    for side, code in (("h", "home_code"), ("a", "away_code")):
        key = pd.DataFrame({"team": F[code], "dt": gi.dt, "number": F.number})
        for k in (1, 2, 3):
            m = key.assign(dt=key.dt - pd.Timedelta(days=k)).merge(td, on=["team", "dt"], how="left")
            F[f"{side}_pen_outs_d{k}"] = m.outs.fillna(0).to_numpy()
            F[f"{side}_pen_bf_d{k}"] = m.bf.fillna(0).to_numpy()
        # same-day earlier game (game 2 of a doubleheader)
        m = key.merge(tg.rename(columns={"number": "n0"}), on=["team", "dt"], how="left")
        m = m.loc[m.n0.notna() & (m.n0 < m.number)]
        same = m.groupby(level=0).outs.sum() if len(m) else pd.Series(dtype=float)
        F[f"{side}_pen_outs_d0"] = same.reindex(range(len(F))).fillna(0).to_numpy()
        F[f"{side}_pen_outs3"] = F[[f"{side}_pen_outs_d{k}" for k in (0, 1, 2, 3)]].sum(axis=1)
        # arms that pitched both of the previous two days
        y1 =key.reset_index().assign(dt=lambda x: x.dt - pd.Timedelta(days=1)).merge(rd, on=["team", "dt"])
        y2 = key.reset_index().assign(dt=lambda x: x.dt - pd.Timedelta(days=2)).merge(rd, on=["team", "dt"])
        b2b = y1.merge(y2[["index", "id"]], on=["index", "id"]).groupby("index").id.nunique()
        F[f"{side}_pen_b2b"] = b2b.reindex(range(len(F))).fillna(0).to_numpy()
    log("bullpen done", round(time.time() - t0))

    # ---- lineup strength: starting nine's lagged wOBA-type rate (players' games on earlier dates only)
    ba["dt"] = pd.to_datetime(ba.date.astype(str))
    ba["day"] = (ba.dt - pd.Timestamp("2000-01-01")).dt.days
    one = ba.b_h - ba.b_d - ba.b_t - ba.b_hr
    ba["num"] = (0.69 * (ba.b_w - ba.b_iw.fillna(0)) + 0.72 * ba.b_hbp.fillna(0) + 0.89 * one + 1.27 * ba.b_d
                 + 1.62 * ba.b_t + 2.10 * ba.b_hr)
    ba["pa"] = ba.b_pa.astype(float)
    pd_ = ba.groupby(["id", "day"], as_index=False)[["num", "pa"]].sum().sort_values(["id", "day"])
    tau = 365.0
    num_b = np.empty(len(pd_))
    pa_b = np.empty(len(pd_))
    ids = pd_.id.to_numpy()
    starts = np.r_[0, np.flatnonzero(ids[1:] != ids[:-1]) + 1, len(ids)]
    t_all, n_all, p_all = pd_.day.to_numpy(float), pd_.num.to_numpy(float), pd_.pa.to_numpy(float)
    for a, b in zip(starts[:-1], starts[1:]):
        t = t_all[a:b]
        num_b[a:b] = _ew_before(t, n_all[a:b], tau)
        pa_b[a:b] = _ew_before(t, p_all[a:b], tau)
    LG, PRIOR = 0.315, 220.0
    pd_["woba"] = (num_b + LG * 0.92 * PRIOR) / (pa_b + PRIOR)  # unknown/rookie bats regress to slightly below average
    pd_["pa_hist"] = pa_b
    # attach each lineup slot's rate as of that game day (player's own row on that day exists: he played)
    lu = ts.melt(id_vars=["gid", "team"], value_vars=[f"start_l{i}" for i in range(1, 10)], value_name="id")
    lu = lu.merge(gi[["gid", "day"]], on="gid").merge(pd_[["id", "day", "woba"]], on=["id", "day"], how="left")
    lu["woba"] = lu.woba.fillna(LG * 0.92)
    lw = lu.groupby(["gid", "team"]).woba.mean().rename("lineup").reset_index()
    lw = lw.merge(gi[["gid", "dt", "number"]], on="gid").sort_values(["team", "dt", "number"])
    # deviation from the team's own previous 15 lineups (rest days, injuries, call-ups)
    lw["ref"] = lw.groupby("team").lineup.transform(lambda s: s.shift(1).rolling(15, min_periods=3).mean())
    lw["lineup_dev"] = (lw.lineup - lw.ref).fillna(0.0)
    for side, code in (("h", "home_code"), ("a", "away_code")):
        m = F[["rs_gid", code]].rename(columns={"rs_gid": "gid", code: "team"}).merge(
            lw[["gid", "team", "lineup", "lineup_dev"]], on=["gid", "team"], how="left")
        F[f"{side}_lineup"] = m.lineup.to_numpy()
        F[f"{side}_lineup_dev"] = m.lineup_dev.fillna(0).to_numpy()
    log("lineups done", round(time.time() - t0))
    F["gid"] = "rs:" + F.rs_gid
    PRIV.mkdir(parents=True, exist_ok=True)
    F.to_parquet(PRIV / "features.parquet", index=False)
    log("features", F.shape)
    return F


# ===================================================================================================== lines
def _num(x):
    try:
        v = float(x)
        return v if np.isfinite(v) else np.nan
    except (TypeError, ValueError):
        return np.nan


def parse_sbr_oc():
    rows = []
    for y in range(2010, 2022):
        p = CRAW / f"sbr_mlb_{y}.xlsx"
        if not p.exists():
            continue
        x = pd.read_excel(p).reset_index(drop=True)
        cols = list(x.columns)
        norm = [str(c).replace(" ", "").lower() for c in cols]
        io_, ic = cols.index("Open"), cols.index("Close")
        oou, cou = cols[norm.index("openou")], cols[norm.index("closeou")]
        oou_px, cou_px = cols[cols.index(oou) + 1], cols[cols.index(cou) + 1]
        i = 0
        while i + 1 < len(x):
            v, h = x.iloc[i], x.iloc[i + 1]
            if str(v.VH).strip() != "V" or str(h.VH).strip() not in ("H", "N"):
                i += 1
                continue
            md = int(v.Date)
            try:
                dt = date(y, md // 100, md % 100)
            except ValueError:
                i += 2
                continue
            rows.append({"source": "sbr", "season": y, "date": dt.isoformat(), "home_raw": h.Team, "away_raw": v.Team,
                         "src_hs": _num(h.Final), "src_as": _num(v.Final),
                         "home_pitcher": str(h.Pitcher), "away_pitcher": str(v.Pitcher),
                         "ml_home_o": _num(h.iloc[io_]), "ml_away_o": _num(v.iloc[io_]),
                         "ml_home": _num(h.iloc[ic]), "ml_away": _num(v.iloc[ic]),
                         "total_o": _num(v[oou]) if _num(v[oou]) == _num(h[oou]) else np.nan,
                         "over_px_o": _num(v[oou_px]), "under_px_o": _num(h[oou_px]),
                         "total": _num(v[cou]) if _num(v[cou]) == _num(h[cou]) else np.nan,
                         "over_px": _num(v[cou_px]), "under_px": _num(h[cou_px]), "book": "sbr"})
            i += 2
    return pd.DataFrame(rows)


def parse_mirror_oc():
    import closing as C
    p = CRAW / "mirror_arnavsaraogi/mlb_odds_dataset.json"
    j = json.loads(p.read_text())
    rows = []
    for dkey, games in j.items():
        if dkey < "2022-01-01":
            continue
        for g in games:
            gv, od = g["gameView"], g.get("odds", {})
            if not str(gv.get("gameStatusText", "")).startswith("Final"):
                continue
            ml = C._pick_book(od.get("moneyline", []) or [])
            book = ml["sportsbook"] if ml else None
            tt = od.get("totals", []) or []
            tb = next((b for b in tt if b["sportsbook"] == book and b.get("currentLine")), None) or C._pick_book(tt)
            r = {"source": "mirror_sbr_scrape", "season": int(dkey[:4]), "date": dkey, "start_utc": gv.get("startDate"),
                 "home_raw": gv["homeTeam"]["fullName"], "away_raw": gv["awayTeam"]["fullName"],
                 "src_hs": _num(gv.get("homeTeamScore")), "src_as": _num(gv.get("awayTeamScore")), "book": book}
            cl, ol = (ml or {}).get("currentLine") or {}, (ml or {}).get("openingLine") or {}
            r.update(ml_home=_num(cl.get("homeOdds")), ml_away=_num(cl.get("awayOdds")),
                     ml_home_o=_num(ol.get("homeOdds")), ml_away_o=_num(ol.get("awayOdds")))
            cl, ol = (tb or {}).get("currentLine") or {}, (tb or {}).get("openingLine") or {}
            r.update(total=_num(cl.get("total")), over_px=_num(cl.get("overOdds")), under_px=_num(cl.get("underOdds")),
                     total_o=_num(ol.get("total")), over_px_o=_num(ol.get("overOdds")),
                     under_px_o=_num(ol.get("underOdds")), book_total=(tb or {}).get("sportsbook"))
            rows.append(r)
    return pd.DataFrame(rows)


def parse_espn_oc():
    import closing as C
    from datetime import datetime, timedelta
    p = CRAW / "espn_core_odds.jsonl"
    rows = []
    seen = set()
    for line in p.open():
        e = json.loads(line)
        if e.get("event") in seen:
            continue
        it = next((x for x in e.get("odds", []) if x.get("close") and x.get("open")), None)
        if it is None:
            continue
        seen.add(e.get("event"))
        st = datetime.fromisoformat(e["start"].replace("Z", "+00:00")) if e.get("start") else None
        local = (st - timedelta(hours=7)).date().isoformat() if st else None
        c, o = it.get("close") or {}, it.get("open") or {}
        hc, ac, ho, ao = (it.get(k) or {} for k in ("home_close", "away_close", "home_open", "away_open"))
        rows.append({"source": "espn_core", "season": int(local[:4]) if local else None, "date": local,
                     "start_utc": e.get("start"), "home_raw": e["home"]["name"], "away_raw": e["away"]["name"],
                     "src_hs": _num(e["home"]["score"]), "src_as": _num(e["away"]["score"]), "book": it.get("provider"),
                     "ml_home": C._am(hc.get("moneyLine")), "ml_away": C._am(ac.get("moneyLine")),
                     "ml_home_o": C._am(ho.get("moneyLine")), "ml_away_o": C._am(ao.get("moneyLine")),
                     "total": C._am(c.get("total")), "over_px": C._am(c.get("over")), "under_px": C._am(c.get("under")),
                     "total_o": C._am(o.get("total")), "over_px_o": C._am(o.get("over")),
                     "under_px_o": C._am(o.get("under"))})
    return pd.DataFrame(rows)


def american_to_dec(a):
    a = np.asarray(a, float)
    with np.errstate(all="ignore"):
        return np.where(a > 0, 1 + a / 100, np.where(a < 0, 1 + 100 / np.abs(a), np.nan))


def _clean_pair(L, a, b, lo=0.0, hi=0.12):
    for c in (a, b):
        v = L[c].to_numpy(float)
        L[c] = np.where((np.abs(v) >= 100) & (np.abs(v) <= 1000), v, np.nan)
    with np.errstate(all="ignore"):
        ov = 1 / american_to_dec(L[a]) + 1 / american_to_dec(L[b]) - 1
    bad = ~((ov >= lo) & (ov <= hi))
    L.loc[bad, [a, b]] = np.nan


def lines():
    import closing as C
    s, m = parse_sbr_oc(), parse_mirror_oc()
    e = parse_espn_oc() if (CRAW / "espn_core_odds.jsonl").exists() else pd.DataFrame()
    if len(e):
        e = e.loc[e.date.ge("2025-08-17")]
    m = m.loc[m.date.le("2025-08-16")]
    L = pd.concat([x for x in (s, m, e) if len(x)], ignore_index=True)
    L["home"], L["away"] = L.home_raw.map(C.canon), L.away_raw.map(C.canon)
    for a, b in (("ml_home", "ml_away"), ("ml_home_o", "ml_away_o"), ("over_px", "under_px"),
                 ("over_px_o", "under_px_o")):
        _clean_pair(L, a, b)
    for t, pa, pb in (("total", "over_px", "under_px"), ("total_o", "over_px_o", "under_px_o")):
        L.loc[~L[t].between(4.5, 16), [t, pa, pb]] = np.nan
    # in-play guard for scraped "current" lines (same rule family as closing.py): close far from the open => drop close
    with np.errstate(all="ignore"):
        po = 1 / american_to_dec(L.ml_home_o) / (1 / american_to_dec(L.ml_home_o) + 1 / american_to_dec(L.ml_away_o))
        pc = 1 / american_to_dec(L.ml_home) / (1 / american_to_dec(L.ml_home) + 1 / american_to_dec(L.ml_away))
    sus = L.source.ne("sbr") & ((np.abs(pc - po) > 0.15) | (L.total - L.total_o).abs().gt(1.5))
    L["suspected_live"] = sus.to_numpy()
    # rl columns so closing.join_games works unchanged
    J, _ = C.join_games(L.assign(rl_home=np.nan))
    J = J.loc[J.score_ok | J.src_hs.isna()]
    keep = ["gid", "source", "season", "date", "book", "home_pitcher", "away_pitcher", "suspected_live", "swapped",
            "ml_home_o", "ml_away_o", "ml_home", "ml_away", "total_o", "over_px_o", "under_px_o", "total", "over_px",
            "under_px", "start_utc"]
    J = J[[c for c in keep if c in J.columns]].copy()
    # a swapped listing (neutral site) flips home/away prices
    sw = J.swapped.astype(bool).to_numpy()
    for a, b in (("ml_home", "ml_away"), ("ml_home_o", "ml_away_o")):
        A, B = J[a].to_numpy().copy(), J[b].to_numpy().copy()
        J[a], J[b] = np.where(sw, B, A), np.where(sw, A, B)
    J.to_parquet(PRIV / "lines_oc.parquet", index=False)
    log("lines", len(L), "joined", len(J), J.groupby("source").size().to_dict())
    return J


# ===================================================================================================== residual model
def base_table():
    """MLB games 2010-2026 with the 17 Dec out-of-time means (walk-forward folds) and the pre-game features."""
    import validate as V
    d, st = V.load()
    g = d.loc[d.comp.eq("MLB") & d.season.ge(2010)].copy()
    f1 = pd.read_parquet(PRIV0 / "work/folds_final.parquet", columns=["gid", "comp", "season", "lam_h", "lam_a"])
    f2 = pd.read_parquet(PRIV0 / "work/folds_closing_extra.parquet", columns=["gid", "comp", "season", "lam_h", "lam_a"])
    fo = pd.concat([f1.loc[f1.comp.eq("MLB")], f2.loc[f2.comp.eq("MLB") & f2.season.eq(2010)]]).drop_duplicates("gid")
    g = g.merge(fo[["gid", "lam_h", "lam_a"]], on="gid", how="inner")
    F = pd.read_parquet(PRIV / "features.parquet")
    g = g.merge(F.drop(columns=["season", "date"]), on="gid", how="inner")
    g = g.sort_values(["date", "gid"]).reset_index(drop=True)
    # umpire effect: shrunk mean of (regulation runs - out-of-time expectation) in his games on EARLIER dates
    g["exp_tot"] = g.lam_h * g.exp_h + g.lam_a * g.exp_a
    g["res_tot"] = (g.yh + g.ya) - g.exp_tot
    g["res_k"] = (g.ya - g.lam_a * g.exp_a)  # placeholder (unused)
    for k in (100, 300):
        g[f"ump_eff_k{k}"] = 0.0
    day = pd.to_datetime(g.date)
    for u, h in g.groupby("umphome"):
        if u == "unknown":
            continue
        dd = day.loc[h.index].to_numpy()
        r = h.res_tot.to_numpy()
        cs = np.cumsum(r)
        first = np.searchsorted(dd, dd, side="left")
        s_before = np.where(first > 0, cs[np.maximum(first - 1, 0)], 0.0)
        n_before = first.astype(float)
        for k in (100, 300):
            g.loc[h.index, f"ump_eff_k{k}"] = s_before / (n_before + k)
    return g


FEATS = {
    # name: function(table, side) -> array; side 'h' = home batting (fielded by away), 'a' = away batting
    "temp": lambda g, s: (g.temp_f.to_numpy() - 72) / 10,
    "wind_out": lambda g, s: g.wind_out.to_numpy() / 10,
    "wind_in": lambda g, s: g.wind_in.to_numpy() / 10,
    "dome": lambda g, s: g.dome.to_numpy(),
    "night": lambda g, s: g.night.to_numpy(),
    "ump": lambda g, s: g.ump_eff_k300.to_numpy() / 8.8,
    "opp_pen3": lambda g, s: g[("a" if s == "h" else "h") + "_pen_outs3"].to_numpy() / 27,
    "opp_pen1": lambda g, s: g[("a" if s == "h" else "h") + "_pen_outs_d1"].to_numpy() / 27,
    "opp_b2b": lambda g, s: g[("a" if s == "h" else "h") + "_pen_b2b"].to_numpy() / 3,
    "lineup_dev": lambda g, s: g[s + "_lineup_dev"].to_numpy() * 10,
    "opp_lineup_dev": lambda g, s: g[("a" if s == "h" else "h") + "_lineup_dev"].to_numpy() * 10,
}
SETS = {
    "pregame_no_lineup": ["temp", "wind_out", "wind_in", "dome", "night", "ump", "opp_pen3", "opp_pen1", "opp_b2b"],
    "pregame_all": ["temp", "wind_out", "wind_in", "dome", "night", "ump", "opp_pen3", "opp_pen1", "opp_b2b",
                    "lineup_dev"],
    "weather_only": ["temp", "wind_out", "wind_in", "dome"],
    # knowable the day before (opening-line time): day-before temperature forecast, roof, day/night, umpire, bullpen
    "open_safe": ["temp", "dome", "night", "ump", "opp_pen3", "opp_pen1", "opp_b2b"],
}


def long_rows(g, feats):
    X, y, mu, gi, side = [], [], [], [], []
    for s in ("h", "a"):
        X.append(np.column_stack([FEATS[f](g, s) for f in feats]))
        y.append((g.yh if s == "h" else g.ya).to_numpy(float))
        mu.append((g.lam_h * g.exp_h if s == "h" else g.lam_a * g.exp_a).to_numpy(float))
        gi.append(np.arange(len(g)))
        side.append(np.full(len(g), s))
    return np.vstack(X), np.concatenate(y), np.concatenate(mu), np.concatenate(gi), np.concatenate(side)


def poisson_offset_fit(X, y, mu0, l2=1.0, iters=40):
    """Poisson GLM log E[y] = log(mu0) + b0 + X b, ridge l2 on b (not b0), IRLS."""
    Z = np.column_stack([np.ones(len(X)), X])
    b = np.zeros(Z.shape[1])
    P = np.eye(Z.shape[1]) * l2
    P[0, 0] = 0
    for _ in range(iters):
        m = mu0 * np.exp(Z @ b)
        H = Z.T @ (Z * m[:, None]) + P
        gr = Z.T @ (y - m) - P @ b
        st = np.linalg.solve(H, gr)
        b += st
        if np.abs(st).max() < 1e-9:
            break
    m = mu0 * np.exp(Z @ b)
    H = Z.T @ (Z * m[:, None]) + P
    se = np.sqrt(np.diag(np.linalg.inv(H)))
    return b, se


def pdev(y, m):
    with np.errstate(all="ignore"):
        t = np.where(y > 0, y * np.log(y / m), 0.0)
    return 2 * (t - (y - m))


def fit(models=("glm:pregame_no_lineup", "glm:pregame_all", "glm:weather_only", "gbm:pregame_all", "glm:open_safe")):
    """Walk-forward: for each season Y (2014-2026) fit on MLB regular+post seasons 2011..Y-1, predict Y.
    Development comparison uses Y <= 2022 only. Returns multipliers per game for each model."""
    g = base_table()
    fcp = PRIV / "forecast_temp.parquet"
    g_fc = None
    if fcp.exists():  # same rows with the day-before forecast temperature in place of the first-pitch reading
        fc = g[["gid"]].merge(pd.read_parquet(fcp), on="gid", how="left").temp_fc.to_numpy()
        g_fc = g.copy()
        g_fc["temp_f"] = fc
    out = {"gid": g.gid.to_numpy()}
    coef_rows = []
    for spec in models:
        kind, fs = spec.split(":")
        feats = SETS[fs]
        X, y, mu, gi, side = long_rows(g, feats)
        seas = np.concatenate([g.season.to_numpy()] * 2)
        mult = np.full(len(y), np.nan)
        for Y in range(2014, 2027):
            tr = (seas >= 2011) & (seas < Y) & (seas != 2020)
            te = seas == Y
            if kind == "glm":
                b, se = poisson_offset_fit(X[tr], y[tr], mu[tr])
                mult[te] = np.exp(b[0] + X[te] @ b[1:])
                if fs == "open_safe" and g_fc is not None:
                    if Y == 2014:
                        Xf = long_rows(g_fc, feats)[0]
                        mult_fc = np.full(len(y), np.nan)
                    mult_fc[te] = np.exp(b[0] + Xf[te] @ b[1:])
                coef_rows += [{"model": spec, "fit_through": Y - 1, "term": t, "coef": c, "se": s_}
                              for t, c, s_ in zip(["intercept"] + feats, b, se)]
            else:
                from sklearn.ensemble import HistGradientBoostingRegressor
                r = HistGradientBoostingRegressor(loss="poisson", max_iter=150, learning_rate=0.05, max_leaf_nodes=15,
                                                  min_samples_leaf=400, l2_regularization=1.0, random_state=0)
                r.fit(X[tr], y[tr] / mu[tr], sample_weight=mu[tr])
                mult[te] = r.predict(X[te])
        n = len(g)
        out[spec + "|h"], out[spec + "|a"] = mult[:n], mult[n:]
        if fs == "open_safe" and g_fc is not None:
            out[spec + "_fc|h"], out[spec + "_fc|a"] = mult_fc[:n], mult_fc[n:]
        log("fit", spec)
    M = pd.DataFrame(out)
    M.to_parquet(PRIV / "multipliers.parquet", index=False)
    pd.DataFrame(coef_rows).to_csv(RES / "edge_residual_coefficients.csv", index=False)
    # deviance comparison per team-game (regulation runs, exposure-adjusted means)
    rows = []
    for period, sel in (("dev 2014-2022", g.season.between(2014, 2022) & g.season.ne(2020)),
                        ("dev 2016-2022", g.season.between(2016, 2022)), ("test 2023-2026", g.season.ge(2023))):
        s = sel.to_numpy()
        yh, ya = g.yh.to_numpy(float)[s], g.ya.to_numpy(float)[s]
        mh, ma = (g.lam_h * g.exp_h).to_numpy()[s], (g.lam_a * g.exp_a).to_numpy()[s]
        base = np.r_[pdev(yh, mh), pdev(ya, ma)].mean()
        r = {"period": period, "team_games": 2 * int(s.sum()), "v1_poisson_dev": base}
        for spec in models:
            r[spec] = np.r_[pdev(yh, mh * M[spec + "|h"].to_numpy()[s]), pdev(ya, ma * M[spec + "|a"].to_numpy()[s])].mean()
        rows.append(r)
    D = pd.DataFrame(rows)
    D.to_csv(RES / "edge_deviance.csv", index=False)
    print(D.to_string())
    return M, D


# ===================================================================================================== probabilities
def probs(spec="glm:pregame_no_lineup", extra=("glm:pregame_all", "glm:open_safe", "glm:open_safe_fc")):
    """Total pmf and P(home win) for v1 and the v2 variants on games with lines, from the model's own joint score
    distribution (distribution parameters per season from the three previous seasons, as in validate.run)."""
    import model
    import validate as V
    d, st = V.load()
    prm = V.params()
    F, _ = model.run_ratings(d, st, prm)
    log("ratings done")
    g = base_table()
    M = pd.read_parquet(PRIV / "multipliers.parquet").set_index("gid")
    Lc = pd.read_parquet(PRIV / "lines_oc.parquet")
    g = g.loc[g.gid.isin(Lc.gid)].reset_index(drop=True)
    sched = g.sched_inn.to_numpy()
    k = np.arange(model.GRID)
    marg = (k[:, None] - k[None, :])
    tot = (k[:, None] + k[None, :])
    # rotation-average starters (no starter information at all): as closing.model_probs
    ix = pd.Series(d.index, index=d.gid).loc[g.gid].to_numpy()
    assert np.allclose(g.lam_h.to_numpy(), np.exp(F.eta_h.to_numpy()[ix]), rtol=1e-6)
    w = prm["w_sp"]
    rot_h = np.exp(F.eta_h.to_numpy()[ix] - w * (F.sp_a.to_numpy()[ix] - F.esp_a.to_numpy()[ix])) / g.lam_h.to_numpy()
    rot_a = np.exp(F.eta_a.to_numpy()[ix] - w * (F.sp_h.to_numpy()[ix] - F.esp_h.to_numpy()[ix])) / g.lam_a.to_numpy()
    one = np.ones(len(g))
    variants = {"v1": (one, one), "v1rot": (rot_h, rot_a)}
    for s_ in (spec,) + tuple(extra):
        if s_ + "|h" not in M.columns:
            continue
        variants["v2:" + s_] = (M.loc[g.gid, s_ + "|h"].to_numpy(), M.loc[g.gid, s_ + "|a"].to_numpy())
    for s_ in (spec, "glm:open_safe"):
        variants["v2rot:" + s_] = (variants["v2:" + s_][0] * rot_h, variants["v2:" + s_][1] * rot_a)
    out = {"gid": g.gid.to_numpy()}
    for name, (mh, ma) in variants.items():
        ph, pt = np.full(len(g), np.nan), np.full(len(g), np.nan)
        pmf = np.full((len(g), 2 * model.GRID - 1), np.nan)
        ok = np.isfinite(mh) & np.isfinite(ma)
        lh = g.lam_h.to_numpy() * np.where(ok, mh, 1.0)
        la = g.lam_a.to_numpy() * np.where(ok, ma, 1.0)
        for Y in sorted(g.season.unique()):
            sel = np.flatnonzero(g.season.to_numpy() == Y)
            dp = V.dist_params(d, F, int(Y), ["MLB"])["MLB"]
            for a in range(0, len(sel), 1500):
                s = sel[a:a + 1500]
                P = model.joint_final(lh[s], la[s], dp, sched[s])
                ph[s] = (P * (marg > 0)).sum((1, 2))
                pt[s] = (P * (marg == 0)).sum((1, 2))
                flat = P.reshape(len(s), -1)
                idx = tot.reshape(-1)
                for t in range(2 * model.GRID - 1):
                    pmf[s, t] = flat[:, idx == t].sum(1)
        ph[~ok] = np.nan
        pmf[~ok] = np.nan
        out[name + "|p_home"] = ph / np.clip(1 - pt, 1e-9, None)
        for t in range(2 * model.GRID - 1):
            out[f"{name}|t{t}"] = pmf[:, t]
        log("probs", name)
    P = pd.DataFrame(out)
    P.to_parquet(PRIV / "probs.parquet", index=False)
    return P


# ===================================================================================================== betting rules
def wilson(k, n, z=1.96):
    if n == 0:
        return np.nan, np.nan
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return c - h, c + h


def boot(x, gid, n_boot=4000):
    if len(x) == 0:
        return np.nan, np.nan, 0
    codes, _ = pd.factorize(gid)
    sums = np.bincount(codes, weights=x)
    cnt = np.bincount(codes).astype(float)
    G = len(sums)
    idx = RNG.integers(0, G, size=(n_boot, G))
    m = sums[idx].sum(1) / cnt[idx].sum(1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5)), n_boot * G


def p_over(P, name, line):
    """P(total > line), P(total == line) from the stored total pmf."""
    T = P[[f"{name}|t{t}" for t in range(81)]].to_numpy()
    t = np.arange(T.shape[1])[None, :]
    ln = np.asarray(line, float)[:, None]
    return (T * (t > ln)).sum(1), (T * (t == ln)).sum(1)


def novig(a, b):
    ia, ib = 1 / american_to_dec(a), 1 / american_to_dec(b)
    return ia / (ia + ib)


def market_frame():
    g = base_table()[["gid", "season", "date", "hs", "as_", "stage"]]
    L = pd.read_parquet(PRIV / "lines_oc.parquet")
    P = pd.read_parquet(PRIV / "probs.parquet")
    X = L.drop(columns=["season", "date"]).merge(g, on="gid").merge(P, on="gid")
    X = X.loc[~X.suspected_live].reset_index(drop=True)
    bad = (X.total - X.total_o).abs() > 2  # typo guard: an MLB total rarely moves 2+ runs open->close
    X.loc[bad, ["total_o", "over_px_o", "under_px_o"]] = np.nan
    return X


def bets(X, name, fam, when):
    """One row per game: model side at the `when` ('o' open, 'c' close) price, its edge vs the no-vig market,
    outcome, price, and the market's open->close move for CLV."""
    sfx = "_o" if when == "o" else ""
    hs, as_ = X.hs.to_numpy(float), X.as_.to_numpy(float)
    if fam == "WINNER":
        pa = X[f"{name}|p_home"].to_numpy()
        pa_raw, push = pa, np.zeros(len(X))
        a_px, b_px = X["ml_home" + sfx].to_numpy(float), X["ml_away" + sfx].to_numpy(float)
        ya = np.where(hs > as_, 1.0, np.where(hs < as_, 0.0, np.nan))
        mo = novig(X.ml_home_o, X.ml_away_o)
        mc = novig(X.ml_home, X.ml_away)
        move_a = mc - mo  # >0: market moved toward home
        line = np.zeros(len(X))
    else:
        line = X["total" + sfx].to_numpy(float)
        po, pp = p_over(X, name, np.nan_to_num(line, nan=-1))
        pa_raw, push = po, pp
        pa = po / np.clip(1 - pp, 1e-9, None)
        a_px, b_px = X["over_px" + sfx].to_numpy(float), X["under_px" + sfx].to_numpy(float)
        tot = hs + as_
        ya = np.where(tot > line, 1.0, np.where(tot < line, 0.0, np.nan))
        # move toward over: higher closing total, or the same total with a higher no-vig over probability
        dtl = X.total.to_numpy(float) - X.total_o.to_numpy(float)
        dp = novig(X.over_px, X.under_px) - novig(X.over_px_o, X.under_px_o)
        move_a = np.where(dtl != 0, np.sign(dtl), np.sign(np.round(dp, 4)))
        move_a = np.where(np.isfinite(dtl), move_a, np.nan)
    da, db = american_to_dec(a_px), american_to_dec(b_px)
    mk = (1 / da) / (1 / da + 1 / db)
    # expected return of each side at the offered price (push refunds)
    ev_a = pa_raw * da + push - 1
    ev_b = (1 - pa_raw - push) * db + push - 1
    side_a = ev_a >= ev_b
    R = pd.DataFrame({"gid": X.gid, "season": X.season, "date": X.date, "source": X.source, "fam": fam, "when": when,
                      "model": name, "line": line, "p_a": pa, "mkt_a": mk, "y_a": ya, "side_a": side_a,
                      "ev": np.where(side_a, ev_a, ev_b), "edge": np.where(side_a, pa - mk, mk - pa),
                      "dec": np.where(side_a, da, db), "move_a": move_a})
    R["win"] = np.where(np.isnan(R.y_a), np.nan, np.where(R.side_a, R.y_a, 1 - R.y_a))
    R["clv"] = np.where(np.isnan(R.move_a) | (R.move_a == 0), 0.0, np.where(R.side_a == (R.move_a > 0), 1.0, -1.0))
    R["clv"] = np.where(np.isnan(R.move_a), np.nan, R.clv)
    return R.loc[np.isfinite(R.p_a) & np.isfinite(R.dec) & np.isfinite(R.mkt_a)].reset_index(drop=True)


def summarize(R, label):
    if not len(R):
        return {"rule": label, "bets": 0}
    ret = np.where(np.isnan(R.win), 0.0, np.where(R.win == 1, R.dec - 1, -1.0))
    lo, hi, nb = boot(ret, R.gid.to_numpy())
    dec = R.loc[R.win.notna()]
    k, n = int(dec.win.sum()), len(dec)
    wl, wh = wilson(k, n)
    mv = R.loc[R.clv.notna()]
    return {"rule": label, "bets": len(R), "decided": n, "wins": k, "hit_rate": k / n if n else np.nan,
            "wilson_lo": wl, "wilson_hi": wh, "mean_dec_price": float(R.dec.mean()),
            "breakeven_hit": float((1 / R.dec).mean()), "roi": float(ret.mean()), "roi_lo": lo, "roi_hi": hi,
            "clv_toward": float((mv.clv > 0).mean()) if len(mv) else np.nan,
            "clv_against": float((mv.clv < 0).mean()) if len(mv) else np.nan,
            "clv_toward_share_of_moved": float((mv.clv > 0).sum() / max((mv.clv != 0).sum(), 1)) if len(mv) else np.nan,
            "boot_draws": nb}


def brier_rows(X, models, period):
    rows = []
    for fam in ("WINNER", "TOTAL"):
        for when in ("o", "c"):
            for name in models:
                R = bets(X, name, fam, when)
                d = R.loc[R.y_a.notna()]
                rows.append({"period": period, "family": fam, "price": "open" if when == "o" else "close",
                             "model": name, "n": len(d), "brier_model": float(((d.p_a - d.y_a) ** 2).mean()),
                             "brier_market": float(((d.mkt_a - d.y_a) ** 2).mean()),
                             "logloss_model": float(-(d.y_a * np.log(d.p_a) + (1 - d.y_a) * np.log(1 - d.p_a)).mean()),
                             "logloss_market": float(-(d.y_a * np.log(d.mkt_a) + (1 - d.y_a) * np.log(1 - d.mkt_a)).mean())})
    return rows


RULE_THRESH = (0.0, 0.02, 0.04, 0.06)


def rule_grid(X, models):
    out = []
    for name in models:
        for fam in ("WINNER", "TOTAL"):
            for when in ("o", "c"):
                R = bets(X, name, fam, when)
                for t in RULE_THRESH:
                    S = R.loc[R.ev >= t]
                    out.append({"model": name, "family": fam, "price": "open" if when == "o" else "close",
                                "min_ev": t, **summarize(S, f"{fam}|{'open' if when == 'o' else 'close'}|ev>={t}")})
    return pd.DataFrame(out)


def clv_by_edge(X, models):
    """How often the market moved toward the model's side between open and close, by the model's edge at the open."""
    rows = []
    for name in models:
        for fam in ("WINNER", "TOTAL"):
            R = bets(X, name, fam, "o")
            R = R.loc[R.clv.notna()]
            for lo, hi in ((0, 0.02), (0.02, 0.04), (0.04, 0.06), (0.06, 1)):
                S = R.loc[(R.edge >= lo) & (R.edge < hi)]
                mv = S.loc[S.clv != 0]
                k, n = int((mv.clv > 0).sum()), len(mv)
                wl, wh = wilson(k, n)
                rows.append({"model": name, "family": fam, "edge_lo": lo, "edge_hi": hi, "games": len(S),
                             "moved": n, "toward_model": k, "share_toward": k / n if n else np.nan,
                             "wilson_lo": wl, "wilson_hi": wh})
    return pd.DataFrame(rows)


def dev():
    X = market_frame()
    D = X.loc[X.date.le(DEV_END) & X.season.ge(2014)]
    models = [c.split("|")[0] for c in X.columns if c.endswith("|p_home")]
    G = rule_grid(D, models)
    G.to_csv(RES / "edge_dev_rules.csv", index=False)
    B = pd.DataFrame(brier_rows(D, models, "dev 2014-2022"))
    B.to_csv(RES / "edge_dev_brier.csv", index=False)
    CL = clv_by_edge(D, models)
    CL.to_csv(RES / "edge_dev_clv.csv", index=False)
    lead = [{"id": f"{m}|TOTAL|open|ev>={t}", "model": m, "family": "TOTAL", "when": "o", "min_ev": t}
            for m in models for t in (0.04, 0.06)]
    by_season(D, lead).to_csv(RES / "edge_dev_by_season.csv", index=False)
    print(B.to_string())
    print(G[["model", "family", "price", "min_ev", "bets", "hit_rate", "roi", "roi_lo", "roi_hi", "clv_toward_share_of_moved"]].to_string())
    print(CL.to_string())
    return G, B, CL


# ===================================================================================================== forecasts
PARKS = {  # Retrosheet site code: (lat, lon) of the ballpark (2022-2026 sites)
    "ANA01": (33.80, -117.88), "ARL03": (32.75, -97.08), "ATL03": (33.89, -84.47), "BAL12": (39.28, -76.62),
    "BIR01": (33.50, -86.81), "BOS07": (42.35, -71.10), "BST01": (36.59, -82.26), "CHI11": (41.95, -87.66),
    "CHI12": (41.83, -87.63), "CIN09": (39.10, -84.51), "CLE08": (41.50, -81.69), "DEN02": (39.76, -104.99),
    "DET05": (42.34, -83.05), "DYE01": (42.49, -91.18), "HOU03": (29.76, -95.36), "KAN06": (39.05, -94.48),
    "LAS02": (36.16, -115.15), "LON01": (51.54, -0.02), "LOS03": (34.07, -118.24), "MEX02": (19.40, -99.09),
    "MIA02": (25.78, -80.22), "MIL06": (43.03, -87.97), "MIN04": (44.98, -93.28), "NYC20": (40.76, -73.85),
    "NYC21": (40.83, -73.93), "OAK01": (37.75, -122.20), "PHI13": (39.91, -75.17), "PHO01": (33.45, -112.07),
    "PIT08": (40.45, -80.01), "SAC01": (38.58, -121.51), "SAN02": (32.71, -117.16), "SEA03": (47.59, -122.33),
    "SEO01": (37.50, 127.07), "SFO03": (37.78, -122.39), "STL10": (38.62, -90.19), "STP01": (27.77, -82.65),
    "TAM02": (27.98, -82.51), "TOK01": (35.71, 139.75), "TOR02": (43.64, -79.39), "WAS11": (38.87, -77.01),
    "WIL02": (41.24, -77.05),
}
OM_URL = ("https://previous-runs-api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
          "&hourly=temperature_2m_previous_day1&start_date={a}&end_date={b}&temperature_unit=fahrenheit&timezone=auto")


def forecasts(a="2022-03-01", b="2026-11-10"):
    """Open-Meteo Previous Runs API: the temperature forecast issued the DAY BEFORE (temperature_2m_previous_day1),
    hourly in park-local time, for each park used 2022-2026. Free, no key; 1 request per park (1 per 2 seconds).
    The day-before forecast exists before the opening line is used, so it is a genuinely pre-game input."""
    import hashlib
    import urllib.request
    out = PRIV / "openmeteo"
    out.mkdir(parents=True, exist_ok=True)
    rec = []
    for site, (lat, lon) in PARKS.items():
        p = out / f"{site}.json"
        url = OM_URL.format(lat=lat, lon=lon, a=a, b=b)
        if not p.exists():
            req = urllib.request.Request(url, headers={"User-Agent": "sports-research weather check"})
            with urllib.request.urlopen(req, timeout=400) as r:
                body = r.read()
                st = r.status
            p.write_bytes(body)
            rec = [{"site": site, "url": url, "status": st, "bytes": len(body),
                    "sha256": hashlib.sha256(body).hexdigest(), "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}]
            pd.DataFrame(rec).to_csv(out / "receipts.csv", mode="a", index=False, header=not (out / "receipts.csv").exists())
            time.sleep(2)
    # receipts for files downloaded before receipts were written per file (status 200: the body parsed as JSON)
    have = set(pd.read_csv(out / "receipts.csv").site) if (out / "receipts.csv").exists() else set()
    miss = [{"site": s_, "url": OM_URL.format(lat=PARKS[s_][0], lon=PARKS[s_][1], a=a, b=b), "status": 200,
             "bytes": (out / f"{s_}.json").stat().st_size,
             "sha256": hashlib.sha256((out / f"{s_}.json").read_bytes()).hexdigest(),
             "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime((out / f"{s_}.json").stat().st_mtime))}
            for s_ in PARKS if s_ not in have and (out / f"{s_}.json").exists()]
    if miss:
        pd.DataFrame(miss).to_csv(out / "receipts.csv", mode="a", index=False, header=not (out / "receipts.csv").exists())
    F = pd.read_parquet(PRIV / "features.parquet")
    st_ = pd.read_parquet(PRIV0 / "games.parquet", columns=["gid", "start_time"]) if False else None
    import zipfile as _z
    times = []
    for z in sorted(RAWRS.glob("*csvs.zip")):
        y = int(z.name[:4])
        if y < 2022:
            continue
        gi = _read(z, y, "gameinfo")
        times.append(gi[["gid", "starttime"]])
    T = pd.concat(times)
    F = F.merge(T.rename(columns={"gid": "rs_gid"}), on="rs_gid", how="left")
    tt = pd.to_datetime(F.starttime.astype(str).str.strip(), format="%I:%M%p", errors="coerce")
    hour = (tt.dt.hour + (tt.dt.minute >= 30)).fillna(19).astype(int).clip(0, 23)
    F["fc_key"] = F.date + "T" + hour.map(lambda h: f"{h:02d}:00")
    fc = []
    for site in PARKS:
        j = json.loads((out / f"{site}.json").read_text())
        h = j["hourly"]
        fc.append(pd.DataFrame({"site": site, "fc_key": h["time"], "temp_fc": h["temperature_2m_previous_day1"]}))
    FC = pd.concat(fc)
    F = F.merge(FC, on=["site", "fc_key"], how="left")
    F["temp_fc"] = np.where(F.dome.eq(1), 72.0, F.temp_fc)
    F[["gid", "temp_fc"]].to_parquet(PRIV / "forecast_temp.parquet", index=False)
    m = F.loc[F.season.ge(2022) & F.temp_fc.notna() & F.dome.eq(0)]
    log("forecast rows", int(F.temp_fc.notna().sum()), "outdoor", len(m), "corr actual vs day-before forecast",
        round(float(np.corrcoef(m.temp_f, m.temp_fc)[0, 1]), 3), "MAE F", round(float((m.temp_f - m.temp_fc).abs().mean()), 2))
    return F


# ===================================================================================================== frozen test
# Chosen on development years only (see REPORT_EDGE.md, "Development"); never changed after the test was run.
FROZEN = [  # frozen 18 Dec 2026 ~04:10 UTC after reading edge_dev_rules.csv / edge_dev_by_season.csv only
    {"id": "R1 executable-at-open: v2 open_safe (day-before forecast temp) TOTAL open EV>=0.06",
     "model": "v2:glm:open_safe_fc", "family": "TOTAL", "when": "o", "min_ev": 0.06},
    {"id": "R2 info upper bound: v2 first-pitch weather+ump+bullpen TOTAL open EV>=0.06",
     "model": "v2:glm:pregame_no_lineup", "family": "TOTAL", "when": "o", "min_ev": 0.06},
    {"id": "R3 baseline v1 (scores+starters only) TOTAL open EV>=0.06",
     "model": "v1", "family": "TOTAL", "when": "o", "min_ev": 0.06},
    {"id": "R4 lineups+weather at the CLOSE: v2 pregame_all TOTAL close EV>=0.04",
     "model": "v2:glm:pregame_all", "family": "TOTAL", "when": "c", "min_ev": 0.04},
]


def by_season(X, rules):
    rows = []
    for r in rules:
        R = bets(X, r["model"], r["family"], r["when"])
        R = R.loc[R.ev >= r["min_ev"]]
        for (src, y), h in R.groupby(["source", "season"]):
            rows.append({"rule_id": r["id"], "source": src, "season": y, **summarize(h, r["id"])})
    return pd.DataFrame(rows)


def test():
    assert FROZEN, "freeze the rule(s) on development years first"
    X = market_frame()
    T = X.loc[X.date.between(TEST_START, TEST_END)]
    models = [c.split("|")[0] for c in X.columns if c.endswith("|p_home")]
    draws = 0
    rows = []
    for r in FROZEN:
        for period, Z in (("dev 2014-2022", X.loc[X.date.le(DEV_END) & X.season.ge(2014)]), ("test 2023-2026", T)):
            if period.startswith("dev") and r["model"].endswith("_fc"):
                continue  # no archived forecasts before 2022
            R = bets(Z, r["model"], r["family"], r["when"])
            R = R.loc[R.ev >= r["min_ev"]]
            sm = summarize(R, r["id"])
            draws += sm.get("boot_draws", 0)
            rows.append({"period": period, **r, **sm})
    FR = pd.DataFrame(rows)
    FR.to_csv(RES / "edge_frozen_rules.csv", index=False)
    S = by_season(T, FROZEN)
    S.to_csv(RES / "edge_test_by_season.csv", index=False)
    B = pd.DataFrame(brier_rows(T, models, "test 2023-2026"))
    B.to_csv(RES / "edge_test_brier.csv", index=False)
    CL = clv_by_edge(T, models)
    CL.to_csv(RES / "edge_test_clv.csv", index=False)
    G = rule_grid(T, models)  # every development cell on the test years: for transparency, NOT a new selection
    G.to_csv(RES / "edge_test_all_cells.csv", index=False)
    draws += int(G.boot_draws.fillna(0).sum())
    json.dump({"draws": int(draws), "what": "game-level bootstrap draws for the frozen rules and all test cells"},
              open(RES / "edge_simulation.json", "w"))
    print(FR[["period", "id", "bets", "hit_rate", "wilson_lo", "wilson_hi", "roi", "roi_lo", "roi_hi",
              "clv_toward_share_of_moved"]].to_string())
    print(B.to_string())
    print(CL.to_string())
    return FR


def kbo_npb():
    """KBO / NPB totals as 'softer markets': no public historical opening/closing price archive was found, so the only
    lines are the owner's own logged cards (BOOK_LINES, July-Oct 2026; scored by the 17 Dec run, never tuned)."""
    rows = []
    for var, f in (("starters", "book_lines_rows_with_starters.csv"), ("rotation", "book_lines_rows_rotation_average.csv")):
        r = pd.read_csv(BB / "results" / f)
        r = r.loc[r.result.isin(["WIN", "LOSS"]) & r.synthetic_side.eq(0)]
        r["hit"] = np.where(r.p_dec > 0.5, r.result.eq("WIN"), r.result.eq("LOSS"))
        for (c, fam), h in r.groupby(["comp", "family"]):
            if c not in ("KBO", "NPB", "MLB"):
                continue
            k, n = int(h.hit.sum()), len(h)
            lo, hi = wilson(k, n)
            rows.append({"variant": var, "competition": c, "family": fam, "logged_sides": n, "model_side_hits": k,
                         "hit_rate": k / n, "wilson_lo": lo, "wilson_hi": hi, "break_even_-110": 0.5238})
    K = pd.DataFrame(rows)
    K.to_csv(RES / "edge_kbo_npb_book_lines.csv", index=False)
    print(K.to_string())
    return K


def export_v2(spec="glm:pregame_no_lineup", through=2025):
    """Committed parameters for predict_v2.py: GLM coefficients fitted on 2011-`through` and the feature means
    (missing inputs take the mean)."""
    g = base_table()
    feats = SETS[spec.split(":")[1]]
    X, y, mu, _, _ = long_rows(g, feats)
    seas = np.concatenate([g.season.to_numpy()] * 2)
    tr = (seas >= 2011) & (seas <= through) & (seas != 2020)
    b, se = poisson_offset_fit(X[tr], y[tr], mu[tr])
    out = {"spec": spec, "fit_seasons": f"2011-{through} (no 2020)", "team_games": int(tr.sum()),
           "coef": dict(zip(["intercept"] + feats, map(float, b))), "se": dict(zip(["intercept"] + feats, map(float, se))),
           "means": dict(zip(feats, map(float, X[tr].mean(0)))),
           "note": "Poisson GLM on regulation runs with offset log(17 Dec model mean x exposure); lines never used"}
    (HERE / "params_v2.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    {"features": features, "lines": lines, "fit": fit, "probs": probs, "dev": dev, "forecasts": forecasts, "test": test, "kbo_npb": kbo_npb, "export_v2": export_v2}[cmd]()
