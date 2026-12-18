"""pytest for predict_v2 (committed files only)."""

import sys
from pathlib import Path

EDGE = Path(__file__).resolve().parents[1]
ROOT = EDGE.parents[3]
sys.path.insert(0, str(EDGE))
sys.path.insert(0, str(EDGE.parent))
sys.path.insert(0, str(ROOT))

import predict as P1  # noqa: E402
import predict_v2 as P2  # noqa: E402
from ml.one_chat_ops import contracts_for, parse_message  # noqa: E402

OWNER = """Upcoming Baseball Game: NY Yankees vs Boston Red Sox, MLB,
Estimated Game Time Start: 5 April 2027, 9:05 AM AEDT (can be delayed so continue the process as normal)

Yankees ML
Red Sox ML
Combined Total: Over/Under 8.5 Runs
"""

KBO = """Upcoming Baseball Game: Kiwoom Heroes vs Lotte Giants, Korea KBO,
Estimated Game Time Start: 5 April 2027, 6:30 PM AEDT (can be delayed so continue the process as normal)

Kiwoom Heroes ML
Lotte Giants ML
Combined Total: Over/Under 9.5 Runs
"""


def rows(msg, as_of=None, mod=P2, **extra):
    g = parse_message(msg)
    g.update(extra)
    return mod.predict(g, contracts_for(g), as_of=as_of)


def by(rs):
    return {(r["family"], r["side"]): r for r in rs}


def test_probabilities_valid_and_complementary():
    rs = rows(OWNER)
    assert rs
    for r in rs:
        assert 0 < r["p"] < 1 and 0 <= r["p_push"] < 1 and "v2 conditions" in r["basis"]
    b = by(rs)
    assert abs(b[("WINNER", "HOME")]["p"] + b[("WINNER", "AWAY")]["p"] + b[("WINNER", "HOME")]["p_push"] - 1) < 1e-6
    assert abs(b[("TOTAL", "OVER")]["p"] + b[("TOTAL", "UNDER")]["p"] + b[("TOTAL", "OVER")]["p_push"] - 1) < 1e-6


def test_conditions_move_the_total_the_right_way():
    hot = by(rows(OWNER, temp_f=92, wind_out_mph=15, roof_closed=False))[("TOTAL", "OVER")]["p"]
    cold = by(rows(OWNER, temp_f=45, wind_in_mph=15, roof_closed=False))[("TOTAL", "OVER")]["p"]
    avg = by(rows(OWNER))[("TOTAL", "OVER")]["p"]
    assert hot > avg > cold


def test_no_inputs_close_to_v1_and_other_leagues_unchanged():
    a = by(rows(OWNER))[("TOTAL", "OVER")]["p"]
    b = by(rows(OWNER, mod=P1))[("TOTAL", "OVER")]["p"]
    assert abs(a - b) < 0.02
    k2 = by(rows(KBO))[("TOTAL", "OVER")]["p"]
    k1 = by(rows(KBO, mod=P1))[("TOTAL", "OVER")]["p"]
    assert abs(k2 - k1) < 1e-12


def test_as_of_uses_earlier_snapshot():
    early = by(rows(OWNER, as_of="2024-06-01"))[("WINNER", "HOME")]["p"]
    late = by(rows(OWNER))[("WINNER", "HOME")]["p"]
    assert 0 < early < 1 and early != late
