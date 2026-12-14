"""Research-only target-mean experiments using the existing SR-KIT ball simulator."""

import argparse
import csv
import json

import numpy as np
from scipy.optimize import brentq

from ml.kit import sr_kit
from ml.sim import validate

from .data import BULK


def phase_table(league, innings, before):
    with (BULK / "cricket/v24.15/PHASE_RATES.csv").open(encoding="utf-8-sig") as f:
        rows = [
            r
            for r in csv.DictReader(f)
            if r["competition"] == "Cricket T20/" + league
            and int(r["year"]) < before
            and int(r["innings"]) == innings
        ]
    if not rows or {int(r["over"]) for r in rows} != set(range(1, 21)):
        raise ValueError("Need exact T20 competition coverage for all overs")
    group = validate.group_of(rows[0]["competition"])
    if not group:
        raise ValueError("Unsupported phase group")
    return validate.phase_table(rows, group, innings)


def moments(table, scale, sd):
    """Marginalise over lognormal shocks and survival to each legal delivery."""
    table = np.asarray(table, float)
    if (
        table.shape != (20, 8)
        or not np.isfinite(table).all()
        or (table < 0).any()
        or (table[:, :7].sum(axis=1) <= 0).any()
        or not 0 <= sd <= 1
        or not 0 < scale <= 100
    ):
        raise ValueError("Invalid phase inputs")
    nodes, weights = np.polynomial.hermite.hermgauss(24)
    shock = np.exp(np.sqrt(2) * nodes * sd - sd * sd / 2)
    mass = np.zeros((len(nodes), 10))
    mass[:, 0] = 1
    mean = np.zeros(len(nodes))
    second = np.zeros(len(nodes))
    prior_runs = np.zeros_like(mass)
    for row in table:
        w = np.tile(row, (len(nodes), 1))
        w[:, 1:6] *= (scale * shock)[:, None]
        # Repeated extras consume no legal ball. Expected extras are p(X)/(1-p(X)).
        legal = w[:, :7].sum(axis=1)
        runs = (w @ sr_kit.OUTCOME_RUNS) / legal
        wicket = w[:, 6] / legal
        extras = w[:, 7] / legal
        legal_second = (w[:, :7] @ (sr_kit.OUTCOME_RUNS[:7] ** 2)) / legal
        # Independent geometric extras followed by one legal outcome.
        step_second = legal_second + extras + 2 * extras * runs
        for _ in range(6):
            second += mass.sum(axis=1) * step_second + 2 * prior_runs.sum(axis=1) * runs
            mean += mass.sum(axis=1) * runs
            falls = mass * wicket[:, None]
            fall_runs = (prior_runs + mass * extras[:, None]) * wicket[:, None]
            prior_runs += mass * runs[:, None] - fall_runs
            prior_runs[:, 1:] += fall_runs[:, :-1]
            mass -= falls
            mass[:, 1:] += falls[:, :-1]
    mu = float(weights @ mean / np.sqrt(np.pi))
    return mu, float(np.sqrt(max(0, weights @ second / np.sqrt(np.pi) - mu * mu)))


def expected_runs(table, scale, sd):
    return moments(table, scale, sd)[0]


def solve(table, target_innings_mean, sd):
    if not np.isfinite(target_innings_mean) or target_innings_mean <= 0:
        raise ValueError("Invalid target mean")
    return brentq(
        lambda scale: expected_runs(table, scale, sd) - target_innings_mean, 0.001, 100
    )


def match_dispersion(table, mean, target_sd):
    """An unconditional first-innings sensitivity, not a conditional variance estimate."""
    if not np.isfinite(target_sd) or target_sd <= 0:
        raise ValueError("Invalid target spread")

    def error(sd):
        return moments(table, solve(table, mean, sd), sd)[1] - target_sd

    if error(0) > 0 or error(1) < 0:
        raise ValueError("Unattainable spread with scale_sd in [0,1]")
    return brentq(error, 0, 1, xtol=1e-5)


def simulate(league, before, mean, sd, draws, seed, target=None, target_sd=None):
    if target is not None and (not isinstance(target, int) or target < 1):
        raise ValueError("Supply the positive winning target")
    table = phase_table(league, 1 if target is None else 2, before)
    if target_sd is not None:
        if target is not None or sd is not None:
            raise ValueError("Target dispersion is for uncensored first innings only")
        sd = match_dispersion(table, mean, target_sd)
    scale = solve(table, mean, sd)
    result = sr_kit.cricket_innings(
        table,
        [],
        card=False,
        n=draws,
        seed=seed,
        scale_sd=sd,
        run_scale=scale,
        target=target,
        keep_samples=True,
    )
    runs = result.pop("runs")
    result.pop("checkpoints")
    return dict(
        result,
        competition=league,
        phase_years_before=before,
        run_scale=scale,
        scale_sd=sd,
        uncensored_mean=mean,
        winning_target=target,
        decision="PASS",
        status="RESEARCH_ONLY",
        target_reached=float((runs >= target).mean()) if target else None,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("league")
    p.add_argument("target_innings_mean", type=float)
    p.add_argument("--before", type=int, default=2026)
    spread = p.add_mutually_exclusive_group(required=True)
    spread.add_argument("--scale-sd", type=float)
    spread.add_argument("--target-sd", type=float)
    p.add_argument("--target", type=int)
    p.add_argument("--draws", type=int, default=20000)
    args = p.parse_args()
    print(
        json.dumps(
            simulate(
                args.league,
                args.before,
                args.target_innings_mean,
                args.scale_sd,
                args.draws,
                771,
                args.target,
                args.target_sd,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
