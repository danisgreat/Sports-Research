"""Offline parser tests for ml.bulk.private_afl. Every name, club, ground and number below is made up."""
from __future__ import annotations

import unittest

from ml.bulk import private_afl as a

SEASON = """
<table><tr><td><b>Round 1</td><td><b>Rnd Att: </b>10</td></tr></table>
<table><tr><td><a href="../teams/x_idx.html">Mudflats</a></td><td><tt>&nbsp;1.1 &nbsp;2.2 &nbsp;3.3 4.4</tt></td><td> 28</td>
<td>Thu 05-Mar-2026 7:30 PM (6:30 PM) <b>Att: </b>1,234 <b>Venue:</b> <a href="../venues/y.html">Made Up Oval</a></td></tr>
<tr><td><a href="../teams/z_idx.html">Hillside</a></td><td><tt>&nbsp;1.0 &nbsp;1.1 &nbsp;2.1 2.2</tt></td><td> 14</td>
<td><b>Mudflats</b> won by <b>14 pts </b>[<a href="../stats/games/2026/000120260305.html">Match stats</a>]</td></tr></table>
<table><tr><td align=center><b>Grand Final</td></tr></table>
<table><tr><td>Hillside</td><td><tt>1.0 2.0 3.0 4.0</tt></td><td>24</td><td>Sat 26-Sep-2026 2:30 PM <b>Venue:</b> Made Up Oval</td></tr>
<tr><td>Mudflats</td><td><tt>0.1 0.2 0.3 0.4</tt></td><td>4</td><td><b>Hillside</b> won</td></tr></table>
"""

MATCH = """
<table><tr><td rowspan=6></td><td colspan=5><b>Round: </b>1 <b>Venue: </b><a href="v.html">Made Up Oval</a> <b>Date: </b>Thu, 5-Mar-2026 7:30 PM <b>Attendance:</b> 1234</td></tr>
<tr><td><a href="t.html">Mudflats</a></td><td>1.1.<b>7</b></td><td>2.2.<b>14</b></td><td>3.3.<b>21</b></td><td>4.4.<b>28</b></td></tr>
<tr><td><a href="u.html">Hillside</a></td><td>1.0.<b>6</b></td><td>1.1.<b>7</b></td><td>2.1.<b>13</b></td><td>2.2.<b>14</b></td></tr>
<tr><td>Qrt margin</td><td>MU by <b>1</b></td></tr>
<tr><td>Field umpires</td><td colspan=4><a href="a.html">Ann Whistle</a> (3), <a href="b.html">Bo Flag<a/> (7)</a></td></tr></table>
<table class="sortable" border=2><thead><tr><th colspan=25>Mudflats Match Statistics [<a href="s.html">Season</a>]</th></tr>
<tr><th>#</th><th>Player</th><th>KI</th><th>GL</th><th>BH</th><th>%P</th></tr></thead><tbody>
<tr><td>7 &darr;</td><td><a href="../../players/A/Al_Sample.html">Sample, Al</a></td><td>5</td><td>4</td><td>&nbsp;</td><td>81</td></tr></tbody>
<tfoot><tr><td colspan=3>Rushed</td><td>4</td></tr><tr><td colspan=2><b>Totals</td><td><b>5</td><td><b>4</td><td><b>4</td><td>&nbsp;</td></tr></tfoot></table>
<table class="sortable"><thead><tr><th colspan=7>Mudflats Player Details</th></tr><tr><th>#</th></tr></thead><tbody>
<tr><td>7</td><td><a href="../../players/A/Al_Sample.html">Sample, Al</a></td><td>20y 1d</td><td>3 (1-0-2 33%)</td><td>6 (2.00)</td></tr></tbody>
<tfoot><tr><td colspan=2><b>Totals</td></tr><tr><td>C</td><td><a href="../../coaches/C_D.html">Drill, Cam</a><td>40y</td></tr></tfoot></table>
<a name="prog"></a><table><tr><th colspan=5>Scoring progression</th></tr><tr><td colspan=5><b>1st quarter (28m 1s)
<tr><td><b>Al Sample goal</b></td><td>1m 2s</td><td>1.0.<b>6</b> - 0.0.<b>0</td><td>&nbsp;</td><td>&nbsp;</td></tr>
<tr><td>&nbsp;</td><td>&nbsp;</td><td>1.0.<b>6</b> - 0.1.<b>1</td><td>3m 0s</td><td><i>Rushed behind</i></td></tr></table>
"""

