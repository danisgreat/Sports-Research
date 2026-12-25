"""pytest research/model_boost_2026_12_17/rugby_union/best/tests/test_best.py  (committed files only)."""
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[3]
for p in (HERE, HERE.parent, ROOT):
    sys.path.insert(0, str(p))

import predict_best as PB  # noqa: E402

ALL_INFO = """Price: Leinster -8.5 @ 1.90 (bet365); Munster +8.5 @ 1.90 (bet365); Leinster -8.5 @ 1.95 (Pinnacle); Munster +8.5 @ 1.92 (Pinnacle)
Price: Over 45.5 @ 1.87; Under 45.5 @ 1.95
Opening: Leinster -8.5 @ 2.00; Munster +8.5 @ 1.80 (posted 22 December 2026 10:00 AEDT)
Bet time: 26 December 2026 20:00 AEDT
Book: bet365
Lineups: Leinster: Andrew Porter, Dan Sheehan, Tadhg Furlong, Joe McCarthy, James Ryan, Ryan Baird, Josh van der Flier, Jack Conan, Jamison Gibson-Park, Sam Prendergast, James Lowe, Robbie Henshaw, Garry Ringrose, Tommy O'Brien, Hugo Keenan
Lineups: Munster: Jeremy Loughman, Niall Scannell, Oli Jager, Jean Kleyn, Tadhg Beirne, Peter O'Mahony, John Hodnett, Gavin Coombes, Craig Casey, Jack Crowley, Shane Daly, Alex Nankivell, Tom Farrell, Calvin Nash, Mike Haley
Out: Leinster: Caelan Doris; Munster: none
Weather: 8C, wind 20 km/h, light rain
Venue: Aviva Stadium
Rest: Leinster 7; Munster 6
Referee: Andrew Brace
Notes: interpro derby
"""


def _owner(extra=""):
    from ml.one_chat_ops import contracts_for, parse_message, split_messages
    from ml.tests.test_req_v6_owner_formats import OWNER
    msg = [m for m in split_messages(OWNER) if m.startswith("Upcoming Rugby Union")][0]
    if extra:
        msg = msg.rstrip("\n") + "\n" + extra
    g = parse_message(msg)
    return g, contracts_for(g)


def _pairs_ok(rows):
    by = {}
    for r in rows:
        assert 0 < r["p"] < 1
        by.setdefault((r["label"], r["family"]), []).append(r)
    for (_, fam), rs in by.items():
        assert len(rs) == 2
        if fam == "WINNER":
            assert abs(rs[0]["p"] + rs[1]["p"] - 1) < 1e-9
        else:
            assert abs(rs[0]["p"] + rs[1]["p"] - (1 - rs[0]["p_push"])) < 1e-9
            assert abs(rs[0]["p_push"] - rs[1]["p_push"]) < 1e-12
        if rs[0]["market_p"] == rs[0]["market_p"]:
            assert abs(rs[0]["market_p"] + rs[1]["market_p"] - 1) < 1e-9


def test_owner_example_without_information():
    g, cs = _owner()
    rows = PB.predict(g, cs)
    assert len(rows) == len(cs) == 4
    _pairs_ok(rows)
    for r in rows:
        assert r["market_p"] == 0.5 and r["market_p_assumed"] is True
        assert r["quality"] == "MINIMAL"
        assert set(r["info_missing"]) == {"price", "book", "bet time", "lineups"}
        assert r["bet"] == "NO BET"
        assert abs(r["p"] - 0.5 * (1 - r["p_push"])) < 1e-12          # no price: the line is read as even money
        assert 0 < r["p_model"] < 1 and r["basis"]


def test_owner_example_with_every_information_line():
    g, cs = _owner(ALL_INFO)
    assert {"price", "opening", "bet time", "book", "lineups", "out", "weather", "venue", "rest", "referee",
            "notes"} <= set(g["info"])
    assert len(cs) == 4                                   # information lines never become contracts
    rows = PB.predict(g, cs)
    _pairs_ok(rows)
    h = {r["side"]: r for r in rows}
    for r in rows:
        assert r["quality"] == "FULL" and r["info_missing"] == []
        assert r["market_p_assumed"] is False
        assert "lineups" in r["info_used"] and "rest" in r["info_used"] and "price" in r["info_used"]
        assert {"out", "weather", "venue", "referee", "notes"} <= set(r["info_ignored"])
        assert not r["bet"].startswith("BET")
    # handicap: two books de-margined and averaged; the opening move term (dev-fitted) applies to HANDICAP only
    m = ((1 / 1.90) / (1 / 1.90 + 1 / 1.90) + (1 / 1.95) / (1 / 1.95 + 1 / 1.92)) / 2
    assert abs(h["HOME"]["market_p"] - m) < 1e-9
    beta = PB.best_params()["opening_move"]["HANDICAP"]["beta"]
    po = (1 / 2.00) / (1 / 2.00 + 1 / 1.80)
    assert PB.best_params()["opening_move"]["HANDICAP"]["on"]
    want = PB._sig(PB._logit(m) + beta * (PB._logit(m) - PB._logit(po)))
    assert abs(h["HOME"]["p"] - want * (1 - h["HOME"]["p_push"])) < 1e-9
    assert h["HOME"]["best_price"] == 1.95 and h["AWAY"]["best_price"] == 1.92
    # total: market only (one book), no move term
    assert abs(h["OVER"]["p"] - (1 / 1.87) / (1 / 1.87 + 1 / 1.95)) < 1e-9
    # the lineup term moves the score model's margin, so p_model differs from the plain request's
    g0, _ = _owner()
    base = {r["side"]: r for r in PB.predict(g0, cs)}
    assert abs(h["HOME"]["p_model"] - base["HOME"]["p_model"]) > 1e-6
    assert "lineups:" in h["HOME"]["basis"] and "dsel" in h["HOME"]["basis"]


