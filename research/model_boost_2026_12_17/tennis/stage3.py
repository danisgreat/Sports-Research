"""Stage 3: number-of-sets recalibration of the stage-2 distribution (walk-forward, coherent PMF transform).

The independent-points Markov chain gives too many deciding sets: in 2024 best-of-3 matches it put ~29% on three
sets against 26% observed, so totals of 27-36 games were too likely and 16-20 too unlikely (the classic finding that
real matches are more one-sided than the iid model; the per-match rating uncertainty of stage 2 only covers part
of it). Stage 3 reweights the stage-2 joint game distribution by the number of sets played:

    P_cal(ga, gb) = P(ga, gb) * exp(lam_c) / Z,   c = sets played,  lam_need = 0,
    lam_c = a[c, tour x level group] + b[c] * logit P_model(c)

i.e. a multinomial logistic recalibration of P(number of sets) with the stage-2 probability as offset; inside each
number of sets the stage-2 shape is kept. The fit is a small multinomial likelihood on the same rows (and dates) as
the stage-2 fit, so it adds no leakage. predict.py applies the same transform.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.optimize import minimize

import stage2 as S2
from markov import match_dist

N_GROUP = 8  # tour (M/W) x level group (0..3)


def part_classes(bo):
    need = (bo + 1) // 2
    return list(range(need + 1, bo + 1))  # classes reweighted (need sets = reference)


def build_parts(bo, tb):
    out = {}
    missing = [c for c in part_classes(bo) if not (S2.GRID_DIR / f"grid_bo{bo}_tb{tb}_s{c}.npy").exists()]
    if missing:
        p = S2.P0 + S2.H * np.arange(S2.NP)
        pa, pb = np.meshgrid(p, p, indexing="ij")
        _, parts = match_dist(pa.ravel(), pb.ravel(), bo, tb, by_sets=True)
        for c in part_classes(bo):
            Mc = parts[c].astype(np.float32)
            Mc = Mc.reshape(S2.NP, S2.NP, Mc.shape[1], Mc.shape[2])
            np.save(S2.GRID_DIR / f"grid_bo{bo}_tb{tb}_s{c}.npy", Mc)
    for c in part_classes(bo):
        out[c] = np.load(S2.GRID_DIR / f"grid_bo{bo}_tb{tb}_s{c}.npy", mmap_mode="r")
    return out


class PartGrids:
    """For each format: per class c, marginal margin/total PMF grids and the scalar P(c) grid [NP, NP]."""

    def __init__(self):
        self.pc, self.marg = {}, {}
        for fmt in S2.FORMATS:
            parts = build_parts(*fmt)
            self.pc[fmt], self.marg[fmt] = {}, {}
            for c, Mc in parts.items():
                Mc = np.asarray(Mc)
                self.pc[fmt][c] = Mc.sum(axis=(2, 3))
                self.marg[fmt][c] = S2.marginals(np.ascontiguousarray(np.transpose(Mc, (2, 3, 0, 1))))


def interp_scalar(pa, pb, W, grid):
    ia, fa, _ = S2._corners(pa)
    ib, fb, _ = S2._corners(pb)
    v = ((1 - fa) * (1 - fb) * grid[ia, ib] + fa * (1 - fb) * grid[ia + 1, ib]
         + (1 - fa) * fb * grid[ia, ib + 1] + fa * fb * grid[ia + 1, ib + 1])
    return (v * W).sum(axis=1)


def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


class Stage3:
    """Parameters per best-of: a[class, group] and b[class]."""

    def __init__(self, l2=1e-5):
        self.l2 = l2
        self.theta = {}  # bo -> dict(a=[[...]], b=[...])

    @staticmethod
    def _unpack(th, nc):
        a = th[: nc * N_GROUP].reshape(nc, N_GROUP)
        b = th[nc * N_GROUP:]
        return a, b

    def fit_bo(self, bo, pc, group, cls):
        """pc: [n, nc] model probabilities of each reweighted class; group: [n]; cls: observed sets played."""
        classes = part_classes(bo)
        nc = len(classes)
        z = _logit(pc)
        y = np.zeros((len(cls), nc))
        for j, c in enumerate(classes):
            y[:, j] = cls == c
        cnt = np.bincount(group, minlength=N_GROUP)

        def nll(th):
            a, b = self._unpack(th, nc)
            lam = a[:, group].T + b[None, :] * z
            e = np.exp(lam)
            Z = 1 + ((e - 1) * pc).sum(axis=1)
            ll = (y * lam).sum(axis=1) - np.log(Z)
            # d/dlam: y - e*pc/Z
            dl = y - e * pc / Z[:, None]
            ga = np.zeros((nc, N_GROUP))
            for j in range(nc):
                ga[j] = np.bincount(group, weights=dl[:, j], minlength=N_GROUP)
            gb = (dl * z).sum(axis=0)
            n = len(cls)
            f = -ll.sum() / n + self.l2 * (np.sum(a ** 2) + np.sum(b ** 2))
            g = np.concatenate([(-ga / n + 2 * self.l2 * a).ravel(), -gb / n + 2 * self.l2 * b])
            return f, g

        th0 = np.zeros(nc * N_GROUP + nc)
        res = minimize(nll, th0, jac=True, method="L-BFGS-B")
        a, b = self._unpack(res.x, nc)
        a[:, cnt == 0] = 0.0
        self.theta[bo] = {"a": a.tolist(), "b": b.tolist(), "classes": classes, "nll": float(res.fun),
                          "n": int(len(cls))}
        return self

    def lam(self, bo, pc, group):
        if bo not in self.theta:
            return np.zeros_like(pc)
        a = np.asarray(self.theta[bo]["a"])
        b = np.asarray(self.theta[bo]["b"])
        return a[:, group].T + b[None, :] * _logit(pc)

    def to_json(self):
        return {str(k): v for k, v in self.theta.items()}

    @classmethod
    def from_json(cls, d):
        s = cls()
        s.theta = {int(k): v for k, v in d.items()}
        return s


def group_of(meta):
    return (meta["tour"] * 4 + meta["lg"]).astype(np.int64)


def reweight(pmf_full, pmf_parts, pc, lam):
    """Apply exp(lam_c) to the class parts of a PMF (any marginal) and renormalise."""
    e = np.exp(lam) - 1.0
    num = pmf_full + sum(e[:, j, None] * pmf_parts[j] for j in range(len(pmf_parts)))
    Z = 1.0 + (e * pc).sum(axis=1)
    return num / Z[:, None]


def calibrated_joint(pa, pb, W, best_of, tb_at, s3, group):
    """Exact joint (games A, games B) PMF and its A-wins part for one match, mixed over the stage-2 nodes, with the
    stage-3 number-of-sets reweighting applied (s3 = None leaves the stage-2 distribution unchanged)."""
    Mj, MA, parts, parts_a = match_dist(pa, pb, best_of, tb_at, split=True, by_sets=True)
    joint = np.tensordot(W, Mj, axes=1)
    a_wins = np.tensordot(W, MA, axes=1)
    if s3 is None or best_of not in s3.theta:
        return joint, a_wins
    classes = part_classes(best_of)
    pj = [np.tensordot(W, parts[c], axes=1) for c in classes]
    pja = [np.tensordot(W, parts_a[c], axes=1) for c in classes]
    pc = np.array([[p.sum() for p in pj]])
    lam = s3.lam(best_of, pc, np.array([int(group)]))[0]
    e = np.exp(lam) - 1.0
    Z = 1.0 + float((e * pc[0]).sum())
    joint = (joint + sum(e[j] * pj[j] for j in range(len(classes)))) / Z
    a_wins = (a_wins + sum(e[j] * pja[j] for j in range(len(classes)))) / Z
    return joint, a_wins
