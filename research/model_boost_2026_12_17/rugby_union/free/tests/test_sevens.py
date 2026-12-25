"""Which competitions are read as sevens, women's sevens, the host, and that sevens keep the settings of before 23 December 2026 with ratings of the completed table. Run: python tests/test_sevens.py, or with pytest."""
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_free as T  # noqa: E402

M = T.M
CS = T.both([-14.5, -7, 0, 3.5, 17.5], [28.5, 41, 55])
START = "2027-01-23T10:00:00+00:00"
SEVENS = ("Olympic Sevens", "OLYMPIC GAMES", "Olympics: Men", "Hong Kong Sevens", "World Rugby Sevens Series", "HSBC SVNS Cape Town", "SVNS International", "World Cup 7's", "Rugby World Cup Sevens", "Tests 7s", "Rugby 7 World Series",
          "FRANCE: SuperSevens", "Super Sevens", "Commonwealth Games Sevens")
FIFTEENS = ("Tests", "Rugby World Cup", "Nations Championship, round 7", "International, 7 November", "Autumn Internationals 2026-27", "Super Rugby", "Top 14 - Round 7", "ENGLAND: Premiership", "Premiership week 7, Saturday", "FRANCE: Pro D2",
            "Six Nations", "The Rugby Championship", "NPC", "Currie Cup", "JAPAN: League One", "Major League Rugby", "Champions Cup, Stade Olympique")


def game(c, h, a, **k):
    return dict(sport="Rugby Union", competition=c, home=h, away=a, scheduled_start=START, **k)


def test_route():
    for c in SEVENS:
        assert M._competition(c)[0] == "7s", c
    for c in FIFTEENS:
        lane, comp = M._competition(c)
        assert lane == "15s" and comp, c
    return f"{len(SEVENS)} sevens names, {len(FIFTEENS)} fifteens names"


def test_men_are_priced_and_the_text_says_sevens():
    for c, h, a in (("Olympic Sevens", "Fiji", "New Zealand"), ("HSBC SVNS Cape Town", "South Africa", "Fiji"), ("FRANCE: SuperSevens", "Racing 92", "Monaco")):
        r = M.predict(game(c, h, a), CS)
        assert all(0 < x["p"] < 1 for x in r), r[0]["basis"]
        assert "read as sevens" in r[0]["basis"] and "settings from before the retrain" in r[0]["basis"], r[0]["basis"]
    f = M.predict(game("Tests", "Fiji", "New Zealand"), CS)
    assert "sevens" not in f[0]["basis"] and f[0]["p"] != M.predict(game("Olympic Sevens", "Fiji", "New Zealand"), CS)[0]["p"]


def test_women_have_ratings_of_their_own():
    for c, h, a in (("Women's Olympic Sevens", "Fiji", "New Zealand"), ("HSBC SVNS Women", "Australia", "France"), ("Olympic Sevens", "France W", "Canada W")):
        r = M.predict(game(c, h, a), CS)
        assert all(0 < x["p"] < 1 for x in r) and "Women" in r[0]["basis"] and "never against bookmakers" in r[0]["basis"], (c, r[0]["basis"])
        men = M.predict(game(re.sub("Women('s)? ?", "", c), h.replace(" W", ""), a.replace(" W", "")), CS)
        assert men[0]["p"] != r[0]["p"]
    P, S = M._state(None, "7s")
    assert not [e for e in S["engines"].values() for k in e["att"] if not k.startswith(("7s:", "7sw:"))]


def test_only_the_host_has_a_home_edge():
    """The host gets the edge on whichever side it is typed; elsewhere the order moves the margin by a fraction of a point."""
    mean = lambda c, h, a, **k: M.predict(game(c, h, a, **k), CS)[0]["mean"]  # noqa: E731
    cape, none = mean("HSBC SVNS Cape Town", "South Africa", "Fiji"), mean("HSBC SVNS Dubai", "South Africa", "Fiji")
    assert cape > none and abs(cape + mean("HSBC SVNS Cape Town", "Fiji", "South Africa")) < 1e-6 and abs(none + mean("HSBC SVNS Dubai", "Fiji", "South Africa")) < 0.3      # the fitted spread is not quite symmetric: 0.18 points here
    assert mean("HSBC SVNS Cape Town", "South Africa", "Fiji", neutral=True) == none
    return f"South Africa v Fiji: Cape Town {cape:+.1f}, Dubai {none:+.1f}"


def test_unclear_cases_are_refused():
    for c, h, a in (("Women's Olympic Sevens", "Fiji", "Zzyzx"), ("HSBC SVNS", "Australia W", "France"), ("Olympic Sevens", "France W", "Kenya W"), ("Tests", "Fiji 7s", "Kenya 7s"), ("Top 14", "Lyon 7s", "Clermont"),
                    ("Dubai Invitational", "Fiji", "New Zealand")):
        r = M.predict(game(c, h, a), CS)
        assert all(x["p"] is None and x["basis"].startswith("refused") for x in r), (c, r[0]["basis"])


def test_sevens_use_the_earlier_settings_and_only_sevens_results():
    P, S = M._state(None, "7s")
    old, new = M.settings(True), M.settings()
    assert P["engines"] == old["engines"] != new["engines"] and M._state(None)[0]["engines"] == new["engines"]
    assert set(S["teams"]) and all(k.startswith(("7s:", "7sw:")) for k in S["teams"])
    h = M._part("sevens")
    n = h.home_key.value_counts().add(h.away_key.value_counts(), fill_value=0)
    assert {k: int(v) for k, v in n.items()} == S["engines"]["margin"]["ngames"]
    assert h.date.max() == "2026-12-06"                                   # the last stored sevens game: nothing newer is known
    return f"{len(h)} sevens games"


if __name__ == "__main__":
    n = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            print("ok", k, f() or "", flush=True)
            n += 1
    print(n, "checks passed")
