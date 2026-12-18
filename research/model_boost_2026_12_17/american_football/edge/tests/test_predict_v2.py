"""pytest for predict_v2 (edge round, 18 Dec 2026)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EDGE = os.path.dirname(HERE)
FOLDER = os.path.dirname(EDGE)
ROOT = os.path.abspath(os.path.join(FOLDER, "../../.."))
sys.path.insert(0, ROOT)
sys.path.insert(0, EDGE)

import predict_v2 as P2  # noqa: E402

OWNER = """Upcoming American Football Game: Alabama @ Vanderbilt, NCAAF,
Estimated Game Time Start: 15 November 2026, 4:45 AM AEDT (can be delayed so continue the process as normal)

Alabama -14.5
Vanderbilt +14.5
Combined Total: Over/Under 48.5 Points
"""
NFL = """Upcoming American Football Game: SF 49ers @ LA Rams, NFL,
Estimated Game Time Start: 11 January 2027, 8:15 AM AEDT (can be delayed so continue the process as normal)
(Including OT)
49ers +3
Rams -3
Combined Total: Over/Under 47.5 Points
"""


def parsed(text):
    from ml import one_chat_ops as o
    g = o.parse_message(text)
    g = g[0] if isinstance(g, list) else g
    return g, o.contracts_for(g)


def check_rows(rows):
    for r in rows:
        assert r["p"] is not None and 0 < r["p"] < 1, r
    by = {}
    for r in rows:
        by.setdefault((r["label"], r["family"]), []).append(r)
    for rs in by.values():
        if len(rs) == 2:
            assert abs(rs[0]["p"] + rs[1]["p"] + rs[0].get("p_push", 0.0) - 1) < 1e-9


def test_owner_example_same_as_v1_for_college():
    g, c = parsed(OWNER)
    r2 = P2.predict(g, c)
    r1 = P2.V1.predict(g, c)
    check_rows(r2)
    assert [round(a["p"], 12) for a in r2] == [round(b["p"], 12) for b in r1]


def test_nfl_qb_and_weather_move_the_prices():
    g, c = parsed(NFL)
    base = P2.predict(g, c)
    check_rows(base)
    g2 = dict(g, away_qb="Unknown Backup", wind_mph=25, temp_f=20)
    worse = P2.predict(g2, c)
    check_rows(worse)
    p_away = lambda rows: [r for r in rows if r["family"] == "HANDICAP" and r["side"] == "AWAY"][0]["p"]  # noqa: E731
    p_over = lambda rows: [r for r in rows if r["family"] == "TOTAL" and r["side"] == "OVER"][0]["p"]  # noqa: E731
    assert p_away(worse) < p_away(base)     # an unknown new starter hurts the away side
    assert p_over(worse) < p_over(base)     # wind and cold lower the total
    assert "v2 NFL adjustment" in base[0]["basis"]


def test_as_of_past_switches_qb_off():
    if not os.path.exists(P2.V1.PRIVATE_HISTORY):
        import pytest
        pytest.skip("private history not available")
    g, c = parsed(NFL)
    rows = P2.predict(g, c, as_of="2024-10-01")
    check_rows(rows)
    assert "QB effects off" in rows[0]["basis"]
