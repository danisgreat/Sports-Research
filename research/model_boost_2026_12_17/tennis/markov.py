"""Exact point -> game -> set -> match Markov chain for tennis game counts.

For serve-point win probabilities pA (A serving) and pB (B serving) this returns the exact joint distribution of
(games won by A, games won by B) in a completed match. Tiebreaks count as one game (7-6). Formats:
best_of 3 or 5; final set decided by a tiebreak at 6-6 (tb_at=6), at 12-12 (tb_at=12) or by two clear games
(tb_at=0, truncated at MAX_ADV games a side, mass folded into the last cell). The first server of the match is a coin
flip. Everything is vectorised over a batch of (pA, pB) pairs, so a whole grid is built at once.
"""
from __future__ import annotations

import numpy as np

MAX_ADV = 16  # advantage final set truncated at 16-14 / 14-16 (probability beyond is negligible)


def hold(p):
    """P(server wins a standard game) for serve-point probability p."""
    q = 1 - p
    deuce = p * p / (1 - 2 * p * q)
    return p**4 * (1 + 4 * q + 10 * q * q) + 20 * p**3 * q**3 * deuce


def tiebreak(pa, pb, first_to=7):
    """P(A wins a tiebreak) when A serves the first point. Serve order A, B, B, A, A, B, B, ..."""
    n = pa.shape[0]
    T = first_to
    # P[i, j] = prob of reaching i points A, j points B (before either reaches T with lead)
    P = np.zeros((n, T + 1, T + 1))
    P[:, 0, 0] = 1.0
    win = np.zeros(n)
    for tot in range(0, 2 * T - 1):
        for i in range(max(0, tot - (T - 1)), min(tot, T - 1) + 1):
            j = tot - i
            if j > T - 1 or i > T - 1:
                continue
            if i == T - 1 and j == T - 1:
                continue
            k = i + j
            a_serves = (k % 4 == 0) or (k % 4 == 3)
            pw = np.where(a_serves, pa, 1 - pb)
            m = P[:, i, j]
            if i + 1 == T:
                win += m * pw
            else:
                P[:, i + 1, j] += m * pw
            if j + 1 < T:
                P[:, i, j + 1] += m * (1 - pw)
    # at (T-1, T-1): k = 2T-2 even; from then pairs of points alternate servers: (A or B) then the other.
    m = P[:, T - 1, T - 1]
    k = 2 * T - 2
    # two-point cycle: point k server, point k+1 server
    s1 = (k % 4 == 0) or (k % 4 == 3)
    s2 = ((k + 1) % 4 == 0) or ((k + 1) % 4 == 3)
    w1 = pa if s1 else 1 - pb
    w2 = pa if s2 else 1 - pb
    ww = w1 * w2
    ll = (1 - w1) * (1 - w2)
    win += m * ww / (ww + ll)
    return win


def set_dist(pa, pb, tb_at=6, cap=MAX_ADV):
    """Joint distribution over final set scores when A serves first.

    Returns array S[n, G, G] (games A, games B), and parity of the number of games (tiebreak counts as one game)
    is implied by the score. G = 8 for tb_at=6; larger otherwise.
    """
    n = pa.shape[0]
    ha, hb = hold(pa), hold(pb)
    if tb_at == 6:
        G = 8
        lim = 6
    elif tb_at == 12:
        G = 14
        lim = 12
    else:
        G = cap + 1
        lim = cap - 1
    tbA = tiebreak(pa, pb) if tb_at else None  # A serves first point of the TB when A served game 1 and 12 games played
    tbB = None
    if tb_at:
        # after lim-lim, 2*lim games played (even) so the set's first server serves first in the tiebreak
        tbB = tbA
    S = np.zeros((n, G, G))
    P = np.zeros((n, G, G))
    P[:, 0, 0] = 1.0
    for tot in range(0, 2 * G):
        for i in range(0, min(tot, G - 1) + 1):
            j = tot - i
            if j < 0 or j > G - 1:
                continue
            m = P[:, i, j]
            if not m.any():
                continue
            # terminal?
            done = False
            if (i >= 6 or j >= 6) and abs(i - j) >= 2 and not (tb_at == 6 and (i == 7 or j == 7) and abs(i - j) == 1):
                done = True
            if tb_at == 6 and ((i == 7 and j == 5) or (i == 5 and j == 7) or (i == 7 and j == 6) or (i == 6 and j == 7)):
                done = True
            if tb_at == 12 and ((i == 13 and j == 12) or (i == 12 and j == 13)):
                done = True
            if done:
                S[:, i, j] += m
                continue
            if tb_at and i == lim and j == lim:
                S[:, i + 1, j] += m * tbA
                S[:, i, j + 1] += m * (1 - tbA)
                continue
            if not tb_at and (i >= cap - 1 or j >= cap - 1):
                # truncation: split by who is ahead / evenly
                S[:, min(i + 1, G - 1) if i >= j else i, j if i >= j else min(j + 1, G - 1)] += m
                continue
            a_serves = (i + j) % 2 == 0
            pw = ha if a_serves else 1 - hb
            if i + 1 < G:
                P[:, i + 1, j] += m * pw
            if j + 1 < G:
                P[:, i, j + 1] += m * (1 - pw)
    return S


