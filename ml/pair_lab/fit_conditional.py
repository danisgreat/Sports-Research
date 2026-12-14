"""Fit a separate mixture per sport using rolling-origin score projections."""

import argparse
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from ml.sport_models import engine, forecast
from ml.sport_models.data import ROOT, games

from . import fingerprint, model
from .conditional import COMPONENTS, ConditionalPool
from .history import CACHE, LANES, history, prior_and_test
from .mixture import learn
from .phase import phase_fit
from .predict import release_weights
from .train import grade, grid, interval, selective

REPORT = ROOT / "research/sport_models/conditional_2026_12_13"


def folds(sport, data, year):
    values = data.filter(regex=r"^v\d+$").to_numpy(float)
    prior, held = prior_and_test(data, year)
    if year < 2026:
        held &= data.known.to_numpy() <= date(2026, 1, 1).toordinal()
    for group, indices in data.groupby("group").indices.items():
        before, test = indices[prior[indices]], indices[held[indices]]
        if len(before) < engine.MIN_ARCHIVE or not len(test):
            continue
        pool = ConditionalPool(sport, values[before])
        probs, truth = grid(pool, values[test], COMPONENTS)
        yield group, data.day.to_numpy()[test], probs, truth


def evaluate(sport, name, days, probs, truth, weights, former):
    combined = probs @ weights
    loss, hits, confidence = grade(combined, truth)
    base, base_hits, _ = grade(probs[..., 0], truth)
    previous, _, _ = grade(probs[..., : len(former)] @ former, truth)
    lower, upper = interval(loss - base, days)
    low_mix, high_mix = interval(loss - previous, days)
    record = {
        "sport": sport,
        "group": name,
        "games": len(days),
        "released": base.mean(),
        "prior_mixture": previous.mean(),
        "conditional": loss.mean(),
        "change": (loss - base).mean(),
        "low": lower,
        "high": upper,
        "vs_mixture": (loss - previous).mean(),
        "mixture_low": low_mix,
        "mixture_high": high_mix,
        "both_rate": hits.mean(),
        "released_both_rate": base_hits.mean(),
        "confidence": confidence.mean(),
        "log_loss": -(truth * np.log(combined.clip(1e-12))).sum(axis=2).mean(),
        "released_log_loss": -(truth * np.log(probs[..., 0].clip(1e-12)))
        .sum(axis=2)
        .mean(),
    }
    return record, hits, confidence


def train(out=REPORT, folder=engine.DEFAULT):
    if out.exists():
        raise FileExistsError(f"Choose a new output folder for the fit: {out}")
    forecast.verify(folder)
    weights, groups, sports, screens, diagnostics = [], [], [], [], []
    with threadpool_limits(1):
        for sport in LANES:
            data = history(sport)
            blob = model(sport, folder)
            former = release_weights(sport, blob)
            validation = [
                fold for year in (2024, 2025) for fold in folds(sport, data, year)
            ]
            probs, truth = (
                np.concatenate([row[j] for row in validation]) for j in (2, 3)
            )
            fitted = learn(probs, truth)
            weights.append(
                {
                    "sport": sport,
                    "validation_games": len(truth),
                    "through": "2025-12-31",
                    **dict(zip(COMPONENTS, fitted, strict=True)),
                    "model_sha256": fingerprint(blob),
                    "history_sha256": games.digest(CACHE / (sport + ".csv.gz")),
                }
            )
            test = list(folds(sport, data, 2026))
            for name, days, predictions, labels in test:
                groups.append(
                    evaluate(sport, name, days, predictions, labels, fitted, former)[0]
                )
            days, predictions, labels = (
                np.concatenate([row[j] for row in test]) for j in (1, 2, 3)
            )
            result, hits, confidence = evaluate(
                sport, "all", days, predictions, labels, fitted, former
            )
            sports.append(result)
            screens.extend(selective(sport, hits, confidence))
            for i, component in enumerate(COMPONENTS):
                diagnostics.append(
                    {
                        "sport": sport,
                        "component": component,
                        "weight": fitted[i],
                        "validation_brier": grade(probs[..., i], truth)[0].mean(),
                        "test_brier": grade(predictions[..., i], labels)[0].mean(),
                    }
                )
            print(
                sport,
                len(days),
                fitted.round(3),
                round(result["change"], 6),
                flush=True,
            )
    forecast.verify(folder)
    tables = {
        "weights": weights,
        "sports": sports,
        "competitions": groups,
        "screens": screens,
        "components": diagnostics,
        "phases": phase_fit(),
    }
    out.mkdir(parents=True, exist_ok=False)
    checks = []
    for name, rows in tables.items():
        path = out / (name + ".csv")
        pd.DataFrame(rows).to_csv(path, index=False, lineterminator="\n")
        checks.append({"file": path.name, "sha256": games.digest(path)})
    pd.DataFrame(checks).to_csv(out / "manifest.csv", index=False, lineterminator="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    train(parser.parse_args().out)
