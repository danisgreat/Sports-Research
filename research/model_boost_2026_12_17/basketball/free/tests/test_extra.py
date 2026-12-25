"""Run from anywhere: python test_extra.py   (leagues rated from their own official site: ratings, refusals, no look-ahead)"""
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[5]), str(Path(__file__).resolve().parents[1])]
import extra  # noqa: E402
from ml import boost as B  # noqa: E402

mod = B.model("Basketball", "free")
FOLDER = Path(mod.__file__).parent
KEYS = sorted(extra.info()["leagues"])
P = dict(level=80.0, home=3.0, level_games=1.0, home_games=100.0, sd_margin=13.0, sd_total=17.0, spread_games=60.0)


def c(fam, side, line=""):
    return dict(family=fam, side=side, line=str(line))


def run(game, rows, as_of=None):
    with B._folder(FOLDER):
        return mod.predict(game, rows, as_of)


def last_game(key):
    """Two sides with enough games, and the last saved day."""
    r = extra._states(key)[-1]
    t = sorted(r[7], key=lambda n: (-r[7][n][2], -r[7][n][3], n))[:2]
    return t, date.fromordinal(r[0]).isoformat()


def ask(key, home, away, day, rows=None, as_of=None):
    return run(dict(sport="Basketball", competition=key.split("/")[1], home=home, away=away, scheduled_start=day), rows or [c("WINNER", "HOME"), c("TOTAL", "OVER", 160.5), c("HANDICAP", "HOME", -3.5)], as_of)


def test_ratings_learn_and_never_look_ahead():
    rng = np.random.default_rng(0); true = dict(zip("ABCDEFGH", np.linspace(-9, 9, 8))); rows = []
    for d in range(60):
        h, a = rng.choice(list(true), 2, replace=False)
        rows.append((1000 + 2 * d, h, a, False, 88 + 2 + true[h] / 2 - true[a] / 2 + rng.normal(0, 6), 88 - 2 + true[a] / 2 - true[h] / 2 + rng.normal(0, 6)))
    full, cut = extra.League(rows, P), extra.League(rows[:40], P)
    day = rows[40][0]
    known = {n for r in rows[:40] for n in r[1:3]}
    assert known == set(true)
    a, b = full.rate(day, "H", "A"), cut.rate(day, "H", "A")
    assert abs(a["margin"] - b["margin"]) < 1e-9 and abs(a["total"] - b["total"]) < 1e-9 and a["season_games"] == 40       # later games change nothing
    assert a["margin"] > 8 and abs(a["total"] - 176) < 8 and full.rate(rows[0][0], "H", "A") is None
    assert abs(full.rate(day, "H", "A", True)["margin"] + full.rate(day, "A", "H", True)["margin"]) < 1e-9                  # neutral court: no home edge


def test_new_season_starts_from_the_last_one():
    rows = [(1000 + d, "A", "B", False, 100, 80) for d in range(30)]
    L = extra.League(rows, P)
    a, b = L.rate(1030, "A", "B"), L.rate(1030 + 200, "A", "B")
    assert b["season_games"] == 0 and a["season_games"] == 30 and 0 < b["margin"] < a["margin"]


def test_every_saved_league_gives_a_number_and_sane_level():
    assert KEYS
    for key in KEYS:
        (h, a), day = last_game(key)
        r = ask(key, h, a, day)
        assert all(x["p"] is not None and 0 < x["p"] < 1 for x in r), (key, r[0]["basis"])
        assert key.split("/")[1] in r[0]["basis"] and h in r[0]["basis"] and 120 < r[1]["mean"] < 260
        for alias in extra.info()["leagues"][key]["aliases"]:
            assert extra.league_of(alias) == key, (key, alias)
        assert mod.kind(key)[0] == ("Women" in key or "WNBL" in key or "Femenina" in key), key


def test_saved_rows_hold_only_earlier_games():
    for key in KEYS:
        rows = extra._states(key)
        assert [r[0] for r in rows] == sorted({r[0] for r in rows}) and all(v[2] < r[0] for r in rows for v in r[7].values()), key
        (h, a), day = last_game(key)
        early = date.fromordinal(rows[-1][0] - 7).isoformat()
        x, y = ask(key, h, a, early), ask(key, h, a, day, as_of=early)
        assert x[0]["p"] == y[0]["p"], key                                         # a replay uses the state of its day


