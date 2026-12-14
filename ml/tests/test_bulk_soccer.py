"""Offline tests for the soccer bulk parsers (ml.bulk.soccer); tiny inline fixtures, no network."""
import unittest

from ml.bulk import soccer as S

FULL = """= England | Premier League 2025/26

# Dates    Fri Aug 15 2025 - Sun May 24 2026 (282d)

▪ Regular Season - 1
Fri Aug 15 19:00 UTC+0 @ Anfield, Liverpool, Att: 60315
  Liverpool v Bournemouth  4-2 (1-0)
     (Hugo EKITIKE 37', Cody GAKPO 49', Federico Chiesa 88', MOHAMED SALAH 90+4';
      Antoine SEMENYO 64', 76')

Liverpool: ALISSON - Virgil VAN DIJK [c], Milos KERKEZ (60' Andy ROBERTSON),
      Jeremie FRIMPONG (60' Wataru ENDO) - Hugo EKITIKE (72' Joe Gomez)
    Yellow: Milos KERKEZ 43'

Bournemouth: Djordje PETROVIC - Adam SMITH [c] (90' James Hill)
    Yellow: David BROOKS 14'
    Yellow-Red: Adam SMITH 89'

Refs: Anthony Taylor, Gary Beswick, Craig Taylor

▪ Regular Season - 2
Fri Aug 22
  20:00   West Ham United  1-5 (1-3)  Chelsea FC
                  (LUCAS PAQUETA 6';
                   JOAO PEDRO 15', PEDRO NETO 23', Enzo FERNANDEZ 34', Moises CAICEDO 54', Trevoh CHALOBAH 58'(p))
Sat Jan 3
  16:30   Manchester United  0-1 (0-1)  Arsenal
                  (Riccardo Calafiori 13')
"""

CUP = """= UEFA Champions League 2023/24
# Date       Tue Sep 19 2023 - Sat Jun 1 2024 (256d)

▪ Round of 16
  Tue Mar 12
    21:00  Arsenal FC (ENG)        v FC Porto (POR)           4-2 pen. 1-0 a.e.t. (1-0, 1-0)
  Wed Mar 13
           Borussia Dortmund (GER) v PSV (NED)                2-0 (1-0)
"""

BOX = """<h2>Round of 16</h2><div class="footballbox" id="x"><div class="fleft"><time><div class="fdate">12 March 2024
<span class="bday dtstart">2024-03-12</span></div><div class="ftime">21:00 (20:00 UTC+0)</div></time></div><table class="fevent"><tbody>
<tr><th class="fhome"><a>Arsenal</a></th><th class="fscore">1–0 (a.e.t.)</th><th class="faway"><a>Porto</a></th></tr>
<tr class="fgoals"><td class="fhgoal"><ul><li><a>Trossard</a> <span>41'</span></li></ul></td><td>Report</td><td class="fagoal"></td></tr>
<tr><th colspan="3"><a>Penalties</a></th></tr><tr class="fgoals"><td class="fhgoal"><ul><li>A</li></ul></td><th>4–2</th>
<td class="fagoal"><ul><li>B</li></ul></td></tr></tbody></table><div class="fright"><div><span><a>Emirates Stadium</a>, <a>London</a></span></div>
<div>Attendance: 60,257</div><div>Referee: <a>Clément Turpin</a> (<a>France</a>)</div></div></div>"""


