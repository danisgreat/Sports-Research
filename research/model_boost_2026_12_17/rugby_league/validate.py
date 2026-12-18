"""Walk-forward validation, model selection, calibration, Monte Carlo and the book-line test for rugby league.

    python validate.py            # needs search.py grid output (private) and the GAMES table (data.py build)

Writes results/*.csv, results/simulation.json (repository, small) and fold predictions (private).
Every number reported for a test year uses only games before 1 January of that year for any fitted or selected
setting, and only games dated at least one day earlier for team state.
"""
from __future__ import annotations

import json
import sys
from dataclasses import asdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model  # noqa: E402
import search  # noqa: E402

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_league"
RES = HERE / "results"
TEST_YEARS = list(range(2016, 2027))
WINDOW = 6                                     # selection window: years Y-6 .. Y-1
MARGIN_K = np.array([-14.5, -8.5, -4.5, -1.5, 0.0, 1.5, 4.5, 8.5, 14.5])   # P(margin > k); 0.0 = home win
TOTAL_D = np.array([-10.0, -6.0, -3.0, 0.0, 3.0, 6.0, 10.0])               # offsets from the group's typical total
BOOK = Path("/tmp/claude-0/s/040641852826/scratchpad/book_lines/BOOK_LINES.csv")
NMIN = None           # set by set_nmin(g): min team games in the pool over the previous 3 years
USE_EXP = False       # tried: neutral on the 2013-2015 selection years, so not used


def set_nmin(g):
    global NMIN
    NMIN = model.recent_counts(g)


SEL_POOLS = ["NRL", "UK", "NSW_CUP", "QLD_CUP", "INTL", "NRLW", "W_SL", "W_STATE", "W_INTL", "ORIGIN", "W_ORIGIN"]


def ystart(y):
    return date(y, 1, 1).toordinal()


# ------------------------------------------------------------------ 1. select rating settings per year and pool
def select(g, EM, ET):
    """For each test year and pool: the grid index minimising earlier-window MSE (margin and total separately)."""
    yr = g.year.to_numpy()
    pools = g.pool.to_numpy()
    m, t = g.margin.to_numpy(float), g.total.to_numpy(float)
    em_sel = np.full(len(g), np.nan)
    et_sel = np.full(len(g), np.nan)
    choice = []
    for Y in range(2008, 2027):
        win = (yr >= Y - WINDOW) & (yr < Y) & (g.day.to_numpy() + 1 <= ystart(Y))
        # global loss: sum over pools of MSE / pool variance
        glob_m = np.zeros(len(EM))
        glob_t = np.zeros(len(EM))
        for p in SEL_POOLS:
            w = win & (pools == p)
            if w.sum() < 30:
                continue
            glob_m += ((EM[:, w] - m[w]) ** 2).mean(1) / max(m[w].var(), 1)
            glob_t += ((ET[:, w] - t[w]) ** 2).mean(1) / max(t[w].var(), 1)
        for p in SEL_POOLS:
            w = win & (pools == p)
            test = (yr == Y) & (pools == p)
            if not test.any():
                continue
            if w.sum() >= 400:
                im = int(np.argmin(((EM[:, w] - m[w]) ** 2).mean(1)))
                it = int(np.argmin(((ET[:, w] - t[w]) ** 2).mean(1)))
                how = "pool"
            else:
                im, it, how = int(np.argmin(glob_m)), int(np.argmin(glob_t)), "global"
            em_sel[test] = EM[im, test]
            et_sel[test] = ET[it, test]
            choice.append(dict(year=Y, pool=p, margin_cfg=im, total_cfg=it, basis=how, window_games=int(w.sum())))
    return em_sel, et_sel, pd.DataFrame(choice)


# ------------------------------------------------------------------ 2. second layer (stack) and blends
def stack(g, em, et, feats, base=None, alpha=30.0):
    """Ridge per pool family on [em, et, rating features (+ baseline projection)], fitted on earlier years' OOS rows."""
    yr = g.year.to_numpy()
    X = np.column_stack([em, et, feats] + ([base] if base is not None else []))
    ok = np.isfinite(X).all(1)
    pm, pt = np.full(len(g), np.nan), np.full(len(g), np.nan)
    fam = np.where(g.pool.isin(["NRL", "NSW_CUP", "QLD_CUP", "UK"]), g.pool, np.where(g.pool.str.startswith("W"), "W", "REP"))
    for Y in range(2010, 2027):
        tr_all = ok & (yr < Y) & (yr >= Y - 8)
        for f in np.unique(fam):
            tr = tr_all & (fam == f)
            te = ok & (yr == Y) & (fam == f)
            if tr.sum() < 200 or not te.any():
                continue
            mm = model.ridge_fit(X[tr], g.margin.to_numpy(float)[tr], alpha=alpha)
            mt = model.ridge_fit(X[tr], g.total.to_numpy(float)[tr], alpha=alpha)
            pm[te] = model.ridge_predict(mm, X[te])
            pt[te] = model.ridge_predict(mt, X[te])
    return pm, pt


