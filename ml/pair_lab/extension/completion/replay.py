"""Retrospective 2021 checks with distinct period, phase and endpoint cohorts."""

import json

import numpy as np
import pandas as pd

from ..recovery.simulation import crps, evaluate, team_effects, weights
from . import save

COHORT = ["sport", "rank", "league", "feed", "phase", "score_basis"]


def eligible(d):
    q = d[
        ~d.sport.isin(["Tennis", "Cricket"])
        & ~((d.feed == "union_games") & (d["rank"] == 9))
        & ~d.phase.isin(["all_star", "exhibition", "promotion"])
    ].copy()
    return q


def period_test(q):
    q = q[q.periods != ""]
    train = q[q.year < 2021]
    test = q[q.year == 2021]
    if len(train) < 80 or len(test) < 10:
        return
    scores = train[["score_a", "score_b"]].to_numpy(dtype=int)
    first = np.array([json.loads(p)[0] for p in train.periods])
    totals = first.sum(axis=1)
    history = team_effects(train)
    for g in test.itertuples():
        expected = (
            scores.mean(axis=0)
            + history.get(g.a, np.zeros(2))
            + history.get(g.b, np.zeros(2))[::-1]
        )
        p = weights(scores, expected)
        observed = sum(json.loads(g.periods)[0])
        yield {
            "sample": g.Index,
            "n_paths": len(p),
            "first_period_mean": p @ totals,
            "first_period_observed": observed,
            "first_period_crps": crps(totals, p, observed),
            "first_period_baseline": crps(totals, np.ones(len(p)) / len(p), observed),
        }


def replay(d):
    rng = np.random.default_rng(20261214)
    rows = []
    for keys, q in eligible(d).groupby(COHORT, sort=True):
        scores = pd.DataFrame(evaluate(q, rng))
        if scores.empty:
            continue
        scores["phase"] = keys[-2]
        scores["score_basis"] = keys[-1]
        checks = pd.DataFrame(period_test(q))
        if len(checks):
            scores = scores.merge(checks, on="sample", how="left", validate="1:1")
        rows.append(scores)
    result = pd.concat(rows, ignore_index=True)
    if not (result.through < result.date).all() or result["sample"].duplicated().any():
        raise ValueError("holdout")
    if not (result.p_a_win + result.p_tie <= 1 + 1e-10).all():
        raise ValueError("invalid mass")
    save("paths", result, True)
    table = (
        result.groupby(COHORT)
        .agg(
            training=("train", "first"),
            fixtures=("date", "size"),
            total_crps=("crps", "mean"),
            prior_total_crps=("baseline", "mean"),
            win_brier=("brier", "mean"),
            prior_win_brier=("prior_brier", "mean"),
            period_tests=("first_period_observed", "count"),
            period_crps=("first_period_crps", "mean"),
            prior_period_crps=("first_period_baseline", "mean"),
        )
        .reset_index()
    )
    save("simulations", table)
    print(
        "holdout",
        len(result),
        "series",
        len(table),
        "better totals",
        sum(table.total_crps < table.prior_total_crps),
        "better win",
        sum(table.win_brier < table.prior_win_brier),
        "periods",
        table.period_tests.sum(),
        sum(table.period_crps < table.prior_period_crps),
        sum(table.period_tests > 0),
    )
