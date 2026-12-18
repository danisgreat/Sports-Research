"""Synthetic checks for historical blending and ridge equivalence."""

from datetime import date

import numpy as np
import pytest
from sklearn.linear_model import Ridge

from ml.sport_models import engine
from research.model_boost_2026_12_17.continuation.training.review import refit


def test_two_stage_uses_prior_outcomes_and_retains_reference():
    jan = date(2026, 1, 1).toordinal()
    day = np.array([jan - 5] * 300 + [jan - 2, jan, jan + 1])
    known = np.array([jan] * 300 + [refit.CUT.toordinal() + 1, jan + 2, jan + 3])
    errors = np.random.default_rng(17).normal(size=(len(day), 2, 5))
    errors[:300, 0, 3] *= 0.01
    errors[:300, 1, 2] *= 0.01
    mask, w = refit.stack(day, known, errors, refit.CUT)
    assert mask.sum() == 300 and not mask[-3:].any()
    assert (w >= 0).all() and (w[:, 0] >= 0.5).all()
    assert w[0, 3] > 0.45 and w[1, 2] > 0.45
    np.testing.assert_allclose(w.sum(axis=1), 1)
    errors[-3:] *= 1e6
    np.testing.assert_allclose(refit.stack(day, known, errors, refit.CUT)[1], w)
    errors[:150] = np.nan
    np.testing.assert_array_equal(
        refit.stack(day, known, errors, refit.CUT)[1], np.eye(5)[[0, 0]]
    )


@pytest.mark.parametrize("sport", ["afl", "tennis"])
def test_historical_ridge_matches_sklearn(sport):
    rng = np.random.default_rng(111)
    x = rng.normal(size=(350, 26))
    x[::5, 7] = np.nan
    x[0, 1] = 1e6
    y = rng.normal(size=(350, 2))
    known = np.arange(len(x)) * 10
    cut = 3500
    base = refit.old.experts(sport, x, y, known, cut)[0]
    models = refit.regularized(sport, x, y, known, cut, base)
    with pytest.raises(ValueError, match="Unavailable"):
        refit.regularized(sport, x, y, known, 3400, base)
    if sport == "tennis":
        x = np.vstack([x, engine.reverse(x)])
        y = np.vstack([y, y * [-1, 1]])
        known = np.tile(known, 2)
    n = len(x)
    z = np.nan_to_num((x - base["avg"]) / base["scale"]).clip(-5, 5)
    for family, alpha in zip(models, (12, 0.01 * n, 0.1 * n, n), strict=True):
        for model, years in zip(family, (4, 1, np.inf), strict=True):
            w = np.exp2((known - cut) / (365.25 * years))
            reference = Ridge(alpha=alpha).fit(z, y, sample_weight=w / w.mean())
            np.testing.assert_allclose(
                engine.predict(model, x), reference.predict(z), atol=1e-10
            )
