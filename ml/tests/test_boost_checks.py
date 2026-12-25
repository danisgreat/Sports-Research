"""Faults found by the independent checks of 22 December 2026. Most of these tests fail on the code as it was before; the rest guard behaviour that was
right but had no test."""
import csv
from pathlib import Path

import numpy as np
import pytest

import ml.boost as boost
from ml.boost import kinds, pairs, predict_message, schedule
from ml.boost.context import _rest, _starters
from ml.boost.facts import _temperature_f, _toss, _wind, facts
from ml.one_chat_ops import PrepareError, contracts_for, parse_message

WHEN = "Estimated Game Time Start: 27 December 2026, 5:00 PM AEDT\n"


def ask(sport, home, away, competition, lines, when=WHEN, info=""):
    return f"Upcoming {sport} Game: {home} vs {away}, {competition},\n{when}{info}{lines}"


def lines(sport, text):
    return contracts_for(parse_message(ask(sport, "Alpha", "Beta", "League", text)))


# ---------------------------------------------------------------- reading the request
@pytest.mark.parametrize("sport,line", [
    ("Basketball", "First Half Combined Total: Over/Under 110.5"), ("Basketball", "Combined Total: Over/Under 110.5 (1st half)"), ("Ice Hockey", "First Period Combined Total: Over/Under 1.5"),
    ("Baseball", "First 5 Innings Combined Total: Over/Under 4.5"), ("Tennis", "First Set Combined Total: Over/Under 9.5"), ("Soccer/Football", "Second Half Combined Total Goals: Over/Under 1.5 Goals;"),
    ("Basketball", "Combined Total: Over/Under 230,5"), ("Basketball", "Combined Total: Over/Under -230.5")])
def test_a_part_of_a_game_or_a_broken_number_is_refused(sport, line):
    with pytest.raises(PrepareError):
        lines(sport, line)


@pytest.mark.parametrize("sport,line", [("Basketball", "Combined Total: Over/Under 230.5 Points (including overtime)"), ("Tennis", "Combined Total: Over/Under 21.5 Games (best of 3 sets)"),
                                        ("Soccer/Football", "Combined First Half Goals: Over/Under 1.5 Goals;")])
def test_whole_game_lines_still_read(sport, line):
    assert len(lines(sport, line)) == 2


def test_hours_from_utc_are_read():
    g = parse_message(ask("Basketball", "A B", "C D", "NBA", "Combined Total: Over/Under 230.5", when="Estimated Game Time Start: 27 December 2026, 5:00 PM UTC+11\n"))
    assert g["scheduled_start"] == "2026-12-27T17:00:00+11:00"


def test_toss_names_the_side_that_really_bats():
    g = {"home": "Sydney Sixers", "away": "Perth Scorchers"}
    for text, want in {"Perth Scorchers won the toss and put Sydney Sixers in to bat": ("away", "bowl"), "Perth Scorchers won the toss and sent the Sixers in to bat": ("away", "bowl"),
                       "Perth Scorchers won the toss, Sixers batting first": ("away", "bowl"), "Sixers won the toss and elected to bat": ("home", "bat"), "Perth won the toss": (None, None)}.items():
        assert _toss(text, g) == want, text


def test_weather_words_that_only_look_like_wind_or_temperature():
    assert _wind("wind 15 mph out of the north")[1] is None and _wind("15 km/h in the evening")[1] is None and _wind("wind blowing out at 25 km/h") == (15.5, "out")
    assert _temperature_f("10-12C") == 51.8 and _temperature_f("60-75F") == 67.5 and _temperature_f("24 degrees") is None


