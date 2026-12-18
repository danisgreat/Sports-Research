"""Do this round's new per-match facts add anything on top of the frozen v2 layer? (one pre-declared variant)

New facts (features.py): indoor/outdoor and carpet flags for the event; per player retirement/walkover signals
(previous match retired / walkover given / opponent retired, recency of the last retirement, retirements in 365 days),
surface and indoor switches since the previous match, consecutive weeks played, match minutes in the last 7 days.

Protocol (same as ../edge, fixed before any run; 1 variant tried besides v2):
  rows: the edge frame (base full_ixcal walk-forward predictions + v2 features), thresholds with base p in (0.1, 0.9)
  dev:  fit on 2016-2020, score 2021-2022 (v2 refitted on the same rows as the comparison)
  test: fit on 2016-2022, score the untouched 2023-01-01..2026-12-15 matches once; match bootstrap (2,000)
Outputs: results/features_compare.csv (committed), results/features_beta.json.
Usage: OMP_NUM_THREADS=1 python3 -I compare_features.py
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
TENNIS = HERE.parent
for p in (str(TENNIS), str(TENNIS / "edge"), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
import edge as E  # noqa: E402
import features as FT  # noqa: E402

RES = HERE / "results"
NEW_M = ["ret_prev", "wo_prev", "opp_ret_prev", "ret_recent", "ret365", "surf_switch", "indoor_switch",
         "weeks_streak", "min7"]
SC = {"ret365": 2.0, "weeks_streak": 4.0, "min7": 120.0}


def new_design(fr, market):
    cols, names = [], []
    for c in NEW_M:
        a = fr[f"a_{c}"].to_numpy(float) / SC.get(c, 1.0)
        b = fr[f"b_{c}"].to_numpy(float) / SC.get(c, 1.0)
        if market == "m":
            cols.append(a - b)
            names.append(f"d_{c}")
        else:
            cols.append(a + b)
            names.append(f"s_{c}")
    if market == "t":
        ind = fr["indoor"].fillna(0).to_numpy(float)
        cols += [ind, fr["indoor_known"].to_numpy(float) - ind, fr["carpet"].to_numpy(float)]
        names += ["indoor", "outdoor_known", "carpet"]
    return np.column_stack(cols), names


def run(fr, tr, te, market):
    out = {}
    trf, tef = fr[tr].reset_index(drop=True), fr[te].reset_index(drop=True)
    mi, p, y, _ = E.stack(trf, market)
    off, D, names = E.design(trf, market, E.VARIANTS["cal_all"], mi, p)
    Z, zn = new_design(trf, market)
    b0 = E.fit_logit(off, D, y)
    b1 = E.fit_logit(off, np.c_[D, Z[mi]], y)
    mi2, p2, y2, _ = E.stack(tef, market)
    off2, D2, _ = E.design(tef, market, E.VARIANTS["cal_all"], mi2, p2)
    Z2, _ = new_design(tef, market)
    q0 = E.predict_logit(off2, D2, b0)
    q1 = E.predict_logit(off2, np.c_[D2, Z2[mi2]], b1)
    out.update(mi=mi2, y=y2, q0=q0, q1=q1, beta=dict(zip(names + zn, map(float, b1))), te=tef)
    return out


def boot(mi, l0, l1, B=2000, seed=7):
    um, g = np.unique(mi, return_inverse=True)
    d = np.bincount(g, l1 - l0, len(um))
    c = np.bincount(g, minlength=len(um)).astype(float)
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(B):
        w = rng.integers(0, len(um), len(um))
        bs.append(d[w].sum() / c[w].sum())
    return d.sum() / c.sum(), np.percentile(bs, 2.5), np.percentile(bs, 97.5), len(um)


def main():
    t0 = time.time()
    fr = E.load_frame()
    t = FT.load_table(improved=True)
    mf = FT.match_features(t)
    for s in ("a", "b"):
        mf[f"{s}_ret_recent"] = np.exp(-mf[f"{s}_ret_days"] / 30.0)
    fr = fr.merge(mf, on="row_id", how="left", suffixes=("", "_imp"))
    print("frame", fr.shape, round(time.time() - t0), "s", flush=True)
    yr = fr.year.to_numpy()
    d_ord = fr.day_ord.to_numpy()
    rows, betas = [], {}
    for stage, tr, te in (("dev 2021-2022", (yr >= 2016) & (yr <= 2020), (yr >= 2021) & (yr <= 2022)),
                          ("test 2023-2026", (yr >= 2016) & (yr <= 2022), (yr >= 2023) & (d_ord <= E.TEST_END))):
        for market in ("m", "t"):
            r = run(fr, tr, te, market)
            l0, b0 = E.scores(r["q0"], r["y"])
            l1, b1 = E.scores(r["q1"], r["y"])
            d, lo, hi, n = boot(r["mi"], l0, l1)
            db, blo, bhi, _ = boot(r["mi"], b0, b1)
            rows.append({"stage": stage, "market": {"m": "handicap", "t": "total"}[market], "slice": "all",
                         "matches": n, "cells": len(r["y"]), "logloss_v2": l0.mean(), "logloss_v2_plus_new": l1.mean(),
                         "d_logloss": d, "d_ll_lo": lo, "d_ll_hi": hi, "brier_v2": b0.mean(),
                         "brier_v2_plus_new": b1.mean(), "d_brier": db, "d_br_lo": blo, "d_br_hi": bhi})
            lg = r["te"].lg.to_numpy()[r["mi"]]
            for gi, gname in enumerate(E.GROUPS):
                s = lg == gi
                if s.sum() < 100:
                    continue
                d, lo, hi, n = boot(r["mi"][s], l0[s], l1[s], B=1000)
                rows.append({"stage": stage, "market": {"m": "handicap", "t": "total"}[market], "slice": gname,
                             "matches": n, "cells": int(s.sum()), "logloss_v2": l0[s].mean(),
                             "logloss_v2_plus_new": l1[s].mean(), "d_logloss": d, "d_ll_lo": lo, "d_ll_hi": hi})
            betas[f"{stage}|{market}"] = r["beta"]
            print(stage, market, round(time.time() - t0), "s", flush=True)
    res = pd.DataFrame(rows)
    RES.mkdir(exist_ok=True)
    res.to_csv(RES / "features_compare.csv", index=False)
    (RES / "features_beta.json").write_text(json.dumps({"variants_tried": ["v2 (cal_all)", "v2 + new facts"],
                                                        "betas": betas}, indent=1))
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(res.round(5).to_string())
    print("done", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