def gbm(g, em, et, feats):
    from sklearn.ensemble import HistGradientBoostingRegressor
    yr = g.year.to_numpy()
    poolcode = g.pool.astype("category").cat.codes.to_numpy()
    X = np.column_stack([em, et, feats, poolcode])
    ok = np.isfinite(X[:, :2]).all(1)
    pm, pt = np.full(len(g), np.nan), np.full(len(g), np.nan)
    for Y in TEST_YEARS:
        tr = ok & (yr < Y) & (yr >= Y - 10)
        te = ok & (yr == Y)
        for tgt, out in ((g.margin.to_numpy(float), pm), (g.total.to_numpy(float), pt)):
            r = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=80,
                                              l2_regularization=1.0, categorical_features=[X.shape[1] - 1],
                                              random_state=0)
            r.fit(X[tr], tgt[tr])
            out[te] = r.predict(X[te])
    return pm, pt


# ------------------------------------------------------------------ 3. distributions (fitted on earlier years only)
def dist_settings(g, mu_m, mu_t, Y):
    """Per pool: margin sd, total sd (with a slope on the expected total), t-kernel df; lump weights by sex.
    Uses rows of years Y-WINDOW..Y-1 only."""
    yr = g.year.to_numpy()
    win = (yr >= Y - WINDOW) & (yr < Y) & np.isfinite(mu_m) & np.isfinite(mu_t)
    out = {}
    women = g.pool.str.startswith("W").to_numpy() | (g.pool == "NRLW").to_numpy()
    lumps = {}
    for sex, msk in (("M", ~women), ("W", women)):
        w = win & msk
        if w.sum() < 300:
            w = win
        lumps[sex] = (model.margin_lumps(g.margin.to_numpy()[w]), model.total_lumps(g.total.to_numpy()[w]))
    mm, tt = g.margin.to_numpy(float), g.total.to_numpy(float)
    allres_m = (mm - mu_m)[win]
    allres_t = (tt - mu_t)[win]
    for p in SEL_POOLS:
        w = win & (g.pool.to_numpy() == p)
        if w.sum() >= 150:
            rm, rt = (mm - mu_m)[w], (tt - mu_t)[w]
            sdm, sdt = float(np.sqrt(np.mean(rm ** 2))), float(np.sqrt(np.mean(rt ** 2)))
            # heteroscedastic margin sd: grows with the size of the expected margin
            am = np.abs(mu_m[w])
            b = float(np.clip(np.polyfit(am, np.abs(rm), 1)[0] / max(np.mean(np.abs(rm)), 1e-6), 0, 0.05))
            bt = float(np.clip(np.polyfit(mu_t[w], np.abs(rt), 1)[0] / max(np.mean(np.abs(rt)), 1e-6), 0, 0.03))
            n = int(w.sum())
        else:
            sdm, sdt = float(np.sqrt(np.mean(allres_m ** 2))), float(np.sqrt(np.mean(allres_t ** 2)))
            b, bt, n = 0.0, 0.0, int(w.sum())
            am = np.abs(mu_m[w]) if w.any() else np.array([0.0])
        # experience: residual variance grows when a team has played few games in the pool in the last 3 years
        if w.sum() >= 150:
            xe = 1.0 / (1.0 + NMIN[w])
            A, B = np.polyfit(xe, ((mm - mu_m) ** 2)[w], 1)[::-1]
            At, Bt = np.polyfit(xe, ((tt - mu_t) ** 2)[w], 1)[::-1]
            km = float(np.clip(B / max(A, 1e-6), 0, 10))
            kt = float(np.clip(Bt / max(At, 1e-6), 0, 10))
            # rescale so that the window's mean variance is unchanged
            cm_ = float(np.mean(1 + km * xe))
            ct_ = float(np.mean(1 + kt * xe))
        else:
            km = kt = 0.0
            cm_ = ct_ = 1.0
        # dependence of the total on the size of the margin (for joint simulation): t_res = beta*(|m| - E|m|) + e
        wp = win & (g.pool.to_numpy() == p)
        if wp.sum() >= 150:
            x_ = np.abs(mm[wp]) - folded_mean(mu_m[wp], sdm)
            y_ = (tt - mu_t)[wp]
            beta = float(np.clip(np.polyfit(x_, y_, 1)[0], 0, 0.8))
            sdtc = float(np.std(y_ - beta * x_))
        else:
            beta, sdtc = 0.45, 0.92 * sdt
        out[p] = dict(sdm=sdm, sdt=sdt, bm=b, bt=bt, beta_abs=beta, sdt_cond=sdtc, kexp_m=km, kexp_t=kt,
                      norm_m=cm_, norm_t=ct_, mean_abs_m=float(np.mean(np.abs(mu_m[win & (g.pool.to_numpy() == p)])))
                      if (win & (g.pool.to_numpy() == p)).any() else 0.0,
                      mean_t=float(np.mean(mu_t[win & (g.pool.to_numpy() == p)])) if (win & (g.pool.to_numpy() == p)).any()
                      else float(np.mean(mu_t[win])), n=n,
                      typical_total=float(np.median(tt[win & (g.pool.to_numpy() == p)])) if (win & (g.pool.to_numpy() == p)).sum() > 20
                      else float(np.median(tt[win])))
    return out, lumps


