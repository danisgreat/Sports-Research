"""Simulate regulation only, using historical five-minute shot sequences by game state."""

import numpy as np
import pandas as pd

from ..depth.multisport import compare
from . import read, save


def bins(d):
    t = d[
        d.period.between(1, 3) & d.event_type.isin(["GOAL", "SHOT", "MISSED_SHOT"])
    ].copy()
    assert (
        t.period_seconds.between(0, 1200).all()
        and t.event_team_type.isin(["home", "away"]).all()
    )
    t["slot"] = (t.period - 1) * 4 + t.period_seconds.clip(upper=1199) // 300
    t["zone"] = np.searchsorted([10, 20, 30, 45, 60], t.shot_distance.fillna(1000))
    t.loc[t.shot_distance.isna(), "zone"] = 6
    t["goal"] = t.event_type.eq("GOAL")
    return t


def score(events, rng, n=20000):
    """Resample joint unblocked shot profiles and convert by historical distance band."""
    g = events.sort_values(["game_id", "slot", "event_idx"]).copy()
    counts = g.groupby("zone").goal.agg(["sum", "size"])
    p = (counts["sum"] + 10 * g.goal.mean()) / (counts["size"] + 10)
    g["expectation"] = g.zone.map(p)
    g["home"] = g.event_team_type.eq("home")
    g["change"] = g.goal.astype(int) * np.where(g.home, 1, -1)
    games = np.sort(g.game_id.unique())
    real = np.zeros(len(games), dtype=int)
    state = np.zeros((n, 2), dtype=int)
    for slot in range(12):
        x = g[g.slot == slot]
        ids = np.searchsorted(games, x.game_id)
        sizes = np.bincount(ids, minlength=len(games))
        offsets = sizes.cumsum() - sizes
        margin = np.sign(state[:, 0] - state[:, 1])
        templates = np.empty(n, dtype=int)
        for sign in np.unique(margin):
            pool = np.flatnonzero(np.sign(real) == sign)
            if not len(pool):
                pool = np.arange(len(games))
            templates[margin == sign] = rng.choice(pool, (margin == sign).sum())
        lengths = sizes[templates]
        paths = np.repeat(np.arange(n), lengths)
        first = lengths.cumsum() - lengths
        rows = offsets[templates[paths]] + np.arange(len(paths)) - first[paths]
        goals = rng.random(len(rows)) < x.expectation.to_numpy()[rows]
        away = (~x.home.to_numpy()[rows]).astype(int)
        np.add.at(state, (paths[goals], away[goals]), 1)
        np.add.at(real, ids, x.change.to_numpy(dtype=int))
    return state


def main():
    g = read("schedule").query("training")
    raw = read("attempts")
    x = bins(raw[raw.game_id.isin(g.game_id)])
    checks = (
        x[x.goal]
        .groupby(["game_id", "event_team_type"])
        .size()
        .unstack(fill_value=0)
        .reindex(g.game_id, fill_value=0)
    )
    assert np.array_equal(
        checks[["home", "away"]].to_numpy(), g[["home_reg", "away_reg"]].to_numpy()
    )
    rows = []
    rng = np.random.default_rng(178)
    for kind, v in g.groupby("game_type"):
        train = v[v.year < 2021]
        test = v[v.year == 2021]
        t = x[x.game_id.isin(train.game_id)]
        assert t.game_id.nunique() == len(train)
        sim = score(t, rng)
        actual = test[["home_reg", "away_reg"]].to_numpy()
        z = test[["game_id", "day", "game_type", "home_reg", "away_reg"]].copy()
        z["through"] = train.day.max()
        z["training_games"] = len(train)
        z["training_shots"] = len(t)
        for name, paths in [
            ("new", sim),
            ("prior", train[["home_reg", "away_reg"]].to_numpy()),
        ]:
            probabilities = np.array(
                [np.mean(np.sign(paths[:, 0] - paths[:, 1]) == s) for s in (1, 0, -1)]
            )
            z[[name + "_home", name + "_level", name + "_away"]] = probabilities
            outcomes = np.sign(actual[:, 0] - actual[:, 1])[:, None] == np.array(
                [1, 0, -1]
            )
            z[name + "_brier"] = ((outcomes - probabilities) ** 2).sum(axis=1)
            z[name + "_total"] = paths.sum(axis=1).mean()
            obs = actual.sum(axis=1)
            z[name + "_crps"] = np.concatenate(
                [
                    compare(paths.sum(axis=1), obs[i : i + 50])
                    for i in range(0, len(z), 50)
                ]
            )
        rows.append(z)
    d = pd.concat(rows)
    save("regulation_trials", d, True)
    a = (
        d.groupby("game_type")
        .agg(
            tests=("game_id", "size"),
            prior_games=("training_games", "first"),
            shots=("training_shots", "first"),
            crps=("new_crps", "mean"),
            prior_crps=("prior_crps", "mean"),
            brier=("new_brier", "mean"),
            prior_brier=("prior_brier", "mean"),
        )
        .reset_index()
    )
    print(a.to_string(index=False))
    save("regulation_scores", a)


if __name__ == "__main__":
    main()
