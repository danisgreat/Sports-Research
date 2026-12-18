"""pytest for the baseball boost model: committed files only (no private data needed)."""

import gzip
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

import predict as P  # noqa: E402
from ml.one_chat_ops import contracts_for, parse_message  # noqa: E402

OWNER = """Upcoming Baseball Game: NY Yankees vs Boston Red Sox, MLB,
Estimated Game Time Start: 5 April 2027, 9:05 AM AEDT (can be delayed so continue the process as normal)

Yankees ML
Red Sox ML
Combined Total: Over/Under 8.5 Runs
"""

RUNLINE = """Upcoming Baseball Game: LA Angels @ Baltimore Orioles, MLB,
Estimated Game Time Start: 5 April 2027, 9:05 AM AEDT (can be delayed so continue the process as normal)

Angels +1.5
Orioles -1.5
Combined Total: Over/Under 8 Runs
"""

KBO = """Upcoming Baseball Game: Kiwoom Heroes vs Lotte Giants, Korea KBO,
Estimated Game Time Start: 5 April 2027, 6:30 PM AEDT (can be delayed so continue the process as normal)

Kiwoom Heroes ML
Lotte Giants ML
Combined Total: Over/Under 9.5 Runs
"""


def run(msg, as_of=None, **extra):
    g = parse_message(msg)
    g.update(extra)
    return predict_rows(g, as_of)


def predict_rows(g, as_of):
    return P.predict(g, contracts_for(g), as_of=as_of)


def check_pairs(rows):
    assert rows, "no contracts"
    for r in rows:
        assert 0 < r["p"] < 1, r
        assert 0 <= r["p_push"] < 1
        assert r["basis"]
    by = {}
    for r in rows:
        by.setdefault((r["family"], r["label"]), []).append(r)
    for (fam, _), pair in by.items():
        if len(pair) == 2:
            a, b = pair
            assert abs(a["p"] + b["p"] + a["p_push"] - 1) < 1e-6, (fam, a["p"], b["p"], a["p_push"])


def test_owner_example():
    rows = run(OWNER)
    check_pairs(rows)
    assert "unknown" not in rows[0]["basis"]
    tot = [r for r in rows if r["family"] == "TOTAL"]
    assert 0.3 < tot[0]["p"] < 0.7


def test_runline_and_integer_total_push():
    rows = run(RUNLINE)
    check_pairs(rows)
    over = [r for r in rows if r["family"] == "TOTAL" and r["side"] == "OVER"][0]
    assert over["p_push"] > 0.05  # integer total 8 can push
    fav = [r for r in rows if r["family"] == "HANDICAP" and r["side"] == "HOME"][0]
    dog = [r for r in rows if r["family"] == "HANDICAP" and r["side"] == "AWAY"][0]
    assert dog["p"] > fav["p"]  # +1.5 covers more often than -1.5


def test_tie_league_push_and_starter():
    rows = run(KBO)
    check_pairs(rows)
    win = [r for r in rows if r["family"] == "WINNER"]
    assert win[0]["p_push"] > 0.005  # KBO games can end tied


def test_unknown_team_uses_prior():
    rows = run(OWNER.replace("NY Yankees", "Gotham Knights").replace("Yankees ML", "Gotham Knights ML"))
    check_pairs(rows)
    assert "unknown home team" in rows[0]["basis"]


def test_leakage_as_of_uses_only_earlier_state():
    tags = sorted(p.name[6:-8] for p in (HERE / "state").glob("state_*.json.gz"))
    assert len(tags) >= 2
    as_of = "2025-06-01"
    tag = P.snapshot_for(as_of)
    assert tag < as_of
    with gzip.open(HERE / f"state/state_{tag}.json.gz", "rt", encoding="utf8") as fp:
        S = json.load(fp)
    assert S["through"] < as_of
    import datetime as dt
    limit = dt.date.fromisoformat(S["through"]).toordinal()
    for c in S["comps"].values():
        for t in c["teams"].values():
            assert t["last_day"] < limit
    rows = run(OWNER, as_of=as_of)
    check_pairs(rows)
    assert f"state {tag}" in rows[0]["basis"]
    with pytest.raises(ValueError):
        P.snapshot_for("2000-01-01")
