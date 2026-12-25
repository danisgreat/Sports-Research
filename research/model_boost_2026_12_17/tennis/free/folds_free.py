"""Chain variants: fit by exact likelihood of the game score, then the sets step, then predictions for each test year."""
from __future__ import annotations

import json
import math
import sys
import time
from datetime import date

import numpy as np
import pandas as pd
from scipy.optimize import minimize

import free_core as C
import model as M
import stage2 as S2
import stage3 as S3
from train_free import MG, OUT, TG, YEARS

SPECS = {"C1": {"tau"}, "C2": {"tau", "facts"}, "C2nr": {"tau", "facts", "norest"}, "C3": {"tau", "facts", "form"},
         "C4": {"tau", "facts", "form", "sided"}, "C5": {"tau", "facts", "form", "gbm"}}
SPECS.update({"D1": SPECS["C5"] | {"place"}, "D2": SPECS["C5"] | {"opp"}, "D3": SPECS["C5"] | {"bo5x"}})  # round two
SPECS.update({"D12": SPECS["D1"] | SPECS["D2"], "D13": SPECS["D1"] | SPECS["D3"], "D23": SPECS["D2"] | SPECS["D3"], "D123": SPECS["D1"] | SPECS["D2"] | SPECS["D3"]})
B0 = dict(use_diff=["elo_diff", "gelo_diff", "sr_diff", "elo_all_diff", "elo_diff_W", "gelo_diff_W", "elo_diff_lg0",
                    "gelo_diff_lg0", "elo_diff_lg3"], use_sum=["sr_sum", "gps_sum", "tbr_sum", "gps_sum_W", "tbr_sum_W"],
          sigma=True)
NMAX, LOOKBACK = 100_000, 4  # chain variants: matches per fit, seasons of history
L2D, L2S, L2T = 2e-4, 2e-4, 2e-4


def arrays(f):
    return {c: f[c].to_numpy() for c in f.columns if f[c].dtype.kind in "fiub"}


def fmt_index(f):
    return np.array([S2.FORMATS.index((b, t)) if (b, t) in S2.FORMATS else 0 for b, t in zip(f.best_of, f.tb_at)])


# ------------------------------------------------------------------------------------------------ chain likelihood
def nll(th, blocks, nd, ns, sc, l2):
    tot, g, n = 0.0, np.zeros_like(th), 0
    for Xd, Xs, Xt, ga, gb, G in blocks:
        mud, mus, sd = C.moments(th, Xd, Xs, Xt)
        pa, pb = C.serve_probs(mud, mus, sd)
        ia, fa, ina = S2._corners(pa)
        ib, fb, inb = S2._corners(pb)
        A, B = np.broadcast_to(ga[:, None], ia.shape), np.broadcast_to(gb[:, None], ia.shape)
        G00, G10, G01, G11 = G[A, B, ia, ib], G[A, B, ia + 1, ib], G[A, B, ia, ib + 1], G[A, B, ia + 1, ib + 1]
        Fv = (1 - fa) * (1 - fb) * G00 + fa * (1 - fb) * G10 + (1 - fa) * fb * G01 + fa * fb * G11
        dFa = ((1 - fb) * (G10 - G00) + fb * (G11 - G01)) / S2.H * ina
        dFb = ((1 - fa) * (G01 - G00) + fa * (G11 - G10)) / S2.H * inb
        L = np.maximum(Fv @ C.WEIGHTS, 1e-12)
        tot -= np.log(L).sum()
        n += len(L)
        ja, jb = dFa * pa * (1 - pa) / 2, dFb * pb * (1 - pb) / 2
        dd = C.WEIGHTS * (ja - jb) / L[:, None]
        ds = (C.WEIGHTS * (ja + jb)).sum(1) / L
        g[:nd] -= Xd.T @ dd.sum(1)
        g[nd:nd + ns] -= Xs.T @ ds
        g[nd + ns:] -= Xt.T @ ((dd * C.NODES).sum(1) * sd)
    r = th * sc
    return tot / n + (l2 * r * r).sum(), g / n + 2 * l2 * r * sc


