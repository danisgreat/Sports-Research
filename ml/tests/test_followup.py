"""Deterministic tests without any private cache or external requests."""

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from ml.pair_lab.extension.followup import (
    correct,
    decisions,
    grid,
    ice,
    people,
    special,
    status,
)


def test_rolling_cutoff_and_unseen_club():
    from ml.pair_lab.extension.followup.trends import predict

    d = pd.DataFrame(
        {
            "game_id": [1, 2, 3],
            "day": [20201230, 20210102, 20210102],
            "year": [2020, 2021, 2021],
            "game_type": ["REG"] * 3,
            "home": ["A", "A", "X"],
            "away": ["B", "X", "B"],
            "home_reg": [2, 4, 1],
            "away_reg": [1, 2, 3],
        }
    )
    first = predict(d)
    d.loc[1, "away_reg"] = 9
    second = predict(d)
    assert (first.through == 20201230).all()
    assert np.allclose(
        first[["home_mean", "away_mean"]], second[["home_mean", "away_mean"]]
    )
    assert np.allclose(first.home_p + first.away_p + first.level, 1)


def test_reversal_and_conflict():
    new = pd.DataFrame(special.fixtures())
    old = pd.DataFrame(
        [
            {
                "date": "2021-05-21",
                "home": "MEM",
                "away": "GSW",
                "score_a_x": 117,
                "score_a_y": 117,
                "score_b_x": 112,
                "score_b_y": 112,
                "game_id_x": "a",
                "game_id_y": "b",
            }
        ]
    )
    row = special.reconcile(new, old).iloc[-1]
    assert row.home == "GSW" and row.score_a_y == 112 and row.points_b == 117
    old.loc[0, "score_a_x"] = 112
    with pytest.raises(ValueError, match="conflicting"):
        special.reconcile(new, old)


def test_status_cutoff_and_opportunity():
    trial = pd.DataFrame(
        [
            {
                "team": "A",
                "day": f"2021-01-0{i}",
                "game": i,
                "pid": p,
                "expected_pa": 4.0,
                "actual": int(i == 2),
            }
            for i in [1, 2, 3]
            for p in [1, 2]
        ]
    )
    moves = pd.DataFrame(
        [
            {
                "team": "A",
                "pid": 1,
                "transaction": 1,
                "dated": "2021-01-01",
                "effective": "2021-01-01",
                "detail": "10-day injured list",
                "action": "placed",
                "uncertain_date": False,
            }
        ]
    )
    j = status.adjust(trial, moves)
    assert j[j.pid.eq(1)].recent_placement.tolist() == [False, True, False]
    assert np.allclose(j.groupby("game").adjusted.sum(), 8)
    j = status.adjust(trial, pd.concat([moves, moves.assign(transaction=2)]))
    assert not j.recent_placement.any()
    assert not status.adjust(
        trial, moves.assign(uncertain_date=True)
    ).recent_placement.any()


def test_period_clock_and_shots():
    x = pd.DataFrame(
        {
            "game_id": [1] * 5,
            "period": [1, 1, 1, 3, 4],
            "period_seconds": [0, 300, 1200, 1200, 0],
            "event_idx": range(5),
            "event_type": ["GOAL"] * 5,
            "event_team_type": ["home"] * 5,
            "shot_distance": [1, 4, 11, 22, 7],
        }
    )
    t = ice.bins(x)
    assert t.slot.tolist() == [0, 1, 3, 11]
    assert np.array_equal(
        ice.score(t, np.random.default_rng(19), 5), np.tile([4, 0], (5, 1))
    )
    x.loc[0, "period_seconds"] = 1201
    with pytest.raises(AssertionError):
        ice.bins(x)


def test_ot():
    x = pd.DataFrame(
        [
            {
                "ot": "0:0",
                "so": "1:0",
                "h_reg": 2.0,
                "a_reg": 2.0,
                "home_mp": 2.0,
                "away_mp": 2.0,
                "home_play": 2.0,
                "away_play": 2.0,
                "period_ok": True,
                "winner": 1,
                "alias": False,
                "training": True,
            }
        ]
    )
    r = correct.resolve(x).iloc[0]
    assert r.final_home == 3 and r.final_away == 2 and r.h_reg == 2
    with pytest.raises(AssertionError):
        correct.resolve(x.assign(ot="1:0"))


def test_club_order():
    cells = ["January 21", "Chicago Blackhawks", "3–2", "Pittsburgh Penguins"]
    assert decisions.parse(cells, "January 21", "PIT", "CHI") == (2, 3)
    assert decisions.parse(cells, "January 20", "PIT", "CHI") is None
    assert decisions.parse(cells, "January 21", "CHI", "PIT") is None


def test_site_index():
    t, u, v = grid.paths(SimpleNamespace(gameday="2019-12-13", i=150, j=449))
    assert "20191213" in t and u.endswith("UGRD/0.1.2") and v.endswith("VGRD/0.1.2")


def test_season_does_not_supply_missing_dates():
    r, h = (
        people.extract(b"""<table class="infobox"><tr><th>Coach</th><td>A<br>B</td></tr></table>
    <table><tr><th>Player</th><th>Injury</th><th>Date</th><th>Returned</th></tr>
    <tr><td>K</td><td>leg</td><td>January 2</td><td>January 5</td></tr>
    <tr><td>X</td><td>leg</td><td>January 2, 2016</td><td>January 1, 2016</td></tr></table>""")
    )
    assert r["coach"] == "A B" and len(h) == 1 and pd.isna(h[0]["returned"])