def folded_mean(mu, sd):
    from scipy.stats import norm
    return sd * np.sqrt(2 / np.pi) * np.exp(-mu ** 2 / (2 * sd * sd)) + mu * (1 - 2 * norm.cdf(-mu / sd))


def sd_for(s, mu_m, mu_t, nmin=None):
    sdm = s["sdm"] * (1 + s["bm"] * (np.abs(mu_m) - s["mean_abs_m"]))
    sdt = s["sdt"] * (1 + s["bt"] * (mu_t - s["mean_t"]))
    if nmin is not None and "kexp_m" in s:
        xe = 1.0 / (1.0 + np.asarray(nmin, float))
        sdm = sdm * np.sqrt((1 + s["kexp_m"] * xe) / s["norm_m"])
        sdt = sdt * np.sqrt((1 + s["kexp_t"] * xe) / s["norm_t"])
    return np.clip(sdm, 0.4 * s["sdm"], 2.5 * s["sdm"]), np.clip(sdt, 0.4 * s["sdt"], 2.5 * s["sdt"])


MIXTURE_TOTALS = True   # chosen on 2013-2015: total log loss 0.6111 -> 0.6087


def mixture_totals(Pm, mu_m, mu_t, sdm, sdt, s):
    """Total distribution given each game's margin distribution (see model.total_given_margin)."""
    return np.stack([model.total_given_margin(Pm[r], mu_m[r], mu_t[r], sdm[r], s["beta_abs"],
                                              s["sdt_cond"] * (sdt[r] / s["sdt"])) for r in range(len(Pm))])


def probs(g, mu_m, mu_t, df=0.0, use_lumps=True, years=TEST_YEARS, ix_only=None):
    """Threshold probabilities for every test game: P(margin > MARGIN_K), P(total > typical + TOTAL_D)."""
    n = len(g)
    PM = np.full((n, len(MARGIN_K)), np.nan)
    PT = np.full((n, len(TOTAL_D)), np.nan)
    TK = np.full((n, len(TOTAL_D)), np.nan)
    LL = np.full(n, np.nan)          # log-likelihood of the exact margin and total (sum)
    yr = g.year.to_numpy()
    women = g.pool.str.startswith("W").to_numpy() | (g.pool == "NRLW").to_numpy()
    settings, lumps_all = {}, {}
    for Y in years:
        st, lumps = dist_settings(g, mu_m, mu_t, Y)
        settings[Y] = st
        lumps_all[Y] = lumps
        for p in SEL_POOLS:
            te = (yr == Y) & (g.pool.to_numpy() == p) & np.isfinite(mu_m) & np.isfinite(mu_t)
            if ix_only is not None:
                te &= ix_only
            if not te.any():
                continue
            s = st[p]
            sdm, sdt = sd_for(s, mu_m[te], mu_t[te], NMIN[te] if USE_EXP else None)
            lm, lt = lumps["W" if women[te][0] else "M"]
            Pm = model.pmf(mu_m[te], sdm, model.MGRID, lm if use_lumps else None, df)
            if MIXTURE_TOTALS:
                Pt = mixture_totals(Pm, mu_m[te], mu_t[te], sdm, sdt, s)
            else:
                Pt = model.pmf(mu_t[te], sdt, model.TGRID, lt if use_lumps else None, df)
            for j, k in enumerate(MARGIN_K):
                PM[te, j] = (Pm * (model.MGRID[None, :] > k)).sum(1)
            tk = np.round(s["typical_total"]) + 0.5 + TOTAL_D
            TK[te] = tk
            for j, k in enumerate(tk):
                PT[te, j] = (Pt * (model.TGRID[None, :] > k)).sum(1)
            mi = np.searchsorted(model.MGRID, g.margin.to_numpy()[te]).clip(0, len(model.MGRID) - 1)
            ti = g.total.to_numpy()[te].clip(0, 180).astype(int)
            LL[te] = np.log(Pm[np.arange(te.sum()), mi] + 1e-12) + np.log(Pt[np.arange(te.sum()), ti] + 1e-12)
    return PM, PT, TK, LL, settings, lumps_all


def scores(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p)), (p - y) ** 2


def summarise(g, name, mu_m, mu_t, PM, PT, TK, mask):
    rows = []
    for pool in ["ALL"] + SEL_POOLS:
        msk = mask & (True if pool == "ALL" else (g.pool == pool).to_numpy())
        if msk.sum() == 0:
            continue
        m, t = g.margin.to_numpy(float)[msk], g.total.to_numpy(float)[msk]
        ym = (m[:, None] > MARGIN_K[None, :]).astype(float)
        yt = (t[:, None] > TK[msk]).astype(float)
        llm, brm = scores(PM[msk], ym)
        llt, brt = scores(PT[msk], yt)
        rows.append(dict(model=name, pool=pool, games=int(msk.sum()),
                         margin_mae=np.abs(m - mu_m[msk]).mean(), margin_rmse=np.sqrt(((m - mu_m[msk]) ** 2).mean()),
                         total_mae=np.abs(t - mu_t[msk]).mean(), total_rmse=np.sqrt(((t - mu_t[msk]) ** 2).mean()),
                         margin_logloss=llm.mean(), margin_brier=brm.mean(), total_logloss=llt.mean(), total_brier=brt.mean(),
                         winner_brier=brm[:, list(MARGIN_K).index(0.0)].mean()))
    return rows


