"""Line-anchored score distributions for American football (improvement round, 18 December 2026).

Pure numpy, no network, no private files: predict_improved.py and validate_improved.py both use these functions.

The idea (owner decision of 18 Dec 2026: bookmaker lines may be model inputs): when a request carries a spread or a
total, the market's line is a better centre for the score distribution than the score model's own mean (the score model
loses to the line in every segment out of time). So the margin (total) distribution is a discrete Student-t centred on
the line, with a scale that grows with the size of the line (and, for the margin, with the total line when one is given),
times key-number weights over |margin| (over the total), all fitted on earlier seasons' closing lines and results. It
gives two things the line alone does not:
  - P(push) on whole-number lines (key numbers 3, 7, 10, 14 ... sit on the line, not on the model's mean), and
  - P(win) for a WINNER contract when the same request carries the spread.
Optionally a logistic stack combines the anchored value with the score model's own value (weights fitted on earlier
seasons only).
"""
from __future__ import annotations

import numpy as np

MR = np.arange(-120, 121)
TR = np.arange(0, 181)
LEVEL = {"NFL": 44.0, "PRE": 37.0, "NCAA": 54.0}  # total-line centring for the margin-scale term
_AM = np.abs(MR)


def t_kernel(z, nu):
    return (1 + z * z / nu) ** (-(nu + 1) / 2)


def margin_pmf(mu, s, w_key, nu):
    mu, s = np.atleast_1d(np.asarray(mu, float)), np.atleast_1d(np.asarray(s, float))
    w = np.ones(len(MR))
    inside = _AM <= 60
    w[inside] = np.asarray(w_key, float)[_AM[inside]]
    f = t_kernel((MR[None, :] - mu[:, None]) / s[:, None], nu) * w[None, :]
    return f / f.sum(1, keepdims=True)


def total_pmf(mu, s, w_key, nu):
    mu, s = np.atleast_1d(np.asarray(mu, float)), np.atleast_1d(np.asarray(s, float))
    f = t_kernel((TR[None, :] - mu[:, None]) / s[:, None], nu) * np.asarray(w_key, float)[None, :]
    return f / f.sum(1, keepdims=True)


def margin_scale(th, L_home, T_line, grp):
    """th = (a, b, c): s = a + b*|L|/10 + c*(T - level)/10; T missing -> the level (term 0)."""
    L = np.atleast_1d(np.asarray(L_home, float))
    T = np.atleast_1d(np.asarray(T_line, float)) if T_line is not None else np.full(len(L), np.nan)
    ex = np.where(np.isfinite(T), (T - LEVEL[grp]) / 10.0, 0.0)
    return np.clip(th[0] + th[1] * np.abs(L) / 10 + th[2] * ex, 3.0, 60.0)


def total_scale(th, T_line):
    T = np.atleast_1d(np.asarray(T_line, float))
    return np.clip(th[0] + th[1] * T / 10, 3.0, 60.0)


def anchored_margin(par, L_home, T_line=None):
    """pmf of the home margin centred on the market's expected margin (-home line)."""
    L = np.atleast_1d(np.asarray(L_home, float))
    s = margin_scale(par["thm"], L, T_line, par["grp"])
    return margin_pmf(-L, s, par["wm"], par["nu_m"])


def anchored_total(par, T_line):
    T = np.atleast_1d(np.asarray(T_line, float))
    return total_pmf(T, total_scale(par["tht"], T), par["wt"], par["nu_t"])


def push_margin(pm, L_home):
    L = np.atleast_1d(np.asarray(L_home, float))
    return (pm * (np.abs(MR[None, :] + L[:, None]) < 1e-9)).sum(1)


def push_total(pt, T_line):
    T = np.atleast_1d(np.asarray(T_line, float))
    return (pt * (np.abs(TR[None, :] - T[:, None]) < 1e-9)).sum(1)


def win_tie(pm):
    w, l, t = pm[:, MR > 0].sum(1), pm[:, MR < 0].sum(1), pm[:, MR == 0].sum(1)
    return w / np.maximum(w + l, 1e-12), t


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def sigm(z):
    return 1.0 / (1.0 + np.exp(-z))


def stack(coef, *ps):
    """logit p = c0 + sum_k c_k * logit(p_k)."""
    z = np.full(np.shape(ps[0]), coef[0], float)
    for c, p in zip(coef[1:], ps):
        z = z + c * logit(p)
    return sigm(z)
