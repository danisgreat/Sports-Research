"""python -m pytest research/model_boost_2026_12_17/soccer/free/tests -q   (committed files only)."""
from __future__ import annotations

import importlib.util
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

FREE = Path(__file__).resolve().parents[1]
ROOT = FREE.parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import ml.boost as boost  # noqa: E402
from ml.one_chat_ops import contracts_for, parse_message  # noqa: E402


@pytest.fixture(scope="module")
def PF():
    """Loaded and called through ml.boost._folder, as the production route does."""
    spec = importlib.util.spec_from_file_location("soccer_free", FREE / "predict_free.py")
    m = importlib.util.module_from_spec(spec)
    with boost._folder(FREE):
        spec.loader.exec_module(m)
        yield m


STATE = date.fromisoformat(json.loads((FREE / "params/free.json").read_text())["state_date"])      # last day the saved ratings know
after = lambda n: str(STATE + timedelta(days=n))
GAME = dict(sport="Soccer", competition="Premier League", home="Arsenal", away="Everton", scheduled_start="2026-12-22T20:00:00Z")
REFUSED = {"p": None, "p_push": None, "mean": None, "sd": None}


def rows_for(*spec):
    return [dict(label=f"L{i}", family=f, side=s, line=k) for i, (f, s, k) in enumerate(spec)]


ALL = rows_for(*[(f, s, k) for f, ks in (("PERIOD", ("0.5", 1, "1.5")), ("TOTAL", ("2", "2.5", 3.5)), ("CORNERS", (9.5, "10", 10.5)))
                 for k in ks for s in ("OVER", "UNDER")])


def ps(rows):
    return [r["p"] for r in rows]


def test_no_price_odds_opener_closer_or_info_changes_p(PF):
    base = ps(PF.predict(GAME, ALL))
    assert all(0 < p < 1 for p in base)
    info = {"price": ["Over 2.5 goals @ 1.20; Under 2.5 goals @ 4.50"], "opening": ["Over 2.5 @ 3.0"], "close": ["Over 2.5 @ 1.05"],
            "book": ["Bet365"], "lineups": ["Arsenal: A, B; Everton: C, D"], "notes": ["heavy rain, big over money"], "odds": ["9.99"]}
    g = dict(GAME, info=info, price=1.2, odds=1.2, opener=3.5, closer=1.5, market_p=0.99, spread=-3.5, total=1.5, lines=["Total 1.5"])
    assert ps(PF.predict(g, ALL)) == base
    c = [dict(r, price=1.01, odds=50, opening=0.5, closing_line=1.5, baseline_p="0.99", market_p=0.99, request_excerpt="Over @ 1.01")
         for r in ALL]
    assert ps(PF.predict(g, c)) == base
    j0, j1 = PF.joint(GAME), PF.joint(g)
    assert np.array_equal(j0["w"], j1["w"]) and np.array_equal(j0["home"], j1["home"])


def test_other_contracts_do_not_change_p(PF):
    alone = [PF.predict(GAME, [c])[0]["p"] for c in ALL]
    assert alone == ps(PF.predict(GAME, ALL))