def calibration(PM, PT, g, TK, mask, name):
    ym = (g.margin.to_numpy(float)[mask][:, None] > MARGIN_K[None, :]).astype(float)
    yt = (g.total.to_numpy(float)[mask][:, None] > TK[mask]).astype(float)
    rows = []
    for fam, P, Yy in (("margin", PM[mask], ym), ("total", PT[mask], yt)):
        p, y = P.ravel(), Yy.ravel()
        bins = np.minimum((p * 10).astype(int), 9)
        for b in range(10):
            s = bins == b
            if s.any():
                rows.append(dict(model=name, family=fam, decile=b, n=int(s.sum()), mean_p=p[s].mean(), observed=y[s].mean()))
    return rows


# ------------------------------------------------------------------ forecasters and the out-of-time blend
MEN_LEAGUES = ["NRL", "NSW_CUP", "QLD_CUP", "UK"]
WOMEN = ["NRLW", "W_SL", "W_STATE", "W_INTL", "W_ORIGIN"]


def fallback_window(win, pools, p):
    if p in WOMEN:
        return win & np.isin(pools, WOMEN)
    if p in ("INTL", "ORIGIN"):
        return win & np.isin(pools, ["INTL", "ORIGIN"])
    return win & np.isin(pools, MEN_LEAGUES)


def select_topk(g, EM, ET, K=3, first=2008, min_games=400):
    """Average of the K grid settings with the lowest earlier-window MSE (per pool; pooled family if too few games)."""
    m, t = g.margin.to_numpy(float), g.total.to_numpy(float)
    yr, pools = g.year.to_numpy(), g.pool.to_numpy()
    em, et = np.full(len(g), np.nan), np.full(len(g), np.nan)
    rows = []
    for Y in range(first, 2028):
        win = (yr >= Y - WINDOW) & (yr < Y)
        for p in SEL_POOLS:
            te = (yr == Y) & (pools == p)
            if not te.any() and Y != 2027:
                continue
            w = win & (pools == p)
            basis = "pool"
            if w.sum() < min_games:
                w, basis = fallback_window(win, pools, p), "family"
            if w.sum() < 50:
                continue
            fm = np.nanmean((EM[:, w] - m[w]) ** 2, axis=1)
            ft = np.nanmean((ET[:, w] - t[w]) ** 2, axis=1)
            im, it = np.argsort(fm)[:K], np.argsort(ft)[:K]
            em[te], et[te] = EM[im][:, te].mean(0), ET[it][:, te].mean(0)
            rows.append(dict(year=Y, pool=p, basis=basis, margin_cfgs=" ".join(map(str, im)),
                             total_cfgs=" ".join(map(str, it)), window_games=int(w.sum())))
    return em, et, pd.DataFrame(rows)


SIMPLEX = [(a / 10, b / 10, (10 - a - b) / 10) for a in range(11) for b in range(11 - a)]


def blend(g, comps_m, comps_t, first=2012, min_games=300):
    """Convex weights over forecasters, per pool, chosen on the earlier window (years Y-6..Y-1) by MSE."""
    m, t = g.margin.to_numpy(float), g.total.to_numpy(float)
    yr, pools = g.year.to_numpy(), g.pool.to_numpy()
    CM, CT = np.stack(comps_m), np.stack(comps_t)
    # a missing component (e.g. baseline not ready) is replaced by the first component for that game
    for C in (CM, CT):
        for j in range(1, len(C)):
            bad = ~np.isfinite(C[j])
            C[j, bad] = C[0, bad]
    W = np.array(SIMPLEX)[:, :len(CM)]
    W = W[np.isclose(W.sum(1), 1)] if len(CM) < 3 else W
    em, et = np.full(len(g), np.nan), np.full(len(g), np.nan)
    rows = []
    for Y in range(first, 2028):
        win = (yr >= Y - WINDOW) & (yr < Y) & np.isfinite(CM).all(0) & np.isfinite(CT).all(0)
        for p in SEL_POOLS:
            te = (yr == Y) & (pools == p) & np.isfinite(CM[0]) & np.isfinite(CT[0])
            if not te.any() and Y != 2027:
                continue
            w = win & (pools == p)
            if w.sum() < min_games:
                w = fallback_window(win, pools, p)
            if w.sum() < 50:
                continue
            lm = (((W @ CM[:, w]) - m[w]) ** 2).mean(1)
            lt = (((W @ CT[:, w]) - t[w]) ** 2).mean(1)
            wm, wt = W[np.argmin(lm)], W[np.argmin(lt)]
            em[te], et[te] = wm @ CM[:, te], wt @ CT[:, te]
            rows.append(dict(year=Y, pool=p, w_margin=" ".join(f"{x:.1f}" for x in wm),
                             w_total=" ".join(f"{x:.1f}" for x in wt)))
    return em, et, pd.DataFrame(rows)


