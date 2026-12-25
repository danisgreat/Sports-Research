"""pytest for the best American football model (predict_best.py), 18 December 2026."""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(FOLDER, "../../../.."))
sys.path.insert(0, ROOT)
sys.path.insert(0, FOLDER)

import predict_best as PB  # noqa: E402

# The owner's American football example, exactly as in ml/tests/test_req_v6_owner_formats.py
OWNER = """Upcoming American Football Game: Alabama @ Vanderbilt, NCAAF,
Estimated Game Time Start: 15 November 2026, 4:45 AM AEDT (can be delayed so continue the process as normal)

Alabama -14.5
Vanderbilt +14.5
Combined Total: Over/Under 48.5 Points
"""
OWNER_ALL_INFO = OWNER + """Price: Alabama -14.5 @ 1.91; Vanderbilt +14.5 @ 1.91; Over 48.5 @ 1.87; Under 48.5 @ 1.95
Opening: Alabama -14.5 @ 1.91 (posted 9 November 2026 10:00 AEDT); Over 48.5 @ 1.91 (posted 9 November 2026 10:00 AEDT)
Close: Alabama -15.5 @ 1.91
Bet time: 10 November 2026 09:00 AEDT
Book: DraftKings
QB: Alabama = Ty Simpson; Vanderbilt = Diego Pavia
Out: Alabama: none; Vanderbilt: none
Weather: 12C, wind 15 km/h
Venue: FirstBank Stadium
Rest: Alabama 7; Vanderbilt 7
Notes: night game
"""
NFL = """Upcoming American Football Game: SF 49ers @ LA Rams, NFL,
Estimated Game Time Start: 11 January 2027, 8:15 AM AEDT (can be delayed so continue the process as normal)
(Including OT)
49ers +3
Rams -3
Combined Total: Over/Under 47 Points
"""
NFL_INFO = NFL + """Price: 49ers +3 @ 1.95; Rams -3 @ 1.87; Over 47 @ -110; Under 47 @ -110
QB: 49ers = Brock Purdy; Rams = Matthew Stafford
Weather: 14C, wind 10 km/h
Venue: SoFi Stadium
"""
NFL_ML = """Upcoming American Football Game: KC Chiefs @ LV Raiders, NFL,
Estimated Game Time Start: 22 December 2026, 8:15 AM AEDT (can be delayed so continue the process as normal)
(Including OT)
Chiefs ML
Raiders ML
Combined Total: Over/Under 44.5 Points
"""


def parsed(text):
    from ml import one_chat_ops as o
    g = o.parse_message(text)
    return g, o.contracts_for(g)


def check(rows):
    assert rows
    by = {}
    for r in rows:
        assert r["p"] is not None and 0 < r["p"] < 1, r
        assert 0 < r["p_model"] < 1
        assert r["quality"] in ("FULL", "PARTIAL", "MINIMAL")
        assert isinstance(r["info_used"], list) and isinstance(r["info_missing"], list)
        assert r["bet"] == "NO BET" or r["bet"].startswith("WATCH: "), r["bet"]
        assert r["basis"]
        by.setdefault((r["label"], r["family"]), []).append(r)
    for rs in by.values():
        assert len(rs) == 2
        push = rs[0].get("p_push", 0.0)
        assert abs(push - rs[1].get("p_push", 0.0)) < 1e-12
        assert abs(rs[0]["p"] + rs[1]["p"] + push - 1) < 1e-9, rs
        assert abs(rs[0]["market_p"] + rs[1]["market_p"] + push - 1) < 1e-9, rs


def test_owner_example():
    g, c = parsed(OWNER)
    rows = PB.predict(g, c)
    check(rows)
    for r in rows:
        assert r["quality"] == "MINIMAL" and "price" in r["info_missing"]
        assert r["market_p_assumed"] is True and r["info_used"] == []
        assert r["bet"] == "NO BET"
    sp = {r["side"]: r for r in rows if r["family"] == "HANDICAP"}
    assert sp["HOME"]["p"] == pytest.approx(0.5)  # college spreads: the market's 0.5 at a standard price
    assert sp["AWAY"]["p_model"] > 0.5            # the score model alone likes Alabama -14.5


def test_owner_example_all_info():
    g, c = parsed(OWNER_ALL_INFO)
    assert set(g["info"]) >= {"price", "opening", "close", "bet time", "book", "qb", "out", "weather", "venue", "rest"}
    rows = PB.predict(g, c)
    check(rows)
    for r in rows:
        assert r["quality"] == "FULL" and r["info_missing"] == []
        assert r["market_p_assumed"] is False
        assert {"price", "opening", "bet time", "venue"} <= set(r["info_used"])
        assert "qb" not in r["info_used"] and "weather" not in r["info_used"]  # not used for college
    to = {r["side"]: r for r in rows if r["family"] == "TOTAL"}
    assert to["OVER"]["market_p"] == pytest.approx((1 / 1.87) / (1 / 1.87 + 1 / 1.95))
    # the request's line equals the opener, so the opener rules are evaluated (WATCH at most, never BET)
    assert any("opening-line model" in r["basis"] for r in rows)


