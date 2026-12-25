"""derived.py: only earlier known results count, sides are symmetrical; folds_free.sample draws the rows the served recipe drew."""
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent)]
import derived as V  # noqa: E402
import folds_free as FF  # noqa: E402
import free_core as C  # noqa: E402


def data(n=400):
    r = np.random.default_rng(3)
    a = r.integers(0, 10, n)
    b = (a + r.integers(1, 10, n)) % 10
    town = r.choice(["Trnava", "Antalya", "Vic"], n)
    day, won = np.sort(r.integers(738000, 738600, n)), r.integers(0, 2, n)
    t = pd.DataFrame({"row_id": np.arange(n), "tour": "W", "pa": [f"p{x}" for x in a], "pb": [f"p{x}" for x in b], "tourney_name": ["W15 " + x + " 2" for x in town],
                      "tourney_id": ["2026-W-ITF-" + {"Trnava": "SVK", "Antalya": "TUR", "Vic": "ESP"}[x] + "-2026-001" for x in town], "surface": "Clay", "level": "ITF",
                      "day_ord": day, "known_ord": day + r.choice([1, 21], n), "ga": np.where(won, 12, r.integers(3, 9, n)), "gb": np.where(won, r.integers(3, 9, n), 12),
                      "nsets": 2, "n_tb": r.integers(0, 2, n), "complete": True, "winner_conflict": False})
    for s in "ab":
        t[s + "_svpt"], t[s + "_1stWon"], t[s + "_2ndWon"] = 60., r.integers(20, 30, n).astype(float), r.integers(5, 12, n).astype(float)
    f = pd.DataFrame({"gelo_diff": r.normal(0, 80, n), "ctx_gps": 9.6, "ctx_tbr": .15, "ctx_sv": .56, "gps_sum": r.normal(0, .2, n), "tbr_sum": 0., "sr_sum": r.normal(0, .1, n)})
    return t, f, {"W|p1": "SVK", "W|p2": "TUR"}


def test_only_known_results_count():
    t, f, nat = data()
    X, _ = V.online(t, f, nat)
    d = int(t.day_ord.iloc[250])
    late = (t.day_ord >= d).to_numpy() | (t.known_ord > d).to_numpy()  # played or known only after the day begins
    u = t.copy()
    u.loc[late, ["ga", "gb"]] = u.loc[late, ["gb", "ga"]].to_numpy()
    u.loc[late, "n_tb"] = 5
    Y, _ = V.online(u, f, nat)
    same = (t.day_ord <= d).to_numpy()
    assert np.array_equal(X[same], Y[same]) and not np.array_equal(X[~same], Y[~same])
    assert (np.abs(X[same]).sum(0) > 0).all()


def test_sides():
    t, f, nat = data()
    X, _ = V.online(t, f, nat)
    u = t.rename(columns={"pa": "pb", "pb": "pa", "ga": "gb", "gb": "ga", **{f"{x}_{c}": f"{y}_{c}" for x, y in ("ab", "ba") for c in ("svpt", "1stWon", "2ndWon")}})
    Y, _ = V.online(u, f.assign(gelo_diff=-f.gelo_diff), nat)
    assert np.allclose(X, Y * np.array([1, 1, 1, -1, -1, -1, -1, 1]), atol=1e-5)


def test_first_match_is_zero_and_town_names():
    t, f, nat = data(3)
    X, _ = V.online(t, f, nat)
    assert (X[0, [0, 1, 2, 4, 5, 6, 7]] == 0).all()
    assert V.venue("W75 Trnava 3") == V.venue("W15 Trnava") == "trnava"


def test_sample_is_the_old_one():
    r = np.random.default_rng(5)
    n = 5000
    day = np.sort(r.integers(date(2015, 1, 1).toordinal(), date(2024, 1, 1).toordinal(), n))
    f = pd.DataFrame({"usable": r.random(n) < .9, "day_ord": day, "known_ord": day + 21, "best_of": r.choice([3, 5], n, p=[.9, .1])})
    start = date(2023, 1, 1).toordinal()
    tr = np.flatnonzero(f.usable & (f.known_ord <= start) & (f.day_ord >= date(2019, 1, 1).toordinal()))
    old = np.sort(np.random.default_rng(9).choice(tr, 1000, replace=False))
    assert np.array_equal(FF.sample(f, FF.SPECS["C5"], start, 4, 1000, np.random.default_rng(9)), old)
    new = FF.sample(f, FF.SPECS["D3"], start, 4, 1000, np.random.default_rng(9))
    b5 = f.index[f.usable & (f.known_ord <= start) & (f.best_of == 5) & (f.day_ord >= date(2015, 1, 1).toordinal())]
    assert set(old) <= set(new) and set(b5) <= set(new) and (f.known_ord.iloc[new] <= start).all()


def test_new_columns_need_their_variant():
    n = 4
    f = {k: np.zeros(n) for k in ["elo_diff", "gelo_diff", "elo_all_diff", "sr_diff", "sr_sum", "gps_sum", "tbr_sum", "ln_n_a", "ln_n_b", "ln_nst_a", "ln_nst_b", "ln_ns_a", "ln_ns_b",
                                  "rest_a", "rest_b", "rank_known", "gbm_m", "gbm_t", "a_rank", "b_rank", "a_age", "b_age", "W", "lg", "surf", *V.COLS]}
    f.update({f"{s}_{c}": np.zeros(n) for s in "ab" for c in C.EXT + C.SCHED}, bo5=np.array([0, 1, 0, 1.]))
    base = [list(x) for x in C.designs(f, FF.SPECS["C5"])]
    for v in ("D1", "D2", "D3"):
        got = [list(x) for x in C.designs(f, FF.SPECS[v])]
        assert all(g[:len(b)] == b for g, b in zip(got, base)) and sum(map(len, got)) > sum(map(len, base))
