"""Out-of-time comparison of predict_improved (improved p_model) against best/predict_best on the same held-out games.

    OMP_NUM_THREADS=1 python validate_improved.py      # needs the private folders; run improve.py export first

Held-out games = the base model's walk-forward test games (folds/model_probs.parquet), which are exactly what
predict_best returns with no information lines (checked in best/results/best_components.csv). The new layer was
chosen on development years 2016-2022 (results/improve_frozen.json, written before this script was first run) and
is scored here on test years 2023 to 15 Dec 2026; development-year figures are shown for reference only.

Writes results/improve_compare.csv (the comparison table), improve_by_year.csv, improve_calibration.csv,
improve_simulation.json. Per-game work stays private (~/sports_private_data/.../improve_model/).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import special

os.environ.setdefault("OMP_NUM_THREADS", "1")
HERE = Path(__file__).resolve().parent
SOC = HERE.parent
for p in (str(HERE), str(SOC), str(SOC / "best"), str(SOC / "improve_data")):
    if p not in sys.path:
        sys.path.insert(0, p)
import improve as IM  # noqa: E402
import predict_best as PB  # noqa: E402

RES = HERE / "results"
B = 2000
RNG = np.random.default_rng(20261218)
DRAWS = 0
LINES = IM.LINES
FAMNAME = {"fh": "PERIOD (first-half goals)", "ft": "TOTAL (90-minute goals)", "corners": "CORNERS"}
TEST0, TEST1 = pd.Timestamp("2023-01-01"), pd.Timestamp("2026-12-15")


def ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def boot(d):
    global DRAWS
    d = np.asarray(d, float)
    d = d[np.isfinite(d)]
    n = len(d)
    if n == 0:
        return np.nan, np.nan, np.nan, 0
    ms = np.empty(B)
    for b in range(B):
        ms[b] = d[RNG.integers(0, n, n)].mean()
    DRAWS += B * n
    return float(d.mean()), float(np.percentile(ms, 2.5)), float(np.percentile(ms, 97.5)), n


def compare(out, family, subset, lines, a_cols, b_cols, D, what, vs, note=""):
    """Per-game mean over lines of log loss and Brier, improved (a) minus best (b), game bootstrap."""
    y = D.y.to_numpy(float)
    La = np.mean([ll(D[a], (y > k).astype(float)) for a, k in zip(a_cols, lines)], axis=0)
    Lb = np.mean([ll(D[b], (y > k).astype(float)) for b, k in zip(b_cols, lines)], axis=0)
    Ba = np.mean([(D[a].to_numpy() - (y > k)) ** 2 for a, k in zip(a_cols, lines)], axis=0)
    Bb = np.mean([(D[b].to_numpy() - (y > k)) ** 2 for b, k in zip(b_cols, lines)], axis=0)
    for metric, A_, B_ in (("log loss", La, Lb), ("Brier", Ba, Bb)):
        m, lo, hi, n = boot(A_ - B_)
        out.append(dict(family=family, subset=subset, lines=" ".join(str(k) for k in lines), what=what,
                        compared_with=vs, metric=metric, n_games=n, improved=float(np.mean(A_)), best=float(np.mean(B_)),
                        diff=m, diff_lo95=lo, diff_hi95=hi,
                        verdict=("better" if hi < 0 else "worse" if lo > 0 else "no difference (interval includes 0)"),
                        note=note))


def feature_shifts(P, groups):
    """Logit shift per row from the data-agent feature groups (frozen development-year coefficients)."""
    import features as FT
    GF = FT.load_game_features()
    out = {}
    for f, D in P.groupby("family"):
        X = D[["gid", "base_mean"]].merge(GF, on="gid", how="left").rename(columns={"base_mean": "mean"})
        des = FT.design(X, f)
        z_nolu = np.zeros(len(D))
        z_lu = np.zeros(len(D))
        has_lu = np.zeros(len(D), bool)
        for grp in groups.get(f, []):
            coefs = FT.COEFS.get(f, {}).get(grp, {}).get("coefs", {})
            for k, b in coefs.items():
                v = des[grp][k].to_numpy(float)
                add = b * np.where(np.isfinite(v), v, 0.0)
                if k.startswith("lu_"):
                    z_lu += add
                    has_lu |= np.isfinite(v)
                else:
                    z_nolu += add
        out[f] = (pd.Series(z_nolu, index=D.index), pd.Series(z_lu, index=D.index), pd.Series(has_lu, index=D.index))
    return out


def shift(p, z):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return special.expit(special.logit(p) + z)


def main():
    frozen = json.loads((RES / "improve_frozen.json").read_text())
    groups = frozen.get("feature_groups", {})
    P = pd.read_parquet(IM.PRIV / "improved_probs.parquet")
    P["date_year"] = P.year
    S = feature_shifts(P, groups) if groups else {}
    for f in ("ft", "fh", "corners"):
        m = P.family == f
        z0, zl, hl = S.get(f, (pd.Series(0.0, index=P.index[m]),) * 2 + (pd.Series(False, index=P.index[m]),))
        for k in LINES[f]:
            P.loc[m, f"impx_p{k}"] = shift(P.loc[m, f"imp_p{k}"], z0)            # no information lines (xG form)
            P.loc[m, f"implu_p{k}"] = shift(P.loc[m, f"imp_p{k}"], z0 + zl)      # with a Lineups line
        P.loc[m, "has_lu"] = hl.to_numpy()
        P.loc[m, "has_xg"] = (z0 != 0).to_numpy()
    out, byyear = [], []
    for f in ("ft", "fh", "corners"):
        D = P[P.family == f]
        for per, mask in (("test 2023-2026", D.year >= 2023), ("development 2016-2022 (selection years)", D.year <= 2022)):
            Dm = D[mask]
            ln = list(LINES[f])
            compare(out, FAMNAME[f], per, ln, [f"impx_p{k}" for k in ln], [f"base_p{k}" for k in ln], Dm,
                    "predict_improved, no information lines (layer + xG form where available)",
                    "predict_best, no information lines")
            compare(out, FAMNAME[f], per, ln, [f"imp_p{k}" for k in ln], [f"base_p{k}" for k in ln], Dm,
                    "layer only (no data-agent inputs)", "predict_best, no information lines")
            for k in ln:
                compare(out, FAMNAME[f], per, [k], [f"impx_p{k}"], [f"base_p{k}"], Dm,
                        f"predict_improved at line {k}, no information lines", "predict_best, no information lines")
            Dl = Dm[Dm.has_lu.astype(bool)]
            if len(Dl):
                compare(out, FAMNAME[f], per + ", games with a starting XI", ln, [f"implu_p{k}" for k in ln],
                        [f"base_p{k}" for k in ln], Dl, "predict_improved with a Lineups line",
                        "predict_best (ignores Lineups)")
                compare(out, FAMNAME[f], per + ", games with a starting XI", ln, [f"implu_p{k}" for k in ln],
                        [f"impx_p{k}" for k in ln], Dl, "predict_improved with a Lineups line",
                        "predict_improved without the Lineups line")
            Dx = Dm[Dm.has_xg.astype(bool)]
            if len(Dx):
                compare(out, FAMNAME[f], per + ", games with xG form", ln, [f"impx_p{k}" for k in ln],
                        [f"imp_p{k}" for k in ln], Dx, "layer + xG form", "layer only")
        for Y, Dy in D.groupby("year"):
            y = Dy.y.to_numpy(float)
            a = np.mean([ll(Dy[f"impx_p{k}"], (y > k).astype(float)) for k in LINES[f]], axis=0)
            b = np.mean([ll(Dy[f"base_p{k}"], (y > k).astype(float)) for k in LINES[f]], axis=0)
            m, lo, hi, n = boot(a - b)
            byyear.append(dict(family=FAMNAME[f], year=Y, n_games=n, logloss_improved=a.mean(), logloss_best=b.mean(),
                               diff=m, diff_lo95=lo, diff_hi95=hi))
    # ---------------------------------------------------------------- TOTAL 2.5 with a price (market blend), test
    Fm = pd.read_parquet(IM.PRIV0 / "market/frame_mk.parquet", columns=["gid", "date", "y_over", "p_ou", "q_o", "q_c"])
    T = Fm[(Fm.date >= TEST0) & (Fm.date <= TEST1) & Fm.p_ou.notna()].merge(
        P[P.family == "ft"][["gid", "impx_p2.5", "base_p2.5"]], on="gid", how="inner")
    agree = float(np.mean(np.abs(T.p_ou - T["base_p2.5"]) < 1e-9))
    bl = PB._blend()

    def blend(q, p):
        return special.expit(bl["c"] + bl["a"] * special.logit(np.clip(q, 1e-6, 1 - 1e-6)) +
                             bl["b"] * special.logit(np.clip(p, 1e-6, 1 - 1e-6)))
    ok = np.isfinite(T.q_o)
    Tq = T[ok].assign(y=lambda d: d.y_over.astype(float) + 2.0)   # y > 2.5 <=> over
    Tq["a"], Tq["b"] = blend(Tq.q_o, Tq["impx_p2.5"]), blend(Tq.q_o, Tq["p_ou"])
    compare(out, FAMNAME["ft"], "test 2023-2026, 22 football-data divisions, Price given", [2.5], ["a"], ["b"], Tq,
            "predict_improved with Price (blend on the improved p_model)", "predict_best with Price",
            note=f"base p in the market frame equals the fold p on {agree:.1%} of joined games")
    out.append(dict(family=FAMNAME["ft"], subset="test 2023-2026, Price + Close", lines="2.5",
                    what="predict_improved with Close", compared_with="predict_best with Close", metric="log loss",
                    n_games=int(np.isfinite(T.q_c).sum()), diff=0.0, diff_lo95=0.0, diff_hi95=0.0,
                    verdict="identical (p = de-margined close in both)"))
    C = pd.DataFrame(out)
    C.to_csv(RES / "improve_compare.csv", index=False)
    pd.DataFrame(byyear).to_csv(RES / "improve_by_year.csv", index=False)
    # ---------------------------------------------------------------- calibration deciles, test years
    cal = []
    for f in ("ft", "fh", "corners"):
        D = P[(P.family == f) & (P.year >= 2023)]
        for k in LINES[f]:
            for col, name in ((f"impx_p{k}", "improved"), (f"base_p{k}", "best")):
                p = D[col].to_numpy(float)
                y = (D.y.to_numpy() > k).astype(float)
                q = pd.qcut(p, 10, labels=False, duplicates="drop")
                for d in np.unique(q):
                    s = q == d
                    cal.append(dict(family=FAMNAME[f], line=k, model=name, decile=int(d), n=int(s.sum()),
                                    p_mean=float(p[s].mean()), observed=float(y[s].mean())))
    CA = pd.DataFrame(cal)
    CA.to_csv(RES / "improve_calibration.csv", index=False)
    gap = CA.assign(g=(CA.p_mean - CA.observed).abs()).groupby(["family", "model"]).g.max()
    (RES / "improve_simulation.json").write_text(json.dumps({"draws": int(DRAWS), "what": "game-bootstrap resamples "
                                                             "(2,000 per comparison) x games"}, indent=1))
    pd.set_option("display.width", 250)
    print(C[C.metric == "log loss"][["family", "subset", "what", "n_games", "diff", "diff_lo95", "diff_hi95",
                                     "verdict"]].to_string())
    print(gap.to_string())
    print("draws", DRAWS)


if __name__ == "__main__":
    main()
