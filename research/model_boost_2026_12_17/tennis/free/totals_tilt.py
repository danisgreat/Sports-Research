"""V2 of plan_20261223.md: a calibration step for total games that keeps one joint distribution per match.

The joint distribution of (games A, games B) is multiplied by exp(k T) and rescaled, T = total games, k = a + b (m - m0) / s^2, with
m and s the model's own mean and sd of T for that match.  To first order this moves the mean of T by a s^2 + b (m - m0): b > 0
spreads the expected totals of different matches further apart.  a and b (one pair for best of 3, one for best of 5) are fitted by
likelihood on the out-of-sample predictions of the years before the test year.

    python totals_tilt.py NAME exact        # reads fits_NAME_exact.json, feats, gbm -> pred_NAME_exact_tilt.npz, tilt_NAME_exact.json
"""
from __future__ import annotations

import json
import sys
import time

import numpy as np
import pandas as pd
from scipy.optimize import minimize

import folds_free as FF
import free_core as C
import stage2 as S2
import stage3 as S3
from train_free import MG, OUT, TG

M0 = {3: 21.5, 5: 38.0}
BACK = 6  # earlier test years used for the fit


class Cells:
    """The reachable scores of one format and their probabilities on the (pA, pB) lattice: whole match, and per number of sets."""

    def __init__(self, bo, tb):
        full, parts = np.asarray(S2.build_grid(bo, tb)), S3.build_parts(bo, tb)
        g = full.shape[2]
        F = full.reshape(S2.NP, S2.NP, -1)
        on = np.flatnonzero(F.max(axis=(0, 1)) > 0)
        self.a, self.b = on // g, on % g
        self.T, self.M = (self.a + self.b).astype(float), (self.a - self.b).astype(float)
        self.cls = S3.part_classes(bo)
        self.P = np.concatenate([F[:, :, on], *(np.asarray(parts[c]).reshape(S2.NP, S2.NP, -1)[:, :, on] for c in self.cls)], 2).astype(np.float32)
        self.n = len(on)
        # who wins cannot be read from the games alone (a 13-14 win exists), so the A-wins grids come from the exact set recursion
        from markov import match_dist
        p, W = S2.P0 + S2.H * np.arange(S2.NP), np.zeros((S2.NP, S2.NP, (1 + len(self.cls)) * self.n), np.float32)
        for i in range(S2.NP):
            _, wa, _, pa_ = match_dist(np.full(S2.NP, p[i]), p, bo, tb, split=True, by_sets=True)
            for j, q in enumerate([wa, *(pa_[c] for c in self.cls)]):
                q = np.asarray(q)
                x = np.zeros((S2.NP, g, g), np.float32)
                k = min(g, q.shape[1])
                x[:, :k, :k] = q[:, :k, :k]
                W[i, :, j * self.n:(j + 1) * self.n] = x.reshape(S2.NP, -1)[:, on]
        self.W = W