WF_SEASON = """
<table><tr><a id='Scores'><th colspan=7>Round 1</th></a></tr><tr><td><a href='x?Team=Mudflats'>Mudflats</td><td>1.1</td><td>2.2</td><td>3.3</td><td>4.4</td><td><b>28</b></td>
<td>Fri 3-Apr-2026 1:10 PM<b> Att: </b>99<b> Venue: </b><a href='v?Venue=Y'>Made Up Oval</td></tr><tr><td><a href='x?Team=Hillside'>Hillside</td><td>1.0</td><td>1.1</td><td>2.1</td><td>2.2</td><td><b>14</b></td>
<td><b>Mudflats won</b> <a href= 'stats.php?GameID=5'>[Game Stats]</a></tr></table>
"""

WF_GAME = """
<div id="_page_1"><table class=w3-table-all-sortable-50 align=left><tr><th>#</th><th>Player</th><th>D</th><th>G</th></tr>
<tr><td>3</td><td><a href='stats.php?PlayerID=11'>SAMPLE, Al</a><sup> ABC</sup></td><td>15</td><td>2</td></tr><tfoot></tfoot></table>
<table class=w3-table-all-sortable-50 align=right><tr><th>#</th><th>Player</th><th>D</th><th>G</th></tr>
<tr><td>4</td><td><a href='stats.php?PlayerID=12'>OTHER, Bo</a><sup> </sup></td><td>7</td><td>0</td></tr></table></div>
<div id="_page_4"><table><tr><td align="right"><strong>48</strong></td><td align="center"><strong>Inside 50's</strong><br/></td>
<td align="left"><strong>46</strong></td></tr></table></div>
"""


WIKI_PAGE = """
<h2>Home-and-away season</h2><h3>Round 1</h3><table>
<tr><td>Saturday, 28 March (1:05 pm)</td><td>Mudflats 4.4 (28)</td><td>def.</td><td>Hillside 2.2 (14)</td><td>Made Up Oval (crowd: 1,001)</td><td>Report</td></tr></table>
<h2>Finals series</h2><h3>Grand Final</h3><table>
<tr><td>Saturday 19 March 2022 (6:30 pm)</td><td>Mudflats</td><td>def. by</td><td>Hillside</td><td>Made Up Oval</td></tr>
<tr><td></td><td>1.0 (6) 1.1 (7) 1.2 (8) 1.3 (9)</td><td>Q1 Q2 Q3 Final</td><td>1.1 (7) 2.1 (13) 3.1 (19) 4.1 (25)</td><td>Umpires: Ann, Bo</td></tr></table>
"""


class WikipediaTests(unittest.TestCase):
    def test_match_rows_and_quarter_row(self):
        games = a.parse_wiki_season(WIKI_PAGE, 2026)
        self.assertEqual([g["phase"] for g in games], ["home_and_away", "finals"])
        self.assertEqual((games[0]["date"], games[0]["crowd"], games[0]["venue"]), ("2026-03-28", 1001, "Made Up Oval"))
        self.assertEqual(games[0]["home_q"], [(4, 4, 28)])
        self.assertEqual((games[1]["date"], games[1]["away_q"][-1], games[1]["umpires"]), ("2022-03-19", (4, 1, 25), "Ann, Bo"))

    def test_titles_dates_and_links(self):
        meta = a.wiki_page_meta("2021–22_NTFL_season")
        self.assertEqual((meta["competition"], meta["season"], meta["split"]), ("Australian Football/NTFL", "2021-22", True))
        self.assertEqual(a.wiki_date("Saturday, 5 Feb", 2021, True), "2022-02-05")
        self.assertIsNone(a.wiki_page_meta("2021_AFL_Grand_Final"))
        page = '<a href="/wiki/2022_AFL_Women%27s_season_7">x</a><a href="/wiki/2021_AFL_Grand_Final">y</a>'
        self.assertEqual(a.wiki_links(page), {"2022_AFL_Women%27s_season_7"})


