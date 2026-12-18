"""Weighted path allocation tests and committed receipt checks."""

import json

import numpy as np
import pandas as pd
import pytest

from research.model_boost_2026_12_17.continuation.training import paths as p


def test_shared_scores_large_batch():
    cdf = np.array([0.15, 0.45, 1])
    both = np.array([True, False, False])
    either = np.array([True, True, False])
    n = 3_000_000_000
    x = p.draw(cdf, both, either, n, (7, 10))
    assert x == p.draw(cdf, both, either, n, (7, 10))
    assert np.allclose(np.array(x) / n, [0.15, 0.45], rtol=0, atol=0.0001)
    with pytest.raises(ValueError):
        p.draw(cdf, either, both, n, (7, 10))
    with pytest.raises(ValueError):
        p.draw(np.array([0.75, 0.45, 1]), both, either, n, (7, 10))


def test_receipts():
    r = json.loads((p.ROOT / "paths.json").read_text(encoding="utf8"))
    assert p.digest(p.ROOT / "paths.csv") == r["paths_sha256"]
    for f in (
        p.ROOT / "predictions.csv",
        p.ROOT / "ranker.json",
        p.ROOT / "rank.py",
        p.ROOT / "paths.py",
        p.ROOT / "ensemble.py",
        p.ROOT.parent / "evaluate.py",
        p.old.BOOK,
    ):
        assert r["inputs_sha256"][f.name] == p.digest(f)
    d = pd.read_csv(p.ROOT / "paths.csv")
    pairs = (
        pd.read_csv(p.ROOT / "predictions.csv").set_index("game_key").loc[d.game_key]
    )
    assert d.game_key.is_unique and len(d) == r["games"] == 421
    assert d.trials.sum() == r["trials"] == 10**12
    assert (d.last_known.to_numpy() <= pairs.date.to_numpy()).all()
    assert (d.both <= d.either).all() and (d.either <= d.trials).all()
    for goal in ("both", "either"):
        v = d["p_" + goal]
        np.testing.assert_allclose(v, pairs["p_" + goal])
        err = (d[goal] / d.trials - v).abs()
        assert (err <= 8 * np.sqrt(v * (1 - v) / d.trials) + 32 / d.trials).all()
        assert err.max() == pytest.approx(r["max_" + goal + "_error"])
