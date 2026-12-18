"""pytest research/model_boost_2026_12_17/rugby_league/market/tests/test_market.py"""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))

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


def _mod():
    spec = importlib.util.spec_from_file_location("rl_predict_market", HERE / "predict_market.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _parse(text):
    from ml.one_chat_ops import contracts_for, parse_message
    g = parse_message(text)
    return g, contracts_for(g)


def _check(rows):
    assert rows
    pairs = {}
    for r in rows:
        assert r["p"] is not None and 0 < r["p"] < 1, r
        assert 0 <= r["p_push"] < 1
        assert r["basis"].startswith("market-anchored")
        assert "market_p" in r
        pairs.setdefault(r["label"], []).append(r)
    for lab, pr in pairs.items():
        if len(pr) == 2:
            a, b = pr
            assert abs(a["p"] + b["p"] + a["p_push"] - 1) < 1e-9, lab
            if a["market_p"] is not None:
                assert abs(a["market_p"] + b["market_p"] - 1) < 1e-9


def test_owner_example():
    g, cs = _parse(EXAMPLE)
    rows = _mod().predict(g, cs)
    _check(rows)
    for r in rows:
        assert r["market_p"] == 0.5          # standard two-way line, no prices given


def test_nrl_whole_number_lines_and_prices():
    g, cs = _parse(NRL_EXAMPLE)
    m = _mod()
    rows = m.predict(g, cs)
    _check(rows)
    assert any(r["p_push"] > 0 for r in rows)
    rows2 = m.predict(g, cs, market={"HANDICAP": {"HOME": 1.80, "AWAY": 2.05}, "TOTAL": {"OVER": 1.95, "UNDER": 1.95}})
    _check(rows2)
    h = [r for r in rows2 if r["family"] == "HANDICAP" and r["side"] == "HOME"][0]
    assert abs(h["market_p"] - (1 / 1.80) / (1 / 1.80 + 1 / 2.05)) < 1e-9


def test_market_anchor_shrinks_toward_market():
    """The fitted blend leans on the market: the anchored p is closer to market_p than the score model's p."""
    g, cs = _parse(NRL_EXAMPLE)
    for r in _mod().predict(g, cs):
        live = 1 - r["p_push"]
        assert abs(r["p"] / live - r["market_p"]) <= abs(r["p_model"] / live - r["market_p"]) + 1e-9


def test_params_small_and_dev_only():
    par = json.loads((HERE / "params_market.json").read_text())
    assert (HERE / "params_market.json").stat().st_size < 5_000_000
    for fam in ("HANDICAP", "TOTAL", "WINNER"):
        assert "before 2024-08-11" in par[fam]["deploy_blend"]["fitted_on"]


@pytest.mark.skipif(not PRIVATE_TABLE.exists(), reason="private results table not on this machine")
def test_leakage_as_of():
    """as_of in the past rebuilds the score model's state from earlier results only (same as predict.py)."""
    g, cs = _parse(NRL_EXAMPLE.replace("6 March 2027", "10 March 2024"))
    m = _mod()
    a = m.predict(g, cs, as_of="2024-03-01")
    base = m._base().predict(g, cs, as_of="2024-03-01")
    for r, b in zip(a, base):
        assert abs(r["p_model"] - b["p"]) < 1e-12
        assert "state through 2024-02" in b["basis"] or "state through 2023" in b["basis"]
