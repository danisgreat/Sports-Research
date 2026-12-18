#!/usr/bin/env python3
"""Improvement round, MODEL agent, round 2: the DATA agent's features (../improve_data/features.py), development only.

    OMP_NUM_THREADS=1 python3 round2_data.py      # results/improve_round2_dev.csv

Adds, on development data only, the improve_data features that cover the historical years:
  venue_total_rel   ground scoring effect (shrunk, earlier games)        -> totals
  venue_margin_rel  ground home-margin effect (shrunk, earlier games)    -> margins
  ump_total_rel     field-umpire scoring effect (AFL, earlier games)     -> totals
(the named-selection columns cover 10 AFL games in 2020 and 89 AFLW games in 2026: too few to fit or test).
1. Score model: on top of round 1's chosen corrections, walk-forward, development years 2016-2022 (grid log loss).
2. Market residual at the Betfair close: leave-one-season-out development log loss against round 1's frozen choice.
The test years are touched only if a feature wins on development (then by the same frozen protocol).
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(SPORT, "improve_data"), HERE]
import score_improve as S  # noqa: E402
import market_improve as MI  # noqa: E402
import features as F  # noqa: E402  (improve_data)

RES = S.RES


def main():
    ft = F.load_feature_table()
    ft["key"] = ft.comp + "|" + ft.date.astype(str) + "|" + ft.home + "|" + ft.away
    ft = ft.drop_duplicates("key").set_index("key")
    ch = json.load(open(os.path.join(RES, "improve_score_choice.json")))
    d, mu = S.I.load_base()
    ok = np.isfinite(mu).all(axis=1)
    f = S.feature_frame(d, mu, S.aflw_rating(d, ch["aflw_params"]))
    key = d.comp + "|" + d.date.astype(str) + "|" + d.home + "|" + d.away
    for c in ("venue_total_rel", "venue_margin_rel", "ump_total_rel"):
        f["d_" + c] = key.map(ft[c]).fillna(0.0).to_numpy(float)
    f["d_vt"] = f.d_venue_total_rel * mu[:, 1]
    f["d_ut"] = f.d_ump_total_rel * mu[:, 1]
    f["d_vm"] = f.d_venue_margin_rel * mu[:, 1]
    S.GROUPS["DATA_T"] = [("t", ["d_vt", "d_ut"])]
    S.GROUPS["DATA_M"] = [("m", ["d_vm"])]
    mu_pre = mu.copy()
    if "AFLW_SWAP_M" in ch["chosen"]:
        mu_pre[:, 0] += f.aflw_dm.to_numpy() / 3.0
    yr = d.year.to_numpy()
    dev_rows = np.where(ok & np.isin(yr, S.DEV_YEARS))[0]
    base = [g for g in ch["chosen"] if g in S.GROUPS and not g.startswith("DATA")]
    out = []
    for extra in ([], ["DATA_T"], ["DATA_M"], ["DATA_T", "DATA_M"]):
        mu2, _ = S.corrected(d, mu_pre, f, base + extra, S.ALL_YEARS)
        ll, br, _ = S.grid_ll(d, mu2, dev_rows)
        out.append(dict(level="score model (dev 2016-2022 grid log loss)", candidate="+".join(base + extra), dev_logloss=ll))
        print(out[-1], flush=True)
    # market residual, close, development LOSO
    r = pd.read_csv(os.path.join(S.OUT, "rows_improve.csv.gz"))
    t = pd.read_csv(os.path.join(S.PRIV, "market", "table.csv")).set_index("gi")
    rk = r.gi.map(t.comp + "|" + t.date + "|" + t.home + "|" + t.away)
    for c in ("venue_total_rel", "venue_margin_rel", "ump_total_rel"):
        r[c] = rk.map(ft[c]).fillna(0.0).to_numpy(float) * 100
    close = r[(r.snap == "close") & r.dev].reset_index(drop=True)
    fr = json.load(open(os.path.join(RES, "improve_frozen.json")))
    cands = {"HANDICAP": {"H7_gap_venue_margin": ["gap", "venue_margin_rel"], "H8_venue_margin": ["venue_margin_rel"]},
             "TOTAL": {"T4_gap2_venue_ump": ["gap2", "venue_total_rel", "ump_total_rel"], "T5_venue_ump": ["venue_total_rel", "ump_total_rel"]}}
    for fam, cc in cands.items():
        D = close[close.fam == fam].reset_index(drop=True)
        ref = fr["choice"][fam]["dev_logloss"] if fr["choice"][fam]["use_improved"] else fr["choice"][fam]["dev_logloss_best"]
        out.append(dict(level=f"market residual {fam} (dev LOSO log loss)", candidate="round 1 frozen choice", dev_logloss=ref))
        for name, cols in cc.items():
            for lam in MI.LAMS:
                ll = MI.loso(D, cols, lam)
                out.append(dict(level=f"market residual {fam} (dev LOSO log loss)", candidate=name, lam=lam, dev_logloss=ll,
                                beats_round1=ll < ref))
                print(out[-1], flush=True)
    df = pd.DataFrame(out)
    df.to_csv(os.path.join(RES, "improve_round2_dev.csv"), index=False)


if __name__ == "__main__":
    main()
