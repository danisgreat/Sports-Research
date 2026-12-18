"""Deployable pieces of the soccer improvement layer (pure Python + numpy; shared by the experiments, the export and
predict_improved.py).

The layer re-estimates each family's expected count from the base model's two means and walk-forward "over/under the
model" tendencies of the competition and of both teams (exponential time decay, shrunk toward 0):

    log mean = b0 + b1 log m1 + b2 log m2 + b3 comp_offset + b4 (team_offset_home + team_offset_away) [+ other terms]
    comp_offset = log((sum y + K g) / (sum m + K g)) over the competition's earlier games, each weighted exp(-age/tau)

then the count distribution is negative binomial (size r) with a per-line logistic (Platt) recalibration, as in the
base model. All coefficients are fitted on earlier years only (walk-forward) and the committed "final" fit uses the
six years to 15 Dec 2026.
"""
from __future__ import annotations

import math

import numpy as np

COLS_BASE = ("lm1", "lm2")


def offset(state, key, day, tau, K, g):
    """(offset, effective n) of one entity from its state row {sy, sm, sn, last} at `day` (days since 1970)."""
    if state is None or key not in state:
        return 0.0, 0.0
    sy, sm, sn, last = state[key]
    dec = math.exp(-(day - last) / tau) if last > 0 else 1.0
    return math.log((sy * dec + K * g) / (sm * dec + K * g)), sn * dec


def design_row(fam, s, m1, m2, offs, cross=None):
    """Column dict of the GLM layer for one game. offs: dict co, toh, toa, cn, tnh, tna (and disp if used)."""
    x = {"lm1": math.log(m1), "lm2": math.log(m2), "co": offs["co"]}
    if s["team"] == "sum":
        x["to"] = offs["toh"] + offs["toa"]
    elif s["team"] == "sep":
        x["toh"], x["toa"] = offs["toh"], offs["toa"]
    if s.get("nint"):
        x["co_n"] = offs["co"] * math.log1p(offs["cn"]) / 6
        if "to" in x:
            x["to_n"] = x["to"] * math.log1p(min(offs["tnh"], offs["tna"])) / 4
    if s.get("disp"):
        x["disp"] = offs.get("disp", 0.0)
    if s.get("cross"):
        for g2 in ("ft", "fh", "corners"):
            if g2 != fam:
                x["x" + g2] = math.log(cross[g2])
    return x


def glm_mean(fit, x):
    eta = fit["b"][0] + sum(b * x[c] for b, c in zip(fit["b"][1:], fit["cols"]))
    return math.exp(eta)
