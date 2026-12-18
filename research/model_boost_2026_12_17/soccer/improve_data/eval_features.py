"""Out-of-time value of each improve_data feature group on top of the best soccer model's walk-forward probabilities.

    OMP_NUM_THREADS=1 python3 -I eval_features.py

Protocol (same as best/validate_best.py referee check):
- base p = the chosen walk-forward model (../results/choice.json) from folds/model_probs.parquet;
- each feature group enters as a logit offset, logit p' = logit p + sum_j b_j x_j, the b_j fitted once on development
  games dated to 31 Dec 2022 (whatever part of 2013-2022 the feature exists for) and frozen;
- test games 1 Jan 2023 - 15 Dec 2026 on which the group is present; per-game mean log loss over the lines;
  difference with minus without, game bootstrap 2,000 resamples, 95% interval.
Writes results/improve_compare.csv and results/feature_coefs.json (only groups whose test interval lies below 0 are
recommended; all fitted coefficients are recorded).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import optimize, special

HERE = Path(__file__).resolve().parent
SOC = HERE.parent
sys.path.insert(0, str(HERE))
import features as F  # noqa: E402

PRIV0 = Path.home() / "sports_private_data/model_boost_2026_12_17/soccer"
RES = HERE / "results"
RES.mkdir(exist_ok=True)
DEV1, TEST0, TEST1 = pd.Timestamp("2022-12-31"), pd.Timestamp("2023-01-01"), pd.Timestamp("2026-12-15")
LINES = {"ft": (1.5, 2.5, 3.5), "fh": (0.5, 1.5), "corners": (8.5, 9.5, 10.5, 11.5)}
FAM = {"fh": "PERIOD (first-half goals)", "ft": "TOTAL (90-minute goals)", "corners": "CORNERS"}
B = 2000
RNG = np.random.default_rng(20261218)


def boot(d):
    d = np.asarray(d, float)
    d = d[np.isfinite(d)]
    n = len(d)
    if n < 30:
        return np.nan, np.nan, np.nan, n
    ms = np.array([d[RNG.integers(0, n, n)].mean() for _ in range(B)])
    return d.mean(), np.percentile(ms, 2.5), np.percentile(ms, 97.5), n


def fit(Y, Off, X):
    k = X.shape[1]

    def nll(b):
        z = Off + X @ b
        return -np.mean(Y * z - np.logaddexp(0, z))

    def grad(b):
        z = Off + X @ b
        return -((Y - special.expit(z))[:, None] * X).mean(0)
    r = optimize.minimize(nll, np.zeros(k), jac=grad, method="L-BFGS-B", bounds=[(-3, 3)] * k)
    return r.x


def stack(D, cols, m, fam):
    Y, O, X, Gi = [], [], [], []
    y = D.y.to_numpy(float)
    for l in LINES[fam]:
        p = D[f"{m}_p{l}"].to_numpy(float)
        ok = np.isfinite(p) & np.isfinite(y)
        Y.append((y > l)[ok]); O.append(special.logit(np.clip(p[ok], 1e-6, 1 - 1e-6)))
        X.append(cols[ok]); Gi.append(np.arange(len(D))[ok])
    return (np.concatenate(Y).astype(float), np.concatenate(O), np.concatenate(X), np.concatenate(Gi))


def market_checks(rows, MP, GF, ch):
    """TOTAL over/under 2.5 with a price: does a feature group add anything on top of the best model's blend of the
    early price (football-data.co.uk pre-match, Pinnacle first) or on top of the de-margined close?"""
    sys.path.insert(0, str(SOC / "best"))
    import predict_best as PB
    b = PB._blend()
    m = ch["ft"]["model"]
    K = pd.read_parquet(PRIV0 / "market/frame_mk.parquet", columns=["gid", "date", "q_o", "q_c", "y_over", "comp"])
    D = MP[MP.family == "ft"][["gid", "y", f"{m}_mean", f"{m}_p2.5"]].rename(columns={f"{m}_mean": "mean"})
    D = D.merge(K, on="gid").merge(GF, on="gid", how="inner")
    lg = lambda p: special.logit(np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6))  # noqa: E731
    for ref in ("early", "close"):
        q = D.q_o if ref == "early" else D.q_c
        base = b["c"] + b["a"] * lg(q) + b["b"] * lg(D[f"{m}_p2.5"]) if ref == "early" else lg(q)
        for gname, X in F.design(D, "ft").items():
            if gname not in ("lineups", "lineups_att_only", "xg_vs_model_only", "xg_form", "referee"):
                continue
            Xv = X.to_numpy(float)
            ok = np.isfinite(Xv).all(1) & np.isfinite(base) & np.isfinite(D.y_over.to_numpy(float))
            dev = ok & (D.date <= DEV1).to_numpy()
            te = ok & ((D.date >= TEST0) & (D.date <= TEST1)).to_numpy()
            if dev.sum() < 200 or te.sum() < 200:
                rows.append(dict(family="TOTAL 2.5 with price", group=f"{gname} on top of the {ref} price",
                                 n_dev=int(dev.sum()), n_test=int(te.sum()), note="too few games"))
                continue
            y = D.y_over.to_numpy(float)
            bb = fit(y[dev], base[dev], Xv[dev])
            z0, z1 = base[te], base[te] + Xv[te] @ bb
            yt = y[te]
            L0 = -(yt * z0 - np.logaddexp(0, z0)); L1 = -(yt * z1 - np.logaddexp(0, z1))
            mm, lo, hi, n = boot(L1 - L0)
            bm, blo, bhi, _ = boot((special.expit(z1) - yt) ** 2 - (special.expit(z0) - yt) ** 2)
            rows.append(dict(family="TOTAL 2.5 with price", group=f"{gname} on top of the {ref} price", lines="2.5",
                             dev_years=f"{D.date[dev].min().year}-{D.date[dev].max().year}", n_dev=int(dev.sum()),
                             n_test=int(n), logloss_base=float(L0.mean()), logloss_with=float(L1.mean()), diff=mm,
                             diff_lo95=lo, diff_hi95=hi, brier_diff=bm, brier_lo95=blo, brier_hi95=bhi,
                             coefs=json.dumps({c: round(float(v), 4) for c, v in zip(X.columns, bb)}),
                             verdict="better" if hi < 0 else ("worse" if lo > 0 else "no difference")))
            print("market", ref, gname, int(dev.sum()), n, f"{mm:+.5f} ({lo:+.5f} {hi:+.5f})", rows[-1]["coefs"],
                  flush=True)


def main():
    ch = json.loads((SOC / "results/choice.json").read_text())
    GF = F.load_game_features()
    G = pd.read_parquet(PRIV0 / "tables/games.parquet", columns=["date", "comp"])
    G["gid"] = np.arange(len(G))
    MP = pd.read_parquet(PRIV0 / "folds/model_probs.parquet")
    rows, coefs = [], {}
    for fam in ("ft", "fh", "corners"):
        m = ch[fam]["model"]
        D = MP[MP.family == fam][["gid", "y", f"{m}_mean"] + [f"{m}_p{l}" for l in LINES[fam]]]
        D = D.rename(columns={f"{m}_mean": "mean"}).merge(G, on="gid").merge(GF, on="gid", how="inner")
        D = D[np.isfinite(D.y)].reset_index(drop=True)
        coefs[fam] = {}
        for gname, X in F.design(D, fam).items():
            Xv = X.to_numpy(float)
            present = np.isfinite(Xv).all(1)
            dev = present & (D.date <= DEV1).to_numpy()
            te = present & ((D.date >= TEST0) & (D.date <= TEST1)).to_numpy()
            if dev.sum() < 200 or te.sum() < 200:
                rows.append(dict(family=FAM[fam], group=gname, n_dev=int(dev.sum()), n_test=int(te.sum()),
                                 note="too few games with the feature"))
                continue
            Dd, Dt = D[dev].reset_index(drop=True), D[te].reset_index(drop=True)
            yd, od, xd, _ = stack(Dd, Xv[dev], m, fam)
            b = fit(yd, od, xd)
            yt, ot, xt, gt = stack(Dt, Xv[te], m, fam)
            z1 = ot + xt @ b
            L0 = -(yt * ot - np.logaddexp(0, ot))
            L1 = -(yt * z1 - np.logaddexp(0, z1))
            B0 = (special.expit(ot) - yt) ** 2
            B1 = (special.expit(z1) - yt) ** 2
            nl = len(LINES[fam])
            dl = pd.Series(L1 - L0).groupby(gt).sum().to_numpy() / nl
            db = pd.Series(B1 - B0).groupby(gt).sum().to_numpy() / nl
            mm, lo, hi, n = boot(dl)
            bm, blo, bhi, _ = boot(db)
            yrs = f"{Dd.date.min().year}-{Dd.date.max().year}"
            top = Dt.comp.value_counts().head(4)
            rows.append(dict(family=FAM[fam], group=gname, lines=" ".join(map(str, LINES[fam])), dev_years=yrs,
                             n_dev=int(len(Dd)), n_test=int(n), logloss_base=float(L0.mean()),
                             logloss_with=float(L1.mean()), diff=mm, diff_lo95=lo, diff_hi95=hi,
                             brier_diff=bm, brier_lo95=blo, brier_hi95=bhi,
                             coefs=json.dumps({c: round(float(v), 4) for c, v in zip(X.columns, b)}),
                             verdict="better" if hi < 0 else ("worse" if lo > 0 else "no difference"),
                             test_main_comps="; ".join(f"{k.replace('Soccer/', '')} {v}" for k, v in top.items())))
            main_row = rows[-1]
            if hi < 0:                                   # per-year breakdown of a passing group
                yr = Dt.date.dt.year.to_numpy()
                for y_ in sorted(set(yr)):
                    gy = np.array([yr[i] for i in pd.Series(gt).drop_duplicates().to_numpy()])
                    my, ly, hy, ny = boot(dl[gy == y_])
                    rows.append(dict(family=FAM[fam], group=f"{gname} [test year {y_}]", n_test=int(ny), diff=my,
                                     diff_lo95=ly, diff_hi95=hy, note="breakdown, same frozen coefficients"))
            coefs[fam][gname] = {"coefs": {c: float(v) for c, v in zip(X.columns, b)}, "test_diff": [mm, lo, hi],
                                 "recommended": bool(hi < 0)}
            print(fam, gname, main_row["n_dev"], n, f"{mm:+.5f} ({lo:+.5f} {hi:+.5f})", main_row["coefs"], flush=True)
    market_checks(rows, MP, GF, ch)
    pd.DataFrame(rows).to_csv(RES / "improve_compare.csv", index=False)
    (RES / "feature_coefs.json").write_text(json.dumps(coefs, indent=1))


if __name__ == "__main__":
    main()
