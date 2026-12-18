import pytest

from research.model_boost_2026_12_17.continuation.training.review import diagnose as mod


def test_grade_limits():
    d = {
        "family": "TOTAL",
        "observed_value": "10",
        "line": "10",
        "side": "OVER",
        "endpoint": "FINAL",
        "subject": "",
        "result": "PUSH",
    }
    b = [d, dict(d, side="UNDER", line="9.5", result="LOSS")]
    lines = [{"axis": "TOTAL"}] * 2
    assert not mod.warnings_for([0, 1], b, lines)
    b[1]["result"] = "WIN"
    assert mod.warnings_for([0, 1], b, lines) == {
        "OBSERVED_CONFLICT_1",
        "GRADE_CONFLICT_TOTAL",
    }
    b[1].update(endpoint="HALF", observed_value="9")
    assert not mod.warnings_for([0, 1], b, lines)


def test_ranking():
    d = {"first": "0", "second": "2", "p_either": ".9", "p_both": ".5"}
    assert mod.rank(
        [dict(d, p_either=".8"), dict(d, p_both=".4"), dict(d, second="3"), d]
    )[0] == dict(d, second="3")


@pytest.mark.skipif(
    not mod.POOL.is_file(), reason="private candidate export unavailable"
)
def test_reconciliation():
    data, misses, summary = mod.run()
    assert len(data) == 420 and len(misses) == 68
    assert summary[0]["both"] == 138
    assert {r["card"] for r in misses if not r["alt_either"]} == {"P-426"}
    assert {r["card"] for r in misses if "PUSH_NONWIN" in r["warnings"]} == {
        "P-616",
        "P-587",
    }
    assert not any("CONFLICT" in r["warnings"] for r in data)
    assert sum(bool(r["alt_both"]) for r in misses) == 64
    assert not any(r["card"] == "P-540" for r in data)


@pytest.mark.skipif(
    not mod.POOL.is_file(), reason="private candidate export unavailable"
)
def test_detect_tamper():
    book = mod.read(mod.TRAIN.parents[1] / "book_lines/BOOK_LINES.csv")
    lines = mod.read(mod.TRAIN / "lines.csv")
    a = mod.read(mod.POOL)[0]
    for k in (
        "card",
        "first_grade",
        "second_contract",
        "either",
        "game_key",
        "side2",
        "settled",
    ):
        with pytest.raises(ValueError):
            mod.validate(dict(a, **{k: "corrupt"}), book, lines)
