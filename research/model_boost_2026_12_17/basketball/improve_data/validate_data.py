"""Checks that the prediction-time path in features.py gives the edge round's validated availability numbers
(DATA agent, 18 Dec 2026).  Private inputs only; writes results/availability_replay_check.csv (aggregates).

    python validate_data.py [START [END]]   # default 2025-10-01 .. 2026-12-15: every NBA game in the window
    python validate_data.py accuracy        # only redo the accuracy table from the saved private rows

For each game day D the incremental state (nba_state.py, every box before D) is exported in the players_nba format
and passed to features.nba_availability exactly as at prediction time:
  * lag      : no Out line, no report                      -> compared with the edge table's D*_lag and adj_*_lag
  * rep_day  : the edge round's parsed game-day report rows for D as a cached report (teams missing from the day
               report fall back to the evening report, as in edge.rep_fns) -> compared with D*_rep_day, adj_*_rep_day
  * out_line : the same report rows written as a request 'Out:' line (names 'First Last', '(questionable)')
               -> compared with D*_rep_day (the request path)
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BB = HERE.parent
sys.path.insert(0, str(BB / "edge"))
sys.path.insert(0, str(HERE))
import build_state as BS  # noqa: E402
import features as F  # noqa: E402
import nba_state as NS  # noqa: E402

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball"


def main():
    import players as PL
    import edge as E
    start = sys.argv[1] if len(sys.argv) > 1 else "2025-10-01"
    end = sys.argv[2] if len(sys.argv) > 2 else "2026-12-15"
    d = PL.load_boxes("nba")
    d = d.loc[d.date <= end]
    tab = pd.read_parquet(PRIV / "improve_data/tables/nba_availability.parquet")
    tab = tab.loc[(tab.date >= start) & (tab.date <= end)]
    by_day = {k: v for k, v in tab.groupby("date")}
    a = pd.read_parquet(PRIV / "edge/injury_reports.parquet")
    maps, _ = E.rep_maps(a.loc[a.date <= end], d)
    listed_by_date = {}
    for ath, ds in maps["listed"].items():
        for x in ds:
            listed_by_date.setdefault(x, []).append(BS.aid(ath))
    rep = a.loc[(a.date >= start) & (a.date <= end)]
    rep_day = {k: v for k, v in rep.loc[rep.kind.eq("day")].groupby("date")}
    rep_eve = {k: v for k, v in rep.loc[rep.kind.eq("eve")].groupby("date")}
    st = NS.empty_state()
    marked_upto = "0000"
    rows = []
    cur = None
    for row, g in BS.iter_team_games(d):
        if row.date != cur:
            cur = row.date
            if cur >= start and cur in by_day:
                # listings dated before the game day (the back-from-injury input)
                for x in sorted(k for k in listed_by_date if marked_upto < k < cur):
                    for ath in listed_by_date[x]:
                        NS.mark_listed(st, ath, x)
                marked_upto = max([marked_upto] + [k for k in listed_by_date if k < cur])
                since = (date.fromisoformat(cur) - timedelta(days=200)).isoformat()
                ex = NS.export_players_nba(st, active_since=since)
                ex["state_date"] = (date.fromisoformat(cur) - timedelta(days=1)).isoformat()
                rows += check_day(cur, by_day[cur], ex, rep_day.get(cur), rep_eve.get(cur))
        NS.apply_team_game(st, BS.aid(row.team_id), row.team, row.game_id, row.t.strftime("%Y-%m-%dT%H:%M:%S"),
                           row.date, BS.box_rows(g))
    r = pd.DataFrame(rows)
    r.to_parquet(PRIV / "improve_data/availability_replay_rows.parquet", index=False)
    summary(r)


def _report_from(dd, de):
    """edge parsed rows -> features cached-report dict; per team: day rows, else evening rows (edge.rep_fns)"""
    parts = []
    teams_day = set(dd.team) if dd is not None else set()
    if dd is not None:
        parts.append(dd)
    if de is not None:
        parts.append(de.loc[~de.team.isin(teams_day)])
    if not parts:
        return None
    x = pd.concat(parts)
    return {"issued": "edge", "file": "edge_injury_reports", "teams": sorted(set(x.team)),
            "rows": [{"team": r.team, "player": r.player, "w_avail": float(r.w_avail)} for r in x.itertuples()]}


def check_day(day, games, ex, dd, de):
    out = []
    rep = _report_from(dd, de)
    for g in games.itertuples(index=False):
        rec = {"game_id": g.game_id, "date": day, "home": g.home, "away": g.away}
        lag = F.nba_availability(g.home, g.away, day, state=ex, use_cached_report=False, fresh_days=99)
        rec["lag_applied"] = lag["applied"]
        if lag["applied"]:
            for s, side in (("h", "D_home"), ("a", "D_away")):
                for k in ("min", "gs", "pts"):
                    rec[f"lag_{k}_{s}"] = lag[side][k]
            rec["lag_adj_m"], rec["lag_adj_t"] = lag["adj_margin"], lag["adj_total"]
        if rep is not None:
            rd = F.nba_availability(g.home, g.away, day, state=ex, report={**rep, "issued": day + "T12:00"},
                                    fresh_days=99)
            rec["rep_applied"] = rd["applied"] and rd["variant"] == "rep_day"
            if rd["applied"]:
                for s, side in (("h", "D_home"), ("a", "D_away")):
                    for k in ("min", "gs", "pts"):
                        rec[f"rep_{k}_{s}"] = rd[side][k]
                rec["rep_adj_m"], rec["rep_adj_t"] = rd["adj_margin"], rd["adj_total"]
            # the same listings as a request Out line
            outs = []
            for side_name in (g.home, g.away):
                tm = F.team_match(side_name, rep["teams"])
                if tm is None:
                    continue
                names = []
                for r in rep["rows"]:
                    if r["team"] == tm:
                        nm = F.report_name(r["player"]).title()
                        names.append(nm + (" (questionable)" if r["w_avail"] == 0.5 else
                                           " (probable)" if r["w_avail"] == 1.0 else ""))
                outs.append(f"{side_name}: " + (", ".join(names) if names else "none"))
            if outs:
                ol = F.nba_availability(g.home, g.away, day, state=ex, out_values=["; ".join(outs)], fresh_days=99)
                if ol["applied"]:
                    rec["out_adj_m"], rec["out_adj_t"] = ol["adj_margin"], ol["adj_total"]
                    rec["out_min_h"], rec["out_min_a"] = ol["D_home"]["min"], ol["D_away"]["min"]
        for k in ("Dmin_lag_h", "Dmin_lag_a", "Dgs_lag_h", "Dpts_lag_h", "Dmin_rep_day_h", "Dmin_rep_day_a",
                  "Dgs_rep_day_h", "adj_m_lag", "adj_t_lag", "adj_m_rep_day", "adj_t_rep_day"):
            rec["edge_" + k] = getattr(g, k)
        out.append(rec)
    return out


def summary(r):
    res = []
    for lab, mine, ref in (("lag D_min (home)", "lag_min_h", "edge_Dmin_lag_h"),
                           ("lag D_min (away)", "lag_min_a", "edge_Dmin_lag_a"),
                           ("lag D_gs (home)", "lag_gs_h", "edge_Dgs_lag_h"),
                           ("lag margin adj", "lag_adj_m", "edge_adj_m_lag"),
                           ("lag total adj", "lag_adj_t", "edge_adj_t_lag"),
                           ("report D_min (home)", "rep_min_h", "edge_Dmin_rep_day_h"),
                           ("report D_min (away)", "rep_min_a", "edge_Dmin_rep_day_a"),
                           ("report margin adj", "rep_adj_m", "edge_adj_m_rep_day"),
                           ("report total adj", "rep_adj_t", "edge_adj_t_rep_day"),
                           ("Out-line D_min (home)", "out_min_h", "edge_Dmin_rep_day_h"),
                           ("Out-line margin adj", "out_adj_m", "edge_adj_m_rep_day"),
                           ("Out-line total adj", "out_adj_t", "edge_adj_t_rep_day")):
        if mine not in r:
            continue
        x = r[[mine, ref]].dropna()
        if not len(x):
            continue
        dif = (x[mine] - x[ref]).abs()
        tol = 0.5 if "D_min" in lab else 0.05 if "D_gs" in lab else 0.1
        res.append({"quantity": lab, "games": len(x), "games_in_period": len(r),
                    "corr": round(float(np.corrcoef(x[mine], x[ref])[0, 1]), 5),
                    "median_abs_diff": round(float(dif.median()), 5), "p95_abs_diff": round(float(dif.quantile(.95)), 4),
                    "share_within_tol": round(float((dif <= tol).mean()), 4), "tol": tol,
                    "sd_edge": round(float(x[ref].std()), 4)})
    s = pd.DataFrame(res)
    s.to_csv(HERE / "results/availability_replay_check.csv", index=False)
    print(s.to_string(), flush=True)
    accuracy(r)


def accuracy(r):
    """margin / total MAE of the boost GBM forecast plus each correction, same games (all present).  The coefficients
    are the 1 Jan 2026 refit (fitted on games before 2026), so only 2026-01-01 onwards is fully out of time."""
    out = []
    for lab, a in (("2025-10-01..2026-12-15", "2025-10-01"), ("2026-01-01..2026-12-15 (out of time)", "2026-01-01")):
        out.append(_accuracy(r.loc[r.date >= a]).assign(period=lab))
    a = pd.concat(out)
    a.to_csv(HERE / "results/availability_replay_accuracy.csv", index=False)
    print(a.to_string(), flush=True)


def _accuracy(r):
    o = pd.read_parquet(PRIV / "tables/oot_ext.parquet", columns=["game_id", "hs", "as_", "gbm_m", "gbm_t"])
    x = r.merge(o, on="game_id").dropna(subset=["hs", "gbm_m", "lag_adj_m", "rep_adj_m", "edge_adj_m_rep_day",
                                                "edge_adj_m_lag"])
    ym, yt = (x.hs - x.as_).to_numpy(float), (x.hs + x.as_).to_numpy(float)
    rng = np.random.default_rng(3)
    idx = rng.integers(0, len(x), size=(2000, len(x)))
    rows = []
    base_m, base_t = np.abs(ym - x.gbm_m), np.abs(yt - x.gbm_t)
    for lab, am, at in (("none", 0, 0), ("edge table lag", x.edge_adj_m_lag, x.edge_adj_t_lag),
                        ("edge table report (full-season name match)", x.edge_adj_m_rep_day, x.edge_adj_t_rep_day),
                        ("features.py lag, replayed as at prediction time", x.lag_adj_m, x.lag_adj_t),
                        ("features.py cached report, replayed", x.rep_adj_m, x.rep_adj_t),
                        ("features.py request Out line, replayed", x.out_adj_m, x.out_adj_t)):
        em, et = np.abs(ym - (x.gbm_m + am)), np.abs(yt - (x.gbm_t + at))
        dm, dt = (em - base_m).to_numpy(), (et - base_t).to_numpy()
        bm, bt = dm[idx].mean(1), dt[idx].mean(1)
        rows.append({"correction": lab, "games": len(x), "margin_mae": round(float(em.mean()), 4),
                     "margin_diff_vs_none": round(float(dm.mean()), 4), "m_lo": round(float(np.quantile(bm, .025)), 4),
                     "m_hi": round(float(np.quantile(bm, .975)), 4), "total_mae": round(float(et.mean()), 4),
                     "total_diff_vs_none": round(float(dt.mean()), 4), "t_lo": round(float(np.quantile(bt, .025)), 4),
                     "t_hi": round(float(np.quantile(bt, .975)), 4)})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    if sys.argv[1:2] == ["accuracy"]:
        accuracy(pd.read_parquet(PRIV / "improve_data/availability_replay_rows.parquet"))
    else:
        main()
