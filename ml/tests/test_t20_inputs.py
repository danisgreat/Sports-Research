"""Added T20 inputs: second-innings form and team-sheet player strength (ml/sport_models/t20_inputs.py)."""

import math
from datetime import date

import numpy as np
import pandas as pd
import pytest

from ml import slate
from ml.sport_models import chase, roll
from ml.sport_models import t20_inputs as inputs
from ml.tests.test_chase import frame
from ml.tests.test_roll import GROUP, later, snapshot

COMP = "Cricket/Test League"
SHEET_A = [f"a{k}" for k in range(11)]
SHEET_B = [f"b{k}" for k in range(11)]


def match(strong=1.0, chase_runs=150.0, six=45.0):
    """A's players score ``strong`` times the usual 1.3 runs a ball against B's bowlers."""
    return {
        "sheets": {"A": SHEET_A, "B": SHEET_B},
        "batting": [(p, 26.0 * strong, 20.0, 1.0) for p in SHEET_A[:6]],
        "bowling": [(p, 39.0 * strong, 24.0, 1.0) for p in SHEET_B[:5]],
        "chase": inputs.chase_of("A", "B", chase_runs, 120.0, six),
    }


def test_nothing_is_known_before_the_first_match():
    row = inputs.row(inputs.blank(), COMP, "A", "B")
    assert len(row) == len(inputs.NAMES)
    assert all(math.isnan(v) for v in row[:2] + row[3:5] + row[6:])
    assert row[2] == row[5] == 0


def test_second_innings_form_is_recorded_for_both_sides():
    state = inputs.blank()
    inputs.update(state, COMP, match(chase_runs=150.0, six=45.0))
    inputs.update(state, COMP, match(chase_runs=180.0, six=55.0))
    row = dict(zip(inputs.NAMES, inputs.row(state, COMP, "A", "B")))
    assert row["chase_six"] == pytest.approx(50) and row["chase_pace"] == pytest.approx(165)
    assert row["chase_games"] == pytest.approx(math.log1p(2))
    # B has only defended, so it has no chasing form of its own, and A has no defending form.
    other = dict(zip(inputs.NAMES, inputs.row(state, COMP, "B", "A")))
    assert math.isnan(other["chase_six"]) and other["chase_games"] == 0 and other["defend_games"] == 0
    assert row["defend_six"] == pytest.approx(50)


def test_a_short_or_unfinished_powerplay_is_handled():
    assert inputs.chase_of("A", "B", 20.0, 24.0, None) is None  # under five overs
    side, _, six, pace = inputs.chase_of("A", "B", 60.0, 60.0, float("nan"))
    assert side == "A" and six is None and pace == pytest.approx(120)


def test_team_sheet_strength_follows_the_players():
    strong, plain = inputs.blank(), inputs.blank()
    for _ in range(12):
        inputs.update(strong, COMP, match(strong=1.5))
        inputs.update(plain, COMP, match(strong=1.0))
    high = dict(zip(inputs.NAMES, inputs.row(strong, COMP, "A", "B")))
    level = dict(zip(inputs.NAMES, inputs.row(plain, COMP, "A", "B")))
    # Rates are relative to the competition, which here is these same players: a sheet cannot beat itself.
    assert high["sheet_bat_runs"] == pytest.approx(level["sheet_bat_runs"], abs=0.05)
    # A second side of unknown players is rated average, so the known strong batters stand out against it.
    state = inputs.blank()
    for _ in range(12):
        inputs.update(state, COMP, match(strong=1.0))
        inputs.update(state, COMP, {"sheets": {"C": [f"c{k}" for k in range(11)], "D": [f"d{k}" for k in range(11)]},
                                    "batting": [(f"c{k}", 40.0, 20.0, 0.0) for k in range(6)],
                                    "bowling": [(f"d{k}", 60.0, 24.0, 0.0) for k in range(5)]})
    row = dict(zip(inputs.NAMES, inputs.row(state, COMP, "C", "B")))
    weak = dict(zip(inputs.NAMES, inputs.row(state, COMP, "A", "D")))
    assert row["sheet_bat_runs"] > 1.1 > 0.95 > weak["sheet_bat_runs"]
    assert row["sheet_bat_dismissals"] < 1 < weak["sheet_bat_dismissals"]
    assert weak["sheet_bowl_runs"] > 1.1 and row["sheet_bat_known"] == pytest.approx(6 / 11)


