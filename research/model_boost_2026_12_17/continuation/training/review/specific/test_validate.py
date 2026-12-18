"""Retrospective audit tests only. Do not write, train or select predictions."""

import numpy as np
import pandas as pd
import pytest

from research.model_boost_2026_12_17.continuation.training.review.specific import (
    validate as v,
)
from research.model_boost_2026_12_17.continuation.training.review.test_validate import (
    example,
)


def synthetic():
    data = example()
    data[-1]["competition"] = "MLB"
    return data


def test_every_transition_and_league():
    old, new, old_lines, new_lines, book = synthetic()
    out = v.evaluate(old, new, old_lines, new_lines, book, draws=100)
    assert out["validation_transitions"].either_transition.tolist() == [
        "RECOVERED",
        "REGRESSED",
        "VOID",
    ]
    assert out["validation_misses"].game_key.tolist() == ["0"]
    assert out["validation_changes"].shape[0] == 3
    groups = out["validation_groups"]
    q = groups[
        (groups.level == "league")
        & (groups.event == "either")
        & (groups.scope == "ALL")
    ].iloc[0]
    assert (q.competition, q.games, q.gains, q.regressions) == ("MLB", 2, 1, 1)
    assert q.old_abs_gap == pytest.approx(0.3) and q.new_ece_10 == pytest.approx(0.3)
    assert q.new_brier == pytest.approx(0.34)
    assert q.new_log_loss == pytest.approx(-np.log(0.4))
    same = v.evaluate(old, old, old_lines, old_lines, book, draws=100)
    assert same["validation_misses"].either_transition.tolist() == ["STILL_MISSED"]
    assert same["validation_changes"].empty


def test_macro_weighted_gap_and_paired_intervals():
    d = pd.DataFrame(
        {
            "sport": ["A", "A", "A", "B"],
            "date": ["1", "1", "2", "3"],
            "old_calibrated_either": [0.5] * 4,
            "new_calibrated_either": [0.5] * 4,
            "old_either": [1, 1, 0, 0],
            "new_either": [1, 1, 0, 0],
        }
    )
    saved = v.gap_summary(d, "ALL", "either", 500)
    assert saved["old_weighted_abs_sport_gap"] == pytest.approx(0.25)
    assert saved["old_macro_abs_sport_gap"] == pytest.approx(1 / 3)
    assert saved["old_ece_10"] == 0
    assert all(saved[k] == 0 for k in saved if k.endswith(("_low", "_high", "_delta")))
    d["new_calibrated_either"] = d.new_either.astype(float)
    updated = v.gap_summary(d, "ALL", "either", 500)
    assert updated["weighted_abs_sport_gap_delta"] == pytest.approx(-0.25)
    assert updated["macro_abs_sport_gap_high"] <= 0
    assert updated == v.gap_summary(
        d.sample(frac=1, random_state=4), "ALL", "either", 500
    )
    assert v.gap_summary(d.iloc[:1], "ALL", "either", 500)["draws"] == 0


def test_void_on_new_selection_preserves_old_miss():
    old, new, a, b, book = synthetic()
    old.loc[2, ["first", "first_grade", "first_contract", "side1", "either"]] = [
        "11",
        "LOSS",
        "1",
        "UNDER",
        False,
    ]
    result = v.evaluate(old, new, a, b, book, draws=50)
    assert result["validation_misses"].either_transition.tolist() == [
        "RECOVERED",
        "VOID",
    ]
    assert result["validation"].iloc[0].matched == 2


@pytest.mark.parametrize(
    ("frame", "col", "bad"),
    [
        (1, "fit_date", "2026-12-01"),
        (1, "trained_through", "2026-10-12"),
        (1, "last_known", "2026-11-03"),
        (3, "axis", "MARGIN"),
        (3, "lane", "soccer"),
        (4, "competition", "Other"),
        (1, "first_grade", "PUSH"),
    ],
)
def test_fail_closed(frame, col, bad):
    data = synthetic()
    data[frame].loc[0, col] = bad
    with pytest.raises(ValueError):
        v.evaluate(*data, draws=10)


def test_published_and_optional_specific_data():
    old = v.read(v.review.HERE / "predictions.csv")
    lines = v.read(v.review.HERE / "lines.csv")
    ready = all((v.HERE / name).exists() for name in ("predictions.csv", "lines.csv"))
    new = v.read(v.HERE / "predictions.csv") if ready else old
    updated = v.read(v.HERE / "lines.csv") if ready else lines
    out = v.evaluate(old, new, lines, updated, v.read(v.BOOK), draws=50)
    d = out["validation_transitions"]
    assert (len(d), d.old_settled.sum(), len(out["validation_misses"])) == (
        421,
        420,
        66,
    )
    groups = out["validation_groups"]
    q = groups[(groups.scope == "ALL") & (groups.event == "either")]
    assert (
        q[q.level == "league"].games.sum()
        == q[q.level == "sport"].games.sum()
        == d.matched.sum()
    )
    by_sport = q[q.level == "sport"]
    assert len(by_sport) == 10
    gap = out["validation_gaps"].iloc[0]
    assert np.average(by_sport.new_abs_gap, weights=by_sport.games) == pytest.approx(
        gap.new_weighted_abs_sport_gap
    )
    assert by_sport.new_abs_gap.mean() == pytest.approx(gap.new_macro_abs_sport_gap)
