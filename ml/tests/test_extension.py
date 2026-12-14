from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from ml.pair_lab.extension import (
    census,
    college,
    ice_time,
    minutes,
    phases,
    plays,
    processes,
    qualification,
    replay,
    weather,
)


def test_exhibition_forfeit_and_placeholder_separation():
    d = pd.DataFrame(
        {
            "league": ["nba", "nba", "nba", "wbb", "mbb", "fbs"],
            "a": ["Team Durant", "USA", "Chicago Bulls", "A", "Hampton", "Home"],
            "b": ["Team LeBron", "World", "Atlanta Hawks", "B", "Morgan State", "Away"],
            "phase": [2] * 6,
            "game_id": [1, 2, 3, 4, 400992789, 6],
            "sport": ["Basketball"] * 5 + ["American football"],
            "score_a": [150, 124, 101, 0, 2, 7],
            "score_b": [170, 155, 100, 0, 0, 0],
        }
    )
    active, unresolved = college.clean_schedule(d)
    assert unresolved.game_id.tolist() == [4]
    assert active[active.eligible_scoring].game_id.tolist() == [3, 6]
    assert active.phase.iloc[:2].tolist() == ["all_star", "rising_stars"]


def test_overtime_rounding():
    assert minutes.valid_budgets(
        pd.Series([240, 265, 290, 315, 339.9, 280, 225])
    ).tolist() == [True] * 5 + [False, False]


def test_drive_alignment_stays_with_team_and_game():
    t = pd.DataFrame(
        {
            "game_id": [1, 1, 1, 2, 2, 2],
            "home": [True, False, True, False, True, True],
            "outcome": ["FG", "PUNT", "TD", "PUNT", "TD", "TD"],
        }
    )
    raw = pd.Series([0, 3, 0, 7, 0, 7])
    aligned = plays.assign_delayed_scores(t, raw, True)
    assert aligned.tolist() == [3, 0, 0, 7, 0, 7]


def test_skater_substitution_preserves_position_budgets():
    q = pd.DataFrame(
        {
            "game": [1] * 4,
            "team": ["NYR"] * 4,
            "defender": [1, 1, 0, 0],
            "budget": [40, 40, 22, 22],
            "recent": [20, 20, 12, 10],
            "p_active": [1.0, 1.0, 1.0, 1.0],
            "conditional": [24, 16, 12, 10],
            "rate": [0.01] * 4,
        }
    )
    d = ice_time.scenarios(q)
    np.testing.assert_allclose(d.replacement, [0, 40, 12, 10])
    assert d.removed.sum() == 1


def test_replay_reproducible_separate_leagues():
    d = pd.DataFrame(
        {
            "home": ["a", "b"] * 4,
            "away": ["b", "a"] * 4,
            "x": [1, 2, 3, 4] * 2,
            "y": [3, 1, 1, 2] * 2,
        }
    )
    for hockey in [True, False]:
        sim, na, nb = replay.model(d, "a", "b", hockey, n=250)
        assert na == nb == 8 and (sim[:, 0] != sim[:, 1]).all()
        assert (sim == replay.model(d, "a", "b", hockey, n=250)[0]).all()
    with pytest.raises(ValueError):
        replay.model(d, "c", "a", True)


def test_census():
    d = pd.DataFrame({"a": ["A", "B"], "b": ["B", "A"]})
    assert census.round_robin(d, 2)
    assert not census.round_robin(pd.concat([d, d]), 2)
    assert not census.round_robin(d, 3)
    assert not census.round_robin(d.assign(a="B"), 2)


def test_replacements_preserve_budget():
    rng = np.random.default_rng(334)
    for n in range(6, 21):
        w = rng.lognormal(2, 4, n)
        banned = np.arange(n) == 1
        x = minutes.allocate(w, banned)
        assert x[1] == 0 and x.sum() == pytest.approx(240) and x.max() <= 48
        assert (x >= 0).all()
    assert np.isnan(
        minutes.allocate(np.ones(5), np.array([True, False, False, False, False]))
    ).all()


def test_weather_rejects_wrong_run():
    raw = b"runtime,ftime,station,model,tmp,wsp\n2019-12-01,2019-12-02,KDEN,GFS,43,8\n"
    with pytest.raises(ValueError):
        weather.parse((pd.Timestamp("2020-12-01", tz="UTC"), "GFS", "url"), raw)
    assert (
        weather.parse((pd.Timestamp("2019-12-01", tz="UTC"), "GFS", "url"), raw)[0][
            "tmp"
        ]
        == 43
    )


def test_drive_reconciliation_and_return_scores():
    d = pd.DataFrame(
        {
            "game_id": [1, 1, 2, 2],
            "home": [True, False, True, False],
            "points": [3, 0, 3, 7],
            "defense": [0, 7, 0, 0],
        }
    )
    s = pd.DataFrame(
        {
            "game_id": [1, 2],
            "date": ["2020-10-01"] * 2,
            "score_a": [10, 3],
            "score_b": [0, 6],
        }
    )
    valid = plays.reconcile(d, s)
    assert valid.game_id.tolist() == [1, 1]
    x = plays.simulate(valid, 50, 2)
    assert (x[0] == 0).all() and (x[1] == 10).all()


def test_phase_pairs_and_crps():
    t = pd.DataFrame({"score_a": [1, 2, 1], "score_b": [2, 3, 2]})
    v, p = phases.fit(t)
    np.testing.assert_allclose(p, [2 / 3, 1 / 3])
    assert v.tolist() == [[1, 2], [2, 3]]
    assert processes.crps(np.array([0, 2]), np.array([1])) == pytest.approx(0.5)
    with pytest.raises(ValueError):
        phases.fit(t.iloc[:0])


def test_exact_sides():
    xy = np.array([[3, 4], [0, 2], [5, 4]])
    for family, side, line, expected in [
        ("TOTAL", "UNDER", 7.5, [True, True, False]),
        ("HANDICAP", "HOME", 1.5, [True, False, True]),
        ("WINNER", "AWAY", np.nan, [True, True, False]),
    ]:
        p = SimpleNamespace(family=family, side=side, line=line)
        assert (replay.score(p, xy) > 0).tolist() == expected


def test_shadow_only_and_minimum():
    a = {"policy": "adaptive", "p": 1.0, "hit": 1, "brier": 0.0}
    b = {"policy": "release", "p": 0.5, "hit": 0, "brier": 0.25}
    events = [(str(i // 20), [a, b]) for i in range(400)]
    assert qualification.evaluate(events[:-1])["status"] == "INSUFFICIENT"
    assert qualification.evaluate(events + [("20", None)])["status"] == "INSUFFICIENT"
    assert qualification.evaluate(events)["status"] == "REVIEW_CANDIDATE"
    assert qualification.evaluate(events)["promotion"] == "MANUAL_ONLY"
    assert qualification.evaluate([("1", [dict(a, hit=None), b])])["void"] == 1
    assert qualification.evaluate([])["paired"] == 0
    with pytest.raises(ValueError):
        qualification.evaluate([("1", [a, a, b])])
    with pytest.raises(ValueError):
        qualification.evaluate([("1", [dict(a, p=3), b])])
