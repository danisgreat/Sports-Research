"""Regression checks against the committed exam and synthetic back-to-backs."""

import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest

HERE = Path(__file__).resolve().parent


def load_file(name, file):
    spec = importlib.util.spec_from_file_location(name, file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


build = load_file("exam_build", HERE / "build.py")


@pytest.mark.parametrize(
    ("contract", "family", "side", "line"),
    [
        ("Motor U20 −1.5 goals", "HANDICAP", "HOME", -1.5),
        ("Liberec U20 +1.5 goals", "HANDICAP", "AWAY", 1.5),
        ("Motor U19 ML", "WINNER", "HOME", None),
        ("Motor U21 over 3.5", "TEAM_TOTAL", "OVER", 3.5),
        ("U20.5", "TOTAL", "UNDER", 20.5),
        ("U20", "TOTAL", "UNDER", 20),
        ("O20", "TOTAL", "OVER", 20),
    ],
)
def test_age_class(contract, family, side, line):
    result, reason = build.parse_contract(
        contract, "Ice Hockey", "Motor U20", "Liberec U20"
    )
    assert not reason
    assert (result[0], result[3], result[4]) == (family, side, line)


def test_source_sides_and_complements():
    rows = build.read(HERE / "BOOK_LINES.csv")
    spreads = {
        (r["card_id"], r["side"], r["line"], r["synthetic_side"], r["result"])
        for r in rows
        if r["card_id"] in {"P-655", "P-702"} and r["family"] == "HANDICAP"
    }
    assert spreads == {
        ("P-655", "HOME", "-1.5", "0", "WIN"),
        ("P-655", "AWAY", "1.5", "0", "LOSS"),
        ("P-702", "HOME", "4.5", "0", "WIN"),
        ("P-702", "AWAY", "-3.5", "0", "LOSS"),
        ("P-702", "AWAY", "-4.5", "1", "LOSS"),
        ("P-702", "HOME", "3.5", "1", "WIN"),
    }
    assert all(r["line"] != "20" for r in rows if r["sport"] == "Ice Hockey")
    assert [
        r["family"] for r in rows if r["contract"] == "Maccabi Herzliya U19 ML"
    ] == ["WINNER"]


def test_ahl_identity_without_scores(monkeypatch):
    directory = HERE.parent / "ice_hockey"
    original_path = sys.path.copy()
    monkeypatch.setattr(sys, "path", original_path)
    for name in ("model", "predict"):
        monkeypatch.setitem(
            sys.modules, name, load_file("exam_" + name, directory / (name + ".py"))
        )
    validate = load_file("exam_validate", directory / "validate.py")
    exam = build.read(HERE / "BOOK_LINES.csv")
    for event in build.read(HERE / "AHL_SCHEDULE.csv"):
        if event["card_id"] == "AHL:1029508":
            continue
        card = next(r for r in exam if r["card_id"] == event["card_id"])
        assert card["date"] == event["local_date"]
        sample = pd.DataFrame([card])[
            ["competition", "card_id", "home", "away", "date"]
        ]
        when = pd.Timestamp(event["scheduled_utc"] or "2026-10-02T23:00:00Z")
        days = [when + pd.Timedelta(days=n) for n in (-1, 0, 1)]
        games = pd.DataFrame(
            [
                {
                    "ts": int(d.timestamp()),
                    "date": d.date().isoformat(),
                    "comp": "AHL",
                    "home": card["home"],
                    "away": card["away"],
                }
                for d in days
            ]
        )
        assert validate.match_games(sample, games)["idx"].iloc[0] == 1
        assert (
            validate.match_games(sample, games.iloc[[0, 2]].reset_index(drop=True))[
                "idx"
            ].iloc[0]
            == -1
        )
        duplicate = games.iloc[[1, 1]].reset_index(drop=True)
        assert validate.match_games(sample, duplicate)["idx"].iloc[0] == -1


def test_cutoff_and_rebuild(tmp_path):
    build.main(["--out", str(tmp_path)])
    for name in ("BOOK_LINES.csv", "EXCLUDED.csv", "DUPLICATES.csv", "HELD_OUT.csv"):
        assert (tmp_path / name).read_text(encoding="utf8") == (HERE / name).read_text(
            encoding="utf8"
        )
    held = build.read(tmp_path / "HELD_OUT.csv")
    assert len(held) == 104
    assert sum(r["cutoff_reason"] == "START_AFTER_CUTOFF" for r in held) == 100
    assert {
        r["card_id"]
        for r in held
        if r["cutoff_reason"] == "FINISH_BY_CUTOFF_UNVERIFIED"
    } == {"SPORTYBELL:3879999"}
    assert all(
        r["date"] < "2026-12-15" for r in build.read(tmp_path / "BOOK_LINES.csv")
    )
