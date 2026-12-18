"""Ice hockey model boost (17 Dec 2026): features, rating models and outcome distributions.

Two model families, both strictly walk-forward (a game is predicted from games dated before its date only):

1. Baseline = the repository's current approach (ml/sport_models/engine.py): logistic rating with K=0.20 and home 0.22,
   rolling team means (window 20) of goals for/against, margin, |margin|, win; ridge (alpha 120) on standardised
   sums and differences predicting final margin and total; probabilities from the kernel-weighted archive of earlier
   out-of-year projections and outcomes. Box-score fields are absent here (none in the public results rows).

2. Boost = dynamic Poisson attack/defence ratings on REGULATION goals (log-rate gradient updates, per-pool league
   mean and home edge learnt online, season-break shrinkage, newcomer prior), then a regulation score grid
   P(x, y) ~ Pois(x; s*lh) Pois(y; s*la) * w(x - y) with learnt margin weights w(0), w(+-1), w(+-2) (regulation-tie
   inflation and the empty-net transfer from one- to two-goal margins), plus a logistic OT/shootout winner model.
   Final score = regulation + 1 goal to the OT/SO winner when level. Calibration parameters are refitted every
   1 January from earlier out-of-time rows only. A log-linear (Poisson GLM) layer adjusts the two rates for
   schedule (back-to-back, long rest), playoff/preseason, early-season clubs and, when EW_FEATURES is on, a fast
   EWMA of each club's recent total and margin residuals against the ratings (kept only if walk-forward says so).
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, gammaln

G = 13  # goal grid 0..12 per side in regulation
POOL = {"NHL Preseason": "NHL"}
DEFAULT = dict(k=0.045, k_mu=0.004, k_home=0.002, shrink=0.75, new_att=-0.06, new_def=-0.06,
               home0=0.06, gap_days=60, k_pre=0.5, k_po=1.0, w_win=0.0, wx=0.0, pre_scale=1.0, ew=0.1)


def pool_of(comp):
    return POOL.get(comp, comp)


# ------------------------------------------------------------------ dynamic Poisson ratings
def rate(d: pd.DataFrame, p: dict | None = None, return_state: bool = False):
    """One pass over games in time order. Returns arrays lh, la (pre-game regulation goal rates) and features.
    Games on the same date are all predicted before any of them updates the state (date + 1 day rule).
    p may hold "per_pool": {pool: {param: value}} overrides chosen per competition pool."""
    p = {**DEFAULT, **(p or {})}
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
    else:
        xh = xa = np.full(n, np.nan)
    neutral = d.neutral.to_numpy()
    stage = d.stage.astype(str).to_numpy()
    att, dfn, last, cnt = {}, {}, {}, {}
    ewt, ewm = {}, {}  # fast EWMA of each club's total and margin residuals (regulation goals vs expectation)
    ewt_h = np.empty(n)
    ewt_a = np.empty(n)
    ewm_h = np.empty(n)
    ewm_a = np.empty(n)
    mu_row = np.empty(n)
    mbar = {}
    mu, home, pool_first, npl, pp = {}, {}, {}, {}, {}
    pending = []
    cur = None

    def apply():
        for (pl, th, ta, gh, ga, eh, ea, kk, neu) in pending:
            q = pp[pl]
            a_ = q["ew"]
            rt, rm = (gh + ga) - (eh + ea), (gh - ga) - (eh - ea)
            ewt[th] = (1 - a_) * ewt[th] + a_ * rt
            ewt[ta] = (1 - a_) * ewt[ta] + a_ * rt
            ewm[th] = (1 - a_) * ewm[th] + a_ * rm
            ewm[ta] = (1 - a_) * ewm[ta] - a_ * rm
            att[th] += kk * (gh - eh)
            dfn[ta] -= kk * (gh - eh)
            att[ta] += kk * (ga - ea)
            dfn[th] -= kk * (ga - ea)
            npl[pl] += 1
            mu[pl] += max(q["k_mu"], 1.0 / (npl[pl] + 10)) * math.log((gh + ga + 1.0) / (eh + ea + 1.0))
            if not neu:
                home[pl] += max(q["k_home"], 1.0 / (npl[pl] + 30)) * ((gh - ga) - (eh - ea)) / (eh + ea + 1.0)
        pending.clear()

    for i in range(n):
        day = days[i]
        if day != cur:
            apply()
            cur = day
        pl = pool_of(comps[i])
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
                ewt[t] = ewm[t] = 0.0
            elif last[t] is not None and day - last[t] > q["gap_days"] and comps[i] != "NHL Preseason":
                att[t] *= q["shrink"]
                dfn[t] *= q["shrink"]
                ewt[t] *= 0.5
                ewm[t] *= 0.5
        hadv = 0.0 if neutral[i] else home[pl]
        sc = q["pre_scale"] if stage[i] == "PRESEASON" else 1.0
        eh = math.exp(mu[pl] + sc * (hadv / 2 + att[th] - dfn[ta]))
        ea = math.exp(mu[pl] + sc * (-hadv / 2 + att[ta] - dfn[th]))
        lh[i], la[i] = eh, ea
        # league reference level for the total shrink: EWMA (about 100 games) of the pre-game mean log rate of the
        # pool's games (pre-game quantities only), so shrinking toward it leaves the average total unchanged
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
        gh, ga = rh[i], ra[i]
        if q["wx"] > 0 and xh[i] == xh[i] and xa[i] == xa[i]:
            gh = (1 - q["wx"]) * gh + q["wx"] * xh[i]
            ga = (1 - q["wx"]) * ga + q["wx"] * xa[i]
        pending.append((pl, th, ta, gh, ga, eh, ea, kk, neutral[i]))
        last[th] = last[ta] = day
        cnt[th] += 1
        cnt[ta] += 1
    apply()
    out = dict(lh=lh, la=la, mu=mu_row, rest_h=rest_h, rest_a=rest_a, nh=nh, na=na, ewt_h=ewt_h, ewt_a=ewt_a, ewm_h=ewm_h,
               ewm_a=ewm_a)
    if return_state:
        state = dict(att=att, dfn=dfn, last=last, cnt=cnt, ewt=ewt, ewm=ewm, mbar=mbar, mu=mu, home=home, pool_first=pool_first, npl=npl,
                     params=p, pool_params=pp)
        return out, state
    return out


def pois_loglik(lh, la, rh, ra):
    return (rh * np.log(lh) - lh - gammaln(rh + 1) + ra * np.log(la) - la - gammaln(ra + 1))


# ------------------------------------------------------------------ regulation grid with margin weights
_X = np.arange(G)
_D = _X[:, None] - _X[None, :]
_LOGF = gammaln(_X + 1)


def _grid1(lh, la, theta, shift, mu=None):
    c, ch, t0, t1, t2 = theta[:5]
    rho = math.exp(theta[5]) if len(theta) > 5 else 1.0
    m = 0.5 * (np.log(lh) + np.log(la))
    m2 = m
    if len(theta) > 7 and mu is not None:  # shrink the game's total level toward the league level mu
        m2 = mu + math.exp(theta[7]) * (m - mu)
    a = m2 + rho * (np.log(lh) - m) + c + ch + shift
    b = m2 + rho * (np.log(la) - m) + c - ch + shift
    lp = (_X[None, :, None] * a[:, None, None] - np.exp(a)[:, None, None] - _LOGF[None, :, None]
          + _X[None, None, :] * b[:, None, None] - np.exp(b)[:, None, None] - _LOGF[None, None, :])
    w = np.zeros((G, G))
    w[_D == 0] = t0
    w[np.abs(_D) == 1] = t1
    w[np.abs(_D) == 2] = t2
    lp = lp + w[None]
    lp -= lp.max(axis=(1, 2), keepdims=True)
    pr = np.exp(lp)
    return pr / pr.sum(axis=(1, 2), keepdims=True)


def grid(lh, la, theta, mu=None):
    """theta = (c, ch, t0, t1, t2[, r[, s[, k]]]): rate scale, home-rate tilt, log weights of margin 0, +-1, +-2, log
    of the spread factor exp(r) applied to the two log rates around their mean (r < 0 tempers over-confident gaps),
    s >= 0, a game-level common shift of both log rates by +-s with equal weight (extra variance of totals), and
    log of the factor exp(k) that shrinks the game's mean log rate toward the league level mu (EWMA of the pool's
    pre-game mean log rates; k < 0 tempers over-wide total projections). Returns (n, G, G) probabilities of regulation scores."""
    s = theta[6] if len(theta) > 6 else 0.0
    if s <= 1e-9:
        return _grid1(lh, la, theta, 0.0, mu)
    return 0.5 * (_grid1(lh, la, theta, s, mu) + _grid1(lh, la, theta, -s, mu))


TOTAL_SHRINK = True
GRID_FIT_MAX = 8000  # rows per grid fit (deterministic, evenly spaced subsample; 7 parameters)


def fit_grid(lh, la, rh, ra, wts=None, mu=None):
    if len(lh) > GRID_FIT_MAX:
        ix = np.linspace(0, len(lh) - 1, GRID_FIT_MAX).astype(int)
        lh, la, rh, ra = lh[ix], la[ix], rh[ix], ra[ix]
        mu = None if mu is None else mu[ix]
        wts = None if wts is None else wts[ix]
    rh = np.minimum(rh, G - 1).astype(int)
    ra = np.minimum(ra, G - 1).astype(int)
    wts = np.ones(len(lh)) if wts is None else wts
    idx = np.arange(len(lh))

    def nll(th):
        pr = grid(lh, la, th, mu)
        return -(wts * np.log(pr[idx, rh, ra] + 1e-300)).sum() / wts.sum() + 0.5 * 1e-3 * np.sum(np.square(th))

    x0 = [0, 0, 0, 0, 0, 0, 0.1]
    bounds = [(-0.5, 0.5), (-0.3, 0.3), (-1.5, 1.5), (-1.5, 1.5), (-1.5, 1.5), (-0.7, 0.4), (0.0, 0.5)]
    if mu is not None and TOTAL_SHRINK:
        x0, bounds = x0 + [0.0], bounds + [(-2.5, 0.3)]
    r = minimize(nll, np.array(x0, float), method="L-BFGS-B", bounds=bounds)
    return r.x


def fit_ot(lh, la, home_won, wts=None):
    x = np.log(lh) - np.log(la)
    wts = np.ones(len(x)) if wts is None else wts

    def nll(b):
        q = expit(b[0] + b[1] * x).clip(1e-9, 1 - 1e-9)
        return -(wts * (home_won * np.log(q) + (1 - home_won) * np.log(1 - q))).sum() / wts.sum() + 1e-3 * b @ b

    return minimize(nll, np.array([0.0, 0.5]), method="L-BFGS-B").x


def final_dists(lh, la, theta, beta, mu=None):
    """Return (pm, pt): probabilities of final margin (home - away, incl. OT/SO goal) on -12..12 and of final total
    0..25, per game."""
    pr = grid(lh, la, theta, mu)
    n = len(lh)
    q = expit(beta[0] + beta[1] * (np.log(lh) - np.log(la)))
    pm = np.zeros((n, 2 * G - 1))
    pt = np.zeros((n, 2 * G))
    tot = _X[:, None] + _X[None, :]
    for dd in range(-(G - 1), G):
        m = _D == dd
        if dd == 0:
            tie = pr[:, m]  # (n, G) by tie level
            ptie = tie.sum(axis=1)
            pm[:, G - 1 + 1] += q * ptie
            pm[:, G - 1 - 1] += (1 - q) * ptie
            lv = np.arange(G)
            for j in range(G):
                pt[:, 2 * j + 1] += tie[:, j]
        else:
            pm[:, G - 1 + dd] += pr[:, m].sum(axis=1)
    for s in range(2 * G - 1):
        m = (tot == s) & (_D != 0)
        pt[:, s] += pr[:, m].sum(axis=1)
    return pm, pt, pr


MARGINS = np.arange(-(G - 1), G)
TOTALS = np.arange(2 * G)


def p_margin_gt(pm, k):
    """P(final home margin > k) for each row; k may be an array (per row)."""
    k = np.broadcast_to(np.asarray(k, float), (pm.shape[0],))
    return (pm * (MARGINS[None, :] > k[:, None])).sum(axis=1)


def p_margin_eq(pm, k):
    k = np.broadcast_to(np.asarray(k, float), (pm.shape[0],))
    return (pm * (MARGINS[None, :] == k[:, None])).sum(axis=1)


def p_total_gt(pt, k):
    k = np.broadcast_to(np.asarray(k, float), (pt.shape[0],))
    return (pt * (TOTALS[None, :] > k[:, None])).sum(axis=1)


def p_total_eq(pt, k):
    k = np.broadcast_to(np.asarray(k, float), (pt.shape[0],))
    return (pt * (TOTALS[None, :] == k[:, None])).sum(axis=1)


# ------------------------------------------------------------------ rest / schedule GLM on top of the ratings
EW_FEATURES = True


def rest_features(f, stage, ew=None):
    b2b_h = (f["rest_h"] <= 1).astype(float)
    b2b_a = (f["rest_a"] <= 1).astype(float)
    long_h = (f["rest_h"] >= 4).astype(float)
    long_a = (f["rest_a"] >= 4).astype(float)
    po = (stage == "PLAYOFF").astype(float)
    pre = (stage == "PRESEASON").astype(float)
    early_h = (f["nh"] < 10).astype(float)
    early_a = (f["na"] < 10).astype(float)
    cols = [b2b_h, b2b_a, long_h, long_a, po, pre, early_h, early_a]
    if EW_FEATURES if ew is None else ew:
        cols += [np.clip(f["ewt_h"] + f["ewt_a"], -4, 4), np.clip(f["ewm_h"] - f["ewm_a"], -4, 4)]
    return np.column_stack(cols)


def fit_glm(X, lh, la, rh, ra, ridge=5.0):
    """Two log-linear rate adjustments: log lh' = log lh + X @ gh ; log la' = log la + X @ ga (Poisson, ridge)."""
    n, m = X.shape

    def nll(g):
        gh, ga = g[:m], g[m:]
        a = np.log(lh) + X @ gh
        b = np.log(la) + X @ ga
        ll = rh * a - np.exp(a) + ra * b - np.exp(b)
        return -ll.sum() / n + ridge / n * (g @ g)

    def grad(g):
        gh, ga = g[:m], g[m:]
        ea = np.exp(np.log(lh) + X @ gh)
        eb = np.exp(np.log(la) + X @ ga)
        return np.concatenate([-(X.T @ (rh - ea)), -(X.T @ (ra - eb))]) / n + 2 * ridge / n * g

    r = minimize(nll, np.zeros(2 * m), jac=grad, method="L-BFGS-B")
    return r.x[:m], r.x[m:]


# ------------------------------------------------------------------ baseline (current repository approach)
def baseline_features(d: pd.DataFrame, window=20):
    """engine.design() reproduced for this table: rating K=0.20 logistic with home 0.22, decay after 45 idle days,
    log games, log rest, games in last 7 days, idle flag, rolling means of pf, pa, pf-pa, |pf-pa|, win;
    league rolling means of margin and total (window 200). Same-day games do not update each other."""
    n = len(d)
    comps = d.comp.to_numpy()
    homes = d.home.to_numpy()
    aways = d.away.to_numpy()
    days = (d.ts.to_numpy() // 86400).astype(np.int64)
    hg = d.hg.to_numpy(float)
    ag = d.ag.to_numpy(float)
    neutral = d.neutral.to_numpy()
    teams, lgs = {}, {}
    X = np.full((n, 3 + 1 + 11 * 2), np.nan)
    ok = np.zeros(n, bool)
    pending = []
    cur = None

    def blank(k):
        return {"n": 0, "last": 0, "rating": 0.0, "hist": [None] * k, "recent": []}

    def adv(t, vals, day, win, inc):
        t["n"] += 1
        t["last"] = day
        t["recent"] = t["recent"][-12:] + [day]
        t["rating"] += inc
        for j, x in enumerate(vals):
            o = t["hist"][j]
            t["hist"][j] = x if o is None else o + (x - o) / min(win, t["n"])

    def apply():
        for (a, b, lg, pf, pa, neu, day) in pending:
            y = 1.0 if pf > pa else 0.0
            ch = 0.20 * (y - expit(a["rating"] - b["rating"] + (0.0 if neu else 0.22)))
            adv(a, [pf, pa, pf - pa, abs(pf - pa), y], day, window, ch)
            adv(b, [pa, pf, pa - pf, abs(pf - pa), 1 - y], day, window, -ch)
            adv(lg, [pf - pa, pf + pa], day, 200, 0.0)
        pending.clear()

    for i in range(n):
        day = days[i]
        if day != cur:
            apply()
            cur = day
        pl = pool_of(comps[i])
        tm = teams.setdefault(pl, {})
        a = tm.setdefault(homes[i], blank(5))
        b = tm.setdefault(aways[i], blank(5))
        lg = lgs.setdefault(comps[i], blank(2))

        def side(t):
            age = day - t["last"] if t["last"] else 30
            dec = 0.5 ** (max(age - 45, 0) / 220)
            return [t["rating"] * dec, math.log1p(min(100, t["n"])), math.log1p(min(age, 30)),
                    sum(day - d0 <= 7 for d0 in t["recent"]), float(age > 45),
                    *[np.nan if v is None else v for v in t["hist"]]]

        L, R = side(a), side(b)
        lgh = [np.nan if v is None else v for v in lg["hist"]]
        X[i, 0] = float(not neutral[i])
        X[i, 1:3] = lgh
        X[i, 3] = abs(L[0] - R[0])
        X[i, 4:4 + 10] = [v - w for v, w in zip(L, R)]
        X[i, 14:24] = [v + w for v, w in zip(L, R)]
        ok[i] = lg["n"] >= 50 and min(a["n"], b["n"]) >= 4
        pending.append((a, b, lg, hg[i], ag[i], neutral[i], day))
    apply()
    return X[:, :24], ok


def ridge_fit(x, y, alpha=120.0):
    cnt = np.maximum(1, np.isfinite(x).sum(axis=0))
    avg = np.nansum(x, axis=0) / cnt
    sc = np.sqrt(np.nansum((x - avg) ** 2, axis=0) / cnt)
    sc[sc < 1e-6] = 1.0
    z = np.nan_to_num((x - avg) / sc).clip(-5, 5)
    z1 = np.column_stack([z, np.ones(len(z))])
    reg = np.eye(z1.shape[1]) * alpha
    reg[-1, -1] = 0
    coef = np.linalg.solve(z1.T @ z1 + reg, z1.T @ y)
    return dict(avg=avg, sc=sc, coef=coef)


def ridge_predict(m, x):
    z = np.nan_to_num((x - m["avg"]) / m["sc"]).clip(-5, 5)
    return np.column_stack([z, np.ones(len(z))]) @ m["coef"]


def kernel_probs(archive, query, ks_m, ks_t):
    """engine.distribution(): weight earlier (pred_u, pred_v, u, v) rows by closeness of projections.
    Returns P(u > k) for ks_m and P(v > k) for ks_t, plus E[u], E[v]."""
    scale = np.maximum(archive[:, :2].std(axis=0), 0.12 * archive[:, 2:4].std(axis=0)).clip(0.15)
    out_m = np.zeros((len(query), len(ks_m)))
    out_t = np.zeros((len(query), len(ks_t)))
    eu = np.zeros(len(query))
    ev = np.zeros(len(query))
    um = (archive[:, 2][:, None] > np.asarray(ks_m)[None, :]).astype(float)
    vt = (archive[:, 3][:, None] > np.asarray(ks_t)[None, :]).astype(float)
    for s in range(0, len(query), 512):
        q = query[s:s + 512]
        dist = (((archive[None, :, :2] - q[:, None, :]) / scale) ** 2).sum(axis=2)
        kth = min(39, dist.shape[1] - 1)
        width = np.maximum(0.22, np.partition(dist, kth, axis=1)[:, kth])
        w = np.exp(-0.5 * (dist - dist.min(axis=1, keepdims=True)) / width[:, None])
        w = 0.95 * w / w.sum(axis=1, keepdims=True) + 0.05 / w.shape[1]
        out_m[s:s + 512] = w @ um
        out_t[s:s + 512] = w @ vt
        eu[s:s + 512] = w @ archive[:, 2]
        ev[s:s + 512] = w @ archive[:, 3]
    return out_m, out_t, eu, ev
