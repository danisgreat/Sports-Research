"""Off-season carry-over of the Australian rules ratings, tested on past seasons (plan_20261223.md).
    python carryover.py   -> results/opening_diagnostics.csv, results/carryover_variants.csv, results/carryover_by_value.csv"""
from pathlib import Path
import os
import sys
import json

import numpy as np
import pandas as pd
from scipy.special import ndtr

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(os.path.dirname(HERE))
SW = os.environ.get("SPORTS_WORK", (Path.home() / "sports_swarm_20261223").as_posix())      # holds data/ and training/
WORK, RES = SW + "/data/australian_rules/work", HERE + "/results"
sys.path.insert(0, SPORT)
import validate as V  # noqa: E402

V.PRIV = SW + "/training/model_boost_2026_12_17/australian_rules"
M = V.M
RHO = (0.5, 0.6, 0.7, 0.8, 0.9)
OFF = np.array([-18, -9, 0, 9, 18]) + 0.5
FAM = np.array(["MARGIN"] * 5 + ["TOTAL"] * 5 + ["WINNER"])
LEVEL = 100 - 5 / 3


def means(d, p, rho):
    f = f"{WORK}/walk_{rho}.npz"
    q = dict(p, regress=rho, regress_t=rho)
    r, X = V.features(d, None, q)
    if not os.path.exists(f):
        mu = V.combine(V.walk_boost(d, X, variants=("rating", "ridge_core", "gbm"), log=lambda s: None))
        # AFLW margins: one third of the rating replaced by the AFLW-tuned one, as served
        imp = json.load(open(SPORT + "/improve_model/params/improve_params.json", encoding="utf8"))["score"]
        n = M.rate(d, dict(p, **imp["aflw_params"]))
        w = (d.comp == "AFLW").to_numpy()
        mu[w, 0] += imp["aflw_swap_weight"] * ((n["eh"] - n["ea"]) - (r["eh"] - r["ea"]))[w]
        np.savez_compressed(f, mu=mu, hga=r["hga"])
    z = np.load(f)
    return z["mu"], z["hga"]


def probs(d, mu, lines):
    """P(over each line) from the residuals of the eight years before, one residual set per competition."""
    P = np.full((len(d), 11), np.nan)
    ok = np.isfinite(mu).all(1)
    for Y in range(2010, 2027):
        rs = ok & d.year.between(Y - 8, Y - 1).to_numpy()
        if rs.sum() < 300:
            continue
        rm = V.ResidualByComp(d[rs], mu[rs])
        for c in ("AFL", "AFLW"):
            te = np.where(ok & (d.year == Y).to_numpy() & (d.comp == c).to_numpy())[0]
            if not len(te):
                continue
            o = rm.m[c]
            for j, (s, a) in enumerate(zip(o.scale(mu[te, 1]), (0, 5))):
                z = o.z[:, j]
                L = np.column_stack([lines[te][:, a:a + 5]] + ([np.full(len(te), 0.5), np.full(len(te), -0.5)] if j == 0 else []))
                x = np.stack([ndtr((mu[te, j][:, None] + s[:, None] * z[None, :] - L[:, k:k + 1]) / (s[:, None] * o.jitter)).mean(1) for k in range(L.shape[1])], 1)
                P[np.ix_(te, range(a, a + 5))] = x[:, :5]
                if j == 0:
                    P[te, 10] = x[:, 5] / (x[:, 5] + 1 - x[:, 6])           # winner, draws dropped
    return np.clip(P, 1e-5, 1 - 1e-5)


def ll(p, y):
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def boot(df, level, n=4000):
    s, c = np.nansum(df, 1), np.isfinite(df).sum(1)
    r, v = np.random.default_rng(0), np.empty(n)
    for a in range(0, n, 200):
        i = r.integers(0, len(s), (200, len(s)))
        v[a:a + 200] = s[i].sum(1) / c[i].sum(1)
    q = (100 - level) / 2
    return s.sum() / c.sum(), *np.percentile(v, [q, 100 - q])


def reg(x, y):
    """slope and its standard error of y on x (with a level)."""
    A = np.column_stack([np.ones(len(x)), x])
    b = np.linalg.lstsq(A, y, rcond=None)[0]
    e = y - A @ b
    return b[1], np.sqrt(e @ e / (len(x) - 2) * np.linalg.inv(A.T @ A)[1, 1])


