"""Ice hockey improvement round (MODEL agent, 18 December 2026): extensions of the v4 boost model (../model.py).

Every extension is OFF by default, so the defaults reproduce v4 exactly (checked in improve.py `repro`).

Rating dynamics (rate2):
  * k_early, n_early: a larger update gain for a club's first n_early games after a season break (season start);
  * ws: shot-attempt stream in the NHL update target (shot attempts x the pool's running goals-per-attempt ratio),
    next to v4's xG blend wx (both enter only through the update, after the game).
Score distribution (grid2): theta extends v4's (c, ch, t0, t1, t2, r, s, k) with
    (a0, a1, a2, t3, a3): regulation-tie weight t0 + a0*|x|, one-goal weights t1 + a1*sign(d)*x, two-goal weights
    t2 + a2*sign(d)*x, three-goal weights t3 + a3*sign(d)*x, where x = log(lh/la) and d the regulation margin:
    the empty-net transfer may depend on which side leads and how strong it is.
Calibration fits (cal_fit2): per competition, optionally shrunk toward the pooled fit (hierarchical ridge) instead of
    v4's all-or-nothing switch at 1,500 rows.
Post-calibration (platt_*): one monotone map per (competition, family) logit p' = a + b*logit p applied to the whole
    final-margin (or final-total) CDF, fitted on earlier years' out-of-time predictions only.
"""
from __future__ import annotations

import math
import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, gammaln

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
if SPORT not in sys.path:
    sys.path.insert(0, SPORT)
import model as M  # noqa: E402

G = M.G
DEFAULT2 = dict(M.DEFAULT, k_early=0.0, n_early=10, ws=0.0)


