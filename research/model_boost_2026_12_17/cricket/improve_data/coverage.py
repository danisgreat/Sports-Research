"""Committed coverage summary and comparison table for the cricket improvement-round data (research only).

    python research/model_boost_2026_12_17/cricket/improve_data/coverage.py

Reads the private tables and results/improve_data_*.csv; writes results/coverage_summary.csv (share of first innings
with each feature group, by format and year), results/afghanistan_coverage.csv (counts only), and
results/improve_compare.csv (one row per measured comparison, out of time, 2018-2026).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import features as F  # noqa: E402

RES = HERE / "results"


def main():
    f = pd.read_parquet(F.FEATURE_FILE)
    f1 = f[f.inns == 1].copy()
    f1["year"] = f1.date.dt.year
    rows = []
    for (fmt, yr), g in f1[f1.year >= 2012].groupby(["fmt", "year"]):
        r = dict(fmt=fmt, year=int(yr), matches=int(len(g)))
        for grp in ("toss_pre", "venue", "xi_roles", "xi_roles_last", "weather"):
            cols = [c for c in F.GROUPS[grp] if c in g and c not in ("vh_home_bat", "vh_home_bowl")]
            key = {"weather": ["wx_temp_aft", "wx_temp_eve"], "venue": ["vh_tot_rel", "vh_lat"]}.get(grp, cols[:1])
            r[f"{grp}_share"] = round(float(g[key].notna().any(axis=1).mean()), 3)
        r["venue_coords_share"] = round(float(g.vh_lat.notna().mean()), 3) if "vh_lat" in g else 0.0
        r["dew_eve_share_of_weather"] = round(float(g.wx_dew_eve.mean()), 3) if "wx_dew_eve" in g else np.nan
        rows.append(r)
    pd.DataFrame(rows).to_csv(RES / "coverage_summary.csv", index=False)

    a = F.load_afghanistan()
    if len(a):
        a1 = a[a.inns == 1]
        cov = a1.groupby([a1.fmt, a1.date.dt.year]).agg(matches=("total", "size"),
                                                         valid_first_innings=("valid_total", "sum"),
                                                         afghanistan_batting_first=("bat", lambda s: int(
                                                             (s == "Afghanistan").sum())),
                                                         toss_known=("toss_winner", lambda s: int(s.notna().sum())))
        cov.reset_index().rename(columns={"date": "year"}).to_csv(RES / "afghanistan_coverage.csv", index=False)

    comp = []
    tf = RES / "improve_data_toss.csv"
    if tf.exists():
        t = pd.read_csv(tf)
        for r in t.itertuples(index=False):
            if isinstance(r.item, str) and r.item.startswith("pre-toss contracts"):
                comp.append(dict(comparison=f"toss prior q vs 0.5 mix, {r.item.split()[-1]}", family=r.item.split()[-1],
                                 n=int(r.contracts), baseline="pre-toss 0.5/0.5 mix (best/predict_best)",
                                 metric="logloss", base=r.logloss_pre_toss_half, new=r.logloss_pre_toss_q,
                                 diff=r.d_logloss_q_vs_half, lo=r.d_lo, hi=r.d_hi))
            elif r.candidate == "tos_p_bat_first" and r.item == "P(named side bats first), pre-toss":
                comp.append(dict(comparison="P(named side bats first) vs 0.5", family="batting order", n=int(r.n),
                                 baseline="0.5", metric="logloss", base=round(np.log(2), 5), new=r.logloss,
                                 diff=r.d_vs_half, lo=r.d_half_lo, hi=r.d_half_hi))
            elif r.candidate == "tendency_model":
                comp.append(dict(comparison="toss decision: tendency model vs competition context",
                                 family="toss decision", n=int(r.n), baseline="context rate", metric="logloss",
                                 base=None, new=r.logloss, diff=r.d_vs_context, lo=r.d_lo, hi=r.d_hi))
    gf = RES / "improve_data_groups.csv"
    if gf.exists():
        g = pd.read_csv(gf)
        for r in g.itertuples(index=False):
            if r.group == "intercept_only":
                continue
            comp.append(dict(comparison=f"{r.group} correction vs intercept-only correction", family=r.target,
                             n=int(r.innings), baseline="base walk-forward + intercept correction", metric="logloss",
                             base=None, new=r.logloss, diff=r.d_logloss_vs_intercept, lo=r.d_int_lo, hi=r.d_int_hi))
            comp.append(dict(comparison=f"{r.group} correction vs base", family=r.target, n=int(r.innings),
                             baseline="base walk-forward (best model's components)", metric="logloss",
                             base=r.logloss_base, new=r.logloss, diff=r.d_logloss_vs_base, lo=r.d_lo, hi=r.d_hi))
    c = pd.DataFrame(comp)
    if len(c):
        c["verdict"] = np.where(c.hi < 0, "better", np.where(c.lo > 0, "worse", "no difference"))
        c["period"] = "2018-2026 (out of time)"
        c.to_csv(RES / "improve_compare.csv", index=False)
    print("written", len(rows), len(c))


if __name__ == "__main__":
    main()
