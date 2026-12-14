"""Contracts for forecasting, rolling training and private prospective evaluation."""

from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")
from ml.pair_lab import (
    actual,
    adaptive,
    context,
    events,
    nfl,
    policy,
    projections,
    selection,
    trial,
)
from ml.pair_lab.conditional import ConditionalPool
from ml.sport_models.__main__ import pair_rows


def forecasts():
    rng = np.random.default_rng(7)
    h, a = rng.poisson([4, 3], size=(140, 2)).T
    pool = ConditionalPool(
        "baseball",
        np.column_stack(
            [rng.normal(1, 2, 140), rng.normal(7, 1, 140), h - a, h + a, h > a]
        ),
    )
    contracts = pair_rows("baseball", -1, 7)
    return pool, contracts, np.ones(6) / 6


def test_all_pairs_joint_dependence_and_scenario_mixture():
    pool, rows, w = forecasts()
    result = policy.evaluate(
        pool,
        [0, 7],
        w,
        rows,
        scenarios=[
            {"probability": 0.5, "shift": [-2, 0]},
            {"probability": 0.5, "shift": [2, 0]},
        ],
    )
    assert result["decision"] == "PASS"
    assert len(result["candidates"]) == 4
    mixture = (pool.predict([-2, 7], w) + pool.predict([2, 7], w)) / 2
    np.testing.assert_allclose(result["scenario_means"], mixture @ pool.values)
    for c in result["candidates"]:
        mat = np.array(c["matrix_loss_push_win"])
        assert mat.sum() == pytest.approx(1)
        assert mat[2, 2] == pytest.approx(c["both_win"])
        assert c["both_win"] == pytest.approx(
            c["dependence"] + np.prod(c["marginal_win"])
        )
    assert sum(c["both_win"] for c in result["candidates"]) + result["candidates"][0][
        "any_push"
    ] == pytest.approx(1)
    for scenarios in [
        [{"probability": -1, "shift": [1, 2]}],
        [{"probability": 1, "shift": [np.nan, 1]}],
    ]:
        with pytest.raises(ValueError):
            policy.evaluate(pool, [0, 7], w, rows, scenarios=scenarios)


def test_delayed_dynamic_updates():
    d = pd.DataFrame(
        {"a": "a", "b": "b", "group": "lg", "day": [1, 2, 3, 4], "known": [3, 4, 5, 6]}
    )
    x = np.zeros((4, 2))
    result = adaptive.dynamic("basketball", d, x, x + 1)
    assert np.all(result[:2] == 0)
    assert np.all(result[2, 0] > 0)
    np.testing.assert_array_equal(
        adaptive.dynamic(
            "basketball", d, x, np.array([[1, 1], [1, 1], [99, 99], [99, 99]])
        ),
        result,
    )


def test_projection_partial_pooling_and_weights():
    rng = np.random.default_rng(9)
    y = rng.random((200, 2))
    x = np.stack([y + 5, y, y + 1, y + 2], axis=2)
    weights = projections.mix(
        "soccer", np.array(["test"] * 199 + ["small"]), x, y, np.ones(200, bool)
    )
    assert set(weights) == {"test", "_pooled"}
    for value in weights.values():
        assert sum(value) == pytest.approx(1)
        assert max(value) == value[1]


def test_calibrate_no_future_results():
    d = pd.DataFrame(
        [
            {
                "p": 0.2 + i / 100,
                "day": i,
                "known": i + 2,
                "policy": "x",
                "hit": i % 2,
                "event": str(i),
                "card_key": str(i),
                "sport": "soccer",
            }
            for i in range(15)
        ]
    )
    result = actual.calibrations(d)
    assert result.train.min() == 10
    assert result.card_key.astype(int).min() == 11
    assert set(result.method) == set(actual.CALIBRATORS)
    assert result.p.between(0, 1).all()
    d.loc[d.day >= 13, "hit"] = 1
    pd.testing.assert_series_equal(result.p, actual.calibrations(d).p)


def test_rank_train_no_future_incomplete_or_same_game():
    rows = pd.DataFrame(
        [
            {
                "day": i,
                "known": i + 2,
                "sport": "tennis",
                "competition": str(i % 2),
                "event": str(i),
                "card_key": str(i),
                "pair": str(j),
                "graded": i != 5,
                "outcome": "WIN/WIN" if i % 2 else "LOSS/WIN",
                "release": 0.25,
                "conditional": 0.29,
                "adaptive": 0.33,
            }
            for i in range(25)
            for j in range(2)
        ]
    )
    r = selection.walk(rows)
    assert r.day.min() == 12
    assert (r.known_through <= r.day).all()
    assert set(r.scope) == {"rolling", "other_competitions"}
    with pytest.raises(ValueError):
        selection.fit(rows)