def test_refusals():
    g = "Basketball/NBA G League"
    if g in KEYS:
        for h, a in (("Lakers", "Celtics"), ("Boston Celtics", "South Bay Lakers"), ("Nowhere Unicorns", "South Bay Lakers"), ("South Bay Lakers", "South Bay Lakers")):
            r = ask(g, h, a, "2026-12-20")[0]
            assert r["p"] is None and r["basis"].startswith("refused") and r["info_missing"], (h, a)
    for text in ("Second League of CBA", "CBA Women", "Italy Serie B", "Germany Pro B", "France Nationale 1", "Spain Segunda FEB", "Poland 1 Liga", "WCBA U19"):
        assert extra.league_of(text) is None, text
    (h, a), day = last_game(KEYS[0])
    assert ask(KEYS[0], h + " U19", a, day)[0]["p"] is None and ask(KEYS[0], h, a + " II", day)[0]["p"] is None               # junior and reserve sides


def test_a_refusal_never_moves_to_a_look_alike_competition():
    """An unknown side in the FIBA Europe Cup was looked up again in the World Cup European Qualifiers, because the names are alike."""
    for comp, home, away, here in (("FIBA Europe Cup", "Nowhere Town", "Bilbao", "FIBA Europe Cup"), ("FIBA Europe Cup", "Spain", "Italy", "FIBA Europe Cup"), ("Basketball Champions League", "Nowhere Town", "AEK Athens", None)):
        r = mod.predict(dict(sport="Basketball", home=home, away=away, competition=comp, scheduled_start="2026-12-20T18:00:00Z"), [dict(family="WINNER", side="HOME", line="", endpoint="")])[0]
        assert r["p"] is None and r["basis"].startswith("refused") and "Qualifiers" not in r["basis"] and (here or home) in r["basis"], (comp, r)


def test_too_little_history_is_refused():
    assert (extra.MIN_LAST_18_MONTHS, extra.MIN_SEASON, extra.MIN_TEAM) == (120, 30, 5)
    for key in KEYS:
        r = extra._states(key)[0]
        if r[5] < extra.MIN_LAST_18_MONTHS and key not in mod.params()["pools"] and len(r[7]) > 1:
            h, a = sorted(r[7])[:2]
            assert ask(key, h, a, date.fromordinal(r[0]).isoformat())[0]["p"] is None, key


def test_a_renamed_club_keeps_its_history_and_nobody_else_moves():
    """Clubs proven to have changed their name: one name in the results table, so one history (params "aliases"). Every older name finds the club of today and gives the same number."""
    al = mod.params()["aliases"]
    for pool, old, now in (("NCAA Division I Men", "New Orleans Privateers", "LSU New Orleans Privateers"), ("NCAA Division I Men", "St. Thomas-Minnesota Tommies", "St. Thomas Tommies"), ("EuroLeague", "Olympiacos", "Olympiacos Piraeus")):
        k = al["Basketball/" + pool]
        club = lambda n: k.get(n, [n])[0]
        assert club(old) == club(now), (old, now, club(old), club(now))
        teams = mod._main._state(None)[0]["main"].teams["Basketball/" + pool]
        assert club(now) in teams and not {n for n in (old, now) if n != club(now)} & set(teams)
    for p, v in al.items():
        assert all(k not in v and n != k for n, (k, _) in v.items()), p         # a name never leads to another old name
    r = mod.predict(dict(sport="Basketball", competition="NCAA", home="LSU New Orleans Privateers", away="McNeese Cowboys", scheduled_start="2026-12-20"), [c("WINNER", "HOME")])[0]
    assert "LSU New Orleans Privateers rated together with its games as " in r["basis"] and ", New Orleans Privateers;" in r["basis"], r


def test_the_older_model_keeps_its_joined_clubs():
    """The older model still joins renamed clubs by its own table (extra_joins.py): rated over all their names; a game without one of them does not change at all."""
    main = B.model("Basketball")
    names, rows = main._joins()
    pool = "Basketball/NCAA Division I Men"
    assert {"LSU New Orleans Privateers", "St. Thomas Tommies"} <= set(names[pool])
    assert set(names) <= {"Basketball/EuroLeague", "Basketball/EuroCup", pool}, "only feeds that give every club a number"
    for (p, n), (club, days) in rows.items():
        assert n in names[p][club] and [d[0] for d in days] == sorted({d[0] for d in days}), (p, n)
        assert all(d[1][4] < d[0] for d in days), (p, n)                      # a row dated D holds games before D
    game = lambda comp, h, a, day="2026-12-20": dict(sport="Basketball", competition=comp, home=h, away=a, scheduled_start=day)
    base = lambda g, as_of=None: [main.distribution(g, as_of)[k] for k in ("mu_margin", "mu_total")]
    renamed = [game("NCAA", "LSU New Orleans Privateers", "McNeese Cowboys"), game("NCAA", "Duke Blue Devils", "St. Thomas Tommies"), game("EuroLeague", "Real Madrid", "Armani Olimpia Milan")]
    others = [game("NCAA", "Duke Blue Devils", "McNeese Cowboys"), game("EuroLeague", "Real Madrid", "Olympiacos Piraeus"), game("NBA", "Boston Celtics", "New York Knicks")]
    before = json.dumps(main._state(None)[0]["main"].teams)
    new = [base(g) for g in renamed + others] + [base(others[0], "2026-12-01")]
    assert before == json.dumps(main._state(None)[0]["main"].teams)            # the saved ratings are put back after each request
    keep = main._joins
    try:
        main._joins = lambda: ({}, {})
        old = [base(g) for g in renamed + others] + [base(others[0], "2026-12-01")]
    finally:
        main._joins = keep
    assert all(a[0] != b[0] and a[1] != b[1] for a, b in zip(new[:3], old[:3])) and new[3:] == old[3:], (new, old)


