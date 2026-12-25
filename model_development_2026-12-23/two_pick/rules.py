"""The fixed pair rules R0 and S1-S9 from PLAN_2026-12-23.md. No price, no result and no menu position is read here.

A game's menu is a list of picks. Each pick has a kind of line, a side, a reference chance and a new-model chance.
A pair takes two different kinds. For each pair the new model also gives the chance that both win.
"""
import numpy as np

EPS = 1e-9
RULES = ("R0", "S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9")


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def odds_ratio(p, q, b, floor=1e-6):
    """Strength of the link between two picks, free of how likely each one is."""
    c = [np.maximum(v, floor) for v in (b, p - b, q - b, 1 - p - q + b)]
    return c[0] * c[3] / (c[1] * c[2])


def both_from(p, q, r):
    """Chance that both win from two single chances and an odds ratio (Plackett). Works on arrays."""
    p, q, r = np.broadcast_arrays(*(np.asarray(v, float) for v in (p, q, r)))
    s = 1 + (p + q) * (r - 1)
    with np.errstate(divide="ignore", invalid="ignore"):
        b = (s - np.sqrt(np.maximum(s * s - 4 * r * (r - 1) * p * q, 0))) / (2 * (r - 1))
    b = np.where(np.abs(r - 1) < 1e-7, p * q, b)
    return np.clip(b, np.maximum(0, p + q - 1), np.minimum(p, q))


def best(*keys):
    """Column of the best pair in each row: highest first key, then the next. Values within 1e-9 are ties, and the last tie
    is broken by the fixed column order, which is the alphabetical order of kind and side, never the order on the menu."""
    keep = np.ones(keys[0].shape, bool)
    for k in keys:
        k = np.where(keep, k, -np.inf)
        keep &= k >= k.max(1, keepdims=True) - EPS
    return keep.argmax(1)


def choose(rp, rq, p, q, b):
    """rp, rq: reference single chances of the two picks. p, q, b: new single chances and chance of both. All games x pairs.
    A pair that is not on a game's menu holds nan. Returns the chosen pair column for each rule."""
    bad = ~np.isfinite(rp + rq + p + q + b)
    rp, rq, p, q, b = (np.where(bad, 0.0, v) for v in (rp, rq, p, q, b))
    hide = lambda v: np.where(bad, -np.inf, v)  # noqa: E731
    rows = np.arange(len(p))
    out = {}
    out["R0"] = r0 = best(hide(1 - (1 - rp) * (1 - rq)), hide(rp * rq))
    a = p + q - b
    out["S1"] = best(hide(a), hide(b))
    out["S2"] = best(hide(b), hide(a))
    out["S3"] = best(hide(p + q), hide(a))
    near = hide(a) >= hide(a).max(1, keepdims=True) - 0.01 - EPS
    out["S4"] = best(np.where(near, b, -np.inf), hide(a))

    def keep_unless(a, b, least):
        da, db = a - a[rows, r0][:, None], b - b[rows, r0][:, None]
        low = np.minimum(da, db)
        ok = ~bad & ((low > EPS) if least == 0 else (low >= least - EPS))
        pick = best(np.where(ok, low, -np.inf), np.where(ok, da + db, -np.inf), np.where(ok, da, -np.inf))
        return np.where(ok.any(1), pick, r0)

    out["S5"] = keep_unless(a, b, 0)
    out["S6"] = keep_unless(a, b, 0.02)
    sig = lambda z: 1 / (1 + np.exp(-z))  # noqa: E731
    p7, q7 = sig((logit(rp) + logit(p)) / 2), sig((logit(rq) + logit(q)) / 2)
    b7 = both_from(p7, q7, odds_ratio(p, q, b))
    a7 = p7 + q7 - b7
    out["S7"] = best(hide(a7), hide(b7))
    out["S8"] = keep_unless(a7, b7, 0)
    out["S9"] = best(hide(1 - (1 - p) * (1 - q)), hide(p * q))
    return out
