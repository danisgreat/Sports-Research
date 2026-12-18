"""Joint selection, chronology and independent artifact consistency."""

import json
from hashlib import sha256

import numpy as np
import pandas as pd
import pytest

from ml.boost import predict_message
from ml.one_chat_ops import split_messages
from ml.tests.test_req_v6_owner_formats import OWNER
from research.model_boost_2026_12_17.continuation.training.review.specific import (
    model as j,
)
from research.model_boost_2026_12_17.continuation.training.review.test_joint import (
    example,
)


def test_joint_distribution_and_symmetry():
    d = example()
    np.testing.assert_allclose(
        j.base.cells(d)[0], np.array([0.15, 0.25, 0.30, 0.30]) * 0.99 + 0.0025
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
        j.base.cells(d)


@pytest.mark.skipif(
    not (j.PRIVATE / "afl.parquet").exists(), reason="Requires private score histories"
)
def test_price_invariant_live_and_cutoff():
    games = predict_message(OWNER, specific=True)
    assert len(games) == 10
    for game in games:
        assert not game["error"], game["error"]
        pair = game["joint_pair"]
        assert pair and pair["fit_date"] <= str(j.CUT)
        assert 0 < pair["calibrated_both"] <= pair["calibrated_either"] < 1
    first = next(iter(split_messages(OWNER)))
    quote = predict_message(
        first + "\nPrice: Raptors @ 2.15\nClose: Over 230 @ 1.4\n", specific=True
    )[0]
    assert games[0]["joint_pair"] == quote["joint_pair"]
    assert games[0]["rows"] == quote["rows"]
    assert games[0]["model"] == "specific"
    with pytest.raises(ValueError):
        predict_message(first, specific=True, trained=True)


def test_freeze_and_menu():
    d = example()
    q, spec = j.walk(d)
    assert spec[j.FREEZE]["through"] == "2026-10-11"
    assert spec[j.FREEZE]["games"] == 4 and spec[j.FREEZE]["any"]["counts"] == {
        "Basketball": 4
    }
    d.loc[
        d.date.gt("2026-10-11"), ["first_grade", "second_grade", "either", "both"]
    ] = ["WIN", "WIN", 1, 1]
    r, new = j.walk(d.assign(price=100))
    assert spec[j.FREEZE] == new[j.FREEZE]
    cols = ["first", "second", "calibrated_either", "calibrated_both", "sport_games"]
    pd.testing.assert_frame_equal(q[cols], r[cols])
    with pytest.raises(ValueError):
        j.fit(d, q, "2026-12-16")
    z = j.score(d.assign(sport="unseen"), spec[j.FREEZE])
    assert z.sport_games.eq(0).all()
    np.testing.assert_allclose(
        z.menu_either, z.groupby("game_key").model_either.transform("mean")
    )


def test_artifacts():
    root = j.ROOT
    s = json.loads((root / "specific.json").read_text())
    assert s[str(j.CUT)]["through"] == "2026-11-24"
    picks = pd.read_csv(root / "predictions.csv")
    assert picks.game_key.is_unique and len(picks) == 421 and picks.settled.sum() == 420
    assert picks.fit_date.max() == j.FREEZE and (picks.fit_date <= picks.date).all()
    assert (picks.trained_through < picks.fit_date).all()
    assert (picks.date < str(j.CUT)).all()
    assert len(pd.read_csv(root / "diagnosis.csv")) == 66
    sim = json.loads((root / "trillion.json").read_text())
    assert sim["all"]["trials"] == 10**12
    assert (
        sim["predictions_sha256"]
        == sha256((root / "predictions.csv").read_bytes()).hexdigest()
    )
    for date, block in picks.groupby("fit_date"):
        assert s[date]["profile"] == j.PRIMARY
        assert block.sport_games.sum() <= len(block) * s[date]["calibration_games"]

        for key, field in [
            ("any", "calibrated_either"),
            ("conditional", "calibrated_both"),
        ]:
            params = s[date][key]
            offset, x = j.covariates(block, params["sports"], key == "conditional")
            prob = j.expit(offset + x @ params["beta"])
            if key == "conditional":
                prob = prob * block.calibrated_either
            np.testing.assert_allclose(block[field], prob, atol=1e-12, rtol=0)


def test_chosen_model_gradient_improves_binary_loss():
    q = example()
    spec = j.fit(q, q.iloc[:0], str(j.CUT))
    assert spec["profile"] == "binary"
    q = j.base.past(q, str(j.CUT))

    def loss(b):
        logits, x = j.base.design(q, "direction")
        p = j.softmax(logits + x @ b, axis=1)[:, 0]
        return -np.log(
            np.where(q.either, 1 - p, p)
        ).sum() / 2 + 0.5 * j.base.PENALTY * (b @ b)

    b = np.array(spec["beta"])
    assert loss(b) < loss(np.zeros_like(b))
    for step in np.eye(len(b)) * 1e-5:
        assert abs(loss(b + step) - loss(b - step)) < 1e-8
