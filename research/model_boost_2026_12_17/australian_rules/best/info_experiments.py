#!/usr/bin/env python3
"""Does pre-game information improve the Australian rules model out of time? (research only, 18 December 2026)

    OMP_NUM_THREADS=1 python3 info_experiments.py          # writes results/info_*.csv and the private feature table

Inputs measured (each on top of the out-of-time "boost" projections in folds/walk_predictions.csv.gz):
  SELECTION  team selection strength: the sum of the 22 best player values in the named team, minus the team's average of
             that sum over its previous 5 games (so only the change in personnel counts; the rating already has the team's
             usual strength). Player value = shrunk, exponentially weighted mean of a fantasy-style score per game
             (kicks 3, handballs 2, marks 3, tackles 4, frees for 1, frees against -3, hitouts 1, goals 6, behinds 1),
             scaled to a full game by %-of-game played, over the player's earlier games only. AFL 2013-2026 (afltables).
  WEATHER    rain (mm) over the 3 hours from the bounce and wind speed, from the Open-Meteo archive ("observed": an upper
             bound on what a pre-game forecast gives; Open-Meteo's "historical forecast" series was fetched too and is
             identical hour for hour, so no separate forecast test was possible). Docklands (roof) gets rain 0.
             AFL and AFLW 2014-2026.
  UMPIRES    not used for p: the field umpire panel changes every week and is named on Thursday; a quick check of
             umpire-crew total residuals is reported for completeness.
Protocol: an input enters only through a linear correction of the residual (result - projection), refitted each 1 January
on earlier years only (expanding window). Test years 2016-2026 (selection, weather observed) and 2022-2026 (forecast).
Metrics: margin/total MAE and the grid log loss of validate.prob_metrics, with the residual distribution of
validate.boost_probs re-run on the corrected projections; game-bootstrap 95% intervals of the change.
Against the market: the same correction tested on (result - Betfair closing median), 2021-2026 (closing.py tables).
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
sys.path[:0] = [SPORT, HERE]
import validate as V  # noqa: E402

PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/australian_rules")
BT = os.path.join(PRIV, "best", "tables")
RES = os.path.join(HERE, "results")

PRIOR, K_SHRINK, DECAY, KEEP = 50.0, 4.0, 0.93, 30
TOPN, BASE_N = 22, 5


def player_values(pg: pd.DataFrame) -> pd.DataFrame:
    """value_before: each player's value using only his earlier games (shrunk EW mean of full-game fantasy rate)."""
    pg = pg.sort_values(["date", "team", "player_id"]).reset_index(drop=True)
    pct = pg.pct.where(pg.pct > 0, 80.0).clip(lower=40.0)
    pg["rate"] = (pg.fantasy * 100.0 / pct).clip(upper=220.0)
    val = np.empty(len(pg))
    hist: dict[str, list] = {}
    for i, (pid, x) in enumerate(zip(pg.player_id.to_numpy(), pg.rate.to_numpy())):
        h = hist.get(pid)
        if h:
            w = DECAY ** np.arange(len(h) - 1, -1, -1)
            val[i] = (np.dot(w, h) + K_SHRINK * PRIOR) / (w.sum() + K_SHRINK)
        else:
            val[i] = PRIOR
        h = hist.setdefault(pid, [])
        h.append(x)
        if len(h) > KEEP:
            del h[0]
    pg["value_before"] = val
    return pg, hist


def current_values(hist: dict) -> dict:
    out = {}
    for pid, h in hist.items():
        w = DECAY ** np.arange(len(h) - 1, -1, -1)
        out[pid] = (np.dot(w, h) + K_SHRINK * PRIOR) / (w.sum() + K_SHRINK)
    return out


def team_strength(pg: pd.DataFrame) -> pd.DataFrame:
    s = (pg.sort_values("value_before", ascending=False).groupby(["date", "home", "away", "team"])
         .value_before.apply(lambda v: v.iloc[:TOPN].sum() + PRIOR * max(TOPN - len(v), 0)).rename("S").reset_index())
    s = s.sort_values(["team", "date"]).reset_index(drop=True)
    s["B"] = s.groupby("team").S.transform(lambda x: x.shift(1).rolling(BASE_N, min_periods=1).mean())
    s["dev"] = s.S - s.B
    return s


