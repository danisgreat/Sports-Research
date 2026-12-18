"""pytest research/model_boost_2026_12_17/rugby_league/best/tests/test_best.py"""
import importlib.util
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))

from ml.one_chat_ops import contracts_for, parse_message, split_messages  # noqa: E402

PRIVATE_TABLE = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_league/tables/GAMES.csv"

INFO = """Price: Australia -3.5 @ 1.91; New Zealand +3.5 @ 1.91; Over 41.5 @ 1.87; Under 41.5 @ 1.95
Opening: Australia -2.5 @ 1.91 (posted 15 November 2026, 6:45 PM AEDT)
Close: Australia -4.5 @ 1.90; New Zealand +4.5 @ 1.92
Bet time: 15 November 2026, 7:00 PM AEDT
Book: Pinnacle
Venue: Accor Stadium (neutral)
Lineups: Australia: Tedesco, Addo-Carr, Gutherson, Staggs, Cotric, Munster, Cleary, Haas, Grant, Fa'asuamaleaui, Crichton, Trbojevic, Yeo, Hunt, Lane, Lomax, Carrigan; New Zealand: Nicoll-Klokstad, Tuivasa-Sheck, Manu, Pompey, Johnston, Hughes, Metcalf, Papali'i, Brown, Fisher-Harris, Laurie, Utoikamanu, Nikora, Mauafu, Aloiai, Vete, Talakai
Out: Australia: none; New Zealand: Joseph Manu
Rest: Australia 7; New Zealand 7
Round: Final
Referee: Grant Atkins
Weather: 18C, wind 10 km/h, dry
"""


