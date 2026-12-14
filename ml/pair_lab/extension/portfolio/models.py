"""Out-of-time score and event resampling and historical request sensitivity."""

import json
from itertools import combinations

import numpy as np
import pandas as pd

from ml.pair_lab import trial

from .. import replay
from ..qualification import monitor
from ..recovery.simulation import crps
from ..resolution.recent import distribution
from . import BASE, DATA, OUT, save


def probabilities(t, g):
    ages = (np.datetime64(g.date) - t.date.to_numpy(dtype="datetime64[D]")).astype(int)
    scores = t[["score_a", "score_b"]].to_numpy(dtype=int)
    return scores, *distribution(scores, t.a.to_numpy(), t.b.to_numpy(), ages, g.a, g.b)


def backtest(senior=False):
    rng = np.random.default_rng(1509)
    games = pd.read_csv(BASE / "league.csv.gz").dropna(subset=["path"])
    games = games[games.code.isin([111, 116, 119, 145, 169])].copy()
    if senior:
        premiership = games[games.code.eq(111) & games.year.lt(2021)]
        clubs = set(premiership.a) | set(premiership.b)
        games = games[games.code.eq(119) & games.a.isin(clubs) & games.b.isin(clubs)]
    games["series"] = games.code.astype(str) + " " + games.phase
    games["early"] = games.path.map(
        lambda p: sum(v for t, _, v in json.loads(p) if 0 <= t < 2400)
    )
    baseball = pd.read_csv(BASE / "milb.csv.gz").query("phase=='Regular Season'")
    baseball["series"] = baseball.league.replace(
        {
            "Arizona Complex League": "Arizona League",
            "Florida Complex League": "Gulf Coast League",
        }
    )
    baseball["game"] = baseball.game.astype(str)
    for label, q in pd.concat([games, baseball], ignore_index=True).groupby("series"):
        if senior and label != "119 preseason":
            continue
        t = q[q.year < 2021]
        if len(t) < 2:
            continue
        for g in q[q.year.eq(2021)].itertuples():
            scores, p, ref = probabilities(t, g)
            draws = rng.choice(len(t), 2000, p=p)
            total = scores.sum(axis=1)
            a = scores[:, 0] > scores[:, 1]
            b = g.score_a > g.score_b
            actual = g.score_a + g.score_b
            r = {
                "series": label,
                "game": g.game,
                "date": g.date,
                "through": t.date.max(),
                "n": len(t),
                "sample": t.game.iloc[draws[0]],
                "draw_mean": total[draws].mean(),
                "p": p @ a,
                "brier": (p @ a - b) ** 2,
                "prior_brier": (ref @ a - b) ** 2,
                "crps": crps(total, p, actual),
                "prior_crps": crps(total, ref, actual),
            }
            if pd.notna(g.early):
                z = t.early.to_numpy(dtype=int)
                r.update(
                    first40=crps(z, p, g.early),
                    prior_first40=crps(z, ref, g.early),
                    mean_first40=z[draws].mean(),
                )
            yield r


def sensitivity():
    d = pd.read_csv(DATA / "replay_schedules.csv.gz", dtype={"event": str}).rename(
        columns={"home": "a", "away": "b", "x": "score_a", "y": "score_b"}
    )
    cards = pd.read_csv(OUT / "replayed.csv", dtype={"event": str})
    picks = pd.read_csv(OUT / "replayed_sides.csv")
    joint = pd.read_csv(OUT / "replayed_pairs.csv")
    assert set(cards.event) == {v[1] for v in replay.IDS.values()}
    for key, (league, event, day, a, b) in replay.IDS.items():
        q = d[d.league.eq(league)]
        (g,) = q[q.event.eq(event)].itertuples()
        if (g.date, g.a, g.b) != (day, a, b):
            raise ValueError(key)
        (card,) = cards[cards.event.eq(event)].itertuples()
        t = q[q.date < day]
        t = t[t.score_a.ne(t.score_b)]
        scores, p, _ = probabilities(t, g)
        sides = []
        for v in picks[picks.card_key.eq(card.card_key)].itertuples():
            vals = replay.score(v, scores)
            result = replay.score(v, np.array([[g.score_a, g.score_b]]))[0]
            assert v.grade == (
                "WIN" if result > 0 else "LOSS" if result < 0 else "PUSH"
            )
            sides.append((v.label, v.side, vals > 0, vals == 0, v.grade))
        for (l, x, h, u, s), (m, y, k, v, r) in combinations(sides, 2):
            if l == m:
                continue
            (old,) = joint[
                joint.card_key.eq(card.card_key)
                & joint["first"].eq(l + " " + x)
                & joint.second.eq(m + " " + y)
            ].itertuples()
            assert old.both == int(s == r == "WIN")
            yield {
                "request": key,
                "league": league,
                "event": event,
                "date": day,
                "through": t.date.max(),
                "n": len(t),
                "first": old.first,
                "second": old.second,
                "p_both": p @ (h & k),
                "p_either_push": p @ (u | v),
                "original": old.p_both,
                "both": old.both,
                "eligible_live": False,
            }


def main():
    senior = pd.DataFrame(backtest(senior=True))
    save("premiership_trials", senior)
    paths = pd.DataFrame(backtest())
    save("phase_paths", paths, True)
    summary = (
        paths.groupby("series")
        .agg(
            training=("n", "first"),
            test=("game", "size"),
            brier=("brier", "mean"),
            prior_brier=("prior_brier", "mean"),
            crps=("crps", "mean"),
            prior_crps=("prior_crps", "mean"),
            first40=("first40", "mean"),
            prior_first40=("prior_first40", "mean"),
        )
        .reset_index()
    )
    print(summary.to_string(index=False))
    save("phase_scores", summary)
    r = pd.DataFrame(sensitivity())
    assert (
        len(r) == len(pd.read_csv(OUT / "replayed_pairs.csv"))
        and r.request.nunique() == 6
    )
    save("pair_checks", r)
    trial_rows = pd.DataFrame(monitor(trial.STORE))
    trial_rows["pairs_needed"] = (400 - trial_rows.paired).clip(lower=0)
    trial_rows["weeks_needed"] = (20 - trial_rows.weeks).clip(lower=0)
    print(len(r), trial_rows)
    save("trial_snapshot", trial_rows)


if __name__ == "__main__":
    main()
