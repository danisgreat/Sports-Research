"""tune_elo.ratings gives exactly the features of ../model.py's Ratings."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent)]
import model as M  # noqa: E402
import tune_elo as E  # noqa: E402


def history(n=600):
    r = np.random.default_rng(1)
    a = r.integers(0, 12, n)
    b = (a + r.integers(1, 12, n)) % 12
    day = np.sort(r.integers(737000, 737900, n))
    won, ns = r.integers(0, 2, n), r.integers(2, 4, n)
    st = r.random(n) < .6
    t = pd.DataFrame({"row_id": np.arange(n), "tour": np.where(a % 2 == b % 2, "M", "W"), "pa": [f"p{x}" for x in a], "pb": [f"p{x}" for x in b],
                      "surface": r.choice(["Hard", "Clay", "Grass", ""], n), "level": r.choice(["ITF", "CH", "T", "G"], n), "day_ord": day, "known_ord": day + r.choice([1, 21], n),
                      "a_won": won, "ga": np.where(won == 1, 12, 7), "gb": np.where(won == 1, 7, 12), "nsets": ns, "n_tb": r.integers(0, 2, n), "complete": r.random(n) < .9,
                      "winner_conflict": False})
    for s in "ab":
        t[s + "_svpt"] = np.where(st, r.integers(40, 90, n), np.nan)
        t[s + "_1stWon"], t[s + "_2ndWon"] = np.floor(t[s + "_svpt"] * .4), np.floor(t[s + "_svpt"] * .2)
        t[s + "_SvGms"] = 10.
    return t


def test_same_numbers_as_the_model():
    t = history()
    p = dict(k0=210., shape=.37, blend=.7, kg=430., init_itf=1210., init_ch=1430., init_t=1660., eta_sr=.05, eta_gs=.08)
    X, _ = M.run_online(t, p)
    ix = [M.FEATURES.index(c) for c in E.NAMES]
    assert np.allclose(E.ratings(E.code(t), p, np.ones(len(t), bool)), X[:, ix], atol=1e-9)


def test_vertex_and_steps():
    assert E.vertex(2., 1., 2.) == 0 and E.vertex(1., 1.5, 3.) == -1 and E.vertex(3., 2., 1.) == 1
    assert E.move({"k0": 100., "blend": .5}, "k0", 1)["k0"] == 125 and E.move({"k0": 100., "blend": .5}, "blend", -1)["blend"] == .4
    assert max(E.ERAS["2018-2022"]) == 2017 and max(E.ERAS["2023-2026"]) == 2022
