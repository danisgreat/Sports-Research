"""pytest research/model_boost_2026_12_17/cricket/market/tests -q"""
import json
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

from predict_market import PARAMS, predict  # noqa: E402
from ml.one_chat_ops import contracts_for, parse_message  # noqa: E402

EXAMPLE = """Upcoming Cricket Game: MI Emirates vs Dubai Capitals, ILT20,
Estimated Game Time Start: 13 December 2026, 9:00 PM AEDT (can be delayed so continue the process as normal)


Emirates 1st Innings Runs at end of 20 overs Total: Over/Under 176.5 Runs
Emirates 1st Innings Runs at the end of 6 overs: Over/Under 54.5 Runs
"""
FUTURE = EXAMPLE.replace("13 December 2026", "20 December 2026")
PRIVATE = Path(os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/cricket"))


def _pairs(rows):
    by = {}
    for r in rows:
        by.setdefault(r["label"], []).append(r)
    return by


def _check(rows):
    assert rows
    for label, pair in _pairs(rows).items():
        assert len(pair) == 2
        for r in pair:
            assert 0 < r["p"] < 1 and 0 < r["market_p"] < 1 and 0 < r["p_model"] < 1, r
            assert "market-anchored" in r["basis"]
        s = sum(r["p"] for r in pair) + pair[0]["p_push"]
        assert abs(s - 1) < 2e-3, (label, s)
        assert abs(sum(r["market_p"] for r in pair) - 1) < 1e-6


def test_params_small_and_documented():
    f = HERE / "params" / "market_params.json"
    assert f.exists() and f.stat().st_size < 5_000_000
    assert {"w", "c", "q_clip", "fitted_on"} <= set(PARAMS)
    assert "development set only" in PARAMS["fitted_on"]


def test_owner_example():
    game = parse_message(FUTURE)
    rows = predict(game, contracts_for(game))
    _check(rows)
    assert {r["family"] for r in rows} == {"TEAM_TOTAL", "PERIOD"}
    assert all(r["market_p"] == 0.5 for r in rows)   # standard two-way line = the market's 50% point


def test_integer_line_push_and_toss_known():
    game = parse_message(FUTURE.replace("176.5", "170").replace("54.5", "50"))
    rows = predict(game, contracts_for(game), market={"named_bats_first": True})
    _check(rows)
    assert all(r["p_push"] > 0 for r in rows)
    assert all("toss known" in r["basis"] for r in rows)


def test_prices_move_the_market_point():
    game = parse_message(FUTURE)
    cons = contracts_for(game)
    label = cons[0]["label"]
    rows = predict(game, cons, market={"prices": {label: {"OVER": 1.70, "UNDER": 2.15}}})
    _check(rows)
    over = [r for r in rows if r["label"] == label and r["side"] == "OVER"][0]
    assert over["market_p"] > 0.5
    w = float(PARAMS["w"])
    if w < 1:   # with w = 1 the market point only enters through the line itself
        plain = [r for r in predict(game, cons) if r["label"] == label and r["side"] == "OVER"][0]
        assert over["p"] > plain["p"]


def test_market_shift_formula():
    """p equals the documented blend of the market point and the base model's probability."""
    import math
    game = parse_message(FUTURE)
    rows = predict(game, contracts_for(game))
    w, c, clip = float(PARAMS["w"]), float(PARAMS["c"]), float(PARAMS["q_clip"])
    for r in rows:
        if r["side"] != "OVER":
            continue
        q = min(max(r["p_model"], clip), 1 - clip)
        z = w * math.log(q / (1 - q)) + c
        assert abs(r["p"] / (1 - r["p_push"]) - 1 / (1 + math.exp(-z))) < 2e-3


def test_calibration_set_is_dated_before_use_and_carries_no_prices():
    import pandas as pd
    t = pd.read_csv(HERE / "results" / "market_dev_logged_lines.csv")
    assert not any("price" in c.lower() or "odds" in c.lower() for c in t.columns)
    assert PARAMS["fitted_on"].split(" to ")[1][:10] <= "2026-12-16"


@pytest.mark.skipif(not (PRIVATE / "features.parquet").exists(), reason="private tables not present")
def test_leakage_as_of_replay():
    """A replay as of 13 Dec 2026 must use the leak-free state (innings before that date only)."""
    game = parse_message(EXAMPLE)
    rows = predict(game, contracts_for(game), as_of="2026-12-13")
    _check(rows)
    assert all("state rebuilt from innings before 2026-12-13" in r["basis"] for r in rows)
    late = predict(game, contracts_for(game))
    assert any("warning" in r["basis"] for r in late)