def test_inputs_and_timestamps():
    at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    e = {
        "value": "x",
        "published": at.isoformat(),
        "observed": at.isoformat(),
        "source": "https://example.org",
        "status": "CONFIRMED",
    }
    assert trial.corroboration({"fixture": {**e, "corroboration": [dict(e)]}}, at) == {
        "fixture": 1
    }
    with pytest.raises(ValueError):
        trial.source({**e, "published": "2027-01-01T00:00:00Z"}, at)
    with pytest.raises(ValueError):
        trial.corroboration({"toss": {**e, "corroboration": [{**e, "value": "y"}]}}, at)
    assert context.features({"wind_mph": 10, "roof": "outdoors"})["open_wind"] == 1
    with pytest.raises(ValueError):
        context.features({"a_players": ["1", "1"]})


def test_nfl_requires_both_identities_and_preserves_existing():
    d = pd.DataFrame(
        {
            "game_id": ["1", "2"],
            "a": "A",
            "b": "B",
            "competition": "American Football/NFL",
            "a_yards_per_play": [np.nan, 9.0],
            "b_yards_per_play": np.nan,
            "a_turnover_margin": np.nan,
            "b_turnover_margin": np.nan,
        }
    )
    w = pd.DataFrame(
        {
            "game_id": ["1", "2"],
            "team": "A",
            "opponent_team": ["C", "B"],
            "yards_per_play": 6.0,
            "turnover_margin": 1,
        }
    )
    result = nfl.overlay(d, w)
    assert np.isnan(result.a_yards_per_play.iloc[0])
    assert result.a_yards_per_play.iloc[1] == 9
    assert result.a_turnover_margin.iloc[1] == 1
    assert d.a_turnover_margin.isna().all()


def test_wickets_updated_once_per_over():
    t = pd.DataFrame(
        {
            "over": range(1, 21),
            "runs": 10,
            "wickets": 1,
            "wickets_end": range(1, 21),
            "legal_balls": 6,
        }
    )
    early, full = events.overs(t, 10, np.random.default_rng(7))
    assert (early == 60).all() and (full == 100).all()


def test_private_snapshot_grade_and_readback(tmp_path):
    pool, rows, w = forecasts()
    obj = policy.evaluate(pool, [0, 7], w, rows)
    rec = {
        "game": {"sport": "Baseball"},
        "contracts": rows,
        "context": {"event_id": "game", "group": "league"},
        "frozen": "2024-01-01T00:01:00Z",
        "forecast": {"status": "SHADOW_ONLY", "base": obj, "adaptive": obj},
    }
    receipt = trial.save(tmp_path, "forecast", rec)
    source = {
        "source": "https://example.org/results",
        "observed": "2024-01-01T09:01:00Z",
        "published": "2024-01-01T09:00:00Z",
    }
    result = {
        **source,
        "start_evidence": source,
        "receipt": receipt,
        "event_id": "game",
        "actual_start": "2024-01-01T03:01:00Z",
        "grades": [
            {
                "label": z["label"],
                "side": z["side"],
                "grade": "PUSH"
                if z["label"] == "L1"
                else "WIN"
                if z["side"] == "OVER"
                else "LOSS",
            }
            for z in rows
        ],
    }
    with pytest.raises(ValueError):
        trial.settle(tmp_path, {**result, "actual_start": rec["frozen"]})
    with pytest.raises(ValueError):
        trial.settle(tmp_path, {**result, "grades": result["grades"][:-1]})
    conflicting = [{**z, "grade": "WIN"} for z in result["grades"]]
    with pytest.raises(ValueError):
        trial.settle(tmp_path, {**result, "grades": conflicting})
    void = [{**z, "grade": "VOID"} for z in result["grades"]]
    assert all(
        z["hit"] is None
        for z in trial.score(rec, {**result, "grades": void}, trial.utc())
    )
    trial.settle(tmp_path, result)
    with pytest.raises(ValueError):
        trial.settle(tmp_path, result)
    report = trial.monitor(tmp_path)
    assert report["eligible_events"] == 1
    assert len(report["policies"]) == 5
    assert all(r["both_wins"] == 0 and r["pushes"] == 1 for r in report["policies"])
    (tmp_path / ("forecast-" + receipt + ".json")).write_bytes(b"bad")
    with pytest.raises(ValueError):
        trial.monitor(tmp_path)


def test_online_excludes_other_versions_events_and_voids():
    old = [
        {
            "group": "g",
            "version": "1",
            "event": str(i),
            "policy": "adaptive",
            "hit": int(i < 3),
            "receipt": str(i),
        }
        for i in range(10)
    ]
    ctx = {"group": "g", "event_id": "current"}
    new = {
        "artifacts": {"projection": "1"},
        "adaptive": {"choices": {"expected": 0}, "candidates": [{"both_win": 0.6}]},
    }
    assert "p" not in trial.online(old[:-1], ctx, new)
    extras = [
        {**old[0], k: v}
        for k, v in [
            ("group", "other"),
            ("event", "current"),
            ("hit", None),
            ("version", "2"),
            ("policy", "release"),
        ]
    ]
    ans = trial.online(old + extras, ctx, new)
    assert ans["n"] == 10
    assert ans["p"] == pytest.approx(0.5)


def test_verified_reports():
    from ml.pair_lab.verify_decision import verify

    report = verify(private=False)
    assert report["requests"] == 44 and report["replayed"] == 38
    assert report["grid_games"] == 37059