def selection_table() -> pd.DataFrame:
    pg = pd.read_csv(os.path.join(BT, "player_games.csv"))
    pg, _ = player_values(pg)
    s = team_strength(pg)
    h = s[s.team == s.home][["date", "home", "away", "S", "dev"]].rename(columns={"S": "S_h", "dev": "dev_h"})
    a = s[s.team == s.away][["date", "home", "away", "S", "dev"]].rename(columns={"S": "S_a", "dev": "dev_a"})
    g = h.merge(a, on=["date", "home", "away"])
    g["sel_diff"] = g.dev_h - g.dev_a
    g["sel_sum"] = g.dev_h + g.dev_a
    g["lvl_diff"] = g.S_h - g.S_a
    return g


def load_base() -> tuple[pd.DataFrame, np.ndarray]:
    d, _ = V.load()
    w = pd.read_csv(os.path.join(PRIV, "folds", "walk_predictions.csv.gz"))
    assert len(w) == len(d) and (w.home.to_numpy() == d.home.to_numpy()).all() and (w.date.to_numpy() == d.date.to_numpy()).all()
    d = d.reset_index(drop=True)
    mu = w[["boost_m", "boost_t"]].to_numpy(float)
    return d, mu


def expanding_fit(d, resid, X, ok, first_test, years):
    """Per test year Y: OLS of resid on X over rows with year < Y (and ok); returns correction for rows in Y and coefs."""
    corr = np.zeros(len(d))
    coefs = []
    for Y in years:
        tr = ok & (d.year.to_numpy() < Y)
        te = ok & (d.year.to_numpy() == Y)
        if tr.sum() < 100 or not te.any():
            continue
        A = np.column_stack([np.ones(tr.sum()), X[tr]])
        b, *_ = np.linalg.lstsq(A, resid[tr], rcond=None)
        corr[te] = np.column_stack([np.ones(te.sum()), X[te]]) @ b
        r = resid[tr] - A @ b
        se = np.sqrt(np.diag(np.linalg.inv(A.T @ A)) * r.var())
        coefs.append(dict(year=Y, n_train=int(tr.sum()), **{f"b{j}": b[j] for j in range(len(b))},
                          **{f"se{j}": se[j] for j in range(len(b))}))
    return corr, pd.DataFrame(coefs)


def compare(d, mu0, mu1, rows, label, B=2000):
    """MAE and grid log loss of base vs corrected projections on rows (indices)."""
    p0, _ = V.boost_probs(d, mu0)
    p1, _ = V.boost_probs(d, mu1)
    idx = [i for i in rows if i in p0 and i in p1]
    if not idx:
        return None
    ll0, br0, _, _ = V.prob_metrics(d, idx, p0)
    ll1, br1, _, _ = V.prob_metrics(d, idx, p1)
    dm, lo, hi = V.paired_ci(d, idx, p1, p0, B=B)
    ix = np.array(idx)
    em0 = np.abs(d.margin.to_numpy()[ix] - mu0[ix, 0]); em1 = np.abs(d.margin.to_numpy()[ix] - mu1[ix, 0])
    et0 = np.abs(d.total.to_numpy()[ix] - mu0[ix, 1]); et1 = np.abs(d.total.to_numpy()[ix] - mu1[ix, 1])
    rng = np.random.default_rng(3)
    bs = rng.integers(0, len(ix), (B, len(ix)))
    dmm = (em1 - em0)[bs].mean(axis=1); dtt = (et1 - et0)[bs].mean(axis=1)
    return dict(test=label, games=len(idx), margin_mae_base=em0.mean(), margin_mae_info=em1.mean(),
                margin_mae_change=(em1 - em0).mean(), margin_mae_lo=np.quantile(dmm, .025), margin_mae_hi=np.quantile(dmm, .975),
                total_mae_base=et0.mean(), total_mae_info=et1.mean(), total_mae_change=(et1 - et0).mean(),
                total_mae_lo=np.quantile(dtt, .025), total_mae_hi=np.quantile(dtt, .975),
                logloss_base=ll0, logloss_info=ll1, logloss_change=dm, logloss_lo=lo, logloss_hi=hi, brier_base=br0, brier_info=br1)


