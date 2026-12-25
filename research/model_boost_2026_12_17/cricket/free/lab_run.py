"""Walk-forward test of the 23 Dec 2026 variants against the served bookmaker-free cricket model (plan_20261223.md). Research only.

    python lab_run.py frame            lines and contracts (same for every arm; from the 17 Dec model, never from results or prices)
    python lab_run.py arm A inc        the served model rebuilt year by year
    python lab_run.py arm V1 inc       V1 keys                python lab_run.py arm A spread     V2
    python lab_run.py arm A formats    V3 (one-day totals)    python lab_run.py arm lag30 inc    E1
    python lab_run.py score            every comparison -> results/variants_20261223.csv"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[3] / "harness")]
import free_fit as FF  # noqa: E402
import free_lab as L  # noqa: E402
import lab_tables as T  # noqa: E402
import run_free as R  # noqa: E402
import score as SC  # noqa: E402

OUT = R.OUT = T.OUT
SPEC = {k: v["spec"] for k, v in json.loads((HERE / "params" / "free_params.json").read_text(encoding="utf8"))["targets"].items()}
DEV, EXP = (2016, 2022), (2023, 2026)
T0 = time.time()
FILL = "F" if os.environ.get("LAB_FILL") else ""    # LAB_FILL=1: missing second-innings targets filled (plan), own frames and arms


def fill_targets(t):
    """Missing target = first innings + 1 in full overs, only where no rain rule is recorded and both innings had full length."""
    first = t[t.inns == 1].drop_duplicates("match_id").set_index("match_id")
    alloc = np.where(t.fmt.eq("ODI"), 50, 20)
    m = t.match_id
    q = (t.inns.eq(2) & t.target_overs.isna() & t.method.eq("") & m.map(first.method).eq("") & t.sched_overs.eq(alloc) & m.map(first.sched_overs).eq(alloc)
         & m.map(first.valid_total).fillna(False).astype(bool) & t.fmt.ne("HUN"))
    t.loc[q, "target_runs"], t.loc[q, "target_overs"] = m[q].map(first.total) + 1, alloc[q]
    t["filled"] = m.isin(m[q])
    return t


def log(*a):
    print(round(time.time() - T0), *a, flush=True)


def table(name, last="2026-12-15"):
    t = pd.read_parquet(OUT / f"table_{name}.parquet")
    t = t.loc[t.date <= pd.Timestamp(last)].reset_index(drop=True)
    t["year"], t["day"] = t.date.dt.year, t.date.map(lambda d: d.toordinal())
    t["inns2"] = (t.inns == 2).astype(float)
    if FILL:
        t = fill_targets(t)
    t["y_pmain"] = np.select([t.fmt.eq("ODI"), t.fmt.eq("HUN")], [t.y_o10, t.y_o5], t.y_o6)
    t["valid_pmain"] = np.select([t.fmt.eq("ODI"), t.fmt.eq("HUN")], [t.valid_o10, t.valid_o5], t.valid_o6).astype(bool)
    return t


def wf(t, key, chosen=L.committed()["chosen"]):
    """Year-Y mean model (fitted before Y) on every row: as if batting first, as if chasing."""
    year, grp = t.year.to_numpy(), (t.fmt.eq("ODI") if key.startswith("ODI") else t.fmt.ne("ODI")).to_numpy()
    a = np.full((2, len(t)), np.nan)
    for Y in range(2012, 2027):
        r = grp & (year == Y)
        if r.any():
            m = json.loads((L.PRIV / "wf_models" / f"{key}_{Y}.json").read_text())[chosen[key]]
            X = np.array(t.loc[r, m["cols"]].to_numpy(float), copy=True)
            for i in (0, 1):
                if "inns2" in m["cols"]:
                    X[:, m["cols"].index("inns2")] = i
                a[i, r] = L.M.predict_mean(m, X)
    return a


def frame(keys=None):
    t = table("A")
    dists = json.loads((L.PRIV / "wf_dists.json").read_text())
    for key in keys or L.KEYS:
        f, c = wf(t, key)
        p = L.pairs(t, key)
        ow, op = np.r_[p["a"], p["b"]], np.r_[p["b"], p["a"]]
        fr = dict(ow=ow, op=op, y=np.r_[p["y1"], p["y2"]], first=np.r_[np.ones(len(p["a"]), bool), np.zeros(len(p["b"]), bool)],
                  mid=np.r_[p["mid"], p["mid"]], year=np.r_[p["year"], p["year"]], group=np.r_[p["group"], p["group"]].astype(str))
        LL, F1, F2 = (np.full((len(ow), 5), np.nan) for _ in range(3))
        ch = L.committed()["chase"]["ODI" if key.startswith("ODI") else "T20"]
        for Y in range(2012, 2027):
            r = np.where((fr["year"] == Y) & np.isfinite(f[ow]) & np.isfinite(f[op]))[0]
            if not len(r):
                continue
            d = dists[key][str(max(Y, 2016))]                     # before 2016 only the chase settings are fitted on these rows
            tab, mu, mt = L.dist_table(d), f[ow[r]], f[op[r]]

            def pr(x):
                a = L.p_first(tab, mu, L.sd_of(d, mu), x)
                if key.endswith("total"):
                    b = L.p_chase(tab, mt, L.sd_of(d, mt), mu + ch["shift"], L.sd_of(d, mu + ch["shift"]), ch["rho"], np.array(ch["overshoot"]), x)
                else:
                    b = L.p_first(tab, c[ow[r]], L.sd_of(d, c[ow[r]]), x)
                return a, b
            lo, hi = np.zeros((len(r), 5)), np.full((len(r), 5), 500.0)
            for _ in range(13):
                m = (lo + hi) / 2
                up = 0.5 * sum(pr(m)) > np.array(L.QL)[None, :]
                lo, hi = np.where(up, m, lo), np.where(up, hi, m)
            LL[r] = np.floor((lo + hi) / 2) + 0.5
            F1[r], F2[r] = pr(LL[r])
        np.savez_compressed(OUT / f"frame{FILL}_{key}.npz", L=LL, main_f=F1, main_c=F2, **fr)
        log("frame", key, len(ow), {k: int((p["group"] == k).sum()) for k in np.unique(p["group"])})


class K2(R.Key):
    def __init__(self, t, key, ids=None, ph=None):
        self.key, self.t, self.total = key, t, key.endswith("total")
        self.mf, self.mc = wf(t, key)
        if self.total:
            self.mc = self.mf
        self.y, have = R.y_have(t, key)
        self.i2 = t.inns2.to_numpy()
        self.mu = np.where(self.i2 > 0, self.mc, self.mf)
        self.have = have & np.isfinite(self.mu) & (self.mu > 0)
        self.r = np.where(self.have, self.y / np.where(self.mu > 0, self.mu, 1) - 1, np.nan)
        self.year, self.fam = t.year.to_numpy(), R.fam_of(t)
        if ids is not None:
            self.Z, self.state = FF.states(t, ids, self.r, self.have)
            self.J, self.jlast = FF.joint_ratings(t, ids, np.nan_to_num(self.r), self.have)
            self.ph = ph
        z = np.load(OUT / f"frame{FILL}_{key}.npz")
        self.fr = {k: z[k] for k in z.files}
        ch = L.committed()["chase"]["ODI" if key.startswith("ODI") else "T20"]
        self.ch, self.ov, self.cache = ch, np.array(ch["overshoot"]), {}
        self.m = np.ones(len(t))
        n = lambda c, k: 1 / (1 + np.expm1(np.nan_to_num(t[c].to_numpy(float))) / k)   # 1 = no history, 0 = plenty
        self.H = np.column_stack([n("comp_n", 25.0), n("bat_n", 5.0), n("bowl_n", 5.0)])

    def probs(self, D, f, c, rows, par, nodes=None):
        fr, d = self.fr, D["*"]
        ow, op, LL = fr["ow"][rows], fr["op"][rows], fr["L"][rows]
        if "tab" not in d:
            d["tab"] = L.dist_table(d)
        mu, m = f[ow], self.m
        A = L.p_first(d["tab"], mu, L.sd_of(d, mu) * m[ow], LL)
        if self.total:
            u = mu + par[0]
            return A, L.p_chase(d["tab"], f[op], L.sd_of(d, f[op]) * m[op], u, L.sd_of(d, u) * par[2] * m[ow], par[1], self.ov, LL)
        return A, L.p_first(d["tab"], c[ow], L.sd_of(d, c[ow]) * m[ow], LL)

    def spread(self, f, c, Y):
        """log multiplier = b . H, by penalised Gaussian likelihood on the out-of-time residuals of Y-6..Y-1; then the shape is rebuilt."""
        from scipy.optimize import minimize
        mu = np.where(self.i2 > 0, c, f)
        q = self.have & (self.year < Y) & (self.year >= Y - 6) & np.isfinite(mu)
        res, H = self.y[q] - mu[q], self.H[q]
        d, _ = FF.make_dist(res, mu[q])
        z = res / L.sd_of(d, mu[q])

        def loss(b):
            g = b[0] + H @ b[1:]
            return float((g + 0.5 * z * z * np.exp(-2 * g)).sum() + 10.0 * (b[1:] ** 2).sum())
        b = minimize(loss, np.zeros(4), method="BFGS").x[1:]
        self.m = np.exp(np.clip(self.H @ b, -0.5, 0.7))
        return {"*": FF.make_dist(res / self.m[q], mu[q])[0]}, b

    def run2(self, mode, years=range(2016, 2027)):
        fr, spec = self.fr, SPEC[self.key]
        f, c, _ = self.means(spec.get("feats", ""), spec.get("alpha", 300.0))
        if mode == "formats":
            x = self.t[T.EXTRA].to_numpy(float)
            thin = self.H[:, 1:]
            Z = np.column_stack([x[:, 0], x[:, 1], x[:, 0] * thin[:, 0], x[:, 1] * thin[:, 1]])
            f = f.copy()
            for Y in range(2013, 2028):
                q, te = self.have & (self.year < Y), self.year == Y
                if q.sum() >= 200 and te.any():
                    f[te] = self.mf[te] * (1 + FF.ridge_apply(FF.ridge_fit(Z[q], np.clip(self.r[q], -0.8, 1.0), 300.0), Z[te]))
            c = f
        P, par, start = np.full((2, *fr["L"].shape), np.nan), {}, (0.0, 0.2, 1.0)
        intl = np.isin(fr["group"].astype(str), ("T20I men", "T20I women"))
        for Y in years:
            r = np.where((fr["year"] == Y) & np.isfinite(fr["L"]).all(1) & np.isfinite(f[fr["ow"]]) & np.isfinite(f[fr["op"]]))[0]
            self.m = np.ones(len(self.t))
            D, b = self.spread(f, c, Y) if mode == "spread" else (self.dist(f, c, Y, False), None)
            main = (float(self.ch["shift"]), self.ch["rho"], 1.0)
            p = main
            if spec.get("chase"):
                p = start = self.fit_chase(D, f, c, Y, spec["chase"], start)
            par[Y] = (p, None if b is None else b.tolist())
            P[0][r], P[1][r] = self.probs(D, f, c, r, p)
            if self.key == "T20_total":                          # leagues keep the 17 Dec chase, as served
                q = r[~intl[r]]
                P[0][q], P[1][q] = self.probs(D, f, c, q, main)
        return P, par, f


def arm(name, mode, keys=None):
    import free_lab
    old = dict(free_lab.M.RENAMED)
    if name == "V1":
        free_lab.M.RENAMED.update(T.RENAMED_2026)
    t = table(name)
    z = table("A")
    assert (t.match_id.to_numpy() == z.match_id.to_numpy()).all() and (t.inns.to_numpy() == z.inns.to_numpy()).all()
    store = {}
    for key in keys or (("ODI_total",) if mode == "formats" else L.KEYS):
        ids = ph = None
        if "J" in SPEC[key].get("feats", ""):
            ids = FF.ids_of(t)
            pf = OUT / f"phase_{name}.npy"
            ph = np.load(pf) if pf.exists() else np.column_stack([FF.joint_ratings(t, ids, np.nan_to_num(r), np.isfinite(r), start=2012)[0].sum(1)
                                                                  for r in FF.phases(t)])
            np.save(pf, ph)
        K = K2(t, key, ids, ph)
        P, par, f = K.run2(mode)
        store[key] = P
        store[key + "|mf"] = f
        log(name, mode, key, {y: v for y, v in par.items() if y in (2016, 2026)})
    np.savez_compressed(OUT / f"arm{FILL}_{name}_{mode}.npz", **store)
    free_lab.M.RENAMED.clear()
    free_lab.M.RENAMED.update(old)


def paired(new, old, y, g, reps=4000):
    d = (SC.logloss(new, y) - SC.logloss(old, y)).mean(1)
    _, k = np.unique(g, return_inverse=True)
    m = np.bincount(k, d) / np.bincount(k)
    rng = np.random.default_rng(1)
    b = np.concatenate([m[rng.integers(0, len(m), (100, len(m)))].mean(1) for _ in range(reps // 100)])
    q = np.quantile(b, [.025, .975, .0085, .9915])
    return dict(matches=len(m), new=SC.logloss(new, y).mean(), old=SC.logloss(old, y).mean(), diff=m.mean(), lo95=q[0], hi95=q[1], lo98=q[2], hi98=q[3])


def score(pairs):
    out = []
    for label, new, old in pairs:
        if not (OUT / f"arm{FILL}_{new}.npz").exists():
            log("missing", new)
            continue
        A, B = np.load(OUT / f"arm{FILL}_{new}.npz"), np.load(OUT / f"arm{FILL}_{old}.npz") if old != "main" else None
        for key in [k for k in L.KEYS if k in A.files]:
            fr = np.load(OUT / f"frame{FILL}_{key}.npz")
            fr = {k: fr[k] for k in fr.files}
            P, Q = A[key], B[key] if B is not None else np.array([fr["main_f"], fr["main_c"]])
            hit = (fr["y"][:, None] > fr["L"]).astype(float)
            ok = np.isfinite(P).all((0, 2)) & np.isfinite(Q).all((0, 2))
            grp = fr["group"].astype(str)
            moved = np.abs(P - Q).max((0, 2)) > 1e-9
            mv = np.isin(fr["mid"], fr["mid"][moved])
            sets = {"all": ok, "affected matches": mv, "BBL + WBBL": np.isin(grp, ("BBL", "WBBL"))}
            sets.update({g: grp == g for g in np.unique(grp)})
            for (a, b), per in ((DEV, "choosing 2016-22"), (EXP, "later 2023-15 Dec 26")):
                for nm, s in sets.items():
                    r = ok & s & (fr["year"] >= a) & (fr["year"] <= b)
                    if len(np.unique(fr["mid"][r])) < 30 or (nm == "affected matches" and mv[ok].all()):
                        continue
                    for how in ("unknown", "known"):
                        p, q = ((x[0] + x[1]) / 2 if how == "unknown" else np.where(fr["first"][:, None], x[0], x[1]) for x in (P, Q))
                        p, q = np.clip(p[r], 1e-4, 1 - 1e-4), np.clip(q[r], 1e-4, 1 - 1e-4)
                        d = paired(p, q, hit[r], fr["mid"][r])
                        d.update(slope_new=SC.slope(p.ravel(), hit[r].ravel())[0], slope_old=SC.slope(q.ravel(), hit[r].ravel())[0],
                                 said=p.mean(), was=hit[r].mean())
                        out.append(dict(variant=label, contract=key, period=per, group=nm, order=how, **{k: round(float(v), 5) for k, v in d.items()}))
                        if nm in ("all", "affected matches", "BBL + WBBL") and how == "unknown":
                            log(f"{label:9s} {key:9s} {per[:8]} {nm:17s} n={d['matches']:5.0f} {d['new']:.4f} {d['diff']:+.5f} 95({d['lo95']:+.5f},{d['hi95']:+.5f}) "
                                f"98({d['lo98']:+.5f},{d['hi98']:+.5f}) slope {d['slope_new']:.2f}")
    return pd.DataFrame(out)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "frame":
        frame(a[1:])
    elif a[0] == "arm":
        arm(a[1], a[2], a[3:] or None)
    else:
        S = score([("served", "A_inc", "main"), ("V1 keys", "V1_inc", "A_inc"), ("V2 spread", "A_spread", "A_inc"), ("V3 formats", "A_formats", "A_inc")]
                  + [(f"E1 {n}d old", f"lag{n}_inc", "A_inc") for n in (7, 30, 90)])
        (HERE / "results").mkdir(exist_ok=True)
        S.to_csv(HERE / "results" / "variants_20261223.csv", index=False)
