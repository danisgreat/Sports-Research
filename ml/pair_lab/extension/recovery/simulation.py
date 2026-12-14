"""Historical 2021 tests of paired outcomes, preserving observed score and event support."""

import numpy as np
import pandas as pd

from . import save
from .register import read


def crps(totals, p, y):
    # Discrete CDF integral with both external tails included.
    lo = int(totals.min())
    hi = int(totals.max())
    mass = np.bincount(totals - lo, weights=p, minlength=hi - lo + 1)
    cdf = mass.cumsum()[:-1]
    return (
        max(lo - y, 0)
        + max(y - hi, 0)
        + np.square(cdf - (np.arange(lo, hi) >= y)).sum()
    )


def weights(scores, expected):
    scale = scores.std(axis=0).clip(min=1)
    centered = (scores - scores.mean(axis=0)) / scale
    effect = np.clip((expected - scores.mean(axis=0)) / scale, -0.75, 0.75)
    tilt = np.exp(np.clip(centered @ effect, -3, 3))
    return 0.85 * tilt / tilt.sum() + 0.15 / len(scores)


def team_effects(q):
    games = pd.concat(
        [
            pd.DataFrame({"team": q.a, "attack": q.score_a, "allowed": q.score_b}),
            pd.DataFrame({"team": q.b, "attack": q.score_b, "allowed": q.score_a}),
        ]
    )
    mean = games.attack.mean()
    t = games.groupby("team").agg(
        attack=("attack", "mean"), allowed=("allowed", "mean"), n=("attack", "size")
    )
    return {
        g.Index: (np.array([g.attack, g.allowed]) - mean) * g.n / (g.n + 20)
        for g in t.itertuples()
    }


def evaluate(q, rng):
    train = q[q.year < 2021]
    test = q[q.year == 2021]
    if len(train) < 80 or len(test) < 10:
        return
    history = team_effects(train)
    zero = np.zeros(2)
    scores = train[["score_a", "score_b"]].to_numpy(dtype=int)
    totals = scores.sum(axis=1)
    base = np.full(len(train), 1 / len(train))
    home_win = (scores[:, 0] > scores[:, 1]).astype(float)
    for g in test.itertuples():
        expected = (
            scores.mean(axis=0) + history.get(g.a, zero) + history.get(g.b, zero)[::-1]
        )
        p = weights(scores, expected)
        # Each resample retains both sides and, where verified, its period/event log.
        draw = rng.choice(len(train), size=2000, p=p)
        paths = train.index.to_numpy()[draw]
        target = g.score_a + g.score_b
        yield {
            "sample": g.Index,
            "sport": g.sport,
            "rank": g.rank,
            "feed": g.feed,
            "league": g.league,
            "date": g.date,
            "through": train.date.max(),
            "train": len(train),
            "observed": target,
            "total_mean": p @ totals,
            "simulated_mean": totals[draw].mean(),
            "example_path": paths[0],
            "p_a_win": p @ home_win,
            "p_tie": p @ (scores[:, 0] == scores[:, 1]),
            "crps": crps(totals, p, target),
            "baseline": crps(totals, base, target),
            "brier": (p @ home_win - int(g.score_a > g.score_b)) ** 2,
            "prior_brier": (base @ home_win - int(g.score_a > g.score_b)) ** 2,
        }


def main(source="samples", suffix=""):
    d = read(source)
    rng = np.random.default_rng(20261213)
    t = d[
        ~d.substitute
        & ~d.phase.fillna("").str.contains(
            "winner_first|all_star|exhibition|pre-season|club schedule", case=False
        )
    ].copy()
    # One feed per cohort. Scores of cricket matches and charted tennis sets
    # have different meanings. No run-total win proxy or chart-selection fit.
    t = t[
        ~t.sport.isin(["Cricket", "Tennis"])
        & ~t.feed.isin(["openf", "french", "clubs", "gridiron", "origin"])
    ]
    t = t[
        ~((t.feed == "aus") & (t["rank"] == 5))
        & ~((t.feed == "rlp") & t["rank"].isin([8, 14, 15]))
    ]
    t = t[(t.feed != "rugby") | t.scoring_log_ok]
    if len(t) == 0:
        raise ValueError("No eligible samples")
    keys = ["sport", "rank", "feed", "league"]
    z = pd.DataFrame(
        [record for _, q in t.groupby(keys) for record in evaluate(q, rng)]
    )
    if not z.through.lt(z.date).all() or z["sample"].duplicated().any():
        raise ValueError("holdout leakage")
    save("predictions" + suffix, z, True)
    stat = (
        z.groupby(keys)
        .agg(
            train=("train", "first"),
            n=("date", "size"),
            crps=("crps", "mean"),
            baseline=("baseline", "mean"),
            brier=("brier", "mean"),
            prior_brier=("prior_brier", "mean"),
        )
        .reset_index()
    )
    save("simulation_checks" + suffix, stat)
    print(
        len(z),
        len(stat),
        int((stat.crps < stat.baseline).sum()),
        int((stat.brier < stat.prior_brier).sum()),
    )


if __name__ == "__main__":
    main()
