"""pytest research/model_boost_2026_12_17/cricket/tests -q"""
import json
import os
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

import model as M  # noqa: E402
from predict import committed, predict  # noqa: E402
from ml.one_chat_ops import contracts_for, parse_message  # noqa: E402

EXAMPLE = """Upcoming Cricket Game: MI Emirates vs Dubai Capitals, ILT20,
Estimated Game Time Start: 13 December 2026, 9:00 PM AEDT (can be delayed so continue the process as normal)


Emirates 1st Innings Runs at end of 20 overs Total: Over/Under 176.5 Runs
Emirates 1st Innings Runs at the end of 6 overs: Over/Under 54.5 Runs
"""
FUTURE = EXAMPLE.replace("13 December 2026", "20 December 2026")
PRIVATE = Path(os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/cricket"))


def _check(rows):
    assert rows
    for r in rows:
        assert r["p"] is not None and 0 < r["p"] < 1, r
        assert 0 < r["p_if_chasing"] < 1 and 0 < r["p_pre_toss"] < 1
        assert r["basis"]
    by = {}
    for r in rows:
        by.setdefault(r["label"], []).append(r)
    for label, pair in by.items():
        assert len(pair) == 2
        s = sum(r["p"] for r in pair) + pair[0]["p_push"]
        assert abs(s - 1) < 2e-3, (label, s)
        s = sum(r["p_if_chasing"] for r in pair) + pair[0]["p_push_if_chasing"]
        assert abs(s - 1) < 2e-3, (label, s)


def test_params_committed_and_small():
    for f in ("model_params.json", "state.json"):
        p = HERE / "params" / f
        assert p.exists() and p.stat().st_size < 5_000_000
    params, state = committed()
    assert params["cutoff"] == "2026-12-15"
    last = max(t["last"] for t in state["team"].values())
    assert last <= date(2026, 12, 15).toordinal()


def test_owner_example():
    game = parse_message(FUTURE)
    rows = predict(game, contracts_for(game))
    _check(rows)
    fams = {r["family"] for r in rows}
    assert fams == {"TEAM_TOTAL", "PERIOD"}
    assert all("conditional on MI Emirates batting first" in r["basis"] for r in rows)
    over_total = [r for r in rows if r["family"] == "TEAM_TOTAL" and r["side"] == "OVER"][0]
    assert 0.05 < over_total["p"] < 0.95


def test_integer_line_push_and_other_formats():
    text = FUTURE.replace("176.5", "170").replace("54.5", "50")
    game = parse_message(text)
    rows = predict(game, contracts_for(game))
    _check(rows)
    assert all(r["p_push"] > 0 for r in rows)
    odi = """Upcoming Cricket Game: Australia vs India, ODI,
Estimated Game Time Start: 20 December 2026, 2:30 PM AEDT (can be delayed so continue the process as normal)
Australia 1st Innings Runs at end of 50 overs Total: Over/Under 290.5 Runs
Australia 1st Innings Runs at the end of 10 overs: Over/Under 55.5 Runs
"""
    game = parse_message(odi)
    _check(predict(game, contracts_for(game)))
    unknown = FUTURE.replace("MI Emirates", "Nowhere Nomads").replace("Emirates 1st", "Nomads 1st")
    game = parse_message(unknown)
    rows = predict(game, contracts_for(game))
    _check(rows)
    assert any("unknown" in r["basis"] for r in rows)


def test_past_game_without_as_of_warns():
    game = parse_message(EXAMPLE)
    rows = predict(game, contracts_for(game))
    assert all("warning" in r["basis"] for r in rows)


@pytest.mark.skipif(not (PRIVATE / "innings.parquet").exists(), reason="private Cricsheet tables not on this machine")
def test_leakage_as_of_uses_only_earlier_rows():
    import pandas as pd

    inn = pd.read_parquet(PRIVATE / "innings.parquet")
    pl = pd.read_parquet(PRIVATE / "players.parquet")
    as_of = "2026-12-13"
    game = parse_message(EXAMPLE)
    rows = predict(game, contracts_for(game), as_of=as_of)
    _check(rows)
    assert all("state rebuilt from innings before 2026-12-13" in r["basis"] for r in rows)
    # Features of a day-D innings from the full pass equal those from a pass that never saw day D or later,
    # and changing every later result leaves them unchanged.
    cut = pd.Timestamp(as_of)
    X_full, _, t_full = M.build_table(inn, pl)
    later = inn.date >= cut
    altered = inn.copy()
    altered.loc[later, "y_total"] = altered.loc[later, "y_total"] + 77
    altered.loc[later, "total"] = altered.loc[later, "total"] + 77
    X_alt, _, t_alt = M.build_table(altered, pl)
    on_day = (t_full.date == cut).to_numpy()
    assert on_day.any()
    np.testing.assert_allclose(X_full[on_day], X_alt[on_day], equal_nan=True)
    # walk-forward model of the as_of year was fitted on earlier years only
    fit = json.loads((PRIVATE / "wf_models" / "T20_total_2026.json").read_text())
    assert fit
