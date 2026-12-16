"""Refit rolling score models, preserving the original research snapshot."""

import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from ml.sport_models.refresh.fit import digest, fit

from ..gaps.prepare import CUT, OUT
from ..gaps.train import SPORTS
from .players.features import GROUPS, features

HERE = Path(__file__).resolve().parent
STORE = OUT.parents[1] / "improved"
DATES = [date(2026, m, 1) for m in range(1, 13)] + [CUT]


def sport(lane):
    return {"soccer_ft": "soccer", "sevens": "rugby_union"}.get(lane, lane)


def train(lane):
    d = pd.read_parquet(OUT / f"{lane}_observations.parquet")
    x = np.load(OUT / f"{lane}_design.npz")["x"]
    assert (
        d.index.equals(pd.RangeIndex(len(x)))
        and (d.day < d.known).all()
        and max(d.known) <= CUT.toordinal()
    )
    if lane in GROUPS:
        extra = features(lane, d)
        assert np.isfinite(extra).all()
        np.save(STORE / f"{lane}.npy", extra)
        x = np.column_stack((x, extra))
    known = d.known.to_numpy()
    y = d[["u", "v"]].to_numpy(float)
    for dt in DATES:
        k = dt.toordinal()
        tr = d.ready.to_numpy() & (known <= k)
        if tr.sum() < 80:
            continue
        model = fit(sport(lane), x[tr], y[tr], known[tr], k)
        path = STORE / f"{lane}_{dt}.json"
        path.write_text(json.dumps(model, allow_nan=False))
        yield {
            "lane": lane,
            "cut": str(dt),
            "train": int(tr.sum()),
            "features": x.shape[1],
            "latest_played": str(date.fromordinal(int(d.day[tr].max()))),
            "sha256": digest(path),
        }


if __name__ == "__main__":
    STORE.mkdir(exist_ok=True, parents=True)
    rows = []
    with threadpool_limits(1):
        for lane in SPORTS:
            rows.extend(train(lane))
            print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(HERE / "fits.csv", index=False)
