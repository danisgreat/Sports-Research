"""pytest research/model_boost_2026_12_17/tennis/market/tests -q   (committed files only)"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

import predict_market as M  # noqa: E402

EXAMPLE = """Upcoming Tennis Match: Alice Tubello vs Jil Teichmann, WTA Limoges,
Estimated Game Time Start: 16 November 2026, 12:00 AM AEDT (can be delayed so continue the process as normal)

Tubello Handicap Games Spread: +3.5
Teichmann Handicap Games Spread: -3.5
Combined Total: Over/Under 20.5 Games
"""


def request():
    from ml.one_chat_ops import contracts_for, parse_message
    g = parse_message(EXAMPLE)
    return g, contracts_for(g)


def check(rows):
    pairs = {}
    for r in rows:
        assert r["p"] is not None and 0 < r["p"] < 1
        pairs.setdefault((r["label"], r["family"]), []).append(r)
    for pr in pairs.values():
        if len(pr) == 2:
            assert abs(pr[0]["p"] + pr[1]["p"] + pr[0]["p_push"] - 1) < 1e-5
            if pr[0]["market_p"] is not None:
                assert abs(pr[0]["market_p"] + pr[1]["market_p"] - 1) < 1e-5


def test_owner_example():
    g, c = request()
    rows = M.predict(g, c)
    assert len(rows) == 4
    check(rows)
    for r in rows:
        assert r["market_p"] == 0.5                      # the request line is the market's 50% point
        assert "NOT price-tested" in r["basis"]
        # the market-anchored p sits between the market and the v2 model, much nearer the market
        assert abs(r["p"] - 0.5) <= abs(r["p_v2"] - 0.5) + 0.02


def test_prices_and_pushes():
    g = {"sport": "Tennis", "competition": "WTA Limoges", "home": "Alice Tubello", "away": "Jil Teichmann",
         "scheduled_start": "2026-11-16T00:00:00+11:00"}
    c = [{"label": "L1", "family": "HANDICAP", "side": "HOME", "line": "3"},
         {"label": "L1", "family": "HANDICAP", "side": "AWAY", "line": "-3"},
         {"label": "L2", "family": "TOTAL", "side": "OVER", "line": "21", "price": -120},
         {"label": "L2", "family": "TOTAL", "side": "UNDER", "line": "21", "price": 1.80},
         {"label": "W", "family": "WINNER", "side": "HOME", "line": ""},
         {"label": "W", "family": "WINNER", "side": "AWAY", "line": ""}]
    rows = M.predict(g, c, as_of="2026-11-15", market={"winner": {"HOME": 2.4, "AWAY": 1.6}})
    check(rows)
    assert all(r["p_push"] > 0 for r in rows[:4])
    assert rows[2]["market_p"] != 0.5 and rows[4]["market_p"] < 0.5


def test_winner_without_odds_is_model_only():
    g, _ = request()
    c = [{"label": "W", "family": "WINNER", "side": "HOME", "line": ""},
         {"label": "W", "family": "WINNER", "side": "AWAY", "line": ""}]
    rows = M.predict(g, c)
    check(rows)
    assert rows[0]["market_p"] is None and "no match odds" in rows[0]["basis"]


def test_leakage_as_of():
    """A past as_of uses only matches before that day: deleting later matches from the log changes nothing."""
    g, c = request()
    as_of = "2026-11-10"
    before = M.predict(g, c, as_of=as_of)
    from datetime import date
    d = date.fromisoformat(as_of).toordinal()
    saved = M.P2.recent
    trimmed = {k: [h for h in v if h[0] < d] for k, v in saved().items()}
    M.P2.recent = lambda: trimmed
    try:
        after = M.predict(g, c, as_of=as_of)
    finally:
        M.P2.recent = saved
    assert [r["p"] for r in before] == [r["p"] for r in after]


def test_params_small_and_frozen():
    f = HERE / "params_market.json"
    assert f.stat().st_size < 5_000_000
    p = json.loads(f.read_text())
    assert p["demargin"] == "power"
    assert 0 <= p["deploy"]["k1_model_minus_market"] < 1
