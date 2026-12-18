"""Tests for the rugby union improve_data feature module (no network)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import features as F  # noqa: E402


def test_interface():
    for name in ("load_game_features", "align", "load_extra_games", "load_state", "live_features", "apply_margin",
                 "apply_total"):
        assert callable(getattr(F, name))
    assert "dsel" in F.FEATURES and "neutral_fix" in F.FEATURES and "ref_res_t" in F.FEATURES


def test_live_neutral_and_lineups():
    st = F.load_state()
    if not len(st["teams"]):
        pytest.skip("state not exported")
    g = dict(home="New Zealand", away="Ireland", date="2026-11-01", competition="Tests",
             info={"venue": "Soldier Field, Chicago"})
    x = F.live_features(g, st)
    assert set(F.FEATURES) <= set(x)
    g2 = dict(home="New Zealand", away="Ireland", date="2026-11-01", info={"venue": "Eden Park"})
    assert F.live_features(g2, st)["neutral_wr"] == 0.0
    g3 = dict(home="Ireland", away="New Zealand", date="2026-11-01", info={"venue": "Some Ground (neutral)"})
    assert F.live_features(g3, st)["neutral_wr"] == 1.0
    g4 = dict(home="Wales", away="Fiji", date="2026-12-20", info={"venue": "Eden Park"})
    assert F.live_features(g4, st)["neutral_wr"] == 1.0


def test_selection_share_bounds():
    st = F.load_state()
    S = st["starters"]
    if not len(S):
        pytest.skip("state not exported")
    team = S.team.value_counts().index[0]
    last = S[S.team.eq(team)].sort_values("date").source_ref.iloc[-1]
    names = S[S.source_ref.eq(last) & S.team.eq(team)].player_name.tolist()
    v, n, m = F.selection_share(team, names, S, pd.Timestamp("2027-01-01").toordinal())
    assert 0 <= v <= 1 and n >= 5 and m >= 13


def test_apply_terms_nan_safe():
    X = pd.DataFrame(dict(neutral_fix=[np.nan, 1.0], neutral_old=[0.0, 0.0], away_is_host=[np.nan, 0.0],
                          dsel=[np.nan, 0.1], ref_res_t=[np.nan, 0.5], ref_res_m=[np.nan, 0.0]))
    m = F.apply_margin([3.0, 3.0], X, use=("neutral", "lineup", "referee"))
    t = F.apply_total([45.0, 45.0], X)
    assert np.isfinite(m).all() and np.isfinite(t).all()
    assert m[0] == 3.0 and t[0] == 45.0


def test_raw_request_info_format():
    st = F.load_state()
    S = st["starters"]
    if not len(S):
        pytest.skip("state not exported")
    def last(team):
        t = S[S.team.eq(team)].sort_values("date")
        r = t.source_ref.iloc[-1]
        return t[t.source_ref.eq(r)].sort_values("jn").player_name.tolist()
    h, a = last("Leinster"), last("Munster")
    game = dict(home="Leinster", away="Munster", date="2026-12-26",
                info={"venue": ["Aviva Stadium"], "referee": ["Andrew Brace"],
                      "lineups": ["Leinster: " + ", ".join(h), "Munster: " + ", ".join(a)]})
    x = F.live_features(game, st)
    assert x["neutral_wr"] == 0.0 and np.isfinite(x["sel_h"]) and np.isfinite(x["sel_a"]) and x["ref_n"] > 0
