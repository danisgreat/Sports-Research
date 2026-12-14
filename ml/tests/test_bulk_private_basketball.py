"""Offline parser tests for the private basketball downloader. Every page below is made up."""
import json
import unittest

from ml.bulk import private_basketball as pb


def _line(points, **extra):
    row = {name: 0 for name in pb.ACB_STAT.values()}
    row.update(points=points, **extra)
    return row


def _rsc(text):
    return "<html><script>self.__next_f.push([1," + json.dumps(text) + "])</script></html>"


def _acb_calendar_page():
    teams = [dict(fullName="Alpha Club", clubId=901), dict(fullName="Beta Club", clubId=902)]
    data = dict(availableFilters={}, selectedFilters=dict(competition=1, season=90), teams=teams, rounds=[
        dict(roundNumber=2, subphase=None, matches=[dict(
            id=7, homeTeam="$4f:props:data:teams:0", awayTeam="$4f:props:data:teams:1", homeTeamScore=90,
            awayTeamScore=88, startDateTime="2025-10-04T23:00:00Z", matchStatus="FINALIZED")])])
    return _rsc("4f:" + json.dumps(data)) + '<a href="https://live.acb.com/partidos/alpha-vs-beta-7/estadisticas">x</a>'


def _acb_game_page():
    def box(club, name, points):
        player = dict(id=club * 10, firstName="Pat", lastName=name, shirtNumber="4", gameRole="Base")
        line = _line(points, player=player, playTime="12:30", isStarted=True)
        return dict(team=dict(clubId=club, fullName=name + " Club"), headCoach="Coach " + name,
                    assistantCoaches=["Help " + name],
                    statsByPeriods=[dict(quarter=0, stats=dict(players=[line], total=_line(points))),
                                    dict(quarter=1, stats=dict(players=[line], total=_line(20)))])
    stats = dict(matchFinished=True, teamBoxscores=[box(901, "Alpha", 90), box(902, "Beta", 88)], arena="Made Up Hall",
                 attendance=100, referees=["Ref One", "Ref Two"])
    header = dict(matchId=7, start="2025-10-04T23:00:00Z", status="FINALIZED", currentHomeScore=90, currentAwayScore=88,
                  quarterScores=[dict(quarter=q, home=h, away=a) for q, h, a in
                                 [(1, 20, 20), (2, 20, 20), (3, 20, 20), (4, 18, 18), (5, 12, 10)]])
    return _rsc(json.dumps(dict(initialStatistics=stats), separators=(",", ":"))[:-1]
                + ',"initialMatchHeader":' + json.dumps(header) + "}")


def _lba_page(final=(80, 70), boxed=True):
    def side(points):
        player = dict(player_id=1, player_name="Sam", player_surname="MADEUP", player_num=9, sf=1, sec=600, pun=points,
                      t2_r=1, t2_t=2, falli_c=3, falli_sf=4)
        return dict(rows=[player] if boxed else [], totals=dict(pun=points, falli_c=3), team={})
    match = dict(id=55, game_status=2, championship_id=1, match_datetime="2026-10-04T18:00:00.000+02:00",
                 home_final_score=final[0], visitor_final_score=final[1], q1_hs=20, q1_vs=15, q2_hs=20, q2_vs=15,
                 q3_hs=20, q3_vs=20, q4_hs=20, q4_vs=20, ot_hs=0, ot_vs=0, h_team_name="Gamma", v_team_name="Delta",
                 h_team_id=1, v_team_id=2, plant_name="Nowhere Arena", spectators=50, day_name="1 Giornata",
                 home_coach_fullname="Coach Gamma", visitor_coach_fullname="Coach Delta", ticketing_url="x")
    game = dict(match=match, referees=[dict(name="Ref", surname="ONE")],
                scores=dict(ht=side(final[0]), vt=side(final[1])), prev_matches=[dict(match_id=56), dict(match_id=999)])
    data = dict(props=dict(pageProps=dict(game=game)))
    return '<script id="__NEXT_DATA__" type="application/json">' + json.dumps(data) + "</script>"


CHAMP = dict(id=1, year=2026, championship_series_id=1, ctype_name="Regular Season")


class ACBTests(unittest.TestCase):
    def test_calendar_and_box(self):
        listing = pb.acb_calendar(_acb_calendar_page())
        self.assertEqual(1, len(listing))
        self.assertEqual(("Alpha Club", "Beta Club", "regular", "round 2"),
                         tuple(listing[0][k] for k in ("home_team", "away_team", "phase", "round")))
        self.assertTrue(listing[0]["url"].endswith("-7/estadisticas"))
        rows = pb.acb_game(_acb_game_page(), listing[0])
        game = rows["GAMES"][0]
        self.assertEqual("2025-10-05", game["date"])            # Madrid date, not the UTC date
        self.assertEqual((18, 12, 10, 1), (game["home_q4"], game["home_ot_pts"], game["away_ot_pts"], game["ot_periods"]))
        self.assertEqual("Ref One; Ref Two", game["referees"])
        self.assertEqual([90, 88], [r["points"] for r in rows["TEAM_GAME_STATS"]])
        self.assertEqual(("Y", 750), (rows["PLAYER_GAME_STATS"][0]["starter"], rows["PLAYER_GAME_STATS"][0]["seconds"]))
        self.assertEqual({1}, {r["period"] for r in rows["TEAM_PERIOD_STATS"]})
        self.assertEqual(4, len(rows["COACHES"]))


class LBATests(unittest.TestCase):
    def test_match_page(self):
        rows = pb.lba_game(_lba_page(), "u", CHAMP)
        game = rows["GAMES"][0]
        self.assertEqual(("lba:55", "2026-10-04", "2026-10-04T16:00:00Z", "FINALIZED", ""),
                         tuple(game[k] for k in ("game_id", "date", "tipoff_utc", "status", "note")))
        self.assertEqual(("Sam MADEUP", "Y", 3, 4), tuple(rows["PLAYER_GAME_STATS"][0][k]
                         for k in ("player", "starter", "fouls", "fouls_drawn")))
        self.assertEqual(2, len(rows["TEAM_GAME_STATS"]))

    def test_gaps_are_noted_not_filled(self):
        rows = pb.lba_game(_lba_page(final=(20, 0), boxed=False), "u", CHAMP)
        self.assertEqual([], rows["TEAM_GAME_STATS"])
        self.assertIn("no box score published", rows["GAMES"][0]["note"])
        self.assertIn("do not add to the final", rows["GAMES"][0]["note"])

    def test_referenced_ids_come_only_from_pages(self):
        listing = [dict(game_id=i, championship=CHAMP) for i in (55, 60)]
        self.assertEqual([56], pb.lba_referenced([_lba_page().encode()], listing))

    def test_slug_matches_the_site_form(self):
        self.assertEqual("acqua-s-bernardo-cant", pb._slug("Acqua S.Bernardo Cantù"))


class NoPriceTests(unittest.TestCase):
    def test_no_price_columns(self):
        for fields in pb.TABLES.values():
            for field in fields:
                self.assertNotRegex(field, r"odds|price|spread|handicap|moneyline|implied")


if __name__ == "__main__":
    unittest.main()
