from collections import Counter, defaultdict

import numpy as np
import pandas as pd
import pytest

from ml.pair_lab.extension.portfolio import (
    balls,
    coverage,
    cricket,
    fixtures,
    league,
    roster,
    weather,
)
from ml.pair_lab.extension.portfolio.intervals import widen
from ml.pair_lab.extension.portfolio.vintages import earlier


def test_no_same_day_calibration():
    a = pd.DataFrame(
        {
            "date": ["2021-02-01"],
            "bucket": ["b"],
            "target": [23],
            "p10": [2],
            "p90": [16],
        }
    )
    with pytest.raises(ValueError):
        widen(a, a)
    b = widen(a, a.assign(date="2021-02-02", target=38))
    assert b.lo.iloc[0] == 0 and b.hi.iloc[0] == 23


def test_clock_and_forecast_revision():
    start = pd.Timestamp("2020-01-10T14:00Z")
    t = pd.DataFrame(
        {
            "valid": [start - pd.Timedelta(hours=k) for k in (7, 3, 0.5)],
            "fx_valid": [start] * 3,
            "product_id": ["a", "b", "c"],
            "ftype": ["Forecast"] * 3,
            "is_tempo": [False] * 3,
            "sknt": [7, 2, 6],
            "fx_valid_end": pd.to_datetime([pd.NaT] * 3, utc=True),
        }
    )
    assert weather.select(t, start).sknt == 2
    assert earlier(t, start).sknt == 7
    t.loc[1, "is_tempo"] = True
    assert weather.select(t, start) is None
    t.loc[1, "is_tempo"] = False
    t.loc[1, "fx_valid_end"] = start
    assert weather.select(t, start) is None


def test_score_reconciliation():
    v = [
        {"homeScore": 4, "gameSeconds": 500},
        {"homeScore": 6, "gameSeconds": 530},
        {"awayScore": 2, "gameSeconds": 600},
    ]
    assert league.scoring(v, [6, 2])[-1] == [600, 1, 2]
    assert league.scoring(v, [6, 3]) is None
    assert league.scoring(v[::-1], [6, 2]) is None


def test_finite_bench():
    with pytest.raises(ValueError):
        roster.budget(np.ones((1, 4)))
    z, v = roster.simulate(
        np.array([1] * 7 + [0]), np.arange(1, 9), 6, np.random.default_rng(8)
    )
    for t in [z, v]:
        assert np.allclose(t.sum(axis=1), 240) and t.max() <= 48 and not t[:, 7].any()
    assert not v[:, 6].any() and np.all(v[:, :6] >= z[:, :6])
    assert roster.simulate(np.ones(5), np.ones(5), 0, np.random.default_rng(1)) is None


def test_extras_and_non_bowler_dismissals():
    d = {"batter": "a", "bowler": "b", "runs": {"batter": 0, "extras": 1, "total": 1}}
    events = [
        dict(d, extras={"wides": 1}),
        dict(d, extras={"byes": 1}, wickets=[{"kind": "run out", "player_out": "a"}]),
    ]
    stats = defaultdict(Counter)
    v = cricket.tally(
        {"overs": [{"deliveries": events}], "penalty_runs": {"pre": 5}}, "club", stats
    )
    assert (v["balls"], v["total"], v["wickets"]) == (1, 7, 1)
    assert stats["club", "a"]["faced"] == 1
    assert stats[None, "b"]["credited"] == 0 and stats[None, "b"]["charged"] == 1


def test_paths_stop_at_ten_wickets():
    pool = defaultdict(lambda: np.array([[0, 1, 1]]))
    r, w = balls.simulate(pool, "demo", np.random.default_rng(9), 10)
    assert np.all(w == 10) and np.all(r == 0)


def test_date_does_not_reinterpret_year_as_day():
    assert fixtures.day("11 March 2021", 2020) is None
    assert fixtures.day("March 11, 2020", 2020) == "2020-03-11"
    assert fixtures.day("Sunday, 17 May", 2020) == "2020-05-17"


def test_unique_replacements():
    s = pd.DataFrame(
        {
            "sport": ["a"] * 4,
            "year": [2020] * 4,
            "rank": [1, 2, 3, 4],
            "now_dated": [True, False, False, False],
            "still_unresolved": [False, True, False, False],
            "substitute_evidence": False,
            "candidate": None,
            "action_now": "check",
        }
    )
    p = pd.DataFrame(
        [{"sport": "a", "year": 2020, "league": "one", "series_source": "evidence"}] * 3
    )
    r, _ = coverage.assign(s, p)
    assert (
        r.proposed.count() == 1
        and r.remaining.sum() == 1
        and r.proposed.iloc[2] == "one"
    )
