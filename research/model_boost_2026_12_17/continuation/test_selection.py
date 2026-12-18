"""Checks on probability semantics, time-separated reliability and saved results."""

import json

import numpy as np
import pandas as pd
import pytest

from . import intake
from . import selection as m
from .evaluate import select


def test_shared_outcomes_and_tiebreak():
    a = np.array([True, True, False, False])
    b = np.array([True, False, True, False])
    w = np.array([0.2, 0.3, 0.4, 0.1])
    score = m.masses(w, a, b)
    assert score == pytest.approx({"p_either": 0.9, "p_both": 0.2})
    q = pd.DataFrame(
        {
            "game_key": "a",
            "first": [1, 3, 4],
            "second": [2, 5, 5],
            "p_either": [0.9, 0.9, 0.8],
            "p_both": [0.2, 0.3, 0.6],
        }
    )
    assert select(q, "p_either")["first"].item() == 3
    assert select(q, "p_both")["first"].item() == 4


def test_calibration_freeze_embargo_and_no_void_leakage():
    q = pd.DataFrame(
        {
            "date": [
                "2026-09-11",
                "2026-10-11",
                "2026-10-12",
                "2026-11-01",
                "2026-12-14",
            ],
            "settled": [False, True, True, True, True],
            "p_either": 0.9,
            "p_both": 0.6,
            "either": 0,
            "both": 0,
        }
    )
    expected = m.fit_offsets(q, "2026-11-01")
    assert expected["games"] == 1 and expected["any_shift"] < 0
    assert expected["hits"] == 0 and expected["conditional_shift"] == 0
    q.loc[q.index != 1, ["either", "both"]] = 1
    assert expected == m.fit_offsets(q, "2026-12-15")
    assert m.fit_offsets(q, "2026-10-01")["games"] == 0
    for x, y in [(1, 1), (0, 0), (0.9, 0.2)]:
        v = m.calibrated(x, y, expected)
        assert 0 < v["calibrated_both"] < v["calibrated_either"] < 1


def test_saved_either_and_calibration():
    p = pd.read_csv(m.ROOT / "either_pairs.csv").set_index("game_key")
    old = pd.read_csv(m.ROOT / "pairs.csv").set_index("game_key").loc[p.index]
    replay = pd.read_csv(m.ROOT / "replay.csv").set_index("row_id")
    x, y = (replay.loc[p[col]].reset_index(drop=True) for col in ("first", "second"))
    assert p.index.is_unique and len(p) == len(old)
    assert (p.p_either >= old.p_either - 1e-12).all()
    assert (
        x.synthetic.eq(0) & y.synthetic.eq(0) & x.lane.eq(y.lane) & x.axis.ne(y.axis)
    ).all()
    assert np.allclose(p.p_either + p.p_both, x.p + y.p)
    assert np.array_equal(p.either, x.result.eq("WIN") | y.result.eq("WIN"))
    assert np.array_equal(p.both, x.result.eq("WIN") & y.result.eq("WIN"))
    assert np.array_equal(
        p.settled,
        x.result.isin(["WIN", "LOSS", "PUSH"]) & y.result.isin(["WIN", "LOSS", "PUSH"]),
    )
    offsets = json.loads((m.ROOT / "offsets.json").read_text())["either"]
    for dt, o in offsets.items():
        assert m.fit_offsets(p, dt) == pytest.approx(o)
    for r in p.itertuples():
        val = m.live({"p_either": r.p_either, "p_both": r.p_both}, r.date)
        assert 0 < r.calibrated_both < r.calibrated_either < 1
        assert r.calibrated_either == pytest.approx(val["calibrated_either"])
        assert r.calibrated_both == pytest.approx(val["calibrated_both"])
        assert val["calibration_through"] < r.date
    d = pd.read_csv(m.ROOT / "either_comparison.csv")
    for scope, rows in [("ALL", p), ("NOVEMBER_ONWARD", p[p.date >= m.FREEZE])]:
        rec = d[(d.scope == scope) & (d.objective == "either")].iloc[0]
        q = rows[rows.settled]
        assert len(q) == rec.matched and q.either.sum() == rec.either_wins
        assert ((q.calibrated_either - q.either) ** 2).mean() == pytest.approx(
            rec.calibrated_either_brier
        )


def test_hockey_includes_decisive_regulation_and_overtime():
    from .refit import ENDPOINTS

    assert set(ENDPOINTS["ice_hockey"]) == {
        "FINAL_REG",
        "FINAL_INCL_OT",
        "FINAL_INCL_SO",
        "FINAL_INCL_OT_OR_SO",
    }
    sample = pd.read_csv(m.ROOT / "admitted_ice_hockey.csv")
    assert set(sample.endpoint) >= {"FINAL_REG", "FINAL_INCL_OT", "FINAL_INCL_SO"}


def test_replacement_receipts_and_exclusions():
    d = pd.read_csv(m.ROOT / "source_coverage.csv")
    assert set(d.replacement) == set(intake.EXPECTED)
    assert (d.screened <= d.in_window).all() and (d.in_window <= d.rows).all()
    assert (d.year.between(2011, 2026) | d.in_window.eq(0)).all()
    if all((intake.DATA / k / "matches.csv").exists() for k in intake.EXPECTED):
        x = intake.screen(intake.load_data())
        assert not x[x.fit_allowed.eq("1")].duplicated(intake.KEY).any()
        assert not x[x.fit_allowed.eq("1")].source_id.eq("prior_annotation").any()
        assert x.date.between("2011-12-16", "2026-12-14").sum() == d.in_window.sum()
