"""Walk-forward selection and test of stage-2 corrections to the best cricket model (research only, 18 Dec 2026).

    OMP_NUM_THREADS=1 python research/model_boost_2026_12_17/cricket/improve_model/experiments.py

Protocol (fixed before running):
  * The base model's walk-forward means (private oos.npz, the kind chosen on 2012-2017) are the input. Stage 2 for
    year Y is fitted on innings of 2012..Y-1 only (their out-of-time means), its distribution on Y-6..Y-1.
  * Development years 2014-2017: every candidate is scored there; per target the candidate with the lowest
    development log loss is chosen, and it must beat the base on development too, or the base is kept.
  * Test years 2018-2026 are scored once for the chosen candidate (all candidates are written for transparency,
    but nothing is re-chosen after looking at them). Lines: the base model's own grid (5 per innings at the
    competition's lagged typical score, +-0.5 and +-1 sd), first innings, named side batting first, venue known,
    last team sheet: exactly the "base" rows of ../best/results/best_ablation.csv, which predict_best serves.
  * Match-bootstrap 95% intervals of the log-loss / Brier difference against predict_best's stored probabilities.
Writes private improve_model/exp_*.npz and results/improve_candidates.csv.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge

HERE = Path(__file__).resolve().parent
SPORT = HERE.parent
sys.path.insert(0, str(SPORT))
sys.path.insert(0, str(HERE))
import stage2 as S2  # noqa: E402
import validate as V  # noqa: E402

PRIV = Path(os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/cricket"))
OUT = PRIV / "improve_model"
RES = HERE / "results"
DATA_DIR = SPORT / "improve_data"
MAIN = ["T20_total", "T20_p", "ODI_total", "ODI_o10", "ODI_o5"]
DEV = (2014, 2017)
TEST = (2018, 2026)
N_BOOT = 2000
SEED = 20261218 + 31
DATA_COLS_TOT = ["vh_tot_rel_recent", "vh_sd_rel", "vh_wk_rel", "vh_n_last10d", "vh_home_bat", "vh_home_bowl",
                 "xl_bat_depth", "xl_bat_top_sr", "xl_bowl_top5_econ", "xl_bowl_n_bowlers"]
DATA_COLS_P = ["vh_p_rel", "vh_sd_rel", "vh_n_last10d", "vh_home_bat", "vh_home_bowl", "xl_bat_top_sr",
               "xl_bowl_pp_econ"]
SCALE_BASE = ["female", "intl", "hun", "comp_n", "ven_n", "bat_n", "bowl_n", "season_gap", "season_n"]


def load():
    t = V.prepare(pd.read_parquet(PRIV / "features.parquet"))
    t = t[t.date <= pd.Timestamp("2026-12-16")].reset_index(drop=True)
    t["day"] = t.date.map(lambda d: d.toordinal())
    oos = np.load(PRIV / "oos.npz", allow_pickle=True)["oos"].item()
    chosen = json.loads((SPORT / "params" / "model_params.json").read_text())["chosen"]
    probs = np.load(PRIV / "oos_probs.npz")
    f = None
    if (DATA_DIR / "features.py").exists():
        sys.path.insert(0, str(DATA_DIR))
        import features as F  # noqa: E402  (the DATA agent's module)
        if F.available():
            f = F.load()
            f = t[["match_id", "inns"]].merge(f, on=["match_id", "inns"], how="left", suffixes=("", "_d"))
            assert len(f) == len(t)
    return t, oos, chosen, probs, f


def resid_features(t, key, y, mu, have):
    """Strictly lagged residual-state features for every row of t (state before the row's day)."""
    fmt, gender, comp = t.fmt.to_numpy(), t.gender.to_numpy(), t.comp.to_numpy()
    intl = t.team_type.eq("international").to_numpy()
    ven = [S2.venue_key(v) for v in t.venue.fillna("")]
    bat = [S2.team_id(a, f, g) for a, f, g in zip(t.bat, fmt, gender)]
    bowl = [S2.team_id(a, f, g) for a, f, g in zip(t.bowl, fmt, gender)]
    fam = [S2.fam_id(f, g, i) for f, g, i in zip(fmt, gender, intl)]
    day = t.day.to_numpy()
    order = np.lexsort((t.inns.to_numpy(), day))
    Z = np.full((len(t), len(S2.RESID_COLS)), np.nan)
    st = S2.blank()
    r = np.where(have, y / mu - 1, np.nan)
    i = 0
    while i < len(order):
        j = i
        while j < len(order) and day[order[j]] == day[order[i]]:
            j += 1
        for q in order[i:j]:
            Z[q] = S2.row_features(st, comp[q], fam[q], ven[q], bat[q], bowl[q], day[q])
        for q in order[i:j]:
            S2.update(st, comp[q], fam[q], ven[q], bat[q], bowl[q], day[q], r[q] if have[q] else None)
        i = j
    return Z, st


def boot_diff(a, b, groups, rng, n=N_BOOT):
    d = np.asarray(a - b, float)
    g, inv = np.unique(groups, return_inverse=True)
    s = np.bincount(inv, d)
    c = np.bincount(inv)
    idx = rng.integers(0, len(g), size=(n, len(g)))
    est = s[idx].sum(1) / c[idx].sum(1)
    return float(d.mean()), float(np.quantile(est, 0.025)), float(np.quantile(est, 0.975))


def ll_br(P, hit):
    p = np.clip(P, 1e-4, 1 - 1e-4)
    return (-(hit * np.log(p) + (1 - hit) * np.log(1 - p))).mean(1), ((p - hit) ** 2).mean(1)


def spec_of(Z):
    med = np.nanmedian(Z, 0)
    med = np.where(np.isfinite(med), med, 0.0)
    Zf = np.where(np.isfinite(Z), Z, med)
    return {"med": med.tolist(), "mu": Zf.mean(0).tolist(), "sd": (Zf.std(0) + 1e-9).tolist()}


def fit_year(y, mu, Zm, Zs, tr, pool, mean_alpha, use_scale, gbm=None, Xg=None):
    """Stage-2 model fitted on rows tr (mean / scale) and pool (distribution shape)."""
    m = {}
    mu_tr = mu.copy()
    if Zm is not None:
        sp = spec_of(Zm[tr])
        rr = np.clip(y[tr] / mu[tr] - 1, -0.8, 1.0)
        rg = Ridge(alpha=mean_alpha).fit(S2.design(Zm[tr], sp), rr)
        m["mean"] = dict(sp, coef=rg.coef_.tolist(), b=float(rg.intercept_), clip=0.25)
    m2 = dict(m, dist={"sd_a": 0.0, "sd_b": 0.0, "sd_min": 3.0, "bw": 0.12, "zq": [0.0]})
    sel = tr | pool
    mu2 = np.full(len(y), np.nan)
    if Zm is not None:
        mu2[sel], _ = S2.apply(m2, mu[sel], Zm[sel], None)
    else:
        mu2[sel] = mu[sel]
    if gbm is not None:
        g = HistGradientBoostingRegressor(random_state=0, **gbm).fit(Xg[tr], np.clip(y[tr] / mu2[tr] - 1, -0.8, 1.0))
        m["_gbm"] = g
        mu2[sel] = mu2[sel] * (1 + np.clip(g.predict(Xg[sel]), -0.25, 0.25))
    d = S2.make_dist(y[pool] - mu2[pool], mu2[pool])
    m["dist"] = d
    if use_scale:
        z_tr = np.abs((y[tr] - mu2[tr]) / S2.sd_of(d, mu2[tr])) * np.sqrt(np.pi / 2)
        sp = spec_of(Zs[tr])
        rg = Ridge(alpha=100.0).fit(S2.design(Zs[tr], sp), z_tr)
        m["scale"] = dict(sp, coef=rg.coef_.tolist(), b=float(rg.intercept_), lo=0.7, hi=1.4)
        s_pool = np.clip(S2.design(Zs[pool], sp) @ rg.coef_ + rg.intercept_, 0.7, 1.4)
        z = (y[pool] - mu2[pool]) / (S2.sd_of(d, mu2[pool]) * s_pool)
        d["zq"] = np.round(np.quantile(z, np.linspace(0.0005, 0.9995, 1000)), 5).tolist()
    return m


def predict_rows(m, mu, Zm, Zs, rows, L, Xg=None):
    mu2, _ = S2.apply({k: v for k, v in m.items() if k != "scale"} | {"dist": m["dist"]}, mu[rows],
                      Zm[rows] if Zm is not None and m.get("mean") else None, None)
    if m.get("_gbm") is not None:
        mu2 = mu2 * (1 + np.clip(m["_gbm"].predict(Xg[rows]), -0.25, 0.25))
    sd2 = S2.sd_of(m["dist"], mu2)
    if m.get("scale"):
        ms = m["scale"]
        sd2 = sd2 * np.clip(S2.design(Zs[rows], ms) @ np.asarray(ms["coef"]) + ms["b"], ms["lo"], ms["hi"])
    return mu2, S2.p_over({"dist": m["dist"]}, mu2, sd2, L[rows])


def choose():
    """The frozen rule: per target, the candidate with the lowest development (2014-2017) log loss, kept only if it
    beats the base there; nothing is chosen from the test years. Writes params/choice.json."""
    df = pd.read_csv(OUT / "exp_candidates.csv")
    dev = df[df.period.eq("dev")]
    out = {"rule": "per target, lowest 2014-2017 log loss among the candidates; base kept unless the candidate beats "
                   "it on 2014-2017 (experiments.py)", "candidates_tried_per_target": int(dev.candidate.nunique() - 1),
           "chosen": {}}
    for key, g in dev.groupby("target", sort=False):
        b = g.sort_values("logloss").iloc[0]
        out["chosen"][key] = b.candidate if (b.candidate != "base_rebuilt" and b.d_logloss < 0) else "base"
    (HERE / "params").mkdir(exist_ok=True)
    (HERE / "params" / "choice.json").write_text(json.dumps(out, indent=1))
    return out


def main():
    if "--choose" in sys.argv:
        print(json.dumps(choose(), indent=1))
        return
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    RES.mkdir(exist_ok=True)
    rng = np.random.default_rng(SEED)
    t, oos, chosen, probs, f = load()
    print("data agent features:", f is not None, flush=True)
    year = t.year.to_numpy()
    i1 = t.inns.eq(1).to_numpy()
    rows_out = []
    store = {}
    for key in MAIN:
        y, ok, cols, naive, level, _ = V.target_arrays(t, key)
        fam = "total" if key.endswith("total") else "p"
        mu = oos[key][chosen[key]]
        have = ok & np.isfinite(mu)
        Zr, _ = resid_features(t, key, y, mu, have)
        print(key, "resid features", round(time.time() - t0), flush=True)
        # lines: the base model's grid; stored for 2016+, rebuilt identically for the development years
        L = V.lines_for(t, y, ok, key, have & i1 & (year >= DEV[0]))
        Ls = probs[key + "_L"]
        chk = np.isfinite(Ls).all(1)
        assert np.allclose(L[chk], Ls[chk]), key
        inns2 = t.inns2.to_numpy(float)[:, None]
        lvl = t[level].to_numpy(float)
        Zbase = np.column_stack([Zr] + ([inns2] if fam == "p" else []))
        dcols = DATA_COLS_TOT if fam == "total" else DATA_COLS_P
        Zdata = f[dcols].to_numpy(float) if f is not None else None
        Zs = np.column_stack([t[SCALE_BASE[:7]].to_numpy(float), Zr[:, 6:8], (mu / lvl)[:, None]] +
                             ([inns2] if fam == "p" else []) +
                             ([f[["vh_sd_rel"]].to_numpy(float)] if f is not None else []))
        Xg = np.column_stack([t[cols].to_numpy(float), Zr] + ([Zdata] if Zdata is not None else []) + [(mu / lvl)[:, None]])
        cands = {
            "base_rebuilt": dict(Zm=None, scale=False),
            "mean_resid_a30": dict(Zm=Zbase, alpha=30.0, scale=False),
            "mean_resid_a300": dict(Zm=Zbase, alpha=300.0, scale=False),
            "scale_only": dict(Zm=None, scale=True),
            "mean_resid_a300+scale": dict(Zm=Zbase, alpha=300.0, scale=True),
        }
        if Zdata is not None:
            cands["mean_resid_data_a300"] = dict(Zm=np.column_stack([Zbase, Zdata]), alpha=300.0, scale=False)
            cands["mean_resid_data_a300+scale"] = dict(Zm=np.column_stack([Zbase, Zdata]), alpha=300.0, scale=True)
        cands["gbm_stack+scale"] = dict(Zm=None, scale=True, gbm=dict(max_iter=120, learning_rate=0.04,
                                                                      max_leaf_nodes=8, min_samples_leaf=200,
                                                                      l2_regularization=5.0))
        evalrows = have & i1 & np.isfinite(L).all(1) & (year >= DEV[0])
        hit = (y[:, None] > L).astype(float)
        preds = {c: np.full(L.shape, np.nan) for c in cands}
        mus = {c: np.full(len(t), np.nan) for c in cands}
        fit_mask = have & (True if fam == "p" else i1)
        for Y in range(DEV[0], 2027):
            tr = fit_mask & (year >= 2012) & (year < Y)
            pool = fit_mask & (year >= max(2012, Y - 6)) & (year < Y)
            rows = evalrows & (year == Y)
            if not rows.any():
                continue
            for c, spec in cands.items():
                m = fit_year(y, mu, spec["Zm"], Zs, tr, pool, spec.get("alpha", 100.0), spec["scale"],
                             gbm=spec.get("gbm"), Xg=Xg if spec.get("gbm") else None)
                mus[c][rows], preds[c][rows] = predict_rows(m, mu, spec["Zm"], Zs, rows, L,
                                                           Xg=Xg if spec.get("gbm") else None)
            print(key, Y, round(time.time() - t0), flush=True)
        stored = probs[key + "_P"]
        both = evalrows & np.isfinite(stored).all(1)
        dmax = float(np.nanmax(np.abs(preds["base_rebuilt"][both] - stored[both])))
        print(key, "rebuilt base vs stored max |dP|", dmax, flush=True)
        assert dmax < 2e-3, dmax
        mids = t.match_id.to_numpy()
        ref = np.where(np.isfinite(stored).all(1)[:, None], stored, preds["base_rebuilt"])
        for per, (a, b) in (("dev", DEV), ("test", TEST)):
            r = evalrows & (year >= a) & (year <= b)
            lb, bb = ll_br(ref[r], hit[r])
            for c in cands:
                lc, bc = ll_br(preds[c][r], hit[r])
                row = dict(target=key, period=per, candidate=c, innings=int(r.sum()), logloss=round(float(lc.mean()), 5),
                           brier=round(float(bc.mean()), 5), mae=round(float(np.abs(mus[c][r] - y[r]).mean()), 3),
                           logloss_best=round(float(lb.mean()), 5))
                m_, lo, hi = boot_diff(lc, lb, mids[r], rng)
                row.update(d_logloss=round(m_, 5), d_lo=round(lo, 5), d_hi=round(hi, 5))
                m_, lo, hi = boot_diff(bc, bb, mids[r], rng)
                row.update(d_brier=round(m_, 5), d_brier_lo=round(lo, 5), d_brier_hi=round(hi, 5))
                rows_out.append(row)
        store[key] = dict(preds=preds, mus=mus, L=L, hit=hit, evalrows=evalrows, ref=ref)
        np.savez_compressed(OUT / f"exp_{key}.npz", L=L, ref=ref, evalrows=evalrows,
                            **{f"P__{c}": v for c, v in preds.items()}, **{f"MU__{c}": v for c, v in mus.items()})
        pd.DataFrame(rows_out).to_csv(OUT / "exp_candidates.csv", index=False)
    df = pd.DataFrame(rows_out)
    df.to_csv(OUT / "exp_candidates.csv", index=False)
    print(df.to_string(), flush=True)
    print(json.dumps(choose(), indent=1))
    print("seconds", round(time.time() - t0))


if __name__ == "__main__":
    main()
