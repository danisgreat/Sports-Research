"""What to serve when a side or the competition has no history (addendum of plan.md). Games to 15 Dec 2026 only.

    python unknown_lab.py make     # 10 groups of competitions taken out in turn -> <private>/free/unknown.parquet
    python unknown_lab.py seen     # only the rows of known competitions with an unknown side
    python unknown_lab.py test     # results/unknown_test.csv, results/unknown_choice.json

A competition taken out: its games get no result, so the ratings never learn from them, and its own parameters are replaced by
centre A, B or C (taken from the other competitions on the first of the month). Trees: one fit on games before 2016 for 2016-2022 and
one on games before 2023 for 2023-2026. Layer: the yearly walk-forward fits of `lab.py final`, with offsets of zero for the unseen
competition and sides, rest set to 7 days, and the normal-speed corner ratings in place of the two extra speeds."""
from __future__ import annotations

import json
import sys
import time

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

import lab as LB  # first: it puts the soccer folder and the harness on the path
import dist as D
import experiments as X
import identity as I
import kinds as K
import model as M
import score as SC

CP = ("mu", "home", "fh", "cm", "chome", "cn", "ccn", "fhn")
LINES = {"ft": (1.5, 2.5, 3.5), "fh": (.5, 1.5), "corners": (8.5, 9.5, 10.5, 11.5)}      # overall over rate 20-80%
FOLDS, CAP = 10, 1500


def walk(e, P, months):
    """M.run in monthly slices, with a copy of the competition parameters at each month's start."""
    n, st, out, snap = len(e["h"]), None, [], {}
    nt, nc, npool = len(e["tpool"]), int(e["c"].max()) + 1, int(e["tpool"].max()) + 1
    st = M.new_state(nt, nc, npool, P)
    cut = np.r_[0, np.flatnonzero(np.diff(months)) + 1, n]
    for i, j in zip(cut[:-1], cut[1:]):
        snap[months[i]] = {k: np.array(st[k], float) for k in CP}
        part = {k: (v if k == "tpool" else v[i:j]) for k, v in e.items()}
        o, st = M.run(part, P, state=st)
        out.append(o)
    return {k: np.concatenate([o[k] for o in out]) for k in out[0]}, snap


