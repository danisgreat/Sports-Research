"""Offline parser tests for ml.bulk.private_missing_comps. Every name and number below is made up."""
import json
import unittest

from ml.bulk import private_missing_comps as M


class SoccerTests(unittest.TestCase):
    def test_openfootball_match(self):
        m = {"round": "Final", "date": "2099-07-01", "time": "15:00", "team1": "Aland", "team2": "Beland",
             "score": {"ft": [0, 0], "et": [1, 0], "ht": [0, 0]}, "goals1": [{"name": "A One", "minute": "106"}],
             "referees": [{"name": "R Ref"}], "bookings": [[], [{"type": "Y", "name": "B Two", "minute": "9"}]],
             "lineup": [{"starter": [{"name": "A One", "captain": True}], "bench": [{"name": "A Sub"}],
                         "subs": [{"on": "A Sub", "off": "A One", "minute": "110"}]}, {"starter": [{"name": "B Two"}]}]}
        match, lineups, events = M.openfootball_match(m, "Soccer/Test", "2099", "u")
        self.assertEqual((match["ft90_home"], match["aet_home"], match["pens_home"]), (0, 1, ""))
        self.assertEqual(len(lineups), 3)
        self.assertEqual(sorted(e["type"] for e in events), ["card_Y", "goal", "substitution"])

    def test_statsbomb_totals_exclude_shootout(self):
        def event(kind, team, player, period=1, **extra):
            return dict(id=extra.pop("id", kind + team + str(period)), type={"name": kind}, team={"name": team},
                        player={"name": player}, period=period, minute=10, second=0, location=[100, 40], **extra)

        shot = {"outcome": {"name": "Goal"}, "type": {"name": "Open Play"}, "statsbomb_xg": 0.25}
        events = [event("Shot", "A", "a1", shot=shot, id="s1"),
                  event("Pass", "A", "a2", **{"pass": {"assisted_shot_id": "s1", "goal_assist": True,
                                                       "end_location": [110, 40]}}),
                  event("Shot", "B", "b1", period=5, shot=shot, id="s2")]
        teams, players, periods, minutes, _ = M.statsbomb_stats(events)
        self.assertEqual((teams["A"]["goals"], teams["A"]["xa"], players[("A", "a2")]["assists"]), (1, 0.25, 1))
        self.assertNotIn("B", teams)
        self.assertEqual((periods[("A", 1)], minutes), (1, 90.0))

    def test_statsbomb_minutes(self):
        lineups = [{"team_name": "A", "lineup": [{"player_name": "a1", "jersey_number": 9, "positions": [
            {"position": "ST", "from": "00:00", "to": "60:00", "start_reason": "Starting XI"}]}]}]
        row = M.statsbomb_lineups(lineups, 95.0)[0]
        self.assertEqual((row["minutes"], row["starter"]), (60.0, "Y"))


GREEK_LIST = """<div class="esake-program-game"><h5>01η Αγωνιστική</h5>
<div class="esake-program-game-info">Σαβ 4 Οκτ - 16:00</div><div class="esake-program-game-info">HALL</div>
<a href="/el/action/EsakegameView?idgame=ABC123&mode=3">s</a>
<div class="esake-program-game-final-score"><div><span>RED<br/>CLUB</span></div><div><span>85 - 87</span></div>
<div><span>BLUE</span></div></div>
<table class="esake-program-game-half-scores"><tr><td>20</td><td>Q1</td><td>22</td></tr></table></div>"""


