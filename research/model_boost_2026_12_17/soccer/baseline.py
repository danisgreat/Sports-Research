"""The repository's current approach, reproduced on this folder's data for a same-games comparison.

Current approach = ml.sport_models.engine.design (rolling ratings and lagged statistics) + the two-year half-life
ridge of ml.sport_models.refresh.fit.fit (alpha 120), refitted each 1 January, and engine.distribution (kernel-weighted
archive of earlier projected games of the same competition) for probabilities.

Lanes, as in ml/sport_models/data.py:
  soccer   targets (first-half goals, 90-minute goals), field first_half; games with half-time scores only
  soccer0  same targets but no box fields, all games (90-minute goals only), as the 17 Dec gap-fill retrain did
  corners  targets (corners, goals), fields shots, shots_on_target, corners; games with corners only
Output: ~/sports_private_data/model_boost_2026_12_17/soccer/folds/baseline_<lane>.parquet
"""
from __future__ import annotations

import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from ml.sport_models import engine  # noqa: E402
from ml.sport_models.refresh.fit import fit as ridge_fit  # noqa: E402

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/soccer"
FIRST_PROJ, LAST = 2010, 2026


def frame(g: pd.DataFrame, lane: str):
    d = pd.DataFrame({"competition": g.comp, "group": g.comp, "date": g.date.dt.strftime("%Y-%m-%d"),
                      "a": g.kh, "b": g.ka, "neutral": g.neutral.fillna(0).astype(bool), "pf": g.ft_h, "pa": g.ft_a,
                      "gid": g.index})
    if lane == "soccer":
        d["u"], d["v"] = g.ht_h + g.ht_a, g.ft_h + g.ft_a
        d["a_first_half"], d["b_first_half"] = g.ht_h, g.ht_a
        fields = ["first_half"]
        d = d[g.ht_h.notna() & g.ht_a.notna()]
    elif lane == "soccer0":
        d["u"], d["v"] = g.ft_h + g.ft_a, g.ft_h + g.ft_a   # u duplicates v; only v is used
        fields = []
    else:
        d["u"], d["v"] = g.c_h + g.c_a, g.ft_h + g.ft_a
        for k, side in (("a", "h"), ("b", "a")):
            d[k + "_shots"], d[k + "_shots_on_target"], d[k + "_corners"] = g["s_" + side], g["st_" + side], g["c_" + side]
        fields = ["shots", "shots_on_target", "corners"]
        d = d[g.c_h.notna() & g.c_a.notna()]
    d["day"] = pd.to_datetime(d.date).map(date.toordinal)
    d["known"] = d.day + 1
    d["y"] = np.sign(d.pf - d.pa) * 0.5 + 0.5
    return d.sort_values(["day", "competition", "gid"]).reset_index(drop=True), fields


def run(lane: str):
    g = pd.read_parquet(PRIV / "tables/games.parquet")
    d, fields = frame(g, lane)
    t = time.time()
    s = "corners" if lane == "corners" else "soccer"
    x, ok, _ = engine.design(s, d, fields)
    print(lane, "design", x.shape, round(time.time() - t), "s", flush=True)
    y = d[["u", "v"]].to_numpy(float)
    known, day = d.known.to_numpy(), d.day.to_numpy()
    pred = np.full_like(y, np.nan)
    for year in range(FIRST_PROJ, LAST + 1):
        start = date(year, 1, 1).toordinal()
        tr = ok & (known <= start)
        te = ok & (day >= start) & (day < date(year + 1, 1, 1).toordinal())
        if tr.sum() < 100 or not te.any():
            continue
        m = ridge_fit(s, x[tr], y[tr], known[tr], start)
        pred[te] = engine.predict(m, x[te])
    out = d[["gid", "competition", "date", "day", "known", "u", "v"]].copy()
    out["pu"], out["pv"] = pred[:, 0], pred[:, 1]
    out.to_parquet(PRIV / f"folds/baseline_{lane}.parquet", index=False)
    print(lane, "done", round(time.time() - t), "s", flush=True)


def probabilities(lane: str, lines_u, lines_v, years=range(2016, 2027)):
    """engine.distribution probabilities P(u > k), P(v > k) for test games, archive = earlier projected games of the
    same competition known before 1 January of the test year (needs >= 80)."""
    b = pd.read_parquet(PRIV / f"folds/baseline_{lane}.parquet")
    b = b[np.isfinite(b.pu)]
    s = "corners" if lane == "corners" else "soccer"
    res = []
    for comp, part in b.groupby("competition"):
        for year in years:
            start = date(year, 1, 1).toordinal()
            arch = part[part.known <= start]
            test = part[(part.day >= start) & (part.day < date(year + 1, 1, 1).toordinal())]
            if len(arch) < engine.MIN_ARCHIVE or not len(test):
                continue
            A = np.column_stack([arch.pu, arch.pv, arch.u, arch.v, np.full(len(arch), 0.5)])
            labels = A[:, 2:4]
            # engine.distribution, vectorised over the test games
            scale = np.maximum(A[:, :2].std(axis=0), 0.12 * A[:, 2:4].std(axis=0)).clip(0.15)
            Q = test[["pu", "pv"]].to_numpy()
            for lo in range(0, len(Q), 512):
                q = Q[lo:lo + 512]
                dist = (((A[None, :, :2] - q[:, None, :]) / scale) ** 2).sum(axis=2)
                kth = np.partition(dist, 39, axis=1)[:, 39]
                width = np.maximum(0.22, kth)
                w = np.exp(-0.5 * (dist - dist.min(axis=1, keepdims=True)) / width[:, None])
                w = 0.95 * w / w.sum(axis=1, keepdims=True) + 0.05 / len(A)
                r = {"gid": test.gid.to_numpy()[lo:lo + 512]}
                for k in lines_u:
                    r[f"pu_over_{k}"] = w @ (labels[:, 0] > k)
                for k in lines_v:
                    r[f"pv_over_{k}"] = w @ (labels[:, 1] > k)
                r["eu"] = w @ labels[:, 0]
                r["ev"] = w @ labels[:, 1]
                res.append(pd.DataFrame(r))
    return pd.concat(res, ignore_index=True)


if __name__ == "__main__":
    run(sys.argv[1])
