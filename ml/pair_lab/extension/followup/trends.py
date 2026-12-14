"""Calendar-year summaries and a rolling regulation forecast. No current-game shot input."""

import numpy as np
import pandas as pd
from scipy.stats import poisson

from . import read, save
from .ice import bins


def summarize(g):
    tie = g.home_play.eq(g.away_play)
    g["shot_home_decision"] = g.home_play + (tie & g.winner.eq(1))
    g["shot_away_decision"] = g.away_play + (tie & g.winner.eq(0))
    g["score_revision"] = g.final_home.ne(g.shot_home_decision) | g.final_away.ne(
        g.shot_away_decision
    )
    g["home_win"] = g.final_home.gt(g.final_away)
    g["winner_changed"] = g.home_win.ne(g.winner)
    retained = g[g.score_revision & g.training]
    assert retained.game_id.tolist() == [2019030002] and retained.reg_verified.all()
    assert not (g.winner_changed & g.training).any()
    save(
        "score_revisions",
        g[g.score_revision][
            [
                "game_id",
                "day",
                "home",
                "away",
                "shot_home_decision",
                "shot_away_decision",
                "final_home",
                "final_away",
                "home_win",
                "winner_changed",
                "final_basis",
            ]
        ],
    )
    v = g[
        [
            "game_id",
            "day",
            "game_type",
            "year",
            "season",
            "home",
            "away",
            "final_home",
            "final_away",
            "home_win",
            "score_revision",
            "training",
        ]
    ].copy()
    save("outcomes", v, True)
    a = read("attempts")
    a = bins(a[a.game_id.isin(g.loc[g.training, "game_id"])])
    a["on_target"] = a.event_type.isin(["SHOT", "GOAL"])
    for pid, role in [("shooterPlayerId", "shooters"), ("goalieIdForShot", "goalies")]:
        side = a.event_team_type
        if role == "goalies":
            side = side.map({"home": "away", "away": "home"})
        a["side"] = side
        a["player"] = a[pid].where(a[pid].gt(0)).astype("Int64")
        q = (
            a.groupby(["game_id", "side", "player"], dropna=False)
            .agg(
                attempts=("event_idx", "size"),
                on_target=("on_target", "sum"),
                goals=("goal", "sum"),
                expected=("xGoal", "sum"),
            )
            .reset_index()
        )
        assert q.attempts.sum() == len(a) and q.goals.sum() == a.goal.sum()
        print(role, len(q), q.player.nunique(), q[q.player.isna()].attempts.sum())
        save(role, q, True)
    z = (
        a.groupby(["game_id", "event_team_type"])
        .agg(
            attempts=("event_idx", "size"),
            expected=("xGoal", "sum"),
            on_target=("on_target", "sum"),
            goals=("goal", "sum"),
        )
        .reset_index()
    )
    parts = []
    for side, other in [("home", "away"), ("away", "home")]:
        x = v[["game_id", "day", "year", "game_type", "training"]].assign(
            team=v[side],
            opponent=v[other],
            scored=v["final_" + side],
            conceded=v["final_" + other],
            won=v["final_" + side].gt(v["final_" + other]),
        )
        x = x.merge(
            z[z.event_team_type.eq(side)], how="left", on="game_id", validate="1:1"
        )
        assert x.goals.notna().eq(x.training).all()
        assert (
            x.loc[x.training, "goals"]
            .eq(g.loc[g.training, side + "_reg"].to_numpy())
            .all()
        )
        parts.append(x)
    p = pd.concat(parts)
    t = (
        p.groupby(["year", "game_type", "team"])
        .agg(
            games=("game_id", "size"),
            wins=("won", "sum"),
            points_for=("scored", "sum"),
            points_against=("conceded", "sum"),
            regulation_sample=("training", "sum"),
            unblocked=("attempts", "sum"),
            on_target=("on_target", "sum"),
            goals=("goals", "sum"),
            expected_goals=("expected", "sum"),
        )
        .reset_index()
    )
    t["finishing"] = t.goals / t.unblocked
    t["expected_per_attempt"] = t.expected_goals / t.unblocked
    save("team_years", t)
    return g[g.training]


def rate(history):
    # Pool both venues, with 30 games of shrinkage toward the league-average rate.
    mean = (history.home_reg.mean() + history.away_reg.mean()) / 2
    a = pd.concat(
        [
            pd.DataFrame(
                {
                    "team": history[s],
                    "scored": history[s + "_reg"],
                    "allowed": history[o + "_reg"],
                }
            )
            for s, o in [("home", "away"), ("away", "home")]
        ]
    )
    b = a.groupby("team")[["scored", "allowed"]].sum()
    return (b + 30 * mean).div((a.groupby("team").size() + 30) * mean, axis=0)


def predict(x):
    d = x.copy()
    d["dt"] = pd.to_datetime(d.day.astype(str))
    rows = []
    for day, q in d[d.year.eq(2021)].groupby("dt"):
        a = d[d.dt.lt(day) & d.dt.ge(day - pd.Timedelta(days=365))]
        r = rate(a)
        for k, t in q.groupby("game_type"):
            # Phase-specific scoring environment with regularisation for sparse phases.
            h = a[a.game_type.eq(k)]
            values = {}
            for s, o in [("home", "away"), ("away", "home")]:
                key = s + "_reg"
                avg = (h[key].sum() + 30 * a[key].mean()) / (len(h) + 30)
                values[s] = (
                    avg * t[s].map(r.scored).fillna(1) * t[o].map(r.allowed).fillna(1)
                )
            rows.append(
                t[["day", "game_id", "game_type", "home_reg", "away_reg"]].assign(
                    through=a.day.max(),
                    home_mean=values["home"],
                    away_mean=values["away"],
                )
            )
    out = pd.concat(rows)
    grid = np.arange(51)
    home, away = [
        poisson.pmf(grid, out[s + "_mean"].to_numpy()[:, None])
        for s in ("home", "away")
    ]
    assert np.allclose(home.sum(1), 1) and np.allclose(away.sum(1), 1)
    out["level"] = (home * away).sum(1)
    out["home_p"] = (home * (away.cumsum(1) - away)).sum(1)
    out["away_p"] = (away * (home.cumsum(1) - home)).sum(1)
    label = np.sign(out.home_reg - out.away_reg).to_numpy()[:, None] == np.array(
        [1, 0, -1]
    )
    out["brier"] = ((out[["home_p", "level", "away_p"]].to_numpy() - label) ** 2).sum(1)
    mu = (out.home_mean + out.away_mean).to_numpy()[:, None]
    assert poisson.sf(grid[-1], mu).max() < 1e-10
    out["crps"] = (
        (
            poisson.cdf(grid, mu)
            - ((out.home_reg + out.away_reg).to_numpy()[:, None] <= grid)
        )
        ** 2
    ).sum(1)
    return out


if __name__ == "__main__":
    out = predict(summarize(read("final_schedule")))
    a = read("regulation_trials")
    j = out.merge(
        a[["game_id", "new_brier", "prior_brier", "new_crps", "prior_crps"]],
        on="game_id",
        validate="1:1",
    )
    assert j.through.lt(j.day).all() and len(j) == len(out) == len(a)
    save("rolling", j, True)
    q = (
        j.groupby("game_type")[
            ["brier", "new_brier", "prior_brier", "crps", "new_crps", "prior_crps"]
        ]
        .mean()
        .reset_index()
    )
    print(q.to_string(index=False))
    save("rolling_scores", q)
