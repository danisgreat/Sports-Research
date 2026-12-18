"""Tests for the ice hockey best model (BEST_SPEC.md). Run: python3 -m pytest research/model_boost_2026_12_17/ice_hockey/best/tests -q"""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
BEST = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(BEST, "../../../.."))
for p in (ROOT, BEST):
    if p not in sys.path:
        sys.path.insert(0, p)

from ml.one_chat_ops import contracts_for, parse_message, split_messages  # noqa: E402
from ml.tests.test_req_v6_owner_formats import OWNER  # noqa: E402
import predict_best as PB  # noqa: E402

HOCKEY = [m for m in split_messages(OWNER) if m.startswith("Upcoming Ice Hockey")][0]
INFO = ("Price: Rangers +1.5 @ 1.65; Flyers -0.5 @ 1.80; Rangers ML @ +105; Over 5.5 @ 1.95; Under 5.5 @ 1.87\n"
        "Opening: Over 5.5 @ 2.00; Under 5.5 @ 1.83 (posted 16 December 2026 10:00 AEDT)\n"
        "Close: Over 5.5 @ 1.90\n"
        "Bet time: 17 December 2026 18:30 AEDT\n"
        "Book: Pinnacle\n"
        "Goalies: Rangers = Igor Shesterkin; Flyers = Samuel Ersson\n"
        "Out: Rangers: none; Flyers: Sean Couturier\n"
        "Rest: Rangers 0 (back-to-back); Flyers 2\n"
        "Venue: Wells Fargo Center\n"
        "Notes: rivalry game\n")
PRIVATE = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/ice_hockey/tables/games.csv")


def _run(msg, as_of=None):
    g = parse_message(msg)
    return g, PB.predict(g, contracts_for(g), as_of=as_of)


def _sides_sum(rows):
    by = {}
    for r in rows:
        by.setdefault(r["label"], []).append(r)
    for lab, rs in by.items():
        assert len(rs) == 2, lab
        push = rs[0].get("p_push", 0.0)
        assert abs(rs[0].get("p_push", 0.0) - rs[1].get("p_push", 0.0)) < 1e-12
        assert abs(rs[0]["p"] + rs[1]["p"] - (1 - push)) < 1e-9, (lab, rs[0]["p"], rs[1]["p"], push)
        assert abs(rs[0]["market_p"] + rs[1]["market_p"] - (1 - push)) < 1e-9


def test_owner_example_no_info():
    g, rows = _run(HOCKEY)
    assert g["info"] == {}
    assert len(rows) == 6
    _sides_sum(rows)
    for r in rows:
        assert 0 < r["p"] < 1 and 0 < r["p_model"] < 1
        assert r["market_p_assumed"] is True
        assert abs(r["market_p"] - 0.5 * (1 - r.get("p_push", 0))) < 1e-12
        assert r["quality"] == "MINIMAL"
        assert "price" in r["info_missing"] and "rest" in r["info_missing"]  # state ends 15 Dec, game 17 Dec
        assert r["bet"] == "NO BET"
        assert r["info_used"] == []
    tot = [r for r in rows if r["family"] == "TOTAL"]
    assert all("opening" in r["info_missing"] for r in tot)
    # moneyline and puck line: v4 unchanged without a price; total: the NHL recalibration at the line
    for r in rows:
        if r["family"] == "HANDICAP":
            assert r["p"] == r["p_model"]
    assert all(r["p"] != r["p_model"] for r in tot)


