"""Rebuild yearly out-of-sample projections from the pinned local source tables."""

from datetime import date

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from ml.sport_models import cricket, engine, forecast
from ml.sport_models.data import CUTOFF, PRIVATE, SPORTS, games, load

LANES = tuple(s for s in SPORTS if s != "corners")
CACHE = PRIVATE / "models" / "pair-history-2026-12-12"


def prior_and_test(d, year):
    start = date(year, 1, 1).toordinal()
    end = date(year + 1, 1, 1).toordinal()
    if (d.known <= d.day).any():
        raise ValueError("An outcome cannot update its own game")
    return d.known.to_numpy() <= start, (d.day.to_numpy() >= start) & (d.day.to_numpy() < end)


def projections(sport, folder):
    if sport == "cricket":
        d, x, ok, _, y = cricket.observations(CUTOFF)
        fit = forecast.read(folder, "t20_phases.json")
        if fit["report"]["chosen"] != "form":
            raise ValueError("Expected T20 form fit")
        archive = fit["archives"]["form"]
    else:
        d, fields = load(sport, CUTOFF)
        x, ok, _ = engine.design(sport, d, fields)
        y = d[["u", "v"]].to_numpy(float)
        archive = forecast.read(folder, sport + ".json")["archive"]
    pred = np.full_like(y, np.nan)
    for year in range(2023, 2027):
        old, held = prior_and_test(d, year)
        old &= ok
        held &= ok
        if old.sum() >= 100 and held.any():
            pred[held] = engine.predict(engine.fit(sport, x[old], y[old]), x[held])
    values = np.column_stack([pred, y])
    if sport != "cricket":
        values = np.column_stack([values, d.y.to_numpy()])
    eligible = np.isfinite(pred).all(axis=1)
    for group, rows in archive.items():
        ix = eligible & d.group.eq(group).to_numpy()
        np.testing.assert_allclose(values[ix], rows, atol=1e-7, rtol=1e-8)
    out = d.loc[eligible, ["group", "day", "known", "game_id", "a", "b"]].copy()
    out[[f"v{i}" for i in range(values.shape[1])]] = values[eligible]
    return out


def prepare(folder=engine.DEFAULT, cache=CACHE):
    if cache.resolve().is_relative_to(games.ROOT.resolve()):
        raise ValueError("Keep training data outside the repository")
    forecast.verify(folder)
    cache.mkdir(parents=True, exist_ok=False)
    records = []
    with threadpool_limits(1):
        for s in LANES:
            d = projections(s, folder)
            path = cache / (s + ".csv.gz")
            d.to_csv(path, index=False, compression={"method": "gzip", "mtime": 0})
            records.append(dict(sport=s, rows=len(d), sha256=games.digest(path)))
            print(s, len(d), flush=True)
    forecast.verify(folder)
    pd.DataFrame(records).to_csv(cache / "index.csv", index=False)


def history(s, cache=CACHE):
    if s not in LANES:
        raise ValueError("Unknown sport")
    index = pd.read_csv(cache / "index.csv").set_index("sport")
    path = cache / (s + ".csv.gz")
    if games.digest(path) != index.loc[s, "sha256"]:
        raise ValueError("Changed projection history")
    return pd.read_csv(path, dtype={"game_id": str}, float_precision="round_trip")


if __name__ == "__main__":
    prepare()
