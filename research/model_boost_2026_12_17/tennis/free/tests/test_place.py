"""The facts of the place (place_free.py): read from names, faded, never from later results, and harmless when the place is unknown."""
import math
import sys
from pathlib import Path

import pytest

FREE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(FREE), str(FREE.parent)]
import place_free as L  # noqa: E402
import predict_free as P  # noqa: E402

BASE = [dict(key="V|M|monastir|Hard", day="100", w="60", s1="30", s2="6", s3="-3"), dict(key="V|M|monte carlo|Clay", day="100", w="9", s1="1", s2="0", s3="0"),
        dict(key="V|M|carlo|Clay", day="100", w="99", s1="1", s2="0", s3="0"), dict(key="R|M|x a|M|monastir|Hard", day="100", w="4", s1="0.8", s2="", s3="")]
EVENTS = [dict(known="106", day="105", a="M|y b", b="M|x a", place="M|monastir|Hard", res="0.1", dg="1", dt="0", ds="0")]
HOME = {"V|monastir": "TUN", "M|x a": "TUN", "M|y b": "ITA"}


def test_place_is_read_from_the_competition_text():
    s = L.Places(L.parse(BASE, [], HOME), 100)
    assert s.find("M25 Monastir - Final", "M") == "monastir" and s.find("ATP Monte-Carlo Masters", "M") == "monte carlo"
    assert L.Places(L.parse([dict(BASE[0], key="V|M|us|Hard")], [], {}), 100).find("US Open - Quarterfinal", "M") == "us"
    assert s.find("M15 Nowhere 3", "M") == "" and s.find("M25 Monastir 47", "W") in ("", "monastir")
    x, name = s.facts("M15 Nowhere 3", "M", "Hard", "ITF", "M|x a", "M|y b", 101)
    assert name == "" and set(x.values()) == {0.0}


def test_a_tour_name_is_not_a_town():
    """An old event listed as just "ATP" must not take the place of the town in "ATP Brussels"."""
    rows = [dict(BASE[0], key=f"V|M|{n}|Hard", w=w) for n, w in (("atp", "900"), ("atp finals", "300"), ("brussels", "20"))]
    s = L.Places(L.parse(rows, [], {}), 100)
    assert s.find("ATP Brussels", "M", "Hard") == "brussels" and s.find("ATP Finals", "M", "Hard") == "atp finals"
    assert s.find("ATP Nowhere", "M", "Hard") == "" and s.find("ATP Brussels Finals", "M") == "brussels"


def test_facts_fade_and_use_no_later_result():
    before, after = (L.Places(L.parse(BASE, EVENTS, HOME), d).facts("M25 Monastir", "M", "Hard", "ITF", "M|x a", "M|y b", 110)[0] for d in (105, 106))
    a = math.exp(-10 / 730)
    assert before["v_gps"] == pytest.approx(30 * a / (60 * a + 30)) and before["home"] == 1 and before["rec"] > 0
    assert after["v_gps"] > before["v_gps"] and after["rec"] < before["rec"]        # x a lost the later match
    swap = L.Places(L.parse(BASE, EVENTS, HOME), 106).facts("M25 Monastir", "M", "Hard", "ITF", "M|y b", "M|x a", 110)[0]
    assert swap["rec"] == -after["rec"] and swap["home"] == -after["home"] and swap["v_gps"] == after["v_gps"]


def test_same_sums_as_the_training_code():
    V = pytest.importorskip("derived")
    s, q = V.Sums(3, *L.PLACE), {}
    for day, v in ((10, (1., 0., 2.)), (40, (0., 1., 0.)), (25, (3., 1., 1.)), (900, (1., 1., 1.))):
        s.add("k", day, *v)
        L.add(q, "k", day, L.PLACE[0], v)
    assert L.read(q, "k", 1000, *L.PLACE, 3) == pytest.approx(s.read("k", 1000), abs=1e-12)


def test_served_forecast_names_the_place_and_ignores_prices():
    if "place" not in P.params()["spec"]:
        pytest.skip("the served design has no place facts")
    g = dict(competition="M25 Monastir - Final", home="Lorenzo Carboni", away="Cesar Bouchelaghem", scheduled_start="2026-12-20T20:00:00+11:00")
    c = [dict(family="WINNER", side="HOME"), dict(family="TOTAL", side="OVER", line=22.5)]
    r = P.predict(g, c)
    assert "place monastir" in r[0]["basis"] and [x["p"] for x in P.predict(dict(g, odds=1.5), c)] == [x["p"] for x in r]
    r = P.predict(dict(g, competition="M25 Nowhereville", surface="Hard"), c)
    assert r[0]["p"] is not None and "place not recognised" in r[0]["basis"]