def test_owner_example_all_info():
    g, rows = _run(HOCKEY + "\n" + INFO)
    assert set(g["info"]) == {"price", "opening", "close", "bet time", "book", "goalies", "out", "rest", "venue", "notes"}
    assert len(rows) == 6  # info lines never become contracts
    _sides_sum(rows)
    r = {(x["label"], x["side"]): x for x in rows}
    # moneyline: both sides priced -> multiplicative de-margining
    q = (1 / 1.80) / (1 / 1.80 + 1 / 2.05)
    assert abs(r[("L2", "HOME")]["p"] - q) < 1e-9 and r[("L2", "HOME")]["market_p_assumed"] is False
    # puck line: one side priced -> the development median overround removed
    m = PB.PMK._params()["margins"]["pl_c"]
    assert abs(r[("L1", "AWAY")]["p"] - (1 / 1.65) / (1 + m)) < 1e-9
    # total: Price (not Close) sets market_p; p stays the recalibrated model (the price did not beat it out of time)
    qo = (1 / 1.95) / (1 / 1.95 + 1 / 1.87)
    assert abs(r[("L3", "OVER")]["market_p"] - qo) < 1e-9
    _, rows0 = _run(HOCKEY + "\nRest: Rangers 0 (back-to-back); Flyers 2\n")
    p0 = {(x["label"], x["side"]): x["p"] for x in rows0}
    assert abs(r[("L3", "OVER")]["p"] - p0[("L3", "OVER")]) < 1e-12
    for x in rows:
        assert "price" in x["info_used"] and "rest" in x["info_used"]
        assert {"goalies", "out", "book", "bet time", "notes", "venue"} <= set(x["info_ignored"])
        assert x["info_missing"] == []
        assert x["quality"] == "FULL"
        assert x["bet"] in ("NO BET", f"WATCH: {PB.WATCH_RULE}")
        assert x["p_model"] != x["p"]
    # Rest changes the model: Rangers on a back-to-back lowers their chance against the no-rest-line model
    _, rows_nr = _run(HOCKEY + "\n" + INFO.replace("Rest: Rangers 0 (back-to-back); Flyers 2\n", ""))
    a = {(x["label"], x["side"]): x["p_model"] for x in rows_nr}
    assert r[("L2", "AWAY")]["p_model"] < a[("L2", "AWAY")]
    # Goalies never change p
    _, rows_ng = _run(HOCKEY + "\n" + INFO.replace("Goalies: Rangers = Igor Shesterkin; Flyers = Samuel Ersson\n", ""))
    assert [x["p"] for x in rows_ng] == [x["p"] for x in rows]
    assert [x["p_model"] for x in rows_ng] == [x["p_model"] for x in rows]


def test_watch_rule_fires_only_as_watch():
    _, rows = _run(HOCKEY + "\nOpening: Over 5.5 @ 2.10; Under 5.5 @ 1.75\n")
    bets = {(x["label"], x["side"]): x["bet"] for x in rows}
    assert bets[("L3", "OVER")] == f"WATCH: {PB.WATCH_RULE}"
    assert bets[("L3", "UNDER")] == "NO BET"
    assert all(b == "NO BET" for k, b in bets.items() if k[0] != "L3")
    over = [x for x in rows if x["label"] == "L3" and x["side"] == "OVER"][0]
    assert "interval includes 0" in over["basis"] and "opening" in over["info_used"]


def test_bet_is_never_bet():
    variants = ["", INFO, "Opening: Over 5.5 @ 2.40; Under 5.5 @ 1.55\n", "Opening: Under 5.5 @ 2.40; Over 5.5 @ 1.55\n",
                "Price: Flyers ML @ 3.50; Rangers ML @ 1.30\n", "Opening: Over 6 (posted 16 December 2026)\n"]
    for v in variants:
        _, rows = _run(HOCKEY + "\n" + v)
        for x in rows:
            assert x["bet"] == "NO BET" or x["bet"].startswith("WATCH: ")
            assert not x["bet"].startswith("BET")


def test_integer_total_push_and_one_sided_price():
    msg = HOCKEY.replace("Over/Under 5.5 Goals", "Over/Under 6 Goals") + "\nPrice: Over 6 @ -120\n"
    _, rows = _run(msg)
    _sides_sum(rows)
    t = [x for x in rows if x["family"] == "TOTAL"]
    assert all(x.get("p_push", 0) > 0.05 for x in t)
    over = [x for x in t if x["side"] == "OVER"][0]
    q = (1 / (1 + 100 / 120)) / (1 + PB.PMK._params()["margins"]["tot_c"])
    assert abs(over["market_p"] - q * (1 - over["p_push"])) < 1e-9 and over["market_p_assumed"] is False