def make(groups=(-1, *range(FOLDS))):
    t0 = time.time()
    g = pd.read_parquet(LB.PRIV / "tables/games.parquet").reset_index(drop=True)
    P = M.Params(**json.loads((LB.BASEP / "stage1_params.json").read_text()))
    e, teams, comps, _ = M.encode(g)
    yr = g.date.dt.year.to_numpy()
    months = yr * 12 + g.date.dt.month.to_numpy() - 1
    info = json.loads((LB.HERE / "params/identity.json").read_text())["comps"]
    kind = np.array([K.group(info[c][0]) for c in comps]); ctry = np.array([info[c][1] for c in comps])
    cup = g.groupby("comp")[["cup", "intl_club"]].max().max(axis=1).reindex(comps).to_numpy(bool) | (ctry == "intl")
    Y = X.targets(g)
    rng = np.random.default_rng(7)
    fold = np.empty(len(comps), int)
    for k in np.unique(kind):                                   # spread each kind over the groups
        ix = rng.permutation(np.flatnonzero(kind == k)); fold[ix] = (np.arange(len(ix)) + rng.integers(FOLDS)) % FOLDS
    from sklearn.ensemble import HistGradientBoostingRegressor
    o, _ = walk(e, P, months)
    F = M.features(o, g)
    names = list(F.columns)
    trees = {}
    for cutoff in (2016, 2023):
        ready = (o["ngh"] >= 3) & (o["nga"] >= 3) & (yr >= 2007) & (yr < cutoff)
        for f in LB.FAMS:
            ok = ready & np.isfinite(Y[f]) & ((o["cngh"] >= 3) & (o["cnga"] >= 3) if f == "corners" else True)
            ix = np.flatnonzero(ok)[-160_000:]
            trees[cutoff, f] = HistGradientBoostingRegressor(**X.HGB, random_state=cutoff).fit(F.iloc[ix], Y[f][ix])
    print("trees", round(time.time() - t0), flush=True)
    del F
    fits = {f: json.loads((LB.OUT / f"fits_{f}.json").read_text()) for f in LB.FAMS}
    rows = []
    last_comp, last_league = {}, {}
    for k in groups:
        if k < 0:                                               # known competitions, a side without any earlier game
            ix = np.flatnonzero((yr >= 2016) & ((o["ngh"] == 0) | (o["nga"] == 0)) & (o["cn"] >= 200))
            oo, snap, variants = o, None, ("seen",)
        else:
            out = fold[e["c"]] == k
            e2 = dict(e, **{q: np.where(out, np.nan, e[q]) for q in ("fth", "fta")})
            oo, snap = walk(e2, P, months)
            ix = np.flatnonzero(out & (yr >= 2016) & ~e["bnd"])
            ix = np.sort(np.concatenate([rng.permutation(z)[:CAP] for z in np.split(ix[np.argsort(e["c"][ix], kind="stable")],
                                         np.flatnonzero(np.diff(np.sort(e["c"][ix]))) + 1)]))
            # last competition and last domestic league of each side before each test game, among the ones kept
            want = {}
            for i in ix:
                want.setdefault(months[i], []).append(i)
            lc, ll = np.full(len(teams), -1), np.full(len(teams), -1)
            La, Lb = np.full((len(ix), 2), -1), np.full((len(ix), 2), -1)
            pos = {i: q for q, i in enumerate(ix)}
            C, H, A = e["c"], e["h"], e["a"]
            for i in range(len(g)):                             # updates are read up to the previous row: same-day leaks cannot occur within a side
                if i in pos:
                    La[pos[i]] = lc[H[i]], lc[A[i]]; Lb[pos[i]] = ll[H[i]], ll[A[i]]
                if not out[i]:
                    lc[H[i]] = lc[A[i]] = C[i]
                    if not cup[C[i]]:
                        ll[H[i]] = ll[A[i]] = C[i]
            variants = ("A", "B", "C")
        c = e["c"][ix]; neu = e["neutral"][ix]
        base = {q: v[ix] for q, v in oo.items()}
        ybase = pd.DataFrame(dict(gid=ix, year=yr[ix], comp=c, kind=kind[c], unseen=k >= 0, ng0=(base["ngh"] == 0).astype(int) + (base["nga"] == 0),
                                  cng0=(base["cngh"] == 0).astype(int) + (base["cnga"] == 0), **{"y_" + f: Y[f][ix] for f in LB.FAMS}))
        for v in variants:
            u = dict(base)
            if v != "seen":
                par = np.empty((len(ix), len(CP)))
                for q, (i, cc) in enumerate(zip(ix, c)):
                    s = snap[months[i]]
                    j = -1
                    if v == "A":
                        j = next((z for z in La[q] if z >= 0 and kind[z] == kind[cc]), -1)
                    elif v == "B" and ctry[cc] != "intl":
                        j = next((z for z in Lb[q] if z >= 0 and kind[z] == kind[cc] and ctry[z] == ctry[cc]), -1)
                    if j >= 0:
                        par[q] = [s[z][j] for z in CP]
                        continue
                    w = (fold != k) & (kind == kind[cc])
                    w = w if (s["cn"][w] > 0).any() else fold != k                                          # no other competition of this kind
                    cn, ccn, fhn = s["cn"][w], s["ccn"][w], s["fhn"][w]
                    cn_, cc_, fh_ = (z if z.sum() else np.ones(len(z)) for z in (cn, ccn, fhn))
                    par[q] = [np.average(s["mu"][w], weights=cn_), np.average(s["home"][w], weights=cn_), np.average(s["fh"][w], weights=fh_),
                              np.average(s["cm"][w], weights=cc_), np.average(s["chome"][w], weights=cc_), 0, 0, 0]
                mu, ho, fh, cm, ch, cn, ccn, fhn = par.T
                dm, dh = mu - P.mu0, (ho - P.home0) * (1 - neu)
                u["lh"], u["la"] = base["lh"] * np.exp(dm + dh), base["la"] * np.exp(dm)
                u["fhs"] = expit(logit(base["fhs"]) - P.fh0 + fh); u["lfh"] = u["fhs"] * (u["lh"] + u["la"])
                dc = cm - P.cm0
                u["lch"], u["lca"] = base["lch"] * np.exp(dc + (ch - P.chome0) * (1 - neu)), base["lca"] * np.exp(dc)
                u.update(mu=mu, home=ho * (1 - neu), cm=cm, cn=cn, ccn=ccn, fhn=fhn, resth=np.full(len(ix), 7.), resta=np.full(len(ix), 7.))
            Fx = M.features(u, g.iloc[ix])[names]
            m1 = {"ft": u["lh"] + u["la"], "fh": u["lfh"], "corners": u["lch"] + u["lca"]}
            m2 = {f: np.where(yr[ix] < 2023, trees[2016, f].predict(Fx), trees[2023, f].predict(Fx)) for f in LB.FAMS}
            R = ybase.assign(variant=v, mis=np.abs(np.log(u["lh"] / u["la"])))
            for f in LB.FAMS:
                z = {"lm1": np.log(m1[f]), "lm2": np.log(m2[f]), "spf": np.log(m1[f]), "sps": np.log(m1[f]), **{"x" + q: np.log(m2[q]) for q in m2}}
                mu_, al = np.empty(len(ix)), np.empty(len(ix))
                for y in np.unique(yr[ix]):
                    q = yr[ix] == y; ft = fits[f][str(y)]
                    mu_[q] = np.exp(ft["b"][0] + sum(b * z[n][q] for b, n in zip(ft["b"][1:], ft["cols"]) if n in z))
                    al[q] = np.maximum(ft["alpha"][0] + ft["alpha"][2] * R.mis.to_numpy()[q], 0) if "alpha" in ft else 0.0 if ft["r"] > 1e6 else 1 / ft["r"]
                R["mu_" + f], R["al_" + f] = mu_, al
            rows.append(R)
        print("group", k, len(ix), round(time.time() - t0), flush=True)
    out = pd.concat(rows, ignore_index=True)
    out["comp"] = comps[out.comp]
    if tuple(groups) == (-1,):
        old = pd.read_parquet(LB.OUT / "unknown.parquet")
        out = pd.concat([out, old[old.unseen]], ignore_index=True)
    out.to_parquet(LB.OUT / "unknown.parquet", index=False)