def test_only_leagues_with_a_permitted_source():
    assert {k.split("/")[1]: v["source"] for k, v in extra.info()["leagues"].items()} == {
        "KBL": "kbl.or.kr", "Liga ACB": "acb.com", "LBA Serie A": "legabasket.it", "Israel Super League": "basket.co.il", "FIBA Europe Cup": "fiba.basketball", "Denmark Basketligaen": "basketligaen.dk",
        "Sweden Basketligan": "sblherr.se", "Sweden Basketligan Women": "sbldam.se", "Portugal LPB": "fpb.pt", "Hungary NB I. A": "hunbasket.hu", "Romania Liga Nationala": "baschet.ro", "Bulgaria NBL": "nbl.basketball.bg",
        "Serbia KLS": "Wikipedia", "Chile LNB": "Wikipedia", "Spain Liga Femenina": "Wikipedia", "Italy Serie A1 Women": "Wikipedia"}


NEW = sorted(k for k, v in extra.info()["leagues"].items() if v.get("new"))


def one(comp, home, away, day="2026-12-23", **more):
    return run(dict(sport="Basketball", competition=comp, home=home, away=away, scheduled_start=day, **more), [c("WINNER", "HOME"), c("TOTAL", "OVER", 160.5)])


def test_new_leagues_show_the_age_of_their_results_and_what_their_total_is_worth():
    assert len(NEW) == 12
    for key in NEW:
        v, r = extra.info()["leagues"][key], extra._states(key)[-1]
        assert v["total"] in ("proven", "not proven"), key
        (h, a), _ = last_game(key)
        last = date.fromisoformat(v["through"])
        at = lambda n: one(key.split("/")[1], h, a, date.fromordinal(last.toordinal() + n).isoformat())
        near, far, gone = at(1), at(20), at(46)
        assert near[0]["p"] is not None and "newest result" not in near[0]["basis"] and ("not proven better" in near[1]["basis"]) == (v["total"] == "not proven"), key
        assert f"newest result of this league on file: {last}, 20 days before the game" in far[0]["basis"] and f"results of this league after {last}" in far[0]["info_missing"], key
        assert gone[0]["p"] is None and f"is of {last}, 46 days before this game" in gone[0]["basis"], key      # a new season without results


def test_women_and_men_of_one_league_name_never_mix():
    men, women = "Basketball/Sweden Basketligan:", "Basketball/Sweden Basketligan Women:"
    for comp, h, a, want in (("Sweden Basketligan", "Norrköping Dolphins", "Södertälje BBK", men), ("Sweden Basketligan", "Norrkoping Dolphins (W)", "Sodertalje BBK (W)", women),
                             ("SWEDEN: Basketligan Women", "Norrkoping W", "Sodertalje W", women), ("Basketligan Dam", "Norrköping Dolphins", "Södertälje BBK", women), ("SWEDEN: Basketligan", "Norrkoping", "Sodertalje", men),
                             ("ITALY: Serie A1 Women", "Schio", "Reyer Venezia", "Basketball/Italy Serie A1 Women: Schio v Reyer Venezia,"), ("Italy Serie A", "Schio (W)", "Umana Reyer Venezia (W)", "Basketball/Italy Serie A1 Women: Schio v Reyer Venezia,"),
                             ("Italy Serie A", "Virtus Bologna", "Reyer Venezia", "Basketball/LBA Serie A: Virtus Costa Bologna v Umana Reyer Venezia,"), ("LF Endesa", "Valencia Basket", "Spar Girona", "Basketball/Spain Liga Femenina:"),
                             ("SPAIN: Liga Femenina Women", "Valencia W", "Perfumerias Avenida W", "Basketball/Spain Liga Femenina: Valencia Basket v Meins Avenida,"), ("SPAIN: ACB", "Valencia Basket", "FIATC Girona", "Basketball/Liga ACB:")):
        r = one(comp, h, a)[0]
        assert r["p"] is not None and r["basis"].startswith(want), (comp, h, r)
    for comp, h, a in (("SPAIN: ACB", "Valencia Basket (W)", "Girona (W)"), ("Denmark Basketligaen", "Bakken Bears W", "Horsens W"), ("Portugal LPB Women", "Benfica", "Esgueira"), ("HUNGARY: NB I. A", "Sopron W", "Pecs W"), ("FIBA Europe Cup Women", "Bilbao", "PAOK"),
                       ("Romania Liga Nationala", "Sibiu (W)", "Voluntari (W)"), ("Sweden Basketligan U20", "Norrkoping", "Sodertalje"), ("Sweden Basketligan", "Norrkoping U19", "Sodertalje U19"), ("Sweden Superettan", "Norrkoping", "Sodertalje")):
        assert one(comp, h, a)[0]["p"] is None, (comp, h, a)


