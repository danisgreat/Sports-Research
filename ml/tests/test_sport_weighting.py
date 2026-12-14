"""Checks for temporal isolation, release parity, coverage and experimental inference."""

from datetime import date

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")
from ml import model_snapshot
from ml.sport_models import coverage, cricket, data, engine, forecast
from ml.sport_models import weighting as w
from ml.sport_models.__main__ import pair_rows


@pytest.mark.parametrize("sport", ["tennis", "cricket", "basketball"])
def test_batched_loss_reproduces_release(sport):
    rng = np.random.default_rng(43)
    dim = 4 if sport == "cricket" else 2
    paths = rng.normal(size=(300, 8 if dim == 4 else 5))
    archive, held = paths[:160], paths[160:]
    if sport == "cricket":
        expected = cricket.assess(archive, held)["brier"]
        labels, weights = cricket.samples(archive, held[0, :dim])
    else:
        expected = engine.metrics(sport, archive, held)["joint_brier"]
        labels, weights = engine.distribution(sport, archive, held[0, :dim])
    loss = w.evaluate(sport, archive, held, w.POWERS)
    assert loss.score(w.BASE) == pytest.approx(expected)
    assert loss.score(w.select([loss])) <= expected + 1e-12
    observed, actual = w.distribution(sport, archive, held[0, :dim], w.BASE)
    np.testing.assert_allclose(labels, observed)
    np.testing.assert_allclose(weights, actual)


def test_split_respects_known_date_and_minimum_archive():
    boundary = date(2025, 1, 1).toordinal()
    d = pd.DataFrame(
        {
            "group": "A",
            "date": ["2024-12-11"] * 81 + ["2025-02-01"],
            "day": [boundary - 21] * 81 + [boundary + 31],
            "known": [boundary] * 80 + [boundary + 1, boundary + 32],
        }
    )
    paths = np.arange(82).reshape(-1, 1)
    ((_, archive, held, days),) = w.split(d, paths, 2025)
    assert days.item() == boundary + 31
    assert archive.max() == 79 and held.item() == 81
    d.loc[0, "known"] += 1
    assert not list(w.split(d, paths, 2025))


def test_weekly_paired_difference():
    rng = np.random.default_rng(91)
    archive, held = rng.normal(size=(90, 5)), rng.normal(size=(12, 5))
    losses, delta = w.evaluate("soccer", archive, held, [1.0, 2.0], comparison=(2.0, 0.7))
    result = w.week_interval(range(1, 13), delta)
    assert result["weeks"] == 2
    assert result["delta"] == pytest.approx(losses.score((2.0, 0.7)) - losses.score(w.BASE))
    assert result["low"] <= result["delta"] <= result["high"]


def test_census_counts_missing_per_game(monkeypatch):
    r = pd.DataFrame(
        {
            "competition": ["X"] * 3,
            "date": [None, "2025-01-02", "2026-01-03"],
            "ht_home": [None, 1, 0],
            "ht_away": [None, 0, 0],
            "total": [1, 2, None],
        }
    )
    monkeypatch.setattr(coverage, "source", lambda _: (r, "date", ["total"]))
    d = pd.DataFrame({"competition": ["X"], "date": ["2025-01-02"], "a_k": [np.nan], "b_k": [np.nan]})
    rows, stats = coverage.census("soccer", d, np.array([False]), ["k"])
    assert rows[0]["scored"] == 2 and rows[0]["missing_date"] == rows[0]["affected"] == 1
    assert rows[0]["ready"] == 0 and stats[0]["missing_either"] == 1


def test_all_settings_and_unavailable_groups():
    for s in set(data.SPORTS) - {"corners"}:
        p, share = w.settings(s, data.CUTOFF)
        assert p in w.POWERS and 0 <= share <= 0.95
    with pytest.raises(ValueError):
        w.settings("tennis", "2024-12-12")
    with pytest.raises(ValueError):
        w.settings("corners", data.CUTOFF)


def test_t20_push_excluded_and_mass_conserved():
    paths = np.tile([[45, 2, 64, 42, 45, 1, 65, 40], [45, 2, 64, 42, 50, 1, 80, 60]], (40, 1))
    result = w.t20_pair(paths, paths[0, :4], 45, 150, (2, 0.95))
    assert result["any_push"] == pytest.approx(0.5)
    assert result["both_win_6_then_20"]["over/over"] == pytest.approx(0.5)
    assert sum(result["both_win_6_then_20"].values()) + result["any_push"] == pytest.approx(1)
    with pytest.raises(ValueError):
        w.t20_pair(paths, paths[0, :4], 45.25, 150, (2, 0.95))


def test_comparison_preserves_original_forecasts():
    day = date(2026, 12, 15)
    res = forecast.t20(
        model_snapshot.SPORT,
        cricket.EXAMPLE,
        "Australia",
        "England",
        day,
        58.5,
        192.5,
        "Brisbane Cricket Ground",
        compare=True,
    )
    assert res["decision"] == "PASS"
    assert res["scenarios"]["form"]["both_win_6_then_20"]["under/under"] == pytest.approx(0.6792791283757504)
    assert sum(res["experimental_form"]["both_win_6_then_20"].values()) == pytest.approx(1)
    args = (model_snapshot.SPORT, "baseball", "Baseball/MLB")
    blob = forecast.read(model_snapshot.SPORT, "baseball.json")
    a, b = [k for k, t in blob["state"]["teams"][args[2]].items() if t["n"] >= 4][:2]
    args += (a, b, day, pair_rows("baseball", -1.5, 8.5))
    result = forecast.game(*args, compare=True)
    assert result.pop("experimental")["decision"] == "RESEARCH_ONLY"
    assert result == forecast.game(*args)


def test_per_group_release_scores_match_published_controls():
    new = pd.read_csv(coverage.REPORT / "competitions.csv").query("year == 2026")
    original = pd.read_csv(cricket.REPORT / "competitions.csv")
    original = original[~original.sport.isin(["cricket", "corners"])]
    t20 = pd.read_csv(cricket.REPORT / "t20_tests.csv").query("model == 'form' and year == 2026")
    t20 = t20.rename(columns={"competition": "group", "n": "test_games", "brier": "joint_brier"})
    prior = pd.concat([original, t20.assign(sport="cricket")], ignore_index=True)
    pairs = new.merge(prior, on=["sport", "group"], validate="one_to_one", how="outer")
    assert pairs.games.eq(pairs.test_games).all()
    np.testing.assert_allclose(pairs.released, pairs.joint_brier, atol=1e-12, rtol=0)