def test_winner_prices_and_american_odds():
    g, cs = _owner("Price: Leinster @ -400; Munster @ +320")
    cs = list(cs) + [dict(label="L9", family="WINNER", side="HOME", line=""), dict(label="L9", family="WINNER", side="AWAY", line="")]
    rows = PB.predict(g, cs)
    _pairs_ok(rows)
    w = [r for r in rows if r["family"] == "WINNER"]
    a, b = 1 + 100 / 400, 1 + 320 / 100
    assert abs(w[0]["market_p"] - (1 / a) / (1 / a + 1 / b)) < 1e-9
    assert w[0]["quality"] == "PARTIAL" and "book" in w[0]["info_missing"]
    hcp = [r for r in rows if r["family"] == "HANDICAP"]
    assert all(r["market_p_assumed"] for r in hcp)        # the winner price does not price the handicap line


def test_one_sided_price_is_flagged():
    g, cs = _owner("Price: Leinster -8.5 @ 1.80")
    rows = PB.predict(g, cs)
    _pairs_ok(rows)
    r = rows[0]
    assert "one side priced" in r["basis"] and r["market_p_assumed"] is False
    assert abs(r["market_p"] - (1 / 1.80) / PB.TYPICAL_OVERROUND["HANDICAP"]) < 1e-9


def test_bet_is_never_bet_without_a_passed_rule_and_watch_fires():
    assert PB.PASSED_RULES == ()
    g = {"sport": "Rugby Union", "competition": "NPC", "home": "Auckland", "away": "Bay of Plenty",
         "scheduled_start": "2026-08-28T19:35:00+12:00", "neutral": False,
         "info": {"price": ["Auckland +4.5 @ 1.90; Bay of Plenty -4.5 @ 1.90"]}}
    cs = [dict(label="L1", family="HANDICAP", side="HOME", line="4.5"), dict(label="L1", family="HANDICAP", side="AWAY", line="-4.5")]
    rows = PB.predict(g, cs, as_of="2026-08-28")
    _pairs_ok(rows)
    assert rows[0]["bet"].startswith("WATCH: P1 NPC home underdog")
    assert all(not r["bet"].startswith("BET") for r in rows)
    assert "interval includes 0" in rows[0]["basis"]


def test_leakage_as_of():
    """The score model replays only results dated before as_of, and the lineup history is cut at as_of too."""
    import predict as BASE
    g = {"sport": "Rugby Union", "competition": "URC", "home": "Leinster", "away": "Munster",
         "scheduled_start": "2024-03-01T06:00:00+11:00", "neutral": False}
    cs = [dict(label="L1", family="HANDICAP", side="HOME", line="-8.5"), dict(label="L1", family="HANDICAP", side="AWAY", line="8.5")]
    rows = PB.predict(g, cs, as_of="2024-02-25")
    b = BASE.predict(g, cs, as_of="2024-02-25")
    for r, q in zip(rows, b):
        assert abs(r["p_model"] - q["p"] / (1 - q["p_push"])) < 1e-12
    assert "state 2024-02-25" in rows[0]["basis"]
    # lineup history: the same selection share from a table that never held games on/after as_of
    from datetime import date
    t = PB._starters()
    names = list(t[t.team.eq("Leinster") & (t.date < "2024-02-25")].drop_duplicates("player_id").player_name[:15])
    gday, cut = date(2024, 3, 1).toordinal(), date(2024, 2, 25).toordinal()
    v1 = PB.selection_share("Leinster", names, gday, cut)
    orig = PB._starters
    try:
        PB._starters = lambda: orig()[orig().date < "2024-02-25"]
        v2 = PB.selection_share("Leinster", names, gday, cut)
    finally:
        PB._starters = orig
    assert v1[0] is not None and v1 == v2


def test_params_small():
    for f in (HERE / "params").iterdir():
        assert f.stat().st_size < 5_000_000
    P = PB.best_params()
    assert not P["lineup_cells"]["C1"]["on"] and P["lineup_cells"]["C4"]["on"]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
