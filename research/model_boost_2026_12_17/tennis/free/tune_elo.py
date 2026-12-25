"""Tune the rating constants of the bookmaker-free model without looking ahead (plan_20261223.md, round two).

    python tune_elo.py            needs table.parquet and feats_exact.parquet in the private folder -> elo_tuning.json there

ratings() is ../model.py's Ratings written as one loop over coded players (tests/test_tune.py: the same numbers).  Every candidate runs once
through the history.  Its loss in a year: squared error of the margin plus that of the total, each over its variance, from a ridge
fitted on the four seasons before, with the chain's own columns (free_core.designs) as inputs."""
from __future__ import annotations

import json
import math
import sys
import time
from datetime import date
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import free_core as C  # noqa: E402
import train_free as T  # noqa: E402
import validate as V  # noqa: E402

LAST_DAY = 739965  # 15 December 2026
NAMES = ["elo_diff", "gelo_diff", "elo_all_diff", "sr_diff", "sr_sum", "gps_sum", "tbr_sum"]
STEP = {"k0": ("x", 1.25), "shape": ("+", .06), "blend": ("+", .1), "kg": ("x", 1.25), "init_itf": ("+", 75.), "init_ch": ("+", 75.), "init_t": ("+", 75.),
        "eta_sr": ("x", 1.4), "eta_gs": ("x", 1.4)}
ERAS = {"2018-2022": range(2012, 2018), "2023-2026": range(2012, 2023), "served": range(2016, 2027)}
FIRST, SPEC = 2008, {"tau", "facts"}


def code(t):
    """The table as short lists of shared objects (players, contexts and scores are coded once)."""
    ka, kb = (t.tour + "|" + t.pa).to_numpy(), (t.tour + "|" + t.pb).to_numpy()
    u, inv = np.unique(np.concatenate([ka, kb]).astype(str), return_inverse=True)
    n, ids = len(t), list(range(len(u)))
    share = lambda x: (lambda q, i: [q[j] for j in i])(*(lambda q, i: (q.tolist(), i.tolist()))(*np.unique(x, return_inverse=True)))  # noqa: E731
    lg = t.level.map(C.LEVEL_GROUP).fillna(1).astype(int).to_numpy()
    first = np.full(len(u), 2 * n)
    np.minimum.at(first, inv, np.r_[np.arange(n), np.arange(n)])
    s = t.surface.map(C.SURF).fillna(4).astype(int).to_numpy()
    asv, asp = (t.a_1stWon + t.a_2ndWon).to_numpy(float), t.a_svpt.to_numpy(float)
    bsv, bsp = (t.b_1stWon + t.b_2ndWon).to_numpy(float), t.b_svpt.to_numpy(float)
    st = np.isfinite(asv) & np.isfinite(bsv) & (asp >= 20) & (bsp >= 20) & (asv <= asp) & (bsv <= bsp)
    ok = t.complete.to_numpy(bool) & ~t.winner_conflict.fillna(False).to_numpy().astype(bool)

    def logit(w, k):
        q = np.clip((w + .5) / (k + 1.), .05, .95)
        return np.log(q / (1 - q))
    with np.errstate(all="ignore"):
        la, lb, fb = logit(asv, asp), logit(bsv, bsp), bsv / np.maximum(bsp, 1)
    ga, gb, ns = t.ga.to_numpy(float), t.gb.to_numpy(float), t.nsets.to_numpy(int)
    known = t.known_ord.to_numpy()
    o = np.lexsort((np.arange(n), known))
    o = o[ok[o]]
    return dict(n=n, players=len(u), init=lg[first].tolist(), a=[ids[i] for i in inv[:n].tolist()], b=[ids[i] for i in inv[n:].tolist()], day=share(t.day_ord.to_numpy()),
                order=o.tolist(), known=share(known[o]), ctx=share((t.tour == "W").to_numpy() * 5 + s), s=share(s), won=share(t.a_won.to_numpy(int)),
                share=share(ga / np.maximum(ga + gb, 1)), ns=share(ns), gps=share((ga + gb) / np.maximum(ns, 1)), tbr=share(t.n_tb.to_numpy() / np.maximum(ns, 1)),
                st=[(x, y, z) if k else None for k, x, y, z in zip(st.tolist(), la.tolist(), lb.tolist(), fb.tolist())], most=int(np.bincount(inv).max()) + 1)