# ----------------------------------------------------------------------------------------------------------------- test
def probs(d, f, fits, mu=None, al=None):
    """P(over) at the family's fixed lines, one column per line."""
    mu, al = d["mu_" + f].to_numpy() if mu is None else mu, d["al_" + f].to_numpy() if al is None else al
    p = np.empty((len(d), len(LINES[f])))
    for y in d.year.unique():
        q = (d.year == y).to_numpy()
        p[q] = D.curve(mu[q], al[q], fits[f][str(y)]["platt"], f)[:, [int(k) for k in LINES[f]]]
    return p


def fit_spread(mu, al, y, centre):
    """(b, v): log mean' = log centre + b (log mean - log centre), variance term alpha + v, by likelihood."""
    lc, lm = np.log(centre), np.log(mu)
    f = lambda t: -LB.nb_ll(np.exp(lc + t[0] * (lm - lc)), al + max(t[1], 0) + 1e-6, y).mean()
    r = minimize(f, [.8, .02], method="Nelder-Mead", options=dict(xatol=1e-4, fatol=1e-8))
    return float(np.clip(r.x[0], 0, 1.5)), float(max(r.x[1], 0))


def compare(p, q, y, f, grp):
    """Paired log loss over the fixed lines; the interval resamples `grp` (competitions for unseen ones, else games)."""
    n = len(LINES[f])
    Yb = np.column_stack([y > k for k in LINES[f]]).astype(float).ravel()
    return SC.paired(p.ravel(), q.ravel(), Yb, np.repeat(np.asarray(grp).astype(str), n), reps=2000), SC.slope(p.ravel(), Yb)[0]


