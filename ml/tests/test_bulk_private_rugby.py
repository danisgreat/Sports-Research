"""Offline parser tests for ml.bulk.private_rugby. Every fixture row is made up."""
import unittest
import urllib.parse

from ml.bulk import private_rugby as p
from ml.bulk import rugby_league as rl


def _li(name, slot=None, position=None, image=7):
    head = f'<div class="position"><p class="x"><span>{position}</span></p><h3 data-effect="a">{slot}</h3></div>' if slot else ""
    first, last = name.split()
    return (f'<li class="show-on-scroll">{head}<img src="https://cdn.example/images/{image}.png" class="player" />'
            f'<p class="player-name show-on-scroll">{first}<br /><span>{last}</span></p></li>')


def _table(side, name, values):
    codes = list(p.SL_STATS)
    head = '<th colspan="2">Player</th>' + "".join(f'<th class="text-center">{c}</th>' for c in codes)
    cells = "".join(f'<td class="text-center">{values.get(c, "-")}</td>' for c in codes)
    first, last = name.split()
    return (f'<table class="table table-sm {side}-team"><thead><tr>{head}</tr></thead><tbody><tr><td><img src="/x.png" /></td>'
            f'<td class="text-left player-name">{first}<br />{last}</td>{cells}</tr></tbody></table>')


REPORT = f"""
<section class="w-100 matchreport matchreportheader">
<h3 class="competition mx-auto"><span>Men:</span> Super League RD: 3 </h3>
<p class="detail d-block text-center">Sun 1st Mar 2026&nbsp;&nbsp;|&nbsp;&nbsp;15:00 </p>
<p class="score">6</p><p class="full-time">FT</p><p class="score">1</p>
<p class="venue my-2">Made Up Park</p>
<div class="row scorers mt-3"><h2 class="home text-center pt-2"><span>Alphas</span></h2>
<p class="score-type p-2">Tries</p>
<div class="col-6 text-end pr-2"> <p>Ann Able</p> </div><div class="col-6 text-left pl-2"> <p></p> </div>
<p class="score-type p-2">D.G.</p>
<div class="col-6 text-end pr-2"> <p></p> </div><div class="col-6 text-left pl-2"> <p>Bo Baker x1</p> </div>
<h2 class="text-center pt-2 away">Betas</h2></div>
<!-- end match report header --></section>
<div class="tab-pane fade show active" id="lineup">
<div class="col-6 col-sm-6 col-md-6 home"><ul class="teamhold">{_li("Ann Able", 1, "Full Back", 11)}</ul></div>
<div class="col-6 col-sm-6 col-md-6 away"><ul class="teamhold">{_li("Bo Baker", image=12)}</ul></div></div>
<div class="tab-pane" id="livestats"></div>
<div class="tab-pane" id="commentary"><div class="row hold p-2"><p class="d-inline-block mins"><span>9</span> mins</p>
<p class="d-inline-block badge mb-2">TRY</p><p class="d-block score"><span>4</span> Alphas</p>
<p class="d-block score"><span>0</span> Betas</p><img src="https://cdn.example/images/11.png" />
<p class="py-3">Try scored for Alphas by Ann Able</p></div></div>
<div class="tab-pane" id="player-stats">{_table("home", "Ann Able", {"T": "1", "G": "1", "M": "50"})}
{_table("away", "Bo Baker", {"DG": "1"})}</div>
"""

CARD = """<div class="card match-card single-card"><a href="/match-centre/report/999">
<span class="d-none d-md-block"> Alphas </span><img src="/a/frontend/_img/1_full.png" />
<span class="fulltime-text d-block"> Full Time </span>
<p class="text-center full-time-score "><span class="digit">6</span> - <span class="digit">1</span></p>
<span class="half-time-score d-block">HT&nbsp;4-0</span><p class="text-center venue">Made Up Park</p>
<img src="/a/frontend/_img/2_full.png" /><span class="d-none d-md-block"> Betas </span></a></div>"""


class PrivateRugbyTest(unittest.TestCase):
    def test_report(self):
        r = p.parse_sl_report(REPORT)
        self.assertEqual((r["date"], r["kickoff_local"], r["round"]), ("2026-03-01", "15:00", "3"))
        self.assertEqual((r["home_team"], r["home_score"], r["away_score"], r["away_team"]), ("Alphas", 6, 1, "Betas"))
        self.assertEqual([(x["side"], x["score_type"], x["player_name"]) for x in r["scorers"]],
                         [("home", "Tries", "Ann Able"), ("away", "D.G.", "Bo Baker")])
        self.assertEqual([(x["side"], x["position"], x["slot"], x["player_id"]) for x in r["lineups"]],
                         [("home", "Full Back", "1", "slweb-img:11"), ("away", "Full Back", "1", "slweb-img:12")])
        self.assertEqual((r["events"][0]["minute"], r["events"][0]["event_type"], r["events"][0]["home_score"]), ("9", "TRY", "4"))
        home, away = r["players"]
        self.assertEqual((home["tries"], home["goals"], home["metres"], home["tackles"]), (1, 1, 50, ""))
        self.assertEqual((away["drop_goals"], away["has_any_stat"]), (1, "Y"))

    def test_incomplete_player_table_is_flagged(self):
        self.assertEqual(p._complete(18, 17, 24, 24), "Y")
        self.assertEqual(p._complete(16, 17, 24, 24), "N")
        self.assertEqual(p._complete(18, 17, 20, 24), "N")

    def test_cards_and_urls(self):
        c = p.sl_cards(CARD)[0]
        self.assertEqual((c["kind"], c["match_id"], c["home"], c["away"], c["ht_home"], c["ht_away"], c["venue"]),
                         ("report", "999", "Alphas", "Betas", 4, 0, "Made Up Park"))
        seasons = p.sl_seasons('<select class="s" name="seasonId"><option value="5" selected data-reset="a">2026</option></select>')
        self.assertEqual(seasons, {2026: "5"})
        q = urllib.parse.parse_qs(urllib.parse.urlparse(p.sl_week_url("42")).query)
        self.assertEqual((q["week"], q["cat"]), (["42"], ["men"]))

    def test_no_price_columns_and_comps_restored(self):
        for column in p.SL_STATS.values():
            self.assertIsNone(rl.PRICE_WORDS.search(column), column)
        before = rl.NRL_COMPS
        with p.nrl_comps(p.NRL_EXTRA):
            self.assertIs(rl.NRL_COMPS, p.NRL_EXTRA)
        self.assertIs(rl.NRL_COMPS, before)
        self.assertFalse(set(p.NRL_EXTRA) & set(before))


if __name__ == "__main__":
    unittest.main()