class BasketballTests(unittest.TestCase):
    def test_greek_date_uses_season_year(self):
        self.assertEqual(M.greek_date("Σαβ 4 Οκτ - 16:00", "2025-26"), "2025-10-04")
        self.assertEqual(M.greek_date("Κυρ 3 Μαΐ - 16:00", "2025-26"), "2026-05-03")
        self.assertEqual(M.greek_date("Τρί 2 Ιουν - 16:00", "2025-26"), "2026-06-02")

    def test_greek_list_and_box(self):
        game = M.esake_games(GREEK_LIST.encode(), "2025-26", "regular", "u")[0]
        self.assertEqual((game["game_id"], game["home"], game["home_score"], game["away_q1"]),
                         ("esake:ABC123", "RED CLUB", "85", "22"))
        cells = ["#7 TEST PLAYER", "11", "1 - 4", "2 - 3", "3 - 3"] + ["1"] * 10 + ["00:18:43", "8"]
        row = "".join(f"<td>{c}</td>" for c in cells)
        total = "".join(f"<td>{c}</td>" for c in ["ΣΥΝΟΛΟ"] + cells[1:])
        table = f'<table class="table table-esake"><tr>{row}</tr><tr>{total}</tr></table>'
        teams, players = M.esake_box((table * 2).encode(), game, "u")
        self.assertEqual((len(teams), len(players)), (2, 2))
        self.assertEqual((players[0]["shirt"], players[0]["fg3m"], players[0]["fg3a"]), ("7", "2", "3"))


class BaseballTests(unittest.TestCase):
    def test_line_score(self):
        box = ("<table class='team-schedule-bottom__box-score'><tr><th></th><th>1</th><th>2</th><th>R</th><th>H</th>"
               "<th>E</th></tr><tr><td>Visitors</td><td>1</td><td>2</td><td>3</td><td>5</td><td>0</td></tr>"
               "<tr><td>Hosts</td><td>0</td><td>1</td><td>1</td><td>4</td><td>2</td></tr></table>")
        page = f"<ul><li class='id-5 team-schedule'><div class='game-date'>FEB<br>13<br>FRI</div>{box}</li></ul>"
        game = M.wn_schedule(page.encode(), "2099", "Hosts", "u")[0]
        self.assertEqual((game["date"], game["away_runs"], game["home_errors"], game["home_innings"]),
                         ("2099-02-13", "3", "2", "0 1"))


class AmericanFootballTests(unittest.TestCase):
    def test_xleague(self):
        listing = ('<section><h2>Round 1</h2><div><a aria-label="HOME 対 AWAY の試合詳細" href="/score/01ABC"></a>'
                   "11.15 ( 日 ) 12:00 HOME 10 - 7 AWAY FIELD</div></section>")
        game = M.xl_list(listing.encode(), "https://xleague.jp/score")[0]
        self.assertEqual((game["home"], game["home_score"], game["away_score"], game["kickoff"]),
                         ("HOME", "10", "7", "12:00"))
        heads = ["Q", "経過時間", "チーム", "種別", "得点者", "ヤード", "PAT", "ドライブ", "ホーム", "ビジター"]
        rows = [["1Q", "1:00", "HOME", "td", "x", "5", "ok", "#1", "7", "0"],
                ["2Q", "1:00", "AWAY", "td", "y", "5", "ok", "#2", "7", "7"],
                ["4Q", "1:00", "HOME", "fg", "z", "5", "", "#3", "10", "7"]]
        table = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in [heads] + rows)
        page = f"<main>2099/11/15(日) キックオフ 12:00 FIELD <table>{table}</table></main>"
        info, scoring, _ = M.xl_game(page.encode(), game)
        self.assertEqual((info["date"], info["home_q1"], info["away_q2"], info["home_q4"], len(scoring)),
                         ("2099-11-15", 7, 7, 3, 3))

    def test_gfl_feed_and_page(self):
        feed = [{"_id": "x1", "season": "2025", "league": "GFL", "leagueGame": True, "gamestatus": "stop",
                 "date": "2025-05-09", "hometeam": "H", "guestteam": "G", "hometeampoints": 7, "guestteampoints": 3,
                 "hometeampointsqtr1": 7},
                {"_id": "x2", "season": "2025", "league": "GFL", "leagueGame": False, "gamestatus": "stop"}]
        games = M.gfl_rows(feed)
        self.assertEqual((len(games), games[0]["home_qtr1"], games[0]["away_qtr1"]), (1, 7, 0))
        page = ("<table id='listGameInfos'><tr><td>Attendance</td><td>10</td></tr></table>"
                "<table id='statsTeams'><tr><td>H</td><td>Statistic</td><td>G</td></tr>"
                "<tr><td>1</td><td>Touchdowns</td><td>0</td></tr></table>"
                "<table id='listHomePlayers'><tr><td>Number</td><td></td><td>Name</td></tr>"
                "<tr><td>9</td><td></td><td>P One</td></tr></table>"
                "<table id='listHomeOffenseStarters'><tr><td>Number</td><td></td><td>Position</td><td>Name</td></tr>"
                "<tr><td>9</td><td></td><td>QB</td><td>P One</td></tr></table>")
        teams, lineups = M.gfl_game(page.encode(), games[0])
        self.assertEqual((games[0]["attendance"], teams[1]["touchdowns"], lineups[0]["position"]), ("10", "0", "QB"))

    def test_lfa_table(self):
        heads = ["FECHA", "VISITA", "HORA | RESULTADOS", "LOCAL", "ESTADIO"]
        cells = ["2025-04-09 20:00:00 abril 9", "UNO", "19 - 21", "DOS", "Campo"]
        page = ("<table class='sp-event-list'><tr>" + "".join(f"<th>{h}</th>" for h in heads) + "</tr><tr>"
                + "".join(f"<td>{c}</td>" for c in cells) + "</tr></table>")
        game = M.lfa_games(page.encode(), "2025", "u")[0]
        self.assertEqual((game["away"], game["away_score"], game["home"], game["home_score"]), ("UNO", "19", "DOS", "21"))