def main():
    os.makedirs(RES, exist_ok=True)
    d, mu = load_base()
    key = d.date.astype(str) + "|" + d.home + "|" + d.away
    out_rows, coef_rows = [], []

    # ---------------- selection
    sel = selection_table()
    sel["key"] = sel.date.astype(str) + "|" + sel.home + "|" + sel.away
    sel.to_csv(os.path.join(BT, "selection_features.csv"), index=False)
    m = key.map(sel.set_index("key").sel_diff)
    s_sum = key.map(sel.set_index("key").sel_sum)
    lvl = key.map(sel.set_index("key").lvl_diff)
    print("selection matched", m.notna().sum(), "of AFL 2013+", ((d.comp == "AFL") & (d.year >= 2013)).sum())
    ok = m.notna().to_numpy() & np.isfinite(mu).all(axis=1) & (d.year.to_numpy() >= 2015)
    rm = d.margin.to_numpy() - mu[:, 0]
    rt = d.total.to_numpy() - mu[:, 1]
    years = range(2016, 2027)
    for name, X, target in (("SEL_dev_margin", m.to_numpy()[:, None], "m"), ("SEL_dev+level_margin", np.column_stack([m, lvl]), "m"),
                            ("SEL_sum_total", s_sum.to_numpy()[:, None], "t")):
        Xf = np.nan_to_num(X)
        corr, cf = expanding_fit(d, rm if target == "m" else rt, Xf, ok, 2016, years)
        cf["test"] = name
        coef_rows.append(cf)
        mu1 = mu.copy()
        mu1[:, 0 if target == "m" else 1] += np.where(ok, corr, 0.0)
        for lab, ys in (("2016-2026", years), ("2016-2019 (dev)", range(2016, 2020)), ("2020-2026", range(2020, 2027)),
                        ("2023-2026 (test)", range(2023, 2027))):
            rows = np.where(ok & d.year.isin(list(ys)).to_numpy())[0]
            r = compare(d, mu, mu1, rows, f"{name} {lab}")
            if r:
                out_rows.append(r)
                print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()}, flush=True)

    # ---------------- weather
    wpath = os.path.join(BT, "weather_games.csv")
    if os.path.exists(wpath):
        w = pd.read_csv(wpath)
        w["key"] = w.date.astype(str) + "|" + w.home + "|" + w.away
        w = w.drop_duplicates("key").set_index("key")
        for src in ("obs",):   # Open-Meteo's "historical forecast" equals its archive hour for hour here (checked), so one source
            if f"{src}_rain" not in w:
                continue
            rain = key.map(w[f"{src}_rain"]).to_numpy(float)
            wind = key.map(w[f"{src}_wind"]).to_numpy(float)
            roof = key.map(w.roofed).fillna(0).to_numpy(float)
            rain = np.where(roof > 0, 0.0, rain)
            wind = np.where(roof > 0, 0.0, wind)
            okw = np.isfinite(rain) & np.isfinite(mu).all(axis=1)
            # scale-free: rain effect as a share of the expected total (AFLW totals are about 0.4x AFL)
            Xw = np.column_stack([np.log1p(np.nan_to_num(rain)) * mu[:, 1] / 100, np.nan_to_num(wind) * mu[:, 1] / 100 / 10])
            yrs = range(2016, 2027) if src == "obs" else range(2022, 2027)
            corr, cf = expanding_fit(d, rt, Xw, okw, yrs[0], yrs)
            cf["test"] = f"WEATHER_{src}_total"
            coef_rows.append(cf)
            mu1 = mu.copy()
            mu1[:, 1] += np.where(okw, corr, 0.0)
            labs = [("2016-2026", range(2016, 2027)), ("2023-2026 (test)", range(2023, 2027))] if src == "obs" else \
                [("2022-2026", range(2022, 2027)), ("2023-2026 (test)", range(2023, 2027))]
            for lab, ys in labs:
                for comp in ("AFL", "AFLW", "both"):
                    cm = np.ones(len(d), bool) if comp == "both" else (d.comp == comp).to_numpy()
                    rows = np.where(okw & cm & d.year.isin(list(ys)).to_numpy())[0]
                    r = compare(d, mu, mu1, rows, f"WEATHER_{src} {comp} {lab}")
                    if r:
                        out_rows.append(r)
                        print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()}, flush=True)
            # wet-game descriptive: residual of total by rain bucket (outdoor games)
            bucket = pd.cut(np.where(okw, rain, np.nan), [-0.01, 0.1, 1, 3, 100], labels=["dry", "0.1-1mm", "1-3mm", ">3mm"])
            tab = pd.DataFrame(dict(comp=d.comp, b=bucket, r=rt, rel=rt / mu[:, 1], y=d.year))[okw & (d.year >= 2014).to_numpy()]
            tab = tab.groupby(["comp", "b"], observed=True).agg(games=("r", "size"), mean_total_resid=("r", "mean"),
                                                                mean_rel_resid=("rel", "mean")).reset_index()
            tab["source"] = src
            tab.to_csv(os.path.join(RES, f"info_weather_buckets_{src}.csv"), index=False)
            print(tab.to_string())
    pd.DataFrame(out_rows).to_csv(os.path.join(RES, "info_ablation_model.csv"), index=False)
    pd.concat(coef_rows).to_csv(os.path.join(RES, "info_coefficients.csv"), index=False)
    market_check(d, mu, key, sel, wpath)


