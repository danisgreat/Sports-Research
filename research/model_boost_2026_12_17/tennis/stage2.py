"""Stage 2: map stage-1 features to serve-point probabilities and fit by exact Markov likelihood.

Grids of the exact joint game-score distribution are built once per match format on a (pA, pB) lattice and read by
bilinear interpolation; the likelihood has an analytic gradient, so a fit on ~150k matches takes well under a minute.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

from markov import match_dist

P0, P1, H = 0.30, 0.92, 0.01
NP = int(round((P1 - P0) / H)) + 1
FORMATS = [(3, 6), (3, 0), (3, 12), (5, 6), (5, 0), (5, 12)]
GRID_DIR = Path.home() / "sports_private_data/model_boost_2026_12_17/tennis/grids"


def build_grid(bo, tb):
    f = GRID_DIR / f"grid_bo{bo}_tb{tb}.npy"
    if f.exists():
        return np.load(f, mmap_mode="r")
    GRID_DIR.mkdir(parents=True, exist_ok=True)
    p = P0 + H * np.arange(NP)
    pa, pb = np.meshgrid(p, p, indexing="ij")
    M = match_dist(pa.ravel(), pb.ravel(), bo, tb).astype(np.float32)
    M = M.reshape(NP, NP, M.shape[1], M.shape[2])
    np.save(f, M)
    return M


def grids():
    """Joint grids transposed to [games A, games B, pA, pB] so that rows sharing a score read one 63x63 slab."""
    return {fmt: np.ascontiguousarray(np.transpose(np.asarray(build_grid(*fmt)), (2, 3, 0, 1))) for fmt in FORMATS}


def marginals(G):
    """Margin and total PMFs from a joint grid [ga, gb, NP, NP]: (offset, Mpmf[NP,NP,2g-1], Tpmf[NP,NP,2g-1])."""
    G = np.transpose(G, (2, 3, 0, 1))
    g = G.shape[2]
    a = np.arange(g)
    marg_idx = (a[:, None] - a[None, :] + g - 1).ravel()
    tot_idx = (a[:, None] + a[None, :]).ravel()
    flat = G.reshape(NP, NP, g * g)
    Mp = np.zeros((NP, NP, 2 * g - 1), np.float32)
    Tp = np.zeros((NP, NP, 2 * g - 1), np.float32)
    for k in range(g * g):
        Mp[:, :, marg_idx[k]] += flat[:, :, k]
        Tp[:, :, tot_idx[k]] += flat[:, :, k]
    return g - 1, Mp, Tp


def _corners(p):
    u = (np.clip(p, P0, P1) - P0) / H
    i0 = np.minimum(np.floor(u).astype(np.int64), NP - 2)
    f = u - i0
    inside = (p > P0) & (p < P1)
    return i0, f, inside


INTERACTIONS = {"elo_diff_W": ("elo_diff", "W"), "gelo_diff_W": ("gelo_diff", "W"), "elo_diff_lg0": ("elo_diff", 0),
                "gelo_diff_lg0": ("gelo_diff", 0), "elo_diff_lg3": ("elo_diff", 3), "gps_sum_W": ("gps_sum", "W"),
                "tbr_sum_W": ("tbr_sum", "W")}


def add_interactions(F, meta):
    """Tour / level interaction features (in place)."""
    for k, (base, by) in INTERACTIONS.items():
        mask = (meta["tour"] == 1) if by == "W" else (meta["lg"] == by)
        F[k] = F[base] * mask
    return F


GH_D = np.polynomial.hermite_e.hermegauss(7)
GH_S = (np.zeros(1), np.ones(1))  # the fitted serve-sum uncertainty was ~0.02 logit: one node is enough


def nodes():
    zd, wd = GH_D
    zs, ws = GH_S
    wd = wd / wd.sum()
    ws = ws / ws.sum()
    ZD, ZS = np.meshgrid(zd, zs, indexing="ij")
    W = np.outer(wd, ws)
    return ZD.ravel(), ZS.ravel(), W.ravel()


class Stage2:
    """Parameter vector layout (see names())."""

    DIFF = ["elo_diff", "gelo_diff", "sr_diff", "elo_all_diff"]
    SUM = ["sr_sum", "gps_sum", "tbr_sum"]

    def __init__(self, use_diff=None, use_sum=None, sigma=True):
        self.diff = list(use_diff or self.DIFF)
        self.sum = list(use_sum or self.SUM)
        self.sigma = sigma
        self.theta = None

    def names(self):
        n = [f"c_{t}_{s}" for t in "MW" for s in range(5)]
        n += [f"lvl_{t}_{g}" for t in "MW" for g in (0, 1, 3)]
        n += ["b_" + k for k in self.diff] + ["g_" + k for k in self.sum]
        n += ["log_tau0", "log_tau1", "log_sig_s"]
        return n

    def init(self):
        th = np.zeros(len(self.names()))
        nm = self.names()
        for i, k in enumerate(nm):
            if k.startswith("c_M"):
                th[i] = 2 * 0.55  # logit(0.635) ~ 0.55 per side -> sum 1.1
            if k.startswith("c_W"):
                th[i] = 2 * 0.25
            if k == "b_elo_diff":
                th[i] = 0.35
            if k == "log_tau0":
                th[i] = math.log(0.15)
            if k == "log_tau1":
                th[i] = math.log(0.25)
            if k == "log_sig_s":
                th[i] = math.log(0.15)
        return th

    def design(self, F, meta):
        """F: dict of feature arrays; meta: dict with tour (0/1), surf (0..4), lg (0..3), nmin."""
        n = len(meta["tour"])
        Xd = np.column_stack([F[k] * (math.log(10) / 400 if "elo" in k else 1.0) for k in self.diff])
        Xs_feat = np.column_stack([F[k] for k in self.sum])
        C = np.zeros((n, 10))
        C[np.arange(n), meta["tour"] * 5 + meta["surf"]] = 1
        L2 = np.zeros((n, 6))
        for j, g in enumerate((0, 1, 3)):
            for tr in (0, 1):
                L2[:, tr * 3 + j] = (meta["lg"] == g) & (meta["tour"] == tr)
        Xs = np.column_stack([C, L2, Xs_feat])
        return Xd, Xs, 1.0 / (1.0 + meta["nmin"])

    def split(self, th):
        nd, ns = len(self.diff), len(self.sum)
        a = 16
        cs = th[:a]
        bd = th[a:a + nd]
        gs = th[a + nd:a + nd + ns]
        lt0, lt1, lss = th[a + nd + ns:]
        return np.concatenate([cs, gs]), bd, lt0, lt1, lss

    def moments(self, th, Xd, Xs, inexp):
        cs, bd, lt0, lt1, lss = self.split(th)
        mud = Xd @ bd
        mus = Xs @ cs
        t0, t1, ss = math.exp(lt0), math.exp(lt1), math.exp(lss)
        if not self.sigma:
            t0, t1, ss = 1e-4, 1e-4, 1e-4
        sd = np.sqrt(t0 * t0 + t1 * t1 * inexp)
        return mud, mus, sd, ss, (t0, t1)

    # ---------------- likelihood -----------------
    def nll(self, th, data, l2=1e-3):
        total, grad = 0.0, np.zeros_like(th)
        ZD, ZS, W = nodes()
        nobs = 0
        for fmt, (Xd, Xs, inexp, ga, gb, G) in data.items():
            mud, mus, sd, ss, (t0, t1) = self.moments(th, Xd, Xs, inexp)
            xd = mud[:, None] + sd[:, None] * ZD[None, :]
            xs = mus[:, None] + ss * ZS[None, :]
            pa = 1 / (1 + np.exp(-(xs + xd) / 2))
            pb = 1 / (1 + np.exp(-(xs - xd) / 2))
            ia, fa, ina = _corners(pa)
            ib, fb, inb = _corners(pb)
            gA = np.broadcast_to(ga[:, None], ia.shape)
            gB = np.broadcast_to(gb[:, None], ia.shape)
            G00 = G[gA, gB, ia, ib]
            G10 = G[gA, gB, ia + 1, ib]
            G01 = G[gA, gB, ia, ib + 1]
            G11 = G[gA, gB, ia + 1, ib + 1]
            Fv = (1 - fa) * (1 - fb) * G00 + fa * (1 - fb) * G10 + (1 - fa) * fb * G01 + fa * fb * G11
            dFa = ((1 - fb) * (G10 - G00) + fb * (G11 - G01)) / H * ina
            dFb = ((1 - fa) * (G01 - G00) + fa * (G11 - G10)) / H * inb
            Li = np.maximum((Fv * W).sum(axis=1), 1e-12)
            total -= np.log(Li).sum()
            nobs += len(Li)
            ja = dFa * pa * (1 - pa) / 2
            jb = dFb * pb * (1 - pb) / 2
            dxd = W * (ja - jb) / Li[:, None]
            dxs = W * (ja + jb) / Li[:, None]
            A = dxd.sum(axis=1)
            B = dxs.sum(axis=1)
            Ad = (dxd * ZD[None, :]).sum(axis=1)
            Bs = (dxs * ZS[None, :]).sum(axis=1)
            nd, ns = len(self.diff), len(self.sum)
            gcs = Xs.T @ B
            g = np.zeros_like(th)
            g[:16] = gcs[:16]
            g[16:16 + nd] = Xd.T @ A
            g[16 + nd:16 + nd + ns] = gcs[16:]
            if self.sigma:
                g[-3] = (Ad * (t0 * t0) / sd).sum()
                g[-2] = (Ad * (t1 * t1 * inexp) / sd).sum()
                g[-1] = (Bs * ss).sum()
            grad -= g
        reg = l2 * np.sum(th[16:16 + len(self.diff) + len(self.sum)] ** 2)
        greg = np.zeros_like(th)
        greg[16:16 + len(self.diff) + len(self.sum)] = 2 * l2 * th[16:16 + len(self.diff) + len(self.sum)]
        return total / nobs + reg, grad / nobs + greg

    def fit(self, data, theta0=None, maxiter=300):
        th0 = self.init() if theta0 is None else theta0
        res = minimize(self.nll, th0, args=(data,), jac=True, method="L-BFGS-B",
                       options={"maxiter": maxiter, "gtol": 1e-7})
        self.theta = res.x
        self.fit_info = {"nll": float(res.fun), "iters": int(res.nit), "ok": bool(res.success)}
        return self

    # ---------------- predictive distributions -----------------
    def node_probs(self, Xd, Xs, inexp, th=None):
        th = self.theta if th is None else th
        ZD, ZS, W = nodes()
        mud, mus, sd, ss, _ = self.moments(th, Xd, Xs, inexp)
        xd = mud[:, None] + sd[:, None] * ZD[None, :]
        xs = mus[:, None] + ss * ZS[None, :]
        pa = 1 / (1 + np.exp(-(xs + xd) / 2))
        pb = 1 / (1 + np.exp(-(xs - xd) / 2))
        return pa, pb, W


def interp_pmf(pa, pb, W, Pmf, chunk=4000):
    """Mixture PMF over nodes from a marginal grid Pmf[NP,NP,L]."""
    out = np.zeros((pa.shape[0], Pmf.shape[2]))
    for s in range(0, pa.shape[0], chunk):
        a, b = pa[s:s + chunk], pb[s:s + chunk]
        ia, fa, _ = _corners(a)
        ib, fb, _ = _corners(b)
        acc = ((1 - fa) * (1 - fb) * W)[..., None] * Pmf[ia, ib]
        acc += ((fa * (1 - fb)) * W)[..., None] * Pmf[ia + 1, ib]
        acc += (((1 - fa) * fb) * W)[..., None] * Pmf[ia, ib + 1]
        acc += ((fa * fb) * W)[..., None] * Pmf[ia + 1, ib + 1]
        out[s:s + chunk] = acc.sum(axis=1)
    return out
