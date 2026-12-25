"""What the cleaning of 23 December 2026 must keep: repaired clubs are not flagged, real gaps still are, and shared names go to the right club."""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[5]
FREE = ROOT / "research/model_boost_2026_12_17/soccer/free"
sys.path.insert(0, str(ROOT))
import ml.boost as boost  # noqa: E402

GAME = dict(sport="Soccer", scheduled_start="2026-12-22T20:00:00Z")
ALL = [dict(label="a", family="PERIOD", side="OVER", line="1.5"), dict(label="b", family="TOTAL", side="OVER", line="2.5")]


@pytest.fixture(scope="module")
def PF():
    spec = importlib.util.spec_from_file_location("soccer_free_new", FREE / "predict_free.py")
    m = importlib.util.module_from_spec(spec)
    with boost._folder(FREE):
        spec.loader.exec_module(m)
        yield m


def missing(PF, comp, home, away):
    r = PF.predict(dict(GAME, competition=comp, home=home, away=away), ALL)
    assert all(x["p"] is not None for x in r)
    return r[0]["info_missing"]


def test_games_of_another_kind_inside_a_history_are_flagged(PF):
    assert any(m.startswith("clean history of Zalgiris B (") for m in missing(PF, "Lithuania I Lyga", "Zalgiris B", "Neptunas"))


def test_old_history_is_named(PF):
    assert any(m.startswith("recent results of Chievo (") for m in missing(PF, "Serie A", "Chievo", "Juventus"))


def test_repaired_clubs_are_no_longer_flagged(PF):
    for g in (("Lithuania A Lyga", "Zalgiris", "Kauno Zalgiris"), ("Hungary top tier", "Honved", "MTK Budapest"), ("Croatia top tier", "Slaven Belupo", "Osijek")):
        assert not [m for m in missing(PF, *g) if "history of" in m]
    assert not [m for m in missing(PF, "Lithuania A Lyga", "Zalgiris", "Kauno Zalgiris") if "recent results" in m]


@pytest.mark.parametrize("comp, name, key", [
    ("Peru top tier", "FC Cajamarca", "peru|cajamarca"),
    ("Peru top tier", "UTC", "peru|universidad tecnica"), ("Copa Libertadores", "Nacional", "uruguay|nacional"),
    ("Copa Sudamericana", "Racing Club", "argentina|racing"), ("Armenian Premier League", "Ararat-Armenia FC", "armenia|ararat armenia")])
def test_a_shared_name_goes_to_the_club_of_that_competition(PF, comp, name, key):
    F = PF.finder()[0]
    c, kind, country, _ = F.competition(comp)
    assert F.teams[F.side(name, c, kind, country, comp)[0]]["key"] == key


def test_every_pinned_spelling_points_to_a_stored_club_and_competition(PF):
    F, info = PF.finder()
    keys = {t["key"] for t in F.teams}
    for comp, names in info["spellings"].items():
        assert F.competition(comp)[0] == comp
        for n, k in names.items():
            assert k in keys and n == n.strip().casefold()


def test_a_reserve_name_is_not_pinned_to_the_first_team(PF):
    pinned = PF.finder()[1]["spellings"]
    assert not any("young boys ii (sui)" in d or "inter turku 2 (fin)" in d for d in pinned.values())


FOREIGN = {"niger": ["ASGNN", "AS FAN", "Akokana Darlit", "Jangorzo"], "seychelles": ["Cote d'Or", "La Passe", "Lightstars", "Real Maldives"],
           "bonaire": ["Real Rincon", "Vespo", "Vitesse", "Arriba Peru"]}


@pytest.mark.parametrize("country", FOREIGN)
def test_games_once_filed_under_chad_are_back_in_their_own_league(PF, country):
    """One source stored seasons of Niger, Seychelles and Bonaire as "Chad top tier" (cleaning/misfiled_games.csv)."""
    F = PF.finder()[0]
    c, kind, ctry, _ = F.competition(f"{country.title()} top tier")
    for name in FOREIGN[country]:
        assert F.teams[F.side(name, c, kind, ctry, c)[0]]["key"].split("|")[0] == country
    assert not [m for m in missing(PF, c, *FOREIGN[country][:2]) if "history of" in m]
    foreign = {x.casefold() for v in FOREIGN.values() for x in v}
    chad = {n.casefold() for t in F.teams if t["key"].startswith("chad|") for n in t["names"].split("|")}
    assert chad and not chad & foreign


