"""The repository's current approach, reproduced on this data as the baseline (research only).

ml/sport_models/engine.py for cricket: inside each competition, the batting side keeps a window-12 running mean of
its first-innings six-over and full scores (history "bat/<team>"), the bowling side the same for what it conceded
("bowl/<team>"); the competition keeps a window-200 running mean. A ridge regression (alpha 120 on standardised
inputs, NaN -> mean) on the league means, differences and sums of side features gives the projected pair, and the
predictive distribution is the kernel-weighted archive of earlier (projection, outcome) pairs of the same
competition (engine.distribution: width = 40th smallest squared distance, floor 0.22; 5% flat mix).
Results enter the next day. A row is ready when the competition has 50 earlier innings and each side 4.
"""
from __future__ import annotations

import math

import numpy as np
from sklearn.linear_model import Ridge

WINDOW, LEAGUE_WINDOW, MIN_POOL, MIN_TEAM = 12, 200, 50, 4


def _blank(k):
    return {"n": 0, "last": 0, "hist": [None] * k, "recent": []}


def _adv(t, vals, day, window):
    t["n"] += 1
    t["last"] = day
    t["recent"] = t["recent"][-12:] + [day]
    for i, x in enumerate(vals):
        if math.isfinite(x):
            old = t["hist"][i]
            t["hist"][i] = float(x if old is None else old + (x - old) / min(window, t["n"]))


def _side(t, day):
    age = day - t["last"] if t["last"] else 30
    return [math.log1p(min(100, t["n"])), math.log1p(min(age, 30)), sum(day - d <= 7 for d in t["recent"]),
            float(age > 45), *[np.nan if v is None else v for v in t["hist"]]]


def design(recs, pkey="y_p"):
    """recs: first-innings dicts in date order with day, comp, bat, bowl, y_total, y_p, valid_total."""
    teams, groups = {}, {}
    X, ok = [], []
    i = 0
    while i < len(recs):
        j = i
        while j < len(recs) and recs[j]["day"] == recs[i]["day"]:
            j += 1
        for g in recs[i:j]:
            tm = teams.setdefault(g["comp"], {})
            a = tm.setdefault("bat/" + g["bat"], _blank(3))
            b = tm.setdefault("bowl/" + g["bowl"], _blank(3))
            lg = groups.setdefault(g["comp"], _blank(2))
            l, r = _side(a, g["day"]), _side(b, g["day"])
            X.append([1.0, *[np.nan if v is None else v for v in lg["hist"]], 0.0,
                      *[v - w for v, w in zip(l, r)], *[v + w for v, w in zip(l, r)]])
            ok.append(lg["n"] >= MIN_POOL and min(a["n"], b["n"]) >= MIN_TEAM)
        for g in recs[i:j]:
            if not g.get("valid_total"):
                continue
            tm = teams[g["comp"]]
            yp = g[pkey] if g[pkey] is not None and math.isfinite(g[pkey]) else np.nan
            vals = [yp, g["y_total"], g["y_total"] - yp if math.isfinite(yp) else np.nan]
            _adv(tm["bat/" + g["bat"]], vals, g["day"], WINDOW)
            _adv(tm["bowl/" + g["bowl"]], vals, g["day"], WINDOW)
            _adv(groups[g["comp"]], [g["y_total"], yp], g["day"], LEAGUE_WINDOW)
        i = j
    return np.asarray(X, float), np.asarray(ok)


def fit(x, y):
    count = np.maximum(1, np.isfinite(x).sum(axis=0))
    avg = np.nansum(x, axis=0) / count
    scale = np.sqrt(np.nansum((x - avg) ** 2, axis=0) / count)
    scale[scale < 1e-6] = 1.0
    z = np.nan_to_num((x - avg) / scale).clip(-5, 5)
    reg = Ridge(alpha=120).fit(z, y)
    return avg, scale, reg


def predict(m, x):
    avg, scale, reg = m
    return reg.predict(np.nan_to_num((x - avg) / scale).clip(-5, 5))


def kernel_probs(arch_proj, arch_y, q_proj, thresholds):
    """engine.distribution on (projected period, projected total) -> P(outcome > threshold) for each column.

    arch_proj (n,2), arch_y (n,2); q_proj (2,); thresholds: (m,2) array of (column index, line)."""
    scale = np.maximum(arch_proj.std(axis=0), 0.12 * arch_y.std(axis=0)).clip(0.15)
    dist = np.sum(((arch_proj - q_proj) / scale) ** 2, axis=1)
    width = max(0.22, np.partition(dist, min(39, len(dist) - 1))[min(39, len(dist) - 1)])
    w = np.exp(-0.5 * (dist - dist.min()) / width)
    w = 0.95 * w / w.sum() + 0.05 / len(w)
    return np.array([w @ (arch_y[:, int(c)] > t) for c, t in thresholds]), \
        np.array([w @ (arch_y[:, int(c)] == t) for c, t in thresholds])
