"""Walk-forward comparison of the bookmaker-free cricket variants C1-C8 (plan.md). python run_free.py [key ...]

Development years 2016-2022 choose, 2023 to 15 Dec 2026 are the exposed check. Lines: main's own pre-toss 20/35/50/65/80%
points (half points). Two contracts per match (each side named), batting order unknown."""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[3]
OUT = WORK / "agents" / "bsb_cri" / "out"
for p in (HERE, WORK / "harness"):
    sys.path.insert(0, str(p))
import free_fit as FF  # noqa: E402
import free_lab as L  # noqa: E402
import score as SC  # noqa: E402

YE = range(2016, 2027)
DEV, EXP = (2016, 2022), (2023, 2026)
T0 = time.time()


def log(*a):
    print(round(time.time() - T0), *a, flush=True)


def y_have(t, key):
    if key.endswith("total"):
        y, v = t.y_total.to_numpy(float), t.valid_total.to_numpy(bool) & t.inns.eq(1).to_numpy()
    else:
        c = {"T20_p": "pmain", "T20_o10": "o10", "ODI_o10": "o10", "ODI_o5": "o5"}[key]
        y, v = t["y_" + c].to_numpy(float), t["valid_" + c].to_numpy(bool)
    return y, v & np.isfinite(y)


def fam_of(t):
    return np.array([("w" if g == "female" else "m") + ("i" if x == "international" else "l")
                     for g, x in zip(t.gender, t.team_type)])