def test_rest_pitchers_and_close_to_a_return():
    g = {"home": "Boston Bruins", "away": "Colorado Avalanche"}
    assert [_rest(g, {"rest": ["Bruins back-to-back, Avalanche 1"]})[k] for k in ("home_rest_days", "away_rest_days")] == ["0", "1"]
    assert _starters(g, {"starting pitchers": ["Bruins = Gerrit Cole (RHP, 2.95 ERA); Avalanche: Garrett Crochet"]}) == {"home_starter": "Gerrit Cole", "away_starter": "Garrett Crochet"}
    assert facts(dict(g, sport="American Football", info={"out": ["Bruins: Bo Nix (close to a return)"]}))["info"]["out"]
    assert "info" not in facts(dict(g, sport="American Football", info={"out": ["Bruins: Bo Nix, close 8.5"]}))


def test_a_line_that_is_not_understood_is_reported():
    r = predict_message(ask("Basketball", "Boston Celtics", "Denver Nuggets", "NBA", "Combined Total: Over/Under 230.5", info="Rest: Celtics yesterday\n"))[0]
    assert r["unread"] == ["Rest: Celtics yesterday"]


# ---------------------------------------------------------------- the kind of game
@pytest.mark.parametrize("sport,competition,kind", [
    ("Soccer", "UWCL", "women"), ("Soccer", "Copa Catalunya Femen\u00ed", "women"), ("Soccer", "Division 1 F\u00e9minine", "women"), ("Soccer", "Liga BPI", "women"), ("Baseball", "NPB Farm League", "reserve"),
    ("Baseball", "KBO Futures League", "reserve"), ("Rugby League", "BMD Premiership", "women"), ("Rugby League", "Tarsha Gale Cup", "women under 19"), ("Rugby League", "Mal Meninga Cup", "under 18"),
    ("Rugby Union", "Pacific Four Series", "women"), ("Rugby Union", "AXA \u00c9lite 1", "women"), ("Rugby Union", "Premiership Rugby Shield", "reserve"), ("Australian Rules", "AFL National Championships", "under 18"),
    ("American Football", "NCAA JV", "reserve"), ("Basketball", "WNCAA", "women"), ("Basketball", "Euroleague Basketball Next Generation Tournament", "under 18"), ("Ice Hockey", "NHL Rookie Tournament", "reserve"),
    ("Cricket", "Syed Mushtaq Ali Trophy U23", "under 23"), ("Rugby Union", "HSBC SVNS", "other: svns"), ("Ice Hockey", "NHL Alumni Game", "other: alumni"), ("Soccer", "Esoccer Battle", "other: esoccer"),
    ("Soccer", "Premier League", ""), ("Basketball", "NCAA Division I Men", ""), ("Rugby Union", "Top 14", ""), ("Baseball", "MLB", ""), ("Ice Hockey", "RUSSIA: MHL", "")])
def test_kind_of_competition(sport, competition, kind):
    assert kinds.mark(sport, competition, "Alpha", "Beta")[1] == kind


def test_kind_from_the_sides_needs_both():
    assert kinds.mark("Cricket", "T20I", "India W", "Australia (W)") == ("T20I Women", "women")
    assert kinds.mark("Soccer", "Coupe de France", "Havant & W", "Lyon")[1] == "" and kinds.mark("Soccer", "Serie C", "Juventus U23", "Lucca")[1] == ""
    assert kinds.mark("Soccer", "Friendly", "Boca Juniors", "Young Boys")[1] == "" and kinds.mark("Baseball", "WBC", "Japan U18", "USA U18")[1] == "under 18"


def answer(sport, competition, home, away, free=True, line=None):
    text = {"Soccer": "Combined Total Goals: Over/Under 2.5 Goals;", "Cricket": f"{home} 1st Innings Runs at end of 20 overs Total: Over/Under 160.5 Runs"}.get(sport, f"{home} ML\n{away} ML")
    r = predict_message(ask({"Soccer": "Soccer/Football"}.get(sport, sport), home, away, competition, text), free=free)[0]
    return None if r["error"] else r["rows"][0]["p"]


