"""Shared scorer. Every sport is judged by these functions so results can be compared.

pushes and voids are dropped; p is conditional on no push. d = challenger - incumbent, negative is better.
Intervals resample whole games, never single rows."""
import numpy as np

EPS = 1e-6


def decided(p, push):
    p, push = np.asarray(p, float), np.nan_to_num(np.asarray(push, float))
    return np.clip(p / np.clip(1 - push, EPS, None), EPS, 1 - EPS)


def logloss(p, y):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS); y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier(p, y):
    return (np.asarray(p, float) - np.asarray(y, float)) ** 2


def paired(new, old, y, game, loss=logloss, reps=4000, seed=1):
    """Mean over games of the per-game mean loss difference, with a 95% game bootstrap."""
    d = loss(new, y) - loss(old, y)
    _, g = np.unique(np.asarray(game).astype(str), return_inverse=True)
    m = np.bincount(g, d) / np.bincount(g)
    rng = np.random.default_rng(seed); n = len(m)
    b = np.array([m[rng.integers(0, n, n)].mean() for _ in range(reps)])
    lo, hi = np.quantile(b, [.025, .975])
    return dict(games=n, rows=len(d), new=float(loss(new, y).mean()), old=float(loss(old, y).mean()),
                diff=float(m.mean()), lo=float(lo), hi=float(hi))


def calibration(p, y, bins=10):
    p, y = np.asarray(p, float), np.asarray(y, float)
    c = np.clip((p * bins).astype(int), 0, bins - 1)
    return [(b / bins, int((c == b).sum()), float(p[c == b].mean()), float(y[c == b].mean()))
            for b in range(bins) if (c == b).any()]


def slope(p, y):
    """Logistic calibration slope and intercept. Below 1 means the probabilities are too extreme."""
    from scipy.optimize import minimize
    x = np.log(np.clip(p, EPS, 1 - EPS) / (1 - np.clip(p, EPS, 1 - EPS))); y = np.asarray(y, float)
    f = lambda t: np.logaddexp(0, t[0] + t[1] * x).sum() - (y * (t[0] + t[1] * x)).sum()
    a, b = minimize(f, [0., 1.]).x
    return float(b), float(a)