class AflTablesTests(unittest.TestCase):
    def test_season_page(self):
        games = a.parse_at_season(SEASON, a.at_season_url(2026))
        self.assertEqual([g["round"] for g in games], ["Round 1", "Grand Final"])
        first = games[0]
        self.assertEqual((first["home"], first["away"], first["date"]), ("Mudflats", "Hillside", "2026-03-05"))
        self.assertEqual(first["home_q"][-1], (4, 4, 28))
        self.assertEqual((first["crowd"], first["venue"]), (1234, "Made Up Oval"))
        self.assertEqual(first["match_url"], "https://afltables.com/afl/stats/games/2026/000120260305.html")
        self.assertEqual(games[1]["match_url"], "")

    def test_match_page(self):
        m = a.parse_at_match(MATCH)
        self.assertEqual(m["teams"], ["Mudflats", "Hillside"])
        self.assertEqual(m["quarters"][1][-1], (2, 2, 14))
        self.assertEqual(m["umpires"], ["Ann Whistle", "Bo Flag"])
        p = m["players"][0]
        self.assertEqual((p["player"], p["jumper"], p["subbed_off"], p["kicks"], p["behinds"]), ("Al Sample", "7", "Y", 5, ""))
        self.assertEqual((p["age"], p["career_games_incl_this"], p["career_goals_incl_this"]), ("20y 1d", 3, 6))
        self.assertEqual(m["rushed"], {"Mudflats": 4})
        self.assertEqual(m["team_totals"]["Mudflats"], {"kicks": 5, "goals": 4, "behinds": 4})
        self.assertEqual(m["coaches"], {"Mudflats": "Cam Drill"})
        self.assertEqual([(e["team"], e["kind"], e["player"]) for e in m["events"]],
                         [("Mudflats", "goal", "Al Sample"), ("Hillside", "rushed behind", "")])
        self.assertEqual(m["events"][1]["away_score"], "0.1.1")
        self.assertEqual(m["quarter_lengths"], ["28m 1s"])

    def test_match_page_without_attendance(self):
        m = a.parse_at_match(MATCH.replace(" <b>Attendance:</b> 1234", ""))
        self.assertEqual((m["crowd"], m["venue"], len(m["players"])), ("", "Made Up Oval", 1))

    def test_quarter_fields_with_extra_time(self):
        row = a.quarter_fields("home", [(1, 0, 6)] * 4 + [(2, 0, 12)])
        self.assertEqual((row["home_q4_points"], row["home_et_points"], row["home_points"]), (6, 12, 12))


class WaflTests(unittest.TestCase):
    def test_season_page_dedupes_the_phone_copy(self):
        games = a.parse_wf_season(WF_SEASON + WF_SEASON)
        self.assertEqual(len(games), 1)
        g = games[0]
        self.assertEqual((g["game_id"], g["round"], g["home"], g["away"], g["crowd"]), ("5", "Round 1", "Mudflats", "Hillside", 99))
        self.assertEqual(g["away_q"][-1], (2, 2, 14))

    def test_game_page(self):
        out = a.parse_wf_game(WF_GAME)
        self.assertEqual(out["players"][0][0]["player"], "Al Sample")
        self.assertEqual(out["players"][0][0]["afl_listed_club"], "ABC")
        self.assertEqual(out["players"][1][0]["disposals"], 7)
        self.assertEqual(out["team"]["inside_50s"], (48, 46))


if __name__ == "__main__":
    unittest.main()
