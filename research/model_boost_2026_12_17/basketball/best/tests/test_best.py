"""pytest for the best basketball model (committed files only)."""
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

import predict_best as PB  # noqa: E402
from ml.one_chat_ops import contracts_for, parse_message, split_messages  # noqa: E402
from ml.tests.test_req_v6_owner_formats import OWNER as OWNER_ALL  # noqa: E402

OWNER = split_messages(OWNER_ALL)[0]          # the owner's basketball example (Spurs @ Raptors, 17 Dec 2026)
assert OWNER.startswith("Upcoming Basketball Game")

INFO = """Price: Spurs -2.5 @ 1.91; Raptors +2.5 @ 1.91; Over 217.5 @ 1.95; Under 217.5 @ 1.87
Opening: Spurs -3 @ 1.91; Over 219.5 @ 1.91 (posted 16 December 2026 10:00 AEDT)
Bet time: 17 December 2026 09:30 AEDT
Book: Pinnacle
Out: Spurs: Victor Wembanyama; Raptors: none
Rest: Spurs 1; Raptors 2
Venue: Scotiabank Arena
Referee: Scott Foster
Lineups: Spurs: De'Aaron Fox, Stephon Castle, Devin Vassell, Harrison Barnes, Luke Kornet
Notes: test request with every information line
"""


def _with_info(text, info):
    head, rest = text.split("\n", 1)
    return head + "\n" + info + rest


def _check(rows):
    assert rows
    by = {}
    for r in rows:
        assert r["p"] is not None and 0 < r["p"] < 1, r
        assert 0 <= r["p_push"] < 1 and 0 < r["p_model"] < 1 and 0 < r["market_p"] < 1
        assert r["quality"] in ("FULL", "PARTIAL", "MINIMAL")
        assert r["bet"] == "NO BET" or r["bet"].startswith("WATCH: ") or r["bet"].startswith("BET: ")
        by.setdefault((r["family"], r["label"]), []).append(r)
    for (fam, _), pair in by.items():
        if len(pair) == 2:
            push = 0 if fam == "WINNER" else pair[0]["p_push"]
            assert abs(pair[0]["p"] + pair[1]["p"] + push - 1) < 1e-6, (fam, pair)
            assert abs(pair[0]["p_model"] + pair[1]["p_model"] + push - 1) < 1e-6
            assert abs(pair[0]["p_push"] - pair[1]["p_push"]) < 1e-9


def test_owner_example_lines_only():
    g = parse_message(OWNER)
    rows = PB.predict(g, contracts_for(g))
    _check(rows)
    for r in rows:
        assert r["market_p_assumed"] is True and r["market_p"] == 0.5
        assert r["quality"] == "MINIMAL"
        assert set(r["info_missing"]) >= {"price", "out", "opening"}
        assert r["bet"] == "NO BET"
        assert "unknown" not in r["basis"]
        # NBA spreads and totals at a closing-type line: the score model is not blended (it did not beat the market)
        assert r["p"] == pytest.approx(0.5 * (1 - r["p_push"]))


def test_owner_example_with_every_info_line():
    g = parse_message(_with_info(OWNER, INFO))
    assert {"price", "opening", "out", "rest", "venue", "referee", "lineups", "notes", "book", "bet time"} <= set(g["info"])
    rows = PB.predict(g, contracts_for(g))
    _check(rows)
    by = {(r["family"], r["side"]): r for r in rows}
    sp = by[("HANDICAP", "AWAY")]
    assert sp["market_p_assumed"] is False and sp["market_p"] == pytest.approx(0.5)
    assert "price" in sp["info_used"] and "out" in sp["info_used"]
    assert sp["info_missing"] == []
    ov = by[("TOTAL", "OVER")]
    assert ov["market_p"] == pytest.approx((1 / 1.95) / (1 / 1.95 + 1 / 1.87))
    assert ov["quality"] == "FULL"
    assert "referee" in ov["info_ignored"] and "lineups" in ov["info_ignored"]


def test_out_moves_the_score_model_not_the_closing_line_probability():
    g0 = parse_message(_with_info(OWNER, "Out: Spurs: none; Raptors: none\n"))
    g1 = parse_message(_with_info(OWNER, "Out: Spurs: Victor Wembanyama; Raptors: none\n"))
    a = {(r["family"], r["side"]): r for r in PB.predict(g0, contracts_for(g0))}
    b = {(r["family"], r["side"]): r for r in PB.predict(g1, contracts_for(g1))}
    assert b[("HANDICAP", "AWAY")]["p_model"] < a[("HANDICAP", "AWAY")]["p_model"]   # Spurs weaker without him
    assert b[("HANDICAP", "AWAY")]["p"] == pytest.approx(a[("HANDICAP", "AWAY")]["p"])


