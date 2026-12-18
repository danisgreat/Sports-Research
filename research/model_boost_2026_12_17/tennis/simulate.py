"""Vectorised Monte Carlo of tennis matches (independent check of the exact chain in markov.py).

simulate(pa, pb, best_of, tb_at, rng) plays one match per element of pa/pb game by game: each service game is won
with the closed-form hold probability of its server, each tiebreak with the exact tiebreak probability for whoever
serves its first point (both are exact functions of the serve-point probabilities, so this is the same process as a
point-by-point simulation at a fraction of the cost). Serve rotation: games alternate; the player who served first
in a tiebreak receives first in the next set. Returns games won by A, games won by B, whether A won the match and the number of sets played.
"""
from __future__ import annotations

import numpy as np

from markov import hold, tiebreak


def simulate(pa, pb, best_of, tb_at, rng):
    n = pa.shape[0]
    need = (best_of + 1) // 2
    ha, hb = hold(pa), hold(pb)
    tb_a_first = tiebreak(pa, pb)  # P(A wins TB | A serves first point)
    tb_b_first = 1 - tiebreak(pb, pa)  # P(A wins TB | B serves first point)
    ga = np.zeros(n, np.int32)
    gb = np.zeros(n, np.int32)
    sa = np.zeros(n, np.int32)
    sb = np.zeros(n, np.int32)
    i = np.zeros(n, np.int32)
    j = np.zeros(n, np.int32)
    set_first = rng.integers(0, 2, n).astype(np.int32)  # 0: A serves the first game of the set
    done = np.zeros(n, bool)
    while not done.all():
        act = ~done
        final = (sa == need - 1) & (sb == need - 1)
        tbn = np.where(final, tb_at, 6)
        is_tb = (tbn > 0) & (i == tbn) & (j == tbn)
        server = (set_first + i + j) % 2
        p_game = np.where(server == 0, ha, 1 - hb)
        p_tb = np.where(server == 0, tb_a_first, tb_b_first)
        p = np.where(is_tb, p_tb, p_game)
        wa = rng.random(n) < p
        i = i + (wa & act)
        j = j + (~wa & act)
        hi = np.maximum(i, j)
        lead = np.abs(i - j)
        set_won = act & (is_tb | ((hi >= 6) & (lead >= 2)))
        if set_won.any():
            sa = sa + (set_won & (i > j))
            sb = sb + (set_won & (j > i))
            ga = ga + np.where(set_won, i, 0)
            gb = gb + np.where(set_won, j, 0)
            set_first = np.where(set_won, (set_first + i + j) % 2, set_first)
            i = np.where(set_won, 0, i)
            j = np.where(set_won, 0, j)
            done = done | (sa == need) | (sb == need)
    return ga, gb, sa == need, sa + sb
