"""Offline checks for the published fits from a checkout without training inputs."""

from datetime import date

import pytest

from ml import model_snapshot as snapshot


def test_release_files():
    assert snapshot.verify(snapshot.SPORT)["files"] == 12
    assert snapshot.verify(snapshot.FORM)["files"] == 18
    with pytest.raises(ValueError, match="No portable fit"):
        snapshot.read(snapshot.SPORT, "afl.json")


def test_export_and_integrity(tmp_path):
    (tmp_path / "example.json").write_text('{"name":"a,b","v":[1.0,-2],"tags":[true,null,{}]}')
    target = tmp_path / "models"
    snapshot.export(tmp_path, target, ["example"])
    path = target / "example.csv"
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    assert snapshot.read(target, "example.json")["v"] == [1.0, -2]
    path.write_bytes(path.read_bytes() + b"1")
    with pytest.raises(ValueError, match="Changed portable"):
        snapshot.read(target, "example.json")


def test_t20_reproduces_local_fit():
    pytest.importorskip("sklearn")
    from ml.sport_models.forecast import t20

    result = t20(
        snapshot.SPORT,
        "Cricket/Men's T20I",
        "Australia",
        "England",
        date(2026, 12, 15),
        58.5,
        192.5,
        "Brisbane Cricket Ground",
    )
    assert result["decision"] == "PASS"
    assert result["status"] == "RESEARCH_ONLY"
    pairs = result["scenarios"]["form"]["both_win_6_then_20"]
    assert pairs["under/under"] == pytest.approx(0.6792791283757504)
    assert sum(pairs.values()) == pytest.approx(1)


def test_general_model_and_scores():
    pytest.importorskip("sklearn")
    from ml.form_model.__main__ import forecast

    result = forecast(
        snapshot.FORM, "Basketball/NBA", "BOS", "LAL", date(2026, 12, 15), pair=(-2.5, "over", 221.5)
    )
    assert result["p_first"] == pytest.approx(0.6745714784497411)
    assert result["score_study"]["both_win"] == pytest.approx(0.14936296605537458)
