"""Count distributions shared by lab.py (tests) and predict_free.py (serving). numpy + scipy only, no price anywhere.

A fitted family gives P(X > k) at every half line k: negative binomial (or Poisson) with mean mu and variance
mu + alpha mu^2, then a logistic recalibration per line fitted on earlier years. The curve is made non-increasing, so the
probability always falls when the line rises, and predict() and joint() read the same curve.
"""
from __future__ import annotations

import numpy as np
from scipy import special

KMAX = {"fh": 9, "ft": 17, "corners": 32}     # last count kept; the last cell holds "this many or more"


def p_over(mu, alpha, k):
    """P(X > k) for a half line k; alpha = 0 is Poisson."""
    n = np.floor(k)
    mu = np.asarray(mu, float)
    a = np.broadcast_to(np.asarray(alpha, float), mu.shape)
    pois = special.pdtrc(n, mu)
    r = 1 / np.maximum(a, 1e-6)
    nb = 1 - special.betainc(r, n + 1, r / (r + mu))
    return np.clip(np.where(a < 2e-6, pois, nb), 1e-9, 1 - 1e-9)


def platt_at(platt, k):
    """(a, b) at half line k: the fitted line itself, the end value outside the fitted lines."""
    ks = np.array(sorted(float(x) for x in platt))
    ab = np.array([platt[str(x)] for x in ks])
    return np.interp(k, ks, ab[:, 0]), np.interp(k, ks, ab[:, 1])


def curve(mu, alpha, platt, fam):
    """Array (n games, KMAX): P(X > 0.5), P(X > 1.5), ... served by the model."""
    mu = np.atleast_1d(np.asarray(mu, float))
    out = np.empty((len(mu), KMAX[fam]))
    for j in range(KMAX[fam]):
        a, b = platt_at(platt, j + .5)
        out[:, j] = special.expit(a + b * special.logit(p_over(mu, alpha, j + .5)))
    return np.minimum.accumulate(out, axis=1)


def pmf(cur):
    """P(X = 0), ..., P(X >= KMAX) from a curve."""
    c = np.c_[np.ones(len(cur)), cur, np.zeros(len(cur))]
    return c[:, :-1] - c[:, 1:]


def _log_pois(mu, n):
    k = np.arange(n + 1)
    return k[None] * np.log(np.asarray(mu)[:, None]) - np.asarray(mu)[:, None] - special.gammaln(k + 1)[None]


def goals_grid(mu_fh, mu_ft, theta, pf, pt, iters=60):
    """Q[game, first-half goals, 90-minute goals]: two Poisson halves tilted by exp(theta (h1-m1)(h2-m2)), then
    fitted (iterative proportional fitting) to the served first-half and 90-minute distributions."""
    A, T = pf.shape[1] - 1, pt.shape[1] - 1
    ms = np.maximum(np.asarray(mu_ft, float) - mu_fh, 0.05)
    l1, l2 = _log_pois(mu_fh, A), _log_pois(ms, T)
    a = np.arange(A + 1)[:, None]; t = np.arange(T + 1)[None]
    b = t - a
    ok = b >= 0
    bb = np.where(ok, b, 0)
    L = l1[:, :, None] + l2[:, bb] + theta * (a[None] - np.asarray(mu_fh)[:, None, None]) * (b[None] - ms[:, None, None])
    Q = np.where(ok[None], np.exp(L), 0.0)
    for _ in range(iters):
        Q *= (pt / np.maximum(Q.sum(1), 1e-300))[:, None, :]
        Q *= (pf / np.maximum(Q.sum(2), 1e-300))[:, :, None]
    return Q / Q.sum((1, 2), keepdims=True)


def corner_grid(pt, pc, phi, iters=30):
    """R[game, 90-minute goals, corners]: product of the served distributions tilted by exp(phi z_goals z_corners), then
    fitted back to both. phi = 0 is independence."""
    if not phi:
        return pt[:, :, None] * pc[:, None, :]
    def z(p):
        k = np.arange(p.shape[1])[None]
        m = (p * k).sum(1, keepdims=True)
        return (k - m) / np.sqrt((p * (k - m) ** 2).sum(1, keepdims=True))
    R = pt[:, :, None] * pc[:, None, :] * np.exp(phi * np.clip(z(pt), -4, 4)[:, :, None] * np.clip(z(pc), -4, 4)[:, None, :])
    for _ in range(iters):
        R *= (pc / np.maximum(R.sum(1), 1e-300))[:, None, :]
        R *= (pt / np.maximum(R.sum(2), 1e-300))[:, :, None]
    return R / R.sum((1, 2), keepdims=True)
