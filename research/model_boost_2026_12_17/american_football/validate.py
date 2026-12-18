"""Walk-forward validation, calibration, Monte Carlo and the book-line test (model boost, 17 Dec 2026).

    python validate.py [--data] [--skip-fit]
      --data       rebuild the private table first (data.py)
      --skip-fit   reuse PRIV/folds/*.npz and stage2.parquet

Writes results/point_metrics.csv, results/prob_metrics.csv, results/by_year.csv, results/calibration.csv,
results/book_lines.csv, results/book_summary.csv, results/simulation.json. Private fold predictions stay in PRIV/folds.
"""
from __future__ import annotations

import json
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import experiments as E  # noqa: E402
import model as M  # noqa: E402

RES = os.path.join(HERE, "results")
CHOSEN = ("ens_m", "ens_t")  # mean of the ridge and gradient-boosting corrections (chosen walk-forward)
DRAWS_PER_GAME = 2500  # per family (margin and total) per test game
BOOT = 20000


def calibration(d, pm, pt, cm, ct, mask, label):
    m = (d.hs - d.as_).to_numpy(float)[mask]
    t = (d.hs + d.as_).to_numpy(float)[mask]
    off = np.array([-7, -3, 0, 3, 7]) + 0.5
    rows = []
    for fam, pmf, sup, y, c in (("margin", pm, M.MR, m, cm), ("total", pt, M.TR, t, ct)):
        k = np.floor(c[mask])[:, None] + off
        p = M.cdf_probs(pmf[mask].astype(float), sup, k).ravel()
        o = (y[:, None] > k).astype(float).ravel()
        q = np.clip((p * 10).astype(int), 0, 9)
        for b in range(10):
            s = q == b
            if s.any():
                rows.append(dict(model=label, family=fam, bin=f"{b / 10:.1f}-{(b + 1) / 10:.1f}", n=int(s.sum()),
                                 mean_p=float(p[s].mean()), observed=float(o[s].mean())))
    return rows


def monte_carlo(pm, pt, mask, cm, ct, rng):
    """Draw outcomes from every test game's pmfs; compare simulated and exact P(X > k)."""
    idx = np.where(mask)[0]
    off = np.array([-7, -3, 0, 3, 7]) + 0.5
    err_m, err_t = [], []
    draws = 0
    for s in range(0, len(idx), 400):
        ii = idx[s:s + 400]
        for pmf, sup, c, errs in ((pm, M.MR, cm, err_m), (pt, M.TR, ct, err_t)):
            P = pmf[ii].astype(float)
            cum = np.cumsum(P, axis=1)
            cum /= cum[:, -1:]
            u = rng.random((len(ii), DRAWS_PER_GAME))
            x = np.empty_like(u)
            for r in range(len(ii)):
                x[r] = sup[np.searchsorted(cum[r], u[r])]
            draws += u.size
            k = np.floor(c[ii])[:, None] + off
            sim = (x[:, :, None] > k[:, None, :]).mean(axis=1)
            exact = M.cdf_probs(P, sup, k)
            errs.append(np.abs(sim - exact).ravel())
    return draws, float(np.concatenate(err_m).mean()), float(np.concatenate(err_t).mean())


def book(d, base, new):
    b = E.match_book(d)
    pw_n, pp_n = E.side_probs(b, d, new["pm"], new["pt"])
    pw_b, pp_b = E.side_probs(b, d, base["pm"], base["pt"])
    b["p_new"] = pw_n / np.maximum(1 - pp_n, 1e-9)
    b["p_push_new"] = pp_n
    b["p_base"] = pw_b / np.maximum(1 - pp_b, 1e-9)
    b["mu_margin_new"] = [new["mu_m"][int(r)] if r is not None and r == r else np.nan for r in b.row]
    b["mu_total_new"] = [new["mu_t"][int(r)] if r is not None and r == r else np.nan for r in b.row]
    cols = ["card_id", "competition", "date", "home", "away", "family", "side", "line", "result", "standard", "cohort",
            "match_score", "flip", "p_new", "p_push_new", "p_base", "mu_margin_new", "mu_total_new"]
    b[cols].to_csv(os.path.join(RES, "book_lines.csv"), index=False)
    summ = [E.book_report(b, b.p_new.to_numpy(), "new"), E.book_report(b, b.p_base.to_numpy(), "baseline")]
    std = b.standard.eq(1).to_numpy()
    summ.append(E.book_report(b[std], b.p_new.to_numpy()[std], "new_standard_only"))
    return b, summ


