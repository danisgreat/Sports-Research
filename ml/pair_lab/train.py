"""Frozen annual replay. The historical grid is a modelling benchmark, not offered lines."""


import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from ml.sport_models import engine
from ml.sport_models.data import games

from . import RELEASE, fingerprint, model
from .history import LANES, history, prior_and_test
from .mixture import NAMES, Pool, learn, scores


def cells(values, cuts):
    """Four mutually exclusive quadrant indicators at each half-point line pair."""
    high = values[:, None, :] > cuts
    return np.eye(4)[2 * high[:, :, 0].astype(int) + high[:, :, 1]]


def grid(pool, held, component_names=NAMES):
    # Score thresholds and all candidate weights use the reference years alone.
    points = np.floor(np.quantile(pool.values, [0.25, 0.5, 0.75], axis=0)) + 0.5
    cuts = np.array([(x, y) for x in points[:, 0] for y in points[:, 1]])
    target = cells(scores(pool.sport, held[:, pool.k :]), cuts)
    design = cells(pool.values, cuts).reshape(len(pool.paths), -1)
    pred = np.empty((*target.shape, len(component_names)))
    batch = max(8, min(128, 500_000 // len(pool.paths)))
    for start in range(0, len(held), batch):
        sl = slice(start, start + batch)
        parts = pool.components(held[sl, : pool.k])
        for j, part in enumerate(parts):
            pred[sl, :, :, j] = (part @ design).reshape(-1, len(cuts), 4)
    return pred, target


def yearly(s, d, year):
    data = d.filter(regex=r"^v\d+$").to_numpy(float)
    old, held = prior_and_test(d, year)
    for group, ix in d.groupby("group").indices.items():
        ref, test = ix[old[ix]], ix[held[ix]]
        if len(ref) < 80 or not len(test):
            continue
        pool = Pool(s, data[ref])
        pred, truth = grid(pool, data[test])
        yield group, d.day.to_numpy()[test], pred, truth


def grade(prob, truth):
    winner = prob.argmax(axis=2)
    hit = np.take_along_axis(truth, winner[..., None], axis=2).squeeze(2)
    return ((prob - truth) ** 2).sum(axis=2).mean(axis=1), hit, prob.max(axis=2)


def interval(values, days):
    # Calendar-week block bootstrap. All nine lines for a game stay in its block.
    week = (days - 1) // 7
    _, ix = np.unique(week, return_inverse=True)
    counts = np.bincount(ix)
    sums = np.bincount(ix, weights=values)
    if len(counts) < 8:
        return [np.nan, np.nan]
    draws = np.random.default_rng(771).integers(len(counts), size=(2500, len(counts)))
    return np.quantile(sums[draws].sum(axis=1) / counts[draws].sum(axis=1), [0.025, 0.975])


def report(s, group, days, pred, truth, weights):
    loss, hit, confidence = grade(pred @ weights, truth)
    baseline, old_hit, _ = grade(pred[..., 0], truth)
    flat, _, _ = grade(pred[..., 1], truth)
    low, high = interval(loss - baseline, days)
    row = dict(sport=s, group=group, games=len(days), brier=loss.mean(), original=baseline.mean(),
               flat=flat.mean(), delta=(loss-baseline).mean(), low=low, high=high,
               both_rate=hit.mean(), original_both_rate=old_hit.mean(), mean_best_p=confidence.mean())
    return row, hit, confidence


def selective(s, hits, p):
    for threshold in (0.0, 0.5, 0.7, 0.8, 0.9):
        mask = p >= threshold
        count = int(mask.sum())
        yield dict(sport=s, min_probability=threshold, game_lines=p.size, selected=count,
                   distinct_games=int(mask.any(axis=1).sum()), coverage=mask.mean(),
                   both=int(hits[mask].sum()), rate=hits[mask].mean() if count else None,
                   expected=p[mask].mean() if count else None)


def train(out=RELEASE, folder=engine.DEFAULT):
    from ml.sport_models.forecast import verify

    verify(folder)
    fitted, metrics, groups, screens = [], [], [], []
    with threadpool_limits(1):
        for s in LANES:
            d = history(s)
            validation = [f for yr in [2024, 2025] for f in yearly(s, d, yr)]
            x, y = (np.concatenate([f[j] for f in validation]) for j in (2, 3))
            alpha = learn(x, y)
            blob = model(s, folder)
            fitted.append(dict(sport=s, validation_games=len(x), through="2025-12-31",
                               **dict(zip(NAMES, alpha)), model_sha256=fingerprint(blob)))
            test = list(yearly(s, d, 2026))
            for name, days, p, truth in test:
                groups.append(report(s, name, days, p, truth, alpha)[0])
            data = [np.concatenate([f[j] for f in test]) for j in (1, 2, 3)]
            row, hits, confidence = report(s, "all", *data, alpha)
            metrics.append(row)
            screens.extend(selective(s, hits, confidence))
            print(s, len(x), row["games"], alpha.round(3), round(row["delta"], 6), flush=True)
    verify(folder)
    out.mkdir(exist_ok=False, parents=True)
    tables = {"weights": fitted, "sports": metrics, "competitions": groups, "screens": screens}
    hashes = []
    for name, rows in tables.items():
        path = out / (name + ".csv")
        pd.DataFrame(rows).to_csv(path, index=False, lineterminator="\n")
        hashes.append({"file": path.name, "sha256": games.digest(path)})
    pd.DataFrame(hashes).to_csv(out / "manifest.csv", index=False, lineterminator="\n")


if __name__ == "__main__":
    train()
