"""Offline checks for the basketball bulk parsers (BULK-v2, v30.1). Tiny inline fixtures; no network."""
import json

from ml.bulk import basketball as B

WN_BLOCK = """
<div class="team-schedule__game-date  ">
  <span class="team-schedule__game-date--month">NOV</span><br>
  <span class="team-schedule__game-date--day">6</span><br>
</div>
<div class="team-schedule__location">
</div>
<div class="team-schedule__opp"><span class="team-schedule__opp-line"><a class="team-schedule__opp-line-link"
  href="/basketball/2024/schedule/Dartmouth" >Dartmouth</a></span><br></div>
<div class="team-schedule__info"><span class="team-schedule__info">Durham, NC</span><br>
  <span class="team-schedule__info">Cameron Indoor Stadium</span><br></div>
<div class="team-schedule__result   " ><span class=" team-schedule__result--win ">W</span>&nbsp;&nbsp; 92 - 54
</div></div>
<div id="740-schedule-bottom-wrapper" class="team-schedule__bottom-wrapper  " >
<table class="team-schedule-bottom__box-score">
<tr><th class="team-schedule-bottom__box-score"></th><th class="team-schedule-bottom__box-score">1</th>
<th class="team-schedule-bottom__box-score">2</th><th class="team-schedule-bottom__box-score--big">Total</th></tr>
<tr><td class="team-schedule-bottom__box-score">Dartmouth</td><td class="team-schedule-bottom__box-score">21</td>
<td class="team-schedule-bottom__box-score">33</td><td class="team-schedule-bottom__box-score--totals">54</td></tr>
<tr><td class="team-schedule-bottom__box-score">Duke</td><td class="team-schedule-bottom__box-score">42</td>
<td class="team-schedule-bottom__box-score">50</td><td class="team-schedule-bottom__box-score--totals">92</td></tr>
</table>
<table class="team-schedule-bottom__stat" id="-740-table-2">
<tr><th>x</th></tr>
<tr><td class="s">Dartmouth</td><td>19-56<br><b>33.9%</b></td><td>15-38<br><b>39.5%</b></td><td>4-18<br><b>22.2%</b></td>
<td><b>37.5%</b></td><td>12-17<br><b>70.6%</b></td><td>10</td><td>19</td><td>11</td><td>5</td><td>1</td><td>13</td><td>16</td><td>0</td></tr>
<tr><td class="s">Duke</td><td>38-59<br><b>64.4%</b></td><td>31-42<br><b>73.8%</b></td><td>7-17<br><b>41.2%</b></td>
<td><b>70.3%</b></td><td>9-12<br><b>75.0%</b></td><td>5</td><td>28</td><td>18</td><td>6</td><td>6</td><td>9</td><td>18</td><td>0</td></tr>
</table>
"""


def test_warrennolan_game_block():
    rows = B.parse_wn_page(WN_BLOCK, 2024, "Duke")
    assert len(rows) == 1
    r = rows[0]
    assert r["gid"] == "740" and r["date"] == "2023-11-06" and r["loc"] == ""
    assert (r["team"], r["opp"], r["my_pts"], r["opp_pts"]) == ("Duke", "Dartmouth", 92, 54)
    assert r["periods"]["Duke"] == ["42", "50", "92"]
    assert r["box"]["Duke"][0] == "38-59" and r["box"]["Duke"][4] == "9-12"


def test_basketballbox_overtime_and_bad_quarters():
    prm = {"date": "5 October 2023", "teamA": "'''[[KK Crvena zvezda|Crvena zvezda]]''' {{bkaicon|SRB}}", "scoreA": "'''94'''",
           "teamB": "[[ASVEL Basket|LDLC ASVEL]]", "scoreB": "90", "Q1": "20–20", "Q2": "20–20", "Q3": "20–20", "Q4": "20–20",
           "arena": "[[Belgrade Arena|Štark Arena]]", "attendance": "18,360", "referee": "A, B, C"}
    row = B.box_game("Basketball/EuroLeague", "2023-24", prm, "Round 1", "2023–24_EuroLeague_regular_season", "u")
    assert row["home_team"] == "Crvena zvezda" and row["home_team_id"] == "KK_Crvena_zvezda"
    assert (row["home_pts"], row["away_pts"], row["date"], row["attendance"]) == (94, 90, "2023-10-05", 18360)
    assert (row["ot_periods"], row["home_ot_pts"], row["away_ot_pts"], row["home_reg_pts"]) == (1, 14, 10, 80)
    prm.update(Q4="18–13")           # quarters that do not add up are kept, OT left unknown, and a note is written
    bad = B.box_game("Basketball/EuroLeague", "2023-24", prm, "Round 1", "x", "u")
    assert bad["ot_periods"] == "" and bad["note"]


