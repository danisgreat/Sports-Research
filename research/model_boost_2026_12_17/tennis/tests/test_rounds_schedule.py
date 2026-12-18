"""Regression tests for the quarterfinal and result-availability repairs."""
import importlib.util
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import data  # noqa: E402
import predict  # noqa: E402
import resolve  # noqa: E402
import tennis_schedule as ts  # noqa: E402


@pytest.mark.parametrize(("tour", "tier", "main"), [
    ("M", "G", "G"), ("W", "G", "G"), ("M", "C", "CH"), ("W", "C", "W125"),
    ("M", "A", "T"), ("W", "A", "T"),
])
def test_main_and_qualifying_rounds(tour, tier, main):
    for raw in ("QF", " qf ", "Quarterfinals", "Quarter-Final", "quarter final"):
        assert data.espn_round(raw) == "QF"
        assert data.level_label(tour, tier, raw, "main") == main
    for raw in ("Q1", "q2", "Q3", "Q4"):
        assert data.level_label(tour, tier, raw, "main") == main + "Q"
        assert data.espn_round(raw) == raw.upper()


def test_live_level_and_format():
    for suffix in ("Q1", "Q2", "Q3", "Q4", "Qualifying Final"):
        assert resolve.competition("US Open Men " + suffix)["level"] == "GQ"
    for suffix in ("QF", "quarterfinal", "Quarter-Final", "R16"):
        comp = resolve.competition("US Open Men " + suffix)
        assert comp["level"] == "G"
        assert resolve.best_of("M", comp["level"]) == 5
    assert resolve.best_of("M", "GQ") == 3
    assert resolve.competition("WTA 125 QF")["level"] == "W125"
    assert resolve.competition("ATP Challenger Q1")["level"] == "CHQ"


def test_late_known_same_day_retirement_and_duplicate_do_not_enter():
    d = date(2026, 12, 9).toordinal()
    earlier = [(d - 2, d, 19, 1, 0, False, False, "other")]
    blocked = [(d - 1, d + 10, 42, 3, 1, False, True, "pending"),
               (d, d, 30, 2, 0, False, True, "today"),
               (d - 1, d, 28, 1, 1, False, True, "rival")]
    assert ts.features(earlier + blocked, "rival", d) == ts.features(earlier, "rival", d)
    assert ts.features(earlier, "rival", d)["g_prev"] == 19
    after = [(ts.CUTOFF, ts.CUTOFF + 1, 24, 1, 0, False, True, "other")]
    assert ts.features(after, "", ts.CUTOFF + 2)["n7"] == 0


def test_training_uses_same_eligibility():
    spec = importlib.util.spec_from_file_location("tennis_edge_fit", HERE / "edge/edge.py")
    edge = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(edge)
    day = date(2026, 12, 7).toordinal()
    frame = pd.DataFrame([
        {"tour": "M", "pa": "p", "pb": str(i), "day_ord": day + i, "known_ord": known,
         "ga": 7, "gb": 10, "nsets": 3, "n_tb": 1, "best_of": 3, "status": "RET",
         "a_won": 0, "winner_conflict": False}
        for i, known in enumerate([day + 3, day + 2, day + 3])
    ])
    s = edge.schedule_features(frame, None)
    assert list(s.a_g_prev) == [0, 0, 17]
    assert list(s.a_ret60) == [0, 0, 1]
    assert list(s.b_ret60) == [0, 0, 0]
    assert not s.a_unk_win.any()


def test_schedule_option_is_price_independent_and_clamps_snapshot():
    game = {"competition": "ATP US Open", "round": "QF", "scheduled_start": "2026-11-16",
            "home": "Carlos Alcaraz", "away": "Ben Shelton"}
    offers = [{"family": "TOTAL", "side": "OVER", "line": "36.5"}]
    result = predict.predict(game, offers, variant="schedule")
    assert "M G best of 5" in result[0]["basis"]
    assert "snapshot 2026-11-01" in result[0]["basis"]
    assert predict.pick_snapshot(None)["date"] <= "2026-12-15"
    assert predict.pick_snapshot(None).get("strict_known") or not predict.pick_snapshot(None)["live"]
    priced = predict.predict(game, [dict(offers[0], odds=19.99)], as_of="2027-01-10", variant="schedule")
    assert result[0]["p"] == priced[0]["p"]
    assert result[0]["p_push"] == priced[0]["p_push"]