def test_a_club_name_of_two_countries_stays_two_clubs(PF):
    F = PF.finder()[0]
    for comp in ("Chad top tier", "Niger top tier"):
        c, kind, ctry, _ = F.competition(comp)
        assert F.teams[F.side("Renaissance", c, kind, ctry, comp)[0]]["key"] == comp.split()[0].lower() + "|renaissance"


def test_chad_is_priced_on_its_own_clubs(PF):
    assert not [m for m in missing(PF, "Chad top tier", "Elect Sport", "Foullah Edifice") if "history of" in m]


CORNERS = dict(label="c", family="CORNERS", side="OVER", line="9.5")


def test_a_misspelt_country_word_is_read_only_when_both_clubs_play_there(PF):
    """The owner's request "Sapin La Liga": one letter swap from Spain, and both clubs played in La Liga this season."""
    good = PF.predict(dict(GAME, competition="Spain La Liga", home="Deportivo A Coruna", away="Real Madrid"), ALL + [CORNERS])
    typo = PF.predict(dict(GAME, competition="Sapin La Liga", home="Deportivo A Coruna", away="Real Madrid"), ALL + [CORNERS])
    assert [x["p"] for x in typo] == [x["p"] for x in good] and all(x["p"] is not None for x in typo)
    assert any(m.startswith("correct name of this competition ('Sapin La Liga' read as La Liga)") for m in typo[0]["info_missing"]) and "one misspelt word" in typo[0]["basis"]
    for home, away in (("Arsenal", "Real Madrid"), ("Deportivo A Coruna", "Castellon")):          # one side is not in that league: still an unknown competition
        r = PF.predict(dict(GAME, competition="Sapin La Liga", home=home, away=away), ALL + [CORNERS])
        assert "history of this competition" in r[0]["info_missing"] and r[-1]["p"] is None
    assert PF.finder()[0].misspelt("Sapin Cup")[0] is None and PF.finder()[0].misspelt("Soccer League")[0] is None


def test_france_cup_is_the_coupe_de_france(PF):
    F = PF.finder()[0]
    assert {F.competition(x)[0] for x in ("France Cup", "Coupe de France", "French Cup")} == {"Soccer/Coupe de France"}
    assert F.competition("France Cup Women")[0] != "Soccer/Coupe de France"


ALL3 = ALL + [CORNERS]


def test_the_womens_a_league_is_kept_apart_from_the_mens(PF):
    """The owner's request "Perth Glory W v Western Sydney Wanderers W": the women's clubs of the A-League Women, never the men's of the same name."""
    F = PF.finder()[0]
    for name in ("A-League Women", "Australia A-League Women", "Soccer/A-League Women"):
        c, kind, country, _ = F.competition(name)
        assert c == "Soccer/A-League Women" and kind.startswith("women")
    men = F.competition("A-League")[0]
    assert men not in (None, "Soccer/A-League Women")
    c, kind, country, _ = F.competition("A-League Women")
    for n in ("Perth Glory W", "Perth Glory (W)", "Western Sydney Wanderers W"):
        assert F.teams[F.side(n, c, kind, country, "A-League Women")[0]]["key"].startswith("australia-w|")
    assert F.teams[F.side("Perth Glory", men, "men", "australia", "A-League")[0]]["key"] == "australia|perth glory"
    r = PF.predict(dict(GAME, competition="A-League Women", home="Perth Glory W", away="Western Sydney Wanderers W"), ALL3)
    assert all(x["p"] is None for x in r) and "no better than the usual over rate of women's competitions" in r[1]["basis"]      # results/new_competitions.csv
    assert "no half-time scores of this competition are on file" in r[0]["basis"] and "no corners of this competition are on file" in r[2]["basis"]


