"""Mechanism availability by eligible competition pool, with explicit fallback."""

import re

import numpy as np
import pandas as pd

from ml.pair_lab import events
from ml.pair_lab.history import LANES, history, prior_and_test
from ml.sim import tennis
from ml.sport_models.data import BULK

from . import DATA, save
from .plays import simulate as drives


def run(s, group, d, n, seed):
    rng = np.random.default_rng(seed)

    def read(file):
        return pd.read_csv(
            BULK / s / "v30.1" / (file + ".csv"),
            dtype={"game_id": str, "match_id": str},
            low_memory=False,
        )

    if s == "cricket":
        file = "OVERS_" + re.sub(r"[^A-Za-z0-9]", "_", group.split("/")[1])
        t = read(file)
        p = t[t.match_id.isin(d.game_id) & t.innings.eq(1) & t.competition.eq(group)]
        if p.match_id.nunique() < 30:
            raise ValueError("Sparse overs")
        return "over and wicket state", events.overs(p, n, rng)[1]
    if s == "tennis":
        league, best, surface = group.split("|")
        t = read("MATCH_STATS")
        ref = "Tennis/" + ("WTA" if "WTA" in league else "ATP") + " (charted)"
        p = t[
            (t.competition == ref)
            & (t.surface == surface)
            & (t.best_of == int(best))
            & (t.match_date < "2026-01-01")
        ].dropna(subset=["serve_pts", "first_won", "second_won"])
        if len(p) < 50:
            raise ValueError("Sparse serve points")
        rate = (p.first_won + p.second_won).sum() / p.serve_pts.sum()
        table = tennis.match(rate, rate, int(best))["games_grid"]
        a, b = np.unravel_index(
            rng.choice(table.size, size=n, p=table.ravel()), table.shape
        )
        return "serve recursion, pooled tour by surface and format", a + b
    if s == "ice_hockey":
        t = read("GAMES")
        p = t[t.competition.eq(group) & t.game_id.isin(d.game_id)].dropna(
            subset=["p1_home", "p2_home", "p3_home", "p1_away", "p2_away", "p3_away"]
        )
        if len(p) < 30:
            raise ValueError("Sparse period scores")
        scores = np.zeros((2, n), int)
        for i in range(1, 4):
            for j, side in enumerate(["home", "away"]):
                scores[j] += rng.poisson(p[f"p{i}_{side}"].mean(), n)
        return "period goals plus tiebreak", scores.sum(axis=0) + (
            scores[0] == scores[1]
        )
    if group == "American Football/NCAA FBS":
        t = pd.read_csv(DATA / "units_fbs.csv.gz")
        if t.date.max() >= "2022":
            raise ValueError("Unexpected drive archive")
        return "2015-21 recorded drives", drives(t, n, seed).sum(axis=0)
    if group == "Basketball/EuroLeague" or group in [
        "American Football/NCAA FCS",
        "American Football/CFL",
    ]:
        if s == "basketball":
            t = read("GAMES")
            t = t[
                t.competition.eq(group) & t.game_id.isin(d.game_id) & t.ot_periods.eq(0)
            ]
            quarters = (
                t[["home_p" + str(i) for i in range(1, 5)]].to_numpy()
                + t[["away_p" + str(i) for i in range(1, 5)]].to_numpy()
            )
            quarters = quarters[
                quarters.sum(axis=1) == (t.home_pts + t.away_pts).to_numpy()
            ]
        else:
            t = read("LINE_SCORES")
            t = t[t.competition.eq(group) & t.game_id.isin(d.game_id)]
            t = t[t.groupby("game_id").team.transform("nunique").eq(2)]
            by = t.groupby("game_id")[["q1", "q2", "q3", "q4"]].sum(min_count=2)
            quarters = by[
                by.sum(axis=1, min_count=4).eq(
                    d.set_index("game_id").v3.reindex(by.index)
                )
            ].to_numpy()
        if len(quarters) < 30:
            raise ValueError("Sparse reconciled quarters")
        return "regulation quarter totals", sum(rng.choice(q, n) for q in quarters.T)
    if s == "basketball":
        file = "TEAM_GAME_STATS_" + group.split("/")[1].replace(" ", "_")
        if not (BULK / s / "v30.1" / (file + ".csv")).exists():
            raise ValueError("Shot totals unavailable")
        t = read(file)
        length = 48 if group == "Basketball/NBA" else 40
        regular = t.minutes.eq(length)
        if group == "Basketball/NBL":
            regular = t.minutes.eq(200)
        if group == "Basketball/NCAA Division I Men":
            games = read("GAMES")
            regular = t.game_id.isin(games.loc[games.ot_periods.eq(0), "game_id"])
        p = events.team_rows(
            d, t[regular].dropna(subset=["fta", "fg2a", "fg3a", "ftm", "fg2m", "fg3m"])
        )

        # Use each group's regulation length in overtime.
        def period(rows, scale=1):
            total = np.zeros(len(rows), int)
            for k, v in [("ft", 1), ("fg2", 2), ("fg3", 3)]:
                count = rows[k + "a"].to_numpy(int)
                if scale != 1:
                    count = rng.poisson(count * scale)
                total += v * rng.binomial(count, p[k + "m"].sum() / p[k + "a"].sum())
            return total.reshape(2, -1)

        scores = period(events.pair_sample(p, n, rng))
        for _ in range(20):
            tie = scores[0] == scores[1]
            if not tie.any():
                return "shots and overtime", scores.sum(axis=0)
            scores[:, tie] += period(
                events.pair_sample(p, int(tie.sum()), rng), 5 / length
            )
        raise ValueError("Unresolved overtime")
    if s == "baseball" and group != "Baseball/MLB":
        raise ValueError("No matched plate appearances")
    if s == "american_football" and group != "American Football/NFL":
        raise ValueError("No reconciled current scoring plays")
    if s == "soccer":
        m = read("MATCHES")
        p = m[m.match_id.isin(d.game_id) & m.competition.eq(group)].dropna(
            subset=["ht_home", "ht_away", "ft_home", "ft_away"]
        )
        if len(p) < 30:
            raise ValueError("Sparse halves")
        return "correlated goal counts and halves", events.soccer(p, n, rng)[1]
    a, b = events.simulate(s, d, n, seed)
    return {
        "afl": "scoring shots",
        "rugby_union": "tries and conversions",
        "rugby_league": "tries and kicks",
        "baseball": "plate appearances",
        "american_football": "scoring plays",
    }[s], a + b


