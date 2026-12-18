"""Fit the chosen model on every game known by a cut-off date and serialise it as plain JSON (no pickles), so
predict.py can run from committed files on any machine. Also used by predict.py for as_of dates in the past when a
history table is available (then everything is refitted on games known before as_of: no look-ahead).

Chosen model = mean of (rating projection, ridge_core, gbm) for margin and total; outcome distribution = ResidualModel
per competition from the last RESID_YEARS of out-of-time residuals (from the walk-forward folds when exporting).
"""
from __future__ import annotations

import math
from datetime import date

import numpy as np
import pandas as pd

import model as M

CORE = ["m_rate", "t_rate", "hga", "inter_diff", "km_diff", "fam_diff", "rest_diff", "final", "L"]
GBM_SCALE = ["m_rate", "t_rate", "hga", "rdiff", "rsum"]
HALF_LIFE = 6.0
ALPHA = 5.0


def ridge(X, y, w, alpha):
    mu = np.average(X, axis=0, weights=w)
    sd = np.sqrt(np.average((X - mu) ** 2, axis=0, weights=w))
    sd[sd < 1e-9] = 1.0
    Z = (X - mu) / sd
    sw = np.sqrt(w)
    Za = np.column_stack([Z, np.ones(len(Z))]) * sw[:, None]
    reg = alpha * np.eye(Z.shape[1] + 1)
    reg[-1, -1] = 0
    beta = np.linalg.solve(Za.T @ Za + reg, Za.T @ (y * sw))
    return dict(mu=mu.tolist(), sd=sd.tolist(), beta=beta.tolist())


def ridge_pred(m, X):
    Z = (np.asarray(X, float) - np.asarray(m["mu"])) / np.asarray(m["sd"])
    return np.column_stack([Z, np.ones(len(Z))]) @ np.asarray(m["beta"])


def hgb_to_json(g):
    trees = []
    for it in g._predictors:
        nodes = it[0].nodes
        trees.append(dict(v=np.round(nodes["value"], 7).tolist(), f=nodes["feature_idx"].astype(int).tolist(),
                          t=np.round(nodes["num_threshold"], 9).tolist(), l=nodes["left"].astype(int).tolist(),
                          r=nodes["right"].astype(int).tolist(), leaf=nodes["is_leaf"].astype(int).tolist(),
                          ml=nodes["missing_go_to_left"].astype(int).tolist()))
    return dict(base=float(np.ravel(g._baseline_prediction)[0]), trees=trees)


def hgb_predict(j, X):
    X = np.atleast_2d(np.asarray(X, float))
    out = np.full(len(X), j["base"])
    for t in j["trees"]:
        for r in range(len(X)):
            n = 0
            while not t["leaf"][n]:
                x = X[r, t["f"][n]]
                go_left = t["ml"][n] if not np.isfinite(x) else x <= t["t"][n]
                n = t["l"][n] if go_left else t["r"][n]
            out[r] += t["v"][n]
    return out


def gbm_columns(X: pd.DataFrame, train):
    """Keep the original feature order, excluding columns absent throughout this training fold.

    Replays without player stats can have entirely missing lagged inputs. Histogram
    binning has no values from which to construct their thresholds. Retain partially
    observed inputs so trees can still learn missing-value directions.
    """
    available = X.loc[train].notna().any()
    return [c for c in X.columns if c != "L" and available[c]]


def gbm_matrix(X: pd.DataFrame, cols):
    Z = X.copy()
    Lv = Z["L"].to_numpy()
    for c in GBM_SCALE:
        Z[c] = Z[c] / Lv
    return Z[cols].to_numpy(float), Lv