def test_cups_whose_extra_time_ties_are_missing_do_not_teach_goals(PF):
    """Israel State Cup: the stored ties leave out those that were level after 90 minutes, so they say nothing fair about goals. The other cups were completed on 25 December 2026."""
    comps = PF.load()[2]
    assert comps["Soccer/Israel State Cup"]["nogoals"] == "1"
    assert all(comps["Soccer/" + c]["nogoals"] == "0" for c in ("DFB Pokal", "Coupe de France", "Copa del Rey", "Australia Cup", "Denmark DBU Pokalen", "EFL Cup", "FA Cup", "UEFA Champions League", "Bundesliga"))
    r = PF.predict(dict(GAME, competition="Israel State Cup", home="Maccabi Haifa", away="Hapoel Beer Sheva"), ALL3)
    assert "90-minute goals of this competition" in r[0]["info_missing"] and "went to extra time" in r[1]["basis"]
    assert r[0]["p"] is not None and r[1]["p"] is not None and r[2]["p"] is None      # goals as in an unseen cup; corners did not pass (results/cup_ties.csv)
    # the owner's request "France Cup"; which ties pass: results/cup_ties.csv (first half, 90 minutes)
    for home, away, want in (("Lens", "US Reipertswiller", [True, True]), ("Lens", "Guingamp", [True, True]), ("Lens", "Lille", [False, True]), ("US Reipertswiller", "Raon", [False, False])):
        r = PF.predict(dict(GAME, competition="France Cup", home=home, away=away), ALL3)[:2]
        assert [x["p"] is not None for x in r] == want and all(x["p"] is not None or "not shown to beat the usual cup rate" in x["basis"] for x in r)


def test_ties_with_blank_goals_teach_corners_and_dates_only():
    """model.py: a played tie whose goals must not be fitted (goals_blank) leaves every goal rating alone; a plain question row teaches nothing at all."""
    import numpy as np
    import pandas as pd
    import model as M
    n = 40
    g = pd.DataFrame(dict(comp="c", date=pd.date_range("2026-01-01", periods=n, freq="7D"), kh="x|a", ka="x|b", neutral=0))
    for k, v in dict(ft_h=2.0, ft_a=1.0, ht_h=1.0, ht_a=0.0, c_h=6.0, c_a=4.0, s_h=np.nan, s_a=np.nan, st_h=np.nan, st_a=np.nan).items():
        g[k] = v
    full = M.run(M.encode(g)[0], M.Params())[1]
    g.loc[n - 1, ["ft_h", "ft_a", "ht_h", "ht_a"]] = np.nan
    question = M.run(M.encode(g)[0], M.Params())[1]
    blank = M.run(M.encode(g.assign(goals_blank=[False] * (n - 1) + [True]))[0], M.Params())[1]
    for k in ("att", "dfn", "fht", "mu", "home", "fh", "cn", "fhn", "ng"):
        assert blank[k] == question[k] != full[k] or k in ("home",)
    assert blank["ccn"] == full["ccn"] and blank["last"] == full["last"] and blank["catt"] == full["catt"]
    assert question["ccn"] == [n - 1] and question["last"] != full["last"]


def test_a_name_without_latin_letters_is_never_another_club(PF):
    """The cups of 25 December 2026 brought Hebrew names; all of them were read as Hapoel Beer Sheva, whose Hebrew name folds to nothing as well."""
    F = PF.finder()[0]
    c = F.competition("Israel State Cup")
    assert F.teams[F.side("\u05de.\u05e1. \u05d3\u05d9\u05de\u05d5\u05e0\u05d4", c[0], c[1], c[2], "Israel State Cup")[0]]["key"] == "israel|ms dimona"
    for name in ("\u05d0\u05d1\u05d2", "\u0627\u0644\u0646\u0635\u0631 \u0634", "\u6d4b\u8bd5"):
        assert F.side(name, c[0], c[1], c[2], "Israel State Cup")[0] is None
