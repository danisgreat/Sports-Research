import pytest

from ml.boost.facts import facts


def game(sport, **info):
    return {"sport": sport, "home": "Sydney Sixers", "away": "Perth Scorchers", "info": {k.replace("_", " "): [v] for k, v in info.items()}}


def test_cricket_batting_order_from_either_line():
    assert facts(game("Cricket", batting_first="Perth Scorchers"))["batting_first"] == "away"
    f = facts(game("Cricket", toss="Sydney Sixers won the toss and chose to bowl"))
    assert (f["toss_winner"], f["toss_decision"]) == ("home", "bowl")
    assert "batting_first" not in facts(game("Cricket", batting_first="Hobart Hurricanes"))


@pytest.mark.parametrize("text,temp,key,mph", [("12C, wind 15 km/h out to centre", 53.6, "wind_out_mph", 9.3), ("75.5F, 10 mph in from left", 75.5, "wind_in_mph", 10.0)])
def test_baseball_weather(text, temp, key, mph):
    f = facts(game("Baseball", weather=text))
    assert (f["temp_f"], f[key]) == (temp, mph) and "scheduled_innings" not in f


def test_baseball_format_and_roof():
    f = facts(game("Baseball", format="doubleheader game 2, 7 innings", venue="Rogers Centre, roof closed"))
    assert (f["scheduled_innings"], f["doubleheader"], f["roof_closed"]) == (7, True, True)


def test_prices_never_pass():
    g = game("American Football", qb="Sixers = A. Player; Scorchers = B. Player", out="Sixers: none @ 1.95", weather="Over 8.5 @ 1.95", price="x @ 1.9", close="Over 9", notes="secret", opening="1.9", book="Pinnacle")
    assert facts(g) == {"info": {"qb": ["Sixers = A. Player; Scorchers = B. Player"]}}
    assert facts(game("Cricket", batting_first="Perth Scorchers @ 1.80")) == {}


def test_tennis_ranking_and_recent_matches():
    g = {"sport": "Tennis", "home": "Jannik Sinner", "away": "Daniil Medvedev", "info": {"ranking": ["Jannik Sinner 1; Daniil Medvedev = 12"], "recent matches": ["Jannik Sinner 0; Daniil Medvedev 5"]}}
    assert facts(g) == {"home_rank": 1, "away_rank": 12, "home_matches_7d": 0, "away_matches_7d": 5}
    g["info"] = {"ranking": ["Jannik Sinner 1.85; Daniil Medvedev @ 2.10; Someone Else 4"], "recent matches": ["Jannik Sinner 40"]}
    assert facts(g) == {}