def ratings(D, p, want):
    """NAMES before each match of `want` (a boolean array)."""
    L10, exp = math.log(10) / 400., math.exp
    start = [p["init_itf"], p["init_ch"], p["init_t"], p["init_t"]]
    # elo, gelo, n, sv, rt, n_st, gps, tbr, n_set, elo by surface (9-12), gelo by surface (13-16), n by surface (17-20)
    P = [[start[g], start[g], 0, 0., 0., 0, 0., 0., 0, None, None, None, None, None, None, None, None, 0, 0, 0, 0] for g in D["init"]]
    KE, KG = [p["k0"] / (i + 5.) ** p["shape"] for i in range(D["most"])], [p["kg"] / (i + 5.) ** p["shape"] for i in range(D["most"])]
    c_sv, c_gps, c_tbr = [.55] * 10, [9.6] * 10, [.15] * 10
    bl, es, eg = p["blend"], p["eta_sr"], p["eta_gs"]
    A, B, day, order, known, ctx, S, won, shr, NS, GPS, TBR, ST = (D[k] for k in ("a", "b", "day", "order", "known", "ctx", "s", "won", "share", "ns", "gps", "tbr", "st"))
    out, w_, j, m = np.zeros((D["n"], 7)), want.tolist(), 0, len(order)
    for i in range(D["n"]):
        d = day[i]
        while j < m and known[j] <= d:
            k = order[j]
            j += 1
            a, b, s, c, y, x = P[A[k]], P[B[k]], S[k], ctx[k], won[k], shr[k]
            if s < 4:
                for q in (a, b):
                    if q[9 + s] is None:
                        q[9 + s], q[13 + s] = q[0], q[1]
                r = y - 1 / (1 + exp(-(a[9 + s] - b[9 + s]) * L10))
                a[9 + s] += KE[a[17 + s]] * r
                b[9 + s] -= KE[b[17 + s]] * r
                r = x - 1 / (1 + exp(-(a[13 + s] - b[13 + s]) * L10))
                a[13 + s] += KG[a[17 + s]] * r
                b[13 + s] -= KG[b[17 + s]] * r
                a[17 + s] += 1
                b[17 + s] += 1
            r = y - 1 / (1 + exp(-(a[0] - b[0]) * L10))
            a[0] += KE[a[2]] * r
            b[0] -= KE[b[2]] * r
            r = x - 1 / (1 + exp(-(a[1] - b[1]) * L10))
            a[1] += KG[a[2]] * r
            b[1] -= KG[b[2]] * r
            a[2] += 1
            b[2] += 1
            z = ST[k]
            if z:
                mm = c_sv[c]
                ml = math.log(mm / (1 - mm))
                ea, eb = es * (1 + 4. / (1 + a[5])) * .5, es * (1 + 4. / (1 + b[5])) * .5
                r = z[0] - (ml + a[3] - b[4])
                a[3] += ea * r
                b[4] -= eb * r
                r = z[1] - (ml + b[3] - a[4])
                b[3] += eb * r
                a[4] -= ea * r
                c_sv[c] = .999 * mm + .001 * z[2]
                a[5] += 1
                b[5] += 1
            n = NS[k]
            if n:
                g0, t0, g, t = c_gps[c], c_tbr[c], GPS[k], TBR[k]
                for q in (a, b):
                    e = eg * (1 + 3. / (1 + q[8] / 3))
                    q[6] += e * ((g - g0) - q[6])
                    q[7] += e * ((t - t0) - q[7])
                    q[8] += n
                c_gps[c], c_tbr[c] = .999 * g0 + .001 * g, .999 * t0 + .001 * t
        if w_[i]:
            a, b, s = P[A[i]], P[B[i]], S[i]
            x0, x1, y0, y1 = a[0], a[1], b[0], b[1]
            if s < 4:
                if a[9 + s] is not None:
                    x0, x1 = bl * x0 + (1 - bl) * a[9 + s], bl * x1 + (1 - bl) * a[13 + s]
                if b[9 + s] is not None:
                    y0, y1 = bl * y0 + (1 - bl) * b[9 + s], bl * y1 + (1 - bl) * b[13 + s]
            out[i] = (x0 - y0, x1 - y1, a[0] - b[0], a[3] + a[4] - b[3] - b[4], a[3] - a[4] + b[3] - b[4], a[6] + b[6], a[7] + b[7])
    return out


