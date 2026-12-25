"""Walk-forward experiments: stage-1 tuning (2009-2015 only), stage-2 annual refits, distributions and calibration
(2016-2026 test years). Writes fold predictions to the private folds/ folder and summaries to results/.

  python experiments.py tune        # coordinate search of stage-1 rates on 2009-2015 log-likelihood
  python experiments.py folds       # stage-1 with tuned params + stage-2 annual refits -> folds/model.parquet
"""
from __future__ import annotations

import json
import sys
import time
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model as M  # noqa: E402

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/soccer"
RES = HERE / "results"
TUNE_YEARS = (2009, 2015)
TEST_YEARS = range(2016, 2027)


def load():
    g = pd.read_parquet(PRIV / "tables/games.parquet")   # written sorted by date, comp, home key
    assert g.date.is_monotonic_increasing
    return g


def objective(o, g, years=TUNE_YEARS):
    yr = g.date.dt.year.to_numpy()
    m = (yr >= years[0]) & (yr <= years[1]) & (o["ngh"] >= 5) & (o["nga"] >= 5)
    ll_ft = stats.poisson.logpmf(g.ft_h[m], o["lh"][m]).mean() + stats.poisson.logpmf(g.ft_a[m], o["la"][m]).mean()
    mh = m & g.ht_h.notna().to_numpy()
    ll_fh = stats.poisson.logpmf((g.ht_h + g.ht_a)[mh], o["lfh"][mh]).mean()
    mc = m & g.c_h.notna().to_numpy() & (o["cngh"] >= 5) & (o["cnga"] >= 5)
    ll_c = stats.poisson.logpmf((g.c_h + g.c_a)[mc], (o["lch"] + o["lca"])[mc]).mean()
    return dict(ft=float(ll_ft), fh=float(ll_fh), corners=float(ll_c), n_ft=int(m.sum()), n_fh=int(mh.sum()), n_c=int(mc.sum()))


def tune():
    g = load()
    e, *_ = M.encode(g)
    upto = int(np.searchsorted(g.date.values, np.datetime64(f"{TUNE_YEARS[1] + 1}-01-01")))
    best = M.Params(k_team=0.0225, k_new=0.05)   # first two accepted steps of an earlier interrupted search
    t = time.time()
    o, _ = M.run(e, best, upto=upto)
    cur = objective(o, g)
    print("start", cur, round(time.time() - t), "s", flush=True)
    log = [dict(**asdict(best), **cur)]
    groups = {"ft": ("k_team", "k_new", "n_half", "k_mu", "k_home", "k_pool", "tau_break", "new_att"),
              "fh": ("k_fh", "k_fht"), "corners": ("k_ct", "k_cm")}
    for rnd, mults in enumerate(((0.5, 2.0), (0.7, 1.4))):
        for fam, names in groups.items():
            for name in names:
                v0 = getattr(best, name)
                for mult in mults if name != "new_att" else ((None,) if rnd == 0 else ()):
                    vals = [v0 * mult] if mult else [-0.15, -0.10, 0.0]
                    for v in vals:
                        p = replace(best, **{name: v})
                        o, _ = M.run(e, p, upto=upto)
                        r = objective(o, g)
                        log.append(dict(**asdict(p), **r))
                        if r[fam] > cur[fam] + 1e-6:
                            best, cur = p, r
                            print(rnd, fam, name, v, r, flush=True)
        pd.DataFrame(log).to_csv(RES / "tuning_log.csv", index=False)
        (HERE / "params").mkdir(exist_ok=True)
        (HERE / "params/stage1_params.json").write_text(json.dumps(asdict(best), indent=1))
    (HERE / "params").mkdir(exist_ok=True)
    (HERE / "params/stage1_params.json").write_text(json.dumps(asdict(best), indent=1))
    print("best", asdict(best), cur, flush=True)


if __name__ == "__main__" and sys.argv[1] == "tune":
    tune()


# ----------------------------------------------------------------------------- stage 2 and folds
LINES = {"fh": (0.5, 1.5, 2.5), "ft": (1.5, 2.5, 3.5, 4.5), "corners": (7.5, 8.5, 9.5, 10.5, 11.5, 12.5)}
HGB = dict(loss="poisson", learning_rate=0.1, max_iter=120, max_leaf_nodes=31, min_samples_leaf=300,
           l2_regularization=1.0, max_bins=63)


def targets(g):
    if "bounded" in g:      # day not known: moves ratings, is never a target
        g = g.assign(ft_h=g.ft_h.where(~g.bounded), ft_a=g.ft_a.where(~g.bounded), ht_h=g.ht_h.where(~g.bounded), ht_a=g.ht_a.where(~g.bounded))
    return {"ft": (g.ft_h + g.ft_a).to_numpy(float), "fh": (g.ht_h + g.ht_a).to_numpy(float),
            "corners": (g.c_h + g.c_a).to_numpy(float)}


def stage1(g, P=None):
    P = P or M.Params(**json.loads((HERE / "params/stage1_params.json").read_text()))
    e, *_ = M.encode(g)
    o, state = M.run(e, P)
    return o, state, P