def test_nfl_info_moves_score_model_not_p():
    g, c = parsed(NFL)
    base = {(r["family"], r["side"]): r for r in PB.predict(g, c)}
    gi, ci = parsed(NFL_INFO)
    rows = PB.predict(gi, ci)
    check(rows)
    full = {(r["family"], r["side"]): r for r in rows}
    assert all(r["quality"] == "FULL" for r in rows)
    g2, c2 = parsed(NFL_INFO.replace("Rams = Matthew Stafford", "Rams = Stetson Bennett"))
    backup = {(r["family"], r["side"]): r for r in PB.predict(g2, c2)}
    # a backup QB lowers the Rams' chance in the score model, but p (the market's) does not move
    assert backup[("HANDICAP", "HOME")]["p_model"] < full[("HANDICAP", "HOME")]["p_model"] - 0.02
    nopush = lambda r: r["p"] / (1 - r.get("p_push", 0.0))  # noqa: E731  (the push share comes from the score model)
    assert nopush(backup[("HANDICAP", "HOME")]) == pytest.approx(nopush(full[("HANDICAP", "HOME")]))
    # de-margined price at -3 (push separated)
    r = full[("HANDICAP", "HOME")]
    m = (1 / 1.87) / (1 / 1.87 + 1 / 1.95)
    assert r["market_p"] == pytest.approx(m * (1 - r["p_push"]))
    assert base[("HANDICAP", "HOME")]["market_p_assumed"] is True


def test_missing_info_flags():
    g, c = parsed(NFL + "Price: 49ers +3 @ 1.91; Rams -3 @ 1.91; Over 47 @ 1.91; Under 47 @ 1.91\n")
    rows = PB.predict(g, c)
    assert all(r["quality"] == "MINIMAL" and "qb" in r["info_missing"] for r in rows)  # QB is REQUIRED for the NFL
    g, c = parsed(NFL + "Price: 49ers +3 @ 1.91; Rams -3 @ 1.91\nQB: 49ers = Brock Purdy; Rams = Matthew Stafford\n")
    rows = PB.predict(g, c)
    assert all(r["quality"] == "PARTIAL" for r in rows)
    assert all(set(r["info_missing"]) == {"weather", "venue"} for r in rows)
    tot = [r for r in rows if r["family"] == "TOTAL"]
    assert all(r["market_p_assumed"] for r in tot)  # the Price line quoted no total


def test_out_line_naming_the_starter_counts_as_a_qb_change():
    g, c = parsed(NFL + "Price: 49ers +3 @ 1.91; Rams -3 @ 1.91\nOut: Rams: Matthew Stafford; 49ers: none\n")
    out = {(r["family"], r["side"]): r for r in PB.predict(g, c)}
    g0, c0 = parsed(NFL + "Price: 49ers +3 @ 1.91; Rams -3 @ 1.91\n")
    base = {(r["family"], r["side"]): r for r in PB.predict(g0, c0)}
    assert out[("HANDICAP", "HOME")]["p_model"] < base[("HANDICAP", "HOME")]["p_model"]
    assert "out" in out[("HANDICAP", "HOME")]["info_used"]


def test_winner_with_moneyline_price_uses_the_market():
    g, c = parsed(NFL_ML + "Price: Chiefs @ -250; Raiders @ +210\n")
    rows = PB.predict(g, c)
    check(rows)
    w = {r["side"]: r for r in rows if r["family"] == "WINNER"}
    a, h = 1 / (1 + 100 / 250), 1 / (1 + 210 / 100)
    assert w["AWAY"]["market_p"] / (1 - w["AWAY"].get("p_push", 0.0)) == pytest.approx(a / (a + h))
    assert w["AWAY"]["p"] == pytest.approx(w["AWAY"]["market_p"])
    g0, c0 = parsed(NFL_ML)
    w0 = {r["side"]: r for r in PB.predict(g0, c0) if r["family"] == "WINNER"}
    assert w0["AWAY"]["p"] == pytest.approx(w0["AWAY"]["p_model"])  # no price: the score model


def test_bet_is_never_bet():
    assert PB.PASSED_RULES == ()
    texts = [OWNER, OWNER_ALL_INFO, NFL, NFL_INFO, NFL_ML,
             NFL_INFO.replace("Rams = Matthew Stafford", "Rams = Stetson Bennett"),
             OWNER_ALL_INFO.replace("Over 48.5 @ 1.87; Under 48.5 @ 1.95", "Over 48.5 @ 2.30; Under 48.5 @ 2.30")]
    for t in texts:
        g, c = parsed(t)
        for r in PB.predict(g, c):
            assert r["bet"] != "BET" and not r["bet"].startswith("BET")


def test_leakage_as_of():
    if not os.path.exists(PB.V1.PRIVATE_HISTORY):
        pytest.skip("private results table not present")
    g, c = parsed(NFL_INFO)
    past = PB.predict(g, c, as_of="2026-10-01")
    v2 = PB.V2.predict(dict(g, home_qb="Matthew Stafford", away_qb="Brock Purdy"), c, as_of="2026-10-01")
    # with as_of before the committed state date the replay uses only earlier results and the QB table is switched off
    for r, v in zip(past, v2):
        assert r["p_model"] == pytest.approx(v["p"])
    gb, cb = parsed(NFL_INFO.replace("Rams = Matthew Stafford", "Rams = Stetson Bennett"))
    pastb = PB.predict(gb, cb, as_of="2026-10-01")
    assert [r["p_model"] for r in pastb] == pytest.approx([r["p_model"] for r in past])
    now = PB.predict(g, c)
    assert any(abs(a["p_model"] - b["p_model"]) > 1e-6 for a, b in zip(past, now))
