"""pytest research/model_boost_2026_12_17/rugby_union/tests/test_predict.py  (committed files only)."""
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

import predict as PR  # noqa: E402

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
    except Exception:  # parser unavailable: same dicts as it returns for this request
        g = {"sport": "Rugby Union", "competition": "URC", "home": "Leinster", "away": "Munster",
             "scheduled_start": "2026-12-27T06:00:00+11:00", "neutral": False}
        cs = [dict(label="L1", family="HANDICAP", side="HOME", line="-8.5"), dict(label="L1", family="HANDICAP", side="AWAY", line="8.5"),
              dict(label="L2", family="TOTAL", side="OVER", line="45.5"), dict(label="L2", family="TOTAL", side="UNDER", line="45.5")]
        return g, cs


def _check_pairs(rows):
    assert all(0 < r["p"] < 1 for r in rows)
    by = {}
    for r in rows:
        by.setdefault((r["label"], r["family"]), []).append(r)
    for (_, fam), rs in by.items():
        if len(rs) == 2:
            if fam == "WINNER":
                assert abs(rs[0]["p"] + rs[1]["p"] - 1) < 1e-9
            else:
                assert abs(rs[0]["p"] + rs[1]["p"] + rs[0]["p_push"] - 1) < 1e-6


def test_params_load():
    P = json.loads((HERE / "params/params.json").read_text())
    assert P["through"] == "2026-12-15" and "ridge_m" in P and "dist" in P


def test_owner_example():
    g, cs = _owner_example()
    rows = PR.predict(g, cs)
    assert len(rows) == len(cs) == 4
    _check_pairs(rows)
    assert all(r["basis"] for r in rows)


def test_integer_lines_and_winner():
    g, _ = _owner_example()
    cs = [dict(label="L1", family="HANDICAP", side="HOME", line="-8"), dict(label="L1", family="HANDICAP", side="AWAY", line="8"),
          dict(label="L2", family="TOTAL", side="OVER", line="46"), dict(label="L2", family="TOTAL", side="UNDER", line="46"),
          dict(label="L3", family="WINNER", side="HOME", line=""), dict(label="L3", family="WINNER", side="AWAY", line="")]
    rows = PR.predict(g, cs)
    _check_pairs(rows)
    assert rows[0]["p_push"] > 0 and rows[2]["p_push"] > 0 and rows[4]["p_push"] > 0


def test_unknown_team_uses_prior():
    g = {"sport": "Rugby Union", "competition": "URC", "home": "Atlantis Sea Lions", "away": "Munster",
         "scheduled_start": "2026-12-27", "neutral": False}
    rows = PR.predict(g, [dict(label="L1", family="TOTAL", side="OVER", line="45.5"),
                          dict(label="L1", family="TOTAL", side="UNDER", line="45.5")])
    _check_pairs(rows)
    assert "unknown" in rows[0]["basis"]


def test_as_of_uses_only_earlier_rows():
    """Leakage check: a prediction as of a past date equals one made from a history that never contained later rows."""
    g = {"sport": "Rugby Union", "competition": "NPC", "home": "Auckland", "away": "Bay of Plenty",
         "scheduled_start": "2026-08-28", "neutral": False}
    cs = [dict(label="L1", family="HANDICAP", side="HOME", line="4.5"), dict(label="L1", family="HANDICAP", side="AWAY", line="-4.5")]
    a = PR.predict(g, cs, as_of="2026-08-28")
    P, S = PR._state("2026-08-28")
    assert S["as_of"] == "2026-08-28"
    h = PR._history()
    used = h[h.date < "2026-08-28"]
    # every team's last recorded game in the replayed state is before the as-of date
    assert max(v["last"] for v in S["teams"].values()) < date(2026, 8, 28).toordinal()
    assert len(used) < len(h)
    # tampering with a later result must not change the as-of prediction
    PR._history.cache_clear()
    PR._state.cache_clear()
    orig = PR._history

    def tampered():
        x = orig().copy()
        late = x.date >= "2026-08-28"
        x.loc[late, "home_score"] = 0
        x.loc[late, "away_score"] = 99
        return x
    PR._history = tampered
    try:
        b = PR.predict(g, cs, as_of="2026-08-28")
    finally:
        PR._history = orig
        PR._state.cache_clear()
    assert [r["p"] for r in a] == pytest.approx([r["p"] for r in b], abs=1e-12)
    _check_pairs(a)
