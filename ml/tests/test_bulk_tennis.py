"""Offline parser checks for ml.bulk.tennis (tiny inline fixtures, no network)."""
import html
import json

from ml.bulk import tennis as T


def _dm(name, params):
    data = {"parts": [{"template": {"target": {"wt": name}, "params": {k: {"wt": v} for k, v in params.items()}, "i": 0}}]}
    return "data-mw='" + html.escape(json.dumps(data), quote=True).replace("'", "&apos;") + "'"


def test_bracket_scores_tiebreaks_retirement_and_walkover():
    params = {
        "RD1": "Semifinals", "RD2": "Final",
        "RD1-seed1": "1", "RD1-team1": "'''{{flagicon|SRB}} [[Novak Djokovic]]'''",
        "RD1-score1-1": "'''7<sup>7</sup>'''", "RD1-score1-2": "4", "RD1-score1-3": "'''6'''",
        "RD1-seed2": "Q", "RD1-team2": "{{flagicon|USA}} [[Taylor Fritz|T Fritz]]",
        "RD1-score2-1": "6<sup>3</sup>", "RD1-score2-2": "'''6'''", "RD1-score2-3": "2",
        "RD1-seed3": "", "RD1-team3": "'''{{flagicon|ITA}} [[Jannik Sinner]]'''", "RD1-score3-1": "'''w/o'''",
        "RD1-seed4": "WC", "RD1-team4": "{{flagicon|}} [[Andrey Rublev]]", "RD1-score4-1": "",
        "RD2-team1": "'''{{flagicon|SRB}} [[Novak Djokovic]]'''", "RD2-score1-1": "'''6'''", "RD2-score1-2": "'''2'''",
        "RD2-team2": "{{flagicon|ITA}} [[Jannik Sinner]]", "RD2-score2-1": "4", "RD2-score2-2": "1<sup>r</sup>",
    }
    page = f'<h3 id="Finals">Finals</h3><table {_dm("4TeamBracket-Tennis3", params)}></table>'
    d = T.parse_draw(page)
    assert d["draw"] == 4 and len(d["matches"]) == 3
    ev = dict(competition="Tennis/ATP Tour", tour="ATP", season=2024, tournament="X", event_page="X", level="250",
              surface="Hard", indoor="outdoor", location="", tourney_start="2024-01-01", draw_page="X_–_Singles")
    rows = [T._match_row(m, ev, 3, 1, d["draw"], "u") for m in d["matches"]]
    sf1, sf2, final = rows
    assert sf1["winner_name"] == "Novak Djokovic" and sf1["loser_entry"] == "Q" and sf1["winner_seed"] == "1"
    assert sf1["score"] == "7-6(3) 4-6 6-2" and sf1["s1_tb"] == 3 and sf1["outcome"] == "COMPLETED"
    assert sf2["outcome"] == "W/O" and sf2["winner_name"] == "Jannik Sinner" and sf2["loser_entry"] == "WC"
    assert final["round"] == "F" and final["outcome"] == "RET" and final["score"] == "6-4 2-1 RET"


def test_player_infobox():
    params = {"name": "Jane Roe", "country": "{{flagu|Italy}}", "birth_date": "{{birth date and age|2001|8|16|df=yes}}",
              "height": "{{convert|1.91|m|abbr=on}}", "plays": "Left-handed (one-handed backhand)", "turned_pro": "2018",
              "highest_singles_ranking": "No. '''3''' (10 June 2024)",
              "coach": "[[Simone Vagnozzi]] (2022–)<br/>Ann Bee (2019–2021)"}
    page = ('<link rel="canonical" href="https://en.wikipedia.org/wiki/Jane_Roe"/>'
            f'<table {_dm("Infobox tennis biography", params)}></table>')
    p = T.parse_player(page)
    assert (p["country"], p["birth_date"], p["height_cm"], p["hand"], p["backhand"]) == ("Italy", "2001-08-16", 191, "L", "1H")
    assert p["career_high_rank"] == "3" and [c["coach"] for c in p["coaches"]] == ["Simone Vagnozzi", "Ann Bee"]
    assert p["coaches"][1]["period"] == "2019–2021"


def test_no_price_columns():
    for fields in (T.MATCH_FIELDS, T.PLAYER_FIELDS, T.STAT_FIELDS, T.RANK_FIELDS, T.EVENT_FIELDS, T.COACH_FIELDS):
        assert not [f for f in fields if T.PRICE_WORDS.search(f)]
