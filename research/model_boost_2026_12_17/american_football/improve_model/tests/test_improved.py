"""pytest for the improved American football model (predict_improved.py), 18 December 2026."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(FOLDER, "../../../.."))
sys.path.insert(0, ROOT)
sys.path.insert(0, FOLDER)

import predict_improved as PI  # noqa: E402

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
COLLEGE_WHOLE = """Upcoming American Football Game: Alabama @ Vanderbilt, NCAAF,
Estimated Game Time Start: 15 November 2026, 4:45 AM AEDT (can be delayed so continue the process as normal)

Alabama -14
Vanderbilt +14
Combined Total: Over/Under 48.5 Points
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
        assert "improvement round" in r["basis"]
        by.setdefault((r["label"], r["family"]), []).append(r)
    for rs in by.values():
        assert len(rs) == 2
        push = rs[0].get("p_push", 0.0)
        assert abs(push - rs[1].get("p_push", 0.0)) < 1e-12
        assert abs(rs[0]["p"] + rs[1]["p"] + push - 1) < 1e-9, rs
        assert abs(rs[0]["market_p"] + rs[1]["market_p"] + push - 1) < 1e-9, rs


def test_owner_example():
    g, cs = parsed(OWNER)
    rows = PI.predict(g, cs)
    check(rows)
    best = PI.PB.predict(g, cs)
    # half-point lines and no WINNER contract: nothing changes
    for a, b in zip(rows, best):
        assert abs(a["p"] - b["p"]) < 1e-12 and a["bet"] == b["bet"]
    assert rows[0]["quality"] == "MINIMAL" and "price" in rows[0]["info_missing"]


def test_owner_all_info():
    g, cs = parsed(OWNER_ALL_INFO)
    rows = PI.predict(g, cs)
    check(rows)
    assert rows[0]["quality"] == "FULL" and rows[0]["info_missing"] == []
    assert "price" in rows[0]["info_used"]


def test_college_whole_line_push_from_anchored_distribution():
    g, cs = parsed(COLLEGE_WHOLE)
    rows = PI.predict(g, cs)
    best = PI.PB.predict(g, cs)
    check(rows)
    h = [r for r in rows if r["family"] == "HANDICAP"]
    hb = [r for r in best if r["family"] == "HANDICAP"]
    assert h[0]["p_push"] != hb[0]["p_push"]
    # the split of the decided outcome is best's
    for a, b in zip(h, hb):
        assert abs(a["p"] / (1 - a["p_push"]) - b["p"] / (1 - b["p_push"])) < 1e-12


def test_winner_uses_the_requests_spread():
    g, cs = parsed(NFL)
    cs = cs + [dict(label="L9", family="WINNER", side="HOME", line="", endpoint=cs[0].get("endpoint")),
               dict(label="L9", family="WINNER", side="AWAY", line="", endpoint=cs[0].get("endpoint"))]
    rows = PI.predict(g, cs)
    check(rows)
    w = {r["side"]: r for r in rows if r["family"] == "WINNER"}
    # Rams -3 at home: the anchored win probability is about 0.59-0.62
    q = w["HOME"]["p"] / (1 - w["HOME"].get("p_push", 0.0))
    assert 0.56 < q < 0.65, q
    assert "request's spread" in w["HOME"]["basis"]
    # NFL handicap pushes stay best's (the anchored push did not beat the NFL score model)
    best = PI.PB.predict(g, cs)
    for a, b in zip(rows, best):
        if a["family"] == "HANDICAP":
            assert abs(a["p"] - b["p"]) < 1e-12 and a.get("p_push") == b.get("p_push")


def test_winner_without_spread_is_best():
    g, cs = parsed(NFL_ML)
    rows = PI.predict(g, cs)
    best = PI.PB.predict(g, cs)
    check(rows)
    for a, b in zip(rows, best):
        assert abs(a["p"] - b["p"]) < 1e-12


def test_nfl_info_and_never_bet():
    g, cs = parsed(NFL_INFO)
    rows = PI.predict(g, cs)
    check(rows)
    assert all(not r["bet"].startswith("BET") for r in rows)
    assert PI.PB.PASSED_RULES == ()
    assert "qb" in rows[0]["info_used"] and rows[0]["quality"] == "FULL"


def test_leakage_as_of_uses_earlier_fits():
    g, cs = parsed(COLLEGE_WHOLE)
    a = PI.predict(g, cs, as_of="2019-10-01")
    b = PI.predict(g, cs, as_of="2023-10-01")
    assert PI._year_key("2019-10-01") == "2019" and PI._year_key(None) == "2027"
    p19 = PI._params()["anchored"]["NCAA"]["2019"]
    p23 = PI._params()["anchored"]["NCAA"]["2023"]
    assert p19["n_sp"] < p23["n_sp"]  # the 2019 fit saw only games before 1 January 2019
    assert a[0]["p_push"] != b[0]["p_push"]
    check(a)


COLLEGE_ML = """Upcoming American Football Game: Alabama @ Vanderbilt, NCAAF,
Estimated Game Time Start: 15 November 2026, 4:45 AM AEDT (can be delayed so continue the process as normal)

Alabama ML
Vanderbilt ML
Combined Total: Over/Under 48.5 Points
"""


def test_college_winner_qb_block():
    g, cs = parsed(COLLEGE_ML)
    rows = PI.predict(g, cs)
    check(rows)
    best = PI.PB.predict(g, cs)
    w = [r for r in rows if r["family"] == "WINNER"]
    wb = [r for r in best if r["family"] == "WINNER"]
    assert "college starting-QB block" in w[0]["basis"], w[0]["basis"]
    assert "qb" in w[0]["info_missing"]
    # a named unknown QB for the home side lowers the home side's chance (new-starter coefficient is negative)
    g2, cs2 = parsed(COLLEGE_ML + "QB: Vanderbilt = Nobody Unknownname\n")
    w2 = [r for r in PI.predict(g2, cs2) if r["family"] == "WINNER"]
    home = [r for r in w if r["side"] == "HOME"][0]["p"]
    home2 = [r for r in w2 if r["side"] == "HOME"][0]["p"]
    assert home2 < home and "qb" in w2[0]["info_used"]
    # as_of in the past: the QB table (15 Dec 2026) is not applied
    old = PI.predict(g, cs, as_of="2024-11-01")
    assert all("not applied to an earlier as_of" in r["basis"] for r in old if r["family"] == "WINNER")
    assert abs(sum(r["p"] for r in wb) + wb[0].get("p_push", 0.0) - 1) < 1e-9
