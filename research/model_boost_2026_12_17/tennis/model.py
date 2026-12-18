"""Tennis model: online player ratings -> serve-point probabilities -> exact Markov game-count distribution.

Stage 1 (online, strictly chronological): every match gets pre-match features from results already known on its
playing day (tournament-dated rows become known 21 days after the tournament start, match-dated rows the next day).
Per player and tour pool (men / women, all levels share one pool so players carry ratings from ITF to the Slams):
  * Elo on match wins, overall and per surface (FiveThirtyEight-style K = k0 / (n + 5) ** 0.4), blended;
  * "game Elo": the same update applied to the share of games won (more information per match than win/loss);
  * serve / return point ratings (logit scale, opponent-adjusted, from point statistics when the source has them);
  * games-per-set and tiebreak-per-set tendencies (from set scores, every level).
Stage 2 (refit each 1 January): x_sum = logit(pA) + logit(pB) (serve dominance of the match) and
x_diff = logit(pA) - logit(pB) (strength gap) are linear in the stage-1 features; both carry Gaussian uncertainty
(integrated by Gauss-Hermite quadrature). Parameters are fitted by maximum likelihood of the observed joint game
score (games A, games B) under the exact Markov chain (markov.py), so margin, total and their dependence come from
one coherent distribution.
"""
from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

SURF = {"Hard": 0, "Clay": 1, "Grass": 2, "Carpet": 3}
LEVEL_GROUP = {"ITF": 0, "UTR": 0, "CH": 1, "CHQ": 1, "W125": 1, "W125Q": 1, "T": 2, "TQ": 2, "GQ": 2, "D": 2,
               "O": 2, "F": 2, "G": 3}
LOG10 = math.log(10) / 400.0

DEFAULT_ELO = dict(k0=250.0, shape=0.4, blend=0.5, kg=900.0, init_itf=1400.0, init_ch=1500.0, init_t=1550.0,
                   eta_sr=0.06, eta_gs=0.06)


def k_factor(k0, n, shape):
    return k0 / (n + 5.0) ** shape


@dataclass
class Player:
    elo: float
    gelo: float
    n: int = 0
    elo_s: list = field(default_factory=lambda: [None] * 4)
    gelo_s: list = field(default_factory=lambda: [None] * 4)
    n_s: list = field(default_factory=lambda: [0] * 4)
    sv: float = 0.0
    rt: float = 0.0
    n_st: int = 0
    gps: float = 0.0
    tbr: float = 0.0
    n_set: int = 0
    last: int = 0