def fit_all(games: pd.DataFrame, p: dict, as_of: str, stats=None, resid=None, with_gbm=True):
    """games: the private games table (data.py). Uses rows with date + 1 <= as_of. resid: optional DataFrame of
    out-of-time (comp, mu_m, mu_t, margin, total, year) rows for the residual model; otherwise in-sample residuals
    of the ensemble inflated by 3% (only for as_of replays)."""
    from sklearn.ensemble import HistGradientBoostingRegressor
    cut = date.fromisoformat(as_of[:10]).toordinal()
    d = M.prep(games)
    d = d[d.known <= cut].reset_index(drop=True)
    r, st = M.rate(d, p, return_state=True)
    lag, lst = M.lagged(d, stats, r)
    X = M.design(d, r, lag)
    y = d[["margin", "total"]].to_numpy(float)
    warm = (((d.comp == "AFL") & (d.year >= 1995)) | ((d.comp == "AFLW") & (d.year >= 2018))).to_numpy()
    w_all = 0.5 ** ((cut - d.day.to_numpy()) / (365.25 * HALF_LIFE))
    out = dict(as_of=as_of, params=p, comps={})
    gbm_cols = gbm_columns(X, warm)
    gj = None
    if with_gbm and warm.sum() > 500:
        Z, Lv = gbm_matrix(X, gbm_cols)
        gj = []
        for j in range(2):
            base = X[["m_rate", "t_rate"][j]].to_numpy()
            g = HistGradientBoostingRegressor(max_depth=3, learning_rate=0.04, max_iter=250, min_samples_leaf=60,
                                              l2_regularization=1.0, loss="absolute_error" if j == 0 else "squared_error",
                                              random_state=0)
            g.fit(Z[warm], ((y[:, j] - base) / Lv)[warm], sample_weight=w_all[warm])
            gj.append(hgb_to_json(g))
    out["gbm"] = dict(cols=gbm_cols, models=gj)
    for comp in sorted(set(d.comp)):
        cm = (d.comp == comp).to_numpy()
        tr = warm & cm
        Xc = X[CORE].to_numpy(float)
        rid = None
        if tr.sum() >= 60:
            rid = [ridge(Xc[tr], y[tr, j] - Xc[tr, j], w_all[tr], ALPHA * (4 if comp == "AFLW" else 1)) for j in range(2)]
        A = {t: [st["A"][(c, t)], st["D"][(c, t)], int(st["last"][(c, t)]), int(st["nseas"][(c, t)])]
             for (c, t) in st["A"] if c == comp}
        lagged_state = {}
        for (c, t), s in lst.items():
            if c == comp:
                with np.errstate(invalid="ignore", divide="ignore"):
                    v = np.where(s["wv"] > 0.5, s["v"] / s["wv"], np.nan)
                lagged_state[t] = [None if not np.isfinite(x) else round(float(x), 5) for x in v]
        # venue familiarity: dates (ordinal) of each team's games per venue in the last 3 years
        fam = {}
        recent = d[cm & (d.day > cut - 3 * 365)]
        for t_col in ("home", "away"):
            for (t, v), g in recent.groupby([t_col, "venue"]):
                fam.setdefault(t, {}).setdefault(v, []).extend(int(x) for x in g.day)
        home_venues = {}
        hv = d[cm & (d.day > cut - 2 * 365) & (d.home_state == d.venue_state)]
        for t, g in hv.groupby("home"):
            vc = g.venue.value_counts()
            home_venues[t] = [vc.index[0], g[g.venue == vc.index[0]].venue_state.iat[0]]
        out["comps"][comp] = dict(L=st["L"][comp], PPS=st["PPS"][comp], teams=A, lagged=lagged_state, ridge=rid,
                                  familiarity=fam, home_venue=home_venues, last_day=int(d.day[cm].max()),
                                  lenf=M.length_factor(comp, as_of))
    # residual model
    rm = {}
    if resid is None:
        mu = predict_frame(out, d, X)
        resid = pd.DataFrame(dict(comp=d.comp, mu_m=mu[:, 0] , mu_t=mu[:, 1], margin=d.margin, total=d.total, year=d.year))
        resid = resid[warm]
        infl = 1.03
    else:
        infl = 1.0
    for comp in sorted(set(d.comp)):
        rr = resid[(resid.comp == comp) & (resid.year >= int(as_of[:4]) - 8)]
        if len(rr) < 60:
            rr = resid[resid.comp == "AFL"].tail(1500)
        o = M.ResidualModel(rr.mu_m.to_numpy(), rr.mu_t.to_numpy(), rr.margin.to_numpy(), rr.total.to_numpy())
        o.cm, o.ct = o.cm * infl, o.ct * infl
        if comp != "AFL" and (resid.comp == comp).sum() < 60:
            o.cm = o.cm * 0.55
            o.ct = o.ct * 0.55
        rm[comp] = o.to_json()
    out["residual"] = rm
    return out


def predict_frame(fit: dict, d: pd.DataFrame, X: pd.DataFrame):
    """Ensemble projection for rows already featurised (used for in-sample residuals)."""
    parts = [X[["m_rate", "t_rate"]].to_numpy(float)]
    rp = np.full((len(d), 2), np.nan)
    for comp, c in fit["comps"].items():
        m = (d.comp == comp).to_numpy()
        if c["ridge"] and m.any():
            Xc = X.loc[m, CORE].to_numpy(float)
            for j in range(2):
                rp[m, j] = Xc[:, j] + ridge_pred(c["ridge"][j], Xc)
    parts.append(rp)
    if fit["gbm"]["models"]:
        Z, Lv = gbm_matrix(X, fit["gbm"]["cols"])
        gp = np.column_stack([X[["m_rate", "t_rate"][j]].to_numpy() + hgb_predict(fit["gbm"]["models"][j], Z) * Lv for j in range(2)])
        parts.append(gp)
    mu = np.nanmean(np.stack(parts), axis=0)
    return mu