def fit_chain(f, F, names, spec, tr, G, th0=None):
    blocks, fmt = [], fmt_index(f.iloc[tr])
    parts = []
    for k in np.unique(fmt):
        ix = tr[fmt == k]
        g = G[S2.FORMATS[k]]
        ga, gb = f.ga.to_numpy()[ix].astype(int), f.gb.to_numpy()[ix].astype(int)
        o = np.flatnonzero((ga < g.shape[0]) & (gb < g.shape[0]))
        o = o[np.lexsort((gb[o], ga[o]))]
        parts.append((ix[o], ga[o], gb[o], g))
    sd_all = []
    for ix, ga, gb, g in parts:
        d, s, t = C.designs({k: v[ix] for k, v in F.items()}, spec)
        Xd, Xs, Xt = C.matrix(d, names[0])[0], C.matrix(s, names[1])[0], C.matrix(t, names[2])[0]
        blocks.append((Xd, Xs, Xt, ga, gb, g))
    nd, ns, nt = map(len, names)
    X = [np.concatenate([b[j] for b in blocks]) for j in range(3)]
    sc = np.concatenate([np.sqrt((x ** 2).mean(0)) for x in X])
    sc[sc == 0] = 1.0
    l2 = np.r_[np.full(nd, L2D), np.full(ns, L2S), np.full(nt, L2T)]
    for j, nm in enumerate(names[1]):
        if nm.startswith("c_"):
            l2[nd + j] = 1e-7
    l2[nd + ns] = 1e-7  # tau intercept
    if th0 is None:
        th0 = np.zeros(nd + ns + nt)
        th0[names[0].index("elo")] = 0.3
        for j, nm in enumerate(names[1]):
            th0[nd + j] = 1.1 if nm.startswith("c_M") else 0.5 if nm.startswith("c_W") else 0.0
        th0[nd + ns] = math.log(0.2)
    # optimise in scaled units (each column at unit root mean square)
    fun = lambda u: (lambda a: (a[0], a[1] / sc))(nll(u / sc, blocks, nd, ns, sc, l2))  # noqa: E731
    r = minimize(fun, th0 * sc, jac=True, method="L-BFGS-B", options={"maxiter": 400, "ftol": 1e-9, "gtol": 1e-6})
    return r.x / sc, {"nll": float(r.fun), "iters": int(r.nit), "ok": bool(r.success), "n": int(sum(len(b[3]) for b in blocks))}


# ------------------------------------------------------------------------------------------------ prediction grids
class Grids:
    """Cumulative margin / total grids, sets-class parts and the A-wins grids, float32 on the (pA, pB) lattice."""

    def __init__(self):
        from markov import match_dist
        self.fm = {}
        for bo, tb in S2.FORMATS:
            f = OUT / f"cdf_bo{bo}_tb{tb}.npz"
            if not f.exists():
                full = np.asarray(S2.build_grid(bo, tb))
                parts = S3.build_parts(bo, tb)
                g = full.shape[2]
                a = np.arange(g)
                mar, tot = a[:, None] - a[None, :], a[:, None] + a[None, :]

                def cdf(P):
                    P = np.asarray(P).reshape(S2.NP, S2.NP, -1)
                    return (np.stack([P[:, :, (mar > k).ravel()].sum(2) for k in MG], 2).astype(np.float32),
                            np.stack([P[:, :, (tot > k).ravel()].sum(2) for k in TG[bo]], 2).astype(np.float32),
                            np.stack([(P * mar.ravel()).sum(2), (P * tot.ravel()).sum(2)], 2).astype(np.float32))
                out = {}
                out["m"], out["t"], out["mu"] = cdf(full)
                pc, pw = [], []
                cls = S3.part_classes(bo)
                for c in cls:
                    out[f"m{c}"], out[f"t{c}"], out[f"mu{c}"] = cdf(parts[c])
                    pc.append(np.asarray(parts[c]).sum(axis=(2, 3)))
                p = S2.P0 + S2.H * np.arange(S2.NP)
                W = np.zeros((S2.NP, S2.NP, 1 + len(cls)))
                for i in range(S2.NP):
                    _, wa, _, pa_ = match_dist(np.full(S2.NP, p[i]), p, bo, tb, split=True, by_sets=True)
                    W[i, :, 0] = wa.sum(axis=(1, 2))
                    for j, c in enumerate(cls):
                        W[i, :, 1 + j] = pa_[c].sum(axis=(1, 2))
                out["pc"], out["w"] = np.stack(pc, 2).astype(np.float32), W.astype(np.float32)
                np.savez(f, **out)
            self.fm[(bo, tb)] = dict(np.load(f))


def interp(pa, pb, P, chunk=6000):
    return S2.interp_pmf(pa, pb, C.WEIGHTS, P, chunk)