class Ratings:
    """Online state. 'update' applies one completed match; 'features' reads the pre-match state."""

    def __init__(self, prm=None):
        self.p = dict(DEFAULT_ELO, **(prm or {}))
        self.players: dict[str, Player] = {}
        # context means (tour, surface) of logit serve-points-won, games per set, tiebreaks per set
        self.ctx_sv: dict = {}
        self.ctx_gps: dict = {}
        self.ctx_tbr: dict = {}

    def get(self, key, level):
        pl = self.players.get(key)
        if pl is None:
            lg = LEVEL_GROUP.get(level, 1)
            init = (self.p["init_itf"], self.p["init_ch"], self.p["init_t"], self.p["init_t"])[lg]
            pl = Player(elo=init, gelo=init)
            self.players[key] = pl
        return pl

    def blend(self, pl, s, which="elo"):
        base = pl.elo if which == "elo" else pl.gelo
        sv = (pl.elo_s if which == "elo" else pl.gelo_s)[s] if s is not None else None
        if sv is None:
            return base
        w = self.p["blend"]
        return w * base + (1 - w) * sv

    def features(self, ka, kb, tour, surf, level, day):
        s = SURF.get(surf)
        a, b = self.get(ka, level), self.get(kb, level)
        ctx = (tour, s)
        gps0 = self.ctx_gps.get(ctx, 9.6)
        tbr0 = self.ctx_tbr.get(ctx, 0.15)
        return (
            self.blend(a, s) - self.blend(b, s),
            self.blend(a, s, "gelo") - self.blend(b, s, "gelo"),
            a.elo - b.elo,
            (a.sv + a.rt) - (b.sv + b.rt),
            (a.sv - a.rt) + (b.sv - b.rt),
            a.gps + b.gps,
            a.tbr + b.tbr,
            math.log1p(a.n), math.log1p(b.n),
            math.log1p(a.n_st), math.log1p(b.n_st),
            math.log1p(a.n_s[s] if s is not None else 0), math.log1p(b.n_s[s] if s is not None else 0),
            min(day - a.last, 400) if a.last else 400, min(day - b.last, 400) if b.last else 400,
            self.ctx_sv.get(ctx, 0.55), gps0, tbr0,
        )

    def update(self, ka, kb, tour, surf, level, day, a_won, ga, gb, nsets, ntb, sa, sb):
        """sa, sb: (serve points won, serve points) for A and B, or None."""
        p = self.p
        s = SURF.get(surf)
        a, b = self.get(ka, level), self.get(kb, level)
        if s is not None:
            for pl in (a, b):
                if pl.elo_s[s] is None:
                    pl.elo_s[s], pl.gelo_s[s] = pl.elo, pl.gelo
        # match Elo
        ea = 1.0 / (1.0 + 10 ** (-(a.elo - b.elo) / 400.0))
        ka_, kb_ = k_factor(p["k0"], a.n, p["shape"]), k_factor(p["k0"], b.n, p["shape"])
        a.elo += ka_ * (a_won - ea)
        b.elo -= kb_ * (a_won - ea)
        share = ga / max(ga + gb, 1)
        eg = 1.0 / (1.0 + 10 ** (-(a.gelo - b.gelo) / 400.0))
        a.gelo += k_factor(p["kg"], a.n, p["shape"]) * (share - eg)
        b.gelo -= k_factor(p["kg"], b.n, p["shape"]) * (share - eg)
        if s is not None:
            es = 1.0 / (1.0 + 10 ** (-(a.elo_s[s] - b.elo_s[s]) / 400.0))
            a.elo_s[s] += k_factor(p["k0"], a.n_s[s], p["shape"]) * (a_won - es)
            b.elo_s[s] -= k_factor(p["k0"], b.n_s[s], p["shape"]) * (a_won - es)
            egs = 1.0 / (1.0 + 10 ** (-(a.gelo_s[s] - b.gelo_s[s]) / 400.0))
            a.gelo_s[s] += k_factor(p["kg"], a.n_s[s], p["shape"]) * (share - egs)
            b.gelo_s[s] -= k_factor(p["kg"], b.n_s[s], p["shape"]) * (share - egs)
            a.n_s[s] += 1
            b.n_s[s] += 1
        a.n += 1
        b.n += 1
        a.last = b.last = day
        ctx = (tour, s)
        # serve / return (logit scale, opponent adjusted)
        if sa is not None and sb is not None:
            m = self.ctx_sv.get(ctx, 0.55)
            m_logit = math.log(m / (1 - m))
            for srv, ret, (w, n) in ((a, b, sa), (b, a, sb)):
                frac = min(max((w + 0.5) / (n + 1.0), 0.05), 0.95)
                res = math.log(frac / (1 - frac)) - (m_logit + srv.sv - ret.rt)
                eta = p["eta_sr"] * (1 + 4.0 / (1 + srv.n_st))
                srv.sv += eta * 0.5 * res
                eta2 = p["eta_sr"] * (1 + 4.0 / (1 + ret.n_st))
                ret.rt -= eta2 * 0.5 * res
                self.ctx_sv[ctx] = 0.999 * m + 0.001 * (w / max(n, 1))
            a.n_st += 1
            b.n_st += 1
        # games per set and tiebreak rate (symmetric match quantities, centred on the context mean)
        if nsets:
            g0 = self.ctx_gps.get(ctx, 9.6)
            t0 = self.ctx_tbr.get(ctx, 0.15)
            gps = (ga + gb) / nsets
            tbr = ntb / nsets
            for pl in (a, b):
                eta = p["eta_gs"] * (1 + 3.0 / (1 + pl.n_set / 3))
                pl.gps += eta * ((gps - g0) - pl.gps)
                pl.tbr += eta * ((tbr - t0) - pl.tbr)
                pl.n_set += nsets
            self.ctx_gps[ctx] = 0.999 * g0 + 0.001 * gps
            self.ctx_tbr[ctx] = 0.999 * t0 + 0.001 * tbr


FEATURES = ["elo_diff", "gelo_diff", "elo_all_diff", "sr_diff", "sr_sum", "gps_sum", "tbr_sum", "ln_n_a", "ln_n_b",
            "ln_nst_a", "ln_nst_b", "ln_ns_a", "ln_ns_b", "rest_a", "rest_b", "ctx_sv", "ctx_gps", "ctx_tbr"]


STATE_COLS = ["key", "elo", "gelo", "n", "e0", "e1", "e2", "e3", "g0", "g1", "g2", "g3", "n0", "n1", "n2", "n3",
              "sv", "rt", "n_st", "gps", "tbr", "n_set", "last"]


