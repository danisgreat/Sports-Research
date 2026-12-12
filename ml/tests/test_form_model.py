"""Small offline regression tests. Bulk data and a trained snapshot are not needed."""

import json
from datetime import date, datetime, timezone

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")
from ml.form_model import games
from ml.form_model.__main__ import forecast, verify
from ml.form_model.cards import card_predict, eligible, pairs, select
from ml.form_model.games import FEATURES, ROOT, digest, empty, replay
from ml.form_model.pregame import plan
from ml.form_model.scorelines import design, probabilities
from ml.form_model.train import split


def history():
    return pd.DataFrame(
        {
            "day": [10, 10, 11, 13],
            "known": [13, 13, 14, 16],
            "competition": "Basketball/NBL",
            "a": "Adelaide",
            "b": "Tasmania",
            "neutral": False,
            "margin": [4, 2, 7, 4],
            "surface": "",
            "y": 1.0,
            "result_for": [84, 95, 97, 88],
            "result_against": [80, 93, 90, 84],
        }
    )


def test_game_labels_do_not_enter_until_available():
    d = history()
    before, _, _ = replay(d, "basketball")
    d.loc[0, ["margin", "y"]] = [-20, 0.0]
    after, _, _ = replay(d, "basketball")
    assert before.shape == (4, len(FEATURES))
    np.testing.assert_equal(before[:3], after[:3])
    assert not np.array_equal(before[-1], after[-1])


def test_scorelines_exclude_both_games_of_doubleheader():
    d = history()
    x, _, _ = replay(d, "basketball")
    t, _, _ = design(d, x)
    d.loc[0, "result_for"] = 180
    changed, _, _ = design(d, x)
    np.testing.assert_equal(t[:2], changed[:2])
    assert changed[2, 1] > t[2, 1]


def test_train_boundary_and_draw():
    start = date(2026, 1, 1).toordinal()
    d = pd.DataFrame(
        {
            "day": [start - 1, start - 1, start, start],
            "known": [start, start + 1, start + 1, start + 1],
            "y": [1, 0, 0.5, 0],
        }
    )
    train, test = split(d, 2026)
    assert train.tolist() == [True, False, False, False]
    assert test.tolist() == [False, False, False, True]


def test_tennis_excludes_ambiguous_cross_year_dates(tmp_path, monkeypatch):
    files = []
    for i in range(4):
        fixture = pd.DataFrame(
            {
                "match_id": [2 * i, 2 * i + 1],
                "competition": "Tennis/ATP Tour",
                "outcome": "COMPLETED",
                "winner_wiki": f"Z{i}",
                "loser_wiki": "A",
                "games_w": 12,
                "games_l": 5,
                "surface": "Hard",
                "tourney_start": ["2025-11-10", "2025-12-30"],
            }
        )
        files.append(tmp_path / f"tour{i}.csv")
        fixture.to_csv(files[-1], index=False)
    monkeypatch.setattr(games, "sources", lambda _: files)
    d, count = games.load("tennis", date(2026, 12, 12))
    assert count == 8 and len(d) == 4
    assert d.a.eq("A").all() and d.y.eq(0).all()
    assert d.known.max() < date(2026, 1, 1).toordinal()


def test_push_and_dependence():
    archive = np.tile([[0.0, 5.0, 2.0, 6.0], [0.0, 5.0, 0.0, 4.0], [0.0, 5.0, -2.0, 2.0]], (40, 1))
    result = probabilities(archive, np.array([0.0, 5.0]), 0.0, 4.0, "over")
    assert result["both_win"] == pytest.approx(1 / 3)
    assert result["handicap_probabilities"]["push"] == pytest.approx(1 / 3)
    assert result["total_probabilities"]["push"] == pytest.approx(1 / 3)
    assert probabilities(archive, np.array([0.0, 5.0]), 0.0, 4.0, "under")["both_win"] == 0
    with pytest.raises(ValueError):
        probabilities(archive, np.array([0.0, 5.0]), 0.25, 4.0, "over")


def test_no_mix_of_drivers_and_no_settlement_filter():
    d = pd.DataFrame(
        {
            "row_id": list("abcd"),
            "card": "C",
            "rank": [0, 1, 2, 3],
            "p": [0.9, 0.7, 0.6, 0.55],
            "q": [0.8, 0.65, 0.59, 0.54],
            "family": ["TOTAL", "HANDICAP", "WINNER", "TOTAL"],
            "y": [1, 1, 1, np.nan],
        }
    )
    assert select(d, 0.5).row_id.tolist() == ["b", "d"]
    assert pd.isna(pairs(d, "shadow", 0.5).wins.iloc[0])
    assert pairs(d, "shadow", 0.58).empty


def test_symmetric_calibration_and_card_lag():
    d = pd.DataFrame(
        {"p": [0.65, 0.35], "day": pd.to_datetime(["2026-11-01", "2026-11-02"]), "rank": [1, 2], "y": [1, 0]}
    )
    q = card_predict({"method": "pooled", "coefficients": {"slope": 0.8}}, d)
    assert sum(q) == pytest.approx(1.0)
    assert len(eligible(d, date(2026, 11, 8))) == 1


def test_user_formats_and_hockey_endpoint():
    text = (ROOT / "research/form_model/example_requests.txt").read_text(encoding="utf-8")
    events = plan(text.replace("\n", "\\\n"), datetime(2026, 12, 12, tzinfo=timezone.utc))["events"]
    assert [len(e.get("contracts", [])) for e in events] == [4, 6, 4, 4, 4, 4, 0, 4, 0, 0]
    assert events[7]["game"]["home"] == "Vanderbilt"
    assert events[4]["contracts"][0]["family"] == "WINNER"
    assert "regulation" in events[4]["warning"]
    assert all(
        not e["picks"] and e["status"] in ("CHECK_INPUT", "START_PASSED_VERIFY_DELAY_OR_ARCHIVE") for e in events
    )


def test_inference_and_corrupted_artifact(tmp_path):
    team = {**empty(), "last": date(2026, 12, 4).toordinal(), "n": 1}
    data = {
        "sport": "basketball",
        "surfaces": [],
        "model": {"name": "elo"},
        "features": FEATURES,
        "through": "2026-12-12",
        "state": {"Basketball/NBL": {"A": team, "B": team}},
        "competitions": {"Basketball/NBL": "2026-12-04"},
    }
    path = tmp_path / "basketball.json"
    path.write_text(json.dumps(data))
    (tmp_path / "manifest.json").write_text(json.dumps({"test": {}, "outputs": {path.name: digest(path)}}))
    verify(tmp_path, inputs=False)
    assert forecast(tmp_path, "Basketball/NBL", "A", "B", date(2026, 12, 13), neutral=True)["p_first"] == 0.5
    for other, day in [("B", 12), ("C", 13), ("A", 13)]:
        with pytest.raises(ValueError):
            forecast(tmp_path, "Basketball/NBL", "A", other, date(2026, 12, day))
    path.write_text("{}")
    with pytest.raises(ValueError):
        verify(tmp_path, inputs=False)