def predict_chain(f, F, names, spec, th, s3, ix, GR):
    """P(margin > MG), P(total > TG), P(A wins), means, for rows ix."""
    fmt = fmt_index(f.iloc[ix])
    n = len(ix)
    out = {"m": np.zeros((n, len(MG)), np.float32), "t": np.full((n, len(TG[5])), np.nan, np.float32),
           "w": np.zeros(n, np.float32), "mu": np.zeros((n, 2), np.float32), "x": np.zeros((n, 3), np.float32)}
    for k in np.unique(fmt):
        sel = np.flatnonzero(fmt == k)
        jx = ix[sel]
        sub = {a: v[jx] for a, v in F.items()}
        mud, mus, sd = chain_moments(sub, names, spec, th)
        pa, pb = C.serve_probs(mud, mus, sd)
        bo, tb = S2.FORMATS[k]
        g = GR.fm[(bo, tb)]
        cls = S3.part_classes(bo)
        pc = interp(pa, pb, g["pc"])
        lam = s3_lam(s3, bo, mud, mus, sub, pc, spec)
        e = np.exp(lam) - 1
        Z = (1 + (e * pc).sum(1))[:, None]
        w = interp(pa, pb, g["w"])
        out["w"][sel] = ((w[:, 0] + (e * w[:, 1:]).sum(1)) / Z[:, 0])
        for q in ("m", "t", "mu"):
            v = interp(pa, pb, g[q]) + sum(e[:, [j]] * interp(pa, pb, g[f"{q}{c}"]) for j, c in enumerate(cls))
            out[q][sel, :v.shape[1]] = v / Z
        out["x"][sel] = np.c_[mud, mus, sd]
    return out


def chain_moments(sub, names, spec, th):
    if spec == "B0":
        mdl, Xd, Xs, inexp = b0_design(sub)
        mud, mus, sd, _, _ = mdl.moments(th, Xd, Xs, inexp)
        return mud, mus, sd
    d, s, t = C.designs(sub, spec)
    return C.moments(th, C.matrix(d, names[0])[0], C.matrix(s, names[1])[0], C.matrix(t, names[2])[0])


def b0_design(sub):
    mdl = S2.Stage2(**B0)
    F = {k: sub[k] for k in M.FEATURES}
    meta = {"tour": sub["W"], "surf": sub["surf"], "lg": sub["lg"],
            "nmin": np.minimum(np.expm1(sub["ln_n_a"]), np.expm1(sub["ln_n_b"]))}
    S2.add_interactions(F, meta)
    return (mdl, *mdl.design(F, meta))


# ------------------------------------------------------------------------------------------------ sets step
def fit_sets(f, F, names, spec, th, tr, GR):
    """Multinomial recalibration of the number of sets with the chain's probability as offset."""
    out = {}
    fmt = fmt_index(f.iloc[tr])
    for bo in (3, 5):
        cls = S3.part_classes(bo)
        P, X, y = [], [], []
        for k in np.unique(fmt):
            if S2.FORMATS[k][0] != bo:
                continue
            jx = tr[fmt == k]
            sub = {a: v[jx] for a, v in F.items()}
            mud, mus, sd = chain_moments(sub, names, spec, th)
            pa, pb = C.serve_probs(mud, mus, sd)
            pc = interp(pa, pb, GR.fm[S2.FORMATS[k]]["pc"])
            P.append(pc)
            X.append(np.stack([C.sets_design(mud, mus, sub["W"], sub["lg"], S3._logit(pc[:, j]), "sided" in spec)
                               for j in range(len(cls))], 1))
            y.append(f.nsets.to_numpy()[jx])
        if not P:
            continue
        P, X, y = np.concatenate(P), np.concatenate(X), np.concatenate(y)
        Y = np.stack([(y == c).astype(float) for c in cls], 1)
        q = X.shape[2]

        def fun(b):
            b = b.reshape(len(cls), q)
            lam = np.clip((X * b[None]).sum(2), -4, 4)
            e = np.exp(lam)
            Z = 1 + ((e - 1) * P).sum(1)
            r = Y - e * P / Z[:, None]
            return (-((Y * lam).sum(1) - np.log(Z)).mean() + 2e-5 * (b * b).sum(),
                    (-(r[:, :, None] * X).mean(0) + 4e-5 * b).ravel())
        r = minimize(fun, np.zeros(len(cls) * q), jac=True, method="L-BFGS-B")
        out[bo] = r.x.reshape(len(cls), q)
    return out


def s3_lam(s3, bo, mud, mus, sub, pc, spec):
    if bo not in s3:
        return np.zeros_like(pc)
    return np.stack([np.clip(C.sets_design(mud, mus, sub["W"], sub["lg"], S3._logit(pc[:, j]), "sided" in spec)
                             @ s3[bo][j], -4, 4) for j in range(pc.shape[1])], 1)


# ------------------------------------------------------------------------------------------------ walk-forward
def usable_window(f):
    return f.usable.to_numpy() & (f.tdate >= pd.Timestamp("2011-12-16")).to_numpy()