def snapshot(R: "Ratings", since: int) -> pd.DataFrame:
    rows = []
    for k, p in R.players.items():
        if p.last >= since and p.n > 0:
            rows.append([k, p.elo, p.gelo, p.n, *p.elo_s, *p.gelo_s, *p.n_s, p.sv, p.rt, p.n_st, p.gps, p.tbr,
                         p.n_set, p.last])
    return pd.DataFrame(rows, columns=STATE_COLS)


def run_online(t: pd.DataFrame, prm=None, stop_known=None, keep_state=False, checkpoints=(), known_col="known_ord"):
    """Walk the table in playing-day order. Returns (features array aligned to t rows, Ratings[, snapshots]).

    Only rows with complete == True update ratings; every row gets features. If stop_known is a day ordinal,
    results known after it are never applied. checkpoints: day ordinals D; the state after applying every result
    known on or before D (and nothing else) is captured as a snapshot table (players active in the 3 years before D).
    """
    R = Ratings(prm)
    day = t["day_ord"].to_numpy()
    known = t[known_col].to_numpy()
    comp = t["complete"].to_numpy() & ~t["winner_conflict"].fillna(False).to_numpy().astype(bool)
    tour = t["tour"].to_numpy()
    surf = t["surface"].to_numpy()
    lvl = t["level"].to_numpy()
    ka = (t["tour"] + "|" + t["pa"]).to_numpy()
    kb = (t["tour"] + "|" + t["pb"]).to_numpy()
    a_won = t["a_won"].to_numpy()
    ga, gb = t["ga"].to_numpy(), t["gb"].to_numpy()
    ns, ntb = t["nsets"].to_numpy(), t["n_tb"].to_numpy()
    asv = (t["a_1stWon"] + t["a_2ndWon"]).to_numpy()
    asp = t["a_svpt"].to_numpy()
    bsv = (t["b_1stWon"] + t["b_2ndWon"]).to_numpy()
    bsp = t["b_svpt"].to_numpy()
    statok = np.isfinite(asv) & np.isfinite(bsv) & (asp >= 20) & (bsp >= 20) & (asv <= asp) & (bsv <= bsp)
    out = np.zeros((len(t), len(FEATURES)))
    pending: list = []
    cps = sorted(checkpoints)
    snaps = {}

    def ctx_table():
        return {"sv": {f"{k[0]}|{k[1]}": v for k, v in R.ctx_sv.items()},
                "gps": {f"{k[0]}|{k[1]}": v for k, v in R.ctx_gps.items()},
                "tbr": {f"{k[0]}|{k[1]}": v for k, v in R.ctx_tbr.items()}}

    def take(D):
        while pending and pending[0][0] <= D:
            _, j = heapq.heappop(pending)
            R.update(ka[j], kb[j], tour[j], surf[j], lvl[j], day[j], a_won[j], ga[j], gb[j], ns[j], ntb[j],
                     (asv[j], asp[j]) if statok[j] else None, (bsv[j], bsp[j]) if statok[j] else None)
        snaps[D] = (snapshot(R, D - 3 * 365), ctx_table())

    for i in range(len(t)):
        d = day[i]
        while cps and cps[0] < d:
            take(cps.pop(0))
        while pending and pending[0][0] <= d:
            _, j = heapq.heappop(pending)
            R.update(ka[j], kb[j], tour[j], surf[j], lvl[j], day[j], a_won[j], ga[j], gb[j], ns[j], ntb[j],
                     (asv[j], asp[j]) if statok[j] else None, (bsv[j], bsp[j]) if statok[j] else None)
        out[i] = R.features(ka[i], kb[i], tour[i], surf[i], lvl[i], d)
        if comp[i] and (stop_known is None or known[i] <= stop_known):
            heapq.heappush(pending, (known[i], i))
    while cps:
        take(cps.pop(0))
    if checkpoints:
        return out, R, snaps
    if keep_state:
        while pending:
            _, j = heapq.heappop(pending)
            R.update(ka[j], kb[j], tour[j], surf[j], lvl[j], day[j], a_won[j], ga[j], gb[j], ns[j], ntb[j],
                     (asv[j], asp[j]) if statok[j] else None, (bsv[j], bsp[j]) if statok[j] else None)
    return out, R


def prepare(t: pd.DataFrame) -> pd.DataFrame:
    t = t.copy()
    t["day_ord"] = pd.to_datetime(t["day"]).map(pd.Timestamp.toordinal).astype(int)
    t["known_ord"] = pd.to_datetime(t["known"]).map(pd.Timestamp.toordinal).astype(int)
    t = t.sort_values(["day_ord", "row_id"]).reset_index(drop=True)
    return t
