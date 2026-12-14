from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from ml.pair_lab.extension.depth import (
    align,
    alternatives,
    bulletins,
    context,
    events,
    formats,
    multisport,
)


def test_no_play_and_duplicate():
    d = pd.DataFrame(
        {
            "gid": ["ANA201904040"] * 180,
            "pa": [1] * 180,
            "runs": [0] * 180,
            "event": ["S"] * 90 + ["S7"] * 90,
        }
    )
    assert len(events.playable(d)) == 90
    d.loc[105, "runs"] = 1
    with pytest.raises(ValueError):
        events.playable(d)
    d = d.iloc[:1].assign(event="NP")
    with pytest.raises(ValueError):
        events.playable(d)
    assert events.playable(d.assign(pa=0)).empty


def test_order():
    d = pd.DataFrame(
        {
            "hometeam": ["A", "A"],
            "visteam": ["B", "B"],
            "H": [1, 3],
            "V": [2, 5],
            "htbf": [True, False],
        }
    )
    assert align.orient(d)[["hometeam", "H", "V"]].values.tolist() == [
        ["B", 2, 1],
        ["A", 3, 5],
    ]
    assert d.H.tolist() == [1, 3]


def test_transitions():
    t = pd.DataFrame(
        {
            "start_state": [0, 8, 16],
            "end_state": [8, 16, 24],
            "runs": [1, 1, 1],
            "n": [1, 1, 1],
        }
    )
    assert (align.simulate(t, 30, np.random.default_rng(2)) == 3).all()
    with pytest.raises(ValueError):
        align.simulate(t.assign(end_state=0), 10, np.random.default_rng(1))


def test_taf():
    raw = b"TAF KORD 312100Z 3121/0124 20012G18KT TEMPO 3122/3123 21023KT FM010100 19008KT="
    issued = pd.Timestamp("2021-01-31 21:00Z")
    for hour, knots in [(0, 12), (1, 8)]:
        assert bulletins.parse(
            raw, "KORD", issued, pd.Timestamp(f"2021-02-01 0{hour}:00Z")
        )["taf_mph"] == pytest.approx(1.15077945 * knots)
    assert not bulletins.parse(raw, "KORD", issued, issued)
    assert not bulletins.parse(raw, "KBUF", issued, issued + pd.Timedelta(hours=2))
    assert bulletins.resolve(issued, "0124") == pd.Timestamp("2021-02-02 00:00Z")


def test_wind_conflicts():
    t = pd.DataFrame(
        [
            {
                "game_id": "G",
                "station": "K",
                "issued": "t",
                "taf_mph": 3,
                "effective": "a",
                "reported_wind_mph": 7,
            }
        ]
    )
    g = pd.DataFrame(
        [
            {
                "game_id": "G",
                "station": "K",
                "cycle": "c",
                "valid": "b",
                "hrrr_mph": 4,
                "UGRD_url": "",
                "VGRD_url": "",
                "km": 1,
            }
        ]
    )
    with pytest.raises(ValueError):
        context.wind(t, g)
    assert (
        context.wind(
            t.assign(taf_mph=np.nan, issued=None, effective=None), g
        ).comparison_error.iloc[0]
        == 3
    )


def test_no_duplicate():
    r = alternatives.match("Baseball", "Big6", "2020-09-10", "A", "B", 4, 3, "u")
    assert len(alternatives.unique([r, r])) == 1
    with pytest.raises(AssertionError):
        alternatives.unique([r, dict(r, score_b=5)])


def test_ties_and_opportunity():
    p, h = formats.distribution(pd.DataFrame({"hruns": [1, 2, 0], "vruns": [0, 2, 4]}))
    assert np.allclose(p, 1 / 3) and h[4] == pytest.approx(2 / 3)
    base, new, prob = formats.allocation([("a", {"x": 4}), ("b", {"y": 4})])
    assert sum(new.values()) == pytest.approx(4)
    assert base["y"] < new["y"] and prob["x"] < prob["y"]


def test_period_sums_and_crps():
    r = SimpleNamespace(
        periods="[[6,3],[3,6],[7,5]]", score_basis="sets", score_a=2, score_b=1
    )
    assert multisport.reconcile(r)
    r.score_basis = "final"
    assert not multisport.reconcile(r)
    assert multisport.compare([0, 2], np.array([0, 1, 2])).tolist() == [0.5, 0.5, 0.5]
    p = np.array([[[0, 2], [2, 0]], [[1, 0], [0, 1]]])
    z = multisport.simulate(p, np.random.default_rng(1))
    assert (z[:, 0] == z[:, 1]).all()
