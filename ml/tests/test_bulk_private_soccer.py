"""Offline parser tests for ml.bulk.private_soccer. Every name and number below is made up."""
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from ml.bulk import private_soccer as p

PAGE = """
<h1>Aville Rovers v Beeton Town, 3 September 2026</h1>
<div class="match"><div class="basicData"><table>
<tr><td><b>Score</b></td><td>1-0 to Aville Rovers</td></tr>
<tr><td><b>Referee</b></td><td>A Whistle</td></tr>
<tr><td><b>Competition</b></td><td>Made Up League </td></tr>
<tr><td><b>Venue</b></td><td>The Field</td></tr>
<tr><td><b>Attendance</b></td><td>1,234</td></tr>
</table></div>
<div class="comments match">Kick-off: 7.45pm
.
Some editorial text.</div>
<div class="teams-new hide-mobile">
 <div class="headers">
  <div class="home"><h2 class="teamname"><span class="score">1</span><a href="/teams/aville">Aville Rovers</a></h2><p>Manager: <b>Pat One</b></p></div>
  <div class="away"><h2 class="teamname"><span class="score">0</span>Beeton Town</h2><p>Manager: <b>Sam Two</b></p></div>
 </div>
 <div class="goals"><div class="home"><h4>Goals:</h4><table><tbody><tr><td>Ann Striker</td><td class="goal-qualifiers"></td>
   <td class="time">12</td><td class="type"><img title="Goal" /></td></tr></tbody></table></div>
  <div class="away"><h4>Goals:</h4><table><tbody></tbody></table></div></div>
 <div class="lineup">
  <div class="home"><h4>Starting lineup:</h4>
   <div class="player flagged"><span class="position">Goalkeeper</span><a href="/players/gil-keeper-11/">Gil Keeper</a></div>
   <div class="player flagged"><span class="position">Forward</span><a href="/players/ann-striker-12/">Ann Striker</a></div></div>
  <div class="away"><h4>Starting lineup:</h4>
   <div class="player flagged"><a href="/players/cy-glove-21/">Cy Glove</a><span class="position">Goalkeeper</span></div>
   <div class="player flagged"><a href="/players/di-back-22/">Di Back</a><span class="position">Defender</span></div></div>
 </div>
 <div class="substitutions"><div class="home"><table><tbody><tr><td><span class="substitute">
Ed Fresh
</span> for <span class="substituted">
Ann Striker
</span></td><td class="time">70</td></tr></tbody></table></div><div class="away"><table></table></div></div>
 <div class="cards"><div class="home"><table></table></div><div class="away"><table><tbody><tr><td>Di Back</td>
   <td class="time">40</td><td class="type"><span class="card yellow" title="Y card">Y</span></td></tr></tbody></table></div></div>
 <div class="lineup"><div class="home"><h4>On the bench:</h4>
   <div class="player flagged"><span class="position">Forward</span><a href="/players/ed-fresh-13/">Ed Fresh</a></div></div>
  <div class="away"><h4>On the bench:</h4></div></div>
</div>
<div class="row show-mobile"><div class="home lineup"><h4>Starting lineup:</h4>
 <div class="player flagged"><span class="position">Goalkeeper</span><a href="/players/gil-keeper-11/">Gil Keeper</a></div></div></div>
</div>
"""


class ElevenParser(unittest.TestCase):
    def setUp(self):
        self.out = p.parse_match(PAGE)

    def test_header(self):
        m = self.out["match"]
        self.assertEqual((m["date"], m["home"], m["away"]), ("2026-09-03", "Aville Rovers", "Beeton Town"))
        self.assertEqual((m["home_score"], m["away_score"], m["attendance"]), ("1", "0", "1234"))
        self.assertEqual((m["kickoff"], m["away_manager"], m["referee"]), ("7.45pm", "Sam Two", "A Whistle"))

    def test_both_column_orders_and_no_mobile_double_count(self):
        counts = Counter((r["side"], r["role"]) for r in self.out["lineups"])
        self.assertEqual(counts, {("home", "starter"): 2, ("away", "starter"): 2, ("home", "bench"): 1})
        away = [(r["player"], r["position"], r["player_id"]) for r in self.out["lineups"] if r["side"] == "away"]
        self.assertEqual(away, [("Cy Glove", "Goalkeeper", "21"), ("Di Back", "Defender", "22")])

    def test_events(self):
        self.assertEqual((self.out["subs"][0]["player_on"], self.out["subs"][0]["minute"]), ("Ed Fresh", "70"))
        self.assertEqual((self.out["goals"][0]["player"], self.out["goals"][0]["type"]), ("Ann Striker", "Goal"))
        self.assertEqual((self.out["cards"][0]["side"], self.out["cards"][0]["card"]), ("away", "Y card"))

    def test_list_links_and_slug_date(self):
        html = '<a href="/matches/a-v-b-03-september-2026-5/" title="x"><a href="/matches/c-v-d-04-september-2026-6/">1:0</a>'
        self.assertEqual(len(p.list_links(html)), 2)
        self.assertEqual(p.slug_date(p.B11 + "/matches/a-v-b-03-september-2026-5/"), "2026-09-03")

    def test_shoot_out_score(self):
        self.assertEqual(p.split_score("2 (4)"), ("2", "4"))
        self.assertEqual(p.split_score("3"), ("3", ""))

    def test_not_a_match_page(self):
        self.assertIsNone(p.parse_match("<h1>Nothing</h1>"))


class StatsBombCounts(unittest.TestCase):
    def test_counts_skip_shootout(self):
        def event(kind, period=1, **extra):
            return dict(type={"name": kind}, period=period, team={"name": "Aville"}, player={"id": 1, "name": "Ann"}, **extra)

        shot = {"outcome": {"name": "Goal"}, "statsbomb_xg": 0.4}
        events = [event("Shot", shot=shot), event("Shot", period=5, shot=shot), event("Pass", **{"pass": {}}),
                  event("Pass", **{"pass": {"outcome": {"name": "Incomplete"}, "type": {"name": "Corner"}}}),
                  event("Foul Committed", foul_committed={"card": {"name": "Yellow Card"}})]
        teams, players = p.sb_stats(events)
        counts = teams["Aville"]
        self.assertEqual((counts["goals"], counts["shots"], counts["passes"], counts["passes_completed"]), (1, 1, 2, 1))
        self.assertEqual((counts["corners"], counts["yellow_cards"], counts["goals_p1"]), (1, 1, 1))
        self.assertEqual(players[("Aville", 1, "Ann")]["xg"], 0.4)


class CacheFirst(unittest.TestCase):
    def test_cached_url_is_not_fetched_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "raw").mkdir()
            (root / "raw" / "abc").write_bytes(b"body")
            p._append(root / "RECEIPTS.csv", p.RECEIPT_FIELDS,
                      dict(dataset="x", url="https://example.invalid/a", cache_file="abc"))
            client = p.Client(root)
            self.assertEqual(client.get("https://example.invalid/a"), b"body")
            self.assertEqual(client.fetched, 0)


if __name__ == "__main__":
    unittest.main()
