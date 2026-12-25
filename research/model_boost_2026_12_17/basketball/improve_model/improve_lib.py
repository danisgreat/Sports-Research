"""Shared pieces of the basketball improvement round (MODEL agent, 18 December 2026).

The improved model keeps predict_best's structure (the market's de-margined probability at the request's line, moved
by a residual model) and changes the residual model:
  * features beyond the score model's own probability: the availability shift as its own term (NBA), the distance of the
    model mean from the line in sd units, pace, early season, back-to-backs, the line level;
  * an offset logistic fit (logit p = logit market_p + a + b'x) with an L2 penalty, so real prices (test years) and
    assumed -110 prices (development years) are both handled exactly;
  * a rolling yearly refit: each 1 January the residual weights are refitted on every earlier game with that line
    (the development years' walk-forward protocol, continued), so the weights follow recent seasons;
  * where the residual did not beat the market on development years, p stays the market's (as in predict_best).
Everything that chooses (variant, penalty, where to use) uses development years only (NBA to 2022, NCAA to 2021-22).

This module holds the feature definitions (used identically by develop_improved.py, validate_improved.py and
predict_improved.py) and the offset-logistic fitter.  Pure functions, no network.
"""
from __future__ import annotations

import math

import numpy as np

EARLY_N = 8          # a team with fewer than 8 games this season = early season (market agent's definition)

# feature sets tried on development years (count every (set, penalty) as a model tried)
FEATURES = {
    "lp": ["lp"],
    "line": ["lp", "lvl", "homefav", "big"],
    "lp_av": ["lp", "av"],
    "z_av": ["z", "av"],
    "lp_early": ["lp", "lp_early", "early", "av"],
    "ctx": ["lp", "lvl", "homefav", "big", "pace", "early", "playoff", "b2b_h", "b2b_a", "rest_d", "av"],
    "ctx_int": ["lp", "lp_early", "lp_playoff", "lvl", "homefav", "big", "pace", "early", "playoff", "b2b_h", "b2b_a",
                "rest_d", "av"],
    # stacking: the GBM's distance to the line next to the plain, fast and slow ratings' distances
    "stack": ["z", "z_rt", "z_fast", "z_slow", "av"],
    "stack_ctx": ["z", "z_rt", "z_fast", "z_slow", "av", "lvl", "homefav", "big", "pace", "early", "lp_early", "b2b_h",
                  "b2b_a", "rest_d"],
}
PENALTIES = [1.0, 10.0, 100.0, 1000.0]          # L2 penalty on standardized coefficients (sum over rows = n * mean loss)


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def sig(x):
    return 1.0 / (1.0 + np.exp(-np.asarray(x, float)))