def test_a_thin_sheet_is_not_rated():
    state = inputs.blank()
    inputs.update(state, COMP, {"sheets": {"A": SHEET_A[:8], "B": SHEET_B}})
    row = dict(zip(inputs.NAMES, inputs.row(state, COMP, "A", "B")))
    assert math.isnan(row["sheet_bat_runs"]) and row["sheet_bowl_runs"] == pytest.approx(1)


def test_inputs_describe_a_game_from_earlier_days_only():
    d = pd.DataFrame({"game_id": ["1", "2", "3"], "a": ["A", "A", "B"], "b": ["B", "B", "A"]})
    played = [(100, "1", COMP, match(chase_runs=150.0)), (100, "2", COMP, match(chase_runs=170.0)),
              (101, "3", COMP, match(chase_runs=190.0))]
    forward, reverse, state = inputs.extras(d, played=played)
    # Both games of day 100 see an empty record. The game of day 101 sees both.
    assert np.isnan(forward[0, 0]) and np.isnan(forward[1, 0]) and forward[0, 2] == forward[1, 2] == 0
    assert reverse[2, 2] == pytest.approx(math.log1p(2)) and reverse[2, 1] == pytest.approx(160)
    assert forward[2, 2] == 0  # B bats first in game 3 and has never chased
    assert state["chasing"][COMP]["A"][0] == 3


def test_the_earlier_fit_passes_through_unchanged():
    x = np.arange(5.0)
    assert inputs.extend({"model": {}}, COMP, "A", "B", x) is x
    state = inputs.blank()
    inputs.update(state, COMP, match())
    out = inputs.extend({"inputs": state}, COMP, "A", "B", x)
    assert len(out) == 5 + len(inputs.NAMES) and out[5] == pytest.approx(45)


def test_carry_forward_updates_added_inputs_with_a_one_day_lag():
    d = frame()
    blob, _, _ = snapshot(d.iloc[:200])
    blob["inputs"] = inputs.blank()
    width = len(blob["model"]["avg"])
    blob["model"] = {k: (v + [0.0] * len(inputs.NAMES) if k in ("avg", "scale") else
                         [c + [0.0] * len(inputs.NAMES) for c in v] if k == "coef" else v)
                     for k, v in blob["model"].items()}
    blob["model"]["scale"][width:] = [1.0] * len(inputs.NAMES)
    first_day = int(d.day.iloc[200])
    stored = {(GROUP, "m1"): {"day": first_day, **match(chase_runs=150.0)},
              (GROUP, "old"): {"day": int(d.day.iloc[150]), **match()},
              ("Cricket/Elsewhere", "m2"): {"day": first_day, **match()}}
    same_day, receipt = roll.forward(blob, date.fromordinal(first_day), [], stored)
    assert same_day["inputs"]["chasing"] == {} and receipt["chases"] == 0
    next_day, receipt = roll.forward(blob, date.fromordinal(first_day + 1), [], stored)
    assert next_day["inputs"]["chasing"][GROUP]["A"][0] == 1
    assert receipt["chases"] == 1 and receipt["team_sheets"] == 2
    assert blob["inputs"]["chasing"] == {}  # the stored fit is not changed
    # The extended design still reproduces the fitted update for the first-innings state.
    out, _ = roll.forward(blob, date.fromordinal(int(d.day.max()) + 5), later(d.iloc[200:]), stored)
    plain, _ = roll.forward({k: v for k, v in blob.items() if k != "inputs"} | {"model": snapshot(d.iloc[:200])[0]["model"]},
                            date.fromordinal(int(d.day.max()) + 5), later(d.iloc[200:]))
    assert out["state"] == plain["state"]


