"""Reconcile earlier sample files, retaining source units and phase boundaries."""

import json

import numpy as np
import pandas as pd

from . import DATA, save

KEY = ["sport", "rank", "league", "feed", "score_basis", "phase"]
COUNT = {
    "American football": 4,
    "Australian rules": 4,
    "Soccer": 2,
    "Rugby union": 2,
    "Basketball": 4,
    "Ice hockey": 3,
}


def samples():
    data = []
    for sub in ["completion", "resolution"]:
        d = pd.read_csv(DATA / (sub + "/samples.csv.gz"), low_memory=False)
        d["package"] = sub
        d["row"] = np.arange(len(d))
        data.append(d)
    return pd.concat(data, ignore_index=True)


def reconcile(r):
    p = json.loads(r.periods)
    if not p or any(len(v) != 2 or min(v) < 0 for v in p):
        return False
    if r.score_basis == "sets":
        return (sum(a > b for a, b in p), sum(a < b for a, b in p)) == (
            r.score_a,
            r.score_b,
        )
    return tuple(map(sum, zip(*p))) == (r.score_a, r.score_b)


def simulate(paths, rng, n=5000):
    # Both sides are drawn jointly. A period is conditional on the preceding lead.
    t = np.zeros((n, 2), dtype=int)
    for k in range(paths.shape[1]):
        before = paths[:, :k, :].sum(axis=1)
        prev = np.sign(before[:, 0] - before[:, 1])
        current = np.sign(t[:, 0] - t[:, 1])
        for v in np.unique(current):
            ids = np.flatnonzero(prev == v)
            if not len(ids):
                ids = np.arange(len(paths))
            mask = current == v
            t[mask] += paths[rng.choice(ids, mask.sum()), k, :]
    return t


def compare(totals, obs):
    # Exact empirical CDF differences without requiring a fixed score ceiling.
    x = np.sort(np.asarray(totals))
    assert len(x) > 0
    return np.abs(obs[:, None] - x[None, :]).mean(axis=1) - (
        x @ (2 * np.arange(len(x)) + 1 - len(x))
    ) / (len(x) ** 2)


def main():
    d = samples()
    d["path_ok"] = False
    idx = d.periods.notna()
    d.loc[idx, "path_ok"] = [reconcile(r) for r in d[idx].itertuples()]
    d["total"] = d.score_a + d.score_b
    d["margin"] = (d.score_a - d.score_b).abs()
    d["level"] = d.score_a.eq(d.score_b)
    v = (
        d.groupby(KEY + ["year"], dropna=False)
        .agg(
            rows=("row", "size"),
            sources=("source", "nunique"),
            mean_total=("total", "mean"),
            median_margin=("margin", "median"),
            level_scores=("level", "sum"),
            period_rows=("periods", "count"),
            checked=("path_ok", "sum"),
            venues=("venue", "count"),
            weather_fields=("weather", "count"),
            lineup_fields=("lineup", "count"),
            reports=("report_link", "count"),
            player_fields=("player_stats", "count"),
        )
        .reset_index()
    )
    save("sample_years", v)
    print(len(v), idx.sum(), d.path_ok.sum(), flush=True)
    save(
        "period_exceptions",
        d[idx & ~d.path_ok][
            KEY + ["package", "row", "date", "source", "periods", "score_a", "score_b"]
        ],
        True,
    )
    rng = np.random.default_rng(871)
    results = []
    for name, g in d[d.path_ok & d.sport.isin(COUNT)].groupby(KEY):
        k = COUNT[name[0]]
        seq = g.periods.map(json.loads)
        if seq.map(len).min() < k:
            continue
        train = g.year.lt(2021)
        if train.sum() < 30 or train.all():
            continue
        t = np.array([p[:k] for p in seq[train]], dtype=int)
        target = np.array([p[:k] for p in seq[~train]], dtype=int).sum(axis=(1, 2))
        sims = simulate(t, rng).sum(axis=1)
        prior = t.sum(axis=(1, 2))
        z = g[~train][KEY + ["package", "row", "date", "source"]].copy()
        z["n_train"] = len(t)
        z["through"] = g.loc[train, "date"].max()
        z["regulation_periods"] = k
        z["actual"] = target
        z["predicted"] = sims.mean()
        z["prior"] = prior.mean()

        # Limit memory for the empirical score on large historical groups.
        def score(x, target=target):
            return np.concatenate(
                [compare(x, target[i : i + 64]) for i in range(0, len(target), 64)]
            )

        z["crps"] = score(sims)
        z["prior_crps"] = score(prior)
        results.append(z)
    u = pd.concat(results)
    assert (u.through < u.date).all()
    save("path_trials", u, True)
    b = (
        u.groupby(KEY)
        .agg(
            n=("actual", "size"),
            history=("n_train", "first"),
            crps=("crps", "mean"),
            prior_crps=("prior_crps", "mean"),
        )
        .reset_index()
    )
    print(u.groupby("sport").crps.size(), len(b))
    save("path_scores", b)


if __name__ == "__main__":
    main()
