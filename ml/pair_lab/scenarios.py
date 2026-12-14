"""Verified conditional research forecast and reproducible paired-path simulations."""

import csv
import hashlib

import numpy as np

from .conditional import COMPONENTS, ConditionalPool
from .fit_conditional import REPORT
from .predict import compare, release_weights, signed


def verify_release(folder, release=REPORT):
    from . import model
    from .history import LANES

    with (release / "manifest.csv").open(encoding="utf8", newline="") as stream:
        checks = list(csv.DictReader(stream))
    expected = {
        "weights.csv",
        "sports.csv",
        "components.csv",
        "screens.csv",
        "phases.csv",
        "competitions.csv",
    }
    if {row["file"] for row in checks} != expected or len(checks) != len(expected):
        raise ValueError("Incomplete conditional report")
    for row in checks:
        raw = (release / row["file"]).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError(f"Changed report file {row['file']}")
    from ml.model_snapshot import SPORT

    verified = []
    for sport in LANES:
        if sport == "afl" and folder == SPORT:
            continue
        weights = release_weights(sport, model(sport, folder), release, COMPONENTS)
        if (
            not np.isfinite(weights).all()
            or (weights < 0).any()
            or abs(weights.sum() - 1) > 1e-8
        ):
            raise ValueError(f"Invalid weights for {sport}")
        verified.append(sport)
    return {"reports": len(checks), "model_bindings": verified}


def adjustment(group, phase, release=REPORT):
    if not phase:
        return 0.0
    with (release / "manifest.csv").open(encoding="utf8", newline="") as stream:
        expected = {r["file"]: r["sha256"] for r in csv.DictReader(stream)}
    raw = (release / "phases.csv").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != expected.get("phases.csv"):
        raise ValueError("Changed phase data")
    rows = [
        r
        for r in csv.DictReader(raw.decode().splitlines())
        if r["group"] == group and r["phase"] == phase
    ]
    if len(rows) != 1:
        raise ValueError("No fitted phase for this competition")
    return float(rows[0]["total_shift"])


def weights_for(sport, blob):
    return release_weights(sport, blob, REPORT, COMPONENTS)


def simulate(pool, weights, pair, draws, seed):
    if not 1 <= draws <= 1_000_000 or seed < 0:
        raise ValueError("Use 1 to 1,000,000 simulations and a nonnegative seed")
    rng = np.random.default_rng(seed)
    indices = rng.choice(len(weights), size=draws, p=weights)
    outcome = pool.values[indices]
    result = {
        "draws": draws,
        "seed": seed,
        "means": outcome.mean(axis=0).tolist(),
        "p05_p50_p95": np.quantile(
            outcome, [0.05, 0.5, 0.95], axis=0, method="inverted_cdf"
        ).tolist(),
    }
    if pair:
        effects = np.array([signed(pool.sport, row, pool)[1] for row in pair])
        joint = (effects > 0).all(axis=0)
        probability = float(weights @ joint)
        result.update(
            both_win=float(joint[indices].mean()),
            any_push=float((effects[:, indices] == 0).any(axis=0).mean()),
            monte_carlo_se=float(np.sqrt(probability * (1 - probability) / draws)),
        )
    return result


def scenario(
    sport, blob, group, archive, query, contracts, phase=None, draws=0, seed=771
):
    if sport == "cricket" and blob["report"]["chosen"] != "form":
        raise ValueError("Conditional weights require the T20 form estimator")
    shift = adjustment(group, phase)
    q = np.asarray(query, float).copy()
    q[1] += shift
    pool = ConditionalPool(sport, archive)
    alpha = weights_for(sport, blob)
    result = compare(pool, q, alpha, contracts)
    # The original comparator in compare() uses the same query. Label that
    # comparator explicitly when the scenario changes the projection.
    result.update(
        method="conditional_2026_12_13",
        phase=phase or "pooled",
        total_projection_shift=shift,
        comparator="released kernel at the same projection",
        targets=["runs_6", "runs_20"] if sport == "cricket" else blob["targets"],
        mixture=dict(zip(COMPONENTS, alpha.tolist(), strict=True)),
    )
    if draws:
        result["simulation"] = simulate(
            pool, pool.predict(q, alpha), result["leading_pair"], draws, seed
        )
    return result
