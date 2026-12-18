"""The repository's current approach, reproduced on this data: ml/sport_models/engine.py rolling ratings and lagged
set/decider/tiebreak features -> ridge (refresh/fit.py, alpha 120, two-year recency half-life, mirrored rows) for
games margin and total, then engine.distribution's kernel-weighted archive of earlier games in the same
competition|best-of|surface group for probabilities. Yearly refits each 1 January, as in refresh/fit.py.

Writes PRIVATE/baseline_pred.parquet: for the evaluation sample, P(margin > k) and P(total > k) on the grid, plus the
ridge point predictions.
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from ml.sport_models import engine  # noqa: E402
from ml.sport_models.refresh import fit as rfit  # noqa: E402

PRIVATE = Path.home() / "sports_private_data/model_boost_2026_12_17/tennis"
LABEL = {"G": "Tour", "GQ": "Tour", "T": "Tour", "TQ": "Tour", "D": "Tour", "O": "Tour", "F": "Tour",
         "CH": "Challenger", "CHQ": "Challenger", "W125": "125", "W125Q": "125", "ITF": "ITF", "UTR": "ITF"}
ARCHIVE_CAP = 20000


def frame(t: pd.DataFrame) -> pd.DataFrame:
    d = t[t.complete & ~t.winner_conflict.fillna(False).astype(bool)].copy()
    tourname = np.where(d.tour.eq("M"), "ATP", "WTA")
    d["competition"] = "Tennis/" + pd.Series(tourname, index=d.index) + " " + d.level.map(LABEL).fillna("ITF")
    d["group"] = d.competition + "|" + d.best_of.astype(str) + "|" + d.surface.replace("", "Unknown")
    d["a"], d["b"] = d.pa, d.pb
    d["u"], d["v"] = (d.ga - d.gb).astype(float), (d.ga + d.gb).astype(float)
    d["y"] = d.a_won.astype(float)
    d["pf"], d["pa_"] = (d.v + d.u) / 2, (d.v - d.u) / 2
    d["neutral"] = True
    d["day"] = d.day_ord
    d["known"] = d.known_ord
    sets_a = [sum(int(x.split("-")[0]) > int(x.split("-")[1]) for x in s.split()) for s in d.sets_str]
    d["a_sets"] = np.asarray(sets_a, float)
    d["b_sets"] = d.nsets - d.a_sets
    d["a_decider"] = d["b_decider"] = (d.nsets == d.best_of).astype(float)
    d["a_tiebreak"] = d["b_tiebreak"] = (d.n_tb > 0).astype(float)
    d = d.rename(columns={"pa_": "pa_score"})
    d["pa"] = d["pa_score"]  # engine reads g.pf / g.pa as points for / against
    return d.sort_values(["day", "row_id"]).reset_index(drop=True)


def run(t, sample_ids, years=range(2016, 2027), mgrid=None, tgrid=None):
    d = frame(t)
    fields = ["sets", "decider", "tiebreak"]
    x, ok, _ = engine.design("tennis", d, fields)
    y = d[["u", "v"]].to_numpy(float)
    known, day = d.known.to_numpy(), d.day.to_numpy()
    pred = np.full_like(y, np.nan)
    for year in range(min(years) - 3, max(years) + 1):
        start = date(year, 1, 1).toordinal()
        train = ok & (known <= start)
        held = ok & (day >= start) & (day < date(year + 1, 1, 1).toordinal())
        if train.sum() >= 100 and held.any():
            model = rfit.fit("tennis", x[train], y[train], known[train].astype(float), start)
            pred[held] = engine.predict(model, x[held])
        print("baseline fit", year, int(train.sum()), int(held.sum()), flush=True)
    data = np.column_stack([pred, y, d.y.to_numpy()])
    eligible = np.isfinite(pred[:, 0])
    rows = []
    ids = d.row_id.to_numpy()
    want = np.isin(ids, sample_ids) & eligible
    groups = d.group.to_numpy()
    for year in years:
        start = date(year, 1, 1).toordinal()
        end = date(year + 1, 1, 1).toordinal()
        for i in np.flatnonzero(want & (day >= start) & (day < end)):
            g = groups[i]
            arch = np.flatnonzero((groups == g) & eligible & (known <= start))
            if len(arch) < engine.MIN_ARCHIVE:
                continue
            arch = arch[-ARCHIVE_CAP:]
            labels, w = engine.distribution("tennis", data[arch], data[i, :2])
            pm = [(w * (labels[:, 0] > k)).sum() for k in mgrid]
            pt = [(w * (labels[:, 1] > k)).sum() for k in tgrid[int(d.best_of.iat[i])]]
            rows.append({"row_id": ids[i], "b_pred_u": pred[i, 0], "b_pred_v": pred[i, 1],
                         "b_mean_u": float(w @ labels[:, 0]), "b_mean_v": float(w @ labels[:, 1]),
                         **{f"b_pm_{k}": v for k, v in zip(mgrid, pm)},
                         **{f"b_pt_{j}": v for j, v in enumerate(pt)}})
        print("baseline probs", year, len(rows), flush=True)
    out = pd.DataFrame(rows)
    allpred = pd.DataFrame({"row_id": ids, "b_pred_u": pred[:, 0], "b_pred_v": pred[:, 1], "ok": ok})
    return out, allpred