def test_refresh_keeps_team_sheets_and_player_lines():
    result = {
        "xi": [{"role": "listed", "team": "A", "player_id": "p1"}, {"role": "replacement_match", "team": "A", "player_id": "p9"},
               {"role": "listed", "team": "B", "player_id": "q1"}, {"role": "listed", "team": "B", "player_id": ""}],
        "bat": [{"player_id": "p1", "runs": 30, "balls": 20, "dismissed": "Y"}, {"player_id": "", "runs": 1, "balls": 1, "dismissed": "N"}],
        "bowl": [{"player_id": "q1", "runs_conceded": 28, "legal_balls": 24, "wickets": 2}],
    }
    out = slate.lines(result)
    assert out == {"sheets": {"A": ["p1"], "B": ["q1"]}, "batting": [["p1", 30.0, 20.0, 1.0]],
                   "bowling": [["q1", 28.0, 24.0, 2.0]]}


def test_chase_powerplay_rises_with_the_target():
    rng = np.random.default_rng(9)
    n = 4000
    first_total = rng.normal(160, 30, n).round()
    q = np.column_stack([np.full(n, 45.0), np.full(n, 1.5), np.full(n, 70.0), np.full(n, 45.0)])
    surprise = first_total - 160
    potential = (160 + rng.normal(0, 30, n)).round()
    won = potential >= first_total + 1
    d = pd.DataFrame({"v": first_total, "s_total": np.where(won, first_total + 1, potential), "s_won": won,
                      "s_done": True, "s_six": 45 + 2 + 0.1 * surprise + rng.normal(0, 8, n)})
    plain = chase.law(d, q, q, np.ones(n, bool))
    carried = chase.law(d, q, q, np.ones(n, bool), True)
    assert plain["six_carry"] == 0 and plain["six_shift"] == pytest.approx(2, abs=0.4)
    assert carried["six_carry"] == pytest.approx(0.1, abs=0.02) and carried["six_shift"] == pytest.approx(2, abs=0.4)
    # A first innings 30 above projection lifts the chasing side's six-over score by three.
    values = np.array([[40.0, 100.0], [44.0, 150.0], [45.0, 190.0]])
    rule = {"six_shift": 0.0, "six_carry": 0.1, "total_shift": 0.0, "carry": 0.0, "overshoot": [1.0, 0, 0, 0, 0, 0]}
    w = np.array([0.0, 0.0, 1.0])
    high = chase.second_mass(w, np.full(3, 1 / 3), values, 160.0, 44.5, 300.5, rule, 1)
    flat = chase.second_mass(w, np.full(3, 1 / 3), values, 160.0, 44.5, 300.5, dict(rule, six_carry=0.0), 1)
    assert high[2].sum() == pytest.approx(2 / 3) and flat[2].sum() == pytest.approx(1 / 3)


def test_published_fit_reads_and_is_the_reviewed_one(tmp_path, monkeypatch):
    monkeypatch.setattr(inputs, "STORE", tmp_path)  # use the published copy
    data = inputs.load()
    assert tuple(data["added_inputs"]) == inputs.NAMES and set(data["parts"]) == {"international", "domestic"}
    part, sha = inputs.model("Cricket/BBL")
    assert len(part["model"]["avg"]) == 28 + len(inputs.NAMES) and len(sha) == 64 and "Cricket/BBL" in part["archive"]
    assert sum(part["weights"]) == pytest.approx(1) and part["inputs"]["sheets"]["Cricket/BBL"]
    with pytest.raises(ValueError):
        inputs.model("Cricket/No Such League")
    blob, _, rule = chase.fitted("Cricket/BBL")
    assert "inputs" in blob and rule["six_carry"] > 0
    with pytest.raises(ValueError):
        chase.fitted("Cricket/BBL", "other")
