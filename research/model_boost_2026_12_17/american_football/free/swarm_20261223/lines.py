"""Probabilities at the judged lines, scores and whole-game bootstrap for the 23 Dec 2026 round.
    python lines.py   -> data/american_football/work/base_p.npz and the diagnostic tables in results/"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import walk as W  # noqa: E402

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
OFF = np.array([-7, -3, 0, 3, 7]) + 0.5
FAM = np.array(["HANDICAP"] * 5 + ["TOTAL"] * 5 + ["WINNER"])


def at_lines(pm, pt, cm, ct):
    """(n, 11): P(margin > line) x5, P(total > line) x5, P(home wins | decided). cm, ct: line centres (base means, the same for every variant)."""
    cu_m, cu_t = np.cumsum(pm.astype(float), 1), np.cumsum(pt.astype(float), 1)
    km, kt = np.floor(cm)[:, None] + OFF, np.floor(ct)[:, None] + OFF
    im, it = (np.floor(km) - W.MR[0]).astype(int), np.clip(np.floor(kt) - W.TR[0], 0, len(W.TR) - 1).astype(int)
    z = -W.MR[0]
    up, dn = 1 - cu_m[:, z], cu_m[:, z - 1]
    p = np.column_stack([1 - np.take_along_axis(cu_m, im, 1), 1 - np.take_along_axis(cu_t, it, 1), up / (up + dn)])
    return np.clip(p, 1e-6, 1 - 1e-6), km, kt


def outcomes(B, km, kt):
    m, t = (B.hs - B.as_).to_numpy(float), (B.hs + B.as_).to_numpy(float)
    y = np.column_stack([m[:, None] > km, t[:, None] > kt, m > 0]).astype(float)
    y[m == 0, 10] = np.nan                                     # ties do not decide a winner bet
    return y


def ll(p, y):
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def boot(diff, n=4000, level=95, seed=0):
    """Mean of a (games, contracts) array over all judged contracts, games resampled whole."""
    s, c = np.nansum(diff, 1), np.isfinite(diff).sum(1)
    r = np.random.default_rng(seed)
    v = np.empty(n)
    for a in range(0, n, 200):
        i = r.integers(0, len(s), (min(200, n - a), len(s)))
        v[a:a + 200] = s[i].sum(1) / c[i].sum(1)
    q = (100 - level) / 2
    return s.sum() / c.sum(), *np.percentile(v, [q, 100 - q])


def slope(p, y):
    """Logistic slope and intercept of the outcome on logit p. Slope above 1: underconfident."""
    k = np.isfinite(y)
    x, o = np.log(p[k] / (1 - p[k])), y[k]
    b = np.array([0.0, 1.0])
    A = np.column_stack([np.ones(len(x)), x])
    for _ in range(25):
        q = 1 / (1 + np.exp(-A @ b))
        H = A.T @ (A * (q * (1 - q))[:, None]) + 1e-9 * np.eye(2)
        st = np.linalg.solve(H, A.T @ (o - q))
        b += st
        if abs(st).max() < 1e-9:
            break
    return b[1], b[0]


def slope_ci(p, y, n=300, seed=0):
    r = np.random.default_rng(seed)
    v = [slope(p[i], y[i])[0] for i in (r.integers(0, len(p), len(p)) for _ in range(n))]
    return np.percentile(v, [2.5, 97.5])


def base(info):
    f = f"{W.WORK}/p_{info}.npz"
    B = pd.read_pickle(W.WORK + "/base.pkl")
    mm, mt = B[f"{info}_mu_m"].to_numpy(), B[f"{info}_mu_t"].to_numpy()
    if not os.path.exists(f):
        pm, pt = W.pmfs(B, mm, mt)
        p, km, kt = at_lines(pm, pt, mm, mt)
        np.savez_compressed(f, p=p, km=km, kt=kt, y=outcomes(B, km, kt))
    z = np.load(f)
    return B, z["p"], z["y"], mm, mt


SEG = {"all": lambda B: np.ones(len(B), bool)}


def period(B):
    return np.where(B.year < 2017, "2016 (warm-up)", np.where(B.year <= 2022, "2017-2022", "2023-15 Dec 2026"))


def table(B, p, y, segs, info):
    rows, per = [], period(B)
    for name, k in segs:
        for q in ("2017-2022", "2023-15 Dec 2026"):
            j = np.where(k & (per == q))[0]
            if len(j) < 20:
                continue
            m, t = (B.hs - B.as_).to_numpy(float)[j], (B.hs + B.as_).to_numpy(float)[j]
            for f in ("HANDICAP", "TOTAL", "WINNER"):
                c = FAM == f
                a, b = p[np.ix_(j, c)], y[np.ix_(j, c)]
                s = slope(a, b)
                lo, hi = slope_ci(a, b)
                e = (m - B[f"{info}_mu_m"].to_numpy()[j]) if f != "TOTAL" else (t - B[f"{info}_mu_t"].to_numpy()[j])
                rows.append(dict(info=info, segment=name, period=q, family=f, games=len(j), logloss=round(np.nanmean(ll(a, b)), 4), slope=round(s[0], 2), slope_low=round(lo, 2),
                                 slope_high=round(hi, 2), bias_points=round(e.mean(), 2), bias_se=round(e.std() / np.sqrt(len(j)), 2), mae=round(np.abs(e).mean(), 2)))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    os.makedirs(RES, exist_ok=True)
    out = []
    for info in ("n", "f"):
        B, p, y, mm, mt = base(info)
        N, FB, FC = (B.comp == c for c in ("NFL", "NCAA FBS", "NCAA FCS"))
        mon = pd.to_datetime(B.date).dt.month
        cross = (B.div_home != B.div_away)
        fbs2 = (B.div_home == "fbs") & (B.div_away == "fbs")
        wk = np.minimum(B.nh, B.na)
        last2 = N & (B.game_type == "REG") & (B.week >= np.where(B.season >= 2021, 17, 16))
        segs = [("NFL all", N), ("NFL weeks 1-3", N & (B.week <= 3) & (B.game_type == "REG")), ("NFL weeks 4-15", N & B.week.between(4, 15)),
                ("NFL last two regular weeks", last2), ("NFL play-offs", N & (B.game_type != "REG")), ("NFL neutral site", N & B.neutral)]
        if info == "n":
            segs += [("FBS all", FB), ("FBS first 3 games", FB & (wk < 3) & (B.post == 0)), ("FBS later regular season", FB & (wk >= 3) & (B.post == 0)),
                     ("FBS bowls and play-off", FB & (B.post == 1)), ("FBS neutral, not bowl", FB & B.neutral & (B.post == 0)), ("FBS v FBS", FB & fbs2), ("FBS v FCS", FB & ~fbs2),
                     ("FCS all", FC), ("FCS v FCS", FC & ~cross), ("FCS v lower division", FC & cross), ("FCS play-offs", FC & (B.stage == "POST"))]
        out.append(table(B, p, y, [(a, np.asarray(b)) for a, b in segs], info))
    T = pd.concat(out)
    T.to_csv(RES + "/diagnostics.csv", index=False)
    print(T.to_string())