def losses(f, X):
    """year -> loss.  f: the rows of X in the order of the table, with the static columns of the feature file."""
    k5 = np.where(f.bo5 == 1, .57, 1.)
    ym, yt = (f.ga - f.gb).to_numpy(float) * k5, (f.ga + f.gb).to_numpy(float) * k5 - 21.5
    day, known = f.day_ord.to_numpy(), f.known_ord.to_numpy()
    F = {c: f[c].to_numpy(float) if c != "surf" else f[c].to_numpy() for c in f.columns}
    F.update({c: X[:, i] for i, c in enumerate(NAMES)})
    G, H = {}, {}
    for y in range(FIRST, 2027):
        ix = np.flatnonzero((day >= date(y, 1, 1).toordinal()) & (day < date(y + 1, 1, 1).toordinal()) & (day <= LAST_DAY))
        d, s, _ = C.designs({k: v[ix] for k, v in F.items()}, SPEC)
        e = known[ix] <= date(y + 1, 1, 1).toordinal()  # known when the next year's model is fitted
        for q, (M, v) in enumerate(((C.matrix(d)[0], ym[ix]), (C.matrix(s)[0], yt[ix]))):
            G[y, q], H[y, q] = (M[e].T @ M[e], M[e].T @ v[e]), (M.T @ M, M.T @ v, float(v @ v), len(v), float(v.var()))
    out = {}
    for y in range(FIRST + 4, 2027):
        tot = 0.
        for q in (0, 1):
            g, h = (sum(G[z, q][i] for z in range(y - 4, y)) for i in (0, 1))
            sc = np.sqrt(np.maximum(np.diag(g), 1e-9))
            b = np.linalg.solve(g / sc / sc[:, None] + 1e-4 * np.eye(len(g)), h / sc) / sc
            a, c, yy, n, var = H[y, q]
            tot += (yy - 2 * b @ c + b @ a @ b) / n / var
        out[y] = tot
    return out


def move(base, k, x):
    """The constant k, x steps away from its present value."""
    kind, st = STEP[k]
    return dict(base, **{k: base[k] * st ** x if kind == "x" else base[k] + st * x})


def vertex(lo, mid, hi):
    """Lowest point in [-1, 1] of the parabola through the losses at -1, 0 and 1."""
    c = (lo + hi) / 2 - mid
    if c <= 0:
        return -1. if lo < hi else 1.
    return float(np.clip((lo - hi) / 4 / c, -1, 1))


_G = {}


def _load():
    t = T.load(True)
    f = pd.read_parquet(T.OUT / "feats_exact.parquet")
    assert (f.row_id.to_numpy() == t.row_id.to_numpy()).all()
    want = f.usable.to_numpy(bool) & (f.day_ord.to_numpy() >= date(FIRST, 1, 1).toordinal())
    _G.update(D=code(t), want=want, f=f[want].drop(columns=["level", "date_kind", "tdate"]).reset_index(drop=True))


def _one(p):
    t0 = time.time()
    r = losses(_G["f"], ratings(_G["D"], p, _G["want"])[_G["want"]])
    print(json.dumps(p), round(float(np.mean([r[y] for y in ERAS["2023-2026"]])), 6), round(time.time() - t0), "s", flush=True)
    return r


def main(workers=3):
    base, runs = dict(V.TUNED), []
    with Pool(workers, initializer=_load) as pool:
        cand = [base] + [move(base, k, x) for k in STEP for x in (-1, 1)]
        runs = list(zip(cand, pool.map(_one, cand, chunksize=1)))
        L = lambda i, era: float(np.mean([runs[i][1][y] for y in ERAS[era]]))  # noqa: E731
        joint, best = [], {}
        for era in ERAS:
            p, st = dict(base), {}
            for j, k in enumerate(STEP):
                st[k] = vertex(L(1 + 2 * j, era), L(0, era), L(2 + 2 * j, era))
                p = move(p, k, st[k])
            joint.append(p)
            best[era] = {"steps": st}
        runs += list(zip(joint, pool.map(_one, joint, chunksize=1)))
    for i, era in enumerate(ERAS):
        order = sorted(range(len(runs)), key=lambda j: L(j, era))
        best[era].update(chosen=runs[order[0]][0], loss=L(order[0], era), loss_present=L(0, era), loss_joint=L(len(runs) - 3 + i, era), candidates=len(runs))
        print(era, json.dumps(best[era]))
    (T.OUT / "elo_tuning.json").write_text(json.dumps(dict(eras=best, runs=[dict(p=p, loss={str(k): v for k, v in r.items()}) for p, r in runs]), indent=1))


if __name__ == "__main__":
    main()