# ------------------------------------------------------------------ full pipeline
def forecasts(g, first_year=2008):
    """All out-of-time forecasters and the final blend; also returns the per-year selections (for predict.py)."""
    cs, EM, ET = search.load_grid()
    mcfg, MM, MT = search.load_massey()
    bp = np.load(PRIV / "search" / "baseline_proj.npz")["proj"]
    e_m, e_t, sel_e = select_topk(g, EM, ET, K=3, first=first_year)
    q_m, q_t, sel_q = select_topk(g, MM, MT, K=1, first=first_year)
    b_m, b_t, sel_b = blend(g, [e_m, q_m, bp[:, 0]], [e_t, q_t, bp[:, 1]])
    return dict(e_m=e_m, e_t=e_t, q_m=q_m, q_t=q_t, base_m=bp[:, 0], base_t=bp[:, 1], m=b_m, t=b_t), \
        dict(elo=sel_e, massey=sel_q, blend=sel_b, elo_configs=[asdict(c) for c in cs], massey_configs=mcfg)


def bootstrap_delta(loss_a, loss_b, day, n=2000, seed=1):
    """95% interval of mean(loss_b - loss_a) resampling whole weeks (games are dependent within a round)."""
    rng = np.random.default_rng(seed)
    wk = (day // 7)
    u, inv = np.unique(wk, return_inverse=True)
    d = loss_b - loss_a
    s = np.bincount(inv, d, minlength=len(u))
    c = np.bincount(inv, minlength=len(u))
    stats = []
    for _ in range(n):
        k = rng.integers(0, len(u), len(u))
        stats.append(s[k].sum() / c[k].sum())
    return float(np.mean(d)), float(np.quantile(stats, 0.025)), float(np.quantile(stats, 0.975))


def simulate(g, mu_m, mu_t, settings, lumps_by_year, mask, draws=5000, chunk=400, seed=11):
    """Monte Carlo: joint (margin, total) draws per game from the fitted discrete distributions; parity-consistent
    (home and away scores are whole numbers). Returns MC threshold probabilities and the number of draws."""
    rng = np.random.default_rng(seed)
    idx = np.where(mask)[0]
    yr = g.year.to_numpy()
    women = (g.pool.str.startswith("W") | (g.pool == "NRLW")).to_numpy()
    PMs = np.full((len(g), len(MARGIN_K)), np.nan)
    PTs = np.full((len(g), len(TOTAL_D)), np.nan)
    joint = np.full(len(g), np.nan)       # P(home wins and total over the middle line): a joint event check
    total_draws = 0
    for s0 in range(0, len(idx), chunk):
        ii = idx[s0:s0 + chunk]
        Y = yr[ii]
        for y in np.unique(Y):
            jj = ii[Y == y]
            st = settings[y]
            for p in np.unique(g.pool.to_numpy()[jj]):
                kk = jj[g.pool.to_numpy()[jj] == p]
                s = st[p]
                sdm, sdt = sd_for(s, mu_m[kk], mu_t[kk], NMIN[kk] if USE_EXP else None)
                lm, lt = lumps_by_year[y]["W" if women[kk][0] else "M"]
                Pm = model.pmf(mu_m[kk], sdm, model.MGRID, lm)
                Pt = model.pmf(mu_t[kk], sdt, model.TGRID, lt)
                cm = np.cumsum(Pm, 1)
                u1 = rng.random((len(kk), draws))
                M = np.empty((len(kk), draws), dtype=np.int64)
                for r in range(len(kk)):
                    M[r] = model.MGRID[np.searchsorted(cm[r], u1[r]).clip(0, len(model.MGRID) - 1)]
                # total given margin: centre moves with |margin| (blow-outs are high scoring), conditional sd,
                # then the nearest whole number with the margin's parity (home and away scores are integers)
                ea = folded_mean(mu_m[kk], sdm)
                centre = mu_t[kk][:, None] + s["beta_abs"] * (np.abs(M) - ea[:, None])
                sdc = s["sdt_cond"] * (sdt / s["sdt"])
                t0 = centre + sdc[:, None] * rng.standard_normal((len(kk), draws))
                par = np.abs(M) % 2
                T = (2 * np.round((t0 - par) / 2) + par).astype(np.int64)
                T = np.maximum(T, np.abs(M))
                total_draws += M.size
                PMs[kk] = (M[:, :, None] > MARGIN_K[None, None, :]).mean(1)
                tk = np.round(s["typical_total"]) + 0.5 + TOTAL_D
                PTs[kk] = (T[:, :, None] > tk[None, None, :]).mean(1)
                joint[kk] = ((M > 0) & (T > tk[3])).mean(1)
    return PMs, PTs, joint, total_draws


# ------------------------------------------------------------------ names, book lines
def write_teams(g):
    rows = {}
    for side in ("home", "away"):
        for pool, key, raw, name, day in zip(g.pool, g[side], g[side + "_key"], g[side + "_name"], g.day):
            r = rows.setdefault((pool, key), dict(names=set(), last=0))
            r["names"].add(str(name))
            if not str(raw).isdigit():
                r["names"].add(str(raw).replace("-", " "))
            if not str(key).isdigit():
                r["names"].add(str(key).replace("-", " "))
            r["last"] = max(r["last"], int(day))
    (HERE / "params").mkdir(exist_ok=True)
    with open(HERE / "params" / "teams.csv", "w", encoding="utf8", newline="") as f:
        import csv
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["pool", "key", "names", "last_day"])
        for (pool, key), r in sorted(rows.items()):
            if r["last"] >= date(2010, 1, 1).toordinal():
                w.writerow([pool, key, "|".join(sorted(r["names"])), r["last"]])