def match_dist(pa, pb, best_of=3, tb_at_final=6, gmax=None, split=False, by_sets=False):
    """Joint distribution of (games A, games B) for the completed match; coin-flip first server.

    Returns M[n, gmax, gmax]; with split=True also MA, the part of M in which A wins the match; with by_sets=True
    also a dict {number of sets played: part of M} (and MA by sets when split is also set).
    """
    pa = np.atleast_1d(np.asarray(pa, float))
    pb = np.atleast_1d(np.asarray(pb, float))
    n = pa.shape[0]
    need = (best_of + 1) // 2
    # set distributions with A serving first / B serving first
    SA = set_dist(pa, pb, 6)
    SB = np.transpose(set_dist(pb, pa, 6), (0, 2, 1))
    if tb_at_final == 6:
        FA, FB = SA, SB
    else:
        FA = set_dist(pa, pb, tb_at_final)
        FB = np.transpose(set_dist(pb, pa, tb_at_final), (0, 2, 1))
    if gmax is None:
        gmax = 7 * best_of + 1 if tb_at_final == 6 else 7 * (best_of - 1) + FA.shape[1] + 1
    out = np.zeros((n, gmax, gmax))
    out_a = np.zeros((n, gmax, gmax))
    parts, parts_a = {}, {}
    # state: (sets A, sets B, server-first-of-next-set flag) -> array [n, gmax, gmax] of games
    states = {(0, 0, 0): None, (0, 0, 1): None}
    init = np.zeros((n, gmax, gmax))
    init[:, 0, 0] = 0.5
    states = {(0, 0, 0): init, (0, 0, 1): init.copy()}  # flag 0 = A serves first
    for _ in range(best_of):
        new = {}
        for (sa, sb, fl), acc in states.items():
            final = sa == need - 1 and sb == need - 1
            if final:
                D = FA if fl == 0 else FB
            else:
                D = SA if fl == 0 else SB
            G = D.shape[1]
            for i in range(G):
                for j in range(G):
                    w = D[:, i, j]
                    if not w.any():
                        continue
                    if i == j:
                        continue
                    na, nb = (sa + 1, sb) if i > j else (sa, sb + 1)
                    nfl = fl ^ ((i + j) % 2)
                    shifted = np.zeros_like(acc)
                    shifted[:, i:, j:] = acc[:, : gmax - i, : gmax - j]
                    shifted *= w[:, None, None]
                    if na == need or nb == need:
                        out += shifted
                        ns_ = na + nb
                        parts[ns_] = parts.get(ns_, 0) + shifted
                        if na == need:
                            out_a += shifted
                            parts_a[ns_] = parts_a.get(ns_, 0) + shifted
                    else:
                        key = (na, nb, nfl)
                        if key in new:
                            new[key] += shifted
                        else:
                            new[key] = shifted
        states = new
        if not states:
            break
    if by_sets:
        return (out, out_a, parts, parts_a) if split else (out, parts)
    return (out, out_a) if split else out


if __name__ == "__main__":
    import time
    t = time.time()
    p = np.array([0.62, 0.65, 0.70])
    M = match_dist(p, np.array([0.62, 0.60, 0.70]), 3, 6)
    print(M.sum(axis=(1, 2)), time.time() - t)
    g = np.arange(M.shape[1])
    tot = (M * (g[:, None] + g[None, :])).sum(axis=(1, 2))
    mar = (M * (g[:, None] - g[None, :])).sum(axis=(1, 2))
    print("mean total", tot, "mean margin", mar)
    M5 = match_dist(p, p, 5, 0)
    print(M5.sum(axis=(1, 2)), M5.shape)