@pytest.mark.parametrize("sport,competition,home,away", [
    ("Baseball", "NPB Farm League", "Yomiuri Giants", "Hanshin Tigers"), ("Baseball", "NCAA", "LSU", "Texas"), ("Rugby League", "Tarsha Gale Cup", "Brisbane Broncos", "Sydney Roosters"),
    ("Rugby League", "Moon League", "Penrith Panthers", "Melbourne Storm"), ("Rugby Union", "Pacific Four Series", "England", "France"), ("Rugby Union", "Moon League", "Toulouse", "Clermont"),
    ("Australian Rules", "AFL Masters", "Collingwood", "Carlton"), ("Basketball", "NBA", "Los Angeles Lakers", "Atlantis Mariners"), ("Ice Hockey", "SHL", "Frolunda", "Atlantis HC"),
    ("Cricket", "Big Bash League", "Sydney Sixers", "Atlantis Kings"), ("Cricket", "Syed Mushtaq Ali Trophy U23", "Mumbai", "Delhi"), ("Soccer", "WSL", "Arsenal Women", "Chelsea Women")])
def test_new_models_give_no_number_without_results_of_that_kind(sport, competition, home, away):
    assert answer(sport, competition, home, away) is None


def test_women_get_the_womens_results():
    assert answer("Cricket", "T20I", "India W", "Australia W") == answer("Cricket", "T20I", "India Women", "Australia Women") != answer("Cricket", "T20I", "India", "Australia")
    assert answer("Rugby League", "NRLW", "Brisbane Broncos", "Sydney Roosters") != answer("Rugby League", "NRL", "Brisbane Broncos", "Sydney Roosters")


@pytest.mark.parametrize("sport,competition,home,away", [("Rugby Union", "Women's Six Nations", "England Women", "France Women"), ("Basketball", "NCAA Women", "South Carolina", "Tennessee"),
                                                         ("Soccer", "Premier League 2", "Arsenal U21", "Chelsea U21"), ("Ice Hockey", "PWHL", "Toronto Sceptres", "Montreal Victoire")])
def test_older_models_refuse_kinds_they_do_not_keep_apart(sport, competition, home, away):
    assert answer(sport, competition, home, away, free=False) is None


def test_older_models_still_answer_the_womens_leagues_they_hold():
    assert answer("Basketball", "WNBA", "Las Vegas Aces", "New York Liberty", free=False) and answer("Rugby League", "NRLW", "Brisbane Broncos", "Sydney Roosters", free=False)


# ---------------------------------------------------------------- names
def test_older_basketball_and_soccer_names():
    B = boost.model("Basketball")
    with boost._folder(Path(B.__file__).parent):
        teams = B._state(None)[0]["main"].teams
        day = 739973
        for asked, want in {"Lakers": "Los Angeles Lakers", "LA Lakers": "Los Angeles Lakers", "Los Angeles Clippers": "LA Clippers", "Cavs": "Cleveland Cavaliers", "Sixers": "Philadelphia 76ers"}.items():
            assert B.resolve(asked, "Basketball/NBA", teams, day)[0] == want
        assert B.resolve("Duke", "Basketball/NCAA Division I Men", teams, day)[0] == "Duke Blue Devils"
    same = boost.model("Soccer").misspelt
    assert same("scotish premiership", "scottish premiership") and same("egypt premier league", "egyptian premier league")
    assert not any(same(a, b) for a, b in [("wsl", "nwsl"), ("serie b", "serie a"), ("premier league 2", "premier league"), ("ghana premier league", "uganda premier league"), ("niger premier league", "nigerian premier league")])


def test_ground_names_with_stadium_or_city():
    def p(sport, competition, home, away, venue, when):
        r = predict_message(ask(sport, home, away, competition, f"{home} ML\n{away} ML", when=when, info=f"Venue: {venue}\n" if venue else ""), free=True)[0]
        return r["rows"][0]["p"]
    when = "Estimated Game Time Start: 10 April 2027, 5:00 PM AEST\n"
    assert p("Rugby League", "NRL", "Parramatta Eels", "Brisbane Broncos", "CommBank Stadium", when) == p("Rugby League", "NRL", "Parramatta Eels", "Brisbane Broncos", "", when)
    assert p("Rugby League", "NRL", "Penrith Panthers", "Parramatta Eels", "CommBank Stadium", when) < p("Rugby League", "NRL", "Penrith Panthers", "Parramatta Eels", "", when)
    assert p("Australian Rules", "AFL", "Brisbane Lions", "Collingwood", "The Gabba, Brisbane", when) == p("Australian Rules", "AFL", "Brisbane Lions", "Collingwood", "Gabba", when)


