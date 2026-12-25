"""Checks of the bookmaker-free baseball model. Run from the project root (the folder holding ml/):
    python -m pytest -q research/model_boost_2026_12_17/baseball/free/tests/test_free.py     (or run the file directly)"""
import copy
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT))
from ml import boost  # noqa: E402

FREE = boost.MODELS / "baseball" / "free"
MOD = boost.model("Baseball", "free")


def call(fn, *a, **k):
    with boost._folder(FREE):
        return getattr(MOD, fn)(*a, **k)


MLB = {"sport": "Baseball", "competition": "MLB", "home": "New York Yankees", "away": "Boston Red Sox",
       "scheduled_start": "2027-04-05T19:05:00-04:00", "home_starter": "Gerrit Cole", "away_starter": "Garrett Crochet"}
WIN = {"sport": "Baseball", "competition": "Liga de Beisbol Dominicano", "home": "Tigres del Licey", "away": "Aguilas Cibaenas",
       "scheduled_start": "2026-12-27T19:30:00-04:00"}
ABL = {"sport": "Baseball", "competition": "Australian Baseball League", "home": "Sydney Blue Sox", "away": "Perth Heat",
       "scheduled_start": "2026-12-28T18:00:00+11:00"}
GAMES = [MLB, WIN, ABL, {**WIN, "competition": "Liga Mexicana del Pacifico", "home": "Tomateros de Culiacan", "away": "Venados de Mazatlan"},
         {**WIN, "competition": "Venezuela LVBP", "home": "Leones del Caracas", "away": "Navegantes del Magallanes"},
         {**MLB, "competition": "KBO League", "home": "LG Twins", "away": "Doosan Bears", "home_starter": None, "away_starter": None},
         {**MLB, "competition": "NPB", "home": "Hanshin Tigers", "away": "Yomiuri Giants"},
         {**MLB, "competition": "Triple-A", "home": "Durham Bulls", "away": "Charlotte Knights"}]


def c(fam, side, line=None):
    return dict(family=fam, side=side, line="" if line is None else str(line), period="FT", endpoint="FINAL")


ALL = [c("WINNER", "HOME"), c("WINNER", "AWAY"), c("HANDICAP", "HOME", -1.5), c("HANDICAP", "AWAY", 1.5), c("TOTAL", "OVER", 8.5), c("TOTAL", "UNDER", 8.5),
       c("TOTAL", "OVER", 9)]


def ps(g, rows=ALL, **k):
    return [r["p"] for r in call("predict", g, rows, **k)]


def test_market_and_text_never_move_p():
    for g in GAMES[:3]:
        base = ps(g)
        assert all(p is not None for p in base)
        noisy = dict(g, price="1.91", odds={"home": 1.5}, opener=7.5, closer=11.5, opening_line=6.5, closing_line=12.5, spread=-1.5, market_p=0.9,
                     market_total=12, notes="Over 8.5 @ 1.20", info={"price": ["Over 8.5 @ 1.05; Under 8.5 @ 12.0"], "opening": ["Over 7.0 @ 1.91"],
                                                                "close": ["Over 11.5"], "weather": ["35C, wind 40 km/h out to centre"], "notes": ["x"]})
        assert ps(noisy, [dict(r, price="1.5", odds="2.7", opener="7.5", closer="12.5", market_p=0.99) for r in ALL]) == base


def test_line_moves_p_monotonically():
    for g in GAMES:
        L = [x + 0.5 for x in range(2, 20)]
        o, u = ps(g, [c("TOTAL", "OVER", x) for x in L]), ps(g, [c("TOTAL", "UNDER", x) for x in L])
        h = ps(g, [c("HANDICAP", "HOME", x) for x in np.arange(-8.5, 9)])
        assert all(np.diff(o) < 0) and all(np.diff(u) > 0)
        k = np.delete(np.diff(h), 8)                       # -0.5 and +0.5 are the same bet where a game cannot end level
        assert all(k > 0) and np.diff(h)[8] > -1e-9


def test_sides_and_push_sum_to_one():
    for g in GAMES:
        for fam, a, b, la, lb in [("WINNER", "HOME", "AWAY", None, None)] + [("HANDICAP", "HOME", "AWAY", x, -x) for x in (-2, -1.5, 1, 1.5)] + \
                                 [("TOTAL", "OVER", "UNDER", x, x) for x in (7, 8.5, 9)]:
            x, y = call("predict", g, [c(fam, a, la), c(fam, b, lb)])
            assert abs(x["p"] + y["p"] + x["p_push"] - 1) < 1e-6 and abs(x["p_push"] - y["p_push"]) < 1e-12


