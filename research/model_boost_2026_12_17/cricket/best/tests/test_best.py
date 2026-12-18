"""pytest research/model_boost_2026_12_17/cricket/best/tests -q"""
import json
import os
import sys
from pathlib import Path

import pytest

BEST = Path(__file__).resolve().parents[1]
ROOT = BEST.parents[3]
sys.path.insert(0, str(BEST))
sys.path.insert(0, str(ROOT))

import predict_best as PB  # noqa: E402
from ml.one_chat_ops import contracts_for, parse_message, split_messages  # noqa: E402
from ml.tests.test_req_v6_owner_formats import OWNER  # noqa: E402

PRIVATE = Path(os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/cricket"))
EXAMPLE = next(m for m in split_messages(OWNER) if parse_message(m)["sport"] == "Cricket")
FUTURE = EXAMPLE.replace("13 December 2026", "20 December 2026")
INFO = """
Venue: Sheikh Zayed Stadium, Abu Dhabi
Batting first: MI Emirates
Lineups: MI Emirates: Kyle Mayers, Muhammad Waseem, Nicholas Pooran, Kieron Pollard, Sherfane Rutherford, Romario Shepherd, Rashid Khan, Chris Jordan, Zahoor Khan, Gudakesh Motie, Fazalhaq Farooqi; Dubai Capitals: Phil Salt, Faf du Plessis, Rovman Powell, Tom Moores, Rehan Ahmed, Mark Adair, Hassan Khan, Karim Janat, Noor Ahmad, Luke Wood, Zuhaib Zubair
Out: Dubai Capitals: Sikandar Raza
Price: Emirates Over 176.5 @ 1.87; Emirates Under 176.5 @ 1.95; Over 54.5 @ -110; Under 54.5 @ -110
Opening: Over 176.5 @ 1.91 (posted 19 December 2026 10:00 AEDT)
Book: Pinnacle
Weather: 24C, wind 10 km/h
Umpire: Rod Tucker
"""
FIELDS = ("p", "p_push", "p_model", "market_p", "market_p_assumed", "info_used", "info_missing", "quality", "bet", "basis")


def run(text, as_of=None):
    g = parse_message(text)
    return PB.predict(g, contracts_for(g), as_of=as_of)


def pairs(rows):
    by = {}
    for r in rows:
        by.setdefault(r["label"], {})[r["side"]] = r
    return by


def check(rows):
    assert len(rows) == 4
    for r in rows:
        for f in FIELDS:
            assert f in r, f
        assert 0 < r["p"] < 1 and 0 < r["p_model"] < 1 and 0 < r["market_p"] < 1
        assert r["quality"] in ("FULL", "PARTIAL", "MINIMAL")
        assert r["bet"] == "NO BET" or r["bet"].startswith("WATCH: "), r["bet"]
        assert r["basis"]
    for label, pr in pairs(rows).items():
        o, u = pr["OVER"], pr["UNDER"]
        assert abs(o["p"] + u["p"] + o["p_push"] - 1) < 2e-3, label
        assert o["p_push"] == u["p_push"]
        assert abs(o["market_p"] + u["market_p"] - 1) < 1e-3


def test_owner_example_no_info():
    rows = run(FUTURE)
    check(rows)
    by = pairs(rows)
    tot, pp = by["L1"]["OVER"], by["L2"]["OVER"]
    assert tot["family"] == "TEAM_TOTAL" and pp["family"] == "PERIOD"
    for r in rows:
        assert r["market_p_assumed"] is True and r["market_p"] == 0.5
        assert r["info_used"] == [] and r["quality"] == "MINIMAL"
        assert r["batting_order"] == "unknown"
        assert {"venue", "price"} <= set(r["info_missing"])
    # team total: batting order REQUIRED; early overs: RECOMMENDED, and the announced XI is recommended there
    assert "batting first" in tot["info_missing"] and "batting first" in pp["info_missing"]
    assert "lineups" in pp["info_missing"] and "lineups" not in tot["info_missing"]
    # pre-toss p is the base model's pre-toss probability (w = 1, clip only)
    assert abs(tot["p"] - tot["p_pre_toss"]) < 2e-3
    # a REQUIRED key is missing, so the team total can never be flagged
    assert by["L1"]["UNDER"]["bet"] == "NO BET"


def test_owner_example_all_info():
    rows = run(FUTURE + INFO)
    check(rows)
    by = pairs(rows)
    for r in rows:
        assert r["quality"] == "FULL", (r["label"], r["info_missing"])
        assert r["batting_order"] == "named side bats first"
        assert r["market_p_assumed"] is False
        assert {"batting first", "venue", "price"} <= set(r["info_used"])
        assert {"book", "weather", "umpire", "opening"} <= set(r["info_ignored"])
    assert "lineups" in by["L2"]["OVER"]["info_used"]          # validated for T20 over 6
    assert "lineups" not in by["L1"]["OVER"]["info_used"]      # not validated for 20-over totals
    # Price 1.87 / 1.95 de-margined proportionally; -110 / -110 is 0.5
    io, iu = 1 / 1.87, 1 / 1.95
    assert abs(by["L1"]["OVER"]["market_p"] - io / (io + iu)) < 1e-3
    assert by["L2"]["OVER"]["market_p"] == 0.5
    o = by["L1"]["OVER"]
    assert abs(o["ev_at_price"] - (o["p"] * 1.87 + o["p_push"] - 1)) < 1e-3
    # batting first known: p is the batting-first probability (clipped)
    assert abs(o["p"] - o["p_if_batting_first"]) < 2e-3


def test_batting_order_and_toss_lines():
    chase = pairs(run(FUTURE + "\nBatting first: Dubai Capitals\n"))
    toss = pairs(run(FUTURE + "\nToss: Dubai Capitals won the toss and elected to bat\n"))
    for by in (chase, toss):
        o = by["L1"]["OVER"]
        assert o["batting_order"] == "named side chases"
        assert abs(o["p"] - o["p_if_chasing"]) < 2e-3
    first = pairs(run(FUTURE + "\nToss: Emirates, bat\n"))
    assert first["L1"]["OVER"]["batting_order"] == "named side bats first"
    bad = pairs(run(FUTURE + "\nBatting first: Gulf Giants\n"))
    assert bad["L1"]["OVER"]["batting_order"] == "unknown" and "names neither side" in bad["L1"]["OVER"]["basis"]


def test_integer_line_push_and_american_odds():
    text = FUTURE.replace("176.5", "176").replace("54.5", "54") + "\nPrice: Over 176 @ +105; Under 176 @ -125\n"
    rows = run(text)
    check(rows)
    by = pairs(rows)
    assert by["L1"]["OVER"]["p_push"] > 0
    io, iu = 1 / 2.05, 1 / 1.8
    assert abs(by["L1"]["OVER"]["market_p"] - io / (io + iu)) < 1e-3


def test_venue_changes_p_and_unknown_venue_is_flagged():
    base = pairs(run(FUTURE))["L1"]["OVER"]["p"]
    ven = pairs(run(FUTURE + "\nVenue: Dubai International Cricket Stadium\n"))["L1"]["OVER"]
    assert "venue" in ven["info_used"] and ven["p"] != base
    unk = pairs(run(FUTURE + "\nVenue: Nowhere Park, Atlantis\n"))["L1"]["OVER"]
    assert "venue" not in unk["info_used"] and "venue" in unk["info_missing"] and "not found" in unk["basis"]
    assert unk["p"] == base


def test_out_moves_only_validated_targets():
    no = pairs(run(FUTURE))
    out = pairs(run(FUTURE + "\nVenue: Sheikh Zayed Stadium, Abu Dhabi\nOut: MI Emirates: Nicholas Pooran, Kieron Pollard\n"))
    ven = pairs(run(FUTURE + "\nVenue: Sheikh Zayed Stadium, Abu Dhabi\n"))
    assert "out" in out["L2"]["OVER"]["info_used"] and out["L2"]["OVER"]["p"] != ven["L2"]["OVER"]["p"]
    assert "out" not in out["L1"]["OVER"]["info_used"] and out["L1"]["OVER"]["p"] == ven["L1"]["OVER"]["p"]
    assert no["L1"]["OVER"]["p"] != ven["L1"]["OVER"]["p"]


def test_reduced_overs_is_minimal():
    rows = run(FUTURE + "\nFormat: reduced to 12 overs a side\n")
    for r in rows:
        assert r["quality"] == "MINIMAL" and r["bet"] == "NO BET"


def test_bet_never_bet_without_passed_rule():
    best = json.loads((BEST / "params" / "best_params.json").read_text())
    assert best["passed_rules"] == []
    for extra in ("", INFO, "\nBatting first: Dubai Capitals\n", "\nPrice: Over 54.5 @ 1.50; Under 54.5 @ 2.60\n"):
        for r in run(FUTURE + extra):
            assert r["bet"] != "BET" and (r["bet"] == "NO BET" or r["bet"].startswith("WATCH: "))
    # a WATCH needs the side's p >= 0.55 and a non-negative expected return at a given price
    for r in run(FUTURE + INFO):
        if r["bet"].startswith("WATCH"):
            assert r["p"] / (1 - r["p_push"]) >= 0.55 and (r["ev_at_price"] is None or r["ev_at_price"] > 0)


def test_params_small():
    for f in (BEST / "params").glob("*.json"):
        assert f.stat().st_size < 5_000_000, f


@pytest.mark.skipif(not (PRIVATE / "innings.parquet").exists(), reason="private Cricsheet tables not present")
def test_leakage_as_of():
    """A replay as of 13 Dec 2026 uses only innings before that day: ratings run to 12 Dec, the team sheets and venue
    table come from the same rebuilt state, and the result differs from the committed (15 Dec) state."""
    rows = run(EXAMPLE + INFO, as_of="2026-12-13")
    check(rows)
    for r in rows:
        assert "ratings through 2026-12-12" in r["basis"] and "state rebuilt from innings before 2026-12-13" in r["basis"]
    state = PB._leakfree_cached("2026-12-13")[1]
    last = max(t["last"] for t in state["team"].values())
    from datetime import date
    assert last <= date(2026, 12, 12).toordinal()
    now = run(EXAMPLE + INFO)
    assert any(abs(a["p"] - b["p"]) > 1e-4 for a, b in zip(rows, now))
