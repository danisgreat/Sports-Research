"""Committed coverage summary + data checks + the DATA agent's comparison table (aggregates only, no prices).

    python coverage.py        # writes results/coverage_summary.csv, results/lines_check.csv, results/improve_compare.csv

Reads the private tables (improve_data/tables) and the boost/market tables for the before/after counts.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
PRIV0 = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball"
PRIV = PRIV0 / "improve_data"
T = PRIV / "tables"
NCAA = "Basketball/NCAA Division I Men"


def _season(dates):
    d = pd.to_datetime(dates)
    return (d.dt.year - (d.dt.month < 8)).astype(str) + "-" + ((d.dt.year - (d.dt.month < 8) + 1) % 100).astype(str).str.zfill(2)


def coverage():
    rows = []
    mk = pd.read_parquet(PRIV0 / "market/mk_games.parquet", columns=["game_id", "date", "competition", "spread_home",
                                                                     "total", "spread_open", "total_open"])
    oot = pd.read_parquet(PRIV0 / "tables/oot_ext.parquet", columns=["game_id", "date", "competition"])
    # NCAA lines: before (market round) and added here, per season
    n_all = oot.loc[oot.competition.eq(NCAA)].assign(season=lambda x: _season(x.date))
    mkn = mk.loc[mk.competition.eq(NCAA)].assign(season=lambda x: _season(x.date))
    nl = pd.read_parquet(T / "ncaa_lines.parquet") if (T / "ncaa_lines.parquet").exists() else pd.DataFrame()
    if len(nl):
        nl = nl.assign(season=_season(nl.date))
    for s in ("2021-22", "2022-23", "2023-24", "2024-25", "2025-26"):
        a = n_all.loc[n_all.season.eq(s)]
        b = mkn.loc[mkn.season.eq(s)]
        c = nl.loc[nl.season.eq(s)] if len(nl) else nl
        new_close = c.loc[c.spread_home.notna() & ~c.game_id.isin(b.loc[b.spread_home.notna(), "game_id"])] if len(c) else c
        rows.append({"table": "ncaa_lines", "slice": s, "games_in_boost_table": len(a),
                     "before_close_spread": int(b.spread_home.notna().sum()),
                     "before_open_spread": int(b.spread_open.notna().sum()),
                     "fetched_games": len(c), "added_close_spread": len(new_close),
                     "added_open_spread": int(c.spread_open.notna().sum()) if len(c) else 0,
                     "added_close_total": int(c.total.notna().sum()) if len(c) else 0,
                     "added_open_total": int(c.total_open.notna().sum()) if len(c) else 0,
                     "note": "ESPN core odds; 2021-22/2022-23 hold each book's last pre-tip line only (no opener)"})
    # NBL lines
    if (T / "nbl_lines.parquet").exists():
        b = pd.read_parquet(T / "nbl_lines.parquet")
        for s, x in b.groupby("season"):
            rows.append({"table": "nbl_lines", "slice": s, "games_in_boost_table": int(
                oot.loc[oot.competition.eq("Basketball/NBL") & (_season(oot.date) == s)].shape[0]),
                "before_close_spread": 0, "before_open_spread": 0, "fetched_games": len(x),
                "added_close_spread": int(x.spread_home.notna().sum()), "added_close_total": int(x.total.notna().sum()),
                "added_open_spread": 0, "added_open_total": 0,
                "note": "betexplorer, one book (BetMGM US) main handicap/total line, closing-type; "
                        f"{int(x.boost_game_id.notna().sum())} joined to boost game ids"})
    # results tables
    for name, comp_col in (("bleague_results", "competition"), ("kbl_results", "competition")):
        p = T / f"{name}.parquet"
        if not p.exists():
            continue
        x = pd.read_parquet(p).assign(season=lambda d: _season(d.date))
        for (c, s), y in x.groupby([comp_col, "season"]):
            rows.append({"table": name, "slice": f"{c} {s}", "games_in_boost_table": 0, "fetched_games": len(y),
                         "note": f"{y.date.min()}..{y.date.max()}; stages {y.stage.value_counts().to_dict()}"})
    # NCAA travel, NBA availability
    p = T / "ncaa_rest_travel.parquet"
    if p.exists():
        x = pd.read_parquet(p, columns=["date", "site_lat", "travel_km_h", "travel_km_a", "site_exact"])
        for lab, y in (("2003-2015", x.loc[x.date < "2016"]), ("2016-2026", x.loc[x.date >= "2016"])):
            rows.append({"table": "ncaa_rest_travel", "slice": lab, "fetched_games": len(y),
                         "note": f"site geocoded {y.site_lat.notna().mean():.3f}; exact city {y.site_exact.mean():.3f}; "
                                 f"travel known both sides {(y.travel_km_h.notna() & y.travel_km_a.notna()).mean():.3f}"})
    p = T / "nba_availability.parquet"
    if p.exists():
        x = pd.read_parquet(p, columns=["date", "Dmin_rep_day_h", "Dmin_lag_h"])
        rows.append({"table": "nba_availability", "slice": f"{x.date.min()}..{x.date.max()}", "fetched_games": len(x),
                     "note": f"report deltas present {x.Dmin_rep_day_h.notna().mean():.3f} (reports from Oct 2021); "
                             "prediction-time path: features.nba_availability (cache from refresh_daily.py)"})
    cov = pd.DataFrame(rows)
    cov.to_csv(HERE / "results/coverage_summary.csv", index=False)
    print(cov.to_string(), flush=True)
    return cov


def lines_check():
    """aggregate sanity checks of the new lines against results (no prices): closing-line margin/total MAE,
    home cover and over rates, open->close movement, n books"""
    rows = []
    oot = pd.read_parquet(PRIV0 / "tables/oot_ext.parquet", columns=["game_id", "hs", "as_"])
    if (T / "ncaa_lines.parquet").exists():
        d = pd.read_parquet(T / "ncaa_lines.parquet").merge(oot, on="game_id", how="left")
        d["season"] = _season(d.date)
        mk = pd.read_parquet(PRIV0 / "market/mk_games.parquet",
                             columns=["game_id", "date", "competition", "spread_home", "total", "hs", "as_"])
        mk = mk.loc[mk.competition.eq(NCAA) & mk.date.ge("2019-08-01")].assign(season=lambda x: _season(x.date),
                                                                               src="market round (SBR / ESPN DK)")
        d["src"] = "this round (ESPN core)"
        for (src, s), x in pd.concat([mk, d]).groupby(["src", "season"]):
            x = x.loc[x.hs.notna() & x.spread_home.notna()]
            if not len(x):
                continue
            m = x.hs - x.as_
            cov = m + x.spread_home
            tt = x.loc[x.total.notna()]
            r = {"comp": "NCAA", "source": src, "season": s, "games": len(x),
                 "close_margin_mae": round(float((m + x.spread_home).abs().mean()), 3),
                 "home_cover_rate": round(float((cov > 0).sum() / max((cov != 0).sum(), 1)), 4),
                 "close_total_mae": round(float(((tt.hs + tt.as_) - tt.total).abs().mean()), 3) if len(tt) else None,
                 "over_rate": round(float(((tt.hs + tt.as_) > tt.total).sum() / max(((tt.hs + tt.as_) != tt.total).sum(), 1)), 4) if len(tt) else None}
            if "spread_open" in x and x.spread_open.notna().any():
                o = x.loc[x.spread_open.notna()]
                r["open_margin_mae"] = round(float((o.hs - o.as_ + o.spread_open).abs().mean()), 3)
                r["mean_abs_open_close_move"] = round(float((o.spread_home - o.spread_open).abs().mean()), 3)
            if "n_books" in x:
                r["median_books"] = float(x.n_books.median())
            rows.append(r)
    if (T / "nbl_lines.parquet").exists():
        x = pd.read_parquet(T / "nbl_lines.parquet")
        for s, y in x.groupby("season"):
            m = y.home_score - y.away_score
            cov = m + y.spread_home
            rows.append({"comp": "NBL", "source": "betexplorer (BetMGM US)", "season": s, "games": len(y),
                         "close_margin_mae": round(float(cov.abs().mean()), 3),
                         "home_cover_rate": round(float((cov > 0).sum() / max((cov != 0).sum(), 1)), 4),
                         "close_total_mae": round(float(((y.home_score + y.away_score) - y.total).abs().mean()), 3),
                         "over_rate": round(float(((y.home_score + y.away_score) > y.total).mean()), 4)})
    r = pd.DataFrame(rows)
    r.to_csv(HERE / "results/lines_check.csv", index=False)
    print(r.to_string(), flush=True)
    return r


def compare():
    """the DATA agent's comparison table: each new input against the same model without it, out of time"""
    rows = []
    a = pd.read_csv(HERE / "results/availability_replay_accuracy.csv")
    a = a.loc[a.period.str.contains("out of time")]
    for r in a.itertuples(index=False):
        if r.correction == "none":
            continue
        for fam, d, lo, hi, base in (("margin MAE", r.margin_diff_vs_none, r.m_lo, r.m_hi, r.margin_mae - r.margin_diff_vs_none),
                                     ("total MAE", r.total_diff_vs_none, r.t_lo, r.t_hi, r.total_mae - r.total_diff_vs_none)):
            rows.append({"input": "NBA availability: " + r.correction, "comp": "NBA", "family": fam,
                         "period": "2026-01-01..2026-12-15", "games": r.games, "baseline": "boost GBM forecast",
                         "baseline_value": round(base, 4), "with_input": round(base + d, 4), "diff": d, "lo": lo,
                         "hi": hi})
    t = pd.read_csv(HERE / "results/ncaa_travel_value.csv")
    for r in t.itertuples(index=False):
        rows.append({"input": "NCAA travel / time zone / altitude / distance from home (walk-forward ridge)",
                     "comp": "NCAA", "family": f"{r.family} MAE", "period": r.period, "games": r.games,
                     "baseline": "boost GBM forecast", "baseline_value": r.mae_base, "with_input": r.mae_travel,
                     "diff": r.diff, "lo": r.lo, "hi": r.hi})
    lr = pd.read_csv(HERE / "results/league_ratings_value.csv")
    for r in lr.itertuples(index=False):
        rows.append({"input": "league ratings from the new results table", "comp": r.league, "family": r.family,
                     "period": r.period, "games": r.games,
                     "baseline": "league-only prior (running home edge and mean total)",
                     "baseline_value": r.baseline_league_prior, "with_input": r.rating, "diff": r.diff, "lo": r.lo,
                     "hi": r.hi})
    c = pd.DataFrame(rows)
    c["verdict"] = np.where(c.hi < 0, "better", np.where(c.lo > 0, "worse", "no clear change"))
    c.to_csv(HERE / "results/improve_compare.csv", index=False)
    print(c[["input", "comp", "family", "period", "games", "diff", "lo", "hi", "verdict"]].to_string(), flush=True)
    return c


if __name__ == "__main__":
    coverage()
    lines_check()
    compare()
