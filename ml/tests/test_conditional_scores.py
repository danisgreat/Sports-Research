"""Regressions for joint probability, score support, phase isolation and published weights."""

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")

from ml.pair_lab.conditional import COMPONENTS, ConditionalPool
from ml.pair_lab.fit_conditional import REPORT
from ml.pair_lab.history import LANES
from ml.pair_lab.phase import prior_shift
from ml.pair_lab.predict import compare, t20_rows
from ml.pair_lab.scenarios import adjustment, simulate
from ml.sport_models.replay import supplied_scores


def archive(sport):
    rng = np.random.default_rng(182)
    if sport == "cricket":
        x = rng.poisson([45, 2, 70, 43], size=(125, 4))
        return np.column_stack([x, rng.poisson([45, 2, 70, 43], size=x.shape)])
    scores = rng.poisson([4, 3], size=(125, 2))
    margin = scores[:, 0] - scores[:, 1]
    u = scores[:, 0] if sport == "soccer" else margin
    total = scores.sum(axis=1)
    return np.column_stack(
        [u * 0.25 + 1, total * 0.25 + 5, u, total, (margin > 0).astype(float)]
    )


@pytest.mark.parametrize("sport", LANES)
def test_fitted_mixture_and_batch_consistency(sport):
    table = pd.read_csv(REPORT / "weights.csv").set_index("sport")
    weights = table.loc[sport, list(COMPONENTS)].to_numpy(float)
    pool = ConditionalPool(sport, archive(sport))
    queries = pool.pred[:3]
    parts = pool.components(queries)
    for part in parts:
        np.testing.assert_allclose(part.sum(axis=1), 1)
        assert (part >= 0).all()
    result = pool.predict(queries[1], weights)
    np.testing.assert_allclose(result, weights @ np.array(parts)[:, 1])
    with pytest.raises(ValueError):
        pool.predict(queries[0], np.ones(len(weights)))


def test_corners_and_goals_are_separate_counts():
    data = archive("soccer")
    data[:, 2] += 10
    pool = ConditionalPool("corners", data)
    np.testing.assert_equal(pool.counts, data[:, 2:4])
    probs = pool.components([12, 2])[-1]
    assert probs.sum() == pytest.approx(1)


def test_tennis_reversal_preserves_match_winner():
    pool = ConditionalPool("tennis", archive("tennis"))
    weights = np.ones(len(COMPONENTS)) / len(COMPONENTS)
    a, b = [pool.predict([margin, 7], weights) for margin in (2, -2)]
    assert (a + b) @ pool.paths[:, 2] == pytest.approx(1)
    assert (a - b) @ pool.paths[:, 1] == pytest.approx(0)


def test_push_and_joint_simulation_repeat():
    pool = ConditionalPool("cricket", archive("cricket"))
    weights = np.ones(len(COMPONENTS)) / len(COMPONENTS)
    q = pool.pred[0]
    contracts = t20_rows(45, 160)
    exact = compare(pool, q, weights, contracts)
    probs = pool.predict(q, weights)
    assert sum(p["both_win"] for p in exact["pairs"]) + exact["pairs"][0][
        "any_push"
    ] == pytest.approx(1)
    a = simulate(pool, probs, exact["leading_pair"], 20000, 91)
    assert a == simulate(pool, probs, exact["leading_pair"], 20000, 91)
    assert abs(a["both_win"] - exact["both_win"]) < 5 * a["monte_carlo_se"]
    grades = {("SIX", "OVER"): {"PUSH"}, ("TWENTY", "OVER"): {"LOSS"}}
    signs = {("SIX", "OVER"): 0.0, ("TWENTY", "OVER"): -1.0}
    losses = supplied_scores(pool, q, probs, contracts, grades, signs)
    assert losses["supplied_pairs"] == 1
    assert supplied_scores(pool, q, probs, contracts, {}, signs) == {
        "supplied_pairs": 0
    }


def test_phase_prior_excludes_other_periods_and_exhibitions():
    data = pd.DataFrame(
        {
            "year": [2016, 2016, 2016, 2026],
            "phase": ["regular_season", "postseason", "all_star", "postseason"],
            "game_id": list("abcd"),
            "competition": "NBA",
            "publisher": "boxes",
            "score_a": [100, 95, 190, 120],
            "score_b": [100, 90, 188, 121],
        }
    )
    assert prior_shift(data, "Basketball/NBA", "boxes") == (-15.0, 1)
    assert adjustment("Basketball/NBA", None) == 0
    with pytest.raises(ValueError):
        adjustment("Basketball/NBA", "preseason")
