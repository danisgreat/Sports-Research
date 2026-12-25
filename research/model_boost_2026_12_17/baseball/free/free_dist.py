"""Score distribution of the bookmaker-free baseball model: ../model.py's joint_final with a run-variance that may depend
on the expected total (NB size x (E total / 8.8) ** c). Pure numpy/scipy, used by the research runs and by predict_free."""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from scipy.special import expit

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))
import model  # noqa: E402

GRID = model.GRID
REF = 8.8


def joint_final(lh, la, dp, sched=None, c=0.0, calibrate=True):
    """[n, GRID, GRID] final-score pmf (home, away). c = 0 reproduces model.joint_final exactly."""
    lh, la = np.asarray(lh, float), np.asarray(la, float)
    n = len(lh)
    S = np.full(n, 9.0) if sched is None else np.asarray(sched, float)
    f = (S - 1) / S
    size = (dp.size if np.isfinite(dp.size) else 1e6) * ((lh + la) / REF) ** c
    K = 16
    W = model.walkoff_matrix(K)
    nodes = model.gamma_nodes(dp.s2)
    J = np.zeros((n, GRID, GRID))
    tie = np.zeros((n, GRID))
    tri = np.tril(np.ones((GRID, GRID), bool), -1)
    for g in nodes:
        P8 = model.nb_pmf(lh * f * g, size * f)
        Q = model.nb_pmf(lh * (1 - f) * g, size * (1 - f), K)
        PA = model.nb_pmf(la * g, size)
        J8 = P8[:, :, None] * PA[:, None, :]
        J += np.where(tri, J8, 0.0)
        for j in range(GRID):
            col = J8[:, : j + 1, j]
            conv = np.zeros((n, j + 1 + K))
            for k in range(K):
                conv[:, k: k + j + 1] += col * Q[:, k: k + 1]
            J[:, :j, j] += conv[:, :j]
            tie[:, j] += conv[:, j]
            margin = conv[:, j + 1: j + K] @ W[1:K, :]
            for w in range(1, K):
                if j + w < GRID:
                    J[:, j + w, j] += margin[:, w]
    J /= len(nodes)
    tie /= len(nodes)
    J[:, np.arange(GRID), np.arange(GRID)] += tie * dp.tie_keep
    move = tie * (1 - dp.tie_keep)
    px = expit(math.log(dp.x_home / (1 - dp.x_home)) + dp.x_beta * np.log(lh / la))
    E = dp.extras if dp.extras is not None else model.default_extras()
    for w in range(E.shape[0]):
        for l in range(E.shape[1]):
            if E[w, l] <= 0:
                continue
            for t in range(GRID - max(w, l)):
                m = move[:, t] * E[w, l]
                J[:, t + w, t + l] += m * px
                J[:, t + l, t + w] += m * (1 - px)
    J = J / J.sum(axis=(1, 2), keepdims=True)
    return model.apply_calibration(J, dp) if calibrate else J


_k = np.arange(GRID)
_TOT = (_k[:, None] + _k[None, :]).ravel()
_MAR = (_k[:, None] - _k[None, :]).ravel() + GRID - 1
LG = np.arange(math.log(1.2), math.log(14.0), 0.09)     # grid of log mean runs


def grid_joint(dp, sched, c=0.0, calibrate=True):
    """Joint pmfs on the LG x LG grid of regulation means: [m, m, GRID, GRID]."""
    m = len(LG)
    a, b = np.meshgrid(np.exp(LG), np.exp(LG), indexing="ij")
    return joint_final(a.ravel(), b.ravel(), dp, np.full(m * m, float(sched)), c, calibrate).reshape(m, m, GRID, GRID)


def _cell(lh, la):
    x = np.clip((np.log(lh) - LG[0]) / 0.09, 0, len(LG) - 1.001)
    y = np.clip((np.log(la) - LG[0]) / 0.09, 0, len(LG) - 1.001)
    i, j = x.astype(int), y.astype(int)
    return i, j, x - i, y - j


def mean_joint(Jg, lh, la):
    """Average joint pmf of many games, by bilinear weights on the grid."""
    m = len(LG)
    i, j, u, v = _cell(np.asarray(lh, float), np.asarray(la, float))
    w = np.zeros((m, m))
    for di, dj, q in ((0, 0, (1 - u) * (1 - v)), (1, 0, u * (1 - v)), (0, 1, (1 - u) * v), (1, 1, u * v)):
        np.add.at(w, (i + di, j + dj), q)
    return np.tensordot(w / w.sum(), Jg, axes=2)


def tables(dp, sched, c=0.0):
    """(total pmf, margin pmf) on the LG x LG grid: [m, m, 81] each."""
    m = len(LG)
    J = grid_joint(dp, sched, c).reshape(m * m, -1)
    T = np.zeros((m * m, 2 * GRID - 1))
    D = np.zeros((m * m, 2 * GRID - 1))
    for i in range(2 * GRID - 1):
        T[:, i] = J[:, _TOT == i].sum(1)
        D[:, i] = J[:, _MAR == i].sum(1)
    return T.reshape(m, m, -1).astype(np.float32), D.reshape(m, m, -1).astype(np.float32)


def look(tab, lh, la):
    """Bilinear interpolation of a [m, m, k] table at (lh, la)."""
    i, j, u, v = _cell(lh, la)
    u, v = u[:, None], v[:, None]
    return (tab[i, j] * (1 - u) * (1 - v) + tab[i + 1, j] * u * (1 - v) + tab[i, j + 1] * (1 - u) * v
            + tab[i + 1, j + 1] * u * v)
