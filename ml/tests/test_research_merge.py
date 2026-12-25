"""Regression checks for the December research bundle. No external requests."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

from ml.boost import __main__ as cli, cricket_live, predict_message
from research.model_boost_2026_12_17.baseball.improve_data.record_pregame import before_pitch


def test_baseball_capture_time_and_state():
    game = {"gameDate": "2027-05-01T16:00:00Z", "status": {"abstractGameState": "Preview"}}
    early = datetime(2027, 5, 1, 15, tzinfo=timezone.utc)
    assert before_pitch(game, early)
    assert not before_pitch(game, early.replace(hour=16))
    assert not before_pitch({**game, "gameDate": "2027-05-01"}, early)
    for state in ["Live", "Final", None]:
        assert not before_pitch({**game, "status": {"abstractGameState": state}}, early)


def test_cricket_receipt_retry_preserves_first_run(tmp_path):
    p = tmp_path / "day.txt"
    first = cricket_live.save(p, "original", [{"time": 1}])
    second = cricket_live.save(p, "later", [{"time": 2}])
    assert first != second
    assert first[0].read_text() == "original"
    assert json.loads(first[1].read_text()) == [{"time": 1}]
    assert json.loads(second[1].read_text()) == [{"time": 2}]


def test_live_cli_keeps_json_clean(tmp_path, monkeypatch, capsys):
    path = tmp_path / "request.txt"
    path.write_text("example")
    monkeypatch.setattr(sys, "argv", ["boost", str(path), "--json", "--live"])
    check = dict(request="example", started=True, completed_at="2026-12-23T08:15:00Z", toss_status="late")
    monkeypatch.setattr(cricket_live, "fill", lambda *a, **kw: ("example", [check]))
    monkeypatch.setattr(cricket_live, "report", lambda g: ["test report"])
    monkeypatch.setattr(cli, "predict_message", lambda *a, **kw: [dict(request="example", game={"sport": "Cricket"})])
    cli.main()
    logs = capsys.readouterr()
    assert json.loads(logs.out)[0]["live_check"]["late"]
    assert "test report" in logs.err


def test_replay_cannot_import_live_data(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["boost", "example", "--as-of", "2026-12-18", "--live"])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 2


def test_pair_ranking_modes():
    text = (Path(__file__).resolve().parents[2] / "fresh/example_request.txt").read_text(encoding="utf8").split("\n\n")[0]
    with pytest.raises(ValueError):
        predict_message(text, raw_pairs=True)
    a, = predict_message(text, free=True)
    b, = predict_message(text, free=True, raw_pairs=True)
    assert a["rows"] == b["rows"]
    assert a["pair_ranking"] == "record" and b["pair_ranking"] == "raw"
    assert len(a["legal_pairs"]) == len(b["legal_pairs"]) > 1
    for result, field in [(a, "record"), (b, "p")]:
        assert result["joint_pair"] == min(result["legal_pairs"], key=lambda p: (
            -p[field + "_either"], -p[field + "_both"], p["first"], p["second"]))
        assert all(0 <= p["p_both"] <= p["p_either"] <= 1 for p in result["legal_pairs"])


def test_no_future_record_adjustment(monkeypatch):
    from ml.boost import pairs

    text = (Path(__file__).resolve().parents[2] / "fresh/example_request.txt").read_text(encoding="utf8").split("\n\n")[0]
    monkeypatch.setitem(pairs.RECORD, "use_from", "2027-01-01")
    monkeypatch.setattr(pairs, "shrink", lambda *a: pytest.fail("future calibration used"))
    game, = predict_message(text, free=True)
    assert game["pair_ranking"] == "unavailable" and game["joint_pair"] is None
    assert game["legal_pairs"] and all("record_both" not in p for p in game["legal_pairs"])
    raw, = predict_message(text, free=True, raw_pairs=True)
    assert raw["joint_pair"] and all("p_record" not in row for row in raw["rows"])


def test_cricket_replay_needs_team_identity():
    import pandas as pd
    from harness.compare_replay import summary

    frame = pd.DataFrame([dict(sport="Cricket", game="example", family="PERIOD", line=48.5,
                               y=1, base=.51, free=.53)] * 2)
    with pytest.raises(ValueError, match="batting side"):
        summary(frame)
    frame["team_side"] = "home"
    with pytest.raises(ValueError, match="Duplicate"):
        summary(frame)
