"""pytest for the basketball boost predictor (committed files only)."""
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

import predict as P  # noqa: E402
from ml.one_chat_ops import contracts_for, parse_message  # noqa: E402

OWNER = """Upcoming Basketball Game: SA Spurs @ TOR Raptors, NBA,
Estimated Game Time Start: 17 December 2026, 11:40 AM AEDT (can be delayed so continue the process as normal)
(Including OT)
Spurs -2.5
Raptors +2.5
Combined Total: Over/Under 217.5 Points
"""

WNBL = """Upcoming Basketball Game: Geelong Venom(W) vs Perth Lynx(W), Australia WNBL,
Estimated Game Time Start: 17 December 2026, 7:00 PM AEDT (can be delayed so continue the process as normal)
(Including OT)
Geelong ML
Perth +4
Combined Total: Over/Under 160 Points
"""


def _check(rows):
    assert rows
    by = {}
    for r in rows:
        assert r["p"] is not None and 0 < r["p"] < 1, r
        assert 0 <= r["p_push"] < 1
        by.setdefault((r["family"], r["label"]), []).append(r)
    for (fam, _), pair in by.items():
        if len(pair) == 2:
            s = pair[0]["p"] + pair[1]["p"] + (0 if fam == "WINNER" else pair[0]["p_push"])
            assert abs(s - 1) < 1e-6, (fam, s)
            assert abs(pair[0]["p_push"] - pair[1]["p_push"]) < 1e-9


def test_owner_example():
    g = parse_message(OWNER)
    rows = P.predict(g, contracts_for(g))
    _check(rows)
    assert "Toronto Raptors" in rows[0]["basis"] or "Raptors" in rows[0]["basis"]
    assert "unknown" not in rows[0]["basis"]


def test_integer_lines_and_winner():
    g = parse_message(WNBL)
    rows = P.predict(g, contracts_for(g))
    _check(rows)
    tot = [r for r in rows if r["family"] == "TOTAL"]
    assert tot[0]["p_push"] > 0  # integer total has a push probability


def test_unknown_team_and_competition_fall_back():
    text = (OWNER.replace("SA Spurs @ TOR Raptors, NBA", "Foo Bars @ Baz Quux, Martian League")
            .replace("Spurs -2.5", "Bars -2.5").replace("Raptors +2.5", "Quux +2.5"))
    g = parse_message(text)
    rows = P.predict(g, contracts_for(g))
    _check(rows)
    assert "prior" in rows[0]["basis"]


def test_leakage_as_of_uses_only_earlier_games(monkeypatch):
    g = parse_message(OWNER)
    c = contracts_for(g)
    as_of = "2026-11-20"
    base = P.predict(g, c, as_of=as_of)
    raters, ctx, last = P._state(as_of)
    assert last < as_of
    real = P._read_recent()

    def scrambled():
        out = []
        for r in real:
            r = dict(r)
            if r["date"] >= as_of:  # games on or after as_of: change the results completely
                r["hs"], r["as_"] = r["as_"], str(float(r["hs"]) + 40)
            out.append(r)
        return out

    P._state.cache_clear()
    monkeypatch.setattr(P, "_read_recent", scrambled)
    again = P.predict(g, c, as_of=as_of)
    P._state.cache_clear()
    for a, b in zip(base, again):
        assert a["p"] == pytest.approx(b["p"], abs=1e-12)


def test_replay_reproduces_committed_state():
    raters, ctx, last = P._replay("2026-12-16")
    fin = P._load(True)
    pool = "Basketball/NBA"
    for team in ("Toronto Raptors", "San Antonio Spurs", "Boston Celtics"):
        a = raters["main"].teams[pool][team]
        b = fin["main"]["teams"][pool][team]
        assert abs(a[0] - b[0]) < 1e-3 and abs(a[1] - b[1]) < 1e-3
