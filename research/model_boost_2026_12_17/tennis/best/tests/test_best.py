"""Tests of the tennis best model (committed files only). Run: python3 -m pytest research/model_boost_2026_12_17/tennis/best/tests"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
BEST = HERE.parent
ROOT = BEST.parents[3]
for p in (str(ROOT), str(BEST)):
    if p not in sys.path:
        sys.path.insert(0, p)

from ml.one_chat_ops import contracts_for, parse_message, split_messages  # noqa: E402
from ml.tests.test_req_v6_owner_formats import OWNER  # noqa: E402

import predict_best as PB  # noqa: E402

ALL_INFO = ("\nSurface: hard indoor\nRound: R16\nBest of: 3\n"
            "Price: Tubello +3.5 @ 1.87; Teichmann -3.5 @ 1.95; Over 20.5 @ 1.90; Under 20.5 @ 1.90\n"
            "Opening: Over 20.5 @ 1.95 (posted 14 November 2026 10:00 AEDT)\nBet time: 15 November 2026 18:30 AEDT\n"
            "Book: Pinnacle\nRest: Tubello 1; Teichmann 3\nOut: none\nNotes: indoor\n")


def owner_tennis():
    return [m for m in split_messages(OWNER) if m.startswith("Upcoming Tennis")][0]


def run(msg, as_of=None):
    g = parse_message(msg)
    cs = contracts_for(g)
    return g, cs, PB.predict(g, cs, as_of=as_of)


def pairs_sum(rows):
    by = {}
    for r in rows:
        by.setdefault(r["label"], []).append(r)
    for lab, rr in by.items():
        if len(rr) == 2 and rr[0]["p"] is not None:
            assert abs(rr[0]["p"] + rr[1]["p"] + rr[0]["p_push"] - 1) < 1e-5, lab
            assert abs(rr[0]["p_push"] - rr[1]["p_push"]) < 1e-9


def test_owner_example_plain():
    _, cs, rows = run(owner_tennis())
    assert len(rows) == len(cs) == 4
    pairs_sum(rows)
    for r in rows:
        assert 0 < r["p"] < 1 and r["p_model"] == r["p"] and r["p_base"] is not None
        assert r["market_p"] == 0.5 and r["market_p_assumed"] is True
        assert "round" in r["info_missing"] and "price" in r["info_missing"]
        assert r["quality"] == "PARTIAL" and r["info_used"] == []
        assert "W125" in r["basis"] and "surface Hard" in r["basis"]


def test_owner_example_with_every_info_line():
    _, _, rows = run(owner_tennis() + ALL_INFO)
    pairs_sum(rows)
    plain = {(r["label"], r["side"]): r["p"] for r in run(owner_tennis())[2]}
    for r in rows:
        assert {"surface", "round", "best of", "price"} <= set(r["info_used"])
        assert r["info_missing"] == []
        assert r["quality"] == "FULL"
        assert r["market_p_assumed"] is False and r["ev_at_price"] is not None
        # the information lines here agree with what the competition resolves to: p is unchanged, prices never move p
        assert abs(r["p"] - plain[(r["label"], r["side"])]) < 1e-9
    hm = [r for r in rows if r["label"] == "L1"]
    assert abs(hm[0]["market_p"] + hm[1]["market_p"] - 1) < 1e-6 and hm[0]["market_p"] > 0.5  # 1.87 is the shorter side


def test_round_label_fix_and_slam_formats():
    assert PB.parse_round(["QF"]) == ("QF", False)
    assert PB.parse_round(["Quarter-final"]) == ("QF", False)
    assert PB.parse_round(["Q2"]) == ("Q2", True)
    assert PB.parse_round(["Qualifying R1"])[1] is True
    base = ("Upcoming Tennis Match: Jannik Sinner vs Carlos Alcaraz, Australian Open,\n"
            "Estimated Game Time Start: 25 January 2027, 7:30 PM AEDT (can be delayed so continue the process as normal)\n\n"
            "Sinner Handicap Games Spread: -1.5\nAlcaraz Handicap Games Spread: +1.5\nCombined Total: Over/Under 38.5 Games\n")
    _, _, r0 = run(base)
    assert r0[0]["quality"] == "MINIMAL" and "round" in r0[0]["info_missing"]
    assert all(r["bet"] == "NO BET" for r in r0)  # required information missing: never even a WATCH
    _, _, rq = run(base + "Round: QF\n")
    assert "M G (Slam main) best of 5" in rq[0]["basis"] and rq[0]["quality"] != "MINIMAL"
    _, _, rl = run(base + "Round: Q1\n")
    assert "M GQ (Tour) best of 3" in rl[0]["basis"]
    over5 = [r for r in rq if r["side"] == "OVER"][0]["p"]
    over3 = [r for r in rl if r["side"] == "OVER"][0]["p"]
    assert over5 > 0.4 and over3 < 0.05  # 38.5 games is a normal best-of-5 total and an extreme best-of-3 one


def test_missing_surface_and_stale_data_use_rest():
    msg = ("Upcoming Tennis Match: Arantxa Rus vs Despina Papamichail, ITF W75 Somewhere,\n"
           "Estimated Game Time Start: 20 November 2026, 9:00 PM AEDT (can be delayed so continue the process as normal)\n\n"
           "Rus Handicap Games Spread: -2.5\nPapamichail Handicap Games Spread: +2.5\nCombined Total: Over/Under 21 Games\n")
    _, _, r0 = run(msg)
    assert r0[0]["quality"] == "MINIMAL" and "surface" in r0[0]["info_missing"] and "rest" in r0[0]["info_missing"]
    pairs_sum(r0)
    assert [r for r in r0 if r["family"] == "TOTAL"][0]["p_push"] > 0  # integer line: exact push probability
    _, _, r1 = run(msg + "Surface: clay\n")
    assert r1[0]["quality"] == "PARTIAL" and "surface" in r1[0]["info_used"]
    _, _, r2 = run(msg + "Surface: clay\nRest: Rus 2; Papamichail 60\n")
    assert "rest" in r2[0]["info_used"] and "rest" not in r2[0]["info_missing"]
    h1 = [r for r in r1 if r["label"] == "L1" and r["side"] == "HOME"][0]["p"]
    h2 = [r for r in r2 if r["label"] == "L1" and r["side"] == "HOME"][0]["p"]
    assert h2 > h1  # the away player is back from a lay-off of more than 30 days
    pairs_sum(r2)


def test_as_of_leakage():
    _, _, r = run(owner_tennis(), as_of="2026-10-01")
    assert "snapshot 2026-10-01" in r[0]["basis"]
    _, _, r = run(owner_tennis(), as_of="2026-08-15")
    assert "snapshot 2026-07-01" in r[0]["basis"] and "neutral" in r[0]["basis"]  # log starts 1 Aug: no schedule data
    with pytest.raises(ValueError):
        run(owner_tennis(), as_of="2025-06-01")


def test_bet_field_never_bet_without_a_passed_rule():
    req = json.loads((BEST / "requirements.json").read_text())
    assert req["passed_bet_rules"] == []
    msgs = [owner_tennis(), owner_tennis() + ALL_INFO,
            owner_tennis().replace("Combined Total: Over/Under 20.5 Games", "Tubello ML\nTeichmann ML\n")
            + "Price: Tubello @ 2.40; Teichmann @ 1.60\n"]
    for m in msgs:
        for r in run(m)[2]:
            assert r["bet"] == "NO BET" or r["bet"].startswith("WATCH: ")
            assert not r["bet"].startswith("BET")


def test_winner_price_does_not_move_p():
    m = owner_tennis().replace("Combined Total: Over/Under 20.5 Games", "Tubello ML\nTeichmann ML\n")
    _, _, a = run(m)
    _, _, b = run(m + "Price: Tubello @ 2.40; Teichmann @ 1.60\n")
    wa = {r["side"]: r for r in a if r["family"] == "WINNER"}
    wb = {r["side"]: r for r in b if r["family"] == "WINNER"}
    assert wa and abs(wa["HOME"]["p"] - wb["HOME"]["p"]) < 1e-12
    assert wa["HOME"]["market_p"] is None and 0.3 < wb["HOME"]["market_p"] < 0.45
    assert abs(wb["HOME"]["p"] + wb["AWAY"]["p"] - 1) < 1e-6
