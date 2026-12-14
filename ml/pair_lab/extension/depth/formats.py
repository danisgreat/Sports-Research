"""Prior-season full score distributions and prior-date batting opportunities."""

from collections import Counter, deque

import numpy as np
import pandas as pd

from . import save
from .align import read


def distribution(t):
    # Joint empirical score law, including ties and shortened games.
    x = t.hruns.to_numpy()
    y = t.vruns.to_numpy()
    return np.array([(x > y).mean(), (x == y).mean(), (x < y).mean()]), np.bincount(
        x + y, minlength=101
    ) / len(x)


def formats():
    d = read("mlb")
    d["series"] = d.phase.replace(
        {
            "W": "postseason",
            "L": "postseason",
            "D": "postseason",
            "F": "postseason",
            "R": "regular",
            "A": "allstar",
            "S": "spring",
            "E": "exhibition",
        }
    )
    rows = []
    for (year, series), test in d[d.year >= 2016].groupby(["year", "series"]):
        train = d[(d.year < year) & d.line_ok]
        regular = train[train.series == "regular"]
        sub = train[train.series == series]
        p0, t0 = distribution(regular)
        p, t = distribution(sub)
        w = len(sub) / (len(sub) + 30)
        p = w * p + (1 - w) * p0
        t = w * t + (1 - w) * t0
        for g in test.itertuples():
            z = np.array(
                [g.hruns > g.vruns, g.hruns == g.vruns, g.hruns < g.vruns], dtype=float
            )
            actual = np.arange(len(t)) >= g.hruns + g.vruns
            rows.append(
                {
                    "year": year,
                    "series": series,
                    "game": g.game,
                    "through": train.day.max(),
                    "day": g.day,
                    "history": len(sub),
                    "home": p[0],
                    "tie": p[1],
                    "away": p[2],
                    "expected": np.arange(len(t)) @ t,
                    "brier": sum((p - z) ** 2),
                    "prior": sum((p0 - z) ** 2),
                    "crps": sum((t.cumsum() - actual) ** 2),
                    "prior_crps": sum((t0.cumsum() - actual) ** 2),
                }
            )
    v = pd.DataFrame(rows)
    save("format_trials", v, True)
    s = (
        v.groupby("series")
        .agg(
            tests=("game", "size"),
            brier=("brier", "mean"),
            regular=("prior", "mean"),
            crps=("crps", "mean"),
            regular_crps=("prior_crps", "mean"),
        )
        .reset_index()
    )
    print(s)
    save("format_scores", s)


def allocation(history):
    """Distribute expected PAs by lagged usage. Keep unlisted candidates out of the inputs."""
    weights = np.exp2(np.arange(1 - len(history), 1) / 3)
    weights /= weights.sum()
    base = Counter()
    estimate = Counter()
    prob = Counter()
    for w, (_, x) in zip(weights, history, strict=True):
        for k, v in x.items():
            base[k] += v / len(history)
            estimate[k] += v * w
            prob[k] += w * (v > 0)
    return base, estimate, prob


def players():
    g = read("games_checked")
    j = read("linked_final")
    # Schedule identity and prior games only, excluding cross-date suspensions.
    games = j[(j.phase == "R") & ~j.gid.isin(g.loc[g.suspend.notna(), "gid"])][
        ["day", "gid", "game", "season"]
    ]
    bat = read("batting_checked").merge(games, on="gid", validate="m:1").query("pa>0")
    rows = []
    for (team, season), a in bat.groupby(["batteam", "season"]):
        if season != 2021:
            continue
        history = deque(maxlen=14)
        for day, b in a.groupby("day", sort=True):
            batch = []
            for game, c in b.groupby("game"):
                actual = dict(zip(c.batter, c.pa, strict=True))
                if len(history) == 14:
                    base, p, prob = allocation(history)
                    # Use union for scoring only. Debuts count against both models.
                    for player in sorted(p.keys() | actual.keys()):
                        rows.append(
                            {
                                "day": day,
                                "game": game,
                                "team": team,
                                "through": history[-1][0],
                                "player": player,
                                "listed": player in p,
                                "expected_pa": p[player],
                                "baseline": base[player],
                                "probability": prob[player],
                                "actual": actual.get(player, 0),
                            }
                        )
                batch.append((day, actual))
            history.extend(batch)
    t = pd.DataFrame(rows)
    t["error"] = (t.expected_pa - t.actual).abs()
    t["prior"] = (t.baseline - t.actual).abs()
    t["brier"] = (t.probability - t.actual.gt(0)) ** 2
    save("batter_trials", t, True)
    s = (
        t.groupby("listed")
        .agg(
            rows=("game", "size"),
            team_games=("game", "nunique"),
            opportunities=("actual", "sum"),
            mae=("error", "mean"),
            prior=("prior", "mean"),
            play_brier=("brier", "mean"),
        )
        .reset_index()
        .rename(columns={"team_games": "distinct_games"})
    )
    print(s)
    save("batter_scores", s)


if __name__ == "__main__":
    formats()
    players()
