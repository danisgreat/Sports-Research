"""score_20261223.py: no match after 15 December 2026 can be scored; the same match is found in two tables by its content."""
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent)]
import score_20261223 as S  # noqa: E402

END = date(2026, 12, 15).toordinal()


def test_the_limit_is_15_december():
    f = pd.DataFrame({"day_ord": [END - 400, END, END + 1]}, index=[1, 2, 3])
    assert S.LAST_DAY == END and S.in_period(f) == {1, 2} and S.in_period(f, END) == {2}
    S.no_late(f, {1, 2})
    for bad in ({1, 3}, {2, 99}):
        with pytest.raises(ValueError):
            S.no_late(f, bad)


def test_run_refuses_late_rows():
    f = pd.DataFrame({"day_ord": [END + 1], "ga": [12], "gb": [6], "a_won": [1], "best_of": [3]}, index=[7])
    with pytest.raises(ValueError):
        S.run({}, ["old", "new"], f, {7}, (2023, 2026), "all")


def test_same_match_under_a_new_number(tmp_path):
    c = ["row_id", "tour", "pa", "pb", "a_won", "sets_str"]
    a = pd.DataFrame([[1, "W", "ann", "bea", 1, "6-1 6-1"], [10_000_001, "W", "cat old", "dee", 0, "6-4 6-4"], [20_000_005, "W", "eve", "fay", 1, "6-0 6-0"]], columns=c)
    b = pd.DataFrame([[1, "W", "ann", "bea", 1, "6-1 6-1"], [15_000_000, "W", "dee", "cat", 1, "6-4 6-4"], [20_000_005, "W", "gia", "hal", 1, "7-5 7-5"]], columns=c)
    for n, t in (("a", a), ("b", b)):
        (tmp_path / n).mkdir()
        t.to_parquet(tmp_path / n / "table.parquet")
        pd.DataFrame({"tour": ["W"], "alias": ["cat old"], "key": ["cat"]}).to_csv(tmp_path / n / "alias.csv", index=False)
    day = lambda t: pd.DataFrame({"day_ord": [END - 9] * len(t)}, index=t.row_id)  # noqa: E731
    same = S.same_rows(tmp_path / "a", tmp_path / "b", day(a), day(b))
    assert same == {1: (1, False), 15_000_000: (10_000_001, True)}
    m = np.array([[.9, .6, .2]] * 3)
    z = S.carry({"row_id": b.row_id.to_numpy(), "m": m, "w": np.array([.7, .7, .7]), "t": m}, same)
    assert list(z["row_id"]) == [1, 10_000_001] and np.allclose(z["m"], [[.9, .6, .2], [.8, .4, .1]]) and np.allclose(z["w"], [.7, .3])
