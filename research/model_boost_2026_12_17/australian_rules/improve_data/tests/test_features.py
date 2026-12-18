"""Tests for improve_data/features.py (pure functions, committed state only; no private files needed)."""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import features as F  # noqa: E402

GAME = {"sport": "Australian Rules", "competition": "AFL", "home": "Collingwood", "away": "Carlton",
        "info": {"venue": ["MCG"], "weather": ["14C, wind 25 km/h, rain 4 mm"], "umpire": ["Nick Foot; Brett Rosebury"],
                 "out": ["Collingwood: Nick Daicos; Carlton: none"]}}


def test_parsers():
    assert F.parse_weather("14C, wind 25 km/h, rain 4 mm") == {"temp": 14.0, "wind": 25.0, "rain": 4.0}
    assert F.parse_weather("fine, 18C")["rain"] == 0.0
    assert F.parse_weather(None) == {}
    assert F.parse_out("Collingwood: Nick Daicos, Darcy Moore; Carlton: none") == {
        "Collingwood": ["Nick Daicos", "Darcy Moore"], "Carlton": []}


def test_game_features_keys_and_values():
    f = F.game_features(GAME)
    assert set(F.FEATURES) <= set(f)
    assert f["wx_rain"] == 4.0 and f["wx_wind"] == 25.0 and f["wx_source"] == "request"
    assert f["sel_n_out_inj_h"] == 1 and f["sel_n_out_inj_a"] == 0
    assert np.isfinite(f["venue_total_rel"]) and abs(f["venue_total_rel"]) < 0.2
    assert np.isfinite(f["venue_total_rel_comp"]) and abs(f["venue_total_rel_comp"]) < 0.2
    assert f["wxfc1_rain"] == 4.0 and f["wxfc1_wind"] == 25.0


def test_roof_and_missing_info():
    g = dict(GAME, info={"venue": ["Marvel Stadium"]})
    f = F.game_features(g)
    assert f["wx_rain"] == 0.0 and f["wx_source"] == "roof"
    f0 = F.game_features(dict(GAME, info={}))
    assert np.isnan(f0["wx_rain"]) and np.isnan(f0["ump_total_rel"])


def test_shrunk_effects_no_lookahead():
    keys = ["a", "a", "b", "a"]
    days = [1, 2, 2, 3]
    v1 = F.shrunk_effects(keys, [1.0, 5.0, 2.0, 9.0], days, k=2.0)
    v2 = F.shrunk_effects(keys, [1.0, 5.0, 2.0, -99.0], days, k=2.0)   # changing a row's own value
    assert np.allclose(v1, v2)
    # same-day rows do not see each other (lag 1 day)
    v3 = F.shrunk_effects(["a", "a"], [1.0, 1.0], [5, 5], k=1.0)
    assert np.allclose(v3, [0.0, 0.0])


def test_state_small_and_valid():
    p = os.path.join(os.path.dirname(HERE), "params", "feature_state.json")
    assert os.path.getsize(p) < 5_000_000
    st = json.load(open(p))
    assert "venue_total_rel" in st and "ump_total_rel" in st and "venue_total_rel_comp" in st


def test_aflw_venue_comp_key():
    g = dict(GAME, competition="AFLW", info={"venue": ["Ikon Park"]})
    f = F.game_features(g)
    assert np.isfinite(f["venue_total_rel_comp"])


def test_selection_title_regex():
    sys.path.insert(0, os.path.dirname(HERE))
    import fetch_selections as S
    for t in ("TEAMS: Tigers to unleash", "FRIDAY TEAMS: Tiger twins", "SATURDAY AFLW TEAMS: Big ins",
              "QUALIFYING FINAL TEAMS: Crows", "AFLW TEAMS: x", "SEASON OPENER TEAMS: Blues"):
        assert S.article_kind(t) == "teams", t
    assert S.article_kind("Final teams: Cats v Bombers") == "late"
    assert S.article_kind("Match preview: Carlton v North Melbourne") is None
    assert S.NAME_RX.findall("T.Hetherington 9 A.Lister 14 A.Eva - C 2") == ["T.Hetherington", "A.Lister", "A.Eva"]