# ------------------------------------------------------------------ ratings
def rate2(d: pd.DataFrame, p: dict | None = None, return_state: bool = False):
    """M.rate with the season-start gain (k_early, n_early) and the shot-attempt stream (ws)."""
    p = {**DEFAULT2, **(p or {})}
    per_pool = p.get("per_pool") or {}
    n = len(d)
    lh = np.empty(n)
    la = np.empty(n)
    rest_h = np.empty(n)
    rest_a = np.empty(n)
    nh = np.empty(n)
    na = np.empty(n)
    comps = d.comp.to_numpy()
    homes = d.home.to_numpy()
    aways = d.away.to_numpy()
    days = (d.ts.to_numpy() // 86400).astype(np.int64)
    rh = d.reg_h.to_numpy(float)
    ra = d.reg_a.to_numpy(float)
    if "xg_h" in d:
        xh, xa = d.xg_h.to_numpy(float), d.xg_a.to_numpy(float)
        sh_, sa_ = d.sa_h.to_numpy(float), d.sa_a.to_numpy(float)
    else:
        xh = xa = sh_ = sa_ = np.full(n, np.nan)
    neutral = d.neutral.to_numpy()
    stage = d.stage.astype(str).to_numpy()
    att, dfn, last, cnt, since = {}, {}, {}, {}, {}
    ewt, ewm = {}, {}
    ewt_h = np.empty(n)
    ewt_a = np.empty(n)
    ewm_h = np.empty(n)
    ewm_a = np.empty(n)
    mu_row = np.empty(n)
    mbar = {}
    mu, home, pool_first, npl, pp = {}, {}, {}, {}, {}
    gpa = {}  # running goals per shot attempt, per pool (for the ws stream)
    pending = []
    cur = None

    def apply():
        for (pl, th, ta, gh, ga, eh, ea, kh, ka, neu, rawt) in pending:
            q = pp[pl]
            a_ = q["ew"]
            rt, rm = (gh + ga) - (eh + ea), (gh - ga) - (eh - ea)
            ewt[th] = (1 - a_) * ewt[th] + a_ * rt
            ewt[ta] = (1 - a_) * ewt[ta] + a_ * rt
            ewm[th] = (1 - a_) * ewm[th] + a_ * rm
            ewm[ta] = (1 - a_) * ewm[ta] - a_ * rm
            # each side's rating moves with its own gain (equal to v4 when k_early = 0)
            att[th] += kh * (gh - eh)
            dfn[ta] -= ka * (gh - eh)
            att[ta] += ka * (ga - ea)
            dfn[th] -= kh * (ga - ea)
            npl[pl] += 1
            mu[pl] += max(q["k_mu"], 1.0 / (npl[pl] + 10)) * math.log((gh + ga + 1.0) / (eh + ea + 1.0))
            if not neu:
                home[pl] += max(q["k_home"], 1.0 / (npl[pl] + 30)) * ((gh - ga) - (eh - ea)) / (eh + ea + 1.0)
            if rawt is not None:
                g_, s_ = rawt
                gpa[pl] = 0.995 * gpa.get(pl, g_ / max(s_, 1)) + 0.005 * g_ / max(s_, 1)
        pending.clear()

    for i in range(n):
        day = days[i]
        if day != cur:
            apply()
            cur = day
        pl = M.pool_of(comps[i])
        if pl not in mu:
            pp[pl] = {**p, **per_pool.get(pl, {})}
            mu[pl] = math.log(1.45)
            home[pl] = pp[pl]["home0"]
            pool_first[pl] = day
            npl[pl] = 0
        q = pp[pl]
        th = pl + "|" + homes[i]
        ta = pl + "|" + aways[i]
        for t in (th, ta):
            if t not in att:
                newcomer = day - pool_first[pl] > 200
                att[t] = q["new_att"] if newcomer else 0.0
                dfn[t] = q["new_def"] if newcomer else 0.0
                last[t] = None
                cnt[t] = 0
                since[t] = 0
                ewt[t] = ewm[t] = 0.0
            elif last[t] is not None and day - last[t] > q["gap_days"] and comps[i] != "NHL Preseason":
                att[t] *= q["shrink"]
                dfn[t] *= q["shrink"]
                ewt[t] *= 0.5
                ewm[t] *= 0.5
                since[t] = 0
        hadv = 0.0 if neutral[i] else home[pl]
        sc = q["pre_scale"] if stage[i] == "PRESEASON" else 1.0
        eh = math.exp(mu[pl] + sc * (hadv / 2 + att[th] - dfn[ta]))
        ea = math.exp(mu[pl] + sc * (-hadv / 2 + att[ta] - dfn[th]))
        lh[i], la[i] = eh, ea
        m_i = 0.5 * (math.log(eh) + math.log(ea))
        if pl not in mbar:
            mbar[pl] = m_i
        mu_row[i] = mbar[pl]
        mbar[pl] += 0.01 * (m_i - mbar[pl])
        rest_h[i] = min(day - last[th], 30) if last[th] is not None else 30
        rest_a[i] = min(day - last[ta], 30) if last[ta] is not None else 30
        nh[i], na[i] = cnt[th], cnt[ta]
        ewt_h[i], ewt_a[i], ewm_h[i], ewm_a[i] = ewt[th], ewt[ta], ewm[th], ewm[ta]
        kk = q["k"] * (q["k_pre"] if stage[i] == "PRESEASON" else q["k_po"] if stage[i] == "PLAYOFF" else 1.0)
        kh = kk * (1.0 + q["k_early"]) if (q["k_early"] and since[th] < q["n_early"] and stage[i] != "PRESEASON") else kk
        ka = kk * (1.0 + q["k_early"]) if (q["k_early"] and since[ta] < q["n_early"] and stage[i] != "PRESEASON") else kk
        gh, ga = rh[i], ra[i]
        rawt = None
        if xh[i] == xh[i] and xa[i] == xa[i]:
            wx, ws = q["wx"], q["ws"]
            if sh_[i] == sh_[i] and sa_[i] == sa_[i]:
                rawt = (rh[i] + ra[i], sh_[i] + sa_[i])
            if wx > 0 or ws > 0:
                r_ = gpa.get(pl, 0.05)
                sgh = sh_[i] * r_ if sh_[i] == sh_[i] else gh
                sga = sa_[i] * r_ if sa_[i] == sa_[i] else ga
                gh = (1 - wx - ws) * rh[i] + wx * xh[i] + ws * sgh
                ga = (1 - wx - ws) * ra[i] + wx * xa[i] + ws * sga
        pending.append((pl, th, ta, gh, ga, eh, ea, kh, ka, neutral[i], rawt))
        last[th] = last[ta] = day
        cnt[th] += 1
        cnt[ta] += 1
        if stage[i] != "PRESEASON":
            since[th] += 1
            since[ta] += 1
    apply()
    out = dict(lh=lh, la=la, mu=mu_row, rest_h=rest_h, rest_a=rest_a, nh=nh, na=na, ewt_h=ewt_h, ewt_a=ewt_a, ewm_h=ewm_h,
               ewm_a=ewm_a)
    if return_state:
        state = dict(att=att, dfn=dfn, last=last, cnt=cnt, since=since, ewt=ewt, ewm=ewm, mbar=mbar, mu=mu, home=home,
                     pool_first=pool_first, npl=npl, gpa=gpa, params=p, pool_params=pp)
        return out, state
    return out


# ------------------------------------------------------------------ regulation grid with strength-dependent margin weights
_X = np.arange(G)
_D = _X[:, None] - _X[None, :]
_LOGF = gammaln(_X + 1)
_SGN = np.sign(_D).astype(float)
_A0 = (_D == 0).astype(float)
_A1 = (np.abs(_D) == 1).astype(float)
_A2 = (np.abs(_D) == 2).astype(float)
_A3 = (np.abs(_D) == 3).astype(float)
NTH_V4 = 8
NTH_EXT = 13  # + a0, a1, a2, t3, a3


def _grid1(lh, la, theta, shift, mu=None):
    c, ch, t0, t1, t2 = theta[:5]
    rho = math.exp(theta[5])
    m = 0.5 * (np.log(lh) + np.log(la))
    m2 = m if mu is None else mu + math.exp(theta[7]) * (m - mu)
    a = m2 + rho * (np.log(lh) - m) + c + ch + shift
    b = m2 + rho * (np.log(la) - m) + c - ch + shift
    lp = (_X[None, :, None] * a[:, None, None] - np.exp(a)[:, None, None] - _LOGF[None, :, None]
          + _X[None, None, :] * b[:, None, None] - np.exp(b)[:, None, None] - _LOGF[None, None, :])
    w = t0 * _A0 + t1 * _A1 + t2 * _A2
    lp = lp + w[None]
    if len(theta) > NTH_V4:
        a0, a1, a2, t3, a3 = theta[8:13]
        x = (np.log(lh) - np.log(la))[:, None, None]
        lp = lp + a0 * np.abs(x) * _A0[None] + x * _SGN[None] * (a1 * _A1 + a2 * _A2 + a3 * _A3)[None] + t3 * _A3[None]
    lp -= lp.max(axis=(1, 2), keepdims=True)
    pr = np.exp(lp)
    return pr / pr.sum(axis=(1, 2), keepdims=True)


def grid2(lh, la, theta, mu=None):
    s = theta[6]
    if s <= 1e-9:
        return _grid1(lh, la, theta, 0.0, mu)
    return 0.5 * (_grid1(lh, la, theta, s, mu) + _grid1(lh, la, theta, -s, mu))


def fit_grid2(lh, la, rh, ra, mu, ext=False, prior=None, lam=0.0, max_rows=M.GRID_FIT_MAX):
    """v4's fit_grid (same subsample, bounds and penalty) with the optional extension parameters and an optional
    ridge pull toward a prior theta (hierarchical shrinkage: lam per game)."""
    if len(lh) > max_rows:
        ix = np.linspace(0, len(lh) - 1, max_rows).astype(int)
        lh, la, rh, ra, mu = lh[ix], la[ix], rh[ix], ra[ix], mu[ix]
    rh = np.minimum(rh, G - 1).astype(int)
    ra = np.minimum(ra, G - 1).astype(int)
    idx = np.arange(len(lh))
    x0 = [0, 0, 0, 0, 0, 0, 0.1, 0.0]
    bounds = [(-0.5, 0.5), (-0.3, 0.3), (-1.5, 1.5), (-1.5, 1.5), (-1.5, 1.5), (-0.7, 0.4), (0.0, 0.5), (-2.5, 0.3)]
    if ext:
        x0 = x0 + [0.0] * 5
        bounds = bounds + [(-1.0, 1.0), (-1.5, 1.5), (-1.5, 1.5), (-1.5, 1.5), (-1.5, 1.5)]
    pr0 = None if prior is None else np.asarray(prior, float)[:len(x0)]
    if pr0 is not None:
        x0 = list(np.clip(pr0, [b[0] for b in bounds], [b[1] for b in bounds]))

    def nll(th):
        pr = grid2(lh, la, th, mu)
        v = -np.log(pr[idx, rh, ra] + 1e-300).mean() + 0.5 * 1e-3 * np.sum(np.square(th))
        if pr0 is not None and lam > 0:
            v += lam * np.sum(np.square(th - pr0)) / len(lh)
        return v

    r = minimize(nll, np.array(x0, float), method="L-BFGS-B", bounds=bounds)
    return r.x


def fit_glm2(X, lh, la, rh, ra, ridge=5.0, prior=None, lam=0.0):
    """M.fit_glm with an optional ridge pull (lam, total over the sample) toward prior coefficients."""
    n, m = X.shape
    g0 = np.zeros(2 * m) if prior is None else np.asarray(prior, float)

    def f(g):
        gh, ga = g[:m], g[m:]
        a = np.log(lh) + X @ gh
        b = np.log(la) + X @ ga
        ea, eb = np.exp(a), np.exp(b)
        llv = rh * a - ea + ra * b - eb
        dg = g - g0
        v = -llv.sum() / n + ridge / n * (g @ g) + lam / n * (dg @ dg)
        gr = np.concatenate([-(X.T @ (rh - ea)), -(X.T @ (ra - eb))]) / n + 2 * ridge / n * g + 2 * lam / n * dg
        return v, gr

    r = minimize(f, g0.copy(), jac=True, method="L-BFGS-B")
    return r.x[:m], r.x[m:]


def final_dists2(lh, la, theta, beta, mu=None):
    pr = grid2(lh, la, theta, mu)
    n = len(lh)
    q = expit(beta[0] + beta[1] * (np.log(lh) - np.log(la)))
    pm = np.zeros((n, 2 * G - 1))
    pt = np.zeros((n, 2 * G))
    tot = _X[:, None] + _X[None, :]
    for dd in range(-(G - 1), G):
        msk = _D == dd
        if dd == 0:
            tie = pr[:, msk]
            ptie = tie.sum(axis=1)
            pm[:, G] += q * ptie
            pm[:, G - 2] += (1 - q) * ptie
            for j in range(G):
                pt[:, 2 * j + 1] += tie[:, j]
        else:
            pm[:, G - 1 + dd] += pr[:, msk].sum(axis=1)
    for s in range(2 * G - 1):
        msk = (tot == s) & (_D != 0)
        pt[:, s] += pr[:, msk].sum(axis=1)
    return pm, pt, pr


# ------------------------------------------------------------------ calibration fits for one refit date
CAL_YEARS = 4
MIN_CAL = 1500


def cal_fit2(d, f, X, year, ext=False, hier=False, lam_grid=1500.0, lam_glm=1500.0, min_rows_hier=300, small_only=False):
    """v4's cal_fit (rows dated in [year-4, year)) with the grid extension (ext) and/or hierarchical shrinkage of each
    competition's GLM and grid toward the pooled fit (hier; then every competition with >= min_rows_hier rows gets its
    own shrunk fit instead of v4's all-or-nothing 1,500-row switch; small_only: only competitions under 1,500 rows are
    shrunk, the others keep v4's own unshrunk fit)."""
    yrs = d.year.to_numpy()
    w = (yrs >= year - CAL_YEARS) & (yrs < year)
    if w.sum() < 500:
        w = yrs < year
    lh, la = f["lh"], f["la"]
    rh, ra = d.reg_h.to_numpy(float), d.reg_a.to_numpy(float)
    mu = f["mu"]
    gh, ga = M.fit_glm(X[w], lh[w], la[w], rh[w], ra[w])
    lh2 = lh * np.exp(X @ gh)
    la2 = la * np.exp(X @ ga)
    tie = rh == ra
    home_won = (d.hg.to_numpy() > d.ag.to_numpy()).astype(float)
    th_all = fit_grid2(lh2[w], la2[w], rh[w], ra[w], mu[w], ext=ext)
    be_all = M.fit_ot(lh2[w & tie], la2[w & tie], home_won[w & tie])
    out = {"_pooled": dict(gh=gh, ga=ga, theta=th_all, beta=be_all, n=int(w.sum()))}
    comps = d.comp.to_numpy()
    need = min_rows_hier if hier else MIN_CAL
    for c in np.unique(comps[w]):
        wc = w & (comps == c)
        if wc.sum() < need:
            continue
        shrink_c = hier and not (small_only and wc.sum() >= MIN_CAL)
        if shrink_c:
            ghc, gac = fit_glm2(X[wc], lh[wc], la[wc], rh[wc], ra[wc], ridge=20.0, prior=np.concatenate([gh, ga]),
                                lam=lam_glm)
        else:
            ghc, gac = M.fit_glm(X[wc], lh[wc], la[wc], rh[wc], ra[wc], ridge=20.0)
        l1, l2 = lh * np.exp(X @ ghc), la * np.exp(X @ gac)
        if shrink_c:
            th = fit_grid2(l1[wc], l2[wc], rh[wc], ra[wc], mu[wc], ext=ext, prior=th_all, lam=lam_grid)
        else:
            th = fit_grid2(l1[wc], l2[wc], rh[wc], ra[wc], mu[wc], ext=ext)
        wt = wc & tie
        be = M.fit_ot(l1[wt], l2[wt], home_won[wt]) if wt.sum() >= 200 else be_all
        out[c] = dict(gh=ghc, ga=gac, theta=th, beta=be, n=int(wc.sum()))
    return out


def apply_cal2(cal, comps, lh, la, X, mu):
    n = len(lh)
    pm = np.zeros((n, 2 * G - 1))
    pt = np.zeros((n, 2 * G))
    pr = np.zeros((n, G, G))
    for c in np.unique(comps):
        ix = np.where(comps == c)[0]
        cc = cal[c] if c in cal else cal["_pooled"]
        l1 = lh[ix] * np.exp(X[ix] @ cc["gh"])
        l2 = la[ix] * np.exp(X[ix] @ cc["ga"])
        pm[ix], pt[ix], pr[ix] = final_dists2(l1, l2, np.asarray(cc["theta"]), cc["beta"], mu[ix])
    return pm, pt, pr


# ------------------------------------------------------------------ post-calibration (monotone map on the CDF)
def _logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def platt_fit(P, Y, ridge=200.0):
    """One map logit p' = a + b*logit p for all thresholds of a family. P, Y: (n, k) probabilities and outcomes.
    Ridge pulls (a, b) toward the identity (0, 1); ridge is in games."""
    z = _logit(P).ravel()
    y = Y.ravel().astype(float)
    n = len(z) / max(P.shape[1], 1)

    def f(w):
        s = w[0] + w[1] * z
        v = np.mean(np.logaddexp(0, s) - y * s) + ridge / n / P.shape[1] * (w[0] ** 2 + (w[1] - 1) ** 2)
        e = expit(s) - y
        g = np.array([e.mean(), (e * z).mean()]) + 2 * ridge / n / P.shape[1] * np.array([w[0], w[1] - 1])
        return v, g

    return minimize(f, np.array([0.0, 1.0]), jac=True, method="L-BFGS-B").x


def platt_apply_cdf(cdf_gt, w):
    """cdf_gt: P(X > k) values (any shape); returns the mapped values (monotone, so the CDF stays coherent)."""
    if w is None:
        return cdf_gt
    return expit(w[0] + w[1] * _logit(cdf_gt))


def dist_from_gt(gt_vals):
    """From P(X > k) on consecutive integer k = lo-1..hi (decreasing) to point masses on lo..hi."""
    g = np.asarray(gt_vals, float)
    return np.clip(g[..., :-1] - g[..., 1:], 0, None)
