"""Offline checks of the Cricsheet JSON parser in ml.bulk.cricket (no network)."""
from ml.bulk import cricket as C


def _d(batter, bowler, ns, rb=0, extras=None, wicket=None, total=None):
    ex = extras or {}
    d = dict(batter=batter, bowler=bowler, non_striker=ns,
             runs=dict(batter=rb, extras=sum(ex.values()), total=rb + sum(ex.values()) if total is None else total))
    if ex:
        d["extras"] = ex
    if wicket:
        d["wickets"] = [wicket]
    return d


FIXTURE = {
    "meta": {"data_version": "1.1.0", "created": "2024-01-02", "revision": 1},
    "info": {"balls_per_over": 6, "dates": ["2024-01-01"], "gender": "male", "match_type": "T20", "season": "2023/24",
             "teams": ["A", "B"], "venue": "Ground", "city": "Town", "overs": 20, "toss": {"winner": "A", "decision": "bat"},
             "outcome": {"winner": "A", "by": {"runs": 5}}, "player_of_match": ["a1"],
             "officials": {"umpires": ["U1", "U2"], "match_referees": ["R"]},
             "players": {"A": ["a1", "a2", "a3"], "B": ["b1", "b2"]},
             "registry": {"people": {"a1": "id1", "a2": "id2", "a3": "id3", "b1": "id4", "b2": "id5"}},
             "event": {"name": "League", "match_number": 3}},
    "innings": [
        {"team": "A", "powerplays": [{"from": 0.1, "to": 5.6, "type": "mandatory"}], "overs": [
            {"over": 0, "deliveries": [
                _d("a1", "b1", "a2", 4), _d("a1", "b1", "a2", 0, {"wides": 1}), _d("a1", "b1", "a2", 1),
                _d("a2", "b1", "a1", 0, {"legbyes": 1}),
                _d("a1", "b1", "a2", 0, wicket={"player_out": "a1", "kind": "caught", "fielders": [{"name": "b2"}]}),
                _d("a3", "b1", "a2", 6), _d("a3", "b1", "a2", 0, {"noballs": 1})]},
            {"over": 1, "deliveries": [_d("a2", "b2", "a3", 0) for _ in range(6)]},
        ]},
        {"team": "B", "target": {"runs": 15, "overs": 20}, "overs": [
            {"over": 0, "deliveries": [_d("b1", "a1", "b2", 1), _d("b2", "a1", "b1", 0, {"byes": 2}),
                                       _d("b2", "a1", "b1", 0, wicket={"player_out": "b1", "kind": "run out",
                                                                        "fielders": [{"name": "a3"}]})]}]},
    ],
}


def _parse():
    return C.parse_match(FIXTURE, "999", "Cricket/Test League", False, dict(source="t", source_url="u", source_sha256="s"))


def test_innings_totals_and_extras():
    inn = _parse()["innings"][0]
    assert inn["runs"] == 4 + 1 + 1 + 1 + 6 + 1          # bat 11 + wide 1 + legbye 1 + noball 1
    assert (inn["wides"], inn["noballs"], inn["legbyes"], inn["extras"]) == (1, 1, 1, 3)
    assert inn["legal_balls"] == 11 and inn["overs"] == "1.5" and inn["wickets"] == 1
    assert inn["pp_runs"] == 14 and inn["p1_label"] == "overs 1-6" and inn["p1_runs"] == 14


def test_batting_bowling_fielding():
    r = _parse()
    bat = {b["player"]: b for b in r["bat"] if b["innings"] == 1}
    assert [b["player"] for b in r["bat"] if b["innings"] == 1] == ["a1", "a2", "a3"]
    assert (bat["a1"]["runs"], bat["a1"]["balls"], bat["a1"]["fours"], bat["a1"]["dismissal_kind"]) == (5, 3, 1, "caught")
    assert bat["a1"]["bowler"] == "b1" and bat["a1"]["fielders"] == "b2" and bat["a3"]["not_out"] == "Y"
    assert bat["a3"]["balls"] == 2 and bat["a3"]["sixes"] == 1
    bowl = {b["player"]: b for b in r["bowl"] if b["innings"] == 1}
    assert bowl["b1"]["runs_conceded"] == 4 + 1 + 1 + 6 + 1 and bowl["b1"]["wickets"] == 1 and bowl["b1"]["legal_balls"] == 5
    assert bowl["b2"]["maidens"] == 1 and bowl["b2"]["dots"] == 6
    fld = {(f["innings"], f["player"]): f for f in r["field"]}
    assert fld[(1, "b2")]["catches"] == 1 and fld[(2, "a3")]["run_out_involvements"] == 1
    bowl2 = {b["player"]: b for b in r["bowl"] if b["innings"] == 2}
    assert bowl2["a1"]["wickets"] == 0 and bowl2["a1"]["runs_conceded"] == 1   # run out is not the bowler's; byes not conceded


def test_partnerships_fow_overs_and_match():
    r = _parse()
    parts = [p for p in r["part"] if p["innings"] == 1]
    assert sum(p["runs"] for p in parts) == 14 and parts[0]["runs"] == 7 and parts[-1]["unbroken"] == "Y"
    fow = [f for f in r["fow"] if f["innings"] == 1]
    assert fow[0]["score"] == 7 and fow[0]["over_ball"] == "0.4"
    assert [o["runs"] for o in r["overs"] if o["innings"] == 1] == [14, 0]
    m = r["match"]
    assert m["winner"] == "A" and m["win_by_runs"] == 5 and m["umpires"] == "U1; U2" and m["player_of_match_ids"] == "id1"
    assert len(r["xi"]) == 5 and r["xi"][0]["player_id"] == "id1"


def test_wiki_parsers():
    page = (b'<table class="infobox"><tr><th>Coach</th><td>Jane Roe<sup>[1]</sup></td></tr></table>'
            b'<table class="wikitable"><tr><th>Group</th><th>Team</th><th>Head coach</th></tr>'
            b'<tr><td>A</td><td>Kings</td><td>John Doe</td></tr><tr><td>Queens</td><td>Ann Poe</td></tr></table>'
            b'<h2 id="Coaching_history">Coaching history</h2><p>2018\xe2\x80\x932022: Old Coach</p><p>2022\xe2\x80\x93present: Jane Roe</p><h2>x</h2>')
    assert C.infobox_coach(page) == "Jane Roe"
    assert C.season_coach_table(page) == [("Kings", "John Doe"), ("Queens", "Ann Poe")]
    assert C.coaching_history(page) == [(2018, 2022, "Old Coach"), (2022, 2026, "Jane Roe")]
