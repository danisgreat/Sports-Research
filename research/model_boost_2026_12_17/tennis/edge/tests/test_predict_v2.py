"""pytest research/model_boost_2026_12_17/tennis/edge/tests -q   (committed files only)"""
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

import predict_v2 as P  # noqa: E402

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
    for (_, fam), pr in pairs.items():
        if len(pr) == 2:
            assert abs(pr[0]["p"] + pr[1]["p"] + pr[0]["p_push"] - 1) < 1e-5


def test_owner_example():
    g, c = request()
    rows = P.predict(g, c)
    assert len(rows) == 4
    check(rows)
    assert "v2 edge correction" in rows[0]["basis"]


def test_integer_line_push_kept():
    g = {"sport": "Tennis", "competition": "WTA Limoges", "home": "Alice Tubello", "away": "Jil Teichmann",
         "scheduled_start": "2026-11-16T00:00:00+11:00"}
    c = [{"label": "L1", "family": "HANDICAP", "side": "HOME", "line": "3"},
         {"label": "L1", "family": "HANDICAP", "side": "AWAY", "line": "-3"},
         {"label": "L2", "family": "TOTAL", "side": "OVER", "line": "21"},
         {"label": "L2", "family": "TOTAL", "side": "UNDER", "line": "21"}]
    rows = P.predict(g, c, as_of="2026-11-15")
    check(rows)
    assert all(r["p_push"] > 0 for r in rows)


def test_leakage_as_of():
    # features at a past date use only matches played on earlier days
    d = date(2026, 11, 10).toordinal()
    for key, hist in list(P.recent().items())[:500]:
        f = P.schedule(key, "", d)
        later = [h for h in hist if h[0] >= d]
        if later:
            trimmed = {key: [h for h in hist if h[0] < d]}
            old = P.recent.__wrapped__  # noqa: F841
            # recompute with the later matches removed: must be identical
            saved = P.recent
            P.recent = lambda: trimmed
            try:
                assert P.schedule(key, "", d) == f
            finally:
                P.recent = saved


def test_stale_data_goes_neutral():
    g = {"sport": "Tennis", "competition": "ITF W25", "home": "Alice Tubello", "away": "Jil Teichmann",
         "scheduled_start": "2026-12-20T10:00:00+11:00"}
    c = [{"label": "L1", "family": "TOTAL", "side": "OVER", "line": "20.5"},
         {"label": "L1", "family": "TOTAL", "side": "UNDER", "line": "20.5"}]
    rows = P.predict(g, c, as_of="2026-12-20")
    check(rows)
    assert "neutral" in rows[0]["basis"]