def bootstrap_book(b, rng):
    """Bootstrap over lines of the new model's hit rate (side with p > 0.5) and Brier difference vs 0.25."""
    res = b.result.str.upper()
    L = pd.to_numeric(b.line, errors="coerce").fillna(0.0).to_numpy()
    lh = np.where(b.side.eq("AWAY").to_numpy() & b.family.eq("HANDICAP").to_numpy(), -L, L)
    key = b.card_id.astype(str) + "|" + b.family + "|" + pd.Series(lh, index=b.index).round(2).astype(str)
    ok = np.isfinite(b.p_new.to_numpy()) & res.isin(["WIN", "LOSS"]).to_numpy() & ~key.duplicated().to_numpy()
    q = b.p_new.to_numpy()[ok]
    y = (res == "WIN").to_numpy()[ok].astype(float)
    hit = np.where(q > 0.5, y, 1 - y)
    n = len(q)
    if n == 0:
        return {}
    ix = rng.integers(0, n, (BOOT, n))
    hits = hit[ix].mean(axis=1)
    briers = ((q[ix] - y[ix]) ** 2).mean(axis=1)
    # permutation: shuffle outcomes against probabilities
    perm = np.array([np.where(q > 0.5, yy, 1 - yy).mean() for yy in (rng.permutation(y) for _ in range(5000))])
    return {"lines": n, "hit": float(hit.mean()), "hit_boot_2.5": float(np.quantile(hits, 0.025)),
            "hit_boot_97.5": float(np.quantile(hits, 0.975)), "p_hit_above_0.5238": float((hits > 0.5238).mean()),
            "brier": float(((q - y) ** 2).mean()), "brier_boot_2.5": float(np.quantile(briers, 0.025)),
            "brier_boot_97.5": float(np.quantile(briers, 0.975)),
            "perm_p_value_hit": float((perm >= hit.mean()).mean()), "boot_resamples": BOOT, "perm_resamples": 5000}


def main():
    t0 = time.time()
    os.makedirs(RES, exist_ok=True)
    if "--data" in sys.argv:
        import data
        data.build()
    d = M.load()
    if "--skip-fit" not in sys.argv:
        d, F = E.features(d)
        F.to_parquet(os.path.join(M.PRIV, "folds/features.parquet"))
        res = E.stage2(d, F)
        res["ens_m"], res["ens_t"] = (res.ridge_m + res.hgb_m) / 2, (res.ridge_t + res.hgb_t) / 2
        res.to_parquet(os.path.join(M.PRIV, "folds/stage2.parquet"))
        import baseline
        baseline.run(d, out=os.path.join(M.PRIV, "folds/baseline.npz"))
        E.run_stage3(CHOSEN, 8.0, 12.0, False, "new")
        E.run_stage3(("ridge_m", "ridge_t"), 8.0, 12.0, False, "new_ridge")
        E.run_stage3(("raw_m", "raw_t"), 8.0, 12.0, False, "new_raw")
    res = pd.read_parquet(os.path.join(M.PRIV, "folds/stage2.parquet"))
    base = np.load(os.path.join(M.PRIV, "folds/baseline.npz"))
    res["base_m"], res["base_t"] = base["proj"][:, 0], base["proj"][:, 1]
    pm_cols = ["base_m", "raw_m", "ridge_m", "hgb_m", "ens_m", "base_t", "raw_t", "ridge_t", "hgb_t", "ens_t"]
    E.summarise(d, res, pm_cols).round(4).to_csv(os.path.join(RES, "point_metrics.csv"), index=False)
    tags = [t for t in ("new", "new_ridge", "new_raw") if os.path.exists(os.path.join(M.PRIV, f"folds/{t}.npz"))]
    cmp_ = E.compare(tuple(tags))
    cmp_.round(5).to_csv(os.path.join(RES, "prob_metrics.csv"), index=False)
    print(cmp_.round(4).to_string())
    new = np.load(os.path.join(M.PRIV, "folds/new.npz"))
    yr = d.date.str[:4].astype(int).to_numpy()
    common = (np.isfinite(base["pm"][:, 0]) & np.isfinite(new["pm"][:, 0]) & (yr >= 2016)
              & d.comp.ne("NCAA D2/D3").to_numpy())
    cm = 0.5 * (base["proj"][:, 0] + new["mu_m"])
    ct = 0.5 * (base["proj"][:, 1] + new["mu_t"])
    by = []
    for y in range(2016, 2027):
        for grp in ("NFL", "NCAA", "CFL", "NFL Preseason"):
            k = common & (yr == y) & (d.comp.str.startswith(grp).to_numpy() if grp != "NFL" else d.comp.eq("NFL").to_numpy())
            if k.sum() < 20:
                continue
            for name, z in (("baseline", base), ("new", new)):
                r = dict(year=y, group=grp, model=name, games=int(k.sum()))
                r.update(E.prob_metrics(d, z["pm"], z["pt"], cm, ct, k))
                by.append(r)
    pd.DataFrame(by).round(5).to_csv(os.path.join(RES, "by_year.csv"), index=False)
    cal = calibration(d, base["pm"], base["pt"], cm, ct, common, "baseline") + \
        calibration(d, new["pm"], new["pt"], cm, ct, common, "new")
    pd.DataFrame(cal).round(4).to_csv(os.path.join(RES, "calibration.csv"), index=False)
    rng = np.random.default_rng(20261217)
    draws, err_m, err_t = monte_carlo(new["pm"], new["pt"], common, cm, ct, rng)
    b, summ = book(d, base, new)
    pd.DataFrame(summ).round(4).to_csv(os.path.join(RES, "book_summary.csv"), index=False)
    print(pd.DataFrame(summ).round(4).to_string())
    boot = bootstrap_book(b, rng)
    sim = {"draws": int(draws + boot.get("boot_resamples", 0) * boot.get("lines", 0)), "outcome_draws": int(draws),
           "draws_per_game_per_family": DRAWS_PER_GAME, "test_games": int(common.sum()),
           "mc_vs_exact_mean_abs_error_margin": err_m, "mc_vs_exact_mean_abs_error_total": err_t,
           "book_bootstrap": boot, "seconds": round(time.time() - t0, 1)}
    json.dump(sim, open(os.path.join(RES, "simulation.json"), "w"), indent=1)
    print(json.dumps(sim, indent=1))


if __name__ == "__main__":
    main()
