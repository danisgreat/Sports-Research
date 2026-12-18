"""Walk-forward comparison with the current approach, model choice, calibration tables and the Monte Carlo.

  python validate.py compare     -> results/walkforward_*.csv, results/calibration_*.csv, results/choice*.json
  python validate.py simulate    -> results/simulation.json, results/simulation_check.csv, results/booklines_bootstrap.csv
Prerequisites: data.py, experiments.py tune/folds/evaluate, baseline.py lanes + baseline probabilities.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model as M  # noqa: E402
import experiments as X  # noqa: E402

PRIV = X.PRIV
RES = HERE / "results"
VARIANTS = ("stage1_poisson", "stage1_nb_platt", "stage2_nb", "stage2_nb_platt", "blend_nb_platt")
MEANCOL = {"stage1_poisson": "m1", "stage1_nb_platt": "m1", "stage2_nb": "m2", "stage2_nb_platt": "m2", "blend_nb_platt": "mb"}


def _ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def metric_rows(df, fam, cols, lines, label):
    """cols: name -> (mean column, prob column prefix)."""
    rows = []
    y = df.y.to_numpy()
    for name, (mcol, pref) in cols.items():
        r = dict(set=label, family=fam, model=name, games=len(df))
        if mcol:
            m = df[mcol].to_numpy()
            r["mae"] = float(np.abs(m - y).mean())
            r["rmse"] = float(np.sqrt(((m - y) ** 2).mean()))
        lls, brs = [], []
        for k in lines:
            p = df[f"{pref}{k}"].to_numpy()
            o = (y > k).astype(float)
            r[f"ll_{k}"] = float(_ll(p, o).mean())
            r[f"brier_{k}"] = float(((p - o) ** 2).mean())
            lls.append(r[f"ll_{k}"]); brs.append(r[f"brier_{k}"])
        r["ll_mean"] = float(np.mean(lls))
        r["brier_mean"] = float(np.mean(brs))
        rows.append(r)
    return rows


def compare():
    P = pd.read_parquet(PRIV / "folds/model_probs.parquet")
    folds = pd.read_parquet(PRIV / "folds/model.parquet")[["gid", "date", "comp"]]
    P = P.merge(folds, on="gid")
    bs = pd.read_parquet(PRIV / "folds/baseline_probs_soccer.parquet")
    bc = pd.read_parquet(PRIV / "folds/baseline_probs_corners.parquet")
    b0 = pd.read_parquet(PRIV / "folds/baseline_probs_soccer0.parquet")
    # baseline gid = row number of games.parquet, the same order experiments.load() uses (asserted there)
    rows = []
    mine = {v: (v + "_mean", v + "_p") for v in VARIANTS}
    for fam, lines in X.LINES.items():
        d = P[P.family == fam].copy()
        dev = d[d.year <= 2025]
        rows += metric_rows(dev, fam, mine, lines, "all_2016_2025")
        rows += metric_rows(d[d.year == 2026], fam, mine, lines, "all_2026")
        # same games as the current approach
        if fam == "fh":
            base, pref, mcol = bs, "pu_over_", "eu"
        elif fam == "ft":
            base, pref, mcol = b0, "pv_over_", "ev"
        else:
            base, pref, mcol = bc, "pu_over_", "eu"
        j = d.merge(base, on="gid", how="inner")
        cols = dict(mine)
        cols["current_approach"] = (mcol, pref)
        for lab, part in (("same_2016_2025", j[j.year <= 2025]), ("same_2026", j[j.year == 2026])):
            if len(part):
                rows += metric_rows(part, fam, cols, lines, lab)
        if fam == "ft":   # also on half-time games against the first-half lane's 90-minute output
            j2 = d.merge(bs, on="gid", how="inner")
            cols2 = dict(mine)
            cols2["current_approach_ht_lane"] = ("ev", "pv_over_")
            rows += metric_rows(j2[j2.year <= 2025], fam, cols2, lines, "same_htlane_2016_2025")
        # per-year log loss (same games)
        for yr, part in j.groupby("year"):
            for name, (mc, pf) in cols.items():
                yv = part.y.to_numpy()
                ll = np.mean([_ll(part[f"{pf}{k}"].to_numpy(), (yv > k).astype(float)).mean() for k in lines])
                rows.append(dict(set=f"year_{yr}", family=fam, model=name, games=len(part), ll_mean=float(ll)))
    W = pd.DataFrame(rows)
    W.to_csv(RES / "walkforward_metrics.csv", index=False)
    # choose per family on 2016-2025 only (book-line period kept out of selection)
    sel = W[W.set == "all_2016_2025"]
    choice, choice26 = {}, {}
    df = pd.read_parquet(PRIV / "folds/model.parquet")
    df["mb_ft"] = 0.5 * (df.m1_ft + df.m2_ft)
    df["mb_fh"] = 0.5 * (df.m1_fh + df.m2_fh)
    df["mb_corners"] = 0.5 * (df.m1_corners + df.m2_corners)
    for fam in X.LINES:
        s = sel[sel.family == fam].sort_values("ll_mean")
        best = s.model.iloc[0]
        mc = MEANCOL[best]
        for target, yrs in ((choice, range(2022, 2027)), (choice26, range(2021, 2026))):
            if best == "stage1_poisson":
                target[fam] = dict(model=best, mean="m1", r=1e9, platt={})
                continue
            r, platt = X.calibrators(df, fam, f"{mc}_{fam}", yrs)
            if "platt" not in best:
                platt = {}
            target[fam] = dict(model=best, mean=mc, r=r, platt={str(k): list(v) for k, v in platt.items()},
                               fitted_on=f"{yrs.start}-{yrs.stop - 1} out-of-sample predictions")
    (RES / "choice.json").write_text(json.dumps(choice, indent=1))
    (RES / "choice_2026.json").write_text(json.dumps(choice26, indent=1))
    # calibration deciles for the chosen variant (2016-2026), main lines
    cal = []
    for fam, k in (("fh", 0.5), ("fh", 1.5), ("ft", 2.5), ("ft", 1.5), ("ft", 3.5), ("corners", 9.5), ("corners", 10.5)):
        d = P[P.family == fam]
        v = choice[fam]["model"]
        p = d[f"{v}_p{k}"].to_numpy()
        o = (d.y.to_numpy() > k).astype(float)
        q = pd.qcut(p, 10, labels=False, duplicates="drop")
        for b in np.unique(q):
            mm = q == b
            cal.append(dict(family=fam, line=k, model=v, decile=int(b), n=int(mm.sum()), mean_p=float(p[mm].mean()),
                            observed=float(o[mm].mean())))
    pd.DataFrame(cal).to_csv(RES / "calibration_deciles.csv", index=False)
    # by competition (chosen variant vs current approach, FT 2.5 and FH 0.5), largest competitions
    comp_rows = []
    for fam, k, base, pref in (("ft", 2.5, b0, "pv_over_"), ("fh", 0.5, bs, "pu_over_"), ("corners", 9.5, bc, "pu_over_")):
        d = P[(P.family == fam)].merge(base[["gid", f"{pref}{k}"]], on="gid")
        v = choice[fam]["model"]
        o = (d.y > k).astype(float)
        d["ll_m"] = _ll(d[f"{v}_p{k}"].to_numpy(), o.to_numpy())
        d["ll_b"] = _ll(d[f"{pref}{k}"].to_numpy(), o.to_numpy())
        g = d.groupby("comp").agg(games=("y", "size"), ll_model=("ll_m", "mean"), ll_current=("ll_b", "mean")).reset_index()
        g["family"], g["line"] = fam, k
        comp_rows.append(g[g.games >= 300])
    pd.concat(comp_rows).sort_values(["family", "games"], ascending=[True, False]).to_csv(RES / "by_competition.csv", index=False)
    print(W[W.set.str.startswith(("all", "same"))][["set", "family", "model", "games", "mae", "ll_mean", "brier_mean"]].to_string())
    print(json.dumps(choice, indent=1)[:2000])


def simulate(draws_per_game=200, boot=200_000, seed=7):
    """Monte Carlo: gamma-Poisson draws of every test game's outcome under the chosen distribution (checks the analytic
    probabilities and gives simulated calibration), then a cluster bootstrap and a sign-permutation test of the
    book-line result."""
    rng = np.random.default_rng(seed)
    P = pd.read_parquet(PRIV / "folds/model_probs.parquet")
    choice = json.loads((RES / "choice.json").read_text())
    total = 0
    checks = []
    t = time.time()
    for fam, lines in X.LINES.items():
        d = P[P.family == fam]
        v = choice[fam]["model"]
        mean = d[f"{v}_mean"].to_numpy()
        r = choice[fam]["r"]
        y = d.y.to_numpy()
        over = {k: 0.0 for k in lines}
        exceed_obs = {k: (y > k).mean() for k in lines}
        sim_tot = 0.0
        for lo in range(0, len(mean), 20000):
            m = mean[lo:lo + 20000]
            lam = m[:, None] if r > 1e8 else rng.gamma(r, m[:, None] / r, size=(len(m), draws_per_game))
            x = rng.poisson(np.broadcast_to(lam, (len(m), draws_per_game)))
            total += x.size
            sim_tot += x.sum()
            for k in lines:
                over[k] += (x > k).sum()
        n = len(mean) * draws_per_game
        for k in lines:
            checks.append(dict(family=fam, line=k, model=v, games=len(mean), draws=n, simulated_p_over_uncal=over[k] / n,
                               observed_over=exceed_obs[k], analytic_p_over_cal=float(d[f"{v}_p{k}"].mean())))
        checks.append(dict(family=fam, line="mean", model=v, games=len(mean), draws=n, simulated_p_over_uncal=sim_tot / n,
                           observed_over=float(y.mean()), analytic_p_over_cal=float(mean.mean())))
    print("game draws", total, round(time.time() - t), "s", flush=True)
    pd.DataFrame(checks).to_csv(RES / "simulation_check.csv", index=False)
    # book-line bootstrap (by game) and permutation
    bl = RES / "booklines_rows.csv"
    boot_rows = []
    if bl.exists():
        R = pd.read_csv(bl)
        pick = R[R.p > 0.5].copy()
        keys = pick.game_key.unique()
        gi = pd.Categorical(pick.game_key, categories=keys).codes
        hits = pick.y.to_numpy()
        near = ((pick.p_base_rate >= 0.4) & (pick.p_base_rate <= 0.6)).to_numpy() if "p_base_rate" in pick else None
        tests = [("all", thr, (pick.p.to_numpy() - 0.5) >= thr) for thr in (0.0, 0.03, 0.05, 0.08)]
        if near is not None:
            tests.append(("base_rate_0.4_0.6", 0.0, near))
            for fam in ("PERIOD", "TOTAL", "CORNERS"):
                tests.append((fam, 0.0, (pick.family == fam).to_numpy()))
        for subset, thr, mm in tests:
            if mm.sum() == 0:
                continue
            h = np.bincount(gi[mm], weights=hits[mm], minlength=len(keys))
            c = np.bincount(gi[mm], minlength=len(keys)).astype(float)
            rates = []
            for lo in range(0, boot, 20000):
                nb = min(20000, boot - lo)
                idx = rng.integers(0, len(keys), size=(nb, len(keys)))
                hh, cc = h[idx].sum(1), c[idx].sum(1)
                rates.append(hh / np.maximum(cc, 1))
                total += idx.size
            rates = np.concatenate(rates)
            # permutation: randomly flip which side of each contract is "picked" -> null of no skill at the line
            p = pick.p.to_numpy()[mm]
            perm = []
            for lo in range(0, boot, 20000):
                nb = min(20000, boot - lo)
                flip = rng.random((nb, mm.sum())) < 0.5
                perm.append(np.where(flip, 1 - hits[mm], hits[mm]).mean(1))
                total += flip.size
            perm = np.concatenate(perm)
            obs = hits[mm].mean()
            boot_rows.append(dict(subset=subset, threshold=thr, contracts=int(mm.sum()), games=int((c > 0).sum()), hit=float(obs),
                                  boot_lo=float(np.quantile(rates, 0.025)), boot_hi=float(np.quantile(rates, 0.975)),
                                  p_boot_below_breakeven=float((rates <= 1 / 1.91).mean()),
                                  perm_p_value=float((perm >= obs).mean()), resamples=boot))
        pd.DataFrame(boot_rows).to_csv(RES / "booklines_bootstrap.csv", index=False)
    (RES / "simulation.json").write_text(json.dumps({"draws": int(total), "draws_per_test_game": draws_per_game,
                                                     "bootstrap_resamples": boot, "seed": seed}, indent=1))
    print("total draws", total, flush=True)


if __name__ == "__main__":
    {"compare": compare, "simulate": simulate}[sys.argv[1]]()