def total(t):
    return t.v3 if "v7" not in t else t.v4 + t.v6 + t.v7


def crps(sim, actual):
    x = np.sort(sim)
    n = len(x)
    i = np.searchsorted(x, actual)
    acc = np.r_[0, x.cumsum()]
    return (((2 * i - n) * actual + acc[-1] - 2 * acc[i]) / n).mean() - (
        (2 * np.arange(n) - n + 1) * x
    ).sum() / n**2


def main():
    rows = []
    for s in LANES:
        t = history(s)
        prior, test = prior_and_test(t, 2026)
        for group, d in t[prior].groupby("group"):
            held = t[test & t.group.eq(group)]
            if len(d) < 80 or not len(held):
                continue
            y = total(held).to_numpy()
            raw = total(d).to_numpy()
            reason = ""
            try:
                kind, sim = run(s, group, d, 4000, 771)
            except ValueError as exc:
                kind = "empirical totals only"
                reason = str(exc)
                sim = raw
            if not np.isfinite(sim).all() or (sim < 0).any():
                raise ValueError(group)
            rows.append(
                {
                    "sport": s,
                    "group": group,
                    "method": kind,
                    "limitation": reason,
                    "prior": len(d),
                    "games": len(y),
                    "observed": y.mean(),
                    "estimate": sim.mean(),
                    "observed_sd": y.std(),
                    "estimated_sd": sim.std(),
                    "crps": crps(sim, y),
                    "prior_crps": crps(raw, y),
                }
            )
        print(s, len(rows), flush=True)
    df = pd.DataFrame(rows)
    save("simulation_checks", df)
    print(df.method.value_counts())


if __name__ == "__main__":
    main()
