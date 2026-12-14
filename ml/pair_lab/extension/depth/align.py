"""Game-level alignment and empirical base-out paths for the first five innings."""

import numpy as np
import pandas as pd

from ..recovery.simulation import crps
from . import BASE, save


def read(name):
    return pd.read_csv(BASE / (name + ".csv.gz"), low_memory=False)


def orient(d):
    d = d.copy()
    rev = d.htbf.eq(True)
    for x, y in [("hometeam", "visteam"), ("H", "V")]:
        d.loc[rev, [x, y]] = d.loc[rev, [y, x]].to_numpy()
    return d


def align():
    d = orient(read("games_checked"))
    a = read("mlb").query("phase in ['R','F','D','W','L','A']").copy()
    keys = ["day", "hometeam", "visteam"]
    for t in (d, a):
        t["part"] = t.number.where(t.duplicated(keys, keep=False), 0)
    j = d.merge(
        a, how="outer", on=keys + ["part"], validate="1:1", suffixes=("_raw", "")
    )
    if not (j.H.eq(j.hruns) & j.V.eq(j.vruns) & j.states_ok & j.line_ok).all():
        raise ValueError("schedule conflict")
    return j[
        [
            "game",
            "gid",
            "day",
            "part",
            "htbf",
            "gametype",
            "phase",
            "season",
            "hometeam",
            "visteam",
            "H",
            "V",
            "innings",
            "five",
            "venue",
            "park",
            "crew",
            "lineup",
            "reports",
            "plays",
            "plate_appearances",
            "condition",
            "temperature",
            "wind",
            "attendance",
            "source",
        ]
    ]


def simulate(t, n, rng):
    groups = {}
    for key, b in t.groupby("start_state"):
        groups[key] = (
            b.end_state.to_numpy(),
            b.runs.to_numpy(),
            b.n.to_numpy() / b.n.sum(),
        )
    runs = np.zeros(n, dtype=int)
    state = runs.copy()
    for _ in range(120):
        old = state.copy()
        if np.all(old == 24):
            return runs
        for s in np.unique(old[old < 24]):
            idx = np.where(old == s)[0]
            ends, values, p = groups[s]
            draw = rng.choice(len(p), len(idx), p=p)
            state[idx] = ends[draw]
            runs[idx] += values[draw]
    raise ValueError("unfinished inning")


def main():
    j = align()
    save("linked", j, True)
    from .mlb import games, months

    counts = {}
    for _, _, url in months():
        for g in games(url):
            v = g.get("linescore", {}).get("innings", [])
            if len(v) > 5:
                counts[g["gamePk"]] = (
                    len(v),
                    sum(
                        i[s]["runs"]
                        for i in v[:5]
                        for s in ["home", "away"]
                        if "runs" in i.get(s, {})
                    ),
                )
    j["played_innings"] = j.game.map({i: r[0] for i, r in counts.items()})
    j["first_five_check"] = j.game.map({i: r[1] for i, r in counts.items()}).eq(j.five)
    save("linked_final", j, True)
    save(
        "matched",
        j.assign(swapped=j.htbf.eq(True))
        .groupby(["season", "gametype"])
        .agg(
            verified=("gid", "size"),
            batted_first=("swapped", "sum"),
            plays=("plays", "sum"),
            reports=("reports", "sum"),
        )
        .reset_index(),
    )
    t = read("transitions_checked")
    rng = np.random.default_rng(1409)
    outputs = []
    for kind, levels in [
        ("regular", ["regular"]),
        ("postseason", ["wildcard", "divisionseries", "lcs", "worldseries"]),
        ("allstar", ["allstar"]),
    ]:
        d = j[j.gametype.isin(levels) & j.first_five_check & ~j.htbf.eq(True)].copy()
        train = d[d.season < 2021]
        # Shrink scarce formats toward pre-2021 regular-season transition frequencies.
        a = t[t.gid.isin(train.gid)]
        if kind != "regular":
            other = t[
                t.gid.isin(j.loc[(j.season < 2021) & j.gametype.eq("regular"), "gid"])
            ]
            a = pd.concat([a, other.assign(n=other.n * 4000 / other.n.sum())])
        counts = a.groupby(["start_state", "end_state", "runs"], as_index=False).n.sum()
        paths = simulate(counts, 500000, rng).reshape(-1, 10).sum(1)
        hist = np.bincount(paths) / len(paths)
        totals = np.arange(len(hist))
        prior = train.five.to_numpy(int)
        for g in d[d.season.eq(2021)].itertuples():
            outputs.append(
                {
                    "game": g.game,
                    "series": kind,
                    "through": train.day.max(),
                    "date": g.day,
                    "predicted": paths.mean(),
                    "actual": g.five,
                    "zero": hist[0],
                    "crps": crps(totals, hist, g.five),
                    "historical": crps(prior, np.ones(len(prior)) / len(prior), g.five),
                }
            )
    z = pd.DataFrame(outputs)
    save("first_five", z, True)
    summary = (
        z.groupby("series")
        .agg(
            n=("game", "size"),
            actual=("actual", "mean"),
            expected=("predicted", "mean"),
            crps=("crps", "mean"),
            prior=("historical", "mean"),
        )
        .reset_index()
    )
    save("base_out", summary)
    print(summary)


if __name__ == "__main__":
    main()
