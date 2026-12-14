"""Predict next named match squad from preceding observed team sheets only."""

import json
from collections import defaultdict, deque

import numpy as np
import pandas as pd

from . import save


def squads(g):
    if g.feed == "top_league" and g.lineup:
        roster = json.loads(g.lineup)
        for n, team in enumerate([g.a, g.b]):
            seen = {name: role for s, role, no, name in roster if s == n}
            if sum(1 for v in seen.values() if v == "starter") == 15 and len(
                seen
            ) in range(22, 24):
                yield team, seen
    if g.sport == "Australian rules" and g.player_stats:
        stats = json.loads(g.player_stats)
        for n, team in enumerate([g.a, g.b]):
            seen = {r["profile"]: "listed" for r in stats if r["side"] == n}
            if 20 <= len(seen) <= 27:
                yield team, seen


def examples(d):
    # Keep only one match per team/date. A reset prevents carrying across long breaks.
    by_date = defaultdict(list)
    for g in d.sort_values("date").itertuples():
        for team, roster in squads(g):
            by_date[(g.date, g.league, team)].append((g, roster))
    history = defaultdict(lambda: deque(maxlen=5))
    for (date, league, team), items in sorted(by_date.items()):
        if len(items) != 1:
            continue
        g, roster = items[0]
        prior = history[(league, team)]
        if prior and (pd.Timestamp(date) - pd.Timestamp(prior[-1][0])).days > 70:
            prior.clear()
        if len(prior) == 5:
            if prior[-1][0] >= date:
                raise ValueError("lookahead")
            for name in sorted(set().union(*(set(s) for _, s in prior))):
                yield {
                    "league": league,
                    "team": team,
                    "player": name,
                    "through": prior[-1][0],
                    "date": date,
                    "sample": g.Index,
                    "year": g.year,
                    "recent": sum(name in s for _, s in prior),
                    "last": int(name in prior[-1][1]),
                    "listed": int(name in roster),
                    "starter": int(roster.get(name) == "starter")
                    if g.feed == "top_league"
                    else None,
                }
        prior.append((date, roster))


def evaluate(d):
    v = pd.DataFrame(examples(d[d.feed.isin(["fixtures", "top_league"])]))
    parts = []
    for league, q in v.groupby("league"):
        for field in ("listed", "starter"):
            train = q[q.year.lt(2021) & q[field].notna()]
            test = q[q.year.eq(2021) & q[field].notna()].copy()
            if len(train) < 100 or len(test) < 30:
                continue
            baseline = train[field].mean()
            counts = train.groupby(["recent", "last"])[field].agg(["size", "sum"])
            counts["p"] = (counts["sum"] + 20 * baseline) / (counts["size"] + 20)
            test = test.join(counts.p, on=["recent", "last"])
            test["p"] = test.p.fillna(baseline)
            test["target"] = field
            test["observed"] = test[field]
            test["brier"] = (test[field] - test.p) ** 2
            test["prior_brier"] = (test[field] - baseline) ** 2
            test["training"] = len(train)
            parts.append(test)
    if not parts:
        return
    t = pd.concat(parts, ignore_index=True)
    save("roster_estimates", t, True)
    out = (
        t.groupby(["league", "target"])
        .agg(
            training=("training", "first"),
            tests=("date", "size"),
            games=("sample", "nunique"),
            brier=("brier", "mean"),
            prior=("prior_brier", "mean"),
            observed=("observed", "mean"),
            forecast=("p", "mean"),
        )
        .reset_index()
    )
    save("roster_checks", out)
    print("roster", len(t), len(out), int(np.sum(out.brier < out.prior)))
