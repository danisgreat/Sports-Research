"""Tests of the tennis improved model (committed files only).
Run: python3 -m pytest research/model_boost_2026_12_17/tennis/improve_model/tests"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
IMP = HERE.parent
ROOT = IMP.parents[3]
for p in (str(ROOT), str(IMP)):
    if p not in sys.path:
        sys.path.insert(0, p)

from ml.one_chat_ops import contracts_for, parse_message, split_messages  # noqa: E402
from ml.tests.test_req_v6_owner_formats import OWNER  # noqa: E402

import predict_improved as PI  # noqa: E402

ALL_INFO = ("\nSurface: hard indoor\nRound: R16\nBest of: 3\n"
            "Price: Tubello +3.5 @ 1.87; Teichmann -3.5 @ 1.95; Over 20.5 @ 1.90; Under 20.5 @ 1.90\n"
            "Opening: Over 20.5 @ 1.95 (posted 14 November 2026 10:00 AEDT)\nBet time: 15 November 2026 18:30 AEDT\n"
            "Book: Pinnacle\nRest: Tubello 1; Teichmann 3\nOut: none\nNotes: indoor\n")
KEYS = {"p", "p_push", "p_model", "p_base", "market_p", "market_p_assumed", "ev_at_price", "info_used", "info_missing",
        "quality", "bet", "basis"}


def owner_tennis():
    return [m for m in split_messages(OWNER) if m.startswith("Upcoming Tennis")][0]


def run(msg, as_of=None):
    g = parse_message(msg)
    cs = contracts_for(g)
    return g, cs, PI.predict(g, cs, as_of=as_of)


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
        assert KEYS <= set(r)
        assert 0 < r["p"] < 1 and r["p_model"] == r["p"] and r["p_base"] is not None
        assert r["market_p"] == 0.5 and r["market_p_assumed"] is True
        assert "round" in r["info_missing"] and "price" in r["info_missing"]
        assert r["quality"] == "PARTIAL" and r["info_used"] == []
        assert "v3 layer applied" in r["basis"]
        assert r["bet"] == "NO BET"  # no price given: the side-at-line WATCH needs ev_at_price > 0


def test_same_base_as_best():
    import predict_best as PB
    g = parse_message(owner_tennis())
    cs = contracts_for(g)
    a, b = PB.predict(g, cs), PI.predict(g, cs)
    for x, y in zip(a, b):
        assert abs(x["p_base"] - y["p_base"]) < 1e-9 and abs(x["p_push"] - y["p_push"]) < 1e-9
        assert abs(x["p"] - y["p"]) < 0.08  # the layers differ, the base is the same


def test_owner_example_with_every_info_line():
    _, _, rows = run(owner_tennis() + ALL_INFO)
    pairs_sum(rows)
    no_price = "\n".join(ln for ln in ALL_INFO.split("\n") if not ln.startswith("Price"))
    assert no_price != ALL_INFO
    plain = {(r["label"], r["side"]): r["p"] for r in run(owner_tennis() + no_price)[2]}  # the same facts without the price lines
    for r in rows:
        assert {"surface", "round", "best of", "price"} <= set(r["info_used"])
        assert r["info_missing"] == [] and r["quality"] == "FULL"
        assert r["market_p_assumed"] is False and r["ev_at_price"] is not None
        assert abs(r["p"] - plain[(r["label"], r["side"])]) < 1e-9  # prices never move p
        if r["bet"] != "NO BET":
            assert r["bet"].startswith("WATCH: ") and r["ev_at_price"] > 0 and r["p"] / (1 - r["p_push"]) > 0.5
    hm = [r for r in rows if r["label"] == "L1"]
    assert abs(hm[0]["market_p"] + hm[1]["market_p"] - 1) < 1e-6 and hm[0]["market_p"] > 0.5


def test_watch_needs_positive_ev():
    base = owner_tennis() + "\nSurface: hard\nRound: R16\n"
    rows = run(base)[2]
    side = [r for r in rows if r["family"] == "TOTAL" and r["p"] / (1 - r["p_push"]) > 0.5][0]
    other = [r for r in rows if r["family"] == "TOTAL" and r is not side][0]
    assert side["bet"] == "NO BET" and "needs a price" in side["basis"]
    lo = f"Price: {side['side'].title()} 20.5 @ 1.50; {other['side'].title()} 20.5 @ 2.60\n"
    hi = f"Price: {side['side'].title()} 20.5 @ 2.60; {other['side'].title()} 20.5 @ 1.50\n"
    r_lo = [r for r in run(base + lo)[2] if r["family"] == "TOTAL" and r["side"] == side["side"]][0]
    r_hi = [r for r in run(base + hi)[2] if r["family"] == "TOTAL" and r["side"] == side["side"]][0]
    assert r_lo["ev_at_price"] < 0 and r_lo["bet"] == "NO BET"
    assert r_hi["ev_at_price"] > 0 and r_hi["bet"].startswith("WATCH: side-at-line with positive EV")
    for r in run(base + hi)[2]:
        assert not r["bet"].startswith("BET")


def test_missing_info_flags_and_minimal():
    msg = ("Upcoming Tennis Match: Arantxa Rus vs Despina Papamichail, ITF W75 Somewhere,\n"
           "Estimated Game Time Start: 20 November 2026, 9:00 PM AEDT (can be delayed so continue the process as normal)\n\n"
           "Rus Handicap Games Spread: -2.5\nPapamichail Handicap Games Spread: +2.5\nCombined Total: Over/Under 21 Games\n")
    _, _, r0 = run(msg)
    assert r0[0]["quality"] == "MINIMAL" and {"surface", "rest", "round", "price"} <= set(r0[0]["info_missing"])
    pairs_sum(r0)
    assert [r for r in r0 if r["family"] == "TOTAL"][0]["p_push"] > 0
    assert all(r["bet"] == "NO BET" for r in r0)
    _, _, r2 = run(msg + "Surface: clay\nRest: Rus 2; Papamichail 60\n")
    assert "rest" in r2[0]["info_used"] and r2[0]["quality"] == "PARTIAL"
    pairs_sum(r2)


def test_slam_formats():
    base = ("Upcoming Tennis Match: Jannik Sinner vs Carlos Alcaraz, Australian Open,\n"
            "Estimated Game Time Start: 25 January 2027, 7:30 PM AEDT (can be delayed so continue the process as normal)\n\n"
            "Sinner Handicap Games Spread: -1.5\nAlcaraz Handicap Games Spread: +1.5\nCombined Total: Over/Under 38.5 Games\n")
    _, _, rq = run(base + "Round: QF\n")
    _, _, rl = run(base + "Round: Q1\n")
    pairs_sum(rq)
    pairs_sum(rl)
    over5 = [r for r in rq if r["side"] == "OVER"][0]["p"]
    over3 = [r for r in rl if r["side"] == "OVER"][0]["p"]
    assert over5 > 0.4 and over3 < 0.05


def test_as_of_leakage():
    _, _, r = run(owner_tennis(), as_of="2026-10-01")
    assert "snapshot 2026-10-01" in r[0]["basis"]
    _, _, r = run(owner_tennis(), as_of="2026-08-15")
    assert "snapshot 2026-07-01" in r[0]["basis"]
    with pytest.raises(ValueError):
        run(owner_tennis(), as_of="2025-06-01")


def test_winner_blend_off_and_price_never_moves_p():
    assert PI.CONFIG["use_market_winner_blend"] is False
    m = owner_tennis().replace("Combined Total: Over/Under 20.5 Games", "Tubello ML\nTeichmann ML\n")
    _, _, a = run(m)
    _, _, b = run(m + "Price: Tubello @ 2.40; Teichmann @ 1.60\n")
    wa = {r["side"]: r for r in a if r["family"] == "WINNER"}
    wb = {r["side"]: r for r in b if r["family"] == "WINNER"}
    assert wa and abs(wa["HOME"]["p"] - wb["HOME"]["p"]) < 1e-12
    assert all(r["bet"] == "NO BET" for r in b if r["family"] == "WINNER")
