"""pytest research/model_boost_2026_12_17/tennis/tests -q   (committed files only)"""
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

import markov  # noqa: E402
import predict as P  # noqa: E402

EXAMPLE = """Upcoming Tennis Match: Alice Tubello vs Jil Teichmann, WTA Limoges,
Estimated Game Time Start: 16 November 2026, 12:00 AM AEDT (can be delayed so continue the process as normal)

Tubello Handicap Games Spread: +3.5
Teichmann Handicap Games Spread: -3.5
Combined Total: Over/Under 20.5 Games
"""


def owner_request():
    from ml.one_chat_ops import contracts_for, parse_message
    g = parse_message(EXAMPLE)
    return g, contracts_for(g)


def check_rows(rows):
    assert rows
    by_label = {}
    for r in rows:
        assert r["p"] is not None, r
        assert 0 < r["p"] < 1
        assert 0 <= r["p_push"] < 1
        assert r["basis"]
        by_label.setdefault((r["label"], r["family"]), []).append(r)
    for (_, fam), pair in by_label.items():
        if len(pair) == 2:
            assert abs(pair[0]["p"] + pair[1]["p"] + pair[0]["p_push"] - 1) < 1e-6
            assert abs(pair[0]["p_push"] - pair[1]["p_push"]) < 1e-9


def test_owner_example():
    g, c = owner_request()
    rows = P.predict(g, c)
    assert len(rows) == 4
    check_rows(rows)
    assert "Tubello" in rows[0]["basis"] or "tubello" in rows[0]["basis"]


def test_integer_lines_push_and_unknown_player():
    g = {"sport": "Tennis", "competition": "ATP Challenger Orleans", "home": "Nobody Atall",
         "away": "Dalibor Svrcina", "scheduled_start": "2026-12-20T10:00:00+11:00"}
    c = [{"label": "L1", "family": "HANDICAP", "side": "HOME", "line": "4"},
         {"label": "L1", "family": "HANDICAP", "side": "AWAY", "line": "-4"},
         {"label": "L2", "family": "TOTAL", "side": "OVER", "line": "21"},
         {"label": "L2", "family": "TOTAL", "side": "UNDER", "line": "21"},
         {"label": "L3", "family": "WINNER", "side": "HOME", "line": ""},
         {"label": "L3", "family": "WINNER", "side": "AWAY", "line": ""}]
    rows = P.predict(g, c)
    check_rows(rows)
    assert rows[0]["p_push"] > 0 and rows[2]["p_push"] > 0
    assert "prior" in rows[0]["basis"]


def test_best_of_five_slam_is_longer():
    c = [{"label": "L1", "family": "TOTAL", "side": "OVER", "line": "30.5"},
         {"label": "L1", "family": "TOTAL", "side": "UNDER", "line": "30.5"}]
    men = P.predict({"competition": "US Open Men", "home": "Carlos Alcaraz", "away": "Ben Shelton"}, c)
    women = P.predict({"competition": "US Open Women", "home": "Coco Gauff", "away": "Elena Rybakina"}, c)
    assert men[0]["p"] > 0.6 and women[0]["p"] < 0.25 and men[0]["p"] > women[0]["p"] + 0.4


def test_leakage_as_of_uses_only_earlier_snapshot():
    params = json.loads((HERE / "params.json").read_text())
    g, c = owner_request()
    as_of = "2026-09-15"
    snap = P.pick_snapshot(as_of)
    assert date.fromisoformat(snap["date"]) <= date.fromisoformat(as_of)
    assert not snap["live"]
    R, index, _ = P.state(snap)
    last = max(p.last for p in R.players.values())
    assert last < date.fromisoformat(as_of).toordinal()
    # the snapshot never holds a result played after its own date
    for s in params["snapshots"]:
        Rs, _, _ = P.state(s)
        assert max(p.last for p in Rs.players.values()) <= date.fromisoformat(s["date"]).toordinal()
    rows_past = P.predict(g, c, as_of=as_of)
    rows_live = P.predict(g, c)
    check_rows(rows_past)
    assert rows_past[0]["basis"].split("snapshot ")[1][:10] == snap["date"]
    assert rows_live[0]["basis"].split("snapshot ")[1][:10] == "2026-11-01"
    assert rows_live == P.predict(g, c, as_of="2026-12-20")
    with pytest.raises(ValueError):
        P.pick_snapshot("2020-01-01")


def test_markov_chain_sums_and_symmetry():
    p = np.array([0.6, 0.65])
    for bo, tb in [(3, 6), (5, 6), (5, 0)]:
        Mj, MA = markov.match_dist(p, p, bo, tb, split=True)
        assert np.allclose(Mj.sum(axis=(1, 2)), 1)
        assert np.allclose(MA.sum(axis=(1, 2)), 0.5)
        assert np.allclose(Mj, np.transpose(Mj, (0, 2, 1)))
