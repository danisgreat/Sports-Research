#!/usr/bin/env python3
"""Australian rules model boost: walk-forward validation, model selection, calibration, Monte Carlo, book-line test.

    python3 validate.py walk     # baseline (current approach) + boost variants, walk-forward 2008-2026 (reported 2016-2026)
    python3 validate.py export   # params/ + state/ for predict.py (fit on everything through 15 Dec 2026)
    python3 validate.py mc       # Monte Carlo: simulated outcome distributions for every test game -> results/simulation.json
    python3 validate.py book     # book-line final exam (BOOK_LINES.csv), never used for fitting or selection

Model choice uses 2016-2019 only ("selection years"); 2020-2026 are reported as untouched by any choice.
Private outputs: ~/sports_private_data/model_boost_2026_12_17/australian_rules/folds/.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from datetime import date

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "../../.."))
sys.path[:0] = [HERE, ROOT]
import model as M  # noqa: E402

PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/australian_rules")
FOLDS = os.path.join(PRIV, "folds")
RES = os.path.join(HERE, "results")
BOOK = "/tmp/claude-0/s/040641852826/scratchpad/book_lines/BOOK_LINES.csv"
WALK_YEARS = range(2008, 2027)
TEST_YEARS = range(2016, 2027)
SELECT_YEARS = range(2016, 2020)
KM = {"AFL": [-24.5, -12.5, -6.5, 0.5, 6.5, 12.5, 24.5], "AFLW": [-18.5, -9.5, -4.5, 0.5, 4.5, 9.5, 18.5]}
KT = {"AFL": [155.5, 165.5, 175.5, 185.5, 195.5], "AFLW": [65.5, 75.5, 85.5, 95.5]}
CORE = ["m_rate", "t_rate", "hga", "inter_diff", "km_diff", "fam_diff", "rest_diff", "final", "L"]
RESID_YEARS = 8


def load(with_stats=False):
    """The private games table, prepared. Lagged afltables statistics are off by default: stats_experiment.py showed
    they do not help (results/stats_experiment.csv)."""
    g = pd.read_csv(os.path.join(PRIV, "tables/games.csv"))
    g = g[(g.comp == "AFLW") | (g.season >= 1985)]
    d = M.prep(g)
    sp = os.path.join(PRIV, "tables/team_stats.csv")
    stats = pd.read_csv(sp) if with_stats and os.path.exists(sp) else None
    return d, stats


def params():
    return json.load(open(os.path.join(HERE, "params/rating.json")))["best"]


# ------------------------------------------------------------------ baseline: the repository's current approach
def walk_baseline(d, stats):
    from ml.sport_models import engine
    from ml.sport_models.refresh.fit import fit as rfit
    b, fields = M.baseline_frame(d, stats)
    x, ok, _ = engine.design("afl", b, fields)
    y = b[["u", "v"]].to_numpy(float)
    known = b.known.to_numpy()
    pred = np.full((len(b), 2), np.nan)
    for Y in WALK_YEARS:
        start = date(Y, 1, 1).toordinal()
        for comp in ("AFL", "AFLW"):
            cm = (d.comp == comp).to_numpy()
            tr = ok & (known <= start) & cm
            te = ok & (d.year == Y).to_numpy() & cm
            if tr.sum() < 100 or not te.any():
                continue
            model = rfit("afl", x[tr], y[tr], known[tr], start)
            pred[te] = engine.predict(model, x[te])
    return pred


def baseline_probs(d, pred):
    """engine.distribution(): kernel weights over the group's earlier out-of-time (pred, outcome) archive."""
    from ml.sport_models import engine
    out = {}
    for comp in ("AFL", "AFLW"):
        km, kt = np.array(KM[comp]), np.array(KT[comp])
        for Y in TEST_YEARS:
            start = date(Y, 1, 1).toordinal()
            cm = (d.comp == comp).to_numpy() & np.isfinite(pred[:, 0])
            arch = cm & (d.known.to_numpy() <= start)
            te = np.where(cm & (d.year == Y).to_numpy())[0]
            if arch.sum() < engine.MIN_ARCHIVE or not len(te):
                continue
            A = np.column_stack([pred[arch], d.margin.to_numpy()[arch], d.total.to_numpy()[arch]])
            for i in te:
                lab, w = engine.distribution("afl", A, pred[i])
                out[i] = (w @ (lab[:, [0]] > km[None, :]), w @ (lab[:, [1]] > kt[None, :]))
    return out


# ------------------------------------------------------------------ boost
def features(d, stats, p):
    r = M.rate(d, p)
    lag, _ = M.lagged(d, stats, r)
    X = M.design(d, r, lag)
    return r, X


