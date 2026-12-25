"""The derived stats of the 23 Dec 2026 retrain read results before the game day only, and invent nothing."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent)]
import derived as D  # noqa: E402

SIDES = [f"Side {c}" for c in "ABCDEF"]


def made(n=240, seed=1):
    """A made-up league (never real data): two matches a day, two innings each."""
    r, out = np.random.default_rng(seed), []
    for i in range(n):
        a, b = r.choice(SIDES, 2, replace=False)
        x, y = int(r.integers(110, 200)), int(r.integers(110, 200))
        y = min(y, x + 1 + int(r.integers(0, 5)))
        for k, (bat, bowl, tot) in enumerate(((a, b, x), (b, a, y)), 1):
            out.append(dict(match_id=f"m{i}", inns=k, fmt="T20", gender="male", comp="Made up League", bat=bat, bowl=bowl, venue=f"Ground {a[-1]}", city=f"City {a[-1]}", day=1000 + i // 2,
                            city_bat=0.5 if k == 1 else 0.0, city_bowl=0.0 if k == 1 else 0.5, y_total=float(tot), valid_total=True, naive_tot=155.0, wkts=6, winner=a if x >= y else b, method="",
                            total=tot, target_runs=np.nan if k == 1 else x + 1, legal_balls=120, source_added=False))
    return pd.DataFrame(out)


def run(t):
    q = np.random.default_rng(5).normal(0, 0.2, (3, len(t)))
    q[1:] += (t.y_total.to_numpy() / 155 - 1)[None, :]
    return D.build(t, q)[0]


def test_a_game_never_sees_its_own_day_or_later():
    t = made()
    base, cut = run(t), 1070
    u, late = t.copy(), t.day >= cut
    u.loc[late, "y_total"] = 60.0
    u.loc[late, "total"] = 60
    u.loc[late, "wkts"] = 10
    u.loc[late, "winner"] = u.loc[late, "bowl"]
    new = run(u)
    assert np.array_equal(base[t.day <= cut], new[t.day <= cut])           # the changed day itself included
    after = np.abs(base[t.day > cut] - new[t.day > cut]).max(0)
    results = [i for i, c in enumerate(D.COLS) if not c.startswith(("load", "moved", "at_home"))]
    assert (after[results] > 0).all()                                      # and the test can see a leak: later days do move


def test_order_inside_a_day_does_not_matter_for_that_day():
    t = made()
    m = pd.Series(range(len(t))).groupby(t.match_id.to_numpy()).transform("first")
    flip = t.assign(o=-m).sort_values(["day", "o", "inns"], kind="stable")
    first = t.day.eq(t.day.min()).to_numpy()
    assert np.array_equal(run(t)[first], np.zeros((first.sum(), len(D.COLS))) + run(flip)[first])


def test_no_history_gives_the_neutral_value():
    x = dict(zip(D.COLS, run(made())[0]))
    assert x.pop("win_bat") == x.pop("win_bowl") == 0.5 and x.pop("at_home") == 0.5
    assert not any(x.values())


def test_groups_are_the_three_of_the_plan():
    assert list(D.GROUPS) == ["G1", "G2", "G3"] and len(D.COLS) == len(set(D.COLS)) == 28