def test_fifty_over_games():
    text = lambda info: ask("Cricket", "India", "New Zealand", "International Series", "India 1st Innings Runs at end of 10 overs Total: Over/Under 55.5 Runs", info=info)  # noqa: E731
    for free in (True, False):
        t20, odi = (predict_message(text(i), free=free)[0] for i in ("", "Format: 50 overs\n"))
        assert t20["rows"][0]["p"] > 0.9 > 0.7 > odi["rows"][0]["p"]
        assert any("format" in m for m in t20["rows"][0]["info_missing"]) and not any("format" in m for m in odi["rows"][0]["info_missing"])


# ---------------------------------------------------------------- dates and last games
def test_league_zones():
    z = lambda sport, comp: schedule.local_start(dict(sport=sport, competition=comp, scheduled_start="2026-12-23T00:00:00+00:00"))[-6:]  # noqa: E731
    assert {z("Basketball", c) for c in ("NBA", "NCAAB", "College Basketball")} | {z("American Football", "NCAAF"), z("Ice Hockey", "National Hockey League")} == {"-05:00"}
    assert z("American Football", "Bowl Season") == "-05:00" and z("Australian Rules", "Premiership") == "+11:00"           # one country, whatever the name
    assert z("Basketball", "Germany BBL") == "+00:00" and z("Cricket", "BBL") == z("Australian Rules", "AFL") == "+11:00"


@pytest.fixture
def table(tmp_path, monkeypatch):
    monkeypatch.setattr(schedule, "TABLE", tmp_path / "s.csv")

    def make(*rows):
        raw = tmp_path / "in.csv"
        with open(raw, "w", newline="") as fh:
            w = csv.writer(fh); w.writerow(schedule.FIELDS); w.writerows(rows)
        return schedule.add([raw])
    yield make
    schedule.table.cache_clear(); schedule.unclear.cache_clear()


def test_table_keeps_men_and_women_apart_and_reads_short_cities(table):
    assert table(("Soccer", "Premier League", "2026-12-20", "Arsenal", "Chelsea", 0), ("Soccer", "WSL", "2026-12-20", "Arsenal", "Chelsea", 0),
                 ("Basketball", "NBA", "2026-12-20", "San Antonio Spurs", "Toronto Raptors", 0), ("Basketball", "NBA G League", "2026-12-21", "Raptors 905", "Austin Spurs", 0)) == 4
    last = lambda n: [r[0].isoformat() for r in schedule.team_rows("Basketball", n, "NBA")]  # noqa: E731
    assert last("SA Spurs") == last("TOR Raptors") == ["2026-12-20"]
    assert last("Spurs") == last("Raptors") == []                                            # fits two teams: not known


def test_as_of_hides_later_games_and_a_due_side_is_not_called_rested(table):
    table(("American Football", "NFL", "2026-12-13", "Kansas City Chiefs", "Denver Broncos", 0), ("American Football", "NFL", "2026-12-20", "Denver Broncos", "Las Vegas Raiders", 0),
          ("Basketball", "NBA", "2026-12-18", "Boston Celtics", "Utah Jazz", 0), ("Basketball", "NBA", "2026-12-20", "Boston Celtics", "Utah Jazz", 0))
    g = dict(sport="American Football", competition="NFL", home="Kansas City Chiefs", away="Denver Broncos", scheduled_start="2026-12-23T20:00:00-05:00")
    out = schedule.fill(g)[0]
    assert "home_last_played" not in out and out["away_last_played"] == "2026-12-20"
    g = dict(sport="Basketball", competition="NBA", home="Boston Celtics", away="Utah Jazz", scheduled_start="2026-12-21T20:00:00-05:00")
    assert schedule.fill(g)[0]["home_last_played"] == "2026-12-20" and schedule.fill(g, "2026-12-19")[0].get("home_last_played") in (None, "2026-12-18")