def test():
    U = pd.read_parquet(LB.OUT / "unknown.parquet")
    fits = {f: json.loads((LB.OUT / f"fits_{f}.json").read_text()) for f in LB.FAMS}
    g = pd.read_parquet(LB.PRIV / "tables/games.parquet").reset_index(drop=True)
    yr = g.date.dt.year.to_numpy(); Y = X.targets(g)
    info = json.loads((LB.HERE / "params/identity.json").read_text())["comps"]
    kd = g.comp.map(lambda c: K.group(info[c][0])).to_numpy()
    rate, mean = {}, {}
    for k in ("men", "women", "youth/reserve"):
        for f in LB.FAMS:
            for y in range(2016, 2028):
                q = (kd == k) & (yr < y) & np.isfinite(Y[f]) & (yr >= y - 6)
                if q.sum() < 200:
                    q = (yr < y) & (yr >= y - 6) & np.isfinite(Y[f])
                rate[k, f, y] = [(Y[f][q] > z).mean() for z in LINES[f]]; mean[k, f, y] = Y[f][q].mean()
    s = U[~U.unseen]                                            # known competitions with an unknown side
    seen = {f: s if f != "corners" else s[s.gid.isin(np.flatnonzero(np.isfinite(Y["corners"])))] for f in LB.FAMS}
    rows, pick = [], {}
    dev, a, b, ex = range(2016, 2023), range(2016, 2020), range(2020, 2023), range(2023, 2027)
    # 1. centre of an unseen competition
    for f in LB.FAMS:
        w = {v: U[U.unseen & (U.variant == v) & np.isfinite(U["y_" + f])].reset_index(drop=True) for v in "ABC"}
        for kind in ("men", "women", "youth/reserve"):
            for nm, ys in (("2016-22", dev), ("2023-26", ex)):
                for v in "BC":
                    q = (w["A"].kind == kind) & w["A"].year.isin(ys)
                    if q.sum() < 100:
                        continue
                    r, sl = compare(probs(w[v][q], f, fits), probs(w["A"][q], f, fits), w[v][q]["y_" + f].to_numpy(), f, w[v][q].comp)
                    rows.append(dict(step="centre", family=f, kind=kind, cls="unseen", years=nm, variant=v, against="A", n_games=int(q.sum()), slope=sl, **r))
    T = pd.DataFrame(rows)
    d = T[(T.years == "2016-22") & (T.kind == "men")]
    score = {"A": 0.0, **{v: float(d[d.variant == v]["diff"].mean()) for v in "BC"}}
    pick["centre"] = min(score, key=score.get)
    # 2-3. spread and refusal per class
    pick["classes"] = {}
    for f in LB.FAMS:
        for unseen in (True, False):
            for kind in ("men", "women", "youth/reserve"):
                src = U[U.unseen & (U.variant == pick["centre"])] if unseen else seen[f]
                src = src[(src.kind == kind) & np.isfinite(src["y_" + f])]
                for u in (0, 1, 2) if unseen else (1, 2):
                    w = src[src.ng0 == u].reset_index(drop=True)
                    name = f"{'unseen' if unseen else 'seen'}|{u}|{kind}|{f}"
                    y = w["y_" + f].to_numpy(float) if len(w) else np.array([])
                    if len(w) < 100 or w.year.isin(dev).sum() < 50:
                        pick["classes"][name] = dict(serve=False, why="too few games to test", games=int(len(w)), comps=int(w.comp.nunique()) if len(w) else 0)
                        continue
                    mu, al = w["mu_" + f].to_numpy(), w["al_" + f].to_numpy()
                    cen = np.array([mean[kind, f, z] for z in w.year]); base = np.array([rate[kind, f, z] for z in w.year])
                    grp = w.comp if unseen else w.gid
                    ia, ib, idev, iex = (w.year.isin(z).to_numpy() for z in (a, b, dev, ex))
                    p = probs(w, f, fits)
                    use = False
                    if ia.sum() >= 50 and ib.sum() >= 50:
                        t = fit_spread(mu[ia], al[ia], y[ia], cen[ia])
                        p1 = probs(w, f, fits, np.exp(np.log(cen) + t[0] * np.log(mu / cen)), al + t[1])
                        r, sl = compare(p1[ib], p[ib], y[ib], f, grp[ib])
                        rows.append(dict(step="spread", family=f, kind=kind, cls=name, years="2020-22", variant=f"b={t[0]:.2f} v={t[1]:.3f}", against="as is", n_games=int(ib.sum()), slope=sl, **r))
                        use = r["hi"] < 0
                    t = fit_spread(mu[idev], al[idev], y[idev], cen[idev]) if use else (1.0, 0.0)
                    if use:
                        p1 = probs(w, f, fits, np.exp(np.log(cen) + t[0] * np.log(mu / cen)), al + t[1])
                        if iex.sum() >= 50:
                            r, sl = compare(p1[iex], p[iex], y[iex], f, grp[iex])
                            rows.append(dict(step="spread", family=f, kind=kind, cls=name, years="2023-26", variant=f"b={t[0]:.2f} v={t[1]:.3f}", against="as is", n_games=int(iex.sum()), slope=sl, **r))
                        p = p1
                    ok = {}
                    for nm, q in (("2016-22", idev), ("2023-26", iex)):
                        if q.sum() < 30:
                            continue
                        r, sl = compare(p[q], base[q], y[q], f, grp[q])
                        ok[nm] = r
                        gap = pd.DataFrame(dict(c=w.comp[q], d=(p[q] - np.column_stack([y[q] > k for k in LINES[f]])).mean(1))).groupby("c").d.agg(["mean", "size"])
                        gap = gap[gap["size"] >= 100]["mean"]
                        rows.append(dict(step="against base rate", family=f, kind=kind, cls=name, years=nm, variant="served", against="over rate of the kind", n_games=int(q.sum()),
                                         slope=sl, comps=int(w.comp[q].nunique()), typical_gap_points=100 * float(gap.abs().median()) if len(gap) else np.nan, **r))
                    nc = int(w.comp[idev].nunique())
                    held = ok.get("2023-26", dict(diff=0.0))["diff"] <= 0                       # the brief: not worse on the exposed years
                    good = ok["2016-22"]["hi"] < 0 and held and nc >= 3
                    why = "beats the plain over rate" if good else "fewer than 3 competitions to test on" if nc < 3 else "does not beat the plain over rate" + ("" if held else " in 2023-26")
                    pick["classes"][name] = dict(serve=bool(good), why=why, b=round(t[0], 4), v=round(t[1], 5), games=int(len(w)), comps=nc,
                                                 dev=[round(ok["2016-22"][z], 5) for z in ("diff", "lo", "hi")],
                                                 exposed=[round(ok["2023-26"][z], 5) for z in ("diff", "lo", "hi")] if "2023-26" in ok else None)
    pick["centre_score_2016_22"] = {k: round(v, 6) for k, v in score.items()}
    pick["centre_mean"] = {k: {f: round(mean[k, f, 2027], 4) for f in LB.FAMS} for k in ("men", "women", "youth/reserve")}
    T = pd.DataFrame(rows); T.to_csv(LB.RES / "unknown_test.csv", index=False)
    path = LB.HERE / "params/identity.json"; served = json.loads(path.read_text())
    served["classes"] = {k: dict(serve=v["serve"], why=v["why"]) for k, v in pick["classes"].items()}
    path.write_text(json.dumps(served, indent=0, sort_keys=True))
    (LB.RES / "unknown_choice.json").write_text(json.dumps(pick, indent=1))
    pd.set_option("display.width", 260); pd.set_option("display.max_columns", 30); pd.set_option("display.max_colwidth", 36)
    print(T.drop(columns=["rows", "games"]).round(4).to_string()); print(json.dumps(pick, indent=0))


if __name__ == "__main__":
    {"make": make, "seen": lambda: make((-1,)), "test": test}[sys.argv[1]]()