@pytest.mark.parametrize("fam,lines", [("PERIOD", np.arange(0, 9, .5)), ("TOTAL", np.arange(0, 17, .5)), ("CORNERS", np.arange(0, 32, .5))])
def test_monotone_and_sums_to_one(PF, fam, lines):
    for g in (GAME, dict(GAME, competition="MLS", home="Inter Miami", away="LA Galaxy"), dict(GAME, home="Nobody Rovers XYZ")):
        if fam != "TOTAL" and "Nobody" in g["home"]:
            continue                                                        # refused: see test_unknowns_are_named_and_handled_as_tested
        o = PF.predict(g, rows_for(*[(fam, "OVER", k) for k in lines]))
        u = PF.predict(g, rows_for(*[(fam, "UNDER", k) for k in lines]))
        po, pu, push = (np.array([r[k] for r in q]) for q, k in ((o, "p"), (u, "p"), (o, "p_push")))
        assert (np.diff(po) <= 1e-9).all() and (np.diff(pu) >= -1e-9).all()
        assert po[0] > po[len(po) // 2] > po[-1]
        assert np.abs(po + pu + push - 1).max() < 3e-6
        assert (push[1::2] == 0).all() and push[2] > 0


def served(rows):
    """{family: True when a p was given}, all rows of a family alike."""
    out = {f: {r["p"] is not None for c, r in zip(ALL, rows) if c["family"] == f} for f in ("PERIOD", "TOTAL", "CORNERS")}
    assert all(len(v) == 1 for v in out.values())
    return {f: v.pop() for f, v in out.items()}


def test_unknowns_are_named_and_handled_as_tested(PF):
    """No history of a side or of the competition is always named, and params/identity.json decides who gets a p.
    First half with one unknown side of a known league: served since the test of 25 December 2026 (results/unknown_test.csv)."""
    a, b = "history of this competition", "history of Nobody Rovers XYZ"
    for change, want, families in (
            (dict(home="Nobody Rovers XYZ"), {b}, (True, True, False)),
            (dict(competition="Moon League"), {a}, (True, True, False)),
            (dict(competition=None), {a}, (True, True, False)),
            (dict(competition="Moon League", home="Nobody Rovers XYZ"), {a, b}, (False, True, False)),
            (dict(competition="Moon League", home="Nobody Rovers XYZ", away="Zzyzx Town QQ"), {a, b, "history of Zzyzx Town QQ"}, (False,) * 3)):
        r = PF.predict(dict(GAME, **change), ALL)
        assert tuple(served(r).values()) == families, change
        for x in r:
            assert {m for m in x["info_missing"] if m.startswith("history")} == want
            assert x["p"] is not None or x["basis"].startswith("refused: ") and "no history of" in x["basis"]
        assert (PF.joint(dict(GAME, **change)) is None) == (not all(families[:2]))
    j = PF.joint(dict(GAME, competition="Moon League"))
    assert "corners" not in j["extra"] and "Corners are left out" in j["note"]
    assert not [m for m in PF.predict(GAME, ALL)[0]["info_missing"] if "history" in m]


@pytest.mark.parametrize("comp,home,away,unknown", [
    ("ENGLAND: Premier League 2", "Arsenal U21", "Everton U21", {"this competition"}),
    ("ENGLAND: Premier League 2", "Arsenal", "Everton", {"this competition"}),
    ("ENGLAND: Premier League 2", "Arsenal", "Nobody Rovers XYZ", {"this competition", "Nobody Rovers XYZ"}),      # the under-21 sides are known from the EFL Trophy
    ("Australian A-League Women", "Sydney FC", "Melbourne City", set()),      # its own women's clubs since 23 December 2026, but refused: the test was not passed
    ("English Women's Super League", "Aston Villa", "Everton", {"this competition", "Aston Villa", "Everton"}),
    ("GERMANY: Bundesliga Women", "Eintracht Frankfurt W", "Bayern Munich W", {"this competition"}),
    ("Spanish Copa de la Reina", "Sevilla", "Valencia", {"this competition", "Sevilla", "Valencia"}),
    ("Copa Libertadores U20", "Cerro Porteno U20 (Par)", "Flamengo U20", {"this competition", "Cerro Porteno U20 (Par)", "Flamengo U20"})])
def test_other_kinds_never_get_the_senior_mens_ratings(PF, comp, home, away, unknown):
    r = PF.predict(dict(GAME, competition=comp, home=home, away=away), ALL)
    assert not any(served(r).values()) and PF.joint(dict(GAME, competition=comp, home=home, away=away)) is None
    assert {m[11:] for m in r[0]["info_missing"] if m.startswith("history of ")} == unknown


def test_no_side_or_competition_is_matched_across_kinds(PF):
    F, info = PF.finder()
    kind = {t["key"]: info["keys"].get(t["key"], "men") for t in F.teams}
    known = {k for k in ("Arsenal", "Barcelona", "Real Madrid", "Benfica", "Ajax", "Porto", "Bayern Munich", "Lyon", "Sporting CP", "Valencia")}
    found = 0
    for nm in known:
        for form, k in (("{}", "men"), ("{} W", "women"), ("{} Women", "women"), ("{} U19", "u19"), ("{} U21", "u21"), ("{} B", "reserve"), ("{} II", "reserve")):
            i, _, got = F.side(form.format(nm), None, None, None)
            assert got == k and (i is None or kind[F.teams[i]["key"]] == k), form.format(nm)
            found += i is not None
    assert found > len(known)
    for c, (k, _) in F.comps.items():
        assert F.competition(c)[0] == c                                                             # a stored name finds itself
        for mark, other in ((" Women", "women"), (" U19", "u19"), (" U21", "u21"), (" Reserves", "reserve")):
            hit = F.competition(c + mark)[0]
            assert hit is None or F.comps[hit][0] == PF.K.of_competition(c + mark) != "men", c + mark


@pytest.mark.parametrize("text,stored", [
    ("English League Championship", "EFL Championship"), ("Spanish LALIGA 2", "Segunda Division"), ("GERMANY: 2. Bundesliga", "2. Bundesliga"),
    ("SCOTLAND: League One", "Scottish League One"), ("English League One", "EFL League One"), ("GHANA: Premier League", "Ghana top tier"),
    ("UGANDA: Premier League", "Uganda Premier League"), ("INDONESIA: Super League", "Indonesia top tier"), ("SERBIA: Super Liga", "Serbia top tier"),
    ("MEXICO: Liga MX Women", "Liga MX Femenil"), ("Club Friendly", "Men's club friendly"), ("BRAZIL: Serie C", None), ("ITALY: Serie C - Group A", None),
    ("GREECE: Super League 2", None), ("BELGIUM: Challenger Pro League", None), ("GERMANY: 3. Liga", "3. Liga"), ("GERMANY: Regionalliga Bayern", None), ("GERMANY: Bundesliga Women", None),
    ("French Premi\u00e8re Ligue", None), ("ENGLAND: National League North", None), ("PORTUGAL: Liga Portugal 2", None)])
def test_competition_names(PF, text, stored):
    assert PF.finder()[0].competition(text)[0] == (stored and "Soccer/" + stored)


@pytest.mark.parametrize("name,comp,kind", [
    ("Arsenal", "Premier League", "men"), ("Arsenal", "ENGLAND: Premier League 2", "u21"), ("Benfica B (Por)", "", "reserve"), ("Jong Ajax", "", "reserve"),
    ("Willem II", "Eredivisie", "men"), ("Inverness C", "", "men"), ("Puskas Academy", "", "men"), ("Eintracht Frankfurt W", "", "women"),
    ("Chelsea", "UEFA Women's Champions League", "women"), ("Cerro Porteno U20 (Par)", "", "u20"), ("Spain U20 W", "", "women u20"), ("Barcelona II", "", "reserve")])
def test_kind_of_a_side(PF, name, comp, kind):
    assert PF.K.of_side(name, comp) == kind


def test_reserve_games_inside_a_senior_history_are_flagged(PF):
    r = PF.predict(dict(GAME, competition="Lithuania I Lyga", home="Zalgiris B", away="Neptunas"), ALL)
    assert any(m.startswith("clean history of Zalgiris B (") for m in r[0]["info_missing"]) and all(served(r).values())


SPELLINGS = [("Man United", "Manchester United"), ("Nott'm Forest", "Nottingham Forest"), ("Wolves", "Wolverhampton Wanderers"),
             ("Man City", "Manchester City"), ("Newcastle", "Newcastle United"), ("Leeds", "Leeds United")]


@pytest.mark.parametrize("pair", SPELLINGS)
def test_both_spellings_of_a_club_give_the_same_p(PF, pair):
    """Through the shared date filler, whose table holds a club under one name to 15 December and another one after it."""
    from ml.boost import schedule
    got = []
    for nm in pair:
        g = schedule.fill(dict(GAME, competition="English Premier League", home=nm, away="Everton", scheduled_start="2026-12-24T15:00:00+00:00"))[0]
        h = schedule.fill(dict(GAME, competition="English Premier League", home="Everton", away=nm, scheduled_start="2026-12-24T15:00:00+00:00"))[0]
        got.append((ps(PF.predict(g, ALL)), ps(PF.predict(h, ALL))))
    assert got[0] == got[1] and None not in got[0][0]


def test_last_played_is_found_by_side_not_by_spelling(PF, monkeypatch, tmp_path):
    from datetime import date
    from ml.boost import schedule
    t = tmp_path / "t.csv"
    t.write_text("sport,competition,date,home,away,neutral\nSoccer,Soccer/Premier League,2026-12-13,Man United,Leeds,0\n"
                 "Soccer,English Premier League,2026-12-20,Manchester United,Fulham,0\nSoccer,English Women's Super League,2026-12-21,Fulham,Leeds,0\n")
    monkeypatch.setattr(schedule, "TABLE", t)
    schedule.table.cache_clear(); schedule.unclear.cache_clear(); PF._schedule.cache_clear()
    try:
        F, d = PF.finder()[0], date
        side = lambda n: F.side(n, "Soccer/Premier League", "men", "england")[0]
        f = lambda n, given: PF._last_played(n, side(n), "men", "england", d(2026, 12, 23), given)[0]
        assert f("Man United", None) == f("Manchester United", d(2026, 12, 20)) == f("Man Utd", None) == d(2026, 12, 20)  # the filler gives no date for an unclear spelling
        assert f("Leeds", None) == d(2026, 12, 13)                                       # the 21st was the women's game
        assert f("Man United", d(2026, 12, 17)) == d(2026, 12, 17)                                  # the owner's own date stays
    finally:
        monkeypatch.undo(); schedule.table.cache_clear(); schedule.unclear.cache_clear(); PF._schedule.cache_clear()


def test_a_game_is_not_its_own_previous_match(PF, monkeypatch, tmp_path):
    """Requests replayed after the game: the shared table already holds the game itself, one or two days before the day typed."""
    from ml.boost import schedule
    d = lambda n: date(2026, 12, n)
    F = PF.finder()[0]

    def last(comp, country, home, away, kick, given=(None, None)):
        i, j = (F.side(x, comp, "men", country, comp)[0] for x in (home, away))
        assert None not in (i, j)
        return PF._last_played(home, i, "men", country, kick, given[0], j), PF._last_played(away, j, "men", country, kick, given[1], i)

    a = last("Soccer/La Liga", "spain", "Rayo Vallecano", "Malaga", d(21))
    b = last("Soccer/EFL League Two", "england", "Colchester", "Fleetwood Town", d(21))
    assert [x[0] for x in a] == [d(12), d(15)] and [x[0] for x in b] == [d(15), d(17)]
    assert all(x[1] is not None and 1 <= (d(21) - x[1]).days <= 2 for x in a + b)
    assert last("Soccer/La Liga", "spain", "Rayo Vallecano", "Malaga", d(21), (a[0][1], a[1][1])) == a      # nor is the game's own date kept when it is given
    t = tmp_path / "t.csv"                                                          # somebody else the day before: that game counts
    t.write_text("sport,competition,date,home,away,neutral\nSoccer,La Liga,2026-12-20,Rayo Vallecano,Getafe,0\nSoccer,La Liga,2026-12-16,Malaga,Rayo Vallecano,0\n")
    monkeypatch.setattr(schedule, "TABLE", t)
    schedule.table.cache_clear(); schedule.unclear.cache_clear(); PF._schedule.cache_clear()
    try:
        assert last("Soccer/La Liga", "spain", "Rayo Vallecano", "Malaga", d(21)) == ((d(20), None), (d(16), None))      # and the 16th is too long ago to be this game
    finally:
        monkeypatch.undo(); schedule.table.cache_clear(); schedule.unclear.cache_clear(); PF._schedule.cache_clear()


@pytest.mark.parametrize("change,word", [
    (dict(home=""), "team names"), (dict(away=None), "team names"), (dict(home=7), "team names"), (dict(away="Arsenal"), "same team"),
    (dict(scheduled_start="next Tuesday"), "scheduled_start"), (dict(scheduled_start="2026-12-05T15:00:00Z"), "is before the training cutoff"), (dict(scheduled_start="2026-12-21T12:59:00Z"), "is before the training cutoff"),
    (dict(home_last_played="2026-12-22"), "not before kick-off"), (dict(away_last_played="2026-12-25"), "not before kick-off"),
    (dict(home_last_played="yesterday"), "not an ISO date")])
def test_bad_games_are_refused(PF, change, word):
    g = dict(GAME, **change)
    r = PF.predict(g, ALL)
    assert len(r) == len(ALL)
    assert all({k: x[k] for k in REFUSED} == REFUSED and x["basis"].startswith("refused: ") and word in x["basis"] for x in r)
    assert PF.joint(g) is None


def test_as_of(PF):
    assert ps(PF.predict(GAME, ALL, as_of=after(1))) == ps(PF.predict(GAME, ALL))
    for bad in (str(STATE), "2024-03-01", "soon", ""):
        r = PF.predict(GAME, ALL, as_of=bad)
        assert all(x["p"] is None and x["basis"].startswith("refused: ") for x in r)
        assert PF.joint(GAME, as_of=bad) is None


@pytest.mark.parametrize("c", [
    dict(family="WINNER", side="HOME", line=None), dict(family="HANDICAP", side="HOME", line=-1.5), dict(family="TOTAL", side="OVER", line=None),
    dict(family="TOTAL", side="OVER", line="abc"), dict(family="TOTAL", side="OVER", line=float("nan")), dict(family="TOTAL", side="OVER", line=-1.5),
    dict(family="TOTAL", side="OVER", line=2.25), dict(family="TOTAL", side="YES", line=2.5), dict(family="TOTAL", side="OVER", line=99.5),
    dict(family="TOTAL", side="OVER", line=True), dict(family="TOTAL", side="OVER", line=2.5, endpoint="INCL_EXTRA_TIME"), dict(), "not a dict"])
def test_odd_contracts_are_refused_and_do_not_hurt_the_others(PF, c):
    good = rows_for(("TOTAL", "OVER", 2.5))
    r = PF.predict(GAME, [c] + good)
    assert r[0]["p"] is None and r[0]["basis"].startswith("refused: ")
    assert r[1]["p"] == PF.predict(GAME, good)[0]["p"]


def test_rest_is_neutral_when_the_state_is_old_and_dates_replace_it(PF):
    later = dict(GAME, scheduled_start="2026-12-29T20:00:00Z")
    r = PF.predict(later, ALL)
    assert all(PF.SCHEDULE_FLAG in x["info_missing"] for x in r)
    typical = float(PF.load()[2]["Soccer/Premier League"]["rest"])
    assert f"rest {typical:g}/{typical:g} days" in r[0]["basis"] and 5 <= typical <= 8          # not the false 14-day gap
    d = PF.predict(dict(later, home_last_played="2026-12-26", away_last_played="2026-12-22"), ALL)
    assert "rest 3/7 days" in d[0]["basis"] and all(PF.SCHEDULE_FLAG not in x["info_missing"] for x in d)
    one = PF.predict(dict(later, home_last_played="2026-12-26"), ALL)
    assert f"rest 3/{typical:g} days" in one[0]["basis"] and PF.SCHEDULE_FLAG in one[0]["info_missing"]
    assert max(abs(a - b) for a, b in zip(ps(d), ps(r))) < 0.05                                  # a small effect, by evidence
    # the day after the state ends the saved dates are still complete, so no flag and no guess
    now = PF.predict(dict(GAME, scheduled_start=after(1) + "T20:00:00Z"), ALL)
    assert PF.SCHEDULE_FLAG not in now[0]["info_missing"]


def test_a_stale_state_does_not_shrink_ratings(PF):
    """In March the frozen state is 100 days old. That is missing data, not a 100-day break of an active team."""
    a = PF.predict(dict(GAME, scheduled_start="2027-03-20T15:00:00Z"), ALL)
    assert "ratings Arsenal" in a[0]["basis"]
    r0 = PF.predict(dict(GAME, scheduled_start=after(3) + "T15:00:00Z"), ALL)[0]["basis"].split("ratings ")[1].split(";")[0]
    assert a[0]["basis"].split("ratings ")[1].split(";")[0] == r0


def _p(j, c):
    x = {"TOTAL": j["home"] + j["away"], "PERIOD": j["extra"]["fh_home"] + j["extra"]["fh_away"], "CORNERS": j["extra"].get("corners")}[c["family"]]
    k = float(c["line"])
    return float(j["w"][x > k if c["side"] == "OVER" else x < k].sum())


@pytest.mark.parametrize("g", [GAME, dict(GAME, competition="MLS", home="Inter Miami", away="LA Galaxy"),
                               dict(GAME, competition="Bundesliga", home="Bayern Munich", away="Heidenheim"),
                               dict(GAME, competition="Moon League")])
def test_joint_shape_and_agreement_with_predict(PF, g):
    j = PF.joint(g)
    assert set(j) == {"home", "away", "w", "extra", "basis", "note"}
    arrays = [j["home"], j["away"], j["w"], *j["extra"].values()]
    n = len(j["w"])
    assert n <= 20_000 and all(isinstance(a, np.ndarray) and a.shape == (n,) for a in arrays)
    assert abs(j["w"].sum() - 1) < 1e-9 and (j["w"] >= 0).all()
    assert (j["extra"]["fh_home"] <= j["home"]).all() and (j["extra"]["fh_away"] <= j["away"]).all() and (j["extra"]["fh_away"] >= 0).all()
    for c, r in zip(ALL, PF.predict(g, ALL)):
        if r["p"] is None:
            assert c["family"] == "CORNERS" and "corners" not in j["extra"]
            continue
        assert abs(_p(j, c) - r["p"]) < 0.005, (c, _p(j, c), r["p"])          # the brief asks for 0.02


def _margin(j):
    return float((j["w"] * (j["home"] - j["away"])).sum())


def test_altitude_moves_only_the_split(PF, monkeypatch):
    c = "Bolivia Division Profesional"
    up = dict(GAME, competition=c, home="Always Ready", away="Oriente Petrolero")
    flat = dict(GAME, competition=c, home="Oriente Petrolero", away="Royal Pari")          # two clubs of one city
    mean = PF.load()[0]["altitude_mean"]["Soccer/" + c]
    assert 0.1 < mean < 0.6
    copa = dict(GAME, competition="Copa Libertadores", home="Always Ready", away="Flamengo")
    want = {"up": 0.234 * 3.557 - mean, "flat": -mean, "copa": 0.234 * 3.89 - PF.load()[0]["altitude_mean"]["Soccer/Copa Libertadores"]}
    on = {k: (PF.joint(g), PF.predict(g, ALL)) for k, g in (("up", up), ("flat", flat), ("copa", copa))}
    assert "goes up 3,557 m" in on["up"][0]["note"]
    monkeypatch.setattr(PF, "altitude_shift", lambda *a: 0.0)
    for k, g in (("up", up), ("flat", flat), ("copa", copa)):
        j, p = on[k]
        j0 = PF.joint(g)
        assert _margin(j) - _margin(j0) == pytest.approx(want[k], abs=0.03)
        assert ps(PF.predict(g, ALL)) == ps(p)                                             # predict(): identical
        assert np.array_equal(j["home"] + j["away"], j0["home"] + j0["away"]) and np.allclose(j["w"], j0["w"])   # and the totals
        assert np.array_equal(j["extra"]["fh_home"] + j["extra"]["fh_away"], j0["extra"]["fh_home"] + j0["extra"]["fh_away"])
        assert np.array_equal(j["extra"]["corners"], j0["extra"]["corners"])
    monkeypatch.undo()
    for quiet in (dict(up, neutral=True), GAME, dict(copa, home="Flamengo", away="Always Ready")):
        assert "Altitude" not in PF.joint(quiet)["note"]


def test_owner_request_text_runs(PF):
    g = parse_message("""Upcoming Soccer/Football Game: Man United vs Coventry, English Premier League,
Estimated Game Time Start: 27 December 2026, 3:35 AM AEDT (can be delayed so continue the process as normal)
Price: Over 2.5 goals @ 1.95; Under 2.5 goals @ 1.87
Combined First Half Goals: Over/Under 0.5 Goals;
Combined Total Goals: Over/Under 2.5 Goals;
Combined Total Corners: Over/Under 10.5 Corners;""")
    r = PF.predict(g, contracts_for(g))
    assert len(r) == 6 and all(0.1 < x["p"] < 0.9 for x in r) and all("Premier League" in x["basis"] for x in r)


def test_nothing_later_than_the_training_cutoff_is_in_the_shipped_state(PF):
    """Owner's cutoff: 22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00Z. A game with only a date of 21 December counts only where that day was over by then."""
    from datetime import datetime, timezone
    assert PF.CUTOFF == datetime(2026, 12, 21, 13, tzinfo=timezone.utc)
    last = (date(2026, 12, 20) - date(1970, 1, 1)).days
    meta, off, comps, teams, base = PF.load()
    assert meta["state_date"] <= "2026-12-20" and base["meta"]["state_date"] <= "2026-12-20" and meta["state_day"] <= last
    assert max(int(r["last"]) for r in base["teams"]) <= last and max(v[3] for v in off.values()) <= last
    assert max(int(r["last"]) for r in comps.values()) <= last and max(int(s) for r in comps.values() for s in r["starts"].split(";") if s) <= last
    a, b = (PF.predict(dict(GAME, scheduled_start=s), ALL)[0] for s in ("2026-12-21T12:59:00+00:00", "2026-12-22T00:00:00+11:00"))
    assert a["p"] is None and "before the training cutoff" in a["basis"] and "12:00 AM AEDT (2026-12-21T13:00Z)" in a["basis"]
    assert b["p"] is not None and "results known by 22 Dec 2026, 12:00 AM AEDT (2026-12-21T13:00Z)" in b["basis"]


def test_state_reads_no_bookmaker_field():
    text = (FREE / "params/free.json").read_text().lower()
    assert not any(w in text for w in ('"price"', '"odds"', '"close"', '"market_p"'))


@pytest.mark.parametrize("comp,name,wrong", [
    ("Hungary top tier", "Honved", ""), ("Kenya top tier", "Mombasa United", ""), ("CAF Confederation Cup", "Al Ahly", ""),
    ("Men's club friendly", "FC Juárez", "jerez"), ("Myanmar top tier", "Yangon City", "yangon united"), ("Libya top tier", "Al Ittihad Misurata", "ittihad"),
    ("Sudan top tier", "Al Nasr Omdurman", "hilal omdurman"), ("Indonesia top tier", "Java United", "madura united")])
def test_an_unlike_club_is_never_used(PF, comp, name, wrong):
    """A nameless entry in the ratings used to match every unknown club, and a near spelling used to be enough."""
    F = PF.finder()[0]
    c = F.competition(comp)
    i = F.side(name, c[0], c[1], c[2], comp)[0]
    key = "" if i is None else F.teams[i]["key"].split("|", 1)[1]
    assert i is None or key and key != wrong


@pytest.mark.parametrize("comp,name,key", [
    ("Hungary top tier", "MTK Budapest", "mtk"), ("Croatia top tier", "Lok. Zagreb", "lokomotiva zagreb"), ("National League", "Kidderminster Harriers", "kidderminster"),
    ("Wales top tier", "Connahs Q.", "connahs quay"), ("English Premier League", "Man Utd", "man united")])
def test_the_same_club_spelt_another_way_is_found(PF, comp, name, key):
    F = PF.finder()[0]
    c = F.competition(comp)
    i = F.side(name, c[0], c[1], c[2], comp)[0]
    assert i is not None and F.teams[i]["key"].split("|", 1)[1] == key, i is not None and F.teams[i]["key"]


def test_little_or_old_history_is_named(PF):
    for c, h, a in (("France Cup", "Lens", "US Reipertswiller"), ("Serie A", "Juventus", "Chievo")):      # few games; last game 2021
        r = PF.predict(dict(GAME, competition=c, home=h, away=a), ALL)[0]
        assert any(x.startswith(f"recent results of {a} (") for x in r["info_missing"])
    r = PF.predict(dict(GAME, competition="Syria top tier", home="Al Jaish", away="Al Karamah"), ALL)[0]      # its seasons came in on 25 December 2026, without days
    assert not any("results of Al Jaish" in x for x in r["info_missing"]) and any("games without a known day" in x for x in r["info_missing"])


def test_the_free_model_reads_its_own_ratings_and_leaves_the_older_models_alone(PF):
    """params/base/ holds the free model's ratings and trees; ../params/ stays as best/, edge/ and improve_model/ were built on."""
    import predict as BASE
    old, own = BASE.load_params(), PF.load()[4]
    assert BASE.PARAMS == FREE.parent / "params" and own is not old
    assert own["meta"]["state_date"] == PF.load()[0]["state_date"] == str(STATE)
    assert own["meta"]["data_sha256"] != old["meta"]["data_sha256"]


def test_old_ratings_are_named(PF):
    """A league whose results stop early is still priced, but the answer says from which day its ratings are; a league with recent results says nothing."""
    comps, state = PF.load()[2], PF.load()[0]["state_day"]
    F = PF.finder()[0]
    old = [c for c, r in comps.items() if c in F.comps and r["cup"] == "0" and state - int(r["last"]) > PF.OLD_DAYS]
    assert "Soccer/Malaysia top tier" in old and "Soccer/Serbia top tier" not in old and "Soccer/Premier League" not in old and len(old) >= 21
    ask = lambda h, a, c: PF.predict(dict(home=h, away=a, competition=c, scheduled_start="2027-01-15T15:00:00Z"), [dict(family="TOTAL", side="OVER", line=2.5)])[0]
    r = ask("Selangor", "Johor Darul Takzim", "Soccer/Malaysia top tier")
    end = PF.EPOCH + PF.timedelta(days=int(comps["Soccer/Malaysia top tier"]["last"]))
    assert "old ratings" in r["basis"] and str(end) in r["basis"] and any("recent results of this competition" in x and str(end) in x for x in r["info_missing"])
    assert "old ratings" not in ask("Arsenal", "Chelsea", "Soccer/Premier League")["basis"]


def test_new_competitions_are_served_by_family(PF):
    """25 December 2026: results/new_competitions.csv decides. A reason may stand for the whole competition or for one family."""
    fam = {"TOTAL": 2.5, "PERIOD": .5, "CORNERS": 9.5}
    def served(h, a, c):
        r = PF.predict(dict(home=h, away=a, competition=c, scheduled_start="2026-12-28T15:00:00Z"), [dict(family=f, side="OVER", line=x) for f, x in fam.items()])
        assert all(x["p"] is not None or "no better than" in x["basis"] or "could not be checked" in x["basis"] for x in r)
        return [x["p"] is not None for x in r]
    assert served("Hansa Rostock", "Saarbrucken", "GERMANY: 3. Liga") == [True, False, False]
    assert served("Japan", "Ghana", "International tournament") == [True, True, False]
    assert served("Colchester", "Fleetwood", "England: EFL Trophy") == [False, True, False]
    for h, a, c in (("Forge", "Cavalry", "CANADA: Canadian Premier League"), ("Auckland FC", "South Island United", "OFC Professional League")):
        assert served(h, a, c) == [False, False, False]
    assert set(PF.load()[0]["refused"]) == set(json.loads((FREE / "results/refused.json").read_text()))
