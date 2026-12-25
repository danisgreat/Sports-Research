"""pytest for the market-anchored baseball model (committed files only; no private data needed)."""

import json
import sys
from pathlib import Path

import pytest

MKT = Path(__file__).resolve().parents[1]
ROOT = MKT.parents[3]
sys.path.insert(0, str(MKT))
sys.path.insert(0, str(ROOT))

import predict_market as PM  # noqa: E402
from ml.one_chat_ops import contracts_for, parse_message  # noqa: E402

OWNER = """Upcoming Baseball Game: NY Yankees vs Boston Red Sox, MLB,
Estimated Game Time Start: 5 April 2027, 9:05 AM AEDT (can be delayed so continue the process as normal)

Yankees ML
Red Sox ML
Combined Total: Over/Under 8.5 Runs
"""

RUNLINE = """Upcoming Baseball Game: LA Angels @ Baltimore Orioles, MLB,
Estimated Game Time Start: 5 April 2027, 9:05 AM AEDT (can be delayed so continue the process as normal)

Angels +1.5
Orioles -1.5
Combined Total: Over/Under 8 Runs
"""

KBO = """Upcoming Baseball Game: Kiwoom Heroes vs Lotte Giants, Korea KBO,
Estimated Game Time Start: 5 April 2027, 6:30 PM AEDT (can be delayed so continue the process as normal)

Kiwoom Heroes ML
Lotte Giants ML
Combined Total: Over/Under 9.5 Runs
"""


def run(msg, as_of=None, market=None, **extra):
    g = parse_message(msg)
    g.update(extra)
    return PM.predict(g, contracts_for(g), as_of=as_of, market=market)


def pairs(rows):
    by = {}
    for r in rows:
        by.setdefault((r["family"], r["label"]), []).append(r)
    return [v for v in by.values() if len(v) == 2]


def check(rows):
    assert rows
    for r in rows:
        assert 0 < r["p"] < 1 and 0 <= r["p_push"] < 1 and 0 < r["market_p"] < 1, r
        assert "market model" in r["basis"]
    for a, b in pairs(rows):
        assert abs(a["p"] + b["p"] + a["p_push"] - 1) < 1e-6, (a["family"], a["p"], b["p"], a["p_push"])
        assert abs(a["market_p"] + b["market_p"] - 1) < 1e-9


def test_owner_example_close_and_open():
    for when in ("close", "open"):
        rows = run(OWNER, market={"when": when})
        check(rows)
        over = [r for r in rows if r["family"] == "TOTAL" and r["side"] == "OVER"][0]
        assert over["market_p"] == 0.5 and over["market_p_assumed"]
        assert 0.35 < over["p"] < 0.65  # anchored near the market's 0.5
        if when == "open":
            assert 0 < over["p_close_hat"] < 1 and isinstance(over["f3_signal"], bool)
        win = [r for r in rows if r["family"] == "WINNER"][0]
        assert "model-only" in win["basis"]  # no moneyline price: no anchor


def test_prices_anchor_moneyline_and_runline():
    m = {"when": "close", "prices": {"WINNER|HOME": -150, "WINNER|AWAY": 130, "HANDICAP|HOME": 140,
                                     "HANDICAP|AWAY": -160, "TOTAL|OVER": -105, "TOTAL|UNDER": -115}}
    rows = run(RUNLINE.replace("Angels +1.5\nOrioles -1.5", "Angels ML\nOrioles ML\nAngels +1.5\nOrioles -1.5"),
               market=m)
    check(rows)
    home_ml = [r for r in rows if r["family"] == "WINNER" and r["side"] == "HOME"][0]
    # at the close the frozen moneyline model is the market itself
    assert abs(home_ml["p"] / (1 - home_ml["p_push"]) - home_ml["market_p"]) < 1e-9
    assert not home_ml["market_p_assumed"]
    over = [r for r in rows if r["family"] == "TOTAL" and r["side"] == "OVER"][0]
    assert over["p_push"] > 0.05  # integer total 8


def test_non_mlb_is_model_only():
    rows = run(KBO)
    check(rows)
    assert all("not MLB" in r["basis"] for r in rows)


def test_params_small_and_no_prices():
    p = MKT / "params_market.json"
    assert p.stat().st_size < 5 * 1024 * 1024
    d = json.loads(p.read_text())
    assert set(d["fits"]) >= {"TOTAL|o|deploy_2014_2026", "TOTAL|c|dev_2014_2022"}
    assert "price" not in json.dumps(d["feature_means"])


def test_leakage_as_of_uses_only_earlier_state():
    import predict as P1
    as_of = "2025-06-01"
    tag = P1.snapshot_for(as_of)
    assert tag < as_of
    rows = run(OWNER, as_of=as_of, market={"when": "open"})
    check(rows)
    assert f"state {tag}" in rows[0]["basis"]
    # the frozen test fit used development years only
    d = json.loads((MKT / "params_market.json").read_text())
    assert d["dev_end"] == "2022-12-31"
    with pytest.raises(ValueError):
        P1.snapshot_for("2000-01-01")
