import json
from hashlib import sha256

import numpy as np
import pandas as pd

from research.audit_2026_12_16.improve import joint
from research.audit_2026_12_16.improve.train import CUT, HERE, SPORTS


def test_cutoff_and_files():
    fits = pd.read_csv(HERE / "fits.csv")
    assert set(fits[fits.cut == str(CUT)].lane) == set(SPORTS)
    assert (fits.latest_played < fits.cut).all() and fits.cut.max() == str(CUT)
    for r in fits.itertuples():
        assert (
            sha256(
                (HERE / "coefficients" / f"{r.lane}_{r.cut}.json").read_bytes()
            ).hexdigest()
            == r.sha256
        )
    assert all(
        x["cut"] <= min("2026-11-01", x["month"] + "-01")
        for x in json.loads((HERE / "calibration.json").read_bytes())
    )


def test_coverage():
    x = pd.read_csv(HERE / "recovery.csv")
    assert len(x) == x.card.nunique() == 432 and not x.link.eq("HOLD").any()
    assert x[x.link == "OBSERVATION"].game_id.notna().all()
    assert x[x.link == "SCHEDULE"].game_id.isna().all()
    checks = pd.read_csv(HERE / "check.csv")
    assert checks.loc[checks.computed != checks.archived, "label"].tolist() == [
        "R00191"
    ]


def test_forecast_before_grading():
    d = pd.read_csv(HERE / "candidates.csv")
    assert not set(d.columns) & {
        "price",
        "odds",
        "grade",
        "grade1",
        "grade2",
        "both",
        "outcome",
    }
    assert (d.both_p >= d.p1 + d.p2 - 1 - 1e-8).all()
    assert (d.both_p <= d[["p1", "p2"]].min(axis=1) + 1e-8).all()
    picks = pd.read_csv(HERE / "selections.csv")
    q = picks[(picks.rule == "CALIBRATED") & (picks.date >= "2026-11-01")].set_index(
        "card"
    )
    assert q.index.is_unique
    for k, part in d[d.card.isin(q.index)].groupby("card"):
        r = joint.choose(part.to_dict("records"), directory=HERE / "coefficients")
        assert np.isclose(r["both_p"], q.loc[k, "prob"])
        assert (r["label1"], r["side1"], r["label2"], r["side2"]) == tuple(
            q.loc[k, ["label1", "side1", "label2", "side2"]]
        )
