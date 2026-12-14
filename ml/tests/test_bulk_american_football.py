"""Offline parser tests for ml.bulk.american_football (no network)."""
from ml.bulk import american_football as af


def test_clean_and_templates():
    wt = "{{dow tooltip|August 17, 2024}}"
    assert af.parse_date(wt, 2024, True) == "2024-08-17"
    assert af.parse_date("January 2", 2024, True) == "2025-01-02"
    assert af.clean("[[Arrowhead Stadium]], [[Kansas City, Missouri]]") == "Arrowhead Stadium, Kansas City, Missouri"
    assert af.clean("Sunny • '''Temperature:''' {{cvt|85|F}} • '''Wind:''' W at {{convert|5|mph}}") == "Sunny • Temperature: 85 F • Wind: W at 5 mph"
    assert af.weather_fields("Sunny • Temperature: 85 F • Wind: W at 5 mph") == ("85", "5")
    name, p = af.parse_template_body("CFB schedule entry\n| date = September 14\n| w/l = w\n| away = y\n"
                                     "| opponent = [[2024 Kentucky Wildcats football team|Kentucky]]\n| score = 13–12\n| attend = 61,663\n")
    e = af.cfb_entry(p, 2024)
    assert (e["date"], e["site"], e["own_score"], e["opp_score"], e["opp_key"], e["attendance"]) == (
        "2024-09-14", "away", "13", "12", "Kentucky Wildcats", "61663")


def test_scoring_and_leaders():
    plays = af.scoring_plays("'''First quarter'''\n*KC – [[Harrison Butker]] 33-yard field goal, 11:58. ''Chiefs 3–0. "
                             "'''Drive: 8 plays, 61 yards, 2:44.'''''")
    assert plays[0]["team"] == "KC" and plays[0]["play_type"] == "field goal"
    assert (plays[0]["drive_plays"], plays[0]["drive_yards"], plays[0]["drive_time"]) == ("8", "61", "2:44")
    lead = af.box_leaders({"leaders": "'''Top passers'''\n*BAL – [[Lamar Jackson]] – 26/41, 273 yards, TD"})
    assert lead[0]["category"] == "passing" and (lead[0]["comp"], lead[0]["att"], lead[0]["yards"], lead[0]["td"]) == ("26", "41", "273", "1")


def test_team_stats_table():
    rows = af.team_stat_rows([["Statistics", "CLEM", "UGA"], ["First downs", "13", "19"],
                              ["Passing: Comp–Att–Int", "18–29–1", "23–33–0"], ["Time of possession", "27:18", "32:42"]])
    got = {(s, ci): v for s, v, _, ci in rows}
    assert got[("first_downs", 0)] == "13" and got[("pass_att", 1)] == "33" and got[("pass_int", 0)] == "1"
    assert got[("time_of_possession", 1)] == "32:42"


def test_no_price_columns_in_schemas():
    import re
    pat = re.compile(r"odds|line|spread|price|moneyline|implied", re.I)
    for fields in (af.GAME_FIELDS, af.TGS_FIELDS, af.PGS_FIELDS, af.LEADER_FIELDS, af.NFLDATA_GAME_COLS):
        assert not [f for f in fields if pat.search(f)]
