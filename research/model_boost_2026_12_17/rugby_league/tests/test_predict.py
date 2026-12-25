"""pytest research/model_boost_2026_12_17/rugby_league/tests/test_predict.py"""
import datetime as dt
import importlib.util
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

EXAMPLE = """Upcoming Rugby League Game: Australia vs New Zealand, Rugby League World Cup Finals,
Estimated Game Time Start: 15 November 2026, 7:35 PM AEDT (can be delayed so continue the process as normal)

Australia -3.5
New Zealand +3.5
Combined Total: Over/Under 41.5 Points"""

NRL_EXAMPLE = """Upcoming Rugby League Game: Penrith Panthers vs Melbourne Storm, NRL,
Estimated Game Time Start: 6 March 2027, 7:35 PM AEDT (can be delayed so continue the process as normal)

Panthers -2.0
Storm +2.0
Combined Total: Over/Under 44.0 Points"""

PRIVATE_TABLE = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_league/tables/GAMES.csv"


def _predict_mod():
    spec = importlib.util.spec_from_file_location("rl_predict", HERE / "predict.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _parse(text):
    from ml.one_chat_ops import contracts_for, parse_message
    g = parse_message(text)
    return g, contracts_for(g)


def _parse_after_history(P, text):
    game, contracts = _parse(text)
    game["scheduled_start"] = dt.date.fromordinal(P._load_committed()["last_day"] + 1).isoformat()
    return game, contracts


def _check(rows):
    assert rows
    by = {}
    for r in rows:
        assert r["p"] is not None and 0 < r["p"] < 1, r
        assert 0 <= r["p_push"] < 1
        assert r["basis"]
        by.setdefault((r["family"], r["line"].lstrip("+-") if r["family"] != "TOTAL" else r["line"]), []).append(r)
    for key, pair in by.items():
        if len(pair) == 2:
            a, b = pair
            assert abs(a["p"] + b["p"] + a["p_push"] - 1) < 1e-6, (key, a["p"], b["p"], a["p_push"])
            assert abs(a["p_push"] - b["p_push"]) < 1e-9


def test_owner_example_committed_params():
    P = _predict_mod()
    game, contracts = _parse_after_history(P, EXAMPLE)
    rows = P.predict(game, contracts)
    assert len(rows) == len(contracts) == 4
    _check(rows)
    assert "INTL" in rows[0]["basis"]


def test_nrl_whole_number_lines_push():
    P = _predict_mod()
    game, contracts = _parse_after_history(P, NRL_EXAMPLE)
    rows = P.predict(game, contracts)
    _check(rows)
    assert all(r["p_push"] > 0 for r in rows)          # 2.0 and 44.0 can land exactly


def test_unknown_team_falls_back_to_prior():
    P = _predict_mod()
    game, contracts = _parse_after_history(P, EXAMPLE.replace("New Zealand", "Atlantis Islanders"))
    rows = P.predict(game, contracts)
    _check(rows)
    assert "unknown team" in rows[0]["basis"]

def test_history_game_uses_replay(monkeypatch):
    P = _predict_mod()
    game, contracts = _parse(EXAMPLE)
    day = dt.date.fromordinal(P._load_committed()["last_day"])
    game["scheduled_start"] = day.isoformat()
    def replay(asof, pool):
        assert asof == day
        raise RuntimeError("replay called")
    monkeypatch.setattr(P, "_replay", replay)
    with pytest.raises(RuntimeError, match="replay called"):
        P.predict(game, contracts)

        
@pytest.mark.skipif(not PRIVATE_TABLE.exists(), reason="private results table not on this machine")
def test_as_of_uses_only_earlier_rows():
    P = _predict_mod()
    game, contracts = _parse(EXAMPLE)
    rows = P.predict(game, contracts, as_of="2026-11-15")
    _check(rows)
    st = P._replay(__import__("datetime").date(2026, 11, 15), "INTL")
    assert st["max_row_date"] < "2026-11-15"            # the final itself and anything later are excluded
    assert st["year"] == 2026                            # settings selected on 2020-2025 only
    # a later as-of sees the final's result and changes the state
    st2 = P._replay(__import__("datetime").date(2026, 11, 20), "INTL")
    assert st2["rows_used"] > st["rows_used"]