def _ridge(X, y, w, alpha):
    mu = np.average(X, axis=0, weights=w)
    sd = np.sqrt(np.average((X - mu) ** 2, axis=0, weights=w))
    sd[sd < 1e-9] = 1.0
    Z = (X - mu) / sd
    sw = np.sqrt(w)[:, None]
    Za = np.column_stack([Z, np.ones(len(Z))]) * sw
    reg = alpha * np.eye(Z.shape[1] + 1)
    reg[-1, -1] = 0
    beta = np.linalg.solve(Za.T @ Za + reg, Za.T @ (y * sw[:, 0]))
    return dict(mu=mu, sd=sd, beta=beta)


def _ridge_pred(m, X):
    Z = (X - m["mu"]) / m["sd"]
    return np.column_stack([Z, np.ones(len(Z))]) @ m["beta"]


def walk_boost(d, X, variants=("rating", "ridge_core", "ridge_full", "gbm"), half_life=6.0, alpha=5.0, log=print):
    """Each 1 January: refit stage-2 models on earlier games (recency-weighted), predict that year."""
    from sklearn.ensemble import HistGradientBoostingRegressor
    n = len(d)
    out = {v: np.full((n, 2), np.nan) for v in variants}
    out["rating"][:] = X[["m_rate", "t_rate"]].to_numpy()
    full_cols = [c for c in X.columns if c != "aflw"]
    Xf = X[full_cols].to_numpy(float)
    Xc = X[CORE].to_numpy(float)
    y = d[["margin", "total"]].to_numpy(float)
    warm = ((d.comp == "AFL") & (d.year >= 1995)) | ((d.comp == "AFLW") & (d.year >= 2018))
    warm = warm.to_numpy()
    for Y in WALK_YEARS:
        start = date(Y, 1, 1).toordinal()
        tr_all = warm & (d.known.to_numpy() <= start)
        w_all = 0.5 ** ((start - d.day.to_numpy()) / (365.25 * half_life))
        for comp in ("AFL", "AFLW"):
            cm = (d.comp == comp).to_numpy()
            tr = tr_all & cm
            te = cm & (d.year == Y).to_numpy()
            if not te.any() or tr.sum() < 60:
                continue
            w = w_all[tr]
            if "ridge_core" in out:
                for j in range(2):
                    m = _ridge(Xc[tr], y[tr, j] - Xc[tr, j], w, alpha * (4 if comp == "AFLW" else 1))
                    out["ridge_core"][te, j] = Xc[te, j] + _ridge_pred(m, Xc[te])
            if "ridge_full" in out:
                Xtr = np.nan_to_num(Xf[tr] - np.nanmean(Xf[tr], axis=0)) if False else Xf[tr]
                fill = np.nanmean(Xf[tr_all], axis=0)
                fill = np.where(np.isfinite(fill), fill, 0.0)
                A = np.where(np.isfinite(Xf[tr]), Xf[tr], fill)
                B = np.where(np.isfinite(Xf[te]), Xf[te], fill)
                for j in range(2):
                    m = _ridge(A, y[tr, j] - A[:, j], w, alpha * (4 if comp == "AFLW" else 1))
                    out["ridge_full"][te, j] = B[:, j] + _ridge_pred(m, B)
        if "gbm" in out:
            # pooled over competitions, targets and point-scale features divided by the league level L
            te = (d.year == Y).to_numpy() & warm
            tr = tr_all
            if tr.sum() > 500 and te.any():
                Lv = X["L"].to_numpy()
                Z = X.copy()
                for c in ["m_rate", "t_rate", "hga", "rdiff", "rsum"]:
                    Z[c] = Z[c] / Lv
                Z = Z.drop(columns=["L"]).to_numpy(float)
                for j in range(2):
                    base = X[["m_rate", "t_rate"][j]].to_numpy()
                    tgt = (y[:, j] - base) / Lv
                    g = HistGradientBoostingRegressor(max_depth=3, learning_rate=0.04, max_iter=250, min_samples_leaf=60,
                                                      l2_regularization=1.0, loss="absolute_error" if j == 0 else "squared_error",
                                                      random_state=0)
                    g.fit(Z[tr], tgt[tr], sample_weight=w_all[tr])
                    out["gbm"][te, j] = base[te] + g.predict(Z[te]) * Lv[te]
        log(f"walk {Y}")
    return out


def combine(V):
    """The chosen model: equal-weight mean of the rating projection, ridge_core and gbm (rating where others missing)."""
    parts = [V[v] for v in ("rating", "ridge_core", "gbm") if v in V]
    mu = np.nanmean(np.stack(parts), axis=0)
    bad = ~np.isfinite(mu).all(axis=1)
    mu[bad] = V["rating"][bad]
    return mu


