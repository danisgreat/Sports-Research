"""Checks for the historical exam, chronology, and local inference."""

import json
from datetime import date
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from ml.boost import FOLDER, predict_message
from ml.one_chat_ops import contracts_for, parse_message, split_messages
from ml.tests.test_req_v6_owner_formats import OWNER

from . import evaluate as ev
from .refit import CUT, ROOT, SPORTS, STORE


def test_dates_masks_and_order_holds():
    rows = pd.read_csv(ROOT / "replay.csv")
    assert rows.row_id.tolist() == list(range(len(rows)))
    forecast = rows.dropna(subset=["p"])
    assert (forecast.last_known <= forecast.as_of).all()
    assert (forecast.as_of <= forecast.date).all()
    assert (forecast.date < str(CUT)).all()
    assert ((forecast.p >= 0) & (forecast.p + forecast.push <= 1 + 1e-12)).all()
    assert set(rows[rows.status == "ORDER_HOLD"].card) == {"P-228", "P-317"}
    assert set(
        rows[(rows.family == "WINNER") & (rows.sport == "Soccer")].push.dropna()
    ) == {0}
    assert (
        rows[rows.card.isin(["P-180", "P-181", "P-290"]) & (rows.family == "WINNER")]
        .p.isna()
        .all()
    )
    assert rows[rows.date_basis.str.startswith("MATCHED_")].as_of.max() <= "2026-07-01"
    won, push = ev.masks("AWAY", 1, np.array([-1, 1, 2]))
    assert won.tolist() == [True, False, False] and push.tolist() == [
        False,
        True,
        False,
    ]


def test_exact_pairs_with_logged_sides_only():
    rows = pd.read_csv(ROOT / "replay.csv").set_index("row_id")
    pairs = pd.read_csv(ROOT / "pairs.csv")
    assert pairs.game_key.is_unique and set(pairs.sport) == set(FOLDER)
    assert set(pairs.both) == {0, 1}
    x, y = (rows.loc[pairs[c]].reset_index(drop=True) for c in ("first", "second"))
    for side in (x, y):
        assert side.synthetic.eq(0).all()
        assert side.card.equals(pairs.card)
        assert (pairs.p_both <= side.p + 1e-12).all()
        assert ~side.date_basis.str.startswith("MATCHED_").any()
    assert x.lane.equals(y.lane) and (x.axis != y.axis).all()
    assert (pairs.both == (x.result.eq("WIN") & y.result.eq("WIN"))).all()
    assert (pairs.p_both >= x.p + y.p - 1 - 1e-12).all()


def test_folds_and_coefficients():
    d = pd.read_csv(ROOT / "fits.csv")
    assert (d.last_known <= d.cut).all() and (d.cut <= str(CUT)).all()
    assert set(d[d.cut == str(CUT)].lane) == set(SPORTS)
    for lane in SPORTS:
        spec = json.loads((ROOT / "coefficients" / f"{lane}.json").read_text())
        assert spec["cut"] == str(CUT) and spec["lane"] == lane
        assert np.isfinite(spec["model"]["coef"]).all()


def test_day_cutoff_and_mirrored_tennis(monkeypatch):
    day = date(2026, 9, 1).toordinal()
    d = pd.DataFrame(
        [
            {
                "group": "T",
                "a": "A",
                "b": "B",
                "known": day,
                "day": day - 21,
                "u": 2,
                "v": 20,
                "p": 1,
                "q": 21,
                "pf": 11,
                "pa": 9,
                "y": 1,
            }
        ]
        * 80
    )
    d.loc[0, "known"] = day + 1
    monkeypatch.setattr(ev, "table", lambda _: d)
    hist, w, basis = ev.distribution("tennis", "T", "A", "B", day)
    assert basis == "COMPETITION_PRIOR" and len(hist) == 158
    assert abs(w @ hist.u.to_numpy()) < 1e-12
    assert w @ hist.y.to_numpy() == pytest.approx(0.5)
    with pytest.raises(ValueError, match="cutoff"):
        ev.distribution("tennis", "T", "A", "B", ev.LIMIT + 1)


def test_one_sided_complement():
    game = parse_message(next(iter(split_messages(OWNER))).replace("Raptors +2.5", ""))
    ordinary = contracts_for(game)
    marked = contracts_for(game, mark_supplied=True)
    assert all("supplied" not in x for x in ordinary)
    assert [r["side"] for r in marked if not r["supplied"]] == ["HOME"]


def test_hundred_does_not_treat_six_overs_as_25_balls():
    x = SimpleNamespace(
        family="PERIOD", contract="6 overs", endpoint="END_OF_COMPLETED_OVER_6"
    )
    assert (
        ev.outcome(x, "cricket", pd.DataFrame({"format": ["HUNDRED"], "u": [32]}))
        is None
    )


@pytest.mark.skipif(
    not (STORE / "afl.parquet").exists(), reason="requires local refit histories"
)
def test_ten_sport_refit_and_price_invariance():
    out = predict_message(OWNER, refit=True)
    assert len(out) == 10
    for g in out:
        assert not g["error"], g["error"]
        assert g["joint_pair"] and 0 <= g["joint_pair"]["p_both"] <= 1
        assert all(0 <= r["p"] <= 1 for r in g["rows"])
    example = next(iter(split_messages(OWNER)))
    result = predict_message(
        example + "\nPrice: Raptors @ 2.15\nClose: Over 230 @ 1.4\n", refit=True
    )[0]
    assert result["joint_pair"] == out[0]["joint_pair"]
    assert result["rows"] == out[0]["rows"]


def test_learned_blend_is_convex_and_ignores_sparse_errors():
    from research.model_boost_2026_12_17.continuation.blend import weights

    zero = np.zeros((250, 2))
    pred = np.ones((250, 2))
    truth = pred * [2, -1]
    assert np.array_equal(weights(zero, pred, truth), [1, 0])
    assert np.array_equal(weights(zero[:20], pred[:20], truth[:20]), [1, 1])


def test_selection_gain_is_paired():
    joint = pd.read_csv(ROOT / "pairs.csv").set_index("game_key")
    old = pd.read_csv(ROOT / "independent_pairs.csv").set_index("game_key")
    assert joint.index.equals(old.index)
    valid = joint.decided & old.decided
    record = pd.read_csv(ROOT / "comparison.csv").iloc[0]
    assert valid.sum() == record.matched
    assert joint.loc[valid, "both"].sum() == record.joint_wins
    assert old.loc[valid, "both"].sum() == record.product_wins
    assert record.mean_decided_probability == pytest.approx(
        joint.loc[valid, "conditional"].mean()
    )
