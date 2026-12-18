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


def test_weighted_sampling_replays_across_batches():
    n = 258_987
    key = (32, 41)
    weights = sim.cdf([0, 0.1, 0.3, 0.6])
    joint = np.array([True, False, True, False])
    u = np.random.Generator(np.random.PCG64([sim.SEED, *key])).random(n)
    expected = int(((u >= 0.1) & (u < 0.4)).sum())
    assert sim.sample(weights, joint, n, key) == expected
    assert abs(expected / n - 0.30) < 0.004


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
