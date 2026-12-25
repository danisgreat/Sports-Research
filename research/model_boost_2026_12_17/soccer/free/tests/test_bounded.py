"""Games whose day is known only between two days (`bounded`): they move the goal ratings afterwards and do nothing else."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SOC = Path(__file__).resolve().parents[2]
for p in (SOC.parents[2], SOC / "improve_model", SOC, SOC / "free"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import model as M  # noqa: E402

GOALS = ("att", "dfn", "mu", "home", "cn", "ng")


def season(rounds=4, clubs=6, start="2025-08-02"):
    """Double round robins of `clubs`, one round a week; the first club scores a lot."""
    ks = [f"x|{i}" for i in range(clubs)]
    rows = [(h, a, 3.0 if h == ks[0] else 1.0, 2.0 if a == ks[0] else 1.0) for _ in range(rounds) for h in ks for a in ks if h != a]
    d = pd.DataFrame(rows, columns=["kh", "ka", "ft_h", "ft_a"])
    d["date"] = pd.Timestamp(start) + pd.to_timedelta(np.arange(len(d)) // 3 * 3, unit="D")
    return d.assign(comp="c", neutral=0, ht_h=0.0, ht_a=0.0, c_h=5.0, c_a=4.0, s_h=np.nan, s_a=np.nan, st_h=np.nan, st_a=np.nan, goals_blank=False, bounded=False, date_from=pd.NaT)


def test_a_bounded_season_teaches_only_goals_and_only_afterwards():
    old, g = season(2, start="2024-08-02"), season()
    end = g.date.max()
    b = g.assign(date=end, date_from=g.date.min(), bounded=True)
    during, after = (old.iloc[:3].assign(date=x, ft_h=np.nan, ft_a=np.nan, ht_h=np.nan, ht_a=np.nan, c_h=np.nan, c_a=np.nan) for x in (end, end + pd.Timedelta(days=3)))
    T = lambda *p: pd.concat(p, ignore_index=True)
    base, _ = M.run(M.encode(T(old, during, after))[0], M.Params())
    o, st = M.run(M.encode(T(old, during, b, after))[0], M.Params())
    full = M.run(M.encode(T(old, g, after))[0], M.Params())[1]
    n = len(old)
    assert np.allclose(o["lh"][:n + 3], base["lh"][:n + 3], equal_nan=True)                  # up to and on the last possible day nothing is known
    assert not np.isclose(o["lh"][-3:], base["lh"][-3:]).any()                               # afterwards it is
    assert np.isnan(o["lh"][n + 3:-3]).all() and np.isnan(o["ngh"][n + 3:-3]).all()          # never predicted
    assert np.allclose(o["fhs"][-3:], base["fhs"][-3:], atol=.01) and st["fhn"] == [n] and st["ccn"] == [n]      # no half-time, no corners
    assert st["cn"] == full["cn"] and st["ng"] == full["ng"]
    # one game after the other: a whole season on one day ends where the dated season ends
    assert max(abs(x - y) for k in ("att", "dfn", "mu", "home") for x, y in zip(st[k], full[k])) < .06
    assert (o["resth"][-3:] == 7).all() and st["und"] == [True] * 6                          # rest unknown: the usual week, not three days


def test_blank_bounded_games_leave_the_goal_ratings_alone_and_a_later_dated_game_clears_the_mark():
    old, g = season(2, start="2024-08-02"), season(1)
    b = g.assign(date=g.date.max(), date_from=g.date.min(), bounded=True, goals_blank=True, ft_h=np.nan, ft_a=np.nan)
    st0, st = (M.run(M.encode(x)[0], M.Params())[1] for x in (old, pd.concat([old, b], ignore_index=True)))
    assert all(st[k] == st0[k] for k in ("mu", "home", "cn", "ng")) and all(st["last"][i] > st0["last"][i] for i in range(6))
    nxt = old.iloc[:1].assign(date=g.date.max() + pd.Timedelta(days=9))
    st = M.run(M.encode(pd.concat([old, b, nxt], ignore_index=True))[0], M.Params())[1]
    assert st["und"][:2] == [False, False] and all(st["und"][2:])


def test_bounded_games_are_no_target_and_start_no_season():
    import experiments as X
    import lab as LB
    g = pd.concat([season(1, start="2024-08-02"), season(1)], ignore_index=True)
    g.loc[g.index[-5:], "bounded"] = True
    Y = X.targets(g)
    assert np.isnan(Y["ft"][-5:]).all() and np.isnan(Y["fh"][-5:]).all() and np.isfinite(Y["ft"][:-5]).all()
    day = g.date.values.astype("datetime64[D]").astype(np.int64)
    far = day.copy(); far[-5:] += 90
    cc, cup = np.zeros(len(g), int), np.zeros(len(g), bool)
    a, b = LB.stage_features(g, cc, far, cup)[0], LB.stage_features(g, cc, far, cup, ~g.bounded.to_numpy())[0]
    assert (a[-5:] > 0).all() and (b[-5:] == 0).all() and (a[:-5] == b[:-5]).all()
    assert (LB.stage_features(g, cc, day, cup)[0] == LB.stage_features(g, cc, day, cup, np.ones(len(g), bool))[0]).all()


def test_a_table_without_the_column_gives_the_same_ratings():
    g = season()
    a, b = (M.run(M.encode(x)[0], M.Params()) for x in (g, g.drop(columns=["bounded", "date_from"])))
    assert all(np.array_equal(a[0][k], b[0][k], equal_nan=True) for k in a[0]) and repr(a[1]) == repr(b[1])      # repr: the form columns hold nan


def test_the_answer_names_the_age_of_ratings_moved_by_games_without_a_day(monkeypatch):
    import importlib.util
    root = SOC.parents[2]
    sys.path.insert(0, str(root))
    import ml.boost as boost
    spec = importlib.util.spec_from_file_location("soccer_free_bounded", SOC / "free/predict_free.py")
    PF = importlib.util.module_from_spec(spec)
    with boost._folder(SOC / "free"):
        spec.loader.exec_module(PF)
        c = PF.load()[2]["Soccer/Premier League"]
        state = PF.load()[0]["state_day"]
        ask = lambda: PF.predict(dict(home="Arsenal", away="Chelsea", competition="Premier League", scheduled_start="2027-01-15T15:00:00Z"), [dict(family="TOTAL", side="OVER", line=2.5)])[0]
        assert "old ratings" not in ask()["basis"]
        day = lambda n: str(PF.EPOCH + PF.timedelta(days=n))
        monkeypatch.setitem(c, "last", str(state - 400)); monkeypatch.setitem(c, "last_by", str(state - 30))
        r = ask()
        assert "old ratings" in r["basis"] and f"with a known day is of {day(state - 400)}" in r["basis"] and f"played by {day(state - 30)} at the latest" in r["basis"]
        assert any("recent results of this competition" in x and day(state - 30) in x for x in r["info_missing"])
