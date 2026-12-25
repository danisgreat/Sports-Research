"""Which competition a request is priced as, and what is refused (faults F1-F3 of plan_20261223.md). Run from the project root:
    python -m pytest -q research/model_boost_2026_12_17/cricket/free/tests/test_competitions.py"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT))
from ml import boost  # noqa: E402

FREE = boost.MODELS / "cricket" / "free"
MOD = boost.model("Cricket", "free")
TEAMS = json.loads((FREE / "params" / "comp_teams.json").read_text(encoding="utf8"))


def ask(comp, home, away, overs=50, line=250.5):
    g = {"sport": "Cricket", "competition": comp, "home": home, "away": away, "scheduled_start": "2026-12-27T14:00:00+11:00", "overs": overs}
    c = dict(family="TEAM_TOTAL", period="FIRST_INNINGS_" + home.upper().replace(" ", "_"), endpoint=f"SCHEDULED_{overs}_OVERS_OR_ALL_OUT", side="OVER",
             line=str(line), request_excerpt=f"{home} 1st Innings Runs at the end of over {overs}: Over {line}")
    with boost._folder(FREE):
        return MOD.predict(g, [c])[0]


@pytest.mark.parametrize("comp", ["Vijay Hazare Trophy", "Vijay Hazare Trophy 2026/27", "Vijay Hazare Trophy One-Day Tournament", "India Vijay Hazare One-Day Series",
                                  "VIJAY HAZARE TROPHY, Elite Group A", "List A One Day International Trophy", "One-Day Cup", "Deodhar Trophy", "Ranji One-Day Tour"])
@pytest.mark.parametrize("pair", [("Mumbai", "Delhi"), ("Assam", "Odisha"), ("Karnataka", "Kerala")])
def test_indian_fifty_over_matches_are_refused(comp, pair):
    r = ask(comp, *pair)
    assert r["p"] is None and r["info_missing"]


@pytest.mark.parametrize("over", [5, 10])
def test_vijay_hazare_over_by_over_lines_are_refused(over):
    """No over data exists for it, so these stay refused whatever is decided about its innings totals."""
    g = {"sport": "Cricket", "competition": "Vijay Hazare Trophy", "home": "Mumbai", "away": "Delhi", "scheduled_start": "2026-12-27T14:00:00+11:00", "overs": 50}
    c = dict(family="PERIOD", period=f"FIRST_INNINGS_MUMBAI_OVER_{over}", endpoint=f"END_OF_COMPLETED_OVER_{over}", side="OVER", line="45.5",
             request_excerpt=f"Mumbai 1st Innings Runs at the end of over {over}: Over 45.5")
    with boost._folder(FREE):
        r = MOD.predict(g, [c])[0]
    assert r["p"] is None and any("Vijay Hazare" in m for m in r["info_missing"])


@pytest.mark.parametrize("comp,home,away,overs", [
    ("Women's National Cricket League", "Victoria Women", "Tasmania Women", 50), ("The Ford Trophy", "Auckland", "Otago", 50),
    ("Pakistan Cup", "Karachi Whites", "Lahore Blues", 50), ("CSA Provincial One-Day Challenge", "Boland", "Warriors", 50),
    ("Dean Jones Trophy", "Tasmania", "Victoria", 50), ("Vijay Hazare Trophy", "Hampshire", "Surrey", 50),
    ("National T20 Tournament", "Mumbai", "Delhi", 20), ("Caribbean Premier League Women", "Barbados Royals Women", "Trinbago Knight Riders Women", 20),
    ("European T20 Premier League", "Belfast Wolfhounds", "Edinburgh Castle Rockers", 20), ("One-Day Cup", "Hampshire", "Victoria", 50),
    ("Big Bash League", "Sydney Sixers", "Surrey", 20)])
def test_no_history_or_wrong_sides_are_refused(comp, home, away, overs):
    assert ask(comp, home, away, overs)["p"] is None


def level(r):
    return r["mean"]


def test_womens_one_day_cup_has_its_own_level():
    w = [ask(c, "Hampshire Women", "Surrey Women") for c in ("Metro Bank One-Day Cup Women", "ECB Women's One-Day Cup", "Women's One-Day Cup")]
    assert all("Women's One-Day Cup" in x["basis"] for x in w) and len({x["p"] for x in w}) == 1
    assert level(w[0]) < level(ask("Metro Bank One Day Cup", "Hampshire", "Surrey")) - 20


def test_one_day_cup_goes_by_the_sides():
    a, b = ask("One-Day Cup", "Tasmania", "Victoria"), ask("Marsh Cup", "Tasmania", "Victoria")
    assert a["p"] == b["p"] and "Aus One-Day Cup" in a["basis"]
    assert "Eng One-Day Cup" in ask("One-Day Cup", "Hampshire", "Surrey")["basis"]


def test_a_domestic_tournament_is_not_an_international():
    for word in ("National T20 Tournament", "T20 Tournament"):
        comp, _, _, intl, note = MOD.BASE.resolve_comp({"competition": word, "home": "Mumbai", "away": "Delhi"}, 20, {})
        assert not intl and "not in the history" in note
    for word in ("Australia tour of India", "T20I Series", "ICC Cricket World Cup Qualifier", "Tri-Nation T20I Series"):
        assert MOD.BASE.resolve_comp({"competition": word, "home": "India", "away": "Australia"}, 20, {})[3]


def test_national_sides_under_an_unknown_name():
    assert ask("Gulf T20 Tournament", "Oman", "United Arab Emirates", 20, 150.5)["p"] is not None
    for name in ("Hong Kong Sixes", "Emirates D10", "Unheard Of Cup"):
        assert ask(name, "Oman", "United Arab Emirates", 20, 150.5)["p"] is None


def test_womens_caribbean_league_is_not_the_mens():
    with boost._folder(FREE.parent):
        import data
    key = lambda e: next(k for p, k in data.CLUB if __import__("re").search(p, e.lower()))
    assert key("Women's Caribbean Premier League") == "WCPL" and key("Caribbean Premier League") == "CPL"


def test_nations_without_odi_status_use_their_own_level():
    g = TEAMS["one_day_group"]["male"]
    small = sorted(k for k, v in g.items() if v == "Men's ODM intl-other")
    full = ask("ICC Cricket World Cup League", "Australia", "England")
    assert "Men's ODI" in full["basis"] and len(small) >= 2
    r = ask("One Day International", small[0], small[1])
    assert "intl-other" in r["basis"]


def test_served_competitions_have_enough_history():
    assert MOD.MIN_INNINGS == 60
    for comp, home, away, overs in (("Cricket Ireland Inter-Provincial Trophy", "Leinster Lightning", "Northern Knights", 50),
                                    ("Major Clubs Limited Over Tournament", "Sinhalese Sports Club", "Colombo Cricket Club", 50)):
        assert ask(comp, home, away, overs)["p"] is not None
    assert TEAMS["through"] == "2026-12-21" and "VHT" not in TEAMS["comps"]


@pytest.mark.parametrize("comp", ["CSA T20 Challenge", "CSA T20 Challenge 2026/27"])
def test_the_csa_t20_challenge_is_refused_since_it_failed_its_serving_test(comp):
    r = ask(comp, "Titans", "Lions", 20, 160.5)
    assert r["p"] is None and "failed its serving test" in r["basis"]


def test_the_syed_mushtaq_ali_trophy_stays_served():
    assert ask("Syed Mushtaq Ali Trophy", "Mumbai", "Delhi", 20, 160.5)["p"] is not None


def test_rows_left_out_of_the_ratings_do_not_open_a_competition():
    """The added one-day matches made one-day men worse, so they feed nothing: no competition may be served because of them."""
    small = {"ODM CG United Women's Super50", "T20 T20 Blaze", "T20 Women's T20 Blaze"}
    assert all(TEAMS["comps"].get(c, {"innings": 0})["innings"] < MOD.MIN_INNINGS for c in small)
