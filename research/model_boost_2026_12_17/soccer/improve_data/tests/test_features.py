"""Tests for the soccer improve_data feature module (pure functions; private-table tests skip without the folder)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import features as F  # noqa: E402


def test_ref_key_variants_share_a_key():
    assert F.ref_key("Kevin Friend", "england") == F.ref_key("K. Friend", "england") == "england|k|friend"
    assert F.ref_key("Michael Oliver", "england") != F.ref_key("Michael Oliver", "scotland")


def test_referee_residuals_use_only_earlier_days():
    R = pd.DataFrame(dict(gid=[1, 2, 3], date=pd.to_datetime(["2020-01-01", "2020-01-01", "2020-01-02"]),
                          ref_key=["x", "x", "x"], r_ft=[1.0, 1.0, 5.0], r_fh=[np.nan] * 3, r_c=[np.nan] * 3))
    out, acc = F.referee_residuals(R, K=0.0 + 1e-9)
    o = out.set_index("gid")
    assert o.loc[1, "ref_n"] == 0 and o.loc[2, "ref_n"] == 0      # same day does not see each other
    assert o.loc[3, "ref_n"] == 2 and abs(o.loc[3, "ref_res_ft"] - 1.0) < 1e-6
    assert acc["x"][3] == 3


def test_xg_form_is_pre_game():
    d = pd.date_range("2024-01-01", periods=8, freq="7D")
    X = pd.DataFrame(dict(gid=range(8), date=d, kh="a", ka="b", xg_h=[1.0] * 7 + [9.0], xg_a=1.0, g_h=1, g_a=1))
    T, st = F.team_xg_form(X, min_games=3)
    last = T[(T.gid == 7) & (T.side == "h")].iloc[0]
    assert abs(last.xgf_pre - 1.0) < 1e-9                        # the game's own 9.0 is not used
    assert st["a"]["xgf"] > 1.0                                  # but it is in the end state


def test_apply_logit_nan_is_zero():
    p = F.apply_logit([0.5, 0.5], {"x": [np.nan, 1.0]}, {"x": 1.0})
    assert abs(p[0] - 0.5) < 1e-12 and p[1] > 0.7


def test_rest_counts_extra_games():
    tg = pd.DataFrame(dict(gid=[1, 2], side="h", team="t", date=pd.to_datetime(["2024-01-01", "2024-01-10"])))
    ex = pd.DataFrame(dict(team=["t"], date=pd.to_datetime(["2024-01-07"])))
    r = F.rest_features(tg, ex).set_index("gid")
    assert r.loc[2, "rest"] == 3 and r.loc[2, "xrest"] == 1 and r.loc[2, "g14"] == 2


def test_design_columns():
    D = pd.DataFrame({c: [0.1, np.nan] for c in F.FEATURES})
    D["mean"] = [2.6, 2.6]
    g = F.design(D, "ft")
    assert {"lineups", "lineups_att_only", "xg_vs_model_only", "referee"} <= set(g)
    assert np.isnan(g["lineups_att_only"].iloc[1, 0])


@pytest.mark.skipif(not (F.PRIV / "tables/game_features.parquet").exists(), reason="private tables absent")
def test_game_features_columns():
    GF = F.load_game_features()
    assert list(GF.columns) == ["gid"] + F.FEATURES and GF.gid.is_unique


def test_live_features_without_information():
    st = F.load_state()
    x = F.live_features(dict(home="england|arsenal", away="england|chelsea", info={}), st)
    assert set(x) == set(F.FEATURES) and np.isnan(x["lu_att_h"]) and np.isnan(x["ref_res_ft"])
