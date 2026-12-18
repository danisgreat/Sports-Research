"""pytest for the NHL market-anchored layer: committed params only, the owner's example request, complementary sides,
prices as inputs, and leakage checks (fit window, as_of inside the window)."""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.abspath(os.path.join(HERE, "../../../.."))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

import predict_market as PM  # noqa: E402

EXAMPLE = """Upcoming Ice Hockey Game: NY Rangers @ PHI Flyers, NHL,
Estimated Game Time Start: 17 December 2026, 11:37 PM AEDT (can be delayed so continue the process as normal)
(including OT)
Rangers +1.5
Flyers -0.5/ML
Combined Total: Over/Under 5.5 Goals
"""


def _example():
    from ml.one_chat_ops import parse_message, contracts_for
    g = parse_message(EXAMPLE)
    return g, contracts_for(g)


def _pairs_sum_to_one(rows):
    by = {}
    for r in rows:
        by.setdefault((r["label"], r["family"]), []).append(r)
    for pair in by.values():
        assert len(pair) == 2
        tot = sum(r["p"] for r in pair) + pair[0].get("p_push", 0.0)
        assert abs(tot - 1) < 1e-6, pair


def test_owner_example_no_prices():
    g, cons = _example()
    rows = PM.predict(g, cons)
    assert len(rows) == len(cons) == 6
    for r in rows:
        assert 0 < r["p"] < 1, r
        assert r["market_p"] == 0.5
        assert 0 < r["model_p"] < 1
        assert "line-only layer" in r["basis"], r["basis"]
    _pairs_sum_to_one(rows)


def test_owner_example_with_prices():
    g, cons = _example()
    market = {"prices": {"L1": {"HOME": 2.60, "AWAY": 1.53}, "L2": {"HOME": -135, "AWAY": "+115"},
                         "L3": {"OVER": 1.95, "UNDER": 1.87}}}
    rows = PM.predict(g, cons, market=market)
    _pairs_sum_to_one(rows)
    ml_home = [r for r in rows if r["label"] == "L2" and r["side"] == "HOME"][0]
    a, b = 1 / (1 + 100 / 135), 1 / 2.15
    assert abs(ml_home["market_p"] - a / (a + b)) < 1e-9
    for r in rows:
        assert 0 < r["p"] < 1
        assert "market layer" in r["basis"]
        # anchored to the market: never far from the de-margined price
        assert abs(r["p"] - r["market_p"]) < 0.08, r


def test_one_sided_price_and_integer_total():
    g, _ = _example()
    cons = [dict(label="T", family="TOTAL", side=s, line="6", endpoint="FULL_GAME_INCL_OT_SO") for s in ("OVER", "UNDER")]
    rows = PM.predict(g, cons, market={"prices": {"T": {"OVER": 2.05}}})
    assert rows[0]["p_push"] > 0.05
    assert abs(rows[0]["p"] + rows[1]["p"] + rows[0]["p_push"] - 1) < 1e-6


def test_fit_window_is_development_only():
    P = json.load(open(os.path.join(HERE, "params_market.json")))
    assert P["fit_window"][1] <= "2022-12-31"
    assert os.path.getsize(os.path.join(HERE, "params_market.json")) < 5_000_000


def test_leakage_as_of_inside_fit_window():
    """as_of before the end of the fit window must not use the fitted layer (it saw those games)."""
    g, cons = _example()
    try:
        rows = PM.predict(g, cons, as_of="2021-02-01", market={"prices": {"L3": {"OVER": 1.95, "UNDER": 1.87}}})
    except ValueError as e:  # base model replay needs the private results table
        pytest.skip(str(e))
    tot = [r for r in rows if r["label"] == "L3"]
    for r in tot:
        assert "fitted layer not used" in r["basis"]
        assert abs(r["p"] - r["market_p"]) < 1e-9
    _pairs_sum_to_one(rows)