def boost_probs(d, mu):
    """Residual model per test year from the variant's own earlier out-of-time residuals (both comps pooled for the
    standardized shapes; scale ~ a + b*mu_t + c*AFLW). Returns {i: (p_margin_gt_k, p_total_gt_k)} and models by year."""
    out, models = {}, {}
    ok = np.isfinite(mu).all(axis=1)
    for Y in TEST_YEARS:
        start = date(Y, 1, 1).toordinal()
        rs = ok & (d.known.to_numpy() <= start) & (d.year >= Y - RESID_YEARS).to_numpy()
        rm = ResidualByComp(d[rs], mu[rs])
        models[Y] = rm
        for comp in ("AFL", "AFLW"):
            te = np.where(ok & (d.year == Y).to_numpy() & (d.comp == comp).to_numpy())[0]
            if not len(te):
                continue
            pm, pt = rm.cdf_probs(comp, mu[te, 0], mu[te, 1], KM[comp], KT[comp])
            for k_, i in enumerate(te):
                out[i] = (pm[k_], pt[k_])
    return out, models


class ResidualByComp:
    """One ResidualModel per competition when it has >= 400 residuals; otherwise the AFL shapes rescaled by the
    competition's own mean absolute residuals (or, with < 60 rows, AFL's scale per point of expected total)."""

    def __init__(self, dd, mu):
        self.m = {}
        afl = (dd.comp == "AFL").to_numpy()
        self.m["AFL"] = M.ResidualModel(mu[afl, 0], mu[afl, 1], dd.margin.to_numpy()[afl], dd.total.to_numpy()[afl])
        w = (dd.comp == "AFLW").to_numpy()
        if w.sum() >= 400:
            self.m["AFLW"] = M.ResidualModel(mu[w, 0], mu[w, 1], dd.margin.to_numpy()[w], dd.total.to_numpy()[w])
        else:
            base = self.m["AFL"]
            o = M.ResidualModel.__new__(M.ResidualModel)
            o.z, o.jitter = base.z, base.jitter
            if w.sum() >= 60:
                am = np.abs(dd.margin.to_numpy()[w] - mu[w, 0]).mean() * math.sqrt(math.pi / 2)
                at = np.abs(dd.total.to_numpy()[w] - mu[w, 1]).mean() * math.sqrt(math.pi / 2)
                o.cm, o.ct = np.array([am, 0.0]), np.array([at, 0.0])
            else:
                o.cm = np.array([0.0, base.scale(170.0)[0] / 170.0])
                o.ct = np.array([0.0, base.scale(170.0)[1] / 170.0])
            self.m["AFLW"] = o

    def cdf_probs(self, comp, mu_m, mu_t, km, kt):
        return self.m[comp].cdf_probs(mu_m, mu_t, km, kt)


# ------------------------------------------------------------------ metrics
def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (c - h, c + h)


def prob_metrics(d, idx, probs):
    """Log loss and Brier over the threshold grids for the rows idx (present in probs)."""
    ll, br, n = 0.0, 0.0, 0
    rows = []
    for i in idx:
        comp = d.comp.iat[i]
        pm, pt = probs[i]
        ym = d.margin.iat[i] > np.array(KM[comp])
        yt = d.total.iat[i] > np.array(KT[comp])
        p = np.clip(np.concatenate([pm, pt]), 1e-4, 1 - 1e-4)
        yy = np.concatenate([ym, yt]).astype(float)
        ll += -(yy * np.log(p) + (1 - yy) * np.log(1 - p)).sum()
        br += ((p - yy) ** 2).sum()
        n += len(p)
        rows.append((p, yy))
    return ll / max(n, 1), br / max(n, 1), n, rows


def summarise(d, name, mu, probs, years):
    res = []
    for comp in ("AFL", "AFLW"):
        for Y in list(years) + ["ALL_TEST", "SELECT_2016_2019", "UNTOUCHED_2020_2026"]:
            if Y == "ALL_TEST":
                ys = list(TEST_YEARS)
            elif Y == "SELECT_2016_2019":
                ys = list(SELECT_YEARS)
            elif Y == "UNTOUCHED_2020_2026":
                ys = list(range(2020, 2027))
            else:
                ys = [Y]
            m = (d.comp == comp).to_numpy() & d.year.isin(ys).to_numpy() & np.isfinite(mu).all(axis=1)
            idx = [i for i in np.where(m)[0] if i in probs]
            if not idx:
                continue
            em = d.margin.to_numpy()[idx] - mu[idx, 0]
            et = d.total.to_numpy()[idx] - mu[idx, 1]
            ll, br, n, _ = prob_metrics(d, idx, probs)
            won = d.margin.to_numpy()[idx] != 0
            acc = ((mu[idx, 0] > 0) == (d.margin.to_numpy()[idx] > 0))[won].mean()
            res.append(dict(model=name, comp=comp, years=str(Y), games=len(idx), margin_mae=np.abs(em).mean(),
                            margin_rmse=np.sqrt((em ** 2).mean()), total_mae=np.abs(et).mean(), total_rmse=np.sqrt((et ** 2).mean()),
                            total_bias=et.mean(), winner_acc=acc, logloss=ll, brier=br, prob_events=n))
    return res