def book_lines(g, F, settings, lumps_all):
    import predict as P
    if not BOOK.exists():
        return None, None
    b = pd.read_csv(BOOK)
    b = b[b.sport.eq("Rugby League")].copy()
    teams = {}
    for pool, key, names, last in pd.read_csv(HERE / "params" / "teams.csv").itertuples(index=False):
        teams.setdefault(pool, []).append((key, names.split("|"), int(last)))
    out = []
    for r in b.itertuples():
        pool, grp, _ = P.resolve_pool(r.competition)
        kh, _ = P.resolve_team(r.home, pool, teams)
        ka, _ = P.resolve_team(r.away, pool, teams)
        d0 = date.fromisoformat(r.date).toordinal()
        cand = g[(g.pool == pool) & (g.day - d0).abs().le(6) &
                 (((g.home == kh) & (g.away == ka)) | ((g.home == ka) & (g.away == kh)))]
        if len(cand) > 1:
            cand = cand.loc[[(cand.day - d0).abs().idxmin()]]
        rec = dict(card_id=r.card_id, competition=r.competition, date=r.date, home=r.home, away=r.away, family=r.family,
                   side=r.side, line=r.line, result=r.result, pool=pool, matched=len(cand))
        if len(cand) != 1:
            out.append(rec)
            continue
        i = cand.index[0]
        swap = g.at[i, "home"] != kh            # the card's home is the table's away side
        mu_m, mu_t = F["m"][i], F["t"][i]
        Y = int(g.at[i, "year"])
        if not np.isfinite(mu_m) or Y not in settings:
            out.append(rec)
            continue
        s = settings[Y][pool]
        sdm, sdt = sd_for(s, np.array([mu_m]), np.array([mu_t]), NMIN[[i]] if USE_EXP else None)
        sex = "W" if pool in WOMEN else "M"
        lm, lt = lumps_all[Y][sex]
        Pm = model.pmf(np.array([mu_m]), sdm, model.MGRID, lm)[0]
        Pt = mixture_totals(Pm[None, :], [mu_m], [mu_t], sdm, sdt, s)[0] if MIXTURE_TOTALS else \
            model.pmf(np.array([mu_t]), sdt, model.TGRID, lt)[0]
        M = -model.MGRID if swap else model.MGRID       # card-home margin
        L = 0.0 if (r.family == "WINNER" or not np.isfinite(r.line)) else float(r.line)
        if r.family in ("HANDICAP", "WINNER"):
            sgn = 1 if r.side == "HOME" else -1
            pw, pp = Pm[sgn * M + L > 0].sum(), Pm[sgn * M + L == 0].sum()
        else:
            pw = Pt[model.TGRID > L].sum() if r.side == "OVER" else Pt[model.TGRID < L].sum()
            pp = Pt[model.TGRID == L].sum()
        actual_m = (g.at[i, "margin"]) * (-1 if swap else 1)
        rec.update(table_date=g.at[i, "date"], table_home=g.at[i, "home"], table_away=g.at[i, "away"],
                   score=f"{g.at[i, 'home_score']}-{g.at[i, 'away_score']}", p=pw, p_push=pp,
                   p_decided=pw / max(1 - pp, 1e-9), exp_margin_card_home=mu_m * (-1 if swap else 1), exp_total=mu_t,
                   actual_margin_card_home=actual_m, actual_total=g.at[i, "total"])
        out.append(rec)
    return pd.DataFrame(out), b


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (c - h, c + h)


