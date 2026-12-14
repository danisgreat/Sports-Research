"""Offline tests for the private DEL / Lahman parsers. Every fixture is made up: no real site rows (no network)."""
from bs4 import BeautifulSoup

from ml.bulk import private_hockey_baseball as P


def soup(html):
    return BeautifulSoup(html, "lxml")


SCOREBOARD = """<table class='alc-event-box-score__scoreboard-table'>
<tr><th>Scoreboard</th><th>1</th><th>2</th><th>3</th><th>OT</th><th>T</th></tr>
<tr><td>Alpha Owls</td><td>1</td><td>0</td><td>1</td><td>1</td><td>3</td></tr>
<tr><td>Beta Bears</td><td>0</td><td>2</td><td>0</td><td>0</td><td>2</td></tr></table>"""


def test_overview_result_stats_and_events():
    html = f"""<title>Made up</title>{SCOREBOARD}
    <div class='alc-event-box-score__section-info'>Spieltag 7</div>
    <ul><li class='alc-event-info__item'><span class='alc-event-info__title'>Zuschauer</span>
        <span class='alc-event-info__value'>1.234</span></li>
        <li class='alc-event-info__item'><span class='alc-event-info__title'>Schiedsrichter</span>
        <span class='alc-event-info__value'>A One   , B Two</span></li></ul>
    <div class='alc-event-box-score__statistics-item'><div class='progress-labels__title'>Schüsse auf Tor</div>
        <div class='progress-labels__value'>30</div><div class='progress-labels__value'>25</div></div>
    <table class='alc-table-stats__play-by-play'>
      <tr><td>61:00</td><td><img alt='Alpha Owls'></td><td><div class='alc-player-info__name'>Tor (PP1) von X (#1)</div></td>
          <td>3</td><td>2</td></tr>
      <tr><td>0:00</td><td></td><td><span class='alc-desc'>Drittelstart</span></td><td></td><td></td></tr></table>"""
    out = P.parse_overview(soup(html))
    g = out["game"]
    assert (g["home_team"], g["home_score"], g["away_score"], g["decided_in"], g["ot_home"]) == ("Alpha Owls", "3", "2", "OT", "1")
    assert (g["attendance"], g["referees"], g["round_label"]) == ("1234", "A One, B Two", "Spieltag 7")
    assert out["team_stats"]["away"]["shots_on_goal"] == "25"
    assert [e["event_type"] for e in out["events"]] == ["period_start", "goal"]
    assert out["events"][1]["strength"] == "PP1" and out["events"][1]["seq"] == 2


def test_boxscore_splits_sides_and_goalies():
    table = """<table class='alc-table-stats--compact-sm'><tr><th>Stürmer</th></tr>
      <tr><th>#</th><th></th><th></th><th>G</th><th>A</th><th>TOI</th></tr>
      <tr><td>9</td><td></td><td><a href='/statistik/spielerdetails/x/made_up-77/details'>Made Up (C) *</a></td>
          <td>2</td><td>0</td><td>10:00</td></tr>
      <tr><th>Torhüter</th></tr><tr><th>#</th><th></th><th></th><th>GT</th><th>Saves</th></tr>
      <tr><td>1</td><td></td><td>Net Minder</td><td>2</td><td>23</td></tr></table>"""
    html = f"""<div id='gamedetail-content'><h6 class='team-meta__name'>Alpha Owls</h6>{table}
               <h6 class='team-meta__name'>Beta Bears</h6>{table}</div>"""
    skaters, goalies = P.parse_boxscore(soup(html))
    assert [s["side"] for s in skaters] == ["home", "away"] and skaters[1]["team"] == "Beta Bears"
    first = skaters[0]
    assert (first["player"], first["player_id"], first["captain"], first["marked_star"], first["goals"]) == (
        "Made Up", "77", "C", "1", "2")
    assert goalies[0]["saves"] == "23" and goalies[0]["goals_against"] == "2"


def test_lineup_sides_and_units():
    item = "<div class='lineupitem'><img alt='P {n}'><a href='/x/p-{n}/details'>P (#{n})</a><span class='position'>Center</span></div>"
    rows = "".join(f"<div class='row'>{item.format(n=n)}</div>" for n in range(1, 7))
    html = f"""<div id='gamedetail-content'><h6 class='team-meta__name'>Alpha Owls</h6>
      <div class='tab-pane' id='tab-line-1'>{rows}</div><h6 class='team-meta__name'>Beta Bears</h6></div>"""
    out = P.parse_lineup(soup(html))
    assert [(r["side"], r["unit"]) for r in out] == [("home", "G"), ("home", "D"), ("home", "F"), ("away", "F"),
                                                     ("away", "D"), ("away", "G")]
    assert out[5]["team"] == "Beta Bears" and out[5]["number"] == "6" and out[5]["player_id"] == "6"


def test_stat_table_and_schedule():
    html = """<table class='table-standings'><tr><th>#</th><th>Team</th><th>#</th><th>Spieler</th></tr>
      <tr><td>1</td><td><img alt='Alpha Owls'></td><td>9</td><td>Up, Made</td></tr></table>"""
    assert P.parse_stat_table(soup(html)) == [{"rank": "1", "Team": "Alpha Owls", "number": "9", "Spieler": "Up, Made"}]
    grouped = """<table class='table-standings'><thead><tr><th></th><td> </td><th>Group</th></tr>
      <tr><th>Team</th><td> </td><th>PP%</th></tr></thead><tbody><tr><td>Alpha Owls</td><td></td><td>20</td></tr></tbody></table>"""
    assert P.parse_stat_table(soup(grouped)) == [{"Team": "Alpha Owls", "PP%": "20"}]
    sched = """<table><tr><td class='team-schedule__date'>Freitag, 02.01.2026</td><td class='team-schedule__time'>19:30</td>
      <td class='team-schedule__compet'>7</td><td class='team-schedule__versus'>Alpha Owls</td>
      <td class='team-schedule__versus'>Beta Bears</td>
      <td><a href='/statistik/spieldetails/02012026_alpha_gg_beta_999'>3 : 2</a></td></tr></table>"""
    g = P.parse_schedule(soup(sched))[0]
    assert (g["game_id"], g["date"], g["home_team"], g["away_team"]) == ("999", "2026-01-02", "Alpha Owls", "Beta Bears")
    assert P._month_start("März 2027").isoformat() == "2027-03-01"


def test_team_info_and_values():
    staff, venue = P.parse_team_info(soup("<table><tr><th>Trainer:</th><td>Some Coach</td></tr>"
                                          "<tr><th>Spielort:</th><td>Ice Barn</td></tr></table>"))
    assert staff == [{"role": "head coach", "role_as_written": "Trainer", "person": "Some Coach"}]
    assert venue == {"venue": "Ice Barn"}
    assert P.lahman_value(3.0) == 3 and P.lahman_value(None) == ""
