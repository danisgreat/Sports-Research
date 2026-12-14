"""Out-of-time NHL skater workload and position-specific replacement study."""

import numpy as np
import pandas as pd
from sklearn.ensemble import (
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
)
from threadpoolctl import threadpool_limits

from . import OLD, save


def panel():
    cols = [
        "playerId",
        "gameId",
        "playerTeam",
        "gameDate",
        "season",
        "position",
        "situation",
        "icetime",
        "shifts",
        "I_F_xGoals",
    ]
    parts = []
    for path in sorted((OLD / "tables").glob("NHL_SKATERS_*.csv.gz")):
        t = pd.read_csv(path, usecols=cols)
        parts.append(t[t.situation.eq("all")])
    d = pd.concat(parts).rename(
        columns={
            "playerId": "pid",
            "playerTeam": "team",
            "gameId": "game",
            "I_F_xGoals": "xg",
        }
    )
    d["date"] = pd.to_datetime(d.gameDate.astype(str), format="%Y%m%d")
    d = d[d.date.dt.year.between(2015, 2021)].copy()
    d["defender"] = d.position.eq("D").astype(int)
    d["mins"] = d.icetime / 60
    unit = ["team", "game"]
    season = ["team", "season"]
    if d.duplicated(unit + ["pid"]).any():
        raise ValueError("Duplicate skater")
    dates = d[unit + ["date", "season"]].drop_duplicates().sort_values("date")
    dates["seq"] = dates.groupby(season).cumcount()
    if dates.duplicated(["team", "date"]).any():
        raise ValueError("Ambiguous game order")
    d = d.merge(dates[unit + ["seq"]], on=unit)
    previous = d[
        season + ["date", "seq", "pid", "defender", "mins", "xg", "shifts"]
    ].rename(columns={"date": "prior"})
    shifted = pd.concat(
        [previous.assign(seq=previous.seq + i, lag=i) for i in range(1, 6)],
        ignore_index=True,
    )
    shifted = shifted.merge(dates, on=season + ["seq"])
    shifted["gap"] = (shifted.date - shifted.prior).dt.days
    old = shifted[shifted.gap.between(1, 45)].sort_values("lag")
    x = (
        old.groupby(unit + ["pid"], sort=False)
        .agg(
            defender=("defender", "first"),
            last=("mins", "first"),
            typical=("mins", "mean"),
            maximum=("mins", "max"),
            gap=("gap", "first"),
            lag=("lag", "first"),
            shifts=("shifts", "mean"),
            games=("mins", "size"),
            xg=("xg", "sum"),
            work=("mins", "sum"),
        )
        .reset_index()
    )
    # Prior team workload by position includes shifts from special teams and overtime.
    budget = (
        old.groupby(unit + ["defender", "lag"])
        .mins.sum()
        .groupby(level=[0, 1, 2])
        .mean()
        .rename("budget")
        .reset_index()
    )
    x = x.merge(budget, on=unit + ["defender"]).merge(dates, on=unit)
    x = x.merge(
        d[unit + ["pid", "mins"]], on=unit + ["pid"], how="left", validate="1:1"
    )
    x["mins"] = x.mins.fillna(0)
    x["active"] = (x.mins > 0).astype(int)
    x["rate"] = (x.xg + 0.3) / (x.work + 30)
    x["recent"] = x.work / np.minimum(5, x.seq)
    return x, d


def scenarios(q):
    keys = ["game", "team", "defender"]
    q = q.copy()

    def scale(x):
        return (
            q.budget
            * x
            / x.groupby([q[c] for c in keys]).transform("sum").replace(0, np.nan)
        )

    q["baseline"] = scale(q.recent)
    q["expected_minutes"] = scale(q.p_active * q.conditional)
    idx = q.groupby(["game", "team"]).expected_minutes.idxmax()
    q["removed"] = q.index.isin(idx)
    q["replacement"] = scale(q.expected_minutes.where(~q.removed, 0))
    q["xg_change"] = (q.replacement - q.expected_minutes) * q.rate
    return q


def main():
    x, d = panel()
    train = x[x.date.dt.year < 2021]
    active = train[train.active.eq(1)]
    q = x[x.date.dt.year == 2021].copy().reset_index(drop=True)
    fields = [
        "defender",
        "last",
        "typical",
        "maximum",
        "gap",
        "lag",
        "shifts",
        "games",
        "recent",
        "rate",
        "budget",
        "seq",
    ]
    params = {
        "max_iter": 65,
        "max_leaf_nodes": 15,
        "random_state": 42,
        "early_stopping": False,
    }
    with threadpool_limits(3):
        q["p_active"] = (
            HistGradientBoostingClassifier(**params)
            .fit(train[fields], train.active)
            .predict_proba(q[fields])[:, 1]
        )
        q["conditional"] = (
            HistGradientBoostingRegressor(**params)
            .fit(active[fields], active.mins)
            .predict(q[fields])
            .clip(0, 60)
        )
    q = scenarios(q)
    if q.replacement.isna().any() or q.replacement.max() > 60:
        raise ValueError("Unresolved position budget")
    save("nhl_minutes", q, True)
    rows = []
    for side, t in q.groupby("defender"):
        actual = d[(d.date.dt.year == 2021) & d.defender.eq(side)]
        rows.append(
            {
                "position": "D" if side else "F",
                "candidates": len(t),
                "team_games": t.groupby(["team", "game"]).ngroups,
                "total_team_games": actual.groupby(["team", "game"]).ngroups,
                "captured_minutes": t.mins.sum(),
                "held_minutes": actual.mins.sum(),
                "mae": (t.expected_minutes - t.mins).abs().mean(),
                "prior_mae": (t.baseline - t.mins).abs().mean(),
                "brier": ((t.p_active - t.active) ** 2).mean(),
            }
        )
    save("nhl_workload", pd.DataFrame(rows))
    print(rows)


if __name__ == "__main__":
    main()
