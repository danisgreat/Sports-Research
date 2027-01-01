"""Synthetic mechanics tests. The optional readback test does not resimulate."""

import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from research.model_boost_2026_12_17.continuation import simulate as sim


@pytest.mark.parametrize(
    "weights", [[], [0, 0], [1.1, -0.1], [float("nan")], [[0.5, 0.5]]]
)
def test_bad_distribution(weights):
    with pytest.raises(ValueError):
        sim.cdf(weights)


def test_weighted_sampling_replays_and_matches_the_exact_probability():
    n = 1_000_000_000
    key = (32, 41)
    weights = sim.cdf([0, 0.1, 0.3, 0.6])
    joint = np.array([True, False, True, False])
    either = np.array([True, True, True, False])
    hits, any_hits = sim.sample(weights, joint, n, key, either)
    assert (hits, any_hits) == sim.sample(weights, joint, n, key, either)
    assert hits == sim.sample(weights, joint, n, key)
    assert hits != sim.sample(weights, joint, n, (32, 42))
    for count, p in ((hits, 0.30), (any_hits, 0.40)):
        assert abs(count / n - p) < 7 * np.sqrt(p * (1 - p) / n)


def test_counts_have_the_same_distribution_as_one_draw_at_a_time():
    weights = sim.cdf([0.2, 0.5, 0.3])
    joint = np.array([True, False, False])
    either = np.array([True, True, False])
    n, runs = 400, 4000
    fast = np.array(
        [sim.sample(weights, joint, n, (i, 1), either) for i in range(runs)]
    )
    ix = np.searchsorted(
        weights, np.random.default_rng(5).random((runs, n)), side="right"
    )
    slow = np.stack([joint[ix].sum(1), either[ix].sum(1)], 1)
    assert np.allclose(fast.mean(0), slow.mean(0), rtol=0, atol=0.9)
    assert np.allclose(np.cov(fast.T), np.cov(slow.T), rtol=0.12)


def test_a_path_of_zero_weight_is_never_drawn():
    weights = sim.cdf([0.1] * 10 + [0])
    last = np.arange(11) == 10
    assert all(sim.sample(weights, last, 10**9, (i, 2)) == 0 for i in range(200))


def test_reconstruct_shared_outcomes_and_reject_leakage(monkeypatch):
    # On path two the first contract wins but the second pushes. On the last both lose.
    h = pd.DataFrame(
        {
            "pf": [12, 9, 5],
            "pa": [5, 6, 9],
            "v": [17, 15, 14],
            "known": [20, 19, 18],
            "day": [19, 18, 17],
        }
    )
    w = np.array([0.2, 0.5, 0.3])

    def history(*args):
        return h, w, "COMPETITION_PRIOR"

    monkeypatch.setattr(sim.ev, "distribution", history)
    pair = SimpleNamespace(
        first=0,
        second=1,
        card="A",
        sport="Basketball",
        game_key="K",
        date="2026-08-01",
        basis="COMPETITION_PRIOR",
        p_both=0.2,
        p_either=0.7,
    )
    book = pd.DataFrame(
        {
            "card_id": "A",
            "sport": "Basketball",
            "game_key": "K",
            "date": pair.date,
            "date_basis": "LOG_SCHEDULED_START",
            "competition": "X",
            "home": "H",
            "away": "A",
            "family": ["HANDICAP", "TOTAL"],
            "line": ["-1.5", "15"],
            "side": ["HOME", "OVER"],
            "synthetic_side": "0",
            "endpoint": "FULL_GAME",
            "contract": "Test",
        }
    )
    _, cdf, joint, p, either = sim.reconstruct(pair, book, {})
    assert either.tolist() == [True, True, False]
    assert joint.tolist() == [True, False, False] and p == 0.2
    assert np.allclose(cdf, [0.2, 0.7, 1])
    assert sim.ev.distribution is history
    # An unselected half line determines the pool even if neither selected line is a half.
    book["competition"] = "WNBA"
    book.loc[2] = book.loc[1]
    book.loc[2, ["endpoint", "family"]] = ["FIRST_HALF", "PERIOD"]
    h["u"] = h.v
    del h["day"]
    h["date"] = "2026-01-01"
    h["known"] = 739620
    line, _, selected, _, _ = sim.reconstruct(pair, book, {})
    assert line["lane"] == "wnba_half" and np.array_equal(joint, selected)
    pair.p_both = 0.5
    with pytest.raises(ValueError, match="Stale"):
        sim.reconstruct(pair, book, {})
    pair.p_both = 0.2
    h.loc[0, "known"] = 760000
    with pytest.raises(ValueError, match="Unavailable"):
        sim.reconstruct(pair, book, {})


def test_saved_simulation_if_available():
    report = sim.ROOT / "simulation.json"
    if not report.exists():
        pytest.skip("Run the simulation to verify outputs")
    meta = json.loads(report.read_text(encoding="utf8"))
    path = sim.ROOT / "simulation.csv"
    assert meta["simulation_csv_sha256"] == sim.sha(path)
    assert meta["inputs_sha256"]["either_pairs.csv"] == sim.sha(sim.PAIRS)
    d = pd.read_csv(path)
    assert d.draws.sum() == sim.DRAWS == 1_000_000_000
    assert d.game_key.is_unique and set(d.sport) == set(sim.ev.FOLDER)
    assert d.either_win_draws.between(d.both_win_draws, d.draws).all()
    assert np.allclose(
        d.either_error, (d.either_win_draws / d.draws - d.p_either).abs()
    )
    assert (
        d.either_error <= 7 * np.sqrt(d.p_either * (1 - d.p_either) / d.draws) + 1e-12
    ).all()
    assert d.both_win_draws.between(0, d.draws).all()
    assert np.allclose(d.simulated, d.both_win_draws / d.draws)
    assert np.allclose(d.p_both, d.path_mass, rtol=0, atol=1e-12)
    assert np.allclose(d.abs_error, (d.simulated - d.p_both).abs())
    assert (d.abs_error <= 7 * d.mc_se + 1e-12).all()
