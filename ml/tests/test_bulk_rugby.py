"""Offline parser checks for ml.bulk.rugby_league and ml.bulk.rugby_union (tiny inline fixtures, no network)."""
import html
import json
import unittest

from ml.bulk import rugby_league as rl
from ml.bulk import rugby_union as ru

RLP_MATCH = """<main id="page_content"><h1>2024 Telstra NRL Premiership</h1><div id="content"><h2>
 Round 1 </h2><h3>Manly Warringah Sea Eagles 36 def. South Sydney Rabbitohs 24</h3>
<table class="program"><tr class="rule_bottom"><th>x</th></tr><tr><th><table><tr><td><span style="font-weight:600;">Manly Warringah<br><span class="big"><b>Sea Eagles</b></span></span></td><td><span style="float:right;font-size:xx-large;font-weight:700;line-height:0.85em!important;">36</span></td></tr></table></th><th>&ndash;</th><th><table><tr><td><span style="float:right;font-size:xx-large;font-weight:700;line-height:0.85em!important;padding-right:0;">24</span></td><td><span style="font-weight:600;">South Sydney<br><span class="big"><b>Rabbitohs</b></span></span></td></tr></table></th></tr>
<tbody id="match_info"><tr><th class="left">Status</th><td>Completed</td></tr><tr><th class="left">Date</th><td>Saturday, 2nd March, 2024</td></tr>
<tr><th class="left">Referee</th><td><a href="/officials/42116">Ashley Klein (Bathurst)</a></td></tr><tr><th class="left">Venue</th><td><a href="/venues/1290">Allegiant</a> (Las Vegas)</td></tr><tr><th class="left">Crowd</th><td>40,746</td></tr></tbody>
<tbody id="match_stats"><tr><th class="left">Halftime Score</th><td>12</td><th>&ndash;</th><td>10</td></tr><tr><th class="left">Penalties</th><td>5</td><th>&ndash;</th><td>1</td></tr></tbody>
<tbody id="match_scoresheet"><tr><td><a href="/players/1"><span class="fname">Luke</span> BROOKS</a></td><td></td><th><abbr title="Tries">T</abbr></th><td>2</td><td><a href="/players/2"><span class="fname">Richard</span> KENNAR</a></td></tr>
<tr><td><a href="/players/3"><span class="fname">Reuben</span> GARRICK</a></td><td>6/6</td><th><abbr title="Goals">G</abbr></th><td>2/5</td><td><a href="/players/4"><span class="fname">Latrell</span> MITCHELL</a></td></tr></tbody>
<tbody id="match_teams"><tr><td><a href="/players/5"><span class="fname">Tom</span> TRBOJEVIC</a></td><td>1</td><th><abbr title="Fullback">FB</abbr></th><td>1</td><td><a href="/players/4"><span class="fname">Latrell</span> MITCHELL</a> (c)</td></tr>
<tr><td><a href="/players/6"><span class="fname">Karl</span> LAWTON</a></td><td>14</td><th><abbr title="Bench">B</abbr></th><td>14</td><td><a href="/players/7"><span class="fname">Siliva</span> HAVILI</a></td></tr>
<tr><td><a href="/coaches/3210"><span class="fname">Anthony</span> SEIBOLD</a></td><td></td><th>HC</th><td></td><td><a href="/coaches/2346"><span class="fname">Jason</span> DEMETRIOU</a></td></tr></tbody></table>"""


def _box(params: dict, mid="A_v_B") -> str:
    mw = {"parts": [{"template": {"target": {"wt": "Rugbybox\n"}, "params": {k: {"wt": v} for k, v in params.items()}}}]}
    return f"<h3>Round 1</h3><div class=\"vevent\" id=\"{mid}\" data-mw='{html.escape(json.dumps(mw), quote=True)}'></div>"


