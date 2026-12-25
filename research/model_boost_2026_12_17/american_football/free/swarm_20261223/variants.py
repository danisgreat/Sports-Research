"""Variants V1 (slope), V2 (NFL injuries), V3 (context) and V4 (division gap) of plan_20261223.md against the served base, walk-forward.
    python variants.py v1 v2 v3 v4  (v2 needs work/injury_counts.csv, written by injury_counts.py)
Writes results/variants.csv (one line per variant, competition, information level, period and family) and results/variant_years.csv."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lines as Z  # noqa: E402
import walk as W  # noqa: E402

COMPS = ("NFL", "NCAA FBS", "NCAA FCS")
LAMS = (10.0, 30.0, 100.0, 300.0, 1000.0, 3000.0, 1e4, 1e9)     # 1e9 = no correction
LEVEL = {"V4": 98.75}                                           # others: three variants, 98.33%


def slope_only(p, y):
    """Best single logit multiplier (no intercept)."""
    k = np.isfinite(y)
    x, o, b = np.log(p[k] / (1 - p[k])), y[k], 1.0
    for _ in range(30):
        q = 1 / (1 + np.exp(-b * x))
        b += ((o - q) * x).sum() / ((q * (1 - q) * x * x).sum() + 1e-9)
    return b


def v1(B, p, y):
    out, log = p.copy(), []
    for c in COMPS:
        for yr in range(2017, 2027):
            a, b = np.where((B.comp == c) & (B.year < yr))[0], np.where((B.comp == c) & (B.year == yr))[0]
            for f in ("HANDICAP", "TOTAL", "WINNER"):
                j = Z.FAM == f
                s = slope_only(p[np.ix_(a, j)], y[np.ix_(a, j)])
                q = p[np.ix_(b, j)]
                out[np.ix_(b, j)] = 1 / (1 + np.exp(-s * np.log(q / (1 - q))))
                log.append(dict(variant="V1", comp=c, year=yr, what=f, value=round(s, 4)))
    return out, log


def ridge(X, e, lam):
    s = X.std(0)
    s[s == 0] = 1.0
    A = X / s
    return np.linalg.solve(A.T @ A + lam * np.eye(X.shape[1]), A.T @ e) / s      # no intercept: features are zero in an ordinary game


def shifts(B, info, feats, tag):
    """Walk-forward shift of the two means; the penalty is the one that did best on the two years before the forecast year."""
    m, t = (B.hs - B.as_ - B[f"{info}_mu_m"]).to_numpy(float), (B.hs + B.as_ - B[f"{info}_mu_t"]).to_numpy(float)
    dm, dt, log = np.zeros(len(B)), np.zeros(len(B)), []
    for c, (Xm, Xt, names_m, names_t) in feats.items():
        r = (B.comp == c).to_numpy()
        for yr in range(2017, 2027):
            for X, e, d, w, names in ((Xm, m, dm, "margin", names_m), (Xt, t, dt, "total", names_t)):
                tr, te = r & (B.year < yr).to_numpy(), r & (B.year == yr).to_numpy()
                lam = 1e9
                if yr >= 2019:
                    sse = np.zeros(len(LAMS))
                    for v in (yr - 2, yr - 1):
                        a, b = r & (B.year < v).to_numpy(), r & (B.year == v).to_numpy()
                        if a.sum() > 100:
                            sse += [((e[b] - X[b] @ ridge(X[a], e[a], z)) ** 2).sum() for z in LAMS]
                    lam = LAMS[int(np.argmin(sse))]
                elif tr.sum() > 100:
                    lam = 1000.0                                               # too little history to choose: a strong fixed penalty
                k = ridge(X[tr], e[tr], lam)
                d[te] = X[te] @ k
                log.append(dict(variant=tag, comp=c, year=yr, what=f"{w} lambda {lam:g}", value=" ".join(f"{n}={v:+.2f}" for n, v in zip(names, k))))
    return dm, dt, log


def context(B, info):
    f = {}
    mm = B[f"{info}_mu_m"].to_numpy(float)
    neu, post = B.neutral.astype(float).to_numpy(), ((B.post == 1) | (B.stage == "POST") | (~B.game_type.isin(["REG"]) & B.game_type.notna())).astype(float).to_numpy()
    last2 = ((B.game_type == "REG") & (B.week >= np.where(B.season >= 2021, 17, 16))).astype(float).to_numpy()
    early = (np.minimum(B.nh, B.na) < 3).astype(float).to_numpy()
    low = {"fbs": 0, "fcs": 1}
    gap = (B.div_away.map(lambda x: low.get(x, 2)) - B.div_home.map(lambda x: low.get(x, 2))).to_numpy(float)
    for c in COMPS:
        if c == "NFL":
            Xm = np.column_stack([post, neu, last2 * mm / 10, early * mm / 10])
            Xt = np.column_stack([post, neu, last2, early])
            nm, nt = ["post", "neutral", "last2 x margin/10", "early x margin/10"], ["post", "neutral", "last2", "early"]
        else:
            Xm = np.column_stack([post * mm / 10, neu, np.sign(gap) * (gap != 0), early * mm / 10])
            Xt = np.column_stack([post, neu, (gap != 0).astype(float), early])
            nm, nt = ["post x margin/10", "neutral", "division gap", "early x margin/10"], ["post", "neutral", "division gap", "early"]
        f[c] = (Xm, Xt, nm, nt)
    return f


def injuries(B):
    """Out/Doubtful counts by position group from the league's weekly report; away minus home for the margin, sums for the total. Zero when no report is on file (that year is left out below)."""
    t = pd.read_csv(W.WORK + "/injury_counts.csv").set_index("game_id")
    N = B.comp.eq("NFL").to_numpy()
    g = [c[2:] for c in t.columns if c.startswith("h_")]
    H = t.reindex(B.source_ref.astype(str))[["h_" + x for x in g]].to_numpy(float)
    A = t.reindex(B.source_ref.astype(str))[["a_" + x for x in g]].to_numpy(float)
    miss = np.isnan(H[:, 0]) & N
    if miss.any():
        print("NFL games without a report:", int(miss.sum()), B[miss].groupby("season").size().to_dict())
    H, A = np.nan_to_num(H), np.nan_to_num(A)
    return {"NFL": (A - H, np.column_stack([H + A - np.nanmean((H + A)[N], 0)]) if len(H) else H, g, g)}


