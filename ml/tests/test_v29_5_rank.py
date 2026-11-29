"""v29.5 / SEL-2026.11.29-v5: RANK-v5 for requests made from 30 November 2026, RANK-v4 unchanged before, and the
SENS-FLIP-v1 header."""
from ml import one_chat as O
from ml.tests.test_one_chat import card, R

V5 = dict(request_at="2026-11-30T05:00:00+00:00", research_start_at="2026-11-30T05:05:00+00:00",
          research_end_at="2026-11-30T06:30:00+00:00", not_started_observed_at="2026-11-30T06:25:00+00:00",
          scheduled_start="2026-11-30T08:00:00+00:00")
FACTS_V5 = [f"{s},{f},10,https://example.org/team/{s},2026-11-30T05:30:00+00:00" for s in ("HOME", "AWAY") for f in O.required_facts("Basketball")]
PICKS = [f"L1,HANDICAP,HOME,-3.5,0.53,,4.0,NONE,{R}", f"L1,HANDICAP,AWAY,3.5,0.47,,-4.0,NONE,{R}",
         f"L2,TOTAL,OVER,158.5,0.62,,160.2,NONE,{R}", f"L2,TOTAL,UNDER,158.5,0.38,,160.2,NONE,{R}",
         f"L3,TOTAL,OVER,150.5,0.58,,149.0,NONE,{R}", f"L3,TOTAL,UNDER,150.5,0.42,,149.0,NONE,{R}",
         f"L4,TOTAL,OVER,140.5,0.70,,160.2,NONE,{R}", f"L4,TOTAL,UNDER,140.5,0.30,,160.2,NONE,{R}"]


def ranked(text, key="CHAT1-G0001"):
    m = O.BLOCK.search(text)
    meta, picks, facts = O.parse(m["body"])
    problems, derived = O.check(meta, picks, facts, key)
    assert not problems, problems
    return {r["label"]: r for r in O.rows_for(key, "GAME-X", derived) if r["favoured"] == "Y"}, derived


def test_requests_before_the_cutoff_keep_the_highest_p_ranker_exactly():
    rows, derived = ranked(card(picks=PICKS))
    assert O.rank_version(derived) == "RANK-v4"
    assert {k: r["rank"] for k, r in rows.items()} == {"L4": "1", "L2": "2", "L3": "3", "L1": "4"}
    assert not any("RANK_EXCLUDED" in r["flags"] for r in rows.values())


def test_rank_v5_skips_no_direction_own_centre_and_flipping_lines():
    rows, derived = ranked(card(picks=PICKS, facts=FACTS_V5, sensitivity_flips="L4", **V5))
    assert O.rank_version(derived) == "RANK-v5"
    # L4 flips under the card's own scenario, L3 contradicts its own centre, L1 has no direction (0.53).
    assert rows["L2"]["rank"] == "1"
    for label, flag in (("L4", "SENSITIVITY_FLIPS"), ("L3", "CONTRADICTS_OWN_CENTRE"), ("L1", "NO_DIRECTION")):
        assert rows[label]["rank"] == "" and flag in rows[label]["flags"] and "RANK_EXCLUDED" in rows[label]["flags"]


def test_rank_v5_orders_by_the_conditional_probability():
    picks = [f"L1,HANDICAP,HOME,-3.0,0.56,,4.0,NONE,{R}", f"L1,HANDICAP,AWAY,3.0,0.30,,-4.0,NONE,{R}",
             f"L2,TOTAL,OVER,158.5,0.62,,160.2,NONE,{R}", f"L2,TOTAL,UNDER,158.5,0.38,,160.2,NONE,{R}"]
    rows, _ = ranked(card(picks=picks, facts=FACTS_V5, **V5))
    # L1 is 0.56 stated but 0.651 given a decision (push 0.14): it ranks above L2's 0.62.
    assert rows["L1"]["rank"] == "1" and rows["L2"]["rank"] == "2"


def test_the_sensitivity_flips_header_is_checked():
    for value, ok in (("NONE", True), ("L1;L2", True), ("", True), ("L9", False), ("L1 (minus ten)", False)):
        m = O.BLOCK.search(card(picks=PICKS, sensitivity_flips=value))
        meta, picks, facts = O.parse(m["body"])
        problems, _ = O.check(meta, picks, facts, "CHAT1-G0001")
        assert (not any("sensitivity_flips" in p for p in problems)) == ok, (value, problems)
