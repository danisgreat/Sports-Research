"""pytest research/model_boost_2026_12_17/soccer/market/tests -q   (committed files only; the as_of rebuild test needs
the private games table and is skipped without it)."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

import predict_market as PM  # noqa: E402

OWNER_EXAMPLE = """Upcoming Soccer/Football Game: Man United vs Coventry, English Premier League,
Estimated Game Time Start: 6 December 2026, 3:35 AM AEDT (can be delayed so continue the process as normal)

Combined First Half Goals: Over/Under 0.5 Goals;
Combined Total Goals: Over/Under 2.5 Goals;
Combined Total Corners: Over/Under 10.5 Corners;
"""


def _parsed(text=OWNER_EXAMPLE):
    from ml.one_chat_ops import contracts_for, parse_message
    g = parse_message(text.strip())
    return g, contracts_for(g)


def _pairs(rows):
    by = {}
    for r in rows:
        assert r["p"] is not None and 0 < r["p"] < 1, r
        assert 0 < r["market_p"] < 1 and r["anchor"] in ("prices", "standard_line", "none"), r
        assert isinstance(r["basis"], str) and r["basis"]
        by.setdefault((r["label"], r["family"], r["line"]), {})[r["side"]] = r
    for key, s in by.items():
        assert set(s) == {"OVER", "UNDER"}, key
        push = s["OVER"].get("p_push", 0.0) or 0.0
        assert abs(s["OVER"]["p"] + s["UNDER"]["p"] + push - 1) < 1e-5, key
        assert abs(s["OVER"]["market_p"] + s["UNDER"]["market_p"] - 1) < 1e-6, key
    return by


def test_owner_example_no_prices():
    g, cs = _parsed()
    rows = PM.predict(g, cs)
    assert len(rows) == 6
    by = _pairs(rows)
    for s in by.values():
        assert s["OVER"]["market_p"] == 0.5          # standard -110 line
        if s["OVER"]["anchor"] == "standard_line":
            assert abs(s["OVER"]["p"] - 0.5) < 0.05   # anchored near the market's even-money view
        else:
            assert s["OVER"]["p"] == s["OVER"]["p_model"]


def test_with_prices_market_dominates():
    g, cs = _parsed()
    market = {"L1": {"OVER": 1.33, "UNDER": 3.3}, "TOTAL": {"close": {"OVER": 1.62, "UNDER": 2.35}},
              "L3": {"OVER": 2.0}}
    rows = PM.predict(g, cs, market=market)
    by = _pairs(rows)
    for key, s in by.items():
        o = s["OVER"]
        assert o["anchor"] == "prices"
        assert abs(o["p"] - o["market_p"]) < 0.04, o      # b ~ 0.05: the price carries almost all the weight
        assert "ev_at_price" in o
    q = (1 / 1.62) / (1 / 1.62 + 1 / 2.35)
    assert abs(by[("L2", "TOTAL", "2.5")]["OVER"]["market_p"] - q) < 1e-6


def test_integer_line_push():
    g, cs = _parsed()
    for c in cs:
        if c["family"] == "CORNERS":
            c["line"] = "10"
    rows = PM.predict(g, cs, market={"CORNERS": {"OVER": 1.95, "UNDER": 1.85}})
    by = _pairs(rows)
    assert by[("L3", "CORNERS", "10")]["OVER"].get("p_push", 0) > 0.03


def test_params_fitted_on_development_years_only():
    """Leakage check: every fitted market parameter comes from games dated on or before 31 Dec 2022."""
    P = json.loads((HERE / "params" / "market_params.json").read_text())
    for fam, v in P.items():
        if fam == "blend_ou25":
            continue
        assert v["fit_to"] <= "2022-12-31", fam
    fz = json.loads((HERE / "results" / "market_frozen.json").read_text())
    assert fz["_meta"]["dev_end"] == "2022-12-31"
    b = P["blend_ou25"]
    assert abs(b["all"]["b"]) < 0.3 and 0.7 < b["all"]["a"] < 1.3
    assert (HERE / "params" / "market_params.json").stat().st_size < 5_000_000


def test_as_of_rebuild_uses_only_earlier_rows():
    sys.path.insert(0, str(HERE.parent))
    import export
    import predict as BASE
    if not (export.PRIV / "tables/games.parquet").exists():
        pytest.skip("private games table not available")
    g, cs = _parsed()
    as_of = "2024-03-01"
    teams, comps, pools, last = BASE.rebuild_state(as_of)
    assert last < as_of
    rows = PM.predict(g, cs, as_of=as_of)
    _pairs(rows)
    assert all(f"state {last}" in r["basis"] for r in rows)