def test_results_grid_and_phase():
    page = ("<h3>Results</h3><table class='wikitable'><tr><th>Home \\ Away</th>"
            "<th><a href='https://en.wikipedia.org/wiki/Team_B'>B</a></th></tr>"
            "<tr><th><a href='https://en.wikipedia.org/wiki/Team_A'>Team A</a></th><td>94–75</td></tr></table>")
    t = B.wiki_tables(page)[0]
    rows = B.grid_games("Basketball/LBA Serie A", "2023-24", t, "u")
    assert [(r["home_team_id"], r["away_team_id"], r["home_pts"], r["away_pts"]) for r in rows] == [("Team_A", "Team_B", 94, 75)]
    assert B._phase_of("Quarterfinals") == "playoffs" and B._phase_of("Round 3") == "regular"


def test_pbpstats_box_and_no_price_columns():
    b = B._pbp_box({"FG2M": 9, "FG2A": 12, "FG3M": 4, "FG3A": 11, "FtPoints": 4, "FTA": 5, "OffRebounds": 3, "DefRebounds": 13,
                    "Points": 34, "Minutes": "12:30"})
    assert (b["fgm"], b["fga"], b["ftm"], b["reb"], b["minutes"]) == (13, 23, 4, 16, "12.50")
    for fields in (B.GAME_FIELDS, B.TEAM_FIELDS, B.PLAYER_FIELDS, B.PLAYERS_FIELDS, B.COACH_FIELDS):
        assert not [f for f in fields if B.PRICE_WORDS.search(f) and f != "lead_changes"]
    assert json.dumps(B.SOURCE_ATTEMPTS)        # the attempts table is plain data


def test_ncaa_phase_labels():
    assert B._ncaa_phase("NCAA - Sweet 16") == "ncaa-tournament"
    assert B._ncaa_phase("ACC Tournament - Quarterfinals") == "conference-tournament"
    assert B._ncaa_phase("NIT - First Round") == "postseason-other"
    assert B._ncaa_phase("State Farm Champions Classic") == "regular" and B._ncaa_phase("") == "regular"


def test_team_schedule_rest_days():
    games = [dict(competition="Basketball/NBA", season="2023-24", phase="regular", game_id=str(i), date=d, home_team="A",
                  away_team="B" + str(i), home_team_id="A", away_team_id="B" + str(i), neutral="")
             for i, d in enumerate(("2023-10-24", "2023-10-25", "2023-10-28"))]
    rows = [r for r in B.team_schedule(games) if r["team_id"] == "A"]
    assert [(r["rest_days"], r["back_to_back"], r["game_number"]) for r in rows] == [("", "", 1), (0, 1, 2), (2, 0, 3)]


def test_combined_standings_and_results_grid():
    from ml.bulk import basketball as B

    def cell(x):
        return {"text": x, "links": [], "th": False}
    head = [cell(x) for x in ("Pos", "Team", "Pld", "W", "L", "PF", "PA", "PD", "Qualification", "", "AAA", "BBB", "CCC", "DDD", "EEE")]
    rows = []
    for i, name in enumerate(("Alpha", "Beta", "Gamma", "Delta", "Epsilon")):
        scores = ["\u2014" if i == j else (f"{80 + i}\u2013{70 + j}" if (i + j) % 2 == 0 else "") for j in range(5)]
        rows.append([cell(x) for x in (str(i + 1), name, "4", "2", "2", "300", "290", "+10", "Advance", "")] + [cell(x) for x in scores])
    games = B.grid_games("Basketball/EuroCup", "2026-27", {"heading": "Group A", "grid": [head] + rows}, "u")
    assert len(games) == 8 and games[0]["home_team"] == "Alpha" and games[0]["away_team"] == "Gamma" and games[0]["home_pts"] == 80
    assert all(g["home_team"] != g["away_team"] for g in games)