def joints(f, F, names, spec, th, s3, ix, CE, wins=False, chunk=3000):
    """Yield (positions in ix, best of, cells, joint probabilities, A-wins joint probabilities or None)."""
    fmt = FF.fmt_index(f.iloc[ix])
    for k in np.unique(fmt):
        bo, tb = S2.FORMATS[k]
        if (bo, tb) not in CE:
            CE[bo, tb] = Cells(bo, tb)
        ce = CE[bo, tb]
        for sel in np.array_split(np.flatnonzero(fmt == k), max(1, (fmt == k).sum() // chunk)):
            if not len(sel):
                continue
            sub = {a: v[ix[sel]] for a, v in F.items()}
            mud, mus, sd = FF.chain_moments(sub, names, spec, th)
            pa, pb = C.serve_probs(mud, mus, sd)

            def mix(grid, lam=None):
                V = np.asarray(FF.interp(pa, pb, grid)).reshape(len(sel), 1 + len(ce.cls), ce.n)
                if lam is None:
                    pc = V[:, 1:].sum(2)
                    lam = FF.s3_lam(s3, bo, mud, mus, sub, pc, spec)
                return V[:, 0] + ((np.exp(lam) - 1)[:, :, None] * V[:, 1:]).sum(1), lam
            J, lam = mix(ce.P)
            Z = J.sum(1, keepdims=True)
            yield sel, bo, ce, J / Z, (mix(ce.W, lam)[0] / Z if wins else None)


def tilt_k(ab, bo, m, s2):
    return ab[0] + ab[1] * (m - M0[bo]) / s2


def fit_ab(pm, TT, T, m, s2, bo):
    """pm: rows x totals (marginal probabilities), TT the totals, T the results."""
    def fun(ab):
        x = (m - M0[bo]) / s2
        k = ab[0] + ab[1] * x
        E = pm * np.exp(np.clip(k[:, None] * (TT - M0[bo]), -30, 30))
        Z = E.sum(1)
        r = (T - M0[bo]) - (E * (TT - M0[bo])).sum(1) / Z
        return -(k * (T - M0[bo]) - np.log(Z)).mean(), np.array([-r.mean(), -(r * x).mean()])
    q = minimize(fun, np.zeros(2), jac=True, method="BFGS")
    return q.x.tolist()


def main(name, exact=True):
    tag = "_exact" if exact else ""
    spec = FF.SPECS[name]
    f = pd.read_parquet(OUT / f"feats{tag}.parquet")
    z = np.load(OUT / f"gbm{tag}.npz")
    f["gbm_m"], f["gbm_t"] = z["m"], z["t"]
    F = FF.arrays(f)
    fits = json.loads((OUT / f"fits_{name}{tag}.json").read_text())
    base = np.load(OUT / f"pred_{name}{tag}.npz")
    ix, year = base["ix"], base["year"]
    T = (f.ga + f.gb).to_numpy(float)[ix]
    CE, TT = {}, np.arange(12, 130)
    pm, m, s2, fmt = np.zeros((len(ix), len(TT)), np.float32), np.zeros(len(ix)), np.ones(len(ix)), np.zeros(len(ix), int)
    years = sorted(int(y) for y in fits["years"])
    par = {y: (np.asarray(fits["years"][str(y)]["theta"]), {int(k): np.asarray(v) for k, v in fits["years"][str(y)]["s3"].items()}) for y in years}
    t0 = time.time()
    for y in years:
        p = np.flatnonzero(year == y)
        for sel, bo, ce, J, _ in joints(f, F, fits["names"], spec, *par[y], ix[p], CE):
            q = p[sel]
            H = np.zeros((len(TT), ce.n), np.float32)
            H[(ce.T - TT[0]).astype(int), np.arange(ce.n)] = 1
            pm[q], fmt[q] = J @ H.T, bo
            m[q] = J @ ce.T
            s2[q] = J @ ce.T ** 2 - m[q] ** 2
        print("totals", y, len(p), round(time.time() - t0), "s", flush=True)
    out, info = {k: base[k].copy() for k in base.files}, {}
    np.savez(OUT / f"totals_{name}{tag}.npz", ix=ix, year=year, m=m, s2=s2, fmt=fmt, T=T)
    for y in years:
        ab = {}
        for bo in (3, 5):
            tr = (year < y) & (year >= y - BACK) & (fmt == bo) & f.usable.to_numpy()[ix]
            ab[bo] = fit_ab(pm[tr], TT, T[tr], m[tr], s2[tr], bo) if tr.sum() >= 1500 else [0.0, 0.0]
        info[y] = ab
        p = np.flatnonzero(year == y)
        for sel, bo, ce, J, W in joints(f, F, fits["names"], spec, *par[y], ix[p], CE, wins=True):
            q = p[sel]
            e = np.exp(np.clip(tilt_k(ab[bo], bo, m[q], s2[q])[:, None] * (ce.T - M0[bo]), -30, 30))
            J, W = J * e, W * e
            Z = J.sum(1, keepdims=True)
            J, W = J / Z, W / Z
            out["w"][q] = W.sum(1)
            out["m"][q] = J @ (ce.M[:, None] > MG[None]).astype(np.float32)
            out["t"][np.ix_(q, np.arange(len(TG[bo])))] = J @ (ce.T[:, None] > TG[bo][None]).astype(np.float32)
            out["mu"][q] = np.c_[J @ ce.M, J @ ce.T]
        print("tilt", y, {k: [round(x, 4) for x in v] for k, v in ab.items()}, round(time.time() - t0), "s", flush=True)
    np.savez(OUT / f"pred_{name}{tag}_tilt.npz", **out)
    (OUT / f"tilt_{name}{tag}.json").write_text(json.dumps(info))


if __name__ == "__main__":
    main(sys.argv[1], "exact" in sys.argv)
