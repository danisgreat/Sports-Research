"""Variant A / C6: the branch's v3 threshold layer, rebuilt with admissible inputs only (no in-tournament form from results
that were not yet known, no estimated-order rest, no minutes). Fitted every 1 January on earlier held-out predictions.
python layer_free.py BASE_TAG OUT_TAG"""
from __future__ import annotations

import sys
import time
from datetime import date

import numpy as np
import pandas as pd
from scipy.optimize import minimize

import free_core as C
from train_free import MG, OUT, TG

PER_MATCH, L2 = 4, 1e-4


def lgt(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def cols(f, fam, mu, mi, kj, p, k):
    off, lg, W = lgt(p), f["lg"][mi], f["W"][mi]
    out = {}
    for g in range(4):
        for w in (0, 1):
            s = (lg == g) & (W == w)
            out[f"slope{g}{w}"], out[f"curv{g}{w}"] = off * s, off * np.abs(off) * s / 2
    na, nb = f["ln_n_a"], f["ln_n_b"]
    kn = f["surf"] < 4
    u = {"inexp": 10 / (1 + np.minimum(np.expm1(na), np.expm1(nb))), "nmin": (np.minimum(na, nb) - 4) / 2,
         "nsmin": np.where(kn, (np.minimum(f["ln_ns_a"], f["ln_ns_b"]) - 3) / 2, 0), "nst": (np.minimum(f["ln_nst_a"], f["ln_nst_b"]) - 2) / 2,
         "stale": (np.log1p(np.maximum(f["rest_a"], f["rest_b"])) - 3) / 1.5, "nosurf": (~kn).astype(float)}
    for n, v in u.items():
        out["o_" + n] = off * v[mi]
        if fam == "t":
            out[n] = v[mi]
    A, B = C.load_columns(f, "a"), C.load_columns(f, "b")
    for c in ("ret60", "ret_prev", "opp_ret_prev", "ret_recent", "ret365", "surf_switch"):
        A[c], B[c] = f["a_" + c] / C.SC.get(c, 1.0), f["b_" + c] / C.SC.get(c, 1.0)
    A["sv"], B["sv"], A["rt"], B["rt"] = f["a_sv_dev"] / .2, f["b_sv_dev"] / .2, f["a_rt_dev"] / .2, f["b_rt_dev"] / .2
    for c in A:
        if c == "rt" and fam == "t":
            out["l_rt"] = -(A[c] + B[c])[mi]
        else:
            out["l_" + c] = ((A[c] - B[c]) if fam == "m" else (A[c] + B[c]))[mi]
    ra, rb = f["a_rank"], f["b_rank"]
    ma, mb, ok = ~(ra > 0), ~(rb > 0), f["rank_known"] > 0
    la, lb = np.where(ma, 0, np.log(np.where(ma, 1, ra)) - 5), np.where(mb, 0, np.log(np.where(mb, 1, rb)) - 5)
    if fam == "m":
        d = (k - mu[mi, 0]) / 5
        out.update(mpos=d, mpos3=d ** 3, mk=k / 5, x_elo=(f["elo_diff"] / 200)[mi], x_gelo=(f["gelo_diff"] / 200)[mi],
                   x_all=(f["elo_all_diff"] / 200)[mi], x_sr=(f["sr_diff"] / .3)[mi], x_n=(na - nb)[mi],
                   x_ns=(f["ln_ns_a"] - f["ln_ns_b"])[mi], r_gap=(np.where(~ma & ~mb & ok, lb - la, 0) / 2)[mi],
                   r_miss=(np.where(ok, ma * 1. - mb * 1., 0))[mi])
        cat, nc = None, 0
    else:
        d = (k - mu[mi, 1]) / 5
        b5 = f["bo5"][mi] == 1
        out.update(p3=d * ~b5, p3q=d * d * ~b5, p5=d * b5, p5q=d * d * b5, x_srs=(f["sr_sum"] / .3)[mi], x_gps=f["gps_sum"][mi],
                   x_tbr=(f["tbr_sum"] / .1)[mi], x_ag=(np.abs(f["gelo_diff"]) / 200)[mi], x_ae=(np.abs(f["elo_diff"]) / 200)[mi],
                   x_ns=((na + nb - 8) / 2)[mi])
        nk = len(TG[5])
        cat, nc = (lg * 2 + b5) * nk + kj, 8 * nk
    return off, np.column_stack([np.asarray(v, np.float32) for v in out.values()]), cat, nc


def entries(z, f, fam, band):
    P = z[fam]
    K = np.tile(MG, (len(P), 1)) if fam == "m" else np.where((f["bo5"] == 1)[:, None], TG[5][None], np.nan)
    if fam == "t":
        r = f["bo5"] == 0
        K[np.ix_(r, np.arange(len(TG[3])))] = TG[3]
    mi, kj = np.nonzero(np.isfinite(P) & np.isfinite(K) & (P > band[0]) & (P < band[1]))
    return mi, kj, P[mi, kj].astype(float), K[mi, kj]


def fit(off, D, y, cat, nc):
    n, q = D.shape

    def fun(b):
        z = off + D @ b[:q].astype(np.float32) + (b[q:][cat] if nc else 0)
        p = 1 / (1 + np.exp(-z))
        r = p - y
        g = np.r_[(D.T @ r.astype(np.float32)) / n, np.bincount(cat, r, nc) / n if nc else []]
        return (np.logaddexp(0, z) - y * z).mean() + L2 * b @ b, g + 2 * L2 * b
    return minimize(fun, np.zeros(q + nc), jac=True, method="L-BFGS-B", options={"maxiter": 500}).x


def main(base, out, feats="feats"):
    z = dict(np.load(OUT / f"pred_{base}.npz"))
    ff = pd.read_parquet(OUT / f"{feats}.parquet").iloc[z["ix"]]
    f = {c: ff[c].to_numpy() for c in ff if ff[c].dtype.kind in "fiub"}
    v = {"m": (ff.ga - ff.gb).to_numpy(float), "t": (ff.ga + ff.gb).to_numpy(float)}
    rng, new = np.random.default_rng(5), {k: z[k].copy() for k in ("m", "t")}
    for fam in ("m", "t"):
        for y in range(2018, 2027):
            t0 = time.time()
            tr = np.flatnonzero((z["year"] < y) & (f["known_ord"] <= date(y, 1, 1).toordinal()))
            g, zz = {c: a[tr] for c, a in f.items()}, {c: z[c][tr] for c in ("m", "t", "mu")}
            mi, kj, p, k = entries(zz, g, fam, (.1, .9))
            u = rng.random(len(mi))  # a few random thresholds per match keep the fit small
            o = np.lexsort((u, mi))
            first = np.r_[True, mi[o][1:] != mi[o][:-1]]
            rank = np.arange(len(o)) - np.maximum.accumulate(np.where(first, np.arange(len(o)), 0))
            s = np.sort(o[rank < PER_MATCH])
            mi, kj, p, k = mi[s], kj[s], p[s], k[s]
            off, D, cat, nc = cols(g, fam, zz["mu"], mi, kj, p, k)
            b = fit(off, D, (v[fam][tr][mi] > k).astype(float), cat, nc)
            te = np.flatnonzero(z["year"] == y)
            g, zz = {c: a[te] for c, a in f.items()}, {c: z[c][te] for c in ("m", "t", "mu")}
            mi, kj, p, k = entries(zz, g, fam, (.03, .97))
            off, D, cat, nc = cols(g, fam, zz["mu"], mi, kj, p, k)
            q = D.shape[1]
            new[fam][te[mi], kj] = 1 / (1 + np.exp(-(off + D @ b[:q] + (b[q:][cat] if nc else 0))))
            print(fam, y, len(s), round(time.time() - t0, 1), "s", flush=True)
    z.update(new)
    keep = z["year"] >= 2018
    np.savez(OUT / f"pred_{out}.npz", **{k: a[keep] for k, a in z.items()})


if __name__ == "__main__":
    main(*sys.argv[1:4])
