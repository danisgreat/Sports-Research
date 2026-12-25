"""Unit tests for improve_data/features.py on small synthetic tables (no network, no private files)."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import features as F  # noqa: E402


def _starts():
    rows = []
    # team 1: QB 10 starts 3 games, then QB 11; team 2: QB 20 every game
    for i, (q, day) in enumerate([(10, "2024-09-01"), (10, "2024-09-08"), (10, "2024-09-15"), (11, "2024-09-22")]):
        rows.append(dict(game_id=100 + i, season=2024, week=i + 1, team="A", starter_id=q, starter_name=f"QB {q}",
                         starter_db=30, starter_yds=200.0 + 50 * (q == 10), starter_int=1, starter_td=1,
                         side="home", team_id=1.0, start_date=day + "T17:00:00.000Z"))
        rows.append(dict(game_id=100 + i, season=2024, week=i + 1, team="B", starter_id=20, starter_name="QB 20",
                         starter_db=30, starter_yds=210.0, starter_int=0, starter_td=2, side="away", team_id=2.0,
                         start_date=day + "T17:00:00.000Z"))
    return pd.DataFrame(rows)


def _games():
    return pd.DataFrame(dict(comp=["NCAA FBS"] * 4 + ["NFL"], season=[2024] * 5,
                             date=["2024-09-01", "2024-09-08", "2024-09-15", "2024-09-22", "2024-09-22"],
                             source_ref=["espn:100", "espn:101", "espn:102", "espn:103", "2024_03_X_Y"]),
                        index=[7, 3, 9, 1, 5])


def test_college_qb_change_and_alignment():
    g = _games()
    X = F.college_qb(g, _starts())
    assert list(X.index) == list(g.index)
    assert X.loc[1, "cqb_change_h"] == 1.0 and X.loc[9, "cqb_change_h"] == 0.0
    assert X.loc[1, "cqb_new_h"] == 1.0 and X.loc[9, "cqb_starts_h"] == 2
    assert np.isnan(X.loc[5, "cqb_known_h"])  # NFL row untouched


def test_college_qb_no_leakage():
    s = _starts()
    g = _games()
    a = F.college_qb(g, s)
    s2 = s.copy()
    s2.loc[s2.game_id == 103, "starter_yds"] = 9999.0  # change the last game's own stats
    b = F.college_qb(g, s2)
    pd.testing.assert_frame_equal(a, b)  # a game's features never use that game's own passing output


def test_live_lookup():
    s = _starts()
    r = F.college_qb_live("e1", "QB 10", "2024-09-29", s)
    assert r["cqb_change"] == 1.0 and r["cqb_starts"] == 3
    r2 = F.college_qb_live("e1", None, "2024-09-29", s)
    assert r2["cqb_change"] == 0.0


def test_injuries_and_openers_mapping():
    g = _games()
    inj = pd.DataFrame(dict(game_id=["2024_03_X_Y", "2024_03_X_Y"], side=["home", "away"], out_off=[0.9, 0.0],
                            out_def=[0.0, 0.5], q_off=[0, 0], q_def=[0, 0], out_starters_off=[1, 0],
                            out_starters_def=[0, 1], out_qb=[1, 0], n_listed=[3, 2], report_season=[True, True]))
    X = F.nfl_injuries(g, inj)
    assert X.loc[5, "inj_out_off_h"] == 0.9 and X.loc[5, "inj_out_qb_h"] == 1 and X.loc[5, "inj_out_def_a"] == 0.5
    assert np.isnan(X.loc[7, "inj_out_off_h"])
    op = pd.DataFrame(dict(league="college-football", espn_id=[100, 100], book=["ESPN BET", "DraftKings"],
                           kind=["open", "open"], line_time=pd.NaT, spread_home=[-3.0, -3.5], total=[50.0, 51.0],
                           spread_price_home=[-110.0, -105.0], spread_price_away=[-110.0, -115.0], over_price=np.nan,
                           under_price=np.nan, ml_home=np.nan, ml_away=np.nan, source="espn_core_odds",
                           hours_before=np.nan))
    O = F.openers(g, op, nfelo=None)
    assert O.loc[7, "op_spread_home"] == -3.5 and O.loc[7, "op_book"] == "DraftKings" and O.loc[7, "op_src"] == 1.0
    assert np.isnan(O.loc[3, "op_spread_home"])