class RugbyLeagueParse(unittest.TestCase):
    def test_rlp_match(self):
        g = rl.parse_rlp_match(RLP_MATCH, "62004")
        self.assertEqual((g["home_team"], g["away_team"], g["home_score"], g["away_score"]),
                         ("Manly Warringah Sea Eagles", "South Sydney Rabbitohs", 36, 24))
        self.assertEqual((g["date"], g["ht_home"], g["ht_away"], g["attendance"], g["venue_city"]), ("2024-03-02", 12, 10, 40746, "Las Vegas"))
        self.assertEqual(g["_sheet"]["away"]["2"]["tries"], 2)
        self.assertEqual((g["_sheet"]["home"]["3"]["goals"], g["_sheet"]["away"]["4"]["goals_attempts"]), (6, 5))
        roles = {(x["side"], x["jersey"]): (x["role"], x["captain"]) for x in g["_lists"]}
        self.assertEqual(roles[("home", 14)], ("interchange", ""))
        self.assertEqual(roles[("away", 1)], ("starter", "Y"))
        self.assertEqual([c["coach_name"] for c in g["_coaches"]], ["Anthony Seibold", "Jason Demetriou"])

    def test_cup_ties_relabelled(self):
        self.assertEqual(rl._label_from_title("Challenge Cup 2021", "Rugby League/Championship"), "Rugby League/Challenge Cup")
        self.assertIsNone(rl._label_from_title("AB Sundecks 1895 Cup 2024", "Rugby League/Championship"))
        self.assertEqual(rl._label_from_title("2024 Betfred Championship", "Rugby League/Championship"), "Rugby League/Championship")

    def test_no_price_columns(self):
        with self.assertRaises(ValueError):
            rl.write_csv(__import__("pathlib").Path("unused.csv"), [{"odds_home": 1}])


class RugbyUnionParse(unittest.TestCase):
    def test_rugbybox(self):
        page = _box({"date": "13 October 2023", "time": "19:45", "home": "[[Bristol Bears]]", "score": "25–14",
                     "away": "(1 BP) [[Leicester Tigers]]", "try1": "[[Gabriel Ibitoye|Ibitoye]] (2) 2' m, 23' c<br>[[Harry Thacker|Thacker]] 21' c",
                     "con1": "[[AJ MacGinty|MacGinty]] (2/3) 22', 24'", "pen1": "[[James Williams|Williams]] (2/3) 38', 43'",
                     "try2": "[[Dan Kelly|Kelly]] 51' c<br>[[Hanro Liebenberg|Liebenberg]] 72' c",
                     "con2": "[[Charlie Atkinson|C. Atkinson]] (2/2) 52', 73'", "stadium": "[[Ashton Gate]]", "attendance": "15,674",
                     "referee": "Ian Tempest"})
        boxes = ru.parse_boxes(page, "u")
        g, teams, players, events = ru.game_rows(boxes[0], "Rugby Union/Premiership", "2023–24")
        self.assertEqual((g["home_score"], g["away_score"], g["away_bonus_points"], g["attendance"]), (25, 14, 1, 15674))
        self.assertEqual([t["scoring_reconciles"] for t in teams], ["Y", "Y"])
        self.assertEqual(teams[0]["conversion_attempts"], 3)
        self.assertEqual(sorted(e["minute"] for e in events if e["event"] == "try" and e["side"] == "home"), [2, 21, 23])
        self.assertEqual(next(p for p in players if p["player_name"] == "Ibitoye")["tries"], 2)

    def test_fr_rounds(self):
        mw = {"parts": ["{| \n;; ", {"template": {"target": {"wt": "1re"}, "params": {"1": {"wt": "journée"}}}}, "\n",
                        {"template": {"target": {"wt": "Petit"}, "params": {"1": {"wt": "samedi 19 août''"}}}},
                        "\n|----\n|2||'''Bayonne'''||", {"template": {"target": {"wt": "bonus"}, "params": {"1": {"wt": "left"}, "2": {"wt": "o"}}}},
                        " '''26'''||", {"template": {"target": {"wt": "bonus"}, "params": {"1": {"wt": "right"}}}}, " 7||Toulouse||1\n|}"]}
        page = f"<span data-mw='{html.escape(json.dumps(mw), quote=True)}'></span>"
        g = ru.parse_fr_rounds(page, "u", "Rugby Union/Top 14", "2023–24")
        self.assertEqual(len(g), 1)
        self.assertEqual((g[0]["home_team"], g[0]["home_score"], g[0]["away_score"], g[0]["home_tries"], g[0]["home_bonus_points"],
                          g[0]["date"]), ("Bayonne", 26, 7, 2, 1, "2023-08-19"))


if __name__ == "__main__":
    unittest.main()


def test_rlp_padded_score_cells_count_as_played():
    from ml.bulk import rugby_league as R
    page = ('<tr><td><a class="rlplnk" href="/matches/1">m</a></td><td class="pad n">12</td><td class="pad n">6</td></tr>'
            '<tr><td><a class="rlplnk" href="/matches/2">m</a></td><td class="n">0</td><td class="n">4</td></tr>'
            '<tr><td><a class="rlplnk" href="/matches/3">m</a></td><td class="pad n"></td><td class="pad n"></td></tr>')
    assert [r["played"] for r in R.rlp_results(page)] == [True, True, False]