class WikipediaTests(unittest.TestCase):
    def test_plain_and_hockey_box(self):
        self.assertEqual(M.wiki_plain("{{ih-rt|CAN}}"), "CAN")
        self.assertEqual(M.wiki_plain("[[Some Arena|Arena]], {{nowrap|[[City]]}}"), "Arena, City")
        row = M.hockey_box({"date": "1 February 2099", "team1": "{{ih-rt|AAA}}", "team2": "{{ih|BBB}}",
                            "score": "3–2", "periods": "(1–0, 0–2, 1–0, 1–0)"})
        self.assertEqual((row["home"], row["away_p2"], row["home_ot"]), ("AAA", "2", "1"))

    def test_box_templates_and_tables(self):
        mw = json.dumps({"parts": [{"template": {"target": {"wt": "icehockeybox "},
                                                 "params": {"score": {"wt": "1–0"}}}}]})
        page = (f"<h2>Group A</h2><div data-mw='{mw}'></div><h2>Table</h2><table class='wikitable'>"
                "<tr><th>Team</th><th>W</th><th>Odds</th></tr><tr><td>X</td><td>2</td><td>5</td></tr></table>")
        name, prm, section = M.box_templates(page.encode())[0]
        self.assertEqual((name, prm["score"], section), ("icehockeybox", "1–0", "Group A"))
        cells = M.table_cells(page.encode(), "c", "s", "t", "u")
        self.assertEqual([(c["column"], c["value"]) for c in cells], [("Team", "X"), ("W", "2")])

    def test_sub_articles(self):
        page = '<a href="/wiki/2099_Cup_Group_A">a</a><a href="/wiki/2099_Cup_squads">b</a><a href="/wiki/Other">c</a>'
        self.assertEqual(M.sub_articles(page.encode(), "2099 Cup"), ["2099 Cup Group A"])

    def test_rendered_boxes(self):
        block = ("<h3>Group Z</h3><div><table><tr><td>5 May 2099 16:45</td></tr></table><table><tr><td>Aland</td>"
                 "<td>8 \u2013 7</td><td>Beland</td></tr><tr><td>Scoring by quarter: 2\u20131, 2\u20132, 2\u20132, 2\u20132"
                 "</td></tr></table><table><tr><td>Hall, Town Attendance: 1,000 Referees: R One</td></tr></table></div>")
        row = M.rendered_basketball(block.encode(), "c", "s", "t", "u")[0]
        self.assertEqual((row["date"], row["home_pts"], row["away_p1"], row["attendance"], row["venue"]),
                         ("2099-05-05", "8", "1", "1,000", "Hall, Town"))

    def test_quarter_box(self):
        prm = {"team1": "AAA", "team2": "BBB", **{f"R{i}": "7" for i in range(1, 5)}, **{f"H{i}": "3" for i in range(1, 5)}}
        row = M.quarter_box(prm)
        self.assertEqual((row["away"], row["away_score"], row["home_score"]), ("AAA", 28, 12))


if __name__ == "__main__":
    unittest.main()
