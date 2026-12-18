"""Joint selection, chronology and independent artifact consistency."""

import json
from hashlib import sha256

import numpy as np
import pandas as pd
import pytest

from ml.boost import predict_message
from ml.one_chat_ops import split_messages
from ml.tests.test_req_v6_owner_formats import OWNER
from research.model_boost_2026_12_17.continuation.training.review import joint as j


def example():
    games = []
    for n, day in enumerate(
        [
            "2026-07-28",
            "2026-08-04",
            "2026-09-09",
            "2026-10-11",
            "2026-10-12",
            "2026-11-02",
            "2026-12-14",
        ]
    ):
        for k in range(2):
            a, b = (n + k) % 2 == 0, n % 3 == 0
            games.append(
                {
                    "game_key": str(n),
                    "sport": "Basketball",
                    "first": n * 3,
                    "second": n * 3 + k + 1,
                    "date": day,
                    "settled": True,
                    "first_grade": "WIN" if a else "LOSS",
                    "second_grade": "WIN" if b else "LOSS",
                    "either": int(a or b),
                    "both": int(a and b),
                    "axis1": "MARGIN",
                    "axis2": "TOTAL",
                    "side1": "HOME",
                    "side2": "OVER" if k else "UNDER",
                    "basis": "TEAM_REPLAY",
                    "p1": 0.6,
                    "p2": 0.55 - 0.1 * k,
                    "p_both": 0.3 - 0.05 * k,
                    "p_either": 0.85 - 0.05 * k,
                }
            )
    return pd.DataFrame(games)


def test_joint_distribution_and_symmetry():
    d = example()
    np.testing.assert_allclose(
        j.cells(d)[0], np.array([0.15, 0.25, 0.30, 0.30]) * 0.99 + 0.0025
    )
    rev = d.copy()
    for col in ("p", "axis", "side"):
        rev[col + "1"], rev[col + "2"] = d[col + "2"], d[col + "1"]
    for mode in j.PROFILES:
        spec = j.fit(d, d.iloc[:0], j.FREEZE, mode)
        x = j.score(d, spec)
        y = j.score(rev, spec)
        np.testing.assert_allclose(x.calibrated_either, y.calibrated_either)
        np.testing.assert_allclose(x.calibrated_both, y.calibrated_both)
        assert (
            (0 < x.calibrated_both).all()
            and (x.calibrated_both < x.calibrated_either).all()
            and (x.calibrated_either < 1).all()
        )
    d.loc[0, "p1"] = 0.1
    with pytest.raises(ValueError, match="Incoherent"):
        j.cells(d)


def test_time_embargo_void_and_game_balancing():
    d = example()
    spec = j.fit(d, d.iloc[:0], j.FREEZE, "joint")
    assert spec["games"] == 4 and spec["through"] == "2026-10-11"
    twice = pd.concat([d, d[d.game_key == "2"]], ignore_index=True)
    np.testing.assert_allclose(
        j.fit(twice, d.iloc[:0], j.FREEZE, "joint")["beta"], spec["beta"], atol=1e-9
    )
    d.loc[d.date.eq("2026-07-28"), "settled"] = False
    assert j.fit(d, d.iloc[:0], j.FREEZE, "joint")["games"] == 3
    with pytest.raises(ValueError, match="cutoff"):
        j.past(d, "2026-12-16")
    a, left = j.walk(d)
    d["price"] = np.arange(len(d)) + 1
    d["rank"] = np.arange(len(d))
    d.loc[
        d.date.gt("2026-10-11"), ["first_grade", "second_grade", "both", "either"]
    ] = ["WIN", "WIN", 1, 1]
    b, right = j.walk(d)
    assert left[str(j.CUT)] != right[str(j.CUT)]
    for cut in j.MONTHS:
        assert left[cut] == right[cut]
    assert a["second"].equals(b["second"])
    np.testing.assert_allclose(a.calibrated_either, b.calibrated_either)


def test_recovery_and_probability_receipts():
    root = j.ROOT
    failures = pd.read_csv(root / "miss_followup.csv")
    old = pd.read_csv(root.parent / "misses.csv")
    new = pd.read_csv(root / "predictions.csv")
    assert failures.game_key.is_unique and new.game_key.is_unique
    assert set(failures[failures.status != "NEW_MISS"].game_key) == set(old.game_key)
    assert set(failures[failures.status != "RECOVERED"].game_key) == set(
        new[new.settled & new.either.eq(0)].game_key
    )
    assert (new.trained_through < new.fit_date).all() and (
        new.fit_date <= new.date
    ).all()
    assert (new.date < str(j.CUT)).all() and new.fit_date.max() == j.FREEZE
    specs = json.loads((root / "joint.json").read_text())
    for day, q in new.groupby("fit_date"):
        recomputed = j.score(q, specs[day])
        np.testing.assert_allclose(q.calibrated_either, recomputed.calibrated_either)
        np.testing.assert_allclose(q.calibrated_both, recomputed.calibrated_both)
    assert specs[str(j.CUT)]["through"] == "2026-11-24"
    receipt = json.loads((root / "trillion.json").read_text())
    assert receipt["all"]["trials"] == 10**12
    assert (
        receipt["predictions_sha256"]
        == sha256((root / "predictions.csv").read_bytes()).hexdigest()
    )
    assert (
        receipt["simulation_sha256"]
        == sha256((root / "trillion.csv").read_bytes()).hexdigest()
    )


@pytest.mark.skipif(
    not (j.PRIVATE / "afl.parquet").exists(), reason="Requires private score histories"
)
def test_price_invariant_live_and_cutoff():
    games = predict_message(OWNER, reviewed=True)
    assert len(games) == 10
    for game in games:
        assert not game["error"], game["error"]
        pair = game["joint_pair"]
        assert pair and pair["fit_date"] <= str(j.CUT)
        assert 0 < pair["calibrated_both"] <= pair["calibrated_either"] < 1
    first = next(iter(split_messages(OWNER)))
    quote = predict_message(
        first + "\nPrice: Raptors @ 2.15\nClose: Over 230 @ 1.4\n", reviewed=True
    )[0]
    assert games[0]["joint_pair"] == quote["joint_pair"]
    assert games[0]["rows"] == quote["rows"]
    assert games[0]["model"] == "reviewed"
    with pytest.raises(ValueError):
        predict_message(first, reviewed=True, trained=True)
