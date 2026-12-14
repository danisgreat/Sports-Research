"""Test probability forecasts from nonlinear score estimates and online error filters."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit
from threadpoolctl import threadpool_limits

from ml.sport_models import engine, forecast

from . import model
from .conditional import COMPONENTS, ConditionalPool
from .history import LANES, history, prior_and_test
from .projections import FOLDER, METHODS, checked, from_files
from .scenarios import weights_for
from .train import grade, grid, interval


def dynamic(s, rows, base, y):
    """Delayed diagonal Gaussian filter and two-state high/low scoring filter."""
    import heapq

    n, k = base.shape
    margin = s not in ("soccer", "cricket")
    sign = np.ones(k)
    if margin:
        sign[0] = -1
    output = np.zeros((n, 2, k))
    states = {}
    regimes = {}
    moments = {}
    queue = []

    def read(key, day):
        m, v, last = states.get(key, (np.zeros(k), 0.06, day))
        decay = 0.5 ** ((day - last) / 150)
        return m * decay, 0.06 + (v - 0.06) * decay**2

    for i, g in enumerate(rows.itertuples()):
        while queue and queue[0][0] <= g.day:
            known, j, group, l, r = heapq.heappop(queue)
            a, u = read(l, known)
            b, v = read(r, known)
            error = y[j] - base[j]
            innovation = error - a - b * sign
            states[l] = (
                a + u / (1 + u + v) * innovation,
                u * (1 - u / (1 + u + v)),
                known,
            )
            states[r] = (
                b + v / (1 + u + v) * innovation * sign,
                v * (1 - v / (1 + u + v)),
                known,
            )
            count, ss = moments.get(group, (0, np.zeros(k)))
            sd = np.sqrt(np.maximum(ss / max(count, 1), 0.25))
            old = regimes.get(group, np.full(k, 0.5))
            # Unit-variance Gaussian emissions centred at +/- 0.25 residual SD.
            if count >= 40:
                post = expit(np.log(old / (1 - old)) + 0.5 * error / sd)
                regimes[group] = 0.1 + 0.8 * post
            moments[group] = (count + 1, ss + error**2)
        l = (g.group, g.a, "bat" if s == "cricket" else "")
        r = (g.group, g.b, "bowl" if s == "cricket" else "")
        output[i, 0] = read(l, g.day)[0] + sign * read(r, g.day)[0]
        count, ss = moments.get(g.group, (0, np.zeros(k)))
        if count >= 40:
            output[i, 1] = (regimes.get(g.group, 0.5) - 0.5) * 0.5 * np.sqrt(ss / count)
            if margin:
                output[i, 1, 0] = 0
        heapq.heappush(queue, (g.known, i, g.group, l, r))
    return output


def load_fit(s, folder=FOLDER):
    path = folder / s
    checked(path)
    rows = pd.read_csv(path / "games.csv", dtype={"game_id": str})
    weights = json.loads((path / "weights.json").read_text())
    with np.load(path / "folds.npz") as f:
        pred, y, valid, test = [f[key] for key in ("pred", "y", "valid", "test")]
    return rows, pred, y, valid, test, weights


def evaluate(s, folder=FOLDER):
    d, p, y, v, t, w = load_fit(s, folder)
    k = y.shape[1]
    a = history(s)
    if not a[["game_id", "day", "known", "group", "a", "b"]].equals(
        d[["game_id", "day", "known", "group", "a", "b"]]
    ):
        raise ValueError(f"Histories differ for {s}")
    values = a.filter(regex=r"^v\d+$").to_numpy(float)
    np.testing.assert_allclose(values[:, :k], p[:, :, 0], atol=1e-7)
    np.testing.assert_allclose(values[:, k : 2 * k], y, atol=1e-7)
    base = p[:, :, 0]
    corrections = dynamic(s, d, base, y)
    q = np.einsum("ijk,ik->ij", p, np.array([w.get(g, w["_pooled"]) for g in d.group]))
    methods = {name: p[:, :, j] for j, name in enumerate(METHODS)}
    methods.update(
        adaptive=q, kalman=base + corrections[:, 0], regime=base + corrections[:, 1]
    )
    records = []
    for name, estimate in methods.items():
        for j in range(k):
            delta = estimate[t, j] - y[t, j]
            records.append(
                {
                    "sport": s,
                    "target": j,
                    "method": name,
                    "validation": v.sum(),
                    "games": t.sum(),
                    "rmse": np.sqrt(np.mean(delta**2)),
                    "mae": np.abs(delta).mean(),
                    "bias": delta.mean(),
                    "weight": w["_pooled"][METHODS.index(name)]
                    if name in METHODS
                    else None,
                }
            )
    pre, _ = prior_and_test(a, 2026)
    alpha = weights_for(s, model(s, engine.DEFAULT))
    results = []
    for group, ix in a.groupby("group").indices.items():
        old, held = ix[pre[ix]], ix[t[ix]]
        if len(old) < 80 or not len(held):
            continue
        pool = ConditionalPool(s, values[old])
        # Hold the reference distribution constant when changing a query.
        modified = values[held].copy()
        modified[:, :k] = q[held]
        probs, truth = grid(pool, np.vstack([values[held], modified]), COMPONENTS)
        err, hits, _ = grade(probs @ alpha, truth)
        first, new = np.split(err, 2)
        days = d.day.to_numpy()[held]
        results.append(
            pd.DataFrame(
                {
                    "sport": s,
                    "group": group,
                    "day": days,
                    "game_id": d.game_id.to_numpy()[held],
                    "conditional": first,
                    "adaptive": new,
                    "both": hits[len(held) :].mean(axis=1),
                    "baseline_both": hits[: len(held)].mean(axis=1),
                }
            )
        )
    return pd.DataFrame(records), pd.concat(results, ignore_index=True)


def summary(g):
    diff = g.adaptive - g.conditional
    lo, hi = interval(diff.to_numpy(), g.day.to_numpy())
    return {
        "games": len(g),
        "conditional": g.conditional.mean(),
        "adaptive": g.adaptive.mean(),
        "delta": diff.mean(),
        "low": lo,
        "high": hi,
        "both": g.both.mean(),
        "old_both": g.baseline_both.mean(),
    }


def predict(s, group, a, b, day, neutral=False, folder=FOLDER, release=engine.DEFAULT):
    path = folder / s
    checked(path)
    blob = model(s, release)
    alpha = weights_for(s, blob)
    x, meta = forecast.features(
        blob, s, group, a, b, day, neutral or s in ("cricket", "tennis")
    )
    parts = from_files(s, x[None, :], path)[0]
    ref = blob["models"]["form"] if s == "cricket" else blob["model"]
    np.testing.assert_allclose(parts[:, 0], engine.predict(ref, x), atol=1e-6)
    w = json.loads((path / "weights.json").read_text())
    mix = w.get(group, w["_pooled"])
    archive = blob["archives"]["form"] if s == "cricket" else blob["archive"]
    pool = ConditionalPool(s, archive[group])
    return (
        meta,
        pool,
        parts @ mix,
        alpha,
        dict(zip(METHODS, parts.T.tolist(), strict=True)),
    )


def run(out, folder=FOLDER):
    out.mkdir(parents=True, exist_ok=True)
    records = []
    groups = []
    sports = []
    with threadpool_limits(1):
        for s in LANES:
            scores, data = evaluate(s, folder)
            records.append(scores)
            sports.append(dict(sport=s, **summary(data)))
            for name, g in data.groupby("group"):
                groups.append(dict(sport=s, group=name, **summary(g)))
            print(s, sports[-1], flush=True)
    for name, rows in [
        ("projection_errors", pd.concat(records)),
        ("adaptive_sports", pd.DataFrame(sports)),
        ("adaptive_groups", pd.DataFrame(groups)),
    ]:
        rows.to_csv(out / (name + ".csv"), mode="x", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--folder", type=Path, default=FOLDER)
    args = parser.parse_args()
    run(args.out, args.folder)