class Key:
    """Everything of one target that does not depend on the variant."""

    def __init__(self, t, means, key, ids, ph):
        self.key, self.t, self.total = key, t, key.endswith("total")
        self.mf, self.mc = means[key]
        if self.total:
            self.mc = self.mf
        self.y, have = y_have(t, key)
        self.i2 = t.inns2.to_numpy()
        self.mu = np.where(self.i2 > 0, self.mc, self.mf)
        self.have = have & np.isfinite(self.mu) & (self.mu > 0)
        self.r = np.where(self.have, self.y / np.where(self.mu > 0, self.mu, 1) - 1, np.nan)
        self.year = t.year.to_numpy()
        self.fam = fam_of(t)
        self.Z, self.state = FF.states(t, ids, self.r, self.have)
        self.J, self.jlast = FF.joint_ratings(t, ids, np.nan_to_num(self.r), self.have)
        self.ph = ph[:len(t)]
        z = np.load(OUT / f"frame_{key}.npz")
        self.keep = (z["ow"] < len(t)) & (z["op"] < len(t))  # frames were built on the unfiltered table
        self.fr = {k: z[k][self.keep] for k in z.files}
        self.ev = np.isin(self.fr["year"], list(YE)) & np.isfinite(self.fr["L"]).all(1)
        ch = L.committed()["chase"]["ODI" if key.startswith("ODI") else "T20"]
        self.ch, self.ov = ch, np.array(ch["overshoot"])
        self.cache = {}

    # --- mean
    def means(self, feats, alpha, gbm=False, years=range(2013, 2028)):
        """Walk-forward corrected means (first, chase) with inputs feats ('', 'Z', 'ZJ')."""
        k = (feats, alpha, gbm)
        if k in self.cache:
            return self.cache[k]
        f, c = self.mf.copy(), self.mc.copy()
        fits = {}
        if feats:
            cols = [self.Z] + ([self.J, self.ph] if "J" in feats else [])
            Z = np.column_stack(cols)
            Zr = np.column_stack([Z, self.i2]) if not self.total else Z
            r = np.clip(self.r, -0.8, 1.0)
            if gbm:
                from sklearn.ensemble import HistGradientBoostingRegressor
                B = self.t[L.M.FEATURES].to_numpy(float)
                Xg = np.column_stack([B, Zr])
            for Y in years:
                tr = self.have & (self.year < Y)
                if tr.sum() < 200:
                    continue
                m = FF.ridge_fit(Zr[tr], r[tr], alpha)
                fits[Y] = m
                te = self.year == Y
                g = None
                if gbm and Y >= 2014 and Y < 2027 and te.any():
                    res = np.clip((1 + r[tr]) / (1 + FF.ridge_apply(m, Zr[tr])) - 1, -0.8, 1.0)
                    g = HistGradientBoostingRegressor(max_iter=120, learning_rate=0.03, max_leaf_nodes=8,
                                                      min_samples_leaf=200, l2_regularization=10.0,
                                                      random_state=0).fit(Xg[tr], res)
                for arr, base, i2 in ((f, self.mf, 0.0), (c, self.mc, 1.0)):
                    if not te.any():
                        continue
                    z = np.column_stack([Z[te], np.full(te.sum(), i2)]) if not self.total else Z[te]
                    v = base[te] * (1 + FF.ridge_apply(m, z))
                    if g is not None:
                        v = v * (1 + 0.5 * np.clip(g.predict(np.column_stack([B[te], z])), -0.25, 0.25))
                    arr[te] = v
        self.cache[k] = (f, c, fits)
        return self.cache[k]

    def dist(self, f, c, Y, fam):
        """Residual distribution(s) for year Y from the out-of-time residuals of Y-6..Y-1."""
        mu = np.where(self.i2 > 0, c, f)
        pool = self.have & (self.year < Y) & (self.year >= Y - 6) & np.isfinite(mu)
        if self.total is False and self.key.startswith("ODI"):
            pass
        if fam:
            return FF.family_dists(self.y[pool] - mu[pool], mu[pool], self.fam[pool])
        return {"*": FF.make_dist(self.y[pool] - mu[pool], mu[pool])[0]}

    def probs(self, D, f, c, rows, par, nodes=None):
        """P(over) for frame rows (batting first, chasing)."""
        fr = self.fr
        ow, op, LL = fr["ow"][rows], fr["op"][rows], fr["L"][rows]
        A, B = np.empty(LL.shape), np.empty(LL.shape)
        fa = self.fam[ow]
        for g in np.unique(fa):
            d = D.get(g, D["*"])
            if "tab" not in d:
                d["tab"] = L.dist_table(d)
            q = fa == g
            mu = f[ow[q]]
            A[q] = L.p_first(d["tab"], mu, L.sd_of(d, mu), LL[q])
            if self.total:
                u = mu + par[0]
                B[q] = L.p_chase(d["tab"], f[op[q]], L.sd_of(d, f[op[q]]), u, L.sd_of(d, u) * par[2], par[1], self.ov, LL[q])
            else:
                B[q] = L.p_first(d["tab"], c[ow[q]], L.sd_of(d, c[ow[q]]), LL[q])
        return A, B

    def fit_chase(self, D, f, c, Y, mode, start):
        """(shift, rho, spread) by log loss on the chases of Y-6..Y-1."""
        fr = self.fr
        tr = np.where(~fr["first"] & (fr["year"] < Y) & (fr["year"] >= Y - 6) & np.isfinite(fr["L"]).all(1)
                      & np.isfinite(f[fr["op"]]))[0]
        rng = np.random.default_rng(Y)
        if len(tr) > 3000:
            tr = rng.choice(tr, 3000, replace=False)
        hit = (fr["y"][tr][:, None] > fr["L"][tr]).astype(float)

        def loss(p):
            _, B = self.probs(D, f, c, tr, (p[0], float(np.clip(p[1], -0.3, 0.9)), float(np.clip(p[2], 0.6, 1.6))))
            return float(SC.logloss(np.clip(B, 1e-4, 1 - 1e-4), hit).mean())
        if mode == "shift":
            v = [(loss((s, self.ch["rho"], 1.0)), s) for s in range(-20, 11, 5)]
            return (float(min(v)[1]), self.ch["rho"], 1.0)
        if mode == "grid":
            v = [(loss((s, r, 1.0)), s, r) for s in range(-20, 11, 5) for r in (0.0, 0.15, 0.3, 0.45)]
            return (float(min(v)[1]), min(v)[2], 1.0)
        from scipy.optimize import minimize
        x0 = np.array(start)
        o = minimize(loss, x0, method="Nelder-Mead", options=dict(maxfev=70, xatol=0.05, fatol=1e-6,
                     initial_simplex=x0 + np.array([[0, 0, 0], [6, 0, 0], [0, 0.15, 0], [0, 0, 0.1]])))
        return (float(o.x[0]), float(np.clip(o.x[1], -0.3, 0.9)), float(np.clip(o.x[2], 0.6, 1.6)))

    def run(self, feats="", alpha=300.0, chase="main", fam=False, gbm=False, cal=False, years=YE):
        fr = self.fr
        f, c, _ = self.means(feats, alpha, gbm)
        P = np.full((2, *fr["L"].shape), np.nan)
        par, start = {}, (0.0, 0.2, 1.0)
        ys = range(2014, max(years) + 1) if cal else years
        for Y in ys:
            r = np.where((fr["year"] == Y) & np.isfinite(fr["L"]).all(1) & np.isfinite(f[fr["ow"]]) & np.isfinite(f[fr["op"]]))[0]
            if not len(r):
                continue
            D = self.dist(f, c, Y, fam)
            p = (float(self.ch["shift"]), self.ch["rho"], 1.0)
            if self.total and chase != "main":
                p = self.fit_chase(D, f, c, Y, chase, start)
                start = p
            par[Y] = p
            P[0][r], P[1][r] = self.probs(D, f, c, r, p)
        if cal:
            P = self.calibrate(P)
        return P, par

    def calibrate(self, P, years=YE, k=400.0):
        """Per family and batting order: logit(p') = a + b logit(p), earlier years only, shrunk to a = 0, b = 1."""
        fr, Q = self.fr, P.copy()
        fa = self.fam[fr["ow"]]
        hit = (fr["y"][:, None] > fr["L"]).astype(float)
        lo = lambda p: np.log(np.clip(p, 1e-4, 1 - 1e-4) / (1 - np.clip(p, 1e-4, 1 - 1e-4)))
        self.cal = {}
        for Y in years:
            for g in np.unique(fa):
                for i in (0, 1):
                    tr = (fr["year"] < Y) & (fr["year"] >= Y - 6) & (fa == g) & (fr["first"] == (i == 0)) & np.isfinite(P[i]).all(1)
                    te = (fr["year"] == Y) & (fa == g) & np.isfinite(P[i]).all(1)
                    a, b = logit_fit(lo(P[i][tr]).ravel(), hit[tr].ravel(), k) if tr.sum() > 100 else (0.0, 1.0)
                    self.cal[(Y, g, i)] = (a, b)
                    Q[i][te] = 1 / (1 + np.exp(-(a + b * lo(P[i][te]))))
        return Q