def calib_table(d, name, probs, idx):
    _, _, _, rows = prob_metrics(d, idx, probs)
    p = np.concatenate([r[0] for r in rows])
    y = np.concatenate([r[1] for r in rows])
    q = np.minimum((p * 10).astype(int), 9)
    out = []
    for b in range(10):
        m = q == b
        if m.any():
            out.append(dict(model=name, bin=f"{b/10:.1f}-{(b+1)/10:.1f}", events=int(m.sum()), mean_p=p[m].mean(), observed=y[m].mean()))
    return out


def paired_ci(d, idx, pa, pb, B=2000, seed=1):
    """Bootstrap (by game) 95% interval of the log-loss difference a - b."""
    la = []
    lb = []
    for i in idx:
        comp = d.comp.iat[i]
        yy = np.concatenate([d.margin.iat[i] > np.array(KM[comp]), d.total.iat[i] > np.array(KT[comp])]).astype(float)
        for P, L in ((pa, la), (pb, lb)):
            p = np.clip(np.concatenate(P[i]), 1e-4, 1 - 1e-4)
            L.append(-(yy * np.log(p) + (1 - yy) * np.log(1 - p)).mean())
    diff = np.array(la) - np.array(lb)
    rng = np.random.default_rng(seed)
    bs = diff[rng.integers(0, len(diff), (B, len(diff)))].mean(axis=1)
    return diff.mean(), np.quantile(bs, 0.025), np.quantile(bs, 0.975)


def cmd_walk():
    t0 = time.time()
    os.makedirs(FOLDS, exist_ok=True)
    os.makedirs(RES, exist_ok=True)
    d, stats = load()
    p = params()
    print("rows", len(d), "stats", None if stats is None else len(stats), flush=True)
    bpred = walk_baseline(d, stats)
    print("baseline walk", round(time.time() - t0), flush=True)
    bprob = baseline_probs(d, bpred)
    print("baseline probs", round(time.time() - t0), flush=True)
    r, X = features(d, stats, p)
    V = walk_boost(d, X, log=lambda s: print(s, round(time.time() - t0), flush=True))
    print("boost walk", round(time.time() - t0), flush=True)
    # chosen model (see REPORT.md): mean of rating, ridge_core and gbm projections
    V["boost"] = combine(V)
    rows = summarise(d, "baseline_current", bpred, bprob, TEST_YEARS)
    probs = {"baseline_current": bprob}
    for v, mu in V.items():
        pr, _ = boost_probs(d, mu)
        probs[v] = pr
        rows += summarise(d, v, mu, pr, TEST_YEARS)
    met = pd.DataFrame(rows)
    met.to_csv(os.path.join(RES, "walkforward_metrics.csv"), index=False)
    # same-games comparison of the chosen model with the current approach, with a bootstrap interval
    common, cal = [], []
    for comp in ("AFL", "AFLW"):
        for label, ys in (("ALL_TEST", TEST_YEARS), ("SELECT_2016_2019", SELECT_YEARS), ("UNTOUCHED_2020_2026", range(2020, 2027))):
            idx = [i for i in np.where((d.comp == comp).to_numpy() & d.year.isin(list(ys)).to_numpy())[0]
                   if i in probs["baseline_current"] and i in probs["boost"]]
            if len(idx) < 20:
                continue
            row = dict(comp=comp, years=label, games=len(idx))
            for name, mu in (("baseline", bpred), ("boost", V["boost"])):
                ll, br, n, _ = prob_metrics(d, idx, probs["baseline_current" if name == "baseline" else "boost"])
                row.update({f"{name}_margin_mae": np.abs(d.margin.to_numpy()[idx] - mu[idx, 0]).mean(),
                            f"{name}_total_mae": np.abs(d.total.to_numpy()[idx] - mu[idx, 1]).mean(),
                            f"{name}_logloss": ll, f"{name}_brier": br})
            dm, lo, hi = paired_ci(d, idx, probs["boost"], probs["baseline_current"])
            row.update(logloss_diff=dm, diff_lo95=lo, diff_hi95=hi)
            common.append(row)
        idx = [i for i in np.where((d.comp == comp).to_numpy() & d.year.isin(list(TEST_YEARS)).to_numpy())[0]]
        for name in ("baseline_current", "boost"):
            cal += [dict(comp=comp, **r) for r in calib_table(d, name, probs[name], [i for i in idx if i in probs[name]])]
    pd.DataFrame(common).to_csv(os.path.join(RES, "same_games_vs_current.csv"), index=False)
    pd.DataFrame(cal).to_csv(os.path.join(RES, "calibration_deciles.csv"), index=False)
    print(pd.DataFrame(common).round(4).to_string(), flush=True)
    thr = []
    for comp in ("AFL", "AFLW"):
        idx = [i for i in np.where((d.comp == comp).to_numpy() & d.year.isin(list(TEST_YEARS)).to_numpy())[0] if i in probs["boost"]]
        P = np.array([np.concatenate(probs["boost"][i]) for i in idx])
        Y = np.array([np.concatenate([d.margin.iat[i] > np.array(KM[comp]), d.total.iat[i] > np.array(KT[comp])]) for i in idx]).astype(float)
        for j, (fam, k) in enumerate([("margin", k) for k in KM[comp]] + [("total", k) for k in KT[comp]]):
            p_ = np.clip(P[:, j], 1e-4, 1 - 1e-4)
            thr.append(dict(comp=comp, family=fam, threshold=k, games=len(idx), mean_p=p_.mean(), observed=Y[:, j].mean(),
                            logloss=-(Y[:, j] * np.log(p_) + (1 - Y[:, j]) * np.log(1 - p_)).mean(), brier=((p_ - Y[:, j]) ** 2).mean()))
    pd.DataFrame(thr).to_csv(os.path.join(RES, "thresholds_boost.csv"), index=False)
    keep = ["model", "comp", "years", "games", "margin_mae", "total_mae", "winner_acc", "logloss", "brier"]
    print(met[met.years.isin(["SELECT_2016_2019", "UNTOUCHED_2020_2026", "ALL_TEST"])][keep].round(4).to_string(), flush=True)
    fold = d[["comp", "date", "year", "home", "away", "hs", "as_", "margin", "total", "stage", "venue"]].copy()
    fold["base_m"], fold["base_t"] = bpred[:, 0], bpred[:, 1]
    for v, mu in V.items():
        fold[v + "_m"], fold[v + "_t"] = mu[:, 0], mu[:, 1]
    fold.to_csv(os.path.join(FOLDS, "walk_predictions.csv.gz"), index=False)
    json.dump({k: {int(i): [list(map(float, a)), list(map(float, b))] for i, (a, b) in v.items()} for k, v in probs.items()},
              open(os.path.join(FOLDS, "walk_probs.json"), "w"))
    print("done", round(time.time() - t0))



