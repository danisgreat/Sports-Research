from datetime import date

import numpy as np
import pandas as pd

from research.audit_2026_12_16.improve.players import features as f


def test_lag_and_rotation(monkeypatch):
    group = "Basketball/KBL"
    first = date(2026, 12, 13).toordinal()
    rows = pd.DataFrame(
        [
            {
                "competition": group,
                "date": str(date.fromordinal(first + i)),
                "team": "A",
                "game_id": i,
                "player_id": str(j),
                "player": "",
                "minutes": 40,
                "starter": 1,
                "pts": 10 + j,
            }
            for i in range(4)
            for j in range(i, i + 5)
        ]
    )
    store = f.index(group, [rows])
    monkeypatch.setattr(f, "history", lambda g: store)
    d = pd.DataFrame(
        {
            "a": ["A"] * 5,
            "b": ["B"] * 5,
            "group": [group] * 5,
            "day": [first + i for i in (4, 0, 2, 1, 3)],
        },
        index=[0, 0, 1, 2, 3],
    )
    x = f.features("basketball", d)
    assert x.shape == (5, 16) and np.isfinite(x).all() and not x[:, 8:].any()
    assert not x[1].any() and x[2, 3] == 0.8 and x[2, 1] == 0.4
    assert x[0, 1] == 0.4  # A Dec 15 sheet is only known Dec 16, after the cutoff.
    assert x[0, 1] == x[4, 1] == x[2, 1]
    for i, r in enumerate(d.itertuples()):
        assert np.array_equal(x[i], f.query("basketball", group, "A", "B", r.day))
    rows.loc[rows.game_id >= 2, "pts"] = 500
    assert f.side(f.index(group, [rows]), "A", first + 2) == f.side(
        store, "A", first + 2
    )
    assert not f.query("baseball", group, "A", "B", first + 2).any()


def test_soccer_same_day_and_staleness():
    group = "Soccer/J1 League"
    day = date(2025, 1, 1).toordinal()
    frame = pd.DataFrame(
        [
            {
                "competition": group,
                "date": "2025-01-01",
                "team": "T",
                "game_id": "a",
                "player_id": "",
                "player": str(j),
                "minutes": 1,
                "starter": 1,
                "pts": 0,
            }
            for j in range(11)
        ]
    )
    store = f.index(group, [frame])
    assert f.side(store, "T", day) == f.ZERO
    assert f.side(store, "T", day + 1)[5] == 1
    assert f.side(store, "T", day + 91) == f.ZERO
    assert not f.index(group, [frame, frame.assign(game_id="b")])