def test_starters_and_schedule():
    a = call("predict", MLB, ALL)
    b = call("predict", {**MLB, "home_starter": None}, ALL)
    assert a[0]["p"] != b[0]["p"] and any("home starter" in m for m in b[0]["info_missing"])
    x = call("predict", {**MLB, "home_starter": "Zyx Unknownman"}, ALL)
    assert abs(x[0]["p"] - b[0]["p"]) < 1e-12 and any("Unknownman" in m for m in x[0]["info_missing"])
    assert any("home_starter_last_start" in m for m in a[0]["info_missing"]) and any("results since" in m for m in a[0]["info_missing"])
    s = call("predict", {**MLB, "home_starter_last_start": "2027-03-31", "away_starter_last_start": "2027-03-22"}, ALL)
    assert not any("last_start" in m for m in s[0]["info_missing"]) and s[0]["p"] != a[0]["p"]
    t = call("predict", {**WIN, "home_last_played": "2026-12-26", "away_last_played": "2026-12-26"}, ALL)
    assert t[0]["p"] == ps(WIN)[0] and "last played 2026-12-26" in t[0]["basis"]
    for k, v in (("home_last_played", "2026-12-27"), ("away_last_played", "soon")):
        assert ps({**WIN, k: v}) == [None] * len(ALL)
    assert ps({**MLB, "home_starter_last_start": "2027-04-05"}) == [None] * len(ALL)


def test_weather_and_innings_are_structured_only():
    hot, cold = ps({**MLB, "temp_f": 95, "wind_out_mph": 15}, [ALL[4]])[0], ps({**MLB, "temp_c": 4, "wind_in_mph": 15}, [ALL[4]])[0]
    assert hot > ps(MLB, [ALL[4]])[0] > cold
    seven = call("predict", {**ABL, "doubleheader": True}, [ALL[4]])[0]
    nine = call("predict", ABL, [ALL[4]])[0]
    assert seven["p"] < nine["p"] - 0.1 and any("scheduled innings" in m for m in nine["info_missing"])
    assert abs(seven["p"] - ps({**ABL, "scheduled_innings": 7}, [ALL[4]])[0]) < 1e-12


def test_odd_input_is_refused():
    for odd, word in (({**MLB, "home": "Nowhere Rovers"}, "history of Nowhere"), ({**MLB, "competition": "Some Beer League", "home": "Alphas", "away": "Betas"}, "competition history")):
        r = call("predict", odd, ALL)                      # no results on file: no number, and the reason is named
        assert all(x["p"] is None and any(word in m for m in x["info_missing"]) for x in r) and call("joint", odd) is None
    assert all(p is not None for p in ps(MLB, as_of="2025-06-01")) and "ratings through 2024-12-31" in call("predict", MLB, ALL, as_of="2025-06-01")[0]["basis"]
    assert ps(MLB, as_of="2019-06-01") == [None] * len(ALL) and ps(MLB, as_of="soon") == [None] * len(ALL)
    assert ps({**MLB, "scheduled_start": "whenever"}) == [None] * len(ALL) and ps({**MLB, "home": ""}) == [None] * len(ALL)
    assert ps({**MLB, "away": "New York Yankees"}) == [None] * len(ALL)
    for bad in (c("TOTAL", "OVER", "abc"), c("TOTAL", "OVER"), c("TOTAL", "HOME", 8.5), c("CORNERS", "OVER", 8.5), c("TOTAL", "OVER", 8.25), c("HANDICAP", "HOME", "nan")):
        x = call("predict", MLB, [bad])[0]
        assert x["p"] is None and x["basis"].startswith("refused")
    assert call("joint", {**MLB, "scheduled_start": "whenever"}) is None


def test_joint_agrees_with_predict():
    worst = 0.0
    for g in GAMES:
        J = call("joint", g)
        w, m, t = J["w"], J["home"] - J["away"], J["home"] + J["away"]
        assert abs(w.sum() - 1) < 1e-9 and len(w) <= 20000 and len(m) == len(w)
        jobs = [(c("WINNER", "HOME"), m > 0)] + [(c("HANDICAP", "HOME", x), m + x > 0) for x in (-2.5, -1.5, 1.5, 2.5)] + \
               [(c("TOTAL", "OVER", x), t > x) for x in (6.5, 7.5, 8.5, 9.5, 10.5)]
        for r, ev in zip(call("predict", g, [j[0] for j in jobs]), jobs):
            worst = max(worst, abs(r["p"] - float(w[ev[1]].sum())))
    print("largest gap joint against predict", round(worst, 5))
    assert worst < 0.02


def test_input_not_changed():
    g, r = copy.deepcopy(MLB), copy.deepcopy(ALL)
    call("predict", g, r)
    assert g == MLB and r == ALL


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