# ------------------------------------------------------------------ Monte Carlo + book-line test
NICK = {"swans": "Sydney", "giants": "Greater Western Sydney", "cats": "Geelong", "crows": "Adelaide", "power": "Port Adelaide",
        "eagles": "West Coast", "dockers": "Fremantle", "suns": "Gold Coast", "lions": "Brisbane Lions", "hawks": "Hawthorn",
        "magpies": "Collingwood", "pies": "Collingwood", "blues": "Carlton", "bombers": "Essendon", "demons": "Melbourne",
        "kangaroos": "North Melbourne", "roos": "North Melbourne", "tigers": "Richmond", "saints": "St Kilda",
        "bulldogs": "Western Bulldogs", "dogs": "Western Bulldogs"}


def team_name(x):
    """Owner/book spellings -> canonical club ("GWS GIANTS", "Gold Coast SUNS", "Walyalup", "Carlton W", "Eagles")."""
    import re
    import data as D
    t = re.sub(r"\(W\)|\bW\b|\bWomen\b|\bAFLW\b", "", str(x)).strip(" -/")
    t = re.sub(r"\s+", " ", t)
    for part in [t] + [p.strip() for p in re.split(r"[/()]", t) if p.strip()]:
        c = D.canon(part)
        if c in M_TEAMS:
            return c
        low = part.lower()
        for k, v in NICK.items():
            if low == k or low.endswith(" " + k):
                return v
        for team in M_TEAMS:
            if low == team.lower() or (len(low) >= 4 and team.lower().startswith(low)):
                return team
    return D.canon(t)


M_TEAMS = ["Adelaide", "Brisbane Lions", "Carlton", "Collingwood", "Essendon", "Fremantle", "Geelong", "Gold Coast",
           "Greater Western Sydney", "Hawthorn", "Melbourne", "North Melbourne", "Port Adelaide", "Richmond", "St Kilda",
           "Sydney", "West Coast", "Western Bulldogs"]


def _fold():
    d, _ = load()
    f = pd.read_csv(os.path.join(FOLDS, "walk_predictions.csv.gz"))
    assert (f.date.values == d.date.values).all()
    return d, f