def logit_fit(x, y, k):
    """Penalised logistic slope/intercept: penalty k pseudo-rows (x5 lines) towards the identity."""
    a, b = 0.0, 1.0
    for _ in range(25):
        p = 1 / (1 + np.exp(-(a + b * x)))
        w = p * (1 - p)
        g = np.array([(y - p).sum() - k * a, ((y - p) * x).sum() - k * (b - 1)])
        H = np.array([[w.sum() + k, (w * x).sum()], [(w * x).sum(), (w * x * x).sum() + k]])
        d = np.linalg.solve(H, g)
        a, b = a + d[0], b + d[1]
        if abs(d).max() < 1e-7:
            break
    return float(a), float(np.clip(b, 0.5, 1.6))


def pre(P):
    return 0.5 * (P[0] + P[1])


def known(P, first):
    return np.where(first[:, None], P[0], P[1])


def compare(K, new, old, rows, what="pre", reps=2000):
    fr = K.fr
    f = pre if what == "pre" else (lambda P: known(P, fr["first"]))
    hit = (fr["y"][:, None] > fr["L"]).astype(float)[rows]
    a, b = np.clip(f(new)[rows], 1e-4, 1 - 1e-4), np.clip(f(old)[rows], 1e-4, 1 - 1e-4)
    g = np.repeat(fr["mid"][rows], 5)
    d = SC.paired(a.ravel(), b.ravel(), hit.ravel(), g, reps=reps)
    d["slope"] = SC.slope(a.ravel(), hit.ravel())[0]
    d["slope_old"] = SC.slope(b.ravel(), hit.ravel())[0]
    return d