def score(name, info, B, p0, p1, y, years, rows):
    per = Z.period(B)
    d = Z.ll(p1, y) - Z.ll(p0, y)
    for c in COMPS:
        k = (B.comp == c).to_numpy()
        if info == "f" and c != "NFL" or name == "V2" and c != "NFL" or name == "V4" and c == "NFL":
            continue
        for q in ("2017-2022", "2023-15 Dec 2026"):
            j = np.where(k & (per == q))[0]
            for f in ("ALL", "HANDICAP", "TOTAL", "WINNER"):
                s = np.ones(11, bool) if f == "ALL" else Z.FAM == f
                a = np.ix_(j, s)
                lv = LEVEL.get(name, 100 - 5 / 3) if f == "ALL" else 95
                e, lo, hi = Z.boot(d[a], level=lv)
                rows.append(dict(variant=name, info=info, comp=c, period=q, family=f, games=len(j), base=round(np.nanmean(Z.ll(p0[a], y[a])), 5), new=round(np.nanmean(Z.ll(p1[a], y[a])), 5),
                                 diff=round(e, 5), lo=round(lo, 5), hi=round(hi, 5), level=round(lv, 1), slope_base=round(Z.slope(p0[a], y[a])[0], 3), slope_new=round(Z.slope(p1[a], y[a])[0], 3)))
        for yr in range(2017, 2027):
            j = k & (B.year == yr).to_numpy()
            years.append(dict(variant=name, info=info, comp=c, year=yr, games=int(j.sum()), diff=round(np.nanmean(d[j]), 5)))


def main(which):
    rows, years, logs = [], [], []
    for info in ("n", "f") if which != ["v4"] else ("n",):
        B, p, y, mm, mt = Z.base(info)
        if info == "f":                                                        # NFL only: college has no starter or weather block here
            k = B.comp.eq("NFL").to_numpy()
            B, p, y, mm, mt = B[k].reset_index(drop=True), p[k], y[k], mm[k], mt[k]
        for v in which:
            if v == "v1":
                q, log = v1(B, p, y)
            else:
                if v == "v2":
                    feats = injuries(B)
                else:
                    feats = context(B, info)
                    if v == "v4":                                               # the division gap alone (amendment 1)
                        feats = {c: (x[0][:, 2:3], x[1][:, 2:3], x[2][2:3], x[3][2:3]) for c, x in feats.items() if c != "NFL"}
                    feats = {c: x for c, x in feats.items() if (B.comp == c).any()}
                dm, dt, log = shifts(B, info, feats, v.upper())
                q, c = p.copy(), np.where((dm != 0) | (dt != 0))[0]
                S = B.iloc[c]
                pm, pt = W.pmfs(S, (mm + dm)[c], (mt + dt)[c])
                q[c] = Z.at_lines(pm, pt, mm[c], mt[c])[0]
            score(v.upper(), info, B, p, q, y, years, rows)
            logs += [dict(info=info, **x) for x in log]
            print(v, info, "done", flush=True)
    for name, r in (("variants", rows), ("variant_years", years), ("variant_fits", logs)):
        f, t = f"{Z.RES}/{name}.csv", pd.DataFrame(r)
        if os.path.exists(f):
            old = pd.read_csv(f)
            t = pd.concat([old[~old.variant.isin([v.upper() for v in which])], t])
        t.to_csv(f, index=False)
    print(pd.DataFrame(rows).to_string())


if __name__ == "__main__":
    main(sys.argv[1:])