def cmd_mc(draws_per_game=40000, seed=20261217):
    d, f = _fold()
    mu = f[["boost_m", "boost_t"]].to_numpy()
    _, models = boost_probs(d, mu)
    rng = np.random.default_rng(seed)
    total, rows = 0, []
    t0 = time.time()
    for Y in TEST_YEARS:
        for comp in ("AFL", "AFLW"):
            idx = np.where((d.year == Y).to_numpy() & (d.comp == comp).to_numpy() & np.isfinite(mu).all(axis=1))[0]
            rm = models[Y].m[comp]
            km, kt = np.array(KM[comp]), np.array(KT[comp])
            for i in idx:
                h, a = rm.simulate(mu[i, 0], mu[i, 1], draws_per_game, rng, final=bool(d.final.iat[i]))
                total += draws_per_game
                m_, t_ = h - a, h + a
                pm = (m_[:, None] > km).mean(axis=0)
                pt = (t_[:, None] > kt).mean(axis=0)
                pc_m, pc_t = rm.cdf_probs([mu[i, 0]], [mu[i, 1]], km, kt)
                rows.append(dict(comp=comp, year=Y, i=int(i), p_draw=float((m_ == 0).mean()), sim_mean_m=m_.mean(), sim_mean_t=t_.mean(),
                                 max_abs_sim_vs_cdf=float(max(np.abs(pm - pc_m[0]).max(), np.abs(pt - pc_t[0]).max())),
                                 obs_m=d.margin.iat[i], obs_t=d.total.iat[i],
                                 pit_m=float((m_ < d.margin.iat[i]).mean() + 0.5 * (m_ == d.margin.iat[i]).mean()),
                                 pit_t=float((t_ < d.total.iat[i]).mean() + 0.5 * (t_ == d.total.iat[i]).mean())))
    r = pd.DataFrame(rows)
    r.to_csv(os.path.join(FOLDS, "mc_games.csv"), index=False)
    summ = []
    for comp, g in r.groupby("comp"):
        hist_m = np.histogram(g.pit_m, bins=10, range=(0, 1))[0] / len(g)
        hist_t = np.histogram(g.pit_t, bins=10, range=(0, 1))[0] / len(g)
        summ.append(dict(comp=comp, games=len(g), draws_per_game=draws_per_game, sim_draw_rate=g.p_draw.mean(),
                         observed_draw_rate=float((g.obs_m == 0).mean()), max_abs_sim_vs_cdf=g.max_abs_sim_vs_cdf.max(),
                         mean_abs_sim_vs_cdf=g.max_abs_sim_vs_cdf.mean(),
                         pit_margin_deciles=" ".join(f"{x:.3f}" for x in hist_m), pit_total_deciles=" ".join(f"{x:.3f}" for x in hist_t)))
    pd.DataFrame(summ).to_csv(os.path.join(RES, "simulation_checks.csv"), index=False)
    print(pd.DataFrame(summ).to_string())
    sim = json.load(open(os.path.join(RES, "simulation.json"))) if os.path.exists(os.path.join(RES, "simulation.json")) else {}
    sim.update(dict(walkforward_game_draws=int(total), seconds=round(time.time() - t0, 1)))
    sim["draws"] = int(sim.get("walkforward_game_draws", 0) + sim.get("book_line_draws", 0) + sim.get("bootstrap_draws", 0))
    json.dump(sim, open(os.path.join(RES, "simulation.json"), "w"), indent=1)
    print(sim)


def match_book(b, d):
    """Book rows -> row index in the games table: same competition, same unordered club pair, game date within
    [date - 5, date + 1] (reporting dates are upper bounds); nearest date wins."""
    out = []
    for r in b.itertuples():
        comp = "AFLW" if "AFLW" in str(r.competition).upper() else "AFL"
        h, a = team_name(r.home), team_name(r.away)
        st = team_name(r.side_team) if isinstance(r.side_team, str) else ""
        day = date.fromisoformat(r.date).toordinal()
        cand = d[(d.comp == comp) & (d.day >= day - 5) & (d.day <= day + 1) &
                 (((d.home == h) & (d.away == a)) | ((d.home == a) & (d.away == h)))]
        if cand.empty:
            out.append((-1, comp, h, a, st))
            continue
        i = (cand.day - day).abs().idxmin()
        out.append((int(i), comp, h, a, st))
    return out


