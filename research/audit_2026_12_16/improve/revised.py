"""Competition-calibrated forecasts with regularised joint score distributions."""

import json
from functools import lru_cache, partial

import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp

from . import replay
from .competition import RELEASE, corrected


@lru_cache(None)
def adjustments(lane):
    return json.loads((RELEASE / f"{lane}.json").read_bytes())["fits"]


def competition_mean(lane, group, cutoff, prediction):
    return corrected(prediction, group, adjustments(lane)[str(cutoff)])


def reweight(weights, observations, target):
    """Minimise log partition with shrinkage to the historical distribution."""
    weights = weights / weights.sum()
    center = weights @ observations
    scale = np.sqrt(weights @ (observations - center) ** 2).clip(0.25)
    z = (observations - center) / scale
    desired = ((target - center) / scale).clip(-3, 3)
    log_prior = np.log(weights, where=weights > 0, out=np.full(len(weights), -np.inf))
    penalty = 0.12

    def objective(beta):
        log_mass = log_prior + z @ beta
        partition = logsumexp(log_mass)
        grad = np.exp(log_mass - partition) @ z - desired + penalty * beta
        return partition - desired @ beta + penalty / 2 * (beta @ beta), grad

    result = minimize(
        objective,
        np.zeros(z.shape[1]),
        jac=True,
        method="L-BFGS-B",
        bounds=[(-2, 2)] * z.shape[1],
    )
    if not result.success:
        return weights
    log_mass = log_prior + z @ result.x
    tilted = np.exp(log_mass - logsumexp(log_mass))
    # Keep a floor on the effective sample size relative to the time-weighted prior.
    floor = 0.20 / (weights @ weights)
    if 1 / (tilted @ tilted) >= floor:
        return tilted
    lower, upper = 0.0, 1.0
    for _ in range(24):
        mix = (lower + upper) / 2
        mass = (1 - mix) * weights + mix * tilted
        if 1 / (mass @ mass) >= floor:
            lower = mix
        else:
            upper = mix
    return (1 - lower) * weights + lower * tilted


@lru_cache(1)
def calibration():
    return json.loads((RELEASE / "joint.json").read_bytes())


def forecast(*args, model="competition"):
    estimator = partial(replay.estimate, competition_adjustment=competition_mean)
    paths = partial(replay.paths, estimate=estimator, reweight=reweight)
    sides, pairs = replay.forecast(*args, paths=paths)
    if model == "competition":
        return sides, pairs
    if model != "blend":
        raise ValueError("Unknown forecast model")
    baseline_sides, baseline_pairs = replay.forecast(*args)
    weight = calibration()["blend"]["2026-12"]["weight"]

    def combine(old, new, keys, metrics):
        by_key = {tuple(r[k] for k in keys): r for r in old}
        result = []
        for row in new:
            other = by_key.get(tuple(row[k] for k in keys))
            if other is None:
                result.append(row)
            else:
                result.append(
                    dict(
                        row,
                        **{m: other[m] + weight * (row[m] - other[m]) for m in metrics},
                    )
                )
        return result

    return (
        combine(baseline_sides, sides, ("label", "side"), ("p", "push")),
        combine(
            baseline_pairs,
            pairs,
            ("label1", "side1", "label2", "side2"),
            ("p1", "p2", "both_p"),
        ),
    )


def choose(pairs, model="competition"):
    """Use the frozen calibration from the late historical holdout."""
    import pandas as pd

    from . import joint

    if not pairs:
        raise ValueError("No separate eligible axes")
    spec = calibration()[model]["2026-12"]
    prob = np.asarray(joint.apply(pd.DataFrame(pairs), spec["coef"]))
    ix = int(prob.argmax())
    pair = pairs[ix]
    p = joint.shrink(prob[ix], pair["p1"], pair["p2"], spec["shift"])
    return dict(pair, both_p=float(p))
