"""Structural simulations at league-average strength. Never use as supplied-line forecasts."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar

from ml.sim import baseball, tennis
from ml.sport_models.data import BULK, PRIVATE

from .history import history, prior_and_test

GROUPS = {
    "basketball": "Basketball/NBA",
    "american_football": "American Football/NFL",
    "ice_hockey": "Ice Hockey/NHL",
    "afl": "Australian Football/AFL",
    "rugby_league": "Rugby League/NRL",
    "rugby_union": "Rugby Union/Premiership",
    "baseball": "Baseball/MLB",
    "soccer": "Soccer/Premier League",
    "tennis": "Tennis/ATP Tour|3|Hard",
    "cricket": "Cricket/IPL",
}


def team_rows(d, t):
    t = t[t.competition.eq(d.group.iloc[0])]
    keys = ["game_id", "team", "opponent"]
    t = t.drop_duplicates(keys, keep=False)
    sides = []
    for a, b in [("a", "b"), ("b", "a")]:
        sides.append(
            d[["game_id", a, b]]
            .rename(columns={a: "team", b: "opponent"})
            .merge(t, on=keys, validate="1:1")
            .set_index("game_id")
        )
    ids = sides[0].index.intersection(sides[1].index)
    if len(ids) < 30:
        raise ValueError("Insufficient verified pairs")
    return pd.concat([s.loc[ids] for s in sides])


def pair_sample(p, n, rng):
    m = len(p) // 2
    ix = rng.integers(m, size=n)
    return p.iloc[np.r_[ix, ix + m]]


def basket(p, n, rng):
    # Replay joint opportunity counts and independently convert each shot class.
    draws = pair_sample(p, n, rng)

    def period(rows):
        total = 0
        for label, value in [("ft", 1), ("fg2", 2), ("fg3", 3)]:
            attempts = rows[label + "a"].to_numpy(int)
            prob = p[label + "m"].sum() / p[label + "a"].sum()
            total += value * rng.binomial(attempts, prob)
        return total.reshape(2, -1)

    scores = period(draws)
    for _ in range(20):
        tied = scores[0] == scores[1]
        if not tied.any():
            return scores
        # Five extra minutes with shot volumes proportional to regulation.
        extra = pair_sample(p, int(tied.sum()), rng).copy()
        for f in ["fta", "fg2a", "fg3a"]:
            extra[f] = rng.poisson(extra[f].to_numpy() * 5 / 48)
        scores[:, tied] += period(extra)
    raise ValueError("Overtime did not resolve")


def soccer(matches, n, rng):
    # Dixon-Coles correction on 0-0, 0-1, 1-0, 1-1 followed by a split into halves.
    h, a = matches.ft_home.mean(), matches.ft_away.mean()
    counts = np.array(
        [
            ((matches.ft_home == i) & (matches.ft_away == j)).sum()
            for i in (0, 1)
            for j in (0, 1)
        ]
    )
    slopes = np.array([-h * a, h, a, -1])
    rho = minimize_scalar(
        lambda r: -counts @ np.log1p(slopes * r),
        bounds=(-0.99 / max(h, a), 0.99 / max(h * a, 1)),
        method="bounded",
    ).x
    kept = []
    need = n
    while need:
        x = rng.poisson(np.array([h, a]), size=(2 * need, 2))
        low = x.max(axis=1) <= 1
        factor = np.ones(len(x))
        factor[low] += rho * slopes[x[low, 0] * 2 + x[low, 1]]
        accept = x[rng.random(len(x)) * max(1, max(1 + rho * slopes)) < factor][:need]
        kept.append(accept)
        need -= len(accept)
    goals = np.vstack(kept)
    fractions = np.array(
        [
            matches.ht_home.sum() / matches.ft_home.sum(),
            matches.ht_away.sum() / matches.ft_away.sum(),
        ]
    )
    first = rng.binomial(goals, fractions)
    return first.sum(axis=1), goals.sum(axis=1)


def overs(t, n, rng):
    runs = np.zeros(n, int)
    lost = np.zeros(n, int)
    for i in range(1, 21):
        subset = t[t.over.eq(i)]
        if subset.empty:
            raise ValueError("Missing over")
        before = subset.wickets_end - subset.wickets
        state = lost.copy()
        for lo, hi in [(0, 2), (3, 5), (6, 9)]:
            mask = (state >= lo) & (state <= hi)
            if not mask.any():
                continue
            exact = subset[before.between(lo, hi)]
            if len(exact) < 12:
                exact = subset
            # Require an over that does not exceed ten wickets. Partial overs
            # are eligible only if they complete the sampled innings.
            for w in np.unique(state[mask]):
                use = mask & (state == w)
                allowed = exact[
                    (exact.wickets + w <= 10)
                    & ((exact.legal_balls == 6) | (exact.wickets + w == 10))
                ]
                if allowed.empty:
                    raise ValueError("No supported wicket state")
                sample = allowed.iloc[rng.integers(len(allowed), size=use.sum())]
                runs[use] += sample.runs.to_numpy(int)
                lost[use] += sample.wickets.to_numpy(int)
        if i == 6:
            early = runs.copy()
    return early, runs


def simulate(s, d, n, seed):
    rng = np.random.default_rng(seed)
    path = BULK / s / "v30.1"

    def read(name):
        return pd.read_csv(
            path / (name + ".csv"),
            dtype={"game_id": str, "match_id": str},
            low_memory=False,
        )

    if s == "basketball":
        t = read("TEAM_GAME_STATS_NBA")
        p = team_rows(d, t[t.minutes.eq(48)])
        home, away = basket(p, n, rng)
    elif s == "soccer":
        t = read("MATCHES")
        return soccer(t[t.match_id.isin(d.game_id)], n, rng)
    elif s == "tennis":
        t = read("MATCH_STATS")
        t = t[
            t.competition.eq("Tennis/ATP (charted)")
            & t.surface.eq("Hard")
            & t.best_of.eq(3)
            & t.match_date.lt("2026-01-01")
        ].dropna(subset=["first_won", "second_won", "serve_pts"])
        p = (t.first_won + t.second_won).sum() / t.serve_pts.sum()
        table = tennis.match(p, p)["games_grid"]
        return np.unravel_index(
            rng.choice(table.size, size=n, p=table.ravel()), table.shape
        )
    elif s == "cricket":
        t = read("OVERS_IPL")
        return overs(t[t.match_id.isin(d.game_id) & t.innings.eq(1)], n, rng)
    elif s == "baseball":
        f = PRIVATE / "history_2015_2021/tables/MLB_BATTING.csv"
        t = pd.read_csv(f, low_memory=False)
        total = t.loc[
            t.stattype.eq("value") & t.gametype.eq("regular"),
            ["b_pa", "b_h", "b_d", "b_t", "b_hr", "b_w", "b_hbp"],
        ].sum()
        a, h, b, c, r, w, hbp = total
        probs = np.array([a - h - w - hbp, w + hbp, h - b - c - r, b, c, r]) / a
        env = baseball.Environment(probs=tuple(probs))
        sim = baseball.simulate_game(env, env, n, seed, card=False)
        return sim["home"], sim["away"]
    elif s == "ice_hockey":
        t = read("GAMES")
        p = t[t.competition.eq(GROUPS[s]) & t.game_id.isin(d.game_id)]
        scores = np.zeros((2, n), int)
        for i in range(1, 4):
            for side, name in enumerate(["home", "away"]):
                scores[side] += rng.poisson(p[f"p{i}_{name}"].mean(), n)
        home, away = scores
        ties = p[p.home_reg == p.away_reg]
        tied = home == away
        wins = rng.random(n) < (ties.home_score > ties.away_score).mean()
        home += tied & wins
        away += tied & ~wins
    elif s == "afl":
        t = pd.read_csv(
            PRIVATE / "afl/derived/AFL_TEAM_GAME.csv", dtype={"game_id": str}
        )
        p = team_rows(d, t.dropna(subset=["scoring_shots", "points"]))
        shots = pair_sample(p, n, rng).scoring_shots.to_numpy(int)
        prob = (p.points - p.scoring_shots).sum() / (5 * p.scoring_shots.sum())
        home, away = (shots + 5 * rng.binomial(shots, prob)).reshape(2, n)
    elif s == "american_football":
        t = read("SCORING_PLAYS")
        t = t[t.game_id.isin(d.game_id)].sort_values(["game_id", "seq"]).copy()
        score = (
            t.score_after.str.extract(r"(\d+)\D+(\d+)$")
            .astype(float)
            .sum(axis=1, min_count=2)
        )
        marks = score - score.groupby(t.game_id).shift(fill_value=0)
        totals = d.set_index("game_id").v3
        valid = marks.isin([2, 3, 6, 7, 8]).groupby(t.game_id).all() & score.groupby(
            t.game_id
        ).last().eq(totals)
        t = t[t.game_id.isin(valid.index[valid])]
        if t.game_id.nunique() < 30:
            raise ValueError("Incomplete scoring play histories")
        counts = t.groupby(["game_id", "team"]).size()
        pairs = d[d.game_id.isin(t.game_id)]
        shots = np.array(
            [
                [counts.get((r.game_id, r.a), 0), counts.get((r.game_id, r.b), 0)]
                for r in pairs.itertuples()
            ]
        )
        size = shots[rng.integers(len(shots), size=n)].T.ravel()
        events = rng.choice(marks.loc[t.index].to_numpy(int), size=size.sum())
        home, away = np.diff(
            np.r_[0, np.cumsum(events)][np.r_[0, size.cumsum()]]
        ).reshape(2, n)
    else:
        t = read("TEAM_GAME_STATS")
        if s == "rugby_league":
            t = t[
                t.goal_attempts.ge(t.goals)
                & t.points.eq(
                    4 * t.tries
                    + 2 * t.goals
                    + t.field_goals
                    + 2 * t.two_point_field_goals
                    + 4 * t.penalty_tries
                )
            ]
        p = team_rows(d, t[t.scoring_reconciles.eq("Y")])
        draws = pair_sample(p, n, rng)
        tries = draws.tries.to_numpy(int)
        if s == "rugby_union":
            conv = rng.binomial(tries, p.conversions.sum() / p.tries.sum())
            score = (
                5 * tries
                + 2 * conv
                + 7 * draws.penalty_tries.fillna(0).to_numpy(int)
                + 3 * (draws.penalty_goals + draws.drop_goals).to_numpy(int)
            )
        else:
            made = rng.binomial(
                draws.goal_attempts.to_numpy(int), p.goals.sum() / p.goal_attempts.sum()
            )
            score = (
                4 * tries
                + 2 * made
                + draws.field_goals.to_numpy(int)
                + 2 * draws.two_point_field_goals.to_numpy(int)
                + 4 * draws.penalty_tries.to_numpy(int)
            )
        home, away = score.reshape(2, n)
    return home, away


def run(out, n=20000, seed=771):
    report = []
    for sport, group in GROUPS.items():
        rows = history(sport)
        d = rows.loc[rows.group.eq(group)]
        prior, test = prior_and_test(d, 2026)
        left, right = simulate(sport, d[prior], n, seed)
        if np.any(left < 0) or np.any(right < 0):
            raise ValueError("Negative score")
        sim = right if sport in ("cricket", "soccer") else left + right
        if sport in ("cricket", "soccer") and np.any(left > right):
            raise ValueError("Reversed periods")
        actual = (
            d.loc[test, "v3"]
            if sport != "cricket"
            else d.loc[test, ["v4", "v6", "v7"]].sum(axis=1)
        )
        report.append(
            {
                "sport": sport,
                "group": group,
                "draws": n,
                "seed": seed,
                "games": len(actual),
                "observed_mean": actual.mean(),
                "sim_mean": sim.mean(),
                "observed_sd": actual.std(),
                "sim_sd": sim.std(),
                "mc_se": sim.std() / np.sqrt(n),
            }
        )
        print(sport, report[-1]["sim_mean"], flush=True)
    pd.DataFrame(report).to_csv(out / "events.csv", index=False, mode="x")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    args = p.parse_args()
    run(args.out)