def cmd_book(draws=200000, seed=7, boot=100000):
    if not os.path.exists(BOOK):
        print("BOOK_LINES.csv not present:", BOOK)
        return
    d, f = _fold()
    mu = f[["boost_m", "boost_t"]].to_numpy()
    bmu = f[["base_m", "base_t"]].to_numpy()
    _, models = boost_probs(d, mu)
    b = pd.read_csv(BOOK)
    b = b[b.sport.eq("Australian Rules")].copy()
    b["row"] = np.arange(len(b))
    m = match_book(b, d)
    b["gi"] = [x[0] for x in m]
    b["comp"] = [x[1] for x in m]
    b["side_club"] = [x[4] for x in m]
    rng = np.random.default_rng(seed)
    sims = {}
    nd = 0
    recs = []
    from ml.sport_models import engine
    for r in b.itertuples():
        rec = dict(card_id=r.card_id, comp=r.comp, date=r.date, home=r.home, away=r.away, family=r.family, side=r.side,
                   line=r.line, result=r.result, synthetic_side=r.synthetic_side, cohort=r.cohort, matched=int(r.gi >= 0))
        if r.gi < 0 or r.result not in ("WIN", "LOSS", "PUSH"):
            recs.append(rec)
            continue
        i = r.gi
        Y = int(d.year.iat[i])
        rec.update(game_date=d.date.iat[i], game_home=d.home.iat[i], game_away=d.away.iat[i], hs=int(d.hs.iat[i]), as_=int(d.as_.iat[i]))
        if i not in sims:
            h, a = models[Y].m[r.comp].simulate(mu[i, 0], mu[i, 1], draws, rng, final=bool(d.final.iat[i]))
            sims[i] = (h - a, h + a)
            nd += draws
        ms, ts = sims[i]
        line = float(r.line) if pd.notna(r.line) else 0.0
        if r.family == "TOTAL":
            v, obs = (ts - line, d.total.iat[i] - line) if r.side == "OVER" else (line - ts, line - d.total.iat[i])
            bv = lambda lab: (lab[:, 1] - line) if r.side == "OVER" else (line - lab[:, 1])
        else:
            sign = 1.0 if r.side_club == d.home.iat[i] else -1.0
            if r.side_club not in (d.home.iat[i], d.away.iat[i]):
                sign = 1.0 if r.side == "HOME" else -1.0
            v, obs = sign * ms + line, sign * d.margin.iat[i] + line
            bv = lambda lab, sign=sign: sign * lab[:, 0] + line
        pw, pp = float((v > 0).mean()), float((v == 0).mean())
        rec.update(p_win=pw, p_push=pp, p=pw / max(1 - pp, 1e-9), model_result="WIN" if obs > 0 else ("PUSH" if obs == 0 else "LOSS"))
        # current approach (engine kernel archive) for the same row
        start = date(Y, 1, 1).toordinal()
        arch = (d.comp == r.comp).to_numpy() & np.isfinite(bmu[:, 0]) & (d.known.to_numpy() <= start)
        if np.isfinite(bmu[i]).all() and arch.sum() >= engine.MIN_ARCHIVE:
            A = np.column_stack([bmu[arch], d.margin.to_numpy()[arch], d.total.to_numpy()[arch]])
            lab, w = engine.distribution("afl", A, bmu[i])
            vv = bv(lab)
            pw_b, pp_b = float(w @ (vv > 0)), float(w @ (vv == 0))
            rec.update(p_baseline=pw_b / max(1 - pp_b, 1e-9))
        recs.append(rec)
    R = pd.DataFrame(recs)
    R.to_csv(os.path.join(RES, "book_lines_afl_rows.csv"), index=False)
    ok = R[R.matched.eq(1) & R.result.isin(["WIN", "LOSS"]) & R.p.notna()].copy()
    ok["y"] = ok.result.eq("WIN").astype(float)
    agree = (ok.result == ok.model_result).mean()
    # simpler, robust contract key: game + family + the HOME-oriented line (handicap) or total line
    def ckey(rr):
        if rr.family == "TOTAL":
            return (rr.game_date, rr.game_home, "TOTAL", float(rr.line))
        hl = float(rr.line) if rr.side_club_is_home else -float(rr.line)
        return (rr.game_date, rr.game_home, "HANDICAP", hl)
    ok["side_club_is_home"] = [team_name(b.side_team.iat[k]) == gh if isinstance(b.side_team.iat[k], str) else s_ == "HOME"
                               for k, gh, s_ in zip(ok.index, ok.game_home, ok.side)]
    ok["ckey"] = [ckey(rr) for rr in ok.itertuples()]
    out = {}

    def block(name, sel, pcol="p"):
        s = sel[sel[pcol].notna()]
        res = dict(rows=int(len(s)), brier=float(((s[pcol] - s.y) ** 2).mean()) if len(s) else None, brier_half=0.25)
        # per contract: the side with p > 0.5 (one of the two complementary rows)
        picks = s[s[pcol] > 0.5].drop_duplicates("ckey")
        for thr in (0.0, 0.03, 0.05, 0.08):
            pk = picks[(picks[pcol] - 0.5).abs() >= thr] if thr else picks
            k, n = int(pk.y.sum()), int(len(pk))
            lo, hi = wilson(k, n)
            res[f"picks_ge_{thr:.2f}"] = dict(n=n, hits=k, rate=(k / n if n else None), wilson95=[lo, hi], beats_52_38=bool(lo > 0.5238) if n else False)
        return res, picks

    out["all_rows"], picks = block("all", ok)
    out["unique_contracts_n"] = int(ok.ckey.nunique())
    for fam in ("HANDICAP", "TOTAL"):
        out[fam], _ = block(fam, ok[ok.family == fam])
    for comp in ("AFL", "AFLW"):
        out[comp], _ = block(comp, ok[ok.comp == comp])
    out["baseline_current"], bpicks = block("base", ok, "p_baseline")
    out["model_vs_log_grade_agreement"] = float(agree)
    # bootstrap by game of the pick hit rate, and the calibrated-model expectation (simulated outcomes from p)
    g = picks.groupby(["game_date", "game_home"]).agg(h=("y", "sum"), n=("y", "size"))
    H, N = g.h.to_numpy(), g.n.to_numpy()
    rs = np.random.default_rng(11)
    ix = rs.integers(0, len(g), (boot, len(g)))
    rates = H[ix].sum(axis=1) / N[ix].sum(axis=1)
    exp = rs.random((boot, len(picks))) < picks.p.to_numpy()[None, :]
    out["bootstrap_pick_rate"] = dict(resamples=boot, q025=float(np.quantile(rates, 0.025)), q975=float(np.quantile(rates, 0.975)),
                                      p_rate_le_52_38=float((rates <= 0.5238).mean()))
    out["if_model_calibrated_expected_rate"] = dict(mean=float(exp.mean()), q025=float(np.quantile(exp.mean(axis=1), 0.025)),
                                                    q975=float(np.quantile(exp.mean(axis=1), 0.975)))
    out["matched_rows"] = int(R.matched.sum())
    out["rows_total"] = int(len(R))
    json.dump(out, open(os.path.join(RES, "book_lines_test.json"), "w"), indent=1, default=float)
    print(json.dumps(out, indent=1, default=float))
    sim = json.load(open(os.path.join(RES, "simulation.json"))) if os.path.exists(os.path.join(RES, "simulation.json")) else {}
    sim.update(book_line_draws=int(nd), bootstrap_draws=int(boot * len(g) + boot * len(picks)))
    sim["draws"] = int(sim.get("walkforward_game_draws", 0) + sim["book_line_draws"] + sim["bootstrap_draws"])
    json.dump(sim, open(os.path.join(RES, "simulation.json"), "w"), indent=1)


