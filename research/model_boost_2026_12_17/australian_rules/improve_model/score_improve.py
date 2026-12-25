#!/usr/bin/env python3
"""Improvement round (18 December 2026), MODEL agent, Australian rules: score-model level.

    OMP_NUM_THREADS=1 python3 score_improve.py      # results/improve_score_*.csv, private improve_model/proj2.csv

Starts from the out-of-time "boost" projections (../folds walk_predictions, every game rated on earlier games only) and
tests corrections of the projected margin/total, each refitted every 1 January on earlier years only (expanding window):
  AFLW   AFLW-only rating dynamics: the attack/defence rating re-run on AFLW games with faster learning, a stronger early-
         season step and a different off-season regression (few games per season); grid chosen on AFLW 2018-2022 MAE;
         enters as a stacking weight on (AFLW rating - boost).
  VENUE  travel/venue refinements: margin residual on interstate travel, km, ground familiarity and rest differences,
         scaled by expected total / 180, separately for AFL and AFLW (the rating's weights were tuned on AFL 2000-2015).
  PV     player-value team strength from the played 22 (afltables, AFL 2013-): level difference of the summed best-22
         values, and the change against the team's last 5 games (../best/info_experiments.py player values).
  WX     totals with weather (Open-Meteo archive, observed; an upper bound on a forecast): log1p(rain), rain in the 3
         hours before the bounce, wind, cold; scaled by expected total; roofed ground = 0.
Choice: forward selection of the groups on development years 2016-2022 by grid log loss (validate.prob_metrics with the
residual distribution re-fitted on the corrected projections); test years 2023-2026 reported once with the chosen set.
"""
from __future__ import annotations

import itertools
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
sys.path[:0] = [SPORT, os.path.join(SPORT, "best"), HERE]
import validate as V  # noqa: E402
import model as M  # noqa: E402
import info_experiments as I  # noqa: E402

PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/australian_rules")
OUT = os.path.join(PRIV, "improve_model")
BT = os.path.join(PRIV, "best", "tables")
RES = os.path.join(HERE, "results")
DEV_YEARS = list(range(2016, 2023))
TEST_YEARS = list(range(2023, 2027))
ALL_YEARS = DEV_YEARS + TEST_YEARS


# ------------------------------------------------------------------ AFLW rating dynamics
def aflw_rating(d: pd.DataFrame, overrides: dict) -> np.ndarray:
    p = dict(V.params())
    p.update(overrides)
    w = (d.comp == "AFLW").to_numpy()
    sub = d[w]
    r = M.rate(sub, p)
    out = np.full((len(d), 2), np.nan)
    out[w, 0] = r["eh"] - r["ea"]
    out[w, 1] = r["eh"] + r["ea"]
    return out


def aflw_grid(d: pd.DataFrame, log=print):
    w = (d.comp == "AFLW").to_numpy()
    dev = w & d.year.between(2018, 2022).to_numpy()
    rows = []
    best = None
    for k, ke, rg, en in itertools.product((0.09, 0.13, 0.18, 0.25), (1.0, 1.3, 1.8), (0.5, 0.7, 0.85), (3, 6)):
        pr = aflw_rating(d, dict(k=k, k_early=ke, regress=rg, early_n=en))
        mae = float(np.abs(d.margin.to_numpy()[dev] - pr[dev, 0]).mean())
        rows.append(dict(k=k, k_early=ke, regress=rg, early_n=en, dev_margin_mae=mae))
        if best is None or mae < best[0]:
            best = (mae, dict(k=k, k_early=ke, regress=rg, early_n=en))
    base = aflw_rating(d, {})
    rows.append(dict(k="base", dev_margin_mae=float(np.abs(d.margin.to_numpy()[dev] - base[dev, 0]).mean())))
    log("AFLW grid best", best)
    return best[1], pd.DataFrame(rows)