def _mod():
    spec = importlib.util.spec_from_file_location("rl_best", HERE / "predict_best.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _owner_rl():
    from ml.tests.test_req_v6_owner_formats import OWNER
    msgs = [m for m in split_messages(OWNER) if m.startswith("Upcoming Rugby League")]
    assert len(msgs) == 1
    return msgs[0]


def _check(rows):
    assert rows
    by = {}
    for r in rows:
        assert r["p"] is not None and 0 < r["p"] < 1, r
        assert 0 <= r["p_push"] < 1
        assert 0 < r["p_model"] < 1
        assert r["market_p"] is not None and 0 < r["market_p"] < 1
        assert r["quality"] in ("FULL", "PARTIAL", "MINIMAL")
        assert r["bet"] == "NO BET" or r["bet"].startswith("WATCH: "), r["bet"]
        assert "BET" != r["bet"]
        for k in ("info_used", "info_missing", "basis"):
            assert k in r
        key = (r["family"], r["line"].lstrip("+-") if r["family"] == "HANDICAP" else r["line"])
        by.setdefault(key, []).append(r)
    for key, pair in by.items():
        if len(pair) == 2:
            a, b = pair
            assert abs(a["p"] + b["p"] + a["p_push"] - 1) < 1e-6, (key, a["p"], b["p"], a["p_push"])
            assert abs(a["p_push"] - b["p_push"]) < 1e-9


def test_owner_example_no_information():
    M = _mod()
    g = parse_message(_owner_rl())
    rows = M.predict(g, contracts_for(g))
    assert len(rows) == 4
    _check(rows)
    for r in rows:
        assert r["market_p_assumed"] is True
        assert r["quality"] == "MINIMAL"
        assert "price" in r["info_missing"] and "lineups" in r["info_missing"]
        assert r["info_used"] == []
        assert r["bet"] == "NO BET"
        # no price: the request's line is the market's 50:50 line (validated), the score model is kept as p_model
        assert abs(r["p"] - 0.5 * (1 - r["p_push"])) < 1e-9


def test_owner_example_with_all_information():
    M = _mod()
    g = parse_message(_owner_rl().rstrip() + "\n" + INFO)
    assert {"price", "opening", "close", "lineups", "out", "venue", "book", "bet time"} <= set(g["info"])
    rows = M.predict(g, contracts_for(g))
    assert len(rows) == 4
    _check(rows)
    for r in rows:
        assert r["market_p_assumed"] is False
        assert r["quality"] == "FULL"
        assert r["info_missing"] == []
        for k in ("price", "close", "opening", "lineups", "out", "venue", "book", "bet time", "rest", "round",
                  "referee", "weather"):
            assert k in r["info_used"], k
    hc = {r["side"]: r for r in rows if r["family"] == "HANDICAP"}
    # the close (Australia -4.5 at about even money) is the most informed price: -3.5 must then be above 0.5
    assert hc["HOME"]["p"] > 0.5 and hc["HOME"]["market_p"] > 0.5
    # the opening was -2.5 (posted 15 minutes before the start); the close moved 2 points to Australia: R7 watch only
    assert hc["HOME"]["bet"].startswith("WATCH: R7")
    assert hc["AWAY"]["bet"] == "NO BET"


def test_whole_number_lines_push_and_one_sided_price():
    M = _mod()
    text = """Upcoming Rugby League Game: Penrith Panthers vs Melbourne Storm, NRL,
Estimated Game Time Start: 6 March 2027, 7:35 PM AEDT (can be delayed so continue the process as normal)

Panthers -2.0
Storm +2.0
Combined Total: Over/Under 44.0 Points
Price: Over 44 @ 1.95
"""
    g = parse_message(text)
    rows = M.predict(g, contracts_for(g))
    _check(rows)
    assert all(r["p_push"] > 0 for r in rows)
    tot = [r for r in rows if r["family"] == "TOTAL"]
    assert all(not r["market_p_assumed"] for r in tot)
    assert "one price only" in tot[0]["basis"]
    assert all(r["market_p_assumed"] for r in rows if r["family"] == "HANDICAP")
    assert all(r["quality"] == "PARTIAL" for r in rows)


def test_winner_read_off_handicap_and_watch_rules_never_bet():
    M = _mod()
    text = """Upcoming Rugby League Game: Melbourne Storm vs Wests Tigers, NRL,
Estimated Game Time Start: 12 March 2027, 7:50 PM AEDT (can be delayed so continue the process as normal)

Melbourne Storm -12.5
Wests Tigers +12.5
Melbourne Storm ML
Wests Tigers ML
Combined Total: Over/Under 46.5 Points
Price: Melbourne Storm -12.5 @ 1.91; Wests Tigers +12.5 @ 1.91; Melbourne Storm ML @ 1.12; Wests Tigers ML @ 7.50
Book: Betfair
"""
    g = parse_message(text)
    rows = M.predict(g, contracts_for(g))
    _check(rows)
    w = {r["side"]: r for r in rows if r["family"] == "WINNER"}
    assert "read off the handicap" in w["HOME"]["basis"]
    assert w["AWAY"]["bet"].startswith("WATCH: R4")
    assert not any(r["bet"] == "BET" for r in rows)
    # without the price the winner is still read off the request's handicap line (market_p assumed)
    g2 = parse_message(text.split("Price:")[0])
    rows2 = M.predict(g2, contracts_for(g2))
    w2 = {r["side"]: r for r in rows2 if r["family"] == "WINNER"}
    assert w2["HOME"]["market_p_assumed"] is True and "request's handicap line" in w2["HOME"]["basis"]
    assert w2["HOME"]["p"] > 0.75


def test_opening_for_another_line_is_not_carried_forward():
    M = _mod()
    g = parse_message(_owner_rl().rstrip() + "\nOpening: Australia -6.5 @ 1.91\n")
    rows = M.predict(g, contracts_for(g))
    _check(rows)
    hc = [r for r in rows if r["family"] == "HANDICAP"]
    assert all(r["market_p_assumed"] and abs(r["p"] - 0.5) < 1e-9 for r in hc)
    assert "opening price is for another line" in hc[0]["basis"]


def test_no_passed_rule_so_never_bet():
    M = _mod()
    par = M.params()
    assert not par.get("passed_rules"), "a passed rule would need its own test"
    g = parse_message(_owner_rl().rstrip() + "\n" + INFO)
    assert all(r["bet"] != "BET" for r in M.predict(g, contracts_for(g)))


@pytest.mark.skipif(not PRIVATE_TABLE.exists(), reason="private results table not on this machine")
def test_leakage_as_of_uses_only_earlier_games():
    M = _mod()
    B = M._base()
    text = """Upcoming Rugby League Game: Penrith Panthers vs Melbourne Storm, NRL,
Estimated Game Time Start: 1 March 2025, 7:35 PM AEDT (can be delayed so continue the process as normal)

Panthers -2.5
Storm +2.5
Combined Total: Over/Under 44.5 Points
"""
    g = parse_message(text)
    c = contracts_for(g)
    rows = M.predict(g, c, as_of="2025-02-27")
    base = B.predict(g, c, as_of="2025-02-27")
    st = B._replay(__import__("datetime").date(2025, 2, 27), "NRL")
    assert st["max_row_date"] < "2025-02-27"
    for r, b in zip(rows, base):
        assert abs(r["p_model"] - b["p"]) < 1e-9          # score model from the replayed (earlier-only) state
    later = M.predict(g, c, as_of="2025-03-10")
    assert any(abs(a["p_model"] - b["p_model"]) > 1e-6 for a, b in zip(rows, later))


def test_unvalidated_info_never_moves_p():
    """Team lists, referee, rest, venue, round: recorded but never change p or p_model (no out-of-time gain).
    Weather (rain / wet ground) changes only the score model's total (p_model), never p."""
    M = _mod()
    base_txt = _owner_rl().rstrip() + "\n"
    g0 = parse_message(base_txt)
    r0 = M.predict(g0, contracts_for(g0))
    extra = ("Lineups: Australia: Tedesco, Munster, Cleary; New Zealand: Nicoll-Klokstad, Hughes, Metcalf\n"
             "Out: Australia: Nathan Cleary; New Zealand: none\nReferee: Grant Atkins\nRest: Australia 5; New Zealand 9\n")
    g1 = parse_message(base_txt + extra)
    r1 = M.predict(g1, contracts_for(g1))
    for a, b in zip(r0, r1):
        assert abs(a["p"] - b["p"]) < 1e-12 and abs(a["p_model"] - b["p_model"]) < 1e-12
    g2 = parse_message(base_txt + "Weather: heavy rain, ground wet\n")
    r2 = M.predict(g2, contracts_for(g2))
    for a, b in zip(r0, r2):
        assert abs(a["p"] - b["p"]) < 1e-12
        if a["family"] == "TOTAL" and M.params()["weather"]["use"]:
            assert (b["p_model"] < a["p_model"]) == (a["side"] == "OVER")
    # R12 (under in the wet) was measured on NRL only: a Test match gets no watch flag from it
    assert not any("R12" in r["bet"] for r in r2)
    nrl = """Upcoming Rugby League Game: Penrith Panthers vs Melbourne Storm, NRL,
Estimated Game Time Start: 6 March 2027, 7:35 PM AEDT (can be delayed so continue the process as normal)

Combined Total: Over/Under 40.5 Points
Weather: rain, ground wet
"""
    g3 = parse_message(nrl)
    r3 = M.predict(g3, contracts_for(g3))
    u = [r for r in r3 if r["family"] == "TOTAL" and r["side"] == "UNDER"][0]
    assert u["bet"].startswith("WATCH: R12") and "weather" in u["info_used"]
