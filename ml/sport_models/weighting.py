"""Fit how locally to sample paired scores using a prior validation year."""

import csv
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from threadpoolctl import threadpool_limits

from . import data, engine
from .coverage import REPORT, history

# First setting exactly reproduces the released kernel. Larger powers narrow it.
POWERS = (1.0, 0.5, 2.0, 4.0)
BASE = (1.0, 0.95)


def settings(s, cutoff, out=REPORT):
    if str(cutoff) != str(data.CUTOFF):
        raise ValueError("Sampling fit requires the 12 December 2026 model")
    with (out / "settings.csv").open(encoding="utf8", newline="") as stream:
        rows = [r for r in csv.DictReader(stream) if r["sport"] == s]
    if len(rows) != 1 or int(rows[0]["validation_games"]) <= 0:
        raise ValueError(f"No validated settings for {s}")
    return float(rows[0]["power"]), float(rows[0]["share"])


def prepare(s, archive):
    """Mirror tennis before estimating distances. Keep entire observed paths together."""
    if s == "tennis":
        other = archive.copy()
        other[:, [0, 2]] *= -1
        other[:, 4] = 1 - other[:, 4]
        archive = np.vstack([archive, other])
    if s == "cricket":
        scale = np.maximum(archive[:, :4].std(axis=0), [2, 0.15, 3, 3]) / np.sqrt([1, 0.4, 0.65, 0.4])
        return archive[:, :4], archive[:, 4:], scale, 0.38
    scale = np.maximum(archive[:, :2].std(axis=0), 0.12 * archive[:, 2:4].std(axis=0)).clip(0.15)
    return archive[:, :2], archive[:, 2:], scale, 0.22


def distance(points, queries, scale, minimum):
    dist = cdist(queries / scale, points / scale, metric="sqeuclidean")
    width = np.maximum(minimum, np.partition(dist, 39, axis=1)[:, 39])
    return (dist - dist.min(axis=1, keepdims=True)) / width[:, None]


def kernel(dist, power):
    weights = np.exp(-0.5 * power * dist)
    return weights / weights.sum(axis=1, keepdims=True)


def distribution(s, archive, query, params):
    power, share = params
    if len(archive) < engine.MIN_ARCHIVE or power not in POWERS or not 0 <= share <= 1:
        raise ValueError("Invalid history or sampling parameters")
    points, labels, scale, minimum = prepare(s, archive)
    dist = distance(points, np.asarray(query)[None, :], scale, minimum)
    return labels, share * kernel(dist, power)[0] + (1 - share) / len(labels)


def endpoints(s, labels):
    if s == "cricket":
        return np.column_stack([labels[:, 0], labels[:, [0, 2, 3]].sum(axis=1)])
    return labels[:, :2]


def t20_pair(archive, query, six, twenty, params):
    if not all(np.isfinite(v) and v >= 0 and 2 * v == round(2 * v) for v in (six, twenty)):
        raise ValueError("Expected nonnegative whole or half-run thresholds")
    paths, w = distribution("cricket", archive, query, params)
    runs = endpoints("cricket", paths)
    early, full = (runs - [six, twenty]).T
    sides = {"over": 1, "under": -1}
    joint = {
        f"{a}/{b}": float(w[(early * sa > 0) & (full * sb > 0)].sum())
        for a, sa in sides.items()
        for b, sb in sides.items()
    }
    return {
        "mean_runs": (w @ runs).tolist(),
        "both_win_6_then_20": joint,
        "best_pair": max(joint, key=joint.get),
        "any_push": float(w[(early == 0) | (full == 0)].sum()),
        "effective_sample": float(1 / (w @ w)),
    }


@dataclass
class Loss:
    # Mean squared error of flat + share * (local - flat) is quadratic in share.
    n: int
    flat: float
    linear: dict
    quadratic: dict

    def score(self, params):
        power, share = params
        return (self.flat + share * self.linear[power] + share**2 * self.quadratic[power]) / self.n


def evaluate(s, archive, held, powers, *, comparison=None):
    points, labels, scale, minimum = prepare(s, archive)
    dim = len(scale)
    old = endpoints(s, labels)
    cuts = np.quantile(old, [0.25, 0.5, 0.75], axis=0)
    grid = np.array([(a, b) for a in cuts[:, 0] for b in cuts[:, 1]])

    def indicators(scores):
        return (scores[:, None, :] <= grid).all(axis=2).astype(float)

    events = indicators(old)
    flat = events.mean(axis=0)
    errors = flat - indicators(endpoints(s, held[:, dim:]))
    delta = np.zeros(len(held))
    loss = Loss(
        len(held),
        (errors**2).sum() / 9,
        dict.fromkeys(powers, 0.0),
        dict.fromkeys(powers, 0.0),
    )
    for start in range(0, len(held), 128):
        batch = slice(start, start + 128)
        dist = distance(points, held[batch, :dim], scale, minimum)
        for power in powers:
            diff = kernel(dist, power) @ events - flat
            loss.linear[power] += 2 * (errors[batch] * diff).sum() / 9
            loss.quadratic[power] += (diff**2).sum() / 9
            if comparison is not None:
                for sign, (p, share) in ((-1, BASE), (1, comparison)):
                    if p == power:
                        delta[batch] += sign * ((errors[batch] + share * diff) ** 2).mean(axis=1)
    if comparison is None:
        return loss
    np.testing.assert_allclose(delta.mean(), loss.score(comparison) - loss.score(BASE), atol=1e-12)
    return loss, delta