# ------------------------------------------------------------------ features
def feature_frame(d: pd.DataFrame, mu: np.ndarray, aflw_pr: np.ndarray) -> pd.DataFrame:
    key = d.date.astype(str) + "|" + d.home + "|" + d.away
    f = pd.DataFrame(index=d.index)
    sc = mu[:, 1] / 180.0
    f["aflw"] = (d.comp == "AFLW").to_numpy(float)
    # AFLW rating gap to boost (0 for AFL)
    # (new AFLW rating - the walk-forward's own rating component): the boost averages the rating with ridge and GBM
    w = pd.read_csv(os.path.join(PRIV, "folds", "walk_predictions.csv.gz"))
    rm, rt = w.rating_m.to_numpy(float), w.rating_t.to_numpy(float)
    f["aflw_dm"] = np.where(f.aflw > 0, np.nan_to_num(aflw_pr[:, 0] - rm), 0.0)
    f["aflw_dt"] = np.where(f.aflw > 0, np.nan_to_num(aflw_pr[:, 1] - rt), 0.0)
    # venue / travel
    for c in ("inter_diff", "fam_diff", "rest_diff"):
        f[c] = d.get(c, pd.Series(0, index=d.index)).to_numpy(float) if c in d else 0.0
    f["inter_diff"] = (d.away_inter - d.home_inter).to_numpy(float)
    f["km_diff"] = ((d.away_km - d.home_km) / 1000.0).to_numpy(float)
    f["fam_diff"] = d.fam_diff.to_numpy(float)
    f["rest_diff"] = np.clip(d.rest_diff.to_numpy(float), -10, 10)
    for c in ("inter_diff", "km_diff", "fam_diff", "rest_diff"):
        f[c] = f[c] * sc
        f[c + "_w"] = f[c] * f.aflw
    # player values (AFL only)
    sel = pd.read_csv(os.path.join(BT, "selection_features.csv")).set_index("key")
    afl = (d.comp == "AFL").to_numpy()
    f["pv_lvl"] = np.where(afl, key.map(sel.lvl_diff).fillna(0.0).to_numpy() / 100.0, 0.0)
    f["pv_dev"] = np.where(afl, key.map(sel.sel_diff).fillna(0.0).to_numpy() / 100.0, 0.0)
    f["pv_sum"] = np.where(afl, key.map(sel.sel_sum).fillna(0.0).to_numpy() / 100.0, 0.0)
    # weather
    wx = pd.read_csv(os.path.join(BT, "weather_games.csv"))
    wx["key"] = wx.comp + "|" + wx.date.astype(str) + "|" + wx.home + "|" + wx.away
    wx = wx.drop_duplicates("key").set_index("key")
    key = d.comp + "|" + key
    roof = key.map(wx.roofed).fillna(0).to_numpy() > 0
    rain = np.where(roof, 0.0, np.log1p(key.map(wx.obs_rain).to_numpy(float)))
    rpre = np.where(roof, 0.0, np.log1p(key.map(wx.obs_rain_pre).to_numpy(float)))
    wind = np.where(roof, 0.0, key.map(wx.obs_wind).to_numpy(float))
    temp = key.map(wx.obs_temp).to_numpy(float)
    cold = np.where(roof, 0.0, np.clip(12.0 - temp, 0, None))
    f["wx_ok"] = np.isfinite(rain) & np.isfinite(wind)
    t100 = mu[:, 1] / 100.0
    f["wx_rain"] = np.nan_to_num(rain) * t100
    f["wx_rpre"] = np.nan_to_num(rpre) * t100
    f["wx_wind"] = np.nan_to_num(wind) / 10.0 * t100
    f["wx_cold"] = np.nan_to_num(cold) / 10.0 * t100
    f["wx_rain_w"] = f.wx_rain * f.aflw
    return f


GROUPS = {
    # name: (target, columns, rows-ok column or None)
    "VENUE": [("m", ["inter_diff", "km_diff", "fam_diff", "rest_diff", "inter_diff_w", "km_diff_w", "fam_diff_w", "rest_diff_w"])],
    "PV": [("m", ["pv_lvl", "pv_dev"]), ("t", ["pv_sum"])],
    "WX": [("t", ["wx_rain", "wx_rpre", "wx_wind", "wx_cold", "wx_rain_w"])],
}


def corrected(d, mu, f, groups, years, ridge=1.0):
    if not groups:
        return mu.copy(), pd.DataFrame()
    """Expanding-window ridge fit of residuals on the chosen groups' columns; returns corrected mu and coefficients."""
    mu2 = mu.copy()
    coefs = []
    ok = np.isfinite(mu).all(axis=1)
    yr = d.year.to_numpy()
    for tgt, j, yv in (("m", 0, d.margin.to_numpy(float)), ("t", 1, d.total.to_numpy(float))):
        cols = [c for g in groups for (tt, cc) in GROUPS[g] if tt == tgt for c in cc]
        if not cols:
            continue
        X = f[cols].to_numpy(float)
        X = np.nan_to_num(X)
        resid = yv - mu[:, j]
        for Y in years:
            tr = ok & (yr < Y) & (yr >= 2008)
            te = ok & (yr == Y)
            A = X[tr]
            if (np.abs(A).sum(axis=1) > 0).sum() < 150:      # too few informative training rows: no correction yet
                coefs.append(dict(target=tgt, year=Y, n_train=int(tr.sum()), skipped=1))
                continue
            # separate intercepts per competition are NOT fitted (boost already calibrated); ridge towards 0
            G = A.T @ A + ridge * len(A) / 1000.0 * np.eye(A.shape[1])
            b = np.linalg.solve(G, A.T @ resid[tr])
            mu2[te, j] = mu[te, j] + X[te] @ b
            coefs.append(dict(target=tgt, year=Y, n_train=int(tr.sum()), **{c: float(v) for c, v in zip(cols, b)}))
    return mu2, pd.DataFrame(coefs)