def test_names_people_type_for_the_new_leagues():
    for comp, h, a, want in (("HUNGARY: NB I. A", "Falco Szombathely", "Debrecen", "Falco-Vulcano Energia KC Szombathely v DEAC"), ("Hungary NB I/A", "Szolnok", "Kormend", "NHSZ-Szolnoki Olajbányász v Egis Körmend"),
                             ("DENMARK: Basketligaen", "Naestved", "Bakken", "Team FOG Næstved v Bakken Bears"), ("Portugal: Liga Betclic Masculina", "Vitoria Guimaraes", "Sporting", "Vitória SC v Sporting CP"),
                             ("ROMANIA: Divizia A", "Steaua Bucuresti", "U Craiova", "CSA Steaua București v SCM \"U\" Craiova"), ("BULGARIA: NBL", "Levski Sofia", "Balkan Botevgrad", "Levski v Balkan"), ("Serbia First League", "OKK Belgrade", "Cacak 94", "OKK Beograd v Čačak 94"),
                             ("EUROPE: FIBA Europe Cup", "Bilbao Basket", "PAOK", "Surne Bilbao Basket v PAOK BC")):
        r = one(comp, h, a)[0]
        assert r["p"] is not None and want in r["basis"], (comp, h, a, r)
    r = one("NBL", "Levski", "Balkan")[0]                                          # the Australian league, whatever the Bulgarian one is called
    assert r["p"] is None and "Bulgaria" not in r["basis"]
    assert "19 dated games" in one("Taiwan TPBL", "New Taipei Kings", "Formosa Dreamers")[0]["basis"]


def test_the_europe_cup_reads_a_neutral_court():
    a, b = one("FIBA Europe Cup", "Bilbao Basket", "PAOK"), one("FIBA Europe Cup", "Bilbao Basket", "PAOK", neutral=True)
    assert a[0]["p"] > b[0]["p"] and abs(a[1]["p"] - b[1]["p"]) < .02


def test_a_result_without_a_day_moves_ratings_only_after_its_last_day():
    rows = [(1000 + 2 * d, *(("A", "B") if d % 2 else ("B", "A")), False, 80, 80) for d in range(20)]
    late = [(1019, "A", "B", False, 120, 60, "", "", True)]
    x, y = extra.League(rows, P), extra.League(rows + late, P)
    for day in (1010, 1019):
        assert x.rate(day, "A", "B") == y.rate(day, "A", "B")
    assert y.rate(1020, "A", "B")["margin"] > x.rate(1020, "A", "B")["margin"] + 1 and x.counts(1020, "A", "B") == y.counts(1020, "A", "B") and x.rate(1020, "A", "B")["played"] == y.rate(1020, "A", "B")["played"]


def test_a_refused_total_leaves_the_sides():
    v = extra.info()["leagues"]["Basketball/Portugal LPB"]
    keep, game = v["total"], dict(sport="Basketball", competition="Portugal LPB", home="Benfica", away="FC Porto", scheduled_start="2026-12-23")
    before = one("Portugal LPB", "Benfica", "FC Porto")
    try:
        mod._extra.info()["leagues"]["Basketball/Portugal LPB"]["total"] = "refused"
        r = one("Portugal LPB", "Benfica", "FC Porto")
        assert r[0]["p"] == before[0]["p"] and r[1]["p"] is None and "no total is given" in r[1]["basis"]
        with B._folder(FOLDER):
            assert mod.joint(game) is None
    finally:
        mod._extra.info()["leagues"]["Basketball/Portugal LPB"]["total"] = keep


def test_no_results_or_prices_are_saved():
    txt = json.dumps(extra.info()).lower()
    assert not any(w in txt for w in ("odds", "price", "closing", "bookmaker"))
    r = extra._states(KEYS[0])[-1]
    assert len(r) == 8 and all(len(v) == 4 for v in r[7].values())


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
