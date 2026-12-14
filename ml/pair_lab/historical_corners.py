"""Separate retrospective check for Brazilian corners and goals through 2023."""

from datetime import date

import numpy as np
import pandas as pd

from ml.sport_models import engine, forecast
from ml.sport_models.data import load

from . import fingerprint, model
from .conditional import COMPONENTS, ConditionalPool
from .history import prior_and_test
from .mixture import learn
from .train import grade, grid, interval


def study(folder=engine.DEFAULT):
    forecast.verify(folder)
    blob = model("corners", folder)
    games, fields = load("corners")
    x, ok, _ = engine.design("corners", games, fields)
    y = games[["u", "v"]].to_numpy(float)
    projected = np.full_like(y, np.nan)
    for year in (2022, 2023):
        before, held = prior_and_test(games, year)
        fit = engine.fit("corners", x[before & ok], y[before & ok])
        projected[held & ok] = engine.predict(fit, x[held & ok])
    use = np.isfinite(projected).all(axis=1)
    paths = np.column_stack([projected, y, games.y])[use]
    (group,) = blob["archive"]
    np.testing.assert_allclose(paths, blob["archive"][group], atol=1e-7, rtol=1e-8)
    rows = games.loc[use]
    earlier, held = prior_and_test(rows, 2023)
    split = date(2022, 8, 1).toordinal()
    initial = rows.known.to_numpy() <= split
    validation = (rows.day.to_numpy() >= split) & earlier
    p, truth = grid(
        ConditionalPool("corners", paths[initial]), paths[validation], COMPONENTS
    )
    weights = learn(p, truth)
    p, truth = grid(ConditionalPool("corners", paths[earlier]), paths[held], COMPONENTS)
    losses = grade(p @ weights, truth)[0]
    original = grade(p[..., 0], truth)[0]
    low, high = interval(losses - original, rows.day.to_numpy()[held])
    return pd.DataFrame(
        [
            dict(
                group=group,
                test_year=2023,
                initial=initial.sum(),
                validation=validation.sum(),
                games=held.sum(),
                released_brier=original.mean(),
                flat_brier=grade(p[..., 1], truth)[0].mean(),
                conditional_brier=losses.mean(),
                low=low,
                high=high,
                model_sha256=fingerprint(blob),
                **dict(zip(COMPONENTS, weights, strict=True)),
            )
        ]
    )


if __name__ == "__main__":
    print(study().to_csv(index=False, lineterminator="\n"), end="")