def market_check(d, mu, key, sel, wpath):
    """Against the Betfair close (2021-2026): does the input explain (result - closing median)?"""
    t = pd.read_csv(os.path.join(PRIV, "market", "table.csv"))
    t["key"] = t.date.astype(str) + "|" + t.home + "|" + t.away
    t["hc_close"] = t.hc_m1.fillna(t.hc_m30)
    t["tot_close"] = t.tot_m1.fillna(t.tot_m30)
    t = t.merge(sel[["key", "sel_diff", "sel_sum"]], on="key", how="left")
    if os.path.exists(wpath):
        w = pd.read_csv(wpath)
        w["key"] = w.date.astype(str) + "|" + w.home + "|" + w.away
        w = w.drop_duplicates("key")[["key", "roofed"] + [c for c in w if c.endswith("_rain") or c.endswith("_wind")]]
        t = t.merge(w, on="key", how="left")
    rows = []
    dev = t.date < "2024-09-01"
    for name, y, cols, tgt in (("SEL margin vs close", t.margin - t.hc_close, ["sel_diff"], "HANDICAP"),
                               ("SEL total vs close", t.total - t.tot_close, ["sel_sum"], "TOTAL"),
                               ("WEATHER obs total vs close", t.total - t.tot_close, ["obs_rain"], "TOTAL"),
                               ("MODEL gap margin vs close", t.margin - t.hc_close, ["gapm"], "HANDICAP"),
                               ("MODEL gap total vs close", t.total - t.tot_close, ["gapt"], "TOTAL"),
                               ("MARKET prices selection: (close - model) margin", t.hc_close - t.model_m, ["sel_diff"], "HANDICAP"),
                               ("MARKET prices weather: (close - model) total", t.tot_close - t.model_t, ["obs_rain"], "TOTAL")):
        t["gapm"] = t.model_m - t.hc_close
        t["gapt"] = t.model_t - t.tot_close
        if not all(c in t for c in cols):
            continue
        X = t[cols].copy()
        for c in cols:
            if c.endswith("_rain"):
                X[c] = np.where(t.roofed.fillna(0) > 0, 0.0, np.log1p(X[c]))
        for comp in ("AFL", "AFLW"):
            for per, msk in (("dev 2021-Aug 2024", dev), ("test Sep 2024-2026", ~dev), ("all 2021-2026", dev | ~dev)):
                ok = msk & (t.comp == comp) & y.notna() & X.notna().all(axis=1)
                if ok.sum() < 30:
                    continue
                A = np.column_stack([np.ones(ok.sum()), X[ok].to_numpy(float)])
                b, *_ = np.linalg.lstsq(A, y[ok].to_numpy(float), rcond=None)
                r = y[ok].to_numpy(float) - A @ b
                se = np.sqrt(np.diag(np.linalg.inv(A.T @ A)) * r.var())
                rows.append(dict(test=name, market=tgt, comp=comp, period=per, n=int(ok.sum()), slope=b[1], se=se[1],
                                 t=b[1] / se[1], mean_input=float(X[ok].iloc[:, 0].mean())))
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(RES, "info_vs_close.csv"), index=False)
    print(out.to_string())


if __name__ == "__main__":
    main()
