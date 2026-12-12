"""Synthetic checks for sport-specific score projections and the request boundary."""

import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")
from ml.sport_models import cricket, engine, forecast, requests
from ml.sport_models.__main__ import pair_rows
from ml.sport_models.data import games


def test_no_same_day_or_future_box_information():
    d = pd.DataFrame(
        {
            "competition": "Basketball/NBL",
            "group": "Basketball/NBL",
            "a": "A",
            "b": "B",
            "neutral": False,
            "day": [1, 1, 2, 3],
            "known": [2, 2, 3, 4],
            "u": 2,
            "v": 160,
            "y": 1.0,
            "pf": 81,
            "pa": 79,
            "a_pace": 90.0,
            "b_pace": 93.0,
        }
    )
    x, _, _ = engine.design("basketball", d, ["pace"])
    d.loc[0, ["pf", "pa", "u", "y", "a_pace"]] = [10, 80, -70, 0, 72]
    after, _, _ = engine.design("basketball", d, ["pace"])
    np.testing.assert_equal(x[:2], after[:2])
    assert not np.allclose(x[2], after[2], equal_nan=True)


def test_cricket_phases_joint_and_push():
    paths = np.tile(
        [[45, 2, 64, 42, 45, 1, 65, 40], [45, 2, 64, 42, 50, 1, 80, 60], [45, 2, 64, 42, 40, 3, 50, 20]], (40, 1)
    )
    result = cricket.pair(paths, [45, 2, 64, 42], 45, 150)
    assert result["legs"]["6_push"] == pytest.approx(1 / 3)
    assert result["legs"]["20_push"] == pytest.approx(1 / 3)
    assert result["both_win_6_then_20"]["over/over"] == pytest.approx(1 / 3)
    assert result["both_win_6_then_20"]["under/over"] == 0
    assert sum(cricket.pair(paths, [45, 2, 64, 42], 45.5, 150.5)["both_win_6_then_20"].values()) == pytest.approx(
        1.0
    )
    with pytest.raises(ValueError):
        cricket.pair(paths, [45, 2, 64, 42], 45.25, 150)


def test_cricket_no_batting_and_bowling_mix():
    assert engine.keys("cricket", "T20", "A", "B") == ("T20", "bat/A", "bowl/B")
    ids = [str(i) for i in range(11)]
    assert np.isnan(cricket.squad_features(ids[:10], {})).all()
    assert cricket.squad_features(ids, {"0": [4, 4, 1, 1]}) == cricket.squad_features(
        ids[::-1], {"0": [4, 4, 1, 1]}
    )


def test_tennis_orientation_and_winner():
    table = np.tile([[2.0, 22.0, -1.0, 23.0, 1.0], [-1.0, 24.0, -4.0, 22.0, 0.0]], (60, 1))
    y, w = engine.distribution("tennis", table, [1.0, 21.0])
    y2, w2 = engine.distribution("tennis", table, [-1.0, 21.0])
    assert w @ y[:, 0] == pytest.approx(-(w2 @ y2[:, 0]))
    assert w @ y[:, 1] == pytest.approx(w2 @ y2[:, 1])
    _, z = forecast.effect("tennis", {"family": "WINNER", "side": "HOME"}, y)
    assert z[0] > 0 and y[0, 0] < 0


@pytest.mark.parametrize(
    "sport",
    [
        "soccer",
        "afl",
        "basketball",
        "ice_hockey",
        "baseball",
        "american_football",
        "tennis",
        "rugby_union",
        "rugby_league",
    ],
)
def test_two_different_quantities(sport):
    y = np.array([[2.0, 5.0, 1.0], [0.0, 2.0, 0.0]])
    contracts = pair_rows(sport, 0.5, 3.5)
    res = forecast.summarize(sport, y, np.array([0.75, 0.25]), contracts)
    i, j = res["best"]["indices"]
    assert i < 2 <= j and res["best"]["both_win"] == 0.75
    assert res["decision"] == "PASS"


def test_no_fake_corners():
    with pytest.raises(ValueError):
        forecast.effect("soccer", {"family": "CORNERS", "side": "OVER", "line": "10.5"}, np.ones((3, 3)))


def test_raw_t20_toss_and_evidence(monkeypatch):
    request = (games.ROOT / "research/form_model/example_requests.txt").read_text().split("-----")[2].strip()
    now = datetime(2026, 11, 27, 7, 0, tzinfo=timezone.utc)
    ctx = requests.context_template(request)[0]
    ctx.update(group=cricket.EXAMPLE)
    assert requests.process(request, [ctx], None, now)[0]["status"] == "PASS"
    for obs in ctx["evidence"].values():
        obs.update(
            observed=now.isoformat(),
            published=now.isoformat(),
            source="https://example.org/game",
            status="CONFIRMED",
            value="confirmed",
        )
    ctx["evidence"]["conditions"]["value"] = "FULL_20"
    ctx["evidence"]["not_started"]["value"] = "NOT_STARTED"
    ctx["evidence"]["toss"]["value"] = "AWAY"
    assert "first batting" in requests.process(request, [ctx], None, now)[0]["reason"]
    ctx["evidence"]["toss"]["value"] = "HOME"

    def fake(*args):
        assert args[5:7] == (58.5, 192.5)
        return {"decision": "REVIEW_ONLY_NO_LIVE_QUALIFICATION"}

    monkeypatch.setattr(requests, "t20", fake)
    assert requests.process(request, [ctx], None, now)[0]["status"].startswith("REVIEW")
    ctx["evidence"]["news"]["observed"] = "2027-01-01T00:00:00Z"
    assert requests.process(request, [ctx], None, now)[0]["status"] == "PASS"
    assert requests.process(request, [ctx], None, now.replace(year=2027))[0]["status"].startswith("START_PASSED")


def test_refuse_changed_snapshot(tmp_path):
    (tmp_path / "manifest.json").write_text(json.dumps({"outputs": {"afl.json": "wrong"}}))
    (tmp_path / "afl.json").write_text("{}")
    with pytest.raises(ValueError, match="Unverified"):
        forecast.read(tmp_path, "afl.json")


def test_capture_never_opens_completed_requests(tmp_path, monkeypatch):
    monkeypatch.setattr(requests.source_ladder, "walk", lambda *a: pytest.fail("opened past event"))
    original = (games.ROOT / "research/form_model/example_requests.txt").read_text().replace("2026", "2021")
    packet = requests.collect(original, tmp_path)
    assert len(packet["events"]) == 10
