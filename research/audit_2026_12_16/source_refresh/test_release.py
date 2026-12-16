"""Source endpoint and cutoff regression checks for the refresh release."""

import json
from hashlib import sha256

import pandas as pd

from research.audit_2026_12_16.source_refresh.capture import HERE
from research.audit_2026_12_16.source_refresh.normalize import quarters
from research.audit_2026_12_16.source_refresh.retrain import LANES, PUBLIC


def test_quarters_are_reconciled_to_final_and_allow_overtime():
    scores = "[{'value': 15.0} {'value': 21.0} {'value': 20.0} {'value': 20.0} {'value': 9.0}]"
    assert quarters(scores, 85) == {1: 15, 2: 21, 3: 20, 4: 20, 5: 9}
    assert quarters(scores, 76) is None
    partial = "[{'value': 20.0, 'period': 1.0} {'value': 20.0, 'period': 1.0}]"
    assert quarters(partial, 40) is None


def test_fits_are_portable_and_cut_before_the_match_window():
    fits = pd.read_csv(HERE / "fits.csv")
    assert len(fits) == 13 * len(LANES)
    assert (fits.last_known <= fits.cut).all()
    for r in fits.itertuples():
        p = PUBLIC / f"{r.lane}_{r.cut}.json"
        assert sha256(p.read_bytes()).hexdigest() == r.sha256
    snapshot = json.loads((HERE / "joint.json").read_bytes())
    assert snapshot["2026-11"] == snapshot["2026-12"]


def test_forecasts_are_price_independent_and_bounded():
    d = pd.read_csv(HERE / "candidates.csv")
    assert {"grade1", "grade2", "price", "odds", "both"}.isdisjoint(d.columns)
    assert (d.both_p >= d.p1 + d.p2 - 1 - 1e-8).all()
    assert (d.both_p <= d[["p1", "p2"]].min(axis=1) + 1e-8).all()
    p = pd.read_csv(HERE / "top_two.csv")
    assert p.card.is_unique and p[["label1", "label2"]].notna().all().all()
    evidence = pd.read_csv(HERE / "added_line_checks.csv")
    assert (
        evidence[evidence.admitted]
        .recorded.eq(evidence[evidence.admitted].source_grade)
        .all()
    )