def features(fam, L, mu, sd, pm, av, n_min, playoff, b2b_h, b2b_a, rest_h, rest_a, pace_h, pace_a, comp_mu, pace_mu,
             r_main=None, r_fast=None, r_slow=None):
    """Feature columns (dict of arrays) for the home side of a spread ('S', L = home handicap) or the over ('T', L =
    total line).  mu: score-model mean (margin or total) including any availability shift; sd: its sd; pm: score-model
    probability of the side at L (bank, conditional on no push); av: the availability shift in points (margin for S,
    total for T); n_min: fewer games played of the two teams this season; comp_mu: the competition's mean points per
    team (x_comp_mu); pace_mu: the competition's mean pace (development years); r_main / r_fast / r_slow: the plain,
    fast and slow ratings' expected margin (S) or total (T) before the GBM (x_rm / x_rt and their fast / slow forms)."""
    A = lambda x: np.asarray(x, float)  # noqa: E731
    L, mu, sd, pm, av = A(L), A(mu), A(sd), A(pm), A(av)
    early = (np.nan_to_num(A(n_min), nan=0.0) < EARLY_N).astype(float)
    lp = logit(pm)
    po = np.nan_to_num(A(playoff))
    out = {"lp": lp, "early": early, "lp_early": lp * early, "lp_playoff": lp * po, "playoff": po,
           "b2b_h": np.nan_to_num(A(b2b_h)), "b2b_a": np.nan_to_num(A(b2b_a)),
           "rest_d": np.clip(np.nan_to_num(A(rest_h), nan=2.0), 0, 4) - np.clip(np.nan_to_num(A(rest_a), nan=2.0), 0, 4),
           "av": np.nan_to_num(av) / 5.0}
    sgn = 1.0 if fam == "S" else -1.0
    for k, r in (("z_rt", r_main), ("z_fast", r_fast), ("z_slow", r_slow)):
        r = mu if r is None else np.where(np.isfinite(A(r)), A(r) + np.nan_to_num(av), mu)
        out[k] = (r + sgn * L) / sd
    if fam == "S":
        out["z"] = (mu + L) / sd
        out["lvl"] = np.abs(L) / 10.0
        out["homefav"] = (L < 0).astype(float)
        out["big"] = (np.abs(L) >= 10).astype(float)
        out["pace"] = np.zeros_like(L)
        out["rest_d"] = out["rest_d"]
    else:
        out["z"] = (mu - L) / sd
        out["lvl"] = (L - 2.0 * A(comp_mu)) / 10.0
        out["homefav"] = np.zeros_like(L)
        out["big"] = np.zeros_like(L)
        pace = (np.nan_to_num(A(pace_h), nan=pace_mu) + np.nan_to_num(A(pace_a), nan=pace_mu)) / 2.0
        out["pace"] = (pace - pace_mu) / 5.0
        # schedule terms enter totals symmetrically (both teams tired -> lower total)
        out["b2b_h"] = out["b2b_h"] + out["b2b_a"]
        out["b2b_a"] = np.zeros_like(L)
        out["rest_d"] = np.zeros_like(L)
    return out


class OffsetLogit:
    """logit p = offset + a + b'x, x standardized on the fit rows, L2 penalty lam on b (not a); Newton steps."""

    def __init__(self, cols, lam):
        self.cols, self.lam = list(cols), float(lam)

    def fit(self, X, off, y, w=None):
        X = np.asarray(X, float)
        self.mu = X.mean(0)
        self.sd = X.std(0)
        self.sd[self.sd < 1e-9] = 1.0
        Z = np.column_stack([np.ones(len(X)), (X - self.mu) / self.sd])
        w = np.ones(len(X)) if w is None else np.asarray(w, float)
        beta = np.zeros(Z.shape[1])
        P = np.eye(Z.shape[1]) * self.lam
        P[0, 0] = 0.0
        for _ in range(50):
            eta = off + Z @ beta
            p = sig(eta)
            g = Z.T @ (w * (p - y)) + P @ beta
            H = (Z * (w * p * (1 - p))[:, None]).T @ Z + P + 1e-9 * np.eye(len(beta))
            step = np.linalg.solve(H, g)
            beta -= step
            if np.max(np.abs(step)) < 1e-10:
                break
        self.beta = beta
        return self

    def f(self, X):
        X = np.asarray(X, float)
        return self.beta[0] + ((X - self.mu) / self.sd) @ self.beta[1:]

    def export(self):
        b = self.beta[1:] / self.sd
        a = self.beta[0] - (self.mu / self.sd) @ self.beta[1:]
        return {"cols": self.cols, "lam": self.lam, "intercept": float(a), "coef": [float(x) for x in b]}


def apply_export(m, feats, mp):
    """p (home / over side) from an exported model dict, a features() dict and the market probability"""
    f = m["intercept"] + sum(c * np.asarray(feats[k], float) for k, c in zip(m["cols"], m["coef"]))
    return sig(logit(mp) + f)


def ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def boot_ci(d, rng, B=2000):
    d = np.asarray(d, float)
    n = len(d)
    if n < 20:
        return math.nan, math.nan
    out = []
    for i in range(0, B, 200):
        idx = rng.integers(0, n, size=(min(200, B - i), n))
        out.append(d[idx].mean(1))
    o = np.concatenate(out)
    return float(np.percentile(o, 2.5)), float(np.percentile(o, 97.5))