def main():
    os.makedirs(WORK, exist_ok=True)
    os.makedirs(RES, exist_ok=True)
    d, _ = V.load()
    p = V.params()
    mus, hga = {}, None
    for r in RHO:
        mus[r], h = means(d, p, r)
        hga = h if r == 0.7 else hga
        print("walk", r, flush=True)
    b = mus[0.7]
    fold = pd.read_csv(V.PRIV + "/folds/walk_predictions.csv.gz")
    print("columns of the stored walk:", list(fold.columns)[:14], len(fold))
    lines = np.column_stack([np.floor(b[:, :1]) + OFF, np.floor(b[:, 1:]) + OFF])
    m, t = d.margin.to_numpy(float), d.total.to_numpy(float)
    y = np.column_stack([m[:, None] > lines[:, :5], t[:, None] > lines[:, 5:], m > 0]).astype(float)
    y[m == 0, 10] = np.nan
    # games already played by the side with fewer games this season
    seen, k0 = {}, np.zeros(len(d))
    for i, (c, yr, h, a) in enumerate(zip(d.comp, d.season, d.home, d.away)):
        u, v = seen.get((c, yr, h), 0), seen.get((c, yr, a), 0)
        k0[i] = min(u, v)
        seen[(c, yr, h)], seen[(c, yr, a)] = u + 1, v + 1
    op = k0 < 4
    per = np.where(d.year.between(2016, 2022), "2016-2022", np.where(d.year >= 2023, "2023-2026", ""))
    out = []
    for c in ("AFL", "AFLW"):
        for q in ("2016-2022", "2023-2026"):
            for nm, s in (("first four games", op), ("later", ~op)):
                i = np.where((d.comp == c).to_numpy() & (per == q) & s & np.isfinite(b[:, 0]))[0]
                sm, st = reg(b[i, 0], m[i]), reg(b[i, 1], t[i])
                out.append(dict(comp=c, period=q, part=nm, games=len(i), margin_mae=round(np.abs(m - b[:, 0])[i].mean(), 2), margin_slope=round(sm[0], 2), margin_se=round(sm[1], 2),
                                total_mae=round(np.abs(t - b[:, 1])[i].mean(), 2), total_slope=round(st[0], 2), total_se=round(st[1], 2), total_bias=round((t - b[:, 1])[i].mean(), 2)))
    T = pd.DataFrame(out)
    T.to_csv(RES + "/opening_diagnostics.csv", index=False)
    print(T.to_string())
    P = {r: probs(d, mus[r], lines) for r in RHO}
    LL = {r: ll(P[r], y) for r in RHO}
    B = LL[0.7]
    use = np.isfinite(B[:, 0])
    # every value over the whole period (a table, no choice)
    tab = []
    for c in ("AFL", "AFLW"):
        for q in ("2016-2022", "2023-2026"):
            for nm, s in (("first four games", op), ("whole season", np.ones(len(d), bool))):
                i = np.where(use & (d.comp == c).to_numpy() & (per == q) & s)[0]
                tab.append(dict(comp=c, period=q, part=nm, games=len(i), **{f"rho {r}": round(np.nanmean(LL[r][i]) - np.nanmean(B[i]), 5) for r in RHO}, base=round(np.nanmean(B[i]), 5)))
    print(pd.DataFrame(tab).to_string())
    pd.DataFrame(tab).to_csv(RES + "/carryover_by_value.csv", index=False)
    new, picks = {}, []
    for c, first in (("AFL", 2010), ("AFLW", 2018)):
        L = B.copy()
        for Y in range(2016, 2027):
            tr = use & (d.comp == c).to_numpy() & d.year.between(first, Y - 1).to_numpy()
            r = min(RHO, key=lambda v: (round(np.nanmean(LL[v][tr]), 6), abs(v - 0.7))) if tr.sum() >= 60 else 0.7
            te = (d.comp == c).to_numpy() & (d.year == Y).to_numpy()
            L[te] = LL[r][te]
            picks.append(dict(comp=c, year=Y, value=r))
        new["A1 AFL carry-over" if c == "AFL" else "A2 AFLW carry-over"] = (c, L)
    for c in ("AFL", "AFLW"):
        mu = b.copy()
        for Y in range(2010, 2027):
            cm = (d.comp == c).to_numpy()
            tr = cm & op & np.isfinite(b[:, 0]) & (d.year < Y).to_numpy() & (d.year >= Y - 12).to_numpy()
            te = cm & op & (d.year == Y).to_numpy()
            if tr.sum() < 60 or not te.any():
                continue
            x, z = (b[:, 0] - hga)[tr], (m - hga)[tr]
            s = float(np.clip((x @ z) / (x @ x), 0.5, 1.3))
            mu[te, 0] = hga[te] + s * (b[:, 0] - hga)[te]
            picks.append(dict(comp=c, year=Y, value=round(s, 3), what="A3"))
        new["A3 opening shrink " + c] = (c, ll(probs(d, mu, lines), y))
    rows = []
    for name, (c, L) in new.items():
        for q in ("2016-2022", "2023-2026"):
            for nm, s in (("whole season", np.ones(len(d), bool)), ("first four games", op)):
                i = np.where(use & (d.comp == c).to_numpy() & (per == q) & s)[0]
                for f in ("ALL", "MARGIN", "TOTAL", "WINNER"):
                    k = np.ones(11, bool) if f == "ALL" else FAM == f
                    lv = LEVEL if f == "ALL" else 95
                    e, lo, hi = boot((L - B)[np.ix_(i, k)], lv)
                    rows.append(dict(variant=name, period=q, part=nm, family=f, games=len(i), base=round(np.nanmean(B[np.ix_(i, k)]), 5), diff=round(e, 5), lo=round(lo, 5), hi=round(hi, 5), level=round(lv, 1)))
    R = pd.DataFrame(rows)
    R.to_csv(RES + "/carryover_variants.csv", index=False)
    pd.DataFrame(picks).to_csv(RES + "/carryover_picks.csv", index=False)
    print(R.to_string())
    print(pd.DataFrame(picks).assign(what=lambda x: x.get("what").fillna("carry")).pivot_table(index="year", columns=["what", "comp"], values="value").to_string())


if __name__ == "__main__":
    main()
