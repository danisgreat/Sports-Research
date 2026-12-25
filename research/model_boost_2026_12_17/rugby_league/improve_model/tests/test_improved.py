"""pytest research/model_boost_2026_12_17/rugby_league/improve_model/tests/test_improved.py"""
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
NRL = """Upcoming Rugby League Game: Melbourne Storm vs Penrith Panthers, NRL,
Estimated Game Time Start: 12 March 2027, 7:50 PM AEDT (can be delayed so continue the process as normal)

Melbourne Storm -2.5
Penrith Panthers +2.5
Melbourne Storm ML
Penrith Panthers ML
Combined Total: Over/Under 44.5 Points
"""


def _mod():
    spec = importlib.util.spec_from_file_location("rl_improved", HERE / "predict_improved.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _best():
    spec = importlib.util.spec_from_file_location("rl_best_t", HERE.parent / "best" / "predict_best.py")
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
        for k in ("info_used", "info_missing", "basis", "market_p_assumed"):
            assert k in r
        key = (r["family"], r["line"].lstrip("+-") if r["family"] == "HANDICAP" else r["line"])
        by.setdefault(key, []).append(r)
    for key, pair in by.items():
        if len(pair) == 2:
            a, b = pair
            assert abs(a["p"] + b["p"] + a["p_push"] - 1) < 1e-6, (key, a["p"], b["p"], a["p_push"])


def test_same_outputs_as_best():
    M, B = _mod(), _best()
    g = parse_message(_owner_rl())
    a, b = M.predict(g, contracts_for(g)), B.predict(g, contracts_for(g))
    assert len(a) == len(b) == 4
    _check(a)
    for x, y in zip(a, b):
        assert set(y) <= set(x)
        assert x["quality"] == y["quality"] == "MINIMAL" and x["bet"] == "NO BET"
        assert x["info_missing"] == y["info_missing"]
        # no price: handicap and total stay at 0.5 at the request's line, exactly as predict_best
        if x["family"] in ("HANDICAP", "TOTAL"):
            assert abs(x["p"] - 0.5 * (1 - x["p_push"])) < 1e-9


def test_owner_example_with_all_information():
    M = _mod()
    g = parse_message(_owner_rl().rstrip() + "\n" + INFO)
    rows = M.predict(g, contracts_for(g))
    _check(rows)
    for r in rows:
        assert r["market_p_assumed"] is False and r["quality"] == "FULL" and r["info_missing"] == []
        for k in ("price", "close", "opening", "lineups", "out", "venue", "book", "bet time", "weather"):
            assert k in r["info_used"], k
    hc = {r["side"]: r for r in rows if r["family"] == "HANDICAP"}
    assert hc["HOME"]["p"] > 0.5
    assert hc["HOME"]["bet"].startswith("WATCH: R7")
    assert not any(r["bet"] == "BET" for r in rows)


def test_priced_line_equals_market():
    """At the priced line p is the de-margined price, whatever the score model says."""
    M = _mod()
    g = parse_message(NRL + "Price: Melbourne Storm -2.5 @ 1.80; Penrith Panthers +2.5 @ 2.05\nBook: Betfair\n")
    rows = M.predict(g, contracts_for(g))
    _check(rows)
    hc = {r["side"]: r for r in rows if r["family"] == "HANDICAP"}
    q = (1 / 1.80) / (1 / 1.80 + 1 / 2.05)
    assert abs(hc["HOME"]["p"] / (1 - hc["HOME"]["p_push"]) - q) < 1e-6


def test_player_values_move_p_model_only():
    M = _mod()
    par = M.params()
    g0 = parse_message(NRL)
    r0 = M.predict(g0, contracts_for(g0))
    g1 = parse_message(NRL + "Out: Melbourne Storm: Jahrome Hughes, Harry Grant, Ryan Papenhuyzen; Penrith Panthers: none\n")
    r1 = M.predict(g1, contracts_for(g1))
    _check(r1)
    for a, b in zip(r0, r1):
        if a["family"] in ("HANDICAP", "TOTAL"):
            assert abs(a["p"] - b["p"]) < 1e-12          # no price: still 0.5 at the request's line
    if par.get("players"):
        h0 = [r for r in r0 if r["family"] == "HANDICAP" and r["side"] == "HOME"][0]
        h1 = [r for r in r1 if r["family"] == "HANDICAP" and r["side"] == "HOME"][0]
        assert h1["p_model"] < h0["p_model"], (h0["p_model"], h1["p_model"])
        assert "player values" in h1["basis"]


def test_no_passed_rule_so_never_bet():
    M = _mod()
    assert not M._pb().params().get("passed_rules")
    g = parse_message(_owner_rl().rstrip() + "\n" + INFO)
    assert all(r["bet"] != "BET" for r in M.predict(g, contracts_for(g)))


@pytest.mark.skipif(not PRIVATE_TABLE.exists(), reason="private results table not on this machine")
def test_leakage_as_of_uses_only_earlier_games():
    M = _mod()
    B = M._pb()._base()
    text = """Upcoming Rugby League Game: Penrith Panthers vs Melbourne Storm, NRL,
Estimated Game Time Start: 1 March 2025, 7:35 PM AEDT (can be delayed so continue the process as normal)

Panthers -2.5
Storm +2.5
Combined Total: Over/Under 44.5 Points
"""
    g = parse_message(text)
    c = contracts_for(g)
    rows = M.predict(g, c, as_of="2025-02-27")
    st = B._replay(__import__("datetime").date(2025, 2, 27), "NRL")
    assert st["max_row_date"] < "2025-02-27"
    later = M.predict(g, c, as_of="2025-03-10")
    assert any(abs(a["p_model"] - b["p_model"]) > 1e-6 for a, b in zip(rows, later))
    # team lists are not applied for a past as_of (stored lists are the latest ones)
    g2 = parse_message(text + "Out: Penrith Panthers: Nathan Cleary; Melbourne Storm: none\n")
    r2 = M.predict(g2, contracts_for(g2), as_of="2025-02-27")
    for a, b in zip(rows, r2):
        assert abs(a["p_model"] - b["p_model"]) < 1e-12


def test_weather_moves_total_p_model_only():
    M = _mod()
    g0 = parse_message(NRL)
    g1 = parse_message(NRL + "Weather: heavy rain, ground wet\n")
    r0, r1 = M.predict(g0, contracts_for(g0)), M.predict(g1, contracts_for(g1))
    for a, b in zip(r0, r1):
        assert abs(a["p"] - b["p"]) < 1e-12 or a["family"] == "WINNER"
        if a["family"] == "TOTAL":
            assert (b["p_model"] < a["p_model"]) == (a["side"] == "OVER")
    u = [r for r in r1 if r["family"] == "TOTAL" and r["side"] == "UNDER"][0]
    assert u["bet"].startswith("WATCH: R12")
