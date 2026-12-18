"""All fixtures are synthetic. Never open or populate the owner's real paper log."""

import json
import sys

import pytest

from ml.boost import opening_log as log


def opening(**changes):
    return {
        "league": "NBA",
        "game_id": "0022600001",
        "home": "Team H",
        "away": "Team A",
        "start": "2026-12-20T10:00:00+11:00",
        "model": "model-v1",
        "bookmaker": "Example Sports",
        "forecast_as_of": "2026-12-19T12:00:00Z",
        "forecast_at": "2026-12-19T12:01:01Z",
        "forecast_sha256": "d" * 64,
        "probability": 0.54,
        "quoted_at": "2026-12-19T12:01:00Z",
        "observed_at": "2026-12-19T12:01:30Z",
        "side": "OVER",
        "line": 221.5,
        "price": 1.91,
        "max_stake": 25,
        "currency": "AUD",
        "evidence_sha256": "a" * 64,
        **changes,
    }


def closing(receipt, **changes):
    return {
        "opening_sha256": receipt,
        "actual_start": "2026-12-19T23:08:00Z",
        "bookmaker": "Example Sports",
        "side": "OVER",
        "line": 223,
        "price": 1.85,
        "quoted_at": "2026-12-19T23:07:59Z",
        "evidence_sha256": "b" * 64,
        **changes,
    }


def settlement(receipt, **changes):
    return {
        "opening_sha256": receipt,
        "actual_start": "2026-12-19T23:08:00Z",
        "final_at": "2026-12-20T01:30:00Z",
        "home_score": 120,
        "away_score": 104,
        "evidence_sha256": "c" * 64,
        **changes,
    }


@pytest.fixture
def env(monkeypatch, tmp_path):
    clock = ["2026-12-19T12:01:31Z"]
    monkeypatch.setattr(log, "_now", lambda: log._time(clock[0]))
    return tmp_path / "example.jsonl", clock


def test_append_only_close_after_settlement(env):
    path, clock = env
    assert log.summary(path=path)["games"] == 0 and not path.exists()
    receipt = log.append("open", opening(), path=path)["head"]
    raw = path.read_bytes()
    assert log.summary(path=path)["groups"][0]["pending"] == 1
    with pytest.raises(ValueError):
        log.append("settle", settlement(receipt), path=path)
    clock[0] = "2026-12-20T02:00:00Z"
    final = log.append("settle", settlement(receipt), path=path, expected_head=receipt)
    assert log.summary(path=path)["groups"][0]["missing_close"] == 1
    closed = log.append("close", closing(receipt), path=path, expected_head=final["head"])
    stats = log.summary(path=path, expected_head=closed["head"])
    g = stats["groups"][0]
    assert stats["status"] == "WATCH" and g["roi"] == pytest.approx(0.91) and g["wins"] == 1
    assert (
        g["mean_favorable_points"] == 1.5
        and g["missing_close"] == 0
        and g["max_observation_to_log_seconds"] == 1
    )
    assert path.read_bytes().startswith(raw)
    for kind, data in [
        ("settle", settlement(receipt, home_score=95)),
        ("close", closing(receipt, line=225)),
        (
            "void",
            {
                "opening_sha256": receipt,
                "void_at": clock[0],
                "reason": "cancelled",
                "evidence_sha256": "f" * 64,
            },
        ),
    ]:
        with pytest.raises(ValueError):
            log.append(kind, data, path=path)
    assert log.summary(path=path) == stats


@pytest.mark.parametrize(
    "change",
    [
        {"league": "WNBA"},
        {"start": "2026-12-20T10:00:00"},
        {"start": "2026-12-19T12:01:31Z"},
        {"quoted_at": "2026-12-19T12:01:35Z"},
        {"observed_at": "2026-12-19T12:01:32Z"},
        {"forecast_as_of": "2026-12-19T12:01:01Z"},
        {"forecast_at": "2026-12-19T12:01:31Z"},
        {"price": 1},
        {"price": True},
        {"line": 221.25},
        {"max_stake": 0.99},
        {"evidence_sha256": "a"},
        {"forecast_sha256": "a" * 64},
        {"probability": 1.01},
        {"probability": float("nan")},
        {"bookmaker": ""},
        {"closing_price": 1.8},
        {"final_score": 230},
        {"side": "HOME"},
    ],
)
def test_reject_bad_opening(env, change):
    path, _ = env
    with pytest.raises(ValueError):
        log.append("open", opening(**change), path=path)
    assert not path.exists()