def period(K, p):
    return K.ev & (K.fr["year"] >= p[0]) & (K.fr["year"] <= p[1])


def show(K, name, new, old, log_rows):
    good = np.isfinite(new[0]).all(1) & np.isfinite(old[0]).all(1) & np.isfinite(new[1]).all(1)
    res = {}
    for per, lab in ((DEV, "dev"), (EXP, "exposed")):
        for what in ("pre", "known"):
            d = compare(K, new, old, period(K, per) & good, what)
            res[(lab, what)] = d
            log_rows.append(dict(key=K.key, step=name, period=lab, order=what, **{k: round(v, 5) for k, v in d.items()}))
    a, b = res[("dev", "pre")], res[("exposed", "pre")]
    keep = a["hi"] < 0 and b["diff"] <= 0
    log(f"{K.key:10s} {name:22s} dev {a['new']:.5f} {a['diff']:+.5f} ({a['lo']:+.5f},{a['hi']:+.5f}) s{a['slope']:.2f} | "
        f"exp {b['new']:.5f} {b['diff']:+.5f} ({b['lo']:+.5f},{b['hi']:+.5f}) s{b['slope']:.2f} {'KEEP' if keep else ''}")
    return keep


def main(keys):
    import pandas as pd
    t = L.load()
    means = L.wf_means(t)
    ids = FF.ids_of(t)
    phf = OUT / "phase_J.npy"
    if phf.exists():
        ph = np.load(phf)
    else:
        ph = np.column_stack([FF.joint_ratings(t, ids, np.nan_to_num(r), np.isfinite(r), start=2012)[0].sum(1)
                              for r in FF.phases(t)])
        np.save(phf, ph)
    log("phases", ph.std(0))
    for key in keys:
        K = Key(t, means, key, ids, ph)
        log(key, "states ready")
        fr, rows = K.fr, []
        main_ = np.array([fr["main_f"], fr["main_c"]])
        assume = np.array([fr["main_f"], fr["main_f"]])
        show(K, "main p (assumes first)", main_, assume, rows)
        best, spec = main_, {}
        P, _ = K.run()
        show(K, "rebuilt base", P, main_, rows)
        store = {"main": main_, "rebuilt": P}
        br = dict(feats="Z", alpha=300.0 if key.startswith("T20") else 30.0) if key in ("T20_p", "ODI_o5") else {}
        steps = [("C1 imp1", dict(br, **({"chase": "shift" if key == "T20_total" else "grid"} if K.total else {})))]
        if not steps[0][1]:
            steps = []
        if K.total:
            steps.append(("C2 chase2", dict(chase="nm")))
        steps += [("C3 level", dict(feats="Z", alpha=300.0)), ("C4 joint", dict(feats="ZJ", alpha=300.0)),
                  ("C5 shape", dict(fam=True)), ("C6 gbm2", dict(feats="ZJ", gbm=True)), ("C7 temp", dict(cal=True))]
        for name, add in steps:
            s2 = dict(spec, **add)
            P, par = K.run(**s2)
            store[name.split()[0]] = P
            if show(K, name, P, best, rows):
                best, spec = P, s2
            if K.total:
                log("   chase", {Y: tuple(round(x, 2) for x in p) for Y, p in par.items() if Y >= 2020})
        log(key, "KEPT", spec)
        show(K, "kept vs main pre-toss", best, main_, rows)
        show(K, "kept vs main p", best, assume, rows)
        store["best"] = best
        np.savez_compressed(OUT / f"var_{key}.npz", **store)
        (OUT / f"spec_{key}.json").write_text(json.dumps(spec))
        pd.DataFrame(rows).to_csv(OUT / f"steps_{key}.csv", index=False)


if __name__ == "__main__":
    main(sys.argv[1:] or list(L.KEYS))
