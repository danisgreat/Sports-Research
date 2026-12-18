"""Leakage and consistency checks for features.py (synthetic rows; no private files needed)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import features as FT  # noqa: E402


def _rows():
    r = []
    def add(day, pa, pb, a_won, ga, gb, status="OK", surface="Hard", indoor=0.0, rnd="R32"):
        r.append({"tour": "M", "pa": pa, "pb": pb, "day_ord": day, "round": rnd, "ga": ga, "gb": gb, "a_won": a_won,
                  "status": status, "surface": surface, "indoor": indoor, "minutes": np.nan, "exact_day": "x",
                  "date_kind": "MATCH", "row_id": len(r), "mtid": "e"})
    add(100, "x", "y", 1, 12, 6)
    add(101, "x", "z", 0, 3, 2, status="RET")         # x retires
    add(110, "x", "w", 1, 12, 8, surface="Clay")      # x: previous retired, surface switch
    add(111, "y", "z", 1, 12, 4)
    add(120, "x", "y", 1, 12, 10, indoor=1.0)
    return pd.DataFrame(r)


def test_previous_match_flags():
    t = _rows()
    f = FT.schedule_features(t)
    assert f.loc[2, "a_ret_prev"] == 1.0 and f.loc[2, "a_surf_switch"] == 1.0
    assert f.loc[2, "a_rest_d"] == 9.0
    assert f.loc[1, "b_opp_ret_prev"] == 0.0 and f.loc[3, "b_opp_ret_prev"] == 1.0  # z won by retirement on day 101
    assert f.loc[4, "a_ret_days"] == 19.0 and f.loc[4, "a_ret365"] == 1.0


def test_no_future_or_self_leakage():
    t = _rows()
    f1 = FT.schedule_features(t)
    t2 = t.copy()
    t2.loc[4, ["ga", "gb", "status", "a_won"]] = [0, 0, "WO", 0]  # the last row's own result
    t2.loc[2, ["status", "a_won"]] = ["RET", 0]                    # a result after rows 0-1
    f2 = FT.schedule_features(t2)
    assert np.allclose(f1.loc[[0, 1, 2]].to_numpy(), f2.loc[[0, 1, 2]].to_numpy())
    assert np.allclose(f1.loc[3].to_numpy(), f2.loc[3].to_numpy())


def test_player_recent_matches_rows():
    t = _rows()
    f = FT.schedule_features(t)
    pr = FT.player_recent(t, "M|x", 110, surface="Clay", indoor=0.0)
    for c in FT.SCHED_FEATURES:
        assert abs(pr[c] - f.loc[2, f"a_{c}"]) < 1e-9, c


def test_coverage_end_strict_ignores_trickle():
    days = list(pd.date_range("2025-01-01", "2025-12-31")) * 10 + list(pd.date_range("2026-01-01", "2026-06-01")) * 10
    days += [pd.Timestamp("2026-09-01"), pd.Timestamp("2026-12-01")]  # a trickle after the source stops
    t = pd.DataFrame({"tour": "M", "level": "ITF", "day": days})
    assert FT.coverage_end(t, strict=False)["M|0"] == "2026-12-01"
    assert FT.coverage_end(t)["M|0"] == "2026-06-01"


def test_tennisdb_parse_historical_player():
    import td_parse
    row = ('<tr class="match-list-row"><td class="cell-text match-cell--player-a"><span class="match-player '
           'match-player--historical match-player--winner" title="x">Adrian Menendez Maceiras</span></td>'
           '<td class="cell-action match-cell--score">2-6 6-3</td><td class="cell-text match-cell--player-b">'
           '<a class="match-player" href="/wta/players/balldontlie_wta:85/marie-b">Marie B</a></td>'
           '<td class="cell-action match-cell--details"><a href="/matches/sackmann_atp:ab12/x">M</a></td>'
           '<td class="cell-text match-cell--date"> Aug 29, 2016</td></tr>')
    r = td_parse.parse_page(row)[0]
    assert r["winner"] == "Adrian Menendez Maceiras" and r["loser"] == "Marie B" and r["loser_slug"] == "marie-b"
    assert r["date"] == "2016-08-29" and r["id_src"] == "sackmann_atp"