def grid_ll(d, mu, rows, probs=None):
    p, _ = V.boost_probs(d, mu) if probs is None else (probs, None)
    idx = [i for i in rows if i in p]
    ll, br, n, _ = V.prob_metrics(d, idx, p)
    return ll, br, p


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(RES, exist_ok=True)
    d, mu = I.load_base()
    ok = np.isfinite(mu).all(axis=1)
    best_aflw, grid = aflw_grid(d)
    grid.to_csv(os.path.join(RES, "improve_score_aflw_grid.csv"), index=False)
    aflw_pr = aflw_rating(d, best_aflw)
    f = feature_frame(d, mu, aflw_pr)
    yr = d.year.to_numpy()
    dev_rows = np.where(ok & np.isin(yr, DEV_YEARS))[0]
    test_rows = np.where(ok & np.isin(yr, TEST_YEARS))[0]
    ll0, br0, p0 = grid_ll(d, mu, dev_rows)
    log = [dict(step="base", groups="", dev_ll=ll0, dev_brier=br0)]
    print("base dev", ll0, flush=True)
    chosen: list[str] = []
    cur = ll0
    mu_in = mu
    # AFLW rating dynamics: structural swap of the boost's rating component (one third of the average) for the AFLW-tuned
    # rating; no fitted weight. Kept only if it lowers the development log loss.
    mu_sw = mu.copy()
    mu_sw[:, 0] += f.aflw_dm.to_numpy() / 3.0
    mu_sw[:, 1] += f.aflw_dt.to_numpy() / 3.0
    lls, brs, _ = grid_ll(d, mu_sw, dev_rows)
    log.append(dict(step="try AFLW_SWAP", groups="AFLW_SWAP", dev_ll=lls, dev_brier=brs))
    print("try AFLW_SWAP", lls, flush=True)
    mu_sw_m = mu.copy()
    mu_sw_m[:, 0] += f.aflw_dm.to_numpy() / 3.0
    llm, brm, _ = grid_ll(d, mu_sw_m, dev_rows)
    log.append(dict(step="try AFLW_SWAP_margin_only", groups="AFLW_SWAP_M", dev_ll=llm, dev_brier=brm))
    print("try AFLW_SWAP_M", llm, flush=True)
    for ll_, mu_c, name in sorted([(lls, mu_sw, "AFLW_SWAP"), (llm, mu_sw_m, "AFLW_SWAP_M")], key=lambda z: z[0])[:1]:
        if ll_ < cur - 0.0002:
            chosen.append(name)
            mu_in, cur = mu_c, ll_
            log.append(dict(step=f"keep {name}", groups=name, dev_ll=ll_))
    mu_pre = mu_in
    remaining = list(GROUPS)
    while remaining:
        trial = []
        for g in remaining:
            mu2, _ = corrected(d, mu_pre, f, [c for c in chosen + [g] if c in GROUPS], ALL_YEARS)
            ll, br, _ = grid_ll(d, mu2, dev_rows)
            trial.append((ll, g, br))
            log.append(dict(step=f"try+{g}", groups="+".join(chosen + [g]), dev_ll=ll, dev_brier=br))
            print("try", chosen + [g], ll, flush=True)
        ll, g, br = min(trial)
        if ll < cur - 0.0002:
            chosen.append(g)
            remaining.remove(g)
            cur = ll
            log.append(dict(step=f"keep {g}", groups="+".join(chosen), dev_ll=ll, dev_brier=br))
        else:
            break
    pd.DataFrame(log).to_csv(os.path.join(RES, "improve_score_selection.csv"), index=False)
    mu2, coefs = corrected(d, mu_pre, f, [c for c in chosen if c in GROUPS], ALL_YEARS)
    coefs.to_csv(os.path.join(RES, "improve_score_coefs.csv"), index=False)
    # test, by competition, with bootstrap (info_experiments.compare: base vs corrected)
    out = []
    for lab, ys in (("dev 2016-2022", DEV_YEARS), ("test 2023-2026", TEST_YEARS)):
        for comp in ("AFL", "AFLW"):
            rows = np.where(ok & np.isin(yr, ys) & (d.comp == comp).to_numpy())[0]
            r = I.compare(d, mu, mu2, rows, f"score {comp} {lab}")
            r.update(comp=comp, period=lab, groups="+".join(chosen))
            out.append(r)
            print(r, flush=True)
    pd.DataFrame(out).to_csv(os.path.join(RES, "improve_score_compare.csv"), index=False)
    pr = pd.DataFrame(dict(comp=d.comp, date=d.date, home=d.home, away=d.away, year=d.year, margin=d.margin, total=d.total,
                           boost_m=mu[:, 0], boost_t=mu[:, 1], proj2_m=mu2[:, 0], proj2_t=mu2[:, 1]))
    for c in ("pv_lvl", "pv_dev", "pv_sum", "wx_rain", "wx_wind", "aflw_dm"):
        pr[c] = f[c].to_numpy()
    pr.to_csv(os.path.join(OUT, "proj2.csv.gz"), index=False)
    json.dump(dict(chosen=chosen, aflw_params=best_aflw, aflw_swap_weight=1 / 3, dev_years=DEV_YEARS, test_years=TEST_YEARS),
              open(os.path.join(RES, "improve_score_choice.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
