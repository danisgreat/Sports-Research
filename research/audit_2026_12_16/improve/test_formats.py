from datetime import date

import numpy as np
import pandas as pd

from research.audit_2026_12_16.improve import formats


def test_cutoff_and_endpoints(monkeypatch):
    end = date(2026, 12, 14).toordinal()
    odi = "Cricket/Women's ODI"
    hnd = "Cricket/The Hundred Women"
    sample = pd.DataFrame(
        {
            "day": [end - 1, end, end + 1, end],
            "competition": [odi, odi, odi, hnd],
            "TOTAL": [205, 210, 999, 102],
            "EARLY": [42, 51, 888, 25],
            "FIVE": [20, 21, 777, 25],
        }
    )
    monkeypatch.setattr(formats, "history", lambda: sample)
    assert formats.paths(odi, end - 1) is None
    assert formats.paths("Cricket/WCPL", end) is None
    kind, values, w = formats.paths(odi, end)
    assert (
        kind == "FORMAT_PRIOR" and values["FIVE"].tolist() == [20] and w.tolist() == [1]
    )
    _, values, w = formats.paths(odi, end + 3)
    assert (
        values["TOTAL"].tolist() == [205, 210]
        and np.isclose(w.sum(), 1)
        and w[1] > w[0]
    )
    _, values, w = formats.paths(hnd, end + 3)
    assert set(values) == {"EARLY", "TOTAL"} and values["EARLY"].tolist() == [25]