def cmd_export(as_of="2026-12-16"):
    """Fit on every game known by 16 Dec 2026 (results through 15 Dec) and write params/ and state/ (plain JSON/CSV)."""
    import fitting as FT
    d, stats = load()
    g = pd.read_csv(os.path.join(PRIV, "tables/games.csv"))
    g = g[(g.comp == "AFLW") | (g.season >= 1985)]
    f = pd.read_csv(os.path.join(FOLDS, "walk_predictions.csv.gz"))
    resid = pd.DataFrame(dict(comp=f.comp, mu_m=f.boost_m, mu_t=f.boost_t, margin=f.margin, total=f.total, year=f.year))
    resid = resid[np.isfinite(resid.mu_m) & np.isfinite(resid.mu_t) & (resid.year >= 2018)]
    fit = FT.fit_all(g, params(), as_of, stats=stats, resid=resid)
    fit["built"] = dict(rows=int(len(d)), through=str(d.date.max()), model="mean(rating, ridge_core, gbm) + ResidualModel",
                        source="data.py games table (afltables bg3.txt AFL; AFL API AFLW)")
    os.makedirs(os.path.join(HERE, "params"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "state"), exist_ok=True)
    path = os.path.join(HERE, "params/model_2026_12_15.json")
    json.dump(fit, open(path, "w"), separators=(",", ":"), default=float)
    rows = []
    for comp, c in fit["comps"].items():
        for t, (A, Dd, last, ns) in c["teams"].items():
            if date.fromordinal(last).year < 2024:
                continue
            lg = c["lagged"].get(t, [None] * 6)
            rows.append(dict(comp=comp, team=t, attack=round(A, 3), defence=round(Dd, 3), strength=round(A + Dd, 3),
                             last_game=date.fromordinal(last).isoformat(), games_this_season=ns, form_resid=lg[0], accuracy=lg[1],
                             home_venue=(c["home_venue"].get(t) or [""])[0]))
    st = pd.DataFrame(rows).sort_values(["comp", "strength"], ascending=[True, False])
    st.to_csv(os.path.join(HERE, "state/team_state_2026_12_15.csv"), index=False)
    print(st.to_string())
    print("params bytes", os.path.getsize(path))

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "walk"
    {"walk": cmd_walk, "mc": cmd_mc, "book": cmd_book, "export": lambda: cmd_export()}[cmd]()