class SoccerParsers(unittest.TestCase):
    def test_score_keeps_regulation_extra_time_and_penalties_apart(self):
        s = S._score("4-2 pen. 1-0 a.e.t. (1-0, 1-0)")
        self.assertEqual((s["ft"], s["ht"], s["aet"], s["pen"]), ((1, 0), (1, 0), (1, 0), (4, 2)))
        s = S._score("4-5 pen. (2-2, 0-2)")
        self.assertEqual((s["ft"], s["ht"], s["aet"], s["pen"]), ((2, 2), (0, 2), None, (4, 5)))
        self.assertEqual(S._score("1-0 (0-0)")["ft"], (1, 0))

    def test_full_file_blocks(self):
        ms = S.parse_fbtxt(FULL, "2025-26")
        self.assertEqual(len(ms), 3)
        m = ms[0]
        self.assertEqual((m["date"], m["time"], m["tz"], m["venue"], m["attendance"]), ("2025-08-15", "19:00", "UTC+0", "Anfield, Liverpool", "60315"))
        self.assertEqual([g["side"] for g in m["goals"]].count("away"), 2)
        self.assertEqual(m["goals"][3]["stoppage"], 4)
        self.assertEqual(m["refs"][0], "Anthony Taylor")
        lu = {p["player"]: p for p in m["lineups"]["home"]}
        self.assertEqual((lu["Andy ROBERTSON"]["on"], lu["Andy ROBERTSON"]["replaced"]), (60, "Milos KERKEZ"))
        self.assertEqual(lu["Virgil VAN DIJK"]["captain"], "Y")
        kinds = {(c["side"], c["kind"]) for c in m["cards"]}
        self.assertIn(("away", "SECOND_YELLOW"), kinds)
        self.assertEqual(ms[1]["goals"][-1]["kind"], "PENALTY_GOAL")
        self.assertEqual(ms[2]["date"], "2026-01-03")                     # year from the header range
        self.assertEqual([g["side"] for g in ms[2]["goals"]], ["away"])    # no ';' and a 0 home score: away goals

    def test_cup_lines_and_countries(self):
        ms = S.parse_fbtxt(CUP, "2023-24")
        self.assertEqual((ms[0]["home"], ms[0]["home_country"], ms[0]["pen"]), ("Arsenal FC", "ENG", (4, 2)))
        self.assertEqual((ms[1]["date"], ms[1]["time"], ms[1]["ft"]), ("2024-03-13", "", (2, 0)))

    def test_footballbox(self):
        e = S.parse_footballboxes(BOX, "u", "s", "Knockout: ")[0]
        self.assertEqual((e["date"], e["time"], e["tz"]), ("2024-03-12", "20:00", "UTC+0"))
        self.assertEqual((e["ft"], e["aet"], e["pen"], e["ht"]), ((1, 0), (1, 0), (4, 2), (1, 0)))
        self.assertEqual((e["venue"], e["attendance"], e["referee"]), ("Emirates Stadium, London", "60257", "Clément Turpin"))
        self.assertEqual(e["round"], "Knockout: Round of 16")

    def test_no_price_words_in_headers(self):
        for fields in (S.MATCH_FIELDS, S.EVENT_FIELDS, S.TMS_FIELDS, S.PMS_FIELDS, S.LINEUP_FIELDS):
            self.assertFalse([f for f in fields if S.PRICE_WORDS.search(f)])


if __name__ == "__main__":
    unittest.main()


def test_grid_fills_only_missing_past_unique_pairs():
    from ml.bulk import soccer as S
    base = {k: "" for k in S.MATCH_FIELDS}
    comp, season = "Soccer/La Liga", "2026-27"
    def m(home, away, date, fh="", fa=""):
        return dict(base, competition=comp, season=season, stage="REGULAR_SEASON", home=home, away=away, date=date,
                    ft_home=fh, ft_away=fa, source="openfootball", status="PLAYED" if fh != "" else "SCHEDULED")
    matches = [m("Alpha FC", "Beta United", "2026-09-01", 2, 0), m("Beta United", "Alpha FC", "2026-11-01"),
               m("Gamma Town", "Alpha FC", "2027-03-01")]
    grid = [dict(competition=comp, season=season, home=h, away=a, ft_home=x, ft_away=y, source_url="u")
            for h, a, x, y in (("Alpha", "Beta", 2, 0), ("Beta", "Alpha", 1, 1), ("Gamma", "Alpha", 0, 3))]
    stats = S.fill_from_grid(matches, grid, "2026-12-07")
    assert (matches[1]["ft_home"], matches[1]["ft_away"]) == (1, 1) and stats["scores_filled"] == 1
    assert matches[2]["ft_home"] == ""                 # a future match is never filled
    wrong = [m("Alpha FC", "Beta United", "2026-09-01", 2, 0), m("Beta United", "Alpha FC", "2026-11-01")]
    bad = [dict(grid[0], ft_home=0), grid[1]]
    assert S.fill_from_grid(wrong, bad, "2026-12-07")["scores_filled"] == 0


def test_grid_with_a_second_block_fills_a_pairs_later_meeting_in_date_order():
    from ml.bulk import soccer as S
    base = {k: "" for k in S.MATCH_FIELDS}

    def m(date, home, away, fh="", fa=""):
        return dict(base, competition="Soccer/Scot", season="2026-27", stage="REGULAR_SEASON", home=home, away=away, date=date,
                    ft_home=fh, ft_away=fa, source="openfootball", status="PLAYED" if fh != "" else "SCHEDULED")
    matches = [m("2026-08-01", "Alpha", "Beta", 1, 0), m("2026-09-01", "Beta", "Alpha", 2, 2),
               m("2026-10-01", "Alpha", "Beta"), m("2026-11-01", "Beta", "Alpha")]
    grid = [dict(competition="Soccer/Scot", season="2026-27", home="Alpha", away="Beta", block=0, ft_home=1, ft_away=0, source_url="u"),
            dict(competition="Soccer/Scot", season="2026-27", home="Alpha", away="Beta", block=1, ft_home=3, ft_away=1, source_url="u"),
            dict(competition="Soccer/Scot", season="2026-27", home="Beta", away="Alpha", block=0, ft_home=2, ft_away=2, source_url="u")]
    stats = S.fill_from_grid(matches, grid, "2026-12-07")
    assert (matches[2]["ft_home"], matches[2]["ft_away"]) == (3, 1) and stats["scores_filled"] == 1
    assert matches[3]["ft_home"] == ""            # the grid has no second Beta v Alpha result yet
