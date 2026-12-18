import pytest

from research.model_boost_2026_12_17.continuation.training.review.specific import (
    diagnose as d,
)


def test_modified_grade_or_choice():
    a = {
        "card": "P-1",
        "first": "7",
        "first_grade": "LOSS",
        "calibrated_either": "0.81",
    }
    d.confirm(a, dict(a))
    for k, v in [("first", 9), ("first_grade", "WIN"), ("calibrated_either", 0.82)]:
        with pytest.raises(ValueError):
            d.confirm(a, {**a, k: v})


@pytest.mark.skipif(
    not d.POOL.exists(), reason="needs private review scores and candidates"
)
def test_rebuild():
    rows, misses, stats = d.run()
    assert len(rows) == 420 and len(misses) == 66 and stats[0]["both"] == 138
    assert not any(a["score_conflicts"] for a in rows)
    assert {a["card"] for a in misses if "PUSH_NONWIN" in a["warnings"]} == {
        "P-587",
        "P-616",
    }
    assert {a["card"] for a in misses if a["gap"] == ""} == {"P-426"}
    assert all(a["gap"] == "" or a["gap"] >= 0 for a in rows)
    assert sum(bool(a["alt_both"]) for a in misses) == 62
    assert sum(a["score_count"] == 2 for a in misses) == 41
    assert all(
        not a[k + "_source_check"].startswith("REVIEW")
        for a in misses
        for k in ("first", "second")
    )
    assert sum(a["either"] for a in rows if float(a["calibrated_either"]) >= 0.9) == 82