def book_summary(bl, nboot=200000, seed=5):
    d = bl[bl.p.notna() & bl.result.isin(["WIN", "LOSS"])].copy()
    d["y"] = (d.result == "WIN").astype(float)
    rows = []
    for name, sub in (("ALL", d), ("HANDICAP+WINNER", d[d.family.isin(["HANDICAP", "WINNER"])]),
                      ("TOTAL", d[d.family == "TOTAL"])):
        if not len(sub):
            continue
        pick = sub[sub.p_decided > 0.5]
        rec = dict(subset=name, rows_covered=len(sub), brier_model=float(((sub.p_decided - sub.y) ** 2).mean()),
                   brier_half=0.25, picks=len(pick), hits=int(pick.y.sum()))
        rec["hit_rate"] = rec["hits"] / max(rec["picks"], 1)
        rec["wilson_lo"], rec["wilson_hi"] = wilson(rec["hits"], rec["picks"])
        for e in (0.03, 0.05, 0.08):
            s2 = sub[(sub.p_decided - 0.5).abs() >= e]
            s2 = s2.assign(win=np.where(s2.p_decided > 0.5, s2.y, 1 - s2.y))
            # each side row appears with its complement; count the side with p > 0.5 only
            s2 = s2[s2.p_decided > 0.5]
            lo, hi = wilson(s2.win.sum(), len(s2))
            rec[f"n_edge_{e}"], rec[f"hit_edge_{e}"] = len(s2), float(s2.win.mean()) if len(s2) else np.nan
            rec[f"lo_edge_{e}"], rec[f"hi_edge_{e}"] = lo, hi
        # bootstrap over cards and a sign-permutation null for the hit rate of p>0.5 sides
        rng = np.random.default_rng(seed)
        cards = pick.card_id.to_numpy()
        uc, inv = np.unique(cards, return_inverse=True)
        hs = np.bincount(inv, pick.y.to_numpy(), minlength=len(uc))
        ns = np.bincount(inv, minlength=len(uc))
        if len(uc):
            k = rng.integers(0, len(uc), (2000, len(uc)))
            boot = hs[k].sum(1) / np.maximum(ns[k].sum(1), 1)
            rec["boot_lo"], rec["boot_hi"] = float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))
            # null: the model's side is a coin flip relative to the result -> hit ~ Binomial(n, observed base rate 0.5)
            null = rng.binomial(len(pick), 0.5, nboot) / len(pick)
            rec["perm_p_value"] = float((null >= rec["hit_rate"]).mean())
            rec["boot_draws"] = int(2000 * len(uc) + nboot)
        rows.append(rec)
    return pd.DataFrame(rows)


def selection_json(g, F, S, settings, lumps_all, dist2027, lumps2027):
    years = {}
    e, q, b = S["elo"], S["massey"], S["blend"]
    mcfg = S["massey_configs"]
    for Y in range(2016, 2028):
        yd = {}
        for p in SEL_POOLS:
            re_ = e[(e.year == Y) & (e.pool == p)]
            rq = q[(q.year == Y) & (q.pool == p)]
            rb = b[(b.year == Y) & (b.pool == p)]
            st = dist2027 if Y == 2027 else settings.get(Y, {})
            if not len(re_) or not len(rq) or not len(rb) or p not in st:
                continue
            yd[p] = dict(elo_m=[int(x) for x in re_.margin_cfgs.iloc[0].split()],
                         elo_t=[int(x) for x in re_.total_cfgs.iloc[0].split()],
                         massey_m=list(mcfg[int(rq.margin_cfgs.iloc[0].split()[0])]),
                         massey_t=list(mcfg[int(rq.total_cfgs.iloc[0].split()[0])]),
                         w_m=[float(x) for x in rb.w_margin.iloc[0].split()],
                         w_t=[float(x) for x in rb.w_total.iloc[0].split()],
                         dist={k: (round(v, 5) if isinstance(v, float) else v) for k, v in st[p].items()})
        years[str(Y)] = yd
    lumps = {str(Y): {sex: [np.round(a, 4).tolist() for a in v] for sex, v in L.items()}
             for Y, L in {**lumps_all, 2027: lumps2027}.items()}
    used = sorted({c for yd in years.values() for p in yd.values() for c in p["elo_m"] + p["elo_t"]})
    cfgs = {c: S["elo_configs"][c] for c in used}
    return dict(years=years, lumps=lumps, elo_configs=cfgs, massey_final_h=0.5,
                note="Per-year settings chosen on earlier years only; 2027 = deployment (chosen on 2021-2026).")