def test_unique_game_and_actual_start(env):
    path, clock = env
    receipt = log.append("open", opening(), path=path)["head"]
    for entry in [
        opening(side="UNDER"),
        opening(game_id="other", bookmaker="Other Book"),
        opening(start="2026-12-21T00:00:00Z"),
    ]:
        with pytest.raises(ValueError, match="Duplicate"):
            log.append("open", entry, path=path)
    clock[0] = "2026-12-20T03:00:00Z"
    for change in [
        {"side": "UNDER"},
        {"bookmaker": "Other Book"},
        {"quoted_at": "2026-12-19T23:08:00Z"},
        {"quoted_at": "2026-12-19T10:00:00Z"},
        {"opening_sha256": "f" * 64},
    ]:
        with pytest.raises(ValueError):
            log.append("close", closing(receipt, **change), path=path)
    with pytest.raises(ValueError, match="Late opening"):
        log.append("settle", settlement(receipt, actual_start="2026-12-19T12:01:30Z"), path=path)
    log.append("close", closing(receipt), path=path)
    for change in [
        {"home_score": 104},
        {"home_score": -1},
        {"away_score": False},
        {"away_score": 100.0},
        {"actual_start": "2026-12-19T23:09:00Z"},
        {"final_at": "2026-12-19T23:08:00Z"},
    ]:
        with pytest.raises(ValueError):
            log.append("settle", settlement(receipt, **change), path=path)


def test_push_and_void_do_not_inflate_win_rate(env):
    path, clock = env
    receipts = []
    for i in range(5):
        data = opening(
            game_id=str(i), league="MLB", line=8, side="UNDER", price=2.1, start=f"2026-12-{20 + i}T01:00:00Z"
        )
        receipts.append(log.append("open", data, path=path)["head"])
    clock[0] = "2026-12-26T02:00:00Z"
    for i, home in enumerate((4, 5, 6)):
        data = settlement(
            receipts[i],
            home_score=home,
            away_score=3,
            actual_start=f"2026-12-{20 + i}T01:00:00Z",
            final_at=f"2026-12-{20 + i}T04:00:00Z",
        )
        log.append("settle", data, path=path)
    void = {
        "opening_sha256": receipts[3],
        "void_at": clock[0],
        "reason": "abandoned",
        "evidence_sha256": "a" * 64,
    }
    log.append("void", void, path=path)
    with pytest.raises(ValueError):
        log.append("settle", settlement(receipts[3]), path=path)
    g = log.summary(path=path)["groups"][0]
    assert [g[k] for k in ("wins", "losses", "pushes", "pending", "void")] == [1] * 5
    assert g["win_rate"] == 0.5 and g["roi"] == pytest.approx(0.1 / 3)
    assert g["remaining_to_300_settled"] == 297 and g["missing_close"] == 5
    assert g["win_rate_wilson_95"] == pytest.approx([0.09453, 0.90547], abs=0.00001)
    assert g["roi_approx_95_day_clustered"][0] < 0 < g["roi_approx_95_day_clustered"][1]


def test_receipt_and_truncation(env):
    path, _ = env
    head = log.append("open", opening(), path=path)["head"]
    raw = path.read_bytes()
    with pytest.raises(ValueError, match="head"):
        log.summary(path=path, expected_head=log.GENESIS)
    for mutation in [raw.replace(b"1.91", b"1.95"), raw[:-1], raw + raw]:
        path.write_bytes(mutation)
        with pytest.raises(ValueError):
            log.summary(path=path)
    path.write_bytes(b"")
    with pytest.raises(ValueError, match="head"):
        log.summary(path=path, expected_head=head)


def test_cli_and_separate_leagues(monkeypatch, capsys, env):
    path, _ = env
    source = path.with_suffix(".json")
    source.write_text(json.dumps(opening()))
    monkeypatch.setattr(sys, "argv", ["log", "open", str(source), "--path", str(path)])
    log.main()
    assert json.loads(capsys.readouterr().out)["status"] == "WATCH"
    log.append("open", opening(league="MLB", line=9), path=path)
    monkeypatch.setattr(sys, "argv", ["log", "summary", "--path", str(path)])
    log.main()
    obj = json.loads(capsys.readouterr().out)
    assert obj["games"] == 2 and len(obj["groups"]) == 2 and all(g["roi"] is None for g in obj["groups"])
