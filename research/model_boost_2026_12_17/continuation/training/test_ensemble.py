"""Synthetic causality and engine-equivalence checks for annual ensembles."""

from datetime import date

import numpy as np
import pytest

from ml.sport_models import engine
from research.model_boost_2026_12_17.continuation.training import ensemble as ens


def test_only_complete_prior_years_and_known_outcomes_can_change_weights():
    jan = date(2026, 1, 1).toordinal()
    dec = ens.CUT.toordinal()
    day = np.array([jan - 3] * 300 + [jan - 2, jan, dec - 1])
    known = np.array([jan] * 300 + [dec + 1, jan + 1, dec])
    errors = np.random.default_rng(26).normal(size=(len(day), 2, 4))
    errors[:300, 0, 1] *= 0.01
    errors[:300, 1, 2] *= 0.01
    mask, w = ens.prior_errors(day, known, errors, ens.CUT)
    assert mask.sum() == 300 and not mask[-3:].any()
    assert w[0, 1] > 0.9 and w[1, 2] > 0.9
    assert (w >= 0).all()
    np.testing.assert_allclose(w.sum(axis=1), 1)
    errors[-3:] *= 1e8
    for dt in (date(2026, 1, 1), ens.CUT):
        np.testing.assert_allclose(ens.prior_errors(day, known, errors, dt)[1], w)


def test_sparse_or_identical_experts_keep_reference():
    for n in (0, 199, 200, 500):
        w = ens.simplex(np.ones((n, 4)))
        np.testing.assert_allclose(w, [1, 0, 0, 0])


def test_engine_combination_with_clipping_missing_values_and_side_reversal():
    rng = np.random.default_rng(13)
    x = rng.normal(size=(300, 26))
    x[::7, 6] = np.nan
    y = rng.normal(size=(300, 2))
    known = np.arange(300) * 10
    models = ens.experts("tennis", x, y, known, 3000)
    weights = np.array([[0.15, 0.35, 0.1, 0.4], [0.2, 0.3, 0.5, 0]])
    combined = ens.combine(models, weights)
    x[0, 1] = 100_000
    pred = engine.predict(combined, x)
    separate = np.stack([engine.predict(m, x) for m in models], axis=-1)
    np.testing.assert_allclose(pred, (weights * separate).sum(-1), atol=1e-12)
    np.testing.assert_allclose(
        pred * [-1, 1], engine.predict(combined, engine.reverse(x)), atol=1e-12
    )
    with pytest.raises(ValueError, match="Invalid training"):
        ens.experts("tennis", x, y, known, 2989)
