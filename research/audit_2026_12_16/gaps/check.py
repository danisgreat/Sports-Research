"""Read-only replay checks for the saved research candidates."""

import json
from hashlib import file_digest

import numpy as np
import pandas as pd

from ml.sport_models import engine

from .prepare import CUT, HERE, OUT
from .train import SPORTS


def check():
    manifest = pd.read_csv(HERE / "manifest.csv")
    assert len(manifest) == 4 * len(SPORTS)
    for r in manifest.itertuples():
        with (OUT / r.file).open("rb") as stream:
            assert file_digest(stream, "sha256").hexdigest() == r.sha256
    report = []
    for s in SPORTS:
        name = {"soccer_ft": "soccer", "sevens": "rugby_union"}.get(s, s)
        blob = json.loads((OUT / (s + "_model.json")).read_bytes())
        d = pd.read_parquet(OUT / (s + "_observations.parquet"))
        assert d.known.max() <= CUT.toordinal() and (d.day < d.known).all()
        assert d.day.is_monotonic_increasing
        assert not d.duplicated(["competition", "game_id"]).any()
        with np.load(OUT / (s + "_design.npz")) as store:
            x = store["x"]
            assert np.array_equal(store["ready"], d.ready)
        # Rebuild a prefix after replacing all outcomes from its final calendar day.
        prefix = d.iloc[: min(3500, len(d))].copy()
        mask = prefix.day.eq(prefix.day.max())
        for col in [
            "pf",
            "pa",
            "u",
            "v",
            "y",
            *[k for k in d if k.startswith(("a_", "b_"))],
        ]:
            prefix.loc[mask, col] = 0
        test, ok, _ = engine.design(name, prefix, blob["fields"])
        np.testing.assert_allclose(test, x[: len(test)], equal_nan=True)
        assert np.array_equal(ok, prefix.ready)
        assert np.isfinite(engine.predict(blob["model"], x[-50:])).all()
        pred = pd.read_parquet(OUT / (s + "_replay.parquet"))
        assert (pred.last_known <= pred.date).all()
        assert pred.merge(
            d.loc[d.ready], on=["game_id", "competition", "date"], validate="1:1"
        ).shape[0] == len(pred)
        report.append(
            {
                "sport": s,
                "input_last": d.date.max(),
                "verified_models": 1,
                "checked_prefix": len(test),
                "held_out": len(pred),
                "earliest_held": pred.date.min(),
                "latest_held": pred.date.max(),
                "days_delayed": int((d.known - d.day).min()),
            }
        )
    pd.DataFrame(report).to_csv(HERE / "checks.csv", index=False)
    print("Verified", len(report), "models")


if __name__ == "__main__":
    check()