def main(draws=5000):
    RES.mkdir(exist_ok=True)
    g = model.load_table()
    set_nmin(g)
    F, S = forecasts(g)
    np.savez_compressed(PRIV / "search" / "final_forecasts.npz", **F)
    yr = g.year.to_numpy()
    # distributions for the blend and for each single forecaster (same machinery, own residual widths)
    PM, PT, TK, LL, settings, lumps_all = probs(g, F["m"], F["t"])
    comp = {"elo_ratings": (F["e_m"], F["e_t"]), "decayed_least_squares": (F["q_m"], F["q_t"])}
    cprobs = {k: probs(g, a, b) for k, (a, b) in comp.items()}
    # the repository's approach: engine projection + paired empirical kernel over its own earlier archive
    import baseline
    bproj = np.column_stack([F["base_m"], F["base_t"]])
    BM, BT = baseline.kernel_probs(g, bproj, np.tile(MARGIN_K, (len(g), 1)), np.nan_to_num(TK), TEST_YEARS)
    mask = (yr >= 2016) & np.isfinite(PM).all(1) & np.isfinite(BM).all(1) & np.isfinite(bproj).all(1)
    for k in cprobs:
        mask &= np.isfinite(cprobs[k][0]).all(1)
    rows = summarise(g, "current_approach (engine ridge + kernel)", bproj[:, 0], bproj[:, 1], BM, BT, TK, mask)
    for k, (a, b) in comp.items():
        rows += summarise(g, k, a, b, cprobs[k][0], cprobs[k][1], TK, mask)
    rows += summarise(g, "NEW blend + lumpy normal", F["m"], F["t"], PM, PT, TK, mask)
    met = pd.DataFrame(rows)
    met.to_csv(RES / "metrics_by_pool.csv", index=False, float_format="%.5f")
    # per-year and bootstrap interval of the log-loss gain (new - current), weekly blocks
    ym = (g.margin.to_numpy(float)[:, None] > MARGIN_K[None, :]).astype(float)
    yt = (g.total.to_numpy(float)[:, None] > TK).astype(float)
    llN = scores(PM, ym)[0].mean(1) + 0 * yr
    llB = scores(BM, ym)[0].mean(1)
    ltN = scores(PT, np.nan_to_num(yt))[0].mean(1)
    ltB = scores(BT, np.nan_to_num(yt))[0].mean(1)
    drows = []
    for pool in ["ALL", "NRL", "NRLW", "UK", "INTL", "NSW_CUP", "QLD_CUP"]:
        msk = mask & (True if pool == "ALL" else (g.pool == pool).to_numpy())
        if msk.sum() < 30:
            continue
        for fam, a, bb in (("margin", llB, llN), ("total", ltB, ltN)):
            mean, lo, hi = bootstrap_delta(a[msk], bb[msk], g.day.to_numpy()[msk])
            drows.append(dict(pool=pool, family=fam, games=int(msk.sum()), logloss_current=a[msk].mean(),
                              logloss_new=bb[msk].mean(), delta=mean, ci_lo=lo, ci_hi=hi))
        for Y in TEST_YEARS:
            m2 = msk & (yr == Y)
            if m2.sum():
                drows.append(dict(pool=pool, family=f"margin_{Y}", games=int(m2.sum()), logloss_current=llB[m2].mean(),
                                  logloss_new=llN[m2].mean(), delta=(llN[m2] - llB[m2]).mean()))
    pd.DataFrame(drows).to_csv(RES / "logloss_gain.csv", index=False, float_format="%.5f")
    cal = calibration(PM, PT, g, TK, mask, "NEW") + calibration(BM, BT, g, TK, mask, "current_approach")
    pd.DataFrame(cal).to_csv(RES / "calibration.csv", index=False, float_format="%.4f")
    # deployment settings and per-year selections
    dist2027, lumps2027 = dist_settings(g, F["m"], F["t"], 2027)
    sel = selection_json(g, F, S, settings, lumps_all, dist2027, lumps2027)
    (HERE / "params").mkdir(exist_ok=True)
    (HERE / "params" / "selection.json").write_text(json.dumps(sel, separators=(",", ":")))
    S["elo"].to_csv(PRIV / "search" / "sel_elo.csv", index=False)
    S["blend"].to_csv(RES / "blend_weights.csv", index=False)
    write_teams(g)
    # Monte Carlo
    PMs, PTs, joint, nd = simulate(g, F["m"], F["t"], settings, lumps_all, mask, draws=draws)
    llMC = scores(np.clip(PMs[mask], 1e-4, 1 - 1e-4), ym[mask])[0].mean()
    sim = dict(draws=int(nd), games=int(mask.sum()), draws_per_game=draws,
               max_abs_diff_margin=float(np.nanmax(np.abs(PMs[mask] - PM[mask]))),
               max_abs_diff_total=float(np.nanmax(np.abs(PTs[mask] - PT[mask]))),
               mean_abs_diff_total=float(np.nanmean(np.abs(PTs[mask] - PT[mask]))),
               margin_logloss_analytic=float(scores(PM[mask], ym[mask])[0].mean()), margin_logloss_mc=float(llMC),
               total_logloss_analytic=float(scores(PT[mask], yt[mask])[0].mean()),
               total_logloss_mc_parity_coherent=float(scores(np.clip(PTs[mask], 1e-4, 1 - 1e-4), yt[mask])[0].mean()),
               joint_home_win_and_over_mid_mc=float(np.nanmean(joint[mask])),
               joint_home_win_and_over_mid_observed=float(((g.margin > 0) & (g.total > TK[:, 3])).to_numpy()[mask].mean()),
               product_of_marginals=float(np.nanmean(PM[mask, 4] * PT[mask, 3])))
    yj = ((g.margin > 0) & (g.total > TK[:, 3])).to_numpy()[mask].astype(float)
    sim["joint_logloss_mc"] = float(scores(np.clip(joint[mask], 1e-4, 1 - 1e-4), yj)[0].mean())
    sim["joint_logloss_independent"] = float(scores(PM[mask, 4] * PT[mask, 3], yj)[0].mean())
    sim["note"] = ("Single-contract probabilities use the analytic discrete distributions; the simulation draws "
                   "(margin, total) jointly (total centre moves with |margin|, whole-number scores) for joint events.")
    # book lines
    bl, _ = book_lines(g, F, settings, lumps_all)
    if bl is not None:
        bl.to_csv(RES / "book_lines_rows.csv", index=False, float_format="%.4f")
        bs = book_summary(bl)
        bs.to_csv(RES / "book_lines_summary.csv", index=False, float_format="%.4f")
        sim["book_line_bootstrap_draws"] = int(bs.boot_draws.sum()) if "boot_draws" in bs else 0
        sim["draws"] += sim["book_line_bootstrap_draws"]
    (RES / "simulation.json").write_text(json.dumps(sim, indent=1))
    print(met[met.pool.isin(["ALL", "NRL", "NRLW", "UK", "INTL"])].to_string())
    print(json.dumps(sim, indent=1))
    return g, F


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 5000)
