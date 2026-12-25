"""pytest research/model_boost_2026_12_17/rugby_union/market/tests/test_market.py  (committed files only)."""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(ROOT))

import predict_market as PM  # noqa: E402

EXAMPLE = """Upcoming Rugby Union Game: Leinster vs Munster, URC,
Estimated Game Time Start: 27 December 2026, 6:00 AM AEDT (can be delayed so continue the process as normal)

Leinster -8.5
Munster +8.5
Combined Total: Over/Under 45.5 Points
"""


def _owner_example():
    try:
        from ml.one_chat_ops import contracts_for, parse_message
        g = parse_message(EXAMPLE)
        return g, contracts_for(g)
    except Exception:
        g = {"sport": "Rugby Union", "competition": "URC", "home": "Leinster", "away": "Munster",
             "scheduled_start": "2026-12-27T06:00:00+11:00", "neutral": False}
        cs = [dict(label="L1", family="HANDICAP", side="HOME", line="-8.5"),
              dict(label="L1", family="HANDICAP", side="AWAY", line="8.5"),
              dict(label="L2", family="TOTAL", side="OVER", line="45.5"),
              dict(label="L2", family="TOTAL", side="UNDER", line="45.5")]
        return g, cs


def _pairs_ok(rows):
    by = {}
    for r in rows:
        assert 0 < r["p"] < 1
        by.setdefault((r["label"], r["family"]), []).append(r)
    for (_, fam), rs in by.items():
        if len(rs) == 2:
            tot = rs[0]["p"] + rs[1]["p"] + (0 if fam == "WINNER" else rs[0]["p_push"])
            assert abs(tot - 1) < 1e-6
            if rs[0]["market_p"] == rs[0]["market_p"]:
                assert abs(rs[0]["market_p"] + rs[1]["market_p"] - 1) < 1e-9


def test_params_small_and_price_free():
    f = HERE / "params/market_params.json"
    assert f.stat().st_size < 5_000_000
    P = json.loads(f.read_text())
    assert P["dev_end"] <= "2022-12-31"
    assert set(P["families"]) == {"HANDICAP", "TOTAL", "WINNER"}


def test_owner_example():
    g, cs = _owner_example()
    rows = PM.predict(g, cs)
    assert len(rows) == len(cs)
    _pairs_ok(rows)
    for r in rows:
        assert r["market_p"] == 0.5          # standard two-way line without prices
        assert "basis" in r and r["basis"]


def test_prices_and_winner():
    g, cs = _owner_example()
    cs = list(cs) + [dict(label="L9", family="WINNER", side="HOME", line=""),
                     dict(label="L9", family="WINNER", side="AWAY", line="")]
    lab = cs[0]["label"]
    rows = PM.predict(g, cs, market={lab: {"HOME": 1.80, "AWAY": 2.00}, "L9": {"HOME": 1.20, "AWAY": 4.80}})
    _pairs_ok(rows)
    w = [r for r in rows if r["family"] == "WINNER" and r["side"] == "HOME"][0]
    assert 0.7 < w["market_p"] < 0.85 and 0.6 < w["p"] < 0.95
    h = [r for r in rows if r["label"] == lab and r["side"] == "HOME"][0]
    assert abs(h["market_p"] - (1 / 1.8) / (1 / 1.8 + 1 / 2.0)) < 1e-9
    # research variant (failed-test coefficients) still gives valid complements
    _pairs_ok(PM.predict(g, cs, market={"L9": {"HOME": 1.20, "AWAY": 4.80}}, variant="research"))


def test_leakage_as_of():
    g, cs = _owner_example()
    g = dict(g, scheduled_start="2024-03-01T06:00:00+11:00")
    rows = PM.predict(g, cs, as_of="2024-02-25")
    _pairs_ok(rows)
    m = re.search(r"state (\d{4}-\d{2}-\d{2})", rows[0]["basis"])
    assert m and m.group(1) <= "2024-02-25"      # the base model replays only results dated before as_of
    import predict as BASE
    b = BASE.predict(g, cs, as_of="2024-02-25")
    for r, q in zip(rows, b):
        dec = q["p"] / (1 - q["p_push"]) if q["family"] != "WINNER" else q["p"]
        assert abs(r["p_model"] - dec) < 1e-12
