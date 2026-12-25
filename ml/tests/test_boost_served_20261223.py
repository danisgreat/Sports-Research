"""What ml.boost serves with --free since 23 December 2026: the added hockey leagues, the refreshed ratings, and nothing else changed."""
import re

import pytest

from ml import boost

ASK = """Upcoming {sport} Game: {away} @ {home}, {comp},
Estimated Game Time Start: Mon, 28 December 2026, 9:00 AM AEDT
{home} -1.5
{away} +1.5
Combined Total: Over/Under {total}
"""


def ask(sport, comp, home, away, total, **kw):
    game, = boost.predict_message(ASK.format(sport=sport, comp=comp, home=home, away=away, total=total), free=True, raw_pairs=True, **kw)
    assert not game["error"], game["error"]
    return game["rows"]


def test_an_added_hockey_league_is_priced_and_says_what_it_was_not_tested_on():
    rows = ask("Ice Hockey", "Germany: DEL2", "Krefeld Pinguine", "Kassel Huskies", 5.5)
    assert all(r["p"] is not None and "never tested against bookmakers" in r["basis"][:90] for r in rows)
    assert sum(r["p"] for r in rows) == pytest.approx(2, abs=0.01)


def test_a_league_that_failed_its_test_is_refused():
    assert all(r["p"] is None and "SPHL is left out" in r["basis"] for r in ask("Ice Hockey", "USA: SPHL", "Evansville Thunderbolts", "Peoria Rivermen", 5.5))


def test_the_wrapper_leaves_a_league_served_before_untouched():
    mod = boost.model("Ice Hockey", "free")
    game = dict(sport="Ice Hockey", competition="NHL", home="Toronto Maple Leafs", away="Boston Bruins", scheduled_start="2026-12-29T00:00:00+00:00")
    lines = [dict(label="A", family="HANDICAP", side="HOME", line="-1.5"), dict(label="B", family="TOTAL", side="OVER", line="6.5")]
    assert mod.predict(dict(game), lines) == mod.old.predict(dict(game), lines)


@pytest.mark.parametrize("args", [
    ("American Football", "NFL", "Kansas City Chiefs", "Las Vegas Raiders", 44.5),
    ("Baseball", "Dominican Winter League", "Tigres del Licey", "Aguilas Cibaenas", 8.5),
    ("Australian Rules", "AFL", "Geelong", "Collingwood", 165.5),
    ("Ice Hockey", "Austria EBYSL U20", "IHC Icehawks U20", "Alps Ice Academy U20", 6.5)])
def test_a_retrained_model_is_served_and_states_the_owners_cutoff(args):
    """The retrain of 23 December 2026 stops at 22 December 2026, 12:00 AM AEDT, and there is no switch that puts later ratings in."""
    rows = ask(*args)
    assert all(r["p"] is not None and re.search(r"2026-12-21T13:00Z", r["basis"]) for r in rows), rows[0]["basis"]
    assert not hasattr(boost.model(args[0], "free"), "use_refresh")


def test_the_base_route_and_every_other_sport_keep_their_own_file():
    assert boost.FILE_FOR == {("ice_hockey", "free"): "free/predict_leagues.py"}
    assert boost.model("Ice Hockey").__file__.replace("\\", "/").endswith("ice_hockey/predict.py")
