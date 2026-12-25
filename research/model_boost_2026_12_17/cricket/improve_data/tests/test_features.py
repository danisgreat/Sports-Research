"""Tests for the cricket improvement-round data module (pure functions; table checks skip without private data)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import features as F  # noqa: E402


def test_p_bats_first_symmetric():
    assert F.p_bats_first(0.4, 0.4) == pytest.approx(0.5)
    q = F.p_bats_first(0.8, 0.2)
    assert q == pytest.approx(0.8)
    assert F.p_bats_first(0.2, 0.8) == pytest.approx(1 - q)


def test_mix_pre_toss():
    assert F.mix_pre_toss(0.6, 0.4, 0.5) == pytest.approx(0.5)
    assert F.mix_pre_toss(0.6, 0.4, 1.0) == pytest.approx(0.6)


def test_dew_point_roundtrip():
    td = F.dew_point_c(25.0, 70.0)
    assert 18.5 < td < 19.5
    assert F.rel_humidity(25.0, td) == pytest.approx(70.0, abs=0.5)
    assert F.dew_flag(22.0, 20.0) == 1.0 and F.dew_flag(30.0, 15.0) == 0.0


def test_parse_weather_line():
    w = F.parse_weather_line("24C, wind 10 km/h, dew")
    assert w["temp"] == 24.0 and w["wind"] == 10.0 and w["dew"] == 1.0
    assert F.parse_weather_line("no dew, 75F")["dew"] == 0.0
    assert F.parse_weather_line("75F")["temp"] == pytest.approx(23.9, abs=0.1)


def test_venue_key_matches_base_model():
    import model as M
    for v in ("Dubai International Cricket Stadium", "Wankhede Stadium, Mumbai", "The Oval", "Lord's",
              "Sheikh Zayed Stadium, Abu Dhabi"):
        assert F.venue_key(v) == M.venue_key(v)


def test_toss_prior_for_committed_params():
    pr = F.params("toss_tendencies")
    if not pr:
        pytest.skip("params/toss_tendencies.json not built")
    q = F.toss_prior_for("Mumbai Indians", "Chennai Super Kings", "T20", "male", "IPL", "Wankhede Stadium, Mumbai")
    assert 0.2 < q < 0.8
    q2 = F.toss_prior_for("Chennai Super Kings", "Mumbai Indians", "T20", "male", "IPL", "Wankhede Stadium, Mumbai")
    assert q + q2 == pytest.approx(1.0)
    assert F.toss_prior_for("Nobody XI", "Nobody Else", "T20", "male") == pytest.approx(0.5)


def test_columns_and_groups_stable():
    for c in ("tos_p_bat_first", "vh_tot_rel", "xr_bat_depth", "wx_dewspread_eve", "xl_bat_depth"):
        assert c in F.COLUMNS
    assert set(F.TIMING.values()) <= {"pre_toss", "at_toss", "weather"}
    for g in ("toss_pre", "toss_known", "venue", "xi_roles", "xi_roles_last", "weather"):
        assert F.GROUPS[g]


@pytest.mark.skipif(not F.available(), reason="private feature table not built")
def test_table_lagged():
    import pandas as pd
    f = F.load(groups=["toss_pre", "venue"])
    meta = pd.read_parquet(F.FEATURE_FILE, columns=["match_id", "inns", "date", "venue"])
    f = f.merge(meta, on=["match_id", "inns"])
    assert f.duplicated(["match_id", "inns"]).sum() == 0
    # P(bats first) of the two innings of a match sum to 1
    p = f.pivot_table(index="match_id", columns="inns", values="tos_p_bat_first").dropna()
    assert np.allclose(p[1] + p[2], 1.0)
    # a venue's first match has no venue history (nothing from the game itself or later leaks in)
    first = f.sort_values("date").groupby(f.venue.map(F.venue_key)).head(1)
    assert (first.vh_n == 0).all()
    assert (first.vh_days_since == 400).all()


@pytest.mark.skipif(not F.available(), reason="private feature table not built")
def test_attach_keeps_rows():
    import pandas as pd
    t = pd.DataFrame({"match_id": ["1001375", "1001375", "nope"], "inns": [1, 2, 1]})
    meta = pd.read_parquet(F.FEATURE_FILE, columns=["match_id"])
    t["match_id"] = t.match_id.astype(meta.match_id.dtype) if meta.match_id.dtype != object else t.match_id
    out = F.attach(t, groups=["venue"])
    assert len(out) == 3
