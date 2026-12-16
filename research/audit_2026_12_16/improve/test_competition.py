"""Tests for time filtering, score-path weights and optional model receipts."""

import numpy as np
import pandas as pd

from research.audit_2026_12_16.improve import journal, revised
from research.audit_2026_12_16.improve.competition import (
    RELEASE,
    SPORTS,
    adjustments,
    select,
)


def test_shrunk_group_adjustment_is_tennis_symmetric():
    p = np.arange(400.0).reshape(200, 2)
    y = p + [10, 5]
    g = pd.Series(["Tennis/ATP"] * len(p))
    result = select(
        adjustments(g, p, y, np.ones(len(p)), 2, True), ["affine", "offset"]
    )
    assert result[g[0]]["offset"][0] == 0
    assert 0 < result[g[0]]["offset"][1] < 5


def test_joint_paths_normalize_and_bound_sample_concentration():
    x = np.column_stack((np.arange(100), np.zeros(100)))
    w = np.full(100, 0.01)
    tilt = revised.reweight(w, x, [1_000, 25])
    assert np.isclose(tilt.sum(), 1)
    assert np.all(tilt >= 0)
    assert (1 / (tilt @ tilt)) >= 20 - 1e-9
    assert (tilt @ x)[0] > (w @ x)[0]


def test_score_fits_and_pair_envelope():
    import json

    for lane in SPORTS:
        spec = json.loads((RELEASE / f"{lane}.json").read_bytes())
        assert spec["cutoff"] == "2026-12-15"
        assert max(spec["fits"]) == spec["cutoff"]
        assert len(spec["choice"]) == 2
    d = pd.read_csv(RELEASE / "revised_candidates.csv")
    assert not set(d.columns) & {"price", "odds", "outcome", "grade1", "grade2"}
    assert (d.both_p >= d.p1 + d.p2 - 1 - 1e-8).all()
    assert (d.both_p <= d[["p1", "p2"]].min(axis=1) + 1e-8).all()
    picked = pd.read_csv(RELEASE / "top_two.csv")
    assert picked.groupby("model").card.nunique().to_dict() == {
        "blend": 692,
        "competition": 692,
    }


def test_optional_forecast_uses_same_journal_and_records_model(monkeypatch, tmp_path):
    data = {
        "card": "example",
        "lane": "basketball",
        "group": "Basketball/NBA",
        "a": "A",
        "b": "B",
        "date": "2027-01-01",
        "start": "2027-01-01T08:00:00Z",
        "lines": [
            ["S", "MARGIN", "HOME", 4.5, "A +4.5"],
            ["T", "TOTAL", "OVER", 211.5, "Over 211.5"],
        ],
    }
    monkeypatch.setattr(journal, "now", lambda: journal.instant("2027-01-01T06:00:00Z"))

    def prediction(data, model):
        assert model == "blend"
        return {
            "label1": "S",
            "side1": "HOME",
            "pick1": "A +4.5",
            "label2": "T",
            "side2": "OVER",
            "pick2": "Over 211.5",
            "both_p": 0.37,
        }

    monkeypatch.setattr(journal, "predict", prediction)
    f = tmp_path / "journal.jsonl"
    result = journal.freeze(data, f, model="blend")
    assert result["model"] == "blend-2026-12-15"
    assert journal.verify(f, result["head"])["issued"] == 1