def folds(first=2013, last=2026, warm=2007):
    from sklearn.ensemble import HistGradientBoostingRegressor
    g = load()
    t = time.time()
    o, _, P = stage1(g)
    print("stage1", round(time.time() - t), flush=True)
    X = M.features(o, g)
    Y = targets(g)
    m1 = {"ft": o["lh"] + o["la"], "fh": o["lfh"], "corners": o["lch"] + o["lca"]}
    yr = g.date.dt.year.to_numpy()
    jan = g.date.values.astype("datetime64[D]")
    ready = (o["ngh"] >= 3) & (o["nga"] >= 3)
    out = pd.DataFrame({"gid": np.arange(len(g)), "date": g.date, "comp": g.comp, "kh": g.kh, "ka": g.ka,
                        "ngh": o["ngh"], "nga": o["nga"], "cngh": o["cngh"], "cnga": o["cnga"]})
    for f in ("ft", "fh", "corners"):
        out["y_" + f] = Y[f]
        out["m1_" + f] = m1[f]
        out["m2_" + f] = np.nan
    imp = []
    for year in range(first, last + 1):
        start = np.datetime64(f"{year}-01-01")
        te = (yr == year) & ready
        for f in ("ft", "fh", "corners"):
            ok = np.isfinite(Y[f]) & ready & (yr >= warm) & (jan < start - np.timedelta64(1, "D") + 1)
            ok &= (jan + np.timedelta64(1, "D")) <= start   # result known (date + 1) by 1 January
            if f == "corners":
                ok &= (o["cngh"] >= 3) & (o["cnga"] >= 3)
            if ok.sum() < 5000:
                continue
            idx = np.flatnonzero(ok)
            if len(idx) > 160_000:
                idx = idx[-160_000:]
            reg = HistGradientBoostingRegressor(**HGB, random_state=year)
            t = time.time()
            reg.fit(X.iloc[idx], Y[f][idx])
            tt = te if f == "ft" else te & (np.isfinite(Y[f]) | (f == "fh"))
            if f == "corners":
                tt = te & (o["cngh"] >= 3) & (o["cnga"] >= 3)
            out.loc[tt, "m2_" + f] = reg.predict(X[tt])
            if year == last:   # the 2026 fold model, reused (unchanged) by the book-line test
                import pickle
                (PRIV / f"folds/stage2_{year}_{f}.pkl").write_bytes(pickle.dumps(reg))
            print(year, f, len(idx), round(time.time() - t), "s", flush=True)
    out.to_parquet(PRIV / "folds/model.parquet", index=False)
    X.assign(gid=np.arange(len(g))).to_parquet(PRIV / "folds/features.parquet", index=False)
    print("folds saved", flush=True)


if __name__ == "__main__" and sys.argv[1] == "folds":
    folds()


# ----------------------------------------------------------------------------- evaluation
def ll_brier(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean()), float(((p - y) ** 2).mean())


def calibrators(df, f, mcol, years):
    """Dispersion and per-line Platt fitted on the given (earlier) years' out-of-sample means."""
    part = df[df.date.dt.year.isin(years) & np.isfinite(df[mcol]) & np.isfinite(df["y_" + f])]
    if len(part) > 120_000:
        part = part.sample(120_000, random_state=0)
    r = M.fit_dispersion(part[mcol].to_numpy(), part["y_" + f].to_numpy())
    platt = {}
    for k in LINES[f]:
        p, _ = M.over_prob(part[mcol].to_numpy(), r, k)
        platt[k] = M.platt_fit(p, (part["y_" + f].to_numpy() > k).astype(float))
    return r, platt


def probs(df, f, mcol, r, platt=None):
    out = {}
    for k in LINES[f]:
        p, _ = M.over_prob(df[mcol].to_numpy(), r, k)
        out[k] = M.platt_apply(p, platt[k]) if platt else p
    return out


def evaluate():
    df = pd.read_parquet(PRIV / "folds/model.parquet")
    df["mb_ft"] = 0.5 * (df.m1_ft + df.m2_ft)
    df["mb_fh"] = 0.5 * (df.m1_fh + df.m2_fh)
    df["mb_corners"] = 0.5 * (df.m1_corners + df.m2_corners)
    rows, preds = [], []
    variants = [("stage1_poisson", "m1", False, False), ("stage1_nb_platt", "m1", True, True),
                ("stage2_nb", "m2", True, False), ("stage2_nb_platt", "m2", True, True), ("blend_nb_platt", "mb", True, True)]
    for year in TEST_YEARS:
        cal_years = range(max(2013, year - 5), year)
        te_all = df[df.date.dt.year == year]
        for f in ("ft", "fh", "corners"):
            te = te_all[np.isfinite(te_all["y_" + f]) & np.isfinite(te_all["m2_" + f]) & np.isfinite(te_all["m1_" + f])]
            if not len(te):
                continue
            keep = pd.DataFrame({"gid": te.gid.to_numpy(), "family": f, "year": year, "y": te["y_" + f].to_numpy()})
            for name, mc, nb, pl in variants:
                col = f"{mc}_{f}"
                r, platt = calibrators(df, f, col, cal_years) if (nb or pl) else (1e9, None)
                pr = probs(te, f, col, r if nb else 1e9, platt if pl else None)
                keep[name + "_mean"] = te[col].to_numpy()
                for k, p in pr.items():
                    keep[f"{name}_p{k}"] = p
            preds.append(keep)
        print("evaluated", year, flush=True)
    P = pd.concat(preds, ignore_index=True)
    P.to_parquet(PRIV / "folds/model_probs.parquet", index=False)
    return P


if __name__ == "__main__" and sys.argv[1] == "evaluate":
    evaluate()