def test_missing_info_flags():
    g = parse_message(_with_info(OWNER, "Price: Spurs -2.5 @ 1.91; Raptors +2.5 @ 1.91\n"))
    rows = PB.predict(g, contracts_for(g))
    _check(rows)
    for r in rows:
        assert "price" not in r["info_missing"] and {"out", "opening"} <= set(r["info_missing"])
        assert r["quality"] in ("PARTIAL", "MINIMAL")
    tot = [r for r in rows if r["family"] == "TOTAL"]
    assert all(r["market_p_assumed"] for r in tot)          # the price given was for the spread only


OPEN_TOTAL = """Upcoming Basketball Game: SA Spurs @ TOR Raptors, NBA,
Estimated Game Time Start: 17 December 2026, 11:40 AM AEDT (can be delayed so continue the process as normal)
(Including OT)
Combined Total: Over/Under 199.5 Points
Opening: Over 199.5 @ 1.91; Under 199.5 @ 1.91
"""


def test_bet_is_never_BET_without_a_passed_rule(monkeypatch):
    g = parse_message(OPEN_TOTAL)
    rows = PB.predict(g, contracts_for(g))
    _check(rows)
    assert not any(r["bet"].startswith("BET") for r in rows)
    over = [r for r in rows if r["side"] == "OVER"][0]
    assert over["blend_line"] == "open"
    assert over["bet"].startswith("WATCH: NBA opening total")
    # if (and only if) the rule were recorded as passed, it would say BET
    p = dict(PB.params())
    p["passed_rules"] = ["NBA opening total, lag model p>=0.55"]
    monkeypatch.setattr(PB, "params", lambda: p)
    rows2 = PB.predict(g, contracts_for(g))
    assert [r for r in rows2 if r["side"] == "OVER"][0]["bet"].startswith("BET: ")


def test_no_rule_passed_in_committed_params():
    assert PB.params().get("passed_rules", []) == []


def test_ncaa_total_blend_and_winner_price():
    text = """Upcoming Basketball Game: Duke vs North Carolina, NCAA,
Estimated Game Time Start: 17 December 2026, 11:00 AM AEDT (can be delayed so continue the process as normal)
(Including OT)
Duke ML
North Carolina ML
Combined Total: Over/Under 150.5 Points
Price: Duke ML @ 1.50; North Carolina ML @ 2.70; Over 150.5 @ 1.91; Under 150.5 @ 1.91
"""
    g = parse_message(text)
    rows = PB.predict(g, contracts_for(g))
    _check(rows)
    w = [r for r in rows if r["family"] == "WINNER"]
    assert w[0]["p"] == pytest.approx(w[0]["market_p"], abs=1e-9)
    t = [r for r in rows if r["family"] == "TOTAL"][0]
    assert "residual model" in t["basis"]


def test_leakage_as_of(monkeypatch):
    """as_of before the player-state date: no availability correction, and later games / player state never matter"""
    import predict as P
    g = parse_message(_with_info(OWNER, INFO))
    c = contracts_for(g)
    as_of = "2026-11-20"
    base = PB.predict(g, c, as_of=as_of)
    assert all("not applied" in r["basis"] for r in base)
    real = P._read_recent()

    def scrambled():
        out = []
        for r in real:
            r = dict(r)
            if r["date"] >= as_of:
                r["hs"], r["as_"] = r["as_"], str(float(r["hs"]) + 40)
            out.append(r)
        return out

    P._state.cache_clear()
    monkeypatch.setattr(P, "_read_recent", scrambled)
    monkeypatch.setattr(PB, "players", lambda: {"state_date": "2026-12-15", "teams": {}})
    again = PB.predict(g, c, as_of=as_of)
    P._state.cache_clear()
    for a, b in zip(base, again):
        assert a["p"] == pytest.approx(b["p"], abs=1e-12)
        assert a["p_model"] == pytest.approx(b["p_model"], abs=1e-12)


def test_stale_player_state_is_not_used():
    text = OWNER.replace("17 December 2026", "10 January 2027")
    g = parse_message(_with_info(text, "Out: Spurs: Victor Wembanyama; Raptors: none\n"))
    rows = PB.predict(g, contracts_for(g))
    _check(rows)
    assert "may have played since" in rows[0]["basis"] and "out" not in rows[0]["info_used"]


def test_parsers():
    g = parse_message(OWNER)
    it = PB.priced_items(["Spurs -2.5 @ -110; Raptors +2.5 @ +100; O 217.5 @ 1.9; Raptors ML @ 2.4"], g)
    assert [(i["family"], i["side"], i["line"]) for i in it] == [("HANDICAP", "AWAY", -2.5), ("HANDICAP", "HOME", 2.5),
                                                                ("TOTAL", "OVER", 217.5), ("WINNER", "HOME", None)]
    assert it[0]["dec"] == pytest.approx(1 + 100 / 110) and it[1]["dec"] == pytest.approx(2.0)
    outs, _ = PB.parse_out(["Spurs: Victor Wembanyama, Dylan Harper (questionable); Raptors: none"], g)
    assert outs == {"AWAY": [("Victor Wembanyama", 0.0), ("Dylan Harper", 0.5)], "HOME": []}