def week_interval(days, delta):
    """Paired percentile bootstrap by Monday-start week. Descriptive only."""
    _, week = np.unique((np.asarray(days) - 1) // 7, return_inverse=True)
    sums, sizes = np.bincount(week, weights=delta), np.bincount(week)
    draws = np.random.default_rng(12122026).integers(len(sums), size=(5000, len(sums)))
    means = sums[draws].sum(axis=1) / sizes[draws].sum(axis=1)
    low, high = np.quantile(means, [0.025, 0.975])
    return {"weeks": len(sums), "delta": float(np.mean(delta)), "low": low, "high": high}


def select(losses):
    if not losses:
        return BASE
    candidates = [BASE]
    for p in POWERS:
        slope = sum(l.linear[p] for l in losses)
        curvature = sum(l.quadratic[p] for l in losses)
        if curvature > 0:
            # Retain at least 5% uniform mass, even for very sharp forecasts.
            candidates.append((p, float(np.clip(-slope / (2 * curvature), 0, 0.95))))
    return min(candidates, key=lambda v: sum(l.n * l.score(v) for l in losses))


def projections(s, d, x, ok, y):
    pred = np.full_like(y, np.nan, dtype=float)
    for year in range(2023, 2027):
        train = ok & d.known.le(date(year, 1, 1).toordinal()).to_numpy()
        test = ok & d.date.str.startswith(str(year)).to_numpy()
        if train.sum() >= 100 and test.any():
            pred[test] = engine.predict(engine.fit(s, x[train], y[train]), x[test])
    return np.column_stack([pred, y]) if s == "cricket" else np.column_stack([pred, y, d.y])


def split(d, paths, year):
    boundary = date(year, 1, 1).toordinal()
    eligible = np.isfinite(paths).all(axis=1)
    prior = eligible & d.known.le(boundary).to_numpy()
    test = eligible & d.date.str.startswith(str(year)).to_numpy()
    for group, ix in d.groupby("group").indices.items():
        old, held = ix[prior[ix]], ix[test[ix]]
        if len(old) >= engine.MIN_ARCHIVE and len(held):
            yield group, paths[old], paths[held], d.day.to_numpy()[held]


def fit_sport(s):
    d, x, ok, y, _ = history(s)
    paths = projections(s, d, x, ok, y)
    rows = []
    params = BASE
    days, deltas = [], []
    for year in (2025, 2026):
        powers = POWERS if year == 2025 else sorted({1.0, params[0]})
        scores = {}
        for g, a, t, dates in split(d, paths, year):
            if year == 2025:
                scores[g] = evaluate(s, a, t, powers)
            else:
                scores[g], delta = evaluate(s, a, t, powers, comparison=params)
                days.extend(dates)
                deltas.extend(delta)
        if year == 2025:
            params = select(list(scores.values()))
        for g, loss in scores.items():
            rows.append(
                {
                    "sport": s,
                    "group": g,
                    "year": year,
                    "games": loss.n,
                    "flat": loss.flat / loss.n,
                    "released": loss.score(BASE),
                    "fitted": loss.score(params),
                }
            )
    return params, rows, week_interval(days, deltas)


def train(out=REPORT):
    out.mkdir(parents=True, exist_ok=True)
    settings, tests, intervals = [], [], []
    with threadpool_limits(1):
        for s in data.SPORTS:
            if s == "corners":
                continue  # no recent sample
            params, rows, interval = fit_sport(s)
            intervals.append({"sport": s, **interval})
            settings.append(
                {
                    "sport": s,
                    "power": params[0],
                    "share": params[1],
                    "validation_games": sum(r["games"] for r in rows if r["year"] == 2025),
                }
            )
            tests.extend(rows)
            print(settings[-1], flush=True)
    pd.DataFrame(settings).to_csv(out / "settings.csv", index=False)
    pd.DataFrame(intervals).to_csv(out / "uncertainty.csv", index=False)
    frame = pd.DataFrame(tests)
    frame.to_csv(out / "competitions.csv", index=False)
    results = []
    for (s, year), g in frame.groupby(["sport", "year"]):
        means = {key: np.average(g[key], weights=g.games) for key in ["flat", "released", "fitted"]}
        results.append(dict(sport=s, year=year, groups=len(g), games=g.games.sum(), **means))
    pd.DataFrame(results).to_csv(out / "sports.csv", index=False)


if __name__ == "__main__":
    train()