def test_opening_moneyline_blend_and_price_priority():
    _, rows = _run(HOCKEY + "\nOpening: Flyers ML @ 1.70; Rangers ML @ 2.20\n")
    ml = {x["side"]: x for x in rows if x["label"] == "L2"}
    c = PB.PMK._params()["models"]["ML_OPEN"]["OPENBL"]
    qh = (1 / 1.7) / (1 / 1.7 + 1 / 2.2)
    exp = PB._sig(c["intercept"] + c["logit_p_mkt_open"] * PB._logit(qh) + c["logit_p_model"] * PB._logit(ml["HOME"]["p_model"]))
    assert abs(ml["HOME"]["p"] - exp) < 1e-9 and "opening" in ml["HOME"]["info_used"]
    _, rows2 = _run(HOCKEY + "\nOpening: Flyers ML @ 1.70; Rangers ML @ 2.20\nPrice: Flyers ML @ 1.80; Rangers ML @ 2.05\n")
    ml2 = {x["side"]: x for x in rows2 if x["label"] == "L2"}
    assert abs(ml2["HOME"]["p"] - (1 / 1.8) / (1 / 1.8 + 1 / 2.05)) < 1e-9


def test_other_competition_price_sets_market_p_only():
    msg = ("Upcoming Ice Hockey Game: SKA St. Petersburg vs CSKA Moscow, KHL,\n"
           "Estimated Game Time Start: 18 December 2026, 3:30 AM AEDT (can be delayed so continue the process as normal)\n"
           "(including OT)\nSKA St. Petersburg -0.5/ML\nCSKA Moscow +0.5\nCombined Total: Over/Under 4.5 Goals\n"
           "Price: SKA ML @ 1.70; CSKA ML @ 2.20\nRest: SKA 1; CSKA 3\n")
    _, rows = _run(msg)
    _sides_sum(rows)
    for x in rows:
        assert x["p"] == x["p_model"]
        assert x["bet"] == "NO BET"
    ml = [x for x in rows if x["label"] == "L1" and x["side"] == "HOME"][0]
    assert ml["market_p_assumed"] is False and abs(ml["market_p"] - (1 / 1.7) / (1 / 1.7 + 1 / 2.2)) < 1e-9
    assert "price" in ml["info_used"] and "rest" in ml["info_used"]


def test_parsers():
    g = {"home": "PHI Flyers", "away": "NY Rangers"}
    assert PB.parse_rest(["Rangers 0 (back-to-back); Flyers 2"], g) == {"AWAY": 1, "HOME": 3}
    assert PB.parse_rest(["NY Rangers: back-to-back; PHI Flyers 3 days"], g) == {"AWAY": 1, "HOME": 4}
    pr, bad = PB.parse_prices(["Rangers +1.5 @ 1.65; Flyers -0.5/ML @ -135; Over 5.5 @ 1.95; Under @ +100; nonsense"], g)
    assert pr[("HCP", "AWAY", 1.5)] == 1.65 and abs(pr[("ML", "HOME")] - (1 + 100 / 135)) < 1e-12
    assert pr[("TOT", "OVER", 5.5)] == 1.95 and pr[("TOT", "UNDER", None)] == 2.0
    assert bad == ["nonsense"]


@pytest.mark.skipif(not os.path.exists(PRIVATE), reason="private results table not on this machine")
def test_as_of_leakage():
    # an as_of inside the market layer's fit window: prices never change p, the WATCH rule cannot fire, and the base
    # model replays only results dated before as_of
    _, rows = _run(HOCKEY + "\n" + INFO, as_of="2022-03-01")
    for x in rows:
        assert x["p"] == x["p_model"] or x["family"] == "TOTAL" and abs(x["p"] - x["p_model"]) < 1e-12
        assert x["bet"] == "NO BET"
        assert "replayed" in x["basis"] and "dated before 2022-03-01" in x["basis"]
    import pandas as pd
    d = pd.read_csv(PRIVATE, usecols=["ts"])
    n = int(((d.ts // 86400) < (pd.Timestamp("2022-03-01").value // 10**9 // 86400)).sum())
    assert f"replayed {n} results" in rows[0]["basis"]
    # the same request a day later sees more results: the state really is cut at as_of
    _, rows2 = _run(HOCKEY + "\n" + INFO, as_of="2022-03-02")
    assert rows2[0]["basis"] != rows[0]["basis"]
