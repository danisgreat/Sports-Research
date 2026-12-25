"""Do the simulated links between contracts match real matches? Two pairs, 2023 - 15 Dec 2026 ("exposed"), link size from earlier years:
(runs after over 6, first-innings total) and (first-innings total, chasing total). Log loss of the four-way outcome (both over, one
over, none) at the middle line, with the model's link and with independence. Research only; writes results/joint_check.csv."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import multivariate_normal, norm, rankdata

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import free_lab as L  # noqa: E402

OUT = L.HERE.parents[3] / "agents/bsb_cri/out"


def cells(pa, pb, rho):
    """P(a over, b over), (over, under), (under, over), (under, under) under a normal copula."""
    a, b = norm.ppf(np.clip(pa, 1e-4, 1 - 1e-4)), norm.ppf(np.clip(pb, 1e-4, 1 - 1e-4))
    if abs(rho) < 1e-9:
        bb = pa * pb
    else:
        bb = multivariate_normal(cov=[[1, rho], [rho, 1]]).cdf(np.column_stack([a, b]))
    q = np.column_stack([bb, pa - bb, pb - bb, 1 - pa - pb + bb])
    return np.clip(q, 1e-5, 1)


def main():
    t = L.load()
    grp = t.comp.astype(str).to_numpy()
    rows = []
    for a, b in (("T20_p", "T20_total"), ("T20_o10", "T20_total"), ("ODI_o10", "ODI_total")):
        A, B = (np.load(OUT / f"frame_{k}.npz") for k in (a, b))
        PA, PB = (np.load(OUT / f"var_{k}.npz")["best"][0] for k in (a, b))       # known order: batting first
        ia = {o: i for i, o in enumerate(A["ow"]) if A["first"][i]}
        pr = np.array([(ia[o], i) for i, o in enumerate(B["ow"]) if B["first"][i] and o in ia])
        i, j = pr.T
        ok = np.isfinite(PA[i, 2]) & np.isfinite(PB[j, 2]) & (A["ow"][i] < len(t)) & (A["op"][i] < len(t))
        i, j = i[ok], j[ok]
        # normal scores of the two results inside their own predicted distributions, from the five lines (interval midpoints)
        ya, yb = (A["y"][i] > A["L"][i, 2]).astype(int), (B["y"][j] > B["L"][j, 2]).astype(int)
        ra = (A["y"][i] / A["L"][i].mean(1))
        rb = (B["y"][j] / B["L"][j].mean(1))
        yr = A["year"][i]
        old = yr < 2023
        rho = float(np.corrcoef(norm.ppf(rankdata(ra[old]) / (old.sum() + 1)), norm.ppf(rankdata(rb[old]) / (old.sum() + 1)))[0, 1])
        new = ~old
        out = 2 * (1 - ya) + (1 - yb)                                           # index of the cell that happened
        g = grp[A["ow"][i]]
        dep, ind = cells(PA[i, 2], PB[j, 2], rho), cells(PA[i, 2], PB[j, 2], 0.0)
        for lab, q in [("all", new)] + [(x, new & (g == x)) for x in ("BBL", "WBBL")]:
            if q.sum() < 50:
                continue
            k = np.arange(q.sum())
            l1, l0 = -np.log(dep[q][k, out[q]]), -np.log(ind[q][k, out[q]])
            d = l1 - l0
            bs = np.random.default_rng(1).choice(d, (2000, len(d))).mean(1)
            rows.append(dict(pair=f"{a} & {b}, same innings", group=lab, matches=int(q.sum()), link=round(rho, 3), both_over_seen=round(float((out[q] == 0).mean()), 3),
                             both_over_model=round(float(dep[q][:, 0].mean()), 3), both_over_if_independent=round(float(ind[q][:, 0].mean()), 3),
                             logloss_model=round(l1.mean(), 4), logloss_independent=round(l0.mean(), 4), diff=round(d.mean(), 4),
                             lo=round(np.quantile(bs, .025), 4), hi=round(np.quantile(bs, .975), 4)))
    r = pd.DataFrame(rows)
    (HERE / "results").mkdir(exist_ok=True)
    r.to_csv(HERE / "results/joint_check.csv", index=False)
    print(r.to_string())


if __name__ == "__main__":
    main()
