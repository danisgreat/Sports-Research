"""Tests of improve_data/features.py (no network; private tables optional).  python -m pytest tests/ -q"""
import gzip
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import features as F  # noqa: E402


def test_parse_out():
    o, n = F.parse_out(["Spurs: Victor Wembanyama, Dylan Harper (questionable); Raptors: none"],
                       "San Antonio Spurs", "Toronto Raptors")
    assert o["HOME"] == [("Victor Wembanyama", 0.0), ("Dylan Harper", 0.5)]
    assert o.get("AWAY", []) == []
    o, n = F.parse_out("Lakers: X", "San Antonio Spurs", "Toronto Raptors")
    assert not o and n


def test_find_never_last_name_only():
    roster = [{"id": "1", "name": "Franz Wagner"}, {"id": "2", "name": "Paolo Banchero"},
              {"id": "3", "name": "Jabari Smith Jr."}, {"id": "4", "name": "Dorian Finney-Smith"}]
    assert F._find(roster, "moritz wagner") is None          # brother not on the roster: no match
    assert F._find(roster, "franz wagner")["id"] == "1"
    assert F._find(roster, "F. Wagner")["id"] == "1"         # initial + last name
    assert F._find(roster, "dorian finney smith")["id"] == "4"
    assert F._find(roster, "Banchero")["id"] == "2"


def test_as_of_et():
    assert F.as_of_et("2026-12-18T15:00Z") == "2026-12-18T10:00"
    assert F.as_of_et("2026-12-19T09:00+11:00") == "2026-12-18T17:00"
    assert F.as_of_et("2026-12-18") == "2026-12-18"
    assert F.as_of_et(None) is None


def _state():
    pl = [{"id": "a", "name": "Star One", "last_game": "2026-12-16", "expmin": 34.0, "q_gs": 0.6, "q_pts": 0.8,
           "q_pm": 0.1, "played_last": True, "last_listed": None},
          {"id": "b", "name": "Bench Two", "last_game": "2026-12-16", "expmin": 14.0, "q_gs": 0.3, "q_pts": 0.4,
           "q_pm": 0.0, "played_last": True, "last_listed": None}]
    base = {"min": 48.0, "gs": 24.6, "pts": 32.8, "pm": 3.4}
    return {"state_date": "2026-12-16",
            "teams": {"Home Hawks": {"team_id": "1", "last_game": "2026-12-16", "baseline": base, "players": pl},
                      "Away Owls": {"team_id": "2", "last_game": "2026-12-15", "baseline": base,
                                    "players": [dict(p, id=p["id"] + "2", name=p["name"] + " Jr") for p in pl]}}}


def test_availability_paths(tmp_path):
    st = _state()
    lag = F.nba_availability("Home Hawks", "Away Owls", "2026-12-17", state=st, cache_dir=tmp_path)
    assert lag["applied"] and lag["variant"] == "lag" and abs(lag["adj_margin"]) < 1e-9
    out = F.nba_availability("Hawks", "Owls", "2026-12-17", state=st, out_values=["Hawks: Star One"],
                             cache_dir=tmp_path)
    assert out["variant"] == "rep_day" and out["adj_margin"] < 0       # home star out -> home margin down
    # cached report issued the evening before -> rep_eve; issued after as_of -> not used
    rep = {"issued_et": "2026-12-16T20:30", "rows": [{"gdate": "2026-12-17", "team": "Away Owls",
                                                      "player": "One Jr, Star", "status": "Out", "w_avail": 0.0}],
           "teams_by_date": {"2026-12-17": ["Away Owls", "Home Hawks"]}}
    (tmp_path / "nba_injury_2026-12-16_2030.json").write_text(json.dumps(rep))
    r = F.nba_availability("Home Hawks", "Away Owls", "2026-12-17", state=st, cache_dir=tmp_path)
    assert r["variant"] == "rep_eve" and r["adj_margin"] > 0
    r = F.nba_availability("Home Hawks", "Away Owls", "2026-12-17", state=st, cache_dir=tmp_path,
                           as_of="2026-12-17T01:00Z")                   # 20:00 ET, before the 20:30 report
    assert r["variant"] == "lag"
    # a state that already holds the game day is refused (leakage guard)
    r = F.nba_availability("Home Hawks", "Away Owls", "2026-12-16", state=st, cache_dir=tmp_path)
    assert not r["applied"]


def test_player_state_respects_dates():
    st, src = F.latest_player_state(before="2026-12-16")
    if st is None:
        pytest.skip("no committed state")
    assert st["state_date"] < "2026-12-16"


def test_ncaa_travel_and_recent():
    if not F.ncaa_venues():
        pytest.skip("no venue table")
    r = F.ncaa_rest_travel("Duke Blue Devils", "Gonzaga Bulldogs", "2026-12-20")
    assert r["site_known"] and r["away"]["km_home"] > 3000 and r["home"]["km_home"] < 1
    assert r["travel_adj_margin"] > 0                     # long trip for the visitor favours the home side
    r2 = F.ncaa_rest_travel("Duke Blue Devils", "Gonzaga Bulldogs", "2026-12-20", neutral=True)
    assert not r2["site_known"] and r2["travel_adj_margin"] == 0
    r3 = F.ncaa_rest_travel_recent("Duke Blue Devils", "Gonzaga Bulldogs", "2026-12-17")
    assert r3["history_through"] is None or r3["history_through"] < "2026-12-17"


def test_league_rating():
    if not F.league_ratings()["leagues"]:
        pytest.skip("no league ratings")
    assert F.league_of("B.League") == "Basketball/Japan B.LEAGUE"
    assert F.league_of("Korea KBL") == "Basketball/KBL"
    assert F.league_of("NBL") is None
    r = F.league_rating("KBL", "Seoul SK Knights", "Changwon LG Sakers", "2026-12-19")
    assert r["applied"] and 120 < r["mu_total"] < 200 and 0 < r["p_home_win"] < 1
    n = F.league_rating("KBL", "Seoul SK Knights", "Changwon LG Sakers", neutral=True)
    assert n["mu_margin"] < r["mu_margin"]
    u = F.league_rating("B.League", "Unknown Club", "Chiba Jets")
    assert u["applied"] and u["notes"]


def test_from_game_et_date(tmp_path, monkeypatch):
    seen = {}
    monkeypatch.setattr(F, "nba_availability", lambda h, a, d, **k: seen.setdefault("d", d) and {"applied": False})
    F.nba_availability_from_game({"scheduled_start": "2026-12-19T00:30Z", "info": {}}, "A", "B")
    assert seen["d"] == "2026-12-18"