def with_derived(f, spec):
    """The columns of derived.py for the variants that use them."""
    if spec & {"place", "opp"}:
        q = pd.read_parquet(OUT / "derived.parquet")
        assert (q.row_id.to_numpy() == f.row_id.to_numpy()).all()
        f = pd.concat([f, q.drop(columns="row_id")], axis=1)
    return f


def sample(f, spec, day, back, cap, rng):
    """Matches of a chain fit on `day` (ordinal): results known by then from the last `back` seasons, at most `cap`.  The best-of-five variant
    keeps every best-of-five match of eight seasons."""
    d, y0 = f.day_ord.to_numpy(), date.fromordinal(day)
    ok = f.usable.to_numpy() & (f.known_ord.to_numpy() <= day)
    tr = np.flatnonzero(ok & (d >= y0.replace(year=y0.year - back).toordinal()))
    if len(tr) > cap:
        tr = np.sort(rng.choice(tr, cap, replace=False))
    if "bo5x" in spec:
        tr = np.union1d(tr, np.flatnonzero(ok & (f.best_of.to_numpy() == 5) & (d >= y0.replace(year=y0.year - 8).toordinal())))
    return tr


def run(name, exact=False, years=YEARS, tag=None, save=True):
    spec = "B0" if name == "B0" else SPECS[name]
    f = pd.read_parquet(OUT / f"feats{'_exact' if exact else ''}.parquet")
    if spec != "B0" and "gbm" in spec:
        z = np.load(OUT / f"gbm{'_exact' if exact else ''}.npz")
        f["gbm_m"], f["gbm_t"] = z["m"], z["t"]
        f = with_derived(f, spec)
    F = arrays(f)
    G = {k: np.ascontiguousarray(np.transpose(np.asarray(S2.build_grid(*k)), (2, 3, 0, 1))) for k in S2.FORMATS}
    GR = Grids()
    day = f.day_ord.to_numpy()
    win = usable_window(f)
    names = None
    if spec != "B0":
        d, s, t = C.designs({k: v[:5] for k, v in F.items()}, spec)
        names = [list(d), list(s), list(t)]
    P, meta, th = [], {}, None
    rng = np.random.default_rng(20261222)
    for y in years:
        t0 = time.time()
        start, end = date(y, 1, 1).toordinal(), date(y + 1, 1, 1).toordinal()
        back = 3 if spec == "B0" else LOOKBACK
        tr = sample(f, spec, start, back, 60_000 if spec == "B0" else NMAX, rng)
        te = np.flatnonzero(win & (day >= start) & (day < end))
        if spec == "B0":
            mdl = S2.Stage2(**B0)
            data, fm = {}, fmt_index(f.iloc[tr])
            for k in np.unique(fm):
                jx = tr[fm == k]
                g = G[S2.FORMATS[k]]
                ga, gb = f.ga.to_numpy()[jx].astype(int), f.gb.to_numpy()[jx].astype(int)
                o = np.flatnonzero((ga < g.shape[0]) & (gb < g.shape[0]))
                o = o[np.lexsort((gb[o], ga[o]))]
                _, Xd, Xs, inexp = b0_design({a: v[jx[o]] for a, v in F.items()})
                data[k] = (Xd, Xs, inexp, ga[o], gb[o], g)
            mdl.fit(data)
            th, info = mdl.theta, mdl.fit_info
        else:
            th, info = fit_chain(f, F, names, spec, tr, G, th)
        s3 = fit_sets(f, F, names, spec, th, tr, GR)
        p = predict_chain(f, F, names, spec, th, s3, te, GR)
        P.append({"ix": te, "year": np.full(len(te), y), **p})
        meta[y] = {"theta": th.tolist(), "s3": {str(k): v.tolist() for k, v in s3.items()}, "info": info}
        print(name, y, len(tr), len(te), info, round(time.time() - t0, 1), "s", flush=True)
    tag = tag or name + ("_exact" if exact else "")
    if save:
        z = {k: np.concatenate([q[k] for q in P]) for k in P[0]}
        z["row_id"] = f.row_id.to_numpy()[z["ix"]]
        np.savez(OUT / f"pred_{tag}.npz", **z)
        (OUT / f"fits_{tag}.json").write_text(json.dumps({"names": names, "spec": sorted(spec) if spec != "B0" else "B0", "years": meta}))
    return meta


def main(a):
    """python train_free.py folds NAME [exact] [first year [last year]] [tag=TAG]"""
    y = [int(x) for x in a[3:] if x.isdigit()] + [None, None]
    run(a[2], "exact" in a, [q for q in YEARS if (y[0] or YEARS[0]) <= q <= (y[1] or YEARS[-1])], tag=next((x[4:] for x in a if x.startswith("tag=")), None))
