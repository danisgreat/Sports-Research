#!/usr/bin/env python3
"""Out-of-time value of the improve_data features (research only, 18 December 2026).

    OMP_NUM_THREADS=1 python3 eval_features.py     # -> results/improve_compare.csv, results/feature_vs_close.csv

Same protocol as best/info_experiments.py (so the numbers are comparable with best/results/info_ablation_model.csv):
each feature enters only as a linear correction of the residual (result - out-of-time "boost" projection), refitted each
1 January on earlier years (expanding window); metrics on the held-out year: margin/total MAE and the grid log loss of
validate.prob_metrics, with a game-bootstrap 95% interval of the change. Against the market: OLS of (result - Betfair
closing median) on the feature, development (2021 to Aug 2024) and test (Sep 2024 to 2026) separately.
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
sys.path[:0] = [HERE, SPORT, os.path.join(SPORT, "best")]
import info_experiments as IE  # noqa: E402
from common import PRIV0, RES, TAB  # noqa: E402


def main():
    d, mu = IE.load_base()
    key = (d.date.astype(str) + "|" + d.home + "|" + d.away).to_numpy()
    ft = pd.read_csv(os.path.join(TAB, "feature_table.csv"))
    ft["key"] = ft.date.astype(str) + "|" + ft.home + "|" + ft.away
    ft = ft.drop_duplicates("key").set_index("key")

    def col(c):
        return pd.Series(key).map(ft[c]).to_numpy(float) if c in ft else np.full(len(d), np.nan)

    rm = d.margin.to_numpy() - mu[:, 0]
    rt = d.total.to_numpy() - mu[:, 1]
    fin = np.isfinite(mu).all(axis=1)
    mut = mu[:, 1]
    afl = (d.comp == "AFL").to_numpy()
    tests = {
        "VENUE_total": ("t", np.column_stack([col("venue_total_rel") * mut]), np.isfinite(col("venue_total_rel"))),
        "VENUE_margin": ("m", np.column_stack([col("venue_margin_rel") * mut, np.nan_to_num(col("venue_is_home_usual"))]),
                         np.isfinite(col("venue_margin_rel"))),
        "VENUE_total_comp": ("t", np.column_stack([col("venue_total_rel_comp") * mut]), np.isfinite(col("venue_total_rel_comp"))),
        "SEL_new_and_injury_margin (AFLW)": ("m", np.column_stack([col("sel_n_new_h") - col("sel_n_new_a"),
                                                                   col("sel_n_out_inj_h") - col("sel_n_out_inj_a")]),
                                             np.isfinite(col("sel_n_new_h")) & ~afl),
        "UMP_total (AFL)": ("t", np.column_stack([col("ump_total_rel") * mut]), np.isfinite(col("ump_total_rel")) & afl),
        "SEL_named_value_margin (AFL)": ("m", np.column_stack([col("sel_val_net_diff")]), np.isfinite(col("sel_val_net_diff"))),
        "SEL_named_counts_margin": ("m", np.column_stack([col("sel_n_out_inj_h") - col("sel_n_out_inj_a"), col("sel_n_changes_diff")]),
                                    np.isfinite(col("sel_n_changes_diff"))),
        "SEL_named_value_total (AFL)": ("t", np.column_stack([col("sel_val_net_h") + col("sel_val_net_a")]),
                                        np.isfinite(col("sel_val_net_diff"))),
    }
    rows, coefs = [], []
    for name, (tgt, X, ok) in tests.items():
        ok = ok & fin & (d.year.to_numpy() >= 2012)
        if ok.sum() < 150:
            print("skip", name, int(ok.sum()))
            continue
        first = int(d.year[ok].min()) + 1
        years = range(max(first, 2016), 2027)
        corr, cf = IE.expanding_fit(d, rm if tgt == "m" else rt, np.nan_to_num(X), ok, years[0], years)
        cf["test"] = name
        coefs.append(cf)
        mu1 = mu.copy()
        mu1[:, 0 if tgt == "m" else 1] += np.where(ok, corr, 0.0)
        for lab, ys in ((f"{years[0]}-2026", years), ("2023-2026 (test)", range(2023, 2027))):
            for comp in ("AFL", "AFLW", "both"):
                cm = np.ones(len(d), bool) if comp == "both" else (d.comp == comp).to_numpy()
                idx = np.where(ok & cm & d.year.isin(list(ys)).to_numpy() & (corr != 0))[0]
                if len(idx) < 40:
                    continue
                r = IE.compare(d, mu, mu1, idx, f"{name} | {comp} {lab}")
                if r:
                    rows.append(r)
                    print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()
                           if k in ("test", "games", "logloss_change", "logloss_lo", "logloss_hi", "margin_mae_change",
                                    "total_mae_change")}, flush=True)
    rows += weather_forecast_test(d, mu, col)
    os.makedirs(RES, exist_ok=True)
    out = pd.DataFrame(rows)
    out.insert(0, "baseline", "boost score model (walk-forward), same games")
    out.to_csv(os.path.join(RES, "improve_compare.csv"), index=False)
    if coefs:
        pd.concat(coefs).to_csv(os.path.join(RES, "feature_coefficients.csv"), index=False)
    vs_close(ft)


def weather_forecast_test(d, mu, col):
    """Weather correction fitted on OBSERVED weather (ERA5, years before Y), applied to the pre-game FORECAST (Open-Meteo
    previous runs, ~1 day and latest run) in Y = 2024, 2025, 2026. Also the observed value on the same games (upper bound)."""
    rt = d.total.to_numpy() - mu[:, 1]
    mut = mu[:, 1]
    fin = np.isfinite(mu).all(axis=1)

    def X(rain, wind):
        return np.column_stack([np.log1p(np.nan_to_num(rain)) * mut / 100, np.nan_to_num(wind) * mut / 1000])

    obs_r, obs_w = col("wx_rain"), col("wx_wind")
    Xo = X(obs_r, obs_w)
    oko = np.isfinite(obs_r) & fin & (d.year.to_numpy() >= 2012)
    out = []
    for lead in ("1", "0"):
        fr, fw = col(f"wxfc{lead}_rain"), col(f"wxfc{lead}_wind")
        okf = np.isfinite(fr) & np.isfinite(fw) & fin & oko
        if okf.sum() < 100:
            continue
        Xf = X(fr, fw)
        cf, co = np.zeros(len(d)), np.zeros(len(d))
        for Y in (2024, 2025, 2026):
            tr = oko & (d.year.to_numpy() < Y)
            te = okf & (d.year.to_numpy() == Y)
            if not te.any():
                continue
            A = np.column_stack([np.ones(tr.sum()), Xo[tr]])
            b, *_ = np.linalg.lstsq(A, rt[tr], rcond=None)
            cf[te] = np.column_stack([np.ones(te.sum()), Xf[te]]) @ b
            co[te] = np.column_stack([np.ones(te.sum()), Xo[te]]) @ b
        for nm, corr in ((f"WXFC{lead}_total (forecast, coef from observed)", cf), (f"WXOBS_total same games (upper bound)", co)):
            if nm.startswith("WXOBS") and lead == "0":
                continue
            mu1 = mu.copy()
            mu1[:, 1] += np.where(okf, corr, 0.0)
            for comp in ("AFL", "AFLW", "both"):
                cm = np.ones(len(d), bool) if comp == "both" else (d.comp == comp).to_numpy()
                idx = np.where(okf & cm)[0]
                if len(idx) < 40:
                    continue
                r = IE.compare(d, mu, mu1, idx, f"{nm} | {comp} 2024-2026")
                if r:
                    out.append(r)
                    print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()
                           if k in ("test", "games", "logloss_change", "logloss_lo", "logloss_hi", "total_mae_change")}, flush=True)
        if lead == "1":
            ok2 = okf
            print("forecast vs observed (lead 1): corr rain", np.corrcoef(np.log1p(fr[ok2]), np.log1p(obs_r[ok2]))[0, 1],
                  "wind", np.corrcoef(fw[ok2], obs_w[ok2])[0, 1], "wet>3mm agree",
                  np.mean((fr[ok2] > 3) == (obs_r[ok2] > 3)), flush=True)
    return out


def vs_close(ft):
    t = pd.read_csv(os.path.join(PRIV0, "market", "table.csv"))
    t["key"] = t.date.astype(str) + "|" + t.home + "|" + t.away
    t["hc_close"] = t.hc_m1.fillna(t.hc_m30)
    t["tot_close"] = t.tot_m1.fillna(t.tot_m30)
    t = t.merge(ft.drop(columns=[c for c in ("comp", "date", "home", "away", "margin", "total", "year", "venue", "start_utc")
                                 if c in ft]), left_on="key", right_index=True, how="left")
    t["ump_x"] = t.ump_total_rel * t.tot_close
    t["ven_x"] = t.venue_total_rel * t.tot_close
    t["venm_x"] = t.venue_margin_rel * t.tot_close
    t["sel_inj"] = t.sel_n_out_inj_h - t.sel_n_out_inj_a
    t["sel_vsum"] = t.sel_val_net_h + t.sel_val_net_a
    t["wxfc1_lr"] = np.log1p(t.wxfc1_rain) if "wxfc1_rain" in t else np.nan
    t["venc_x"] = t.venue_total_rel_comp * t.tot_close
    t["sel_new"] = t.sel_n_new_h - t.sel_n_new_a
    dev = t.date < "2024-09-01"
    rows = []
    for name, y, c, mk in (("VENUE total vs close", t.total - t.tot_close, "ven_x", "TOTAL"),
                           ("VENUE margin vs close", t.margin - t.hc_close, "venm_x", "HANDICAP"),
                           ("UMP total vs close", t.total - t.tot_close, "ump_x", "TOTAL"),
                           ("SEL named value vs close", t.margin - t.hc_close, "sel_val_net_diff", "HANDICAP"),
                           ("SEL named injuries vs close", t.margin - t.hc_close, "sel_inj", "HANDICAP"),
                           ("SEL named changes vs close", t.margin - t.hc_close, "sel_n_changes_diff", "HANDICAP"),
                           ("SEL named value sum vs close (total)", t.total - t.tot_close, "sel_vsum", "TOTAL"),
                           ("MARKET prices named value: (close - model) margin", t.hc_close - t.model_m, "sel_val_net_diff",
                            "HANDICAP"),
                           ("WXFC1 log1p rain vs close (total)", t.total - t.tot_close, "wxfc1_lr", "TOTAL"),
                           ("WXFC1 log1p rain: close - model total", t.tot_close - t.model_t, "wxfc1_lr", "TOTAL"),
                           ("VENUE comp total vs close", t.total - t.tot_close, "venc_x", "TOTAL"),
                           ("SEL new players vs close (AFLW)", t.margin - t.hc_close, "sel_new", "HANDICAP"),
                           ("LATE changes vs |handicap move 60 min -> close|", (t.hc_m1 - t.hc_m60).abs(), "sel_late_changes",
                            "HANDICAP")):
        for comp in ("AFL", "AFLW"):
            for per, msk in (("dev 2021-Aug 2024", dev), ("test Sep 2024-2026", ~dev), ("all 2021-2026", dev | ~dev)):
                ok = msk & (t.comp == comp) & y.notna() & t[c].notna()
                if ok.sum() < 30 or t.loc[ok, c].std() == 0:
                    continue
                X = t.loc[ok, c].to_numpy(float)
                A = np.column_stack([np.ones(ok.sum()), X])
                b, *_ = np.linalg.lstsq(A, y[ok].to_numpy(float), rcond=None)
                r = y[ok].to_numpy(float) - A @ b
                se = np.sqrt(np.diag(np.linalg.inv(A.T @ A)) * r.var())
                rows.append(dict(test=name, market=mk, comp=comp, period=per, n=int(ok.sum()), slope=b[1], se=se[1],
                                 t=b[1] / se[1], sd_input=float(np.std(X))))
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(RES, "feature_vs_close.csv"), index=False)
    print(out.to_string())


def weather_only():
    """Quick re-run of the forecast test alone (does not rewrite improve_compare.csv)."""
    d, mu = IE.load_base()
    key = (d.date.astype(str) + "|" + d.home + "|" + d.away).to_numpy()
    ft = pd.read_csv(os.path.join(TAB, "feature_table.csv"))
    ft["key"] = ft.date.astype(str) + "|" + ft.home + "|" + ft.away
    ft = ft.drop_duplicates("key").set_index("key")

    def col(c):
        return pd.Series(key).map(ft[c]).to_numpy(float) if c in ft else np.full(len(d), np.nan)
    return pd.DataFrame(weather_forecast_test(d, mu, col))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "weather":
        weather_only()
    else:
        main()
