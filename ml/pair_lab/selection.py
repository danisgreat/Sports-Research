"""Train on earlier supplied lines with equal weight per game and a prior on the release."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

MODELS = ["release", "conditional", "adaptive"]


def fit(rows):
    if (
        rows.empty
        or not rows.graded.all()
        or rows.duplicated(["card_key", "pair"]).any()
    ):
        raise ValueError("Use distinct, graded pairs")
    weight = 1 / rows.groupby("card_key").pair.transform("size").to_numpy()
    x = rows[MODELS].to_numpy(float)
    y = rows.outcome.eq("WIN/WIN").to_numpy(float)
    if not np.isfinite(x).all() or x.min() < 0 or x.max() > 1:
        raise ValueError("Invalid joint probability")
    # Four effective games of regularisation. No fitting on the selected event.
    prior = np.array([1.0, 0, 0])

    def loss(w):
        return weight @ ((x @ w - y) ** 2) + 4 * np.sum((w - prior) ** 2)

    opt = minimize(
        loss,
        prior,
        bounds=[(0, 1)] * 3,
        method="SLSQP",
        constraints={"type": "eq", "fun": lambda w: w.sum() - 1},
        options={"ftol": 1e-12},
    )
    if not opt.success:
        raise ValueError(opt.message)
    return opt.x / opt.x.sum()


def walk(rows):
    complete = rows.groupby("card_key").graded.all()
    pool = rows[rows.card_key.isin(complete.index[complete])].copy()
    output = []
    for card, g in pool.groupby("card_key"):
        match = g.iloc[0]
        old = pool[
            (pool.known <= match.day)
            & (pool.day < match.day)
            & ~pool.event.eq(match.event)
        ]
        for scope, train in [
            ("rolling", old),
            ("other_competitions", old[old.competition != match.competition]),
        ]:
            n = train.card_key.nunique()
            if n < 10:
                continue
            w = fit(train)
            matrix = g[MODELS].to_numpy(float)
            pred = matrix @ w
            i = pred.argmax()
            hit = g.outcome.eq("WIN/WIN").to_numpy(int)
            base = matrix[:, 0].argmax()
            output.append(
                {
                    "card_key": card,
                    "sport": match.sport,
                    "competition": match.competition,
                    "scope": scope,
                    "train_games": n,
                    "train_pairs": len(train),
                    "known_through": train.known.max(),
                    "day": match.day,
                    "pair": g.pair.iloc[i],
                    "p": pred[i],
                    "hit": hit[i],
                    "baseline_hit": hit[base],
                    "changed": i != base,
                    "error": (hit[i] - pred[i]) ** 2,
                    "baseline_error": (hit[base] - matrix[base, 0]) ** 2,
                    **dict(zip(MODELS, w, strict=True)),
                }
            )
    return pd.DataFrame(output)


def run(out):
    pairs = pd.read_csv(out / "all_pairs.csv")
    d = walk(pairs)
    d.to_csv(out / "selection.csv", index=False, mode="x")
    print(
        d.groupby("scope").agg(
            n=("hit", "size"),
            wins=("hit", "sum"),
            base=("baseline_hit", "sum"),
            changed=("changed", "sum"),
            brier=("error", "mean"),
            base_brier=("baseline_error", "mean"),
        )
    )
    selected = pd.read_csv(out / "selected.csv")
    tables = []
    for field in ["sport", "competition", "toss"]:
        for (policy, value), subset in selected.groupby(
            ["policy", field], dropna=False
        ):
            tables.append(
                {
                    "policy": policy,
                    "by": field,
                    "value": value,
                    "graded": len(subset),
                    "both": subset.hit.sum(),
                    "predicted": subset.p.mean(),
                    "observed": subset.hit.mean(),
                    "brier": subset.error.mean(),
                    "log_loss": subset.log_loss.mean(),
                }
            )
    pd.DataFrame(tables).to_csv(out / "breakdown.csv", index=False, mode="x")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    run(p.parse_args().out)
