"""pytest research/model_boost_2026_12_17/soccer/improve_model/tests -q
(committed files only; the as_of rebuild test needs the private frame and is skipped without it)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

IMP = Path(__file__).resolve().parents[1]
SOC = IMP.parent
ROOT = SOC.parents[2]
for p in (str(IMP), str(SOC), str(SOC / "best"), str(SOC / "best" / "tests"), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

import predict_best as PB  # noqa: E402
import predict_improved as PI  # noqa: E402
from ml.one_chat_ops import contracts_for, parse_message  # noqa: E402
from test_best import ALL_INFO, SOCCER, _pairs  # noqa: E402

KEYS = {"p", "p_model", "market_p", "market_p_assumed", "info_used", "info_missing", "quality", "bet", "basis"}


def _run(text, fn=PI.predict, **kw):
    g = parse_message(text.strip())
    return g, fn(g, contracts_for(g), **kw)


def test_same_outputs_as_best_no_info():
    _, rows = _run(SOCCER)
    _, best = _run(SOCCER, fn=PB.predict)
    assert len(rows) == len(best) == 6
    _pairs(rows)
    for r, b in zip(rows, best):
        assert KEYS <= set(r) and set(b) <= set(r)
        assert (r["label"], r["family"], r["side"], r["line"]) == (b["label"], b["family"], b["side"], b["line"])
        assert r["p"] == r["p_model"] and r["quality"] == b["quality"] == "PARTIAL"
        assert r["info_missing"] == b["info_missing"] and r["bet"] == "NO BET"
        assert abs(r["p"] - b["p"]) < 0.08                    # a layer on the same model, not a new model
        assert r["basis"].startswith("IMPROVED ")


def test_all_info_close_wins_and_lineups_used():
    g, rows = _run(SOCCER + ALL_INFO)
    by = _pairs(rows)
    tot = by[("L2", "TOTAL", "2.5")]["OVER"]
    q_close = (1 / 1.75) / (1 / 1.75 + 1 / 2.10)
    assert abs(tot["p"] - q_close) < 1e-6 and tot["quality"] == "FULL"
    _, rows0 = _run(SOCCER)
    for r, r0 in zip(rows, rows0):
        assert "lineups" in r["info_used"]
        assert "Lineups used" in r["basis"]
        assert not r["bet"].startswith("BET")
    # the starting-XI term moves p_model (frozen development-year coefficients)
    assert any(abs(r["p_model"] - r0["p_model"]) > 1e-4 for r, r0 in zip(rows, rows0))


def test_price_blend_runs_on_improved_model():
    _, rows = _run(SOCCER + "\nPrice: Over 2.5 @ 1.80; Under 2.5 @ 2.02")
    o = _pairs(rows)[("L2", "TOTAL", "2.5")]["OVER"]
    q = (1 / 1.80) / (1 / 1.80 + 1 / 2.02)
    assert abs(o["p"] - q) < abs(o["p_model"] - q) and o["quality"] == "FULL"


def test_bet_never_BET():
    assert PB.PASSED_RULES == ()
    _, rows = _run(SOCCER + "\nPrice: Over 2.5 @ 2.60; Under 2.5 @ 1.50\nClose: Over 2.5 @ 1.90; Under 2.5 @ 1.90")
    for r in rows:
        assert r["bet"] == "NO BET" or r["bet"].startswith("WATCH: ")


def test_integer_line_push_and_unknown_team():
    msg = SOCCER.replace("Over/Under 2.5 Goals", "Over/Under 3 Goals")
    _, rows = _run(msg)
    o = _pairs(rows)[("L2", "TOTAL", "3")]["OVER"]
    assert o["p_push"] > 0.05
    _, rows = _run(SOCCER.replace("Man United vs Coventry", "Zzqx Athletic vs Qqzy Rovers"))
    _pairs(rows)
    assert all(r["quality"] == "MINIMAL" for r in rows)


def test_frozen_fits_use_earlier_years_only():
    meta = json.loads((IMP / "params/layer.json").read_text())
    for f, fits in meta["fits"].items():
        for y, fit in fits.items():
            a, b = (int(v) for v in fit["train_years"].split("-"))
            assert b == int(y) - 1 and a == int(y) - meta["win"]
    fr = json.loads((IMP / "results/improve_frozen.json").read_text())
    assert fr["frozen_at_utc"] < "2026-12-18 08:09"          # written before validate_improved first ran


def test_leakage_as_of_rebuild():
    priv = Path.home() / "sports_private_data/model_boost_2026_12_17/soccer/improve_model/frame.parquet"
    if not priv.exists():
        pytest.skip("private frame not present")
    _, past = _run(SOCCER, as_of="2024-03-01")
    _, now = _run(SOCCER)
    _pairs(past)
    assert "(fit 2024)" in past[0]["basis"] and "(fit 2027)" in now[0]["basis"]
    st = PI._rebuilt_states("2024-03-01")
    assert max(v[3] for d in st.values() for v in d.values()) < 19783   # 2024-03-01 = day 19783 since 1970
    assert any(abs(a["p"] - b["p"]) > 1e-4 for a, b in zip(past, now))
