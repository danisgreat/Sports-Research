"""Checks of what was added on 23 Dec 2026: the NFL division-game flag and the full refit with its training cutoff. Run with pytest."""
import datetime as dt
import importlib.util
import json
import os
import sys

import numpy as np

FREE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if FREE not in sys.path:
    sys.path.insert(0, FREE)
_s = importlib.util.spec_from_file_location("predict_free_refresh_test", os.path.join(FREE, "predict_free.py"))
M = importlib.util.module_from_spec(_s)
_s.loader.exec_module(M)
CS = [dict(label="A", family="WINNER", side="HOME", line=None), dict(label="B", family="HANDICAP", side="HOME", line="-3.5"), dict(label="C", family="TOTAL", side="OVER", line="44.5")]
DIV = dict(sport="American Football", competition="NFL", home="Kansas City Chiefs", away="Las Vegas Raiders", scheduled_start="2026-12-27T18:00:00+00:00")
OUT = dict(DIV, away="Dallas Cowboys")
BOWL = dict(sport="American Football", competition="NCAA Football", home="Ohio State", away="Oregon", scheduled_start="2027-01-01T21:00:00+00:00", neutral=True)


def ps(g):
    r = M.predict(dict(g), CS)
    assert all(x["p"] is not None for x in r), r[0]["basis"]
    return np.array([x["p"] for x in r]), r[0]["basis"]


def test_divisions_are_the_real_ones():
    d = {}
    for t, k in M.DIVISION.items():
        d.setdefault(k, []).append(t)
    assert len(d) == 8 and all(len(v) == 4 for v in d.values())
    assert set(M.DIVISION) == {k for k, t in M.V1._load()["teams"]["NFL"].items() if t["last"] is not None and t["last"] > 20000}


def test_the_flag_reaches_the_corrections_only_for_division_games(monkeypatch):
    seen = []
    f = M.V1.game_distribution
    monkeypatch.setattr(M.V1, "game_distribution", lambda *a, **k: (seen.append(k.get("conf_game")), f(*a, **k))[1])
    for g in (DIV, OUT, BOWL):
        ps(g)
    assert seen == [1, 0, None]                    # college keeps main's own conference rule


CUT = "22 December 2026, 12:00 AM AEDT (2026-12-21T13:00Z)"


def test_the_refit_is_served_and_the_release_can_be_put_back():
    now = [ps(g) for g in (DIV, OUT, BOWL)]
    assert all("results known by " + CUT in b for _, b in now)
    try:
        M.use_retrain(False)
        old = [ps(g) for g in (DIV, OUT, BOWL)]
        C, S = M.V1._load(), M.V2._load()
        raw = lambda *p: json.load(open(os.path.join(M.SPORT, *p), encoding="utf8"))  # noqa: E731
        assert C["stage2"] == raw("params", "stage2.json") and C["hgb"] == raw("params", "stage2_hgb.json") and C["stage3"] == raw("params", "stage3.json") and C["stage1"] == raw("params", "stage1.json")
        assert C["pools"] == raw("params", "pools.json") and S["s4"] == raw("edge", "params_v2", "stage4.json") and S["st"] == raw("edge", "params_v2", "nfl_state.json")
        assert all("results known by 15 Dec 2026" in b for _, b in old)
        assert not np.allclose(now[0][0], old[0][0], atol=1e-4)
        assert np.abs(now[0][0] - old[0][0]).max() < 0.15             # one round of results cannot turn a forecast round
    finally:
        M.use_retrain()
    for (p, b), g in zip(now, (DIV, OUT, BOWL)):
        q, c = ps(g)
        assert np.array_equal(p, q) and b == c


def test_nothing_in_the_refit_is_later_than_the_training_cutoff():
    r = json.load(open(os.path.join(FREE, "params", "retrain_20261223.json"), encoding="utf8"))
    end = dt.date(2026, 12, 20)                                       # last US game day that was over by 2026-12-21T13:00Z
    assert r["cutoff"] == dict(aedt="22 December 2026, 12:00 AM AEDT", utc="2026-12-21T13:00Z") and r["state_date"] == str(end)
    day, saved = (end - M.V1.EPOCH).days, 20802
    assert saved == (dt.date(2026, 12, 15) - M.V1.EPOCH).days
    M.use_retrain(False)
    release = M.V1._load()["teams"]
    M.use_retrain()
    late = 0
    for pool, teams in r["teams"].items():
        for k, t in teams.items():
            old = release[pool][k]
            assert t["last"] <= day and old["games"] <= t["games"] and abs(t["O"] - old["O"]) + abs(t["D"] - old["D"]) < 12
            late += t["last"] > saved
            assert t["last"] <= saved or t["games"] > old["games"]
    assert late == 2 * sum(r["games_after_15_dec"].values())          # every side of the games after 15 December, each of them once
    assert all(q["last"] <= end.toordinal() and q["starts"] >= 1 and abs(q["value"]) < 20 for q in r["nfl"]["qbs"].values())
    table = os.path.join(os.path.expanduser("~"), "sports_swarm_20261223", "data", "american_football", "final_training", "games.csv.gz")
    if os.path.exists(table):                                         # research machine: the table the refit was made from
        import pandas as pd
        d = pd.read_csv(table, usecols=["pool", "date", "source"], dtype=str)
        assert d.pool.isin(["NFL", "NCAA", "CFL"]).sum() == r["games"] and set(r["teams"]) <= {"NFL", "NFLPRE", "NCAA", "CFL"}      # GFL, LFA, ELF, AFLE, EFA and the spring leagues never touch these ratings
        assert d.date.max() <= str(end) and d.source.notna().all() and not d.source.str.contains("flashscore", case=False).any()


def test_a_game_the_refit_already_holds_is_not_forecast_from_it():
    for g in (dict(DIV, home="Philadelphia Eagles", away="Seattle Seahawks", scheduled_start="2026-12-19T22:00:00+00:00"), dict(DIV, scheduled_start="2026-12-20T18:00:00+00:00")):
        r = M.predict(dict(g), CS)[0]
        assert r["p"] is None or "results known by" not in r["basis"]
    assert "results known by" in M.predict(dict(DIV, away="New England Patriots", scheduled_start="2026-12-22T01:15:00+00:00"), CS)[0]["basis"]      # kicked off after the cutoff
