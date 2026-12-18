"""pytest for the American football predict() (model boost, 17 Dec 2026)."""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(FOLDER, "../../.."))
sys.path.insert(0, ROOT)
sys.path.insert(0, FOLDER)

import predict as P  # noqa: E402

OWNER = """Upcoming American Football Game: Alabama @ Vanderbilt, NCAAF,
Estimated Game Time Start: 15 November 2026, 4:45 AM AEDT (can be delayed so continue the process as normal)

Alabama -14.5
Vanderbilt +14.5
Combined Total: Over/Under 48.5 Points
"""


def parsed(text):
    from ml import one_chat_ops as o
    g = o.parse_message(text)
    g = g[0] if isinstance(g, list) else g
    return g, o.contracts_for(g)


def check_rows(rows):
    assert rows
    for r in rows:
        assert r["p"] is not None and 0 < r["p"] < 1, r
        assert "basis" in r and r["basis"]
    # complementary sides of the same label sum to 1 minus the push probability
    by = {}
    for r in rows:
        by.setdefault((r["label"], r["family"]), []).append(r)
    for (_, fam), rs in by.items():
        if len(rs) == 2:
            push = rs[0].get("p_push", 0.0)
            assert abs(rs[0]["p"] + rs[1]["p"] + push - 1) < 1e-9, rs


def test_owner_example():
    g, c = parsed(OWNER)
    rows = P.predict(g, c)
    check_rows(rows)
    home = [r for r in rows if r["family"] == "HANDICAP" and r["side"] == "HOME"][0]
    # Alabama is the stronger side: Vanderbilt +14.5 should not be priced as a near certainty either way
    assert 0.05 < home["p"] < 0.95
    assert "unknown team" not in home["basis"]


@pytest.mark.parametrize("text", [
    """Upcoming American Football Game: SF 49ers @ LA Rams, NFL,
Estimated Game Time Start: 11 January 2027, 8:15 AM AEDT (can be delayed so continue the process as normal)
(Including OT)
49ers +3
Rams -3
Combined Total: Over/Under 47 Points
""",
    """Upcoming American Football Game: Montreal Alouettes @ Winnipeg Blue Bombers, CFL,
Estimated Game Time Start: 20 June 2027, 11:30 AM AEDT (can be delayed so continue the process as normal)

Alouettes -6.5
Blue Bombers +6.5
Combined Total: Over/Under 50.5 Points
""",
])
def test_other_competitions(text):
    g, c = parsed(text)
    rows = P.predict(g, c)
    check_rows(rows)
    assert all("unknown team" not in r["basis"] for r in rows)


def test_integer_line_push_and_winner():
    g = {"sport": "American Football", "competition": "NFL", "home": "Kansas City Chiefs", "away": "Denver Broncos",
         "scheduled_start": "2027-01-04T08:00:00+11:00", "neutral": False}
    c = [{"label": "L1", "family": "HANDICAP", "side": "HOME", "line": "-3"},
         {"label": "L1", "family": "HANDICAP", "side": "AWAY", "line": "3"},
         {"label": "L2", "family": "WINNER", "side": "HOME", "line": ""},
         {"label": "L2", "family": "WINNER", "side": "AWAY", "line": ""}]
    rows = P.predict(g, c)
    check_rows(rows)
    assert rows[0]["p_push"] > 0.05  # 3 is the key number


def test_unknown_team_prior():
    g = {"sport": "American Football", "competition": "NCAAF", "home": "Nowhere Tech Zebras", "away": "Alabama",
         "scheduled_start": "2027-09-05T10:00:00+10:00", "neutral": False}
    c = [{"label": "L1", "family": "HANDICAP", "side": "HOME", "line": "20.5"},
         {"label": "L1", "family": "HANDICAP", "side": "AWAY", "line": "-20.5"}]
    rows = P.predict(g, c)
    check_rows(rows)
    assert "unknown team" in rows[0]["basis"]


@pytest.mark.skipif(not os.path.exists(P.PRIVATE_HISTORY), reason="private results table not on this machine")
def test_leakage_as_of():
    import pandas as pd
    g, c = parsed(OWNER)
    as_of = "2026-11-01"
    rows = P.predict(g, c, as_of=as_of)
    check_rows(rows)
    d = pd.read_csv(P.PRIVATE_HISTORY, usecols=["date"])
    n_before = int((d.date < as_of).sum())
    assert f"replayed {n_before} results dated before {as_of}" in rows[0]["basis"]
    # the replayed state has no game on or after as_of
    teams, _, n = P._replay((pd.Timestamp(as_of) - pd.Timestamp("1970-01-01")).days, P.PRIVATE_HISTORY)
    last = max(t["last"] for pool in teams.values() for t in pool.values() if t["last"] is not None)
    assert n == n_before and last < (pd.Timestamp(as_of) - pd.Timestamp("1970-01-01")).days
    # and the replay differs from the committed state (later results change the ratings)
    assert rows[0]["p"] != P.predict(g, c)[0]["p"]