# ---------------------------------------------------------------- two-pick chances
GAME = {"sport": "Basketball", "home": "A", "away": "B"}


def small(seed=0, n=4000):
    rng = np.random.default_rng(seed)
    m, t = rng.normal(3, 12, n).round(), rng.normal(230, 18, n).round()
    h = np.round((t + m) / 2)
    return {"home": h, "away": t - h, "w": np.full(n, 1 / n), "extra": {}}


def rows_for(joint, *specs):
    out = []
    for i, (family, side, line) in enumerate(specs):
        r = {"label": f"L{i}", "family": family, "side": side, "line": line, "period": "FULL_GAME"}
        win, push = pairs.win_push(r, GAME, pairs.measure(r, GAME, joint)[1])
        out.append({**r, "p": float(joint["w"] @ win), "p_push": float(joint["w"] @ push)})
    return out


def test_correction_leaves_the_push_out():
    assert pairs.corrected(0.40, "TOTAL", push=0.20) == pytest.approx(0.40)                   # 50% when there is no push: nothing to pull back
    assert pairs.corrected(0.60, "TOTAL", push=0.20) == pytest.approx(0.8 * float(pairs.shrink(0.75)))
    j = small()
    best = pairs.best_pair(GAME, rows_for(j, ("TOTAL", "OVER", 230), ("HANDICAP", "HOME", -3)), j)[0]
    assert best["record_either"] <= best["p_either"] + 0.01


def test_pairs_need_two_measures_and_the_best_comes_first():
    j = small()
    settled = dict(j, extra={"home_win": (j["home"] > j["away"]).astype(float)})             # sports with extra time send the winner separately
    for x in (j, settled):
        assert pairs.best_pair(GAME, rows_for(x, ("WINNER", "HOME", 0), ("HANDICAP", "HOME", 4.5)), x) == []
    out = pairs.best_pair(GAME, rows_for(j, ("HANDICAP", "AWAY", 3.5), ("TOTAL", "OVER", 215.5), ("TOTAL", "OVER", 240.5)), j, count=9)
    assert [x["record_either"] for x in out] == sorted((x["record_either"] for x in out), reverse=True) and out[0]["second"] == ["L1", "OVER"]
    assert all(x["record_range"][0] <= x["record_either"] <= x["record_range"][1] and 0.6 < x["coin_flip_either"] < 0.9 for x in out)


def test_away_handicap_sign():
    win, _ = pairs.win_push({"family": "HANDICAP", "side": "AWAY", "line": 3.5}, GAME, np.array([3, 4, -10]))
    assert win.tolist() == [True, False, True]                                               # +3.5 for the away side still wins when the home side wins by 3


def test_a_replay_is_told_the_date(monkeypatch):
    seen = {}
    mod = boost.model("Basketball", "free")

    def spy(game, contracts, as_of=None):
        seen["as_of"] = as_of
        return [dict(c, p=None) for c in contracts]
    monkeypatch.setattr(mod, "predict", spy)
    monkeypatch.setattr(mod, "joint", lambda *a, **k: None)
    text = ask("Basketball", "Boston Celtics", "Denver Nuggets", "NBA", "Combined Total: Over/Under 230.5")
    for when, as_of, want in (("27 December 2026", None, None), ("27 December 2026", "2026-12-01", "2026-12-01"), ("2 December 2026", None, "2026-12-02")):
        predict_message(text.replace("27 December 2026, 5:00 PM", f"{when}, 5:00 PM"), as_of, free=True)
        assert seen["as_of"] == want
