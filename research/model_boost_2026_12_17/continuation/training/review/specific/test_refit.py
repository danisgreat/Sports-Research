"""Controlled tests without private outcomes or persisted training dependencies."""

from datetime import date

import numpy as np

from ml.sport_models import engine
from research.model_boost_2026_12_17.continuation.training.review.specific import refit


def test_anchor_tracks_only_lagged_group_columns_with_engine_clipping():
    model = {
        "coef": np.zeros((2, 6)).tolist(),
        "offset": [0.0, 0.0],
        "avg": [0.0, 8.0, 120.0, 0.0, 0.0, 0.0],
        "scale": [1.0, 2.0, 4.0, 1.0, 1.0, 1.0],
    }
    x = np.array(
        [[1.0, 9.0, 126.0, 999.0, 1.0, 2.0], [0.0, np.nan, 200.0, 3.0, 4.0, 5.0]]
    )
    result = engine.predict(refit.group_anchor(model), x)
    np.testing.assert_allclose(result, [[9.0, 126.0], [8.0, 140.0]])


def test_reliability_excludes_current_year_and_late_grades():
    year = np.repeat(np.arange(2022, 2027), 100)
    known = np.array([date(int(k), 12, 1).toordinal() for k in year])
    known[399] = refit.CUT.toordinal() + 1
    base = np.zeros((500, 2))
    other = np.ones_like(base)
    y = other * [0.75, -1]
    y[399:] = 1e6
    w, mask = refit.reliability(year, known, refit.CUT, y, base, other)
    assert mask.sum() == 399 and not mask[399:].any()
    np.testing.assert_allclose(w, [0.75, 0])
    y[399:] = -1e6
    np.testing.assert_allclose(
        refit.reliability(year, known, refit.CUT, y, base, other)[0], w
    )


def test_year_variation_reduces_share_and_sparse_data_preserve_reference():
    years = np.repeat(np.arange(2022, 2026), 100)
    known = np.array([date(int(k), 12, 1).toordinal() for k in years])
    base = np.zeros((400, 2))
    other = np.ones_like(base)
    y = np.column_stack((np.full(400, 0.5), np.repeat([0.0, 1.0, 0.0, 1.0], 100)))
    w, _ = refit.reliability(years, known, refit.CUT, y, base, other)
    assert w[0] == 0.5 and 0 < w[1] < w[0]
    for cutoff in (date(2024, 1, 1), date(2023, 1, 1)):
        weights, _ = refit.reliability(years, known, cutoff, y, base, other)
        np.testing.assert_array_equal(weights, [0, 0])
    np.testing.assert_array_equal(
        refit.reliability(years, known, refit.CUT, y, base, base)[0], [0, 0]
    )
