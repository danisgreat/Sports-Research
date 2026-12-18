"""Per-game evaluation frames for the improvement round, from the private tables of the earlier rounds.

    frames(lab, fam, when) -> {variant: DataFrame}

One row per game with a line of that kind (primary source per period, as in market/market_models.primary): the market's
de-margined probability (pmk), the outcome y (home covers / over; NaN on a push), the score-model probability at the
line for each availability variant (base, lag, rep_eve, rep_day; rep_* only from 19 Oct 2021, the first official
injury reports - before that they are the oracle and are replaced by lag), the improve_lib features, and predict_best's
own p (as validate_best.py computes it) for the same variant.
"""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BB = HERE.parent
for p in (HERE, BB / "best", BB / "market", BB):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import improve_lib as IL  # noqa: E402
import market_models as MM  # noqa: E402
import validate_best as VB  # noqa: E402

REP_START = "2021-10-19"
COMP = {"NBA": MM.NBA, "NCAA": MM.NCAA, "WNBA": MM.WNBA}
VARIANTS = {"NBA": ("base", "lag", "rep_eve", "rep_day"), "NCAA": ("base",), "WNBA": ("base",)}


@lru_cache(maxsize=1)
def games():
    g, banks = VB.load()
    early = (g.date.astype(str) < REP_START).to_numpy()
    for s in ("rep_eve", "rep_day"):
        for a in ("m", "t"):
            g.loc[early, f"sh_{a}_{s}"] = g.loc[early, f"sh_{a}_lag"]
    return g, banks


@lru_cache(maxsize=1)
def pace_mu():
    g, _ = games()
    d = g.loc[g.period.eq("dev")]
    out = {lab: float(np.nanmean(np.r_[d.loc[d.clab.eq(lab), "x_pace_h"], d.loc[d.clab.eq(lab), "x_pace_a"]]))
           for lab in ("NBA", "NCAA")}
    w = g.loc[g.clab.eq("WNBA")]                      # WNBA: no development years; mean of its own lagged inputs
    out["WNBA"] = float(np.nanmean(np.r_[w.x_pace_h, w.x_pace_a]))
    return out


def add_features(f, g, fam, v, lab):
    x = g.set_index("game_id").reindex(f.game_id)
    a = "m" if fam == "S" else "t"
    mu = x[f"gbm_{a}"].to_numpy() + x[f"sh_{a}_{v}"].fillna(0).to_numpy()
    sd = x[f"sd_{a}"].to_numpy()
    feats = IL.features(fam, f.L.to_numpy(), mu, sd, f.pm.to_numpy(), x[f"sh_{a}_{v}"].fillna(0).to_numpy(),
                        np.minimum(x.x_n_h.fillna(0), x.x_n_a.fillna(0)).to_numpy(), x.x_playoff.to_numpy(),
                        x.x_b2b_h.to_numpy(), x.x_b2b_a.to_numpy(), x.x_rest_h.to_numpy(), x.x_rest_a.to_numpy(),
                        x.x_pace_h.to_numpy(), x.x_pace_a.to_numpy(), x.x_comp_mu.to_numpy(), pace_mu()[lab],
                        x[f"x_r{a}"].to_numpy(), x[f"x_r{a}_fast"].to_numpy(), x[f"x_r{a}_slow"].to_numpy())
    f = f.copy()
    for k, val in feats.items():
        f["F_" + k] = val
    f["mu"] = mu
    f["sd"] = sd
    # the other line of the same game (close for an open frame and vice versa): data-quality checks only
    f["L_close"] = (x.spread_home if fam == "S" else x.total).to_numpy(float)
    f["L_open"] = (x.spread_open if fam == "S" else x.total_open).to_numpy(float)
    return f


@lru_cache(maxsize=None)
def frames(lab, fam, when):
    g, banks = games()
    gc = g.loc[g.clab.eq(lab)]
    out = {}
    for v in VARIANTS[lab]:
        f = VB.variant_frame(gc, banks, v, fam, when)
        out[v] = f
    ok = out["base"].y.notna().to_numpy() & np.isfinite(out["base"].pm.to_numpy())
    for v in out:
        out[v] = add_features(out[v].loc[ok].reset_index(drop=True), g, fam, v, lab)
        f = out[v]
        bl, use = VB.blend_vec(f, lab, fam, when, COMP[lab])
        f["p_best"] = bl if (bl is not None and use) else f.pmk.to_numpy()
        f["best_blend_used"] = bool(use) if bl is not None else False
    return out
