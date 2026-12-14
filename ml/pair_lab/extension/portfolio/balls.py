"""Simulate scheduled T20 first innings, conditional on who bats first."""

import json
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

from ..recovery.simulation import crps
from . import BASE, save


def simulate(library, group, rng, n=2000):
    runs = np.zeros(n, dtype=int)
    balls = runs.copy()
    wickets = runs.copy()
    for _ in range(300):
        active = np.flatnonzero((balls < 120) & (wickets < 10))
        if not len(active):
            break
        state = (balls[active] // 6) * 11 + wickets[active]
        for v in np.unique(state):
            i = active[state == v]
            pool = library[group, int(v)]
            x = pool[rng.integers(len(pool), size=len(i))]
            runs[i] += x[:, 0]
            balls[i] += x[:, 1]
            wickets[i] += x[:, 2]
    if ((balls < 120) & (wickets < 10)).any() or wickets.max() > 10:
        raise ValueError("invalid termination")
    return runs, wickets


def main():
    g = pd.read_csv(BASE / "cricket.csv.gz")
    g = g[g.kind.eq("T20") & g.scheduled.eq(20) & g.per_over.eq(6) & g.method.isna()]
    v = pd.read_csv(BASE / "innings.csv.gz").query(
        "number==1 and penalty==0 and (balls==120 or wickets==10) and balls<=120"
    )
    g = g.merge(v, on="game", validate="1:1")
    rng = np.random.default_rng(2521)
    records = []
    for (gender, kind), f in g.groupby(["gender", "team_type"]):
        train = f[f.end < "2021"]
        samples = defaultdict(list)
        for r in train.itertuples():
            b = w = 0
            for x in json.loads(r.path):
                if b >= 120 or w >= 10:
                    break
                for league in ["*", r.league]:
                    samples[league, b // 6, w].append(x)
                    samples[league, b // 6, -1].append(x)
                b += x[1]
                w += x[2]
        lib = {}
        for name, q in f[f.year == 2021].groupby("league", dropna=False):
            for over in range(20):
                for out in range(10):
                    pools = [
                        samples[l, over, w]
                        for l, w in [(name, out), ("*", out), (name, -1), ("*", -1)]
                    ]
                    lib[name, over * 11 + out] = np.array(
                        next((a for a in pools if len(a) >= 80), pools[-1])
                    )
            sim, w = simulate(lib, name, rng, 10000)
            z = train[train.league.eq(name)]
            prior = (z if len(z) >= 30 else train).total.to_numpy(dtype=int)
            for r in q.itertuples():
                records.append(
                    {
                        "game": r.game,
                        "league": name,
                        "gender": gender,
                        "team_type": kind,
                        "trained_through": train.end.max(),
                        "local": len(z),
                        "total": r.total,
                        "mean": sim.mean(),
                        "mean_wickets": w.mean(),
                        "observed_wickets": r.wickets,
                        "p10": np.quantile(sim, 0.1),
                        "p90": np.quantile(sim, 0.9),
                        "crps": crps(sim, np.ones(len(sim)) / len(sim), r.total),
                        "prior": crps(prior, np.ones(len(prior)) / len(prior), r.total),
                    }
                )
    z = pd.DataFrame(records)
    a = (
        z.groupby(["gender", "team_type", "league"], dropna=False)
        .agg(
            n=("game", "size"),
            training_series=("local", "first"),
            crps=("crps", "mean"),
            historical_crps=("prior", "mean"),
            predicted=("mean", "mean"),
            actual=("total", "mean"),
            wickets=("mean_wickets", "mean"),
            actual_wickets=("observed_wickets", "mean"),
        )
        .reset_index()
    )
    print(len(z), z[["crps", "prior"]].mean(), len(a))
    if "--write" in sys.argv:
        save("t20_paths", z, True)
        save("t20_results", a)


if __name__ == "__main__":
    main()
