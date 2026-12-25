"""Soccer improvement round (18 December 2026), MODEL agent: experiments on top of the base walk-forward folds.

    OMP_NUM_THREADS=1 python improve.py frame     # online (walk-forward) residual features -> private frame.parquet
    OMP_NUM_THREADS=1 python improve.py dev       # every variant, walk-forward; summaries on development years only
    OMP_NUM_THREADS=1 python improve.py freeze    # write results/improve_frozen.json (choice made on 2016-2022 only)
    OMP_NUM_THREADS=1 python improve.py test      # score the frozen choice once on 2023-2026 vs predict_best

Protocol
- Inputs are the base model's walk-forward fold means (../experiments.py: stage-1 ratings walk earlier results only;
  stage 2 refit each 1 January) and its pre-game features. No price, line or price-derived number enters any fit.
- New layer per family and test year Y: fitted on years Y-6..Y-1 only (results known before 1 January of Y), applied to
  Y. Online residual features (competition and team "goes over / under the model" tendencies, with time decay and
  shrinkage toward 0) use only games dated before the game.
- Variant choice: mean log loss over the served lines on development years 2016-2022 only. Test years 2023-2026 are
  scored once with the frozen choice. Comparison is on exactly the base model's held-out games (model_probs.parquet).
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import special, stats

os.environ.setdefault("OMP_NUM_THREADS", "1")
HERE = Path(__file__).resolve().parent
SOC = HERE.parent
sys.path.insert(0, str(SOC))
import model as M  # noqa: E402

PRIV0 = Path.home() / "sports_private_data/model_boost_2026_12_17/soccer"
PRIV = PRIV0 / "improve_model"
RES = HERE / "results"
LINES = {"fh": (0.5, 1.5, 2.5), "ft": (1.5, 2.5, 3.5, 4.5), "corners": (7.5, 8.5, 9.5, 10.5, 11.5, 12.5)}
GBAR = {"ft": 2.65, "fh": 1.17, "corners": 10.0}
DEV = range(2016, 2023)
TEST = range(2023, 2027)
WIN = 6                       # training window (years) of the new layer
CH = json.loads((SOC / "results/choice.json").read_text())
BASE_MODEL = {f: CH[f]["model"] for f in ("fh", "ft", "corners")}
# online residual settings (fixed a priori, not tuned on test years): decay in days, shrinkage in games
TAU = {"comp": 730.0, "team": 365.0}
KSH = {"comp": 60.0, "team": 25.0}


# ============================================================================== online residual features
def online(slots, day, y, m, ent, tau, K, gbar):
    """Walk-forward 'over/under the model' tendency per entity. slots: list of int arrays (entity per row, -1 = none).
    Returns per slot (offset, effective n) known BEFORE each row's date. Offset = log((sum y + K g)/(sum m + K g))."""
    sy, sm, sn, last = (np.zeros(ent) for _ in range(4))
    offs = [np.zeros(len(day)) for _ in slots]
    ns = [np.zeros(len(day)) for _ in slots]
    ok = np.isfinite(y) & np.isfinite(m)
    bounds = np.flatnonzero(np.diff(day)) + 1
    starts = np.r_[0, bounds]
    ends = np.r_[bounds, len(day)]
    for i, j in zip(starts, ends):
        d = day[i]
        for s, k in enumerate(slots):
            kk = k[i:j]
            v = kk >= 0
            dec = np.exp(-(d - last[kk[v]]) / tau)
            offs[s][i:j][v] = np.log((sy[kk[v]] * dec + K * gbar) / (sm[kk[v]] * dec + K * gbar))
            ns[s][i:j][v] = sn[kk[v]] * dec
        oo = ok[i:j]
        if not oo.any():
            continue
        allk = np.unique(np.concatenate([k[i:j][oo & (k[i:j] >= 0)] for k in slots]))
        dec = np.exp(-(d - last[allk]) / tau)
        sy[allk] *= dec; sm[allk] *= dec; sn[allk] *= dec; last[allk] = d
        for k in slots:
            kk = k[i:j]
            v = oo & (kk >= 0)
            np.add.at(sy, kk[v], y[i:j][v])
            np.add.at(sm, kk[v], m[i:j][v])
            np.add.at(sn, kk[v], 1.0)
    return offs, ns, dict(sy=sy, sm=sm, sn=sn, last=last)


def base_mean(df, f):
    m1, m2 = df["m1_" + f].to_numpy(float), df["m2_" + f].to_numpy(float)
    if CH[f]["mean"] == "m2":
        return np.where(np.isfinite(m2), m2, m1)
    return np.where(np.isfinite(m2), 0.5 * (m1 + m2), m1)


def frame():
    t = time.time()
    df = pd.read_parquet(PRIV0 / "folds/model.parquet")
    X = pd.read_parquet(PRIV0 / "folds/features.parquet")
    assert (X.gid.to_numpy() == df.gid.to_numpy()).all()
    day = df.date.values.astype("datetime64[D]").astype(np.int64)
    teams = pd.Index(sorted(set(df.kh) | set(df.ka)))
    comps = pd.Index(sorted(df.comp.unique()))
    th, ta, cc = teams.get_indexer(df.kh), teams.get_indexer(df.ka), comps.get_indexer(df.comp)
    out = df.copy()
    for f in ("ft", "fh", "corners"):
        m = base_mean(df, f)
        y = df["y_" + f].to_numpy(float)
        out["mbase_" + f] = m
        (o_c,), (n_c,), _ = online([cc], day, y, m, len(comps), TAU["comp"], KSH["comp"], GBAR[f])
        (o_h, o_a), (n_h, n_a), _ = online([th, ta], day, y, m, len(teams), TAU["team"], KSH["team"], GBAR[f])
        out[f"co_{f}"], out[f"cn_{f}"] = o_c, n_c
        out[f"to_h_{f}"], out[f"to_a_{f}"], out[f"tn_h_{f}"], out[f"tn_a_{f}"] = o_h, o_a, n_h, n_a
        print("online", f, round(time.time() - t), "s", flush=True)
    keep = ["ldiff", "fhs", "home", "S_d", "resth", "resta", "month", "neutral", "women", "intl", "cup", "form_tot",
            "form_cor", "h_sf", "a_sf", "h_sa", "a_sa", "h_tf", "a_tf", "h_ta", "a_ta", "h_cf", "a_cf", "h_ca", "a_ca",
            "h_hf", "a_hf", "h_ha", "a_ha", "mu", "cm", "cn", "ccn", "fhn"]
    for k in keep:
        out["x_" + k] = X[k].to_numpy()
    out.to_parquet(PRIV / "frame.parquet", index=False)
    print("frame", out.shape, round(time.time() - t), "s", flush=True)


# ============================================================================== layer variants
def ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def design(D, f, kind):
    lm1 = np.log(D["m1_" + f].to_numpy(float))
    lm2 = np.log(D["m2_" + f].to_numpy(float))
    cols = {"lm1": lm1, "lm2": lm2}
    if kind in ("glm_off", "hgb", "hgb_off"):
        cols.update(co=D[f"co_{f}"].to_numpy(float), to=(D[f"to_h_{f}"] + D[f"to_a_{f}"]).to_numpy(float))
    if kind in ("hgb", "hgb_off"):
        cols.update(cn=np.log1p(D[f"cn_{f}"].to_numpy(float)),
                    tn=np.log1p(np.minimum(D[f"tn_h_{f}"], D[f"tn_a_{f}"]).to_numpy(float)))
        for k in ("ldiff", "fhs", "home", "neutral", "cup", "intl", "women", "month", "form_tot", "form_cor",
                  "h_sf", "a_sf", "h_sa", "a_sa", "h_tf", "a_tf", "h_ta", "a_ta", "h_cf", "a_cf", "h_ca", "a_ca",
                  "h_hf", "a_hf", "h_ha", "a_ha", "mu", "cm"):
            cols[k] = D["x_" + k].to_numpy(float)
    return pd.DataFrame(cols)


def poisson_glm(Xd, y, ridge=1.0):
    from scipy.optimize import minimize
    A = np.c_[np.ones(len(Xd)), Xd.to_numpy(float)]
    A = np.nan_to_num(A)

    def f(b):
        eta = A @ b
        mu = np.exp(eta)
        return (mu - y * eta).mean() + ridge * 1e-4 * (b[1:] ** 2).sum(), (A.T @ (mu - y)) / len(y) + \
            ridge * 2e-4 * np.r_[0, b[1:]]
    b0 = np.zeros(A.shape[1]); b0[0] = np.log(y.mean())
    r = minimize(f, b0, jac=True, method="L-BFGS-B")
    return r.x


def glm_predict(b, Xd):
    A = np.nan_to_num(np.c_[np.ones(len(Xd)), Xd.to_numpy(float)])
    return np.exp(A @ b)


def calib(mean, y, f):
    r = M.fit_dispersion(mean, y)
    platt = {}
    for k in LINES[f]:
        p, _ = M.over_prob(mean, r, k)
        platt[k] = M.platt_fit(p, (y > k).astype(float))
    return r, platt


def apply_cal(mean, r, platt, f):
    return {k: M.platt_apply(M.over_prob(mean, r, k)[0], platt[k]) for k in LINES[f]}


HGB_REG = dict(loss="poisson", learning_rate=0.05, max_iter=200, max_leaf_nodes=15, min_samples_leaf=400,
               l2_regularization=1.0, max_bins=63)
HGB_CLF = dict(learning_rate=0.05, max_iter=200, max_leaf_nodes=15, min_samples_leaf=400, l2_regularization=1.0,
               max_bins=63)


def fit_layer(TR, f, kind, seed=0):
    """Fitted layer for one family on training rows TR. Returns a predict function rows -> {line: p} and the mean."""
    from sklearn.ensemble import HistGradientBoostingRegressor, HistGradientBoostingClassifier
    y = TR["y_" + f].to_numpy(float)
    Xd = design(TR, f, kind)
    if kind in ("glm", "glm_off"):
        b = poisson_glm(Xd, y)
        r, platt = calib(glm_predict(b, Xd), y, f)

        def pred(D):
            mu = glm_predict(b, design(D, f, kind))
            return apply_cal(mu, r, platt, f), mu
        return pred, dict(b=b.tolist(), r=r, platt=platt, cols=list(Xd.columns))
    if kind == "hgb":
        # cross-fitted (by year parity) means for the calibrators, then a final model on all training rows
        yrs = TR.date.dt.year.to_numpy()
        oof = np.full(len(TR), np.nan)
        for par in (0, 1):
            a, b_ = (yrs % 2) != par, (yrs % 2) == par
            reg = HistGradientBoostingRegressor(**HGB_REG, random_state=seed).fit(Xd[a], y[a])
            oof[b_] = reg.predict(Xd[b_])
        r, platt = calib(oof, y, f)
        reg = HistGradientBoostingRegressor(**HGB_REG, random_state=seed).fit(Xd, y)

        def pred(D):
            mu = reg.predict(design(D, f, kind))
            return apply_cal(mu, r, platt, f), mu
        return pred, dict(r=r, platt=platt, model=reg, cols=list(Xd.columns))
    if kind == "clf":
        Xc = design(TR, f, "hgb")
        clfs = {k: HistGradientBoostingClassifier(**HGB_CLF, random_state=seed).fit(Xc, (y > k).astype(int))
                for k in LINES[f]}

        def pred(D):
            Xq = design(D, f, "hgb")
            return {k: c.predict_proba(Xq)[:, 1] for k, c in clfs.items()}, None
        return pred, dict(models=clfs)
    raise ValueError(kind)


KINDS = ("glm", "glm_off", "hgb", "clf")


def load_frame(year0=2009):
    F = pd.read_parquet(PRIV / "frame.parquet")
    F = F[F.date.dt.year >= year0].reset_index(drop=True)
    for c in F.columns:
        if F[c].dtype == np.float64 and not c.startswith("y_"):
            F[c] = F[c].astype(np.float32)
    return F


def base_probs(f):
    """The base model's held-out probabilities (the chosen variant), i.e. predict_best with no information lines."""
    bm = BASE_MODEL[f]
    cols = ["gid", "family", "year", "y"] + [f"{bm}_p{k}" for k in LINES[f]] + [f"{bm}_mean"]
    import pyarrow.parquet as pq
    T = pq.read_table(PRIV0 / "folds/model_probs.parquet", columns=cols, filters=[("family", "=", f)])
    return T.to_pandas()


def train_rows(F, f, year):
    yr = F.date.dt.year.to_numpy()
    ok = (yr >= year - WIN) & (yr < year) & np.isfinite(F["y_" + f]) & np.isfinite(F["m1_" + f]) & \
        np.isfinite(F["m2_" + f]) & (F.ngh >= 3) & (F.nga >= 3)
    if f == "corners":
        ok &= (F.cngh >= 3) & (F.cnga >= 3)
    return F[ok]


def run_variants(kinds=KINDS, years=range(2016, 2027), fams=("ft", "fh", "corners")):
    F = load_frame()
    Fi = F.set_index("gid")
    allp = []
    for f in fams:
        bm = BASE_MODEL[f]
        B = base_probs(f)
        for year in years:
            Bt = B[B.year == year]
            te = Fi.loc[Bt.gid.to_numpy()].reset_index()
            keep = pd.DataFrame({"gid": Bt.gid.to_numpy(), "family": f, "year": year, "y": Bt.y.to_numpy(),
                                 "comp": te.comp.to_numpy()})
            for k in LINES[f]:
                keep[f"base_p{k}"] = Bt[f"{bm}_p{k}"].to_numpy()
            TR = train_rows(F, f, year)
            for kind in kinds:
                t = time.time()
                pred, _ = fit_layer(TR, f, kind, seed=year)
                ps, mu = pred(te)
                for k in LINES[f]:
                    keep[f"{kind}_p{k}"] = ps[k]
                if mu is not None:
                    keep[f"{kind}_mean"] = mu
                print(f, year, kind, len(TR), round(time.time() - t, 1), "s", flush=True)
            allp.append(keep)
    P = pd.concat(allp, ignore_index=True)
    return P


def summary(P, years, kinds):
    rows = []
    for f, D in P.groupby("family"):
        D = D[D.year.isin(years)]
        for kind in ("base",) + tuple(kinds):
            if f"{kind}_p{LINES[f][0]}" not in D:
                continue
            L = np.mean([ll(D[f"{kind}_p{k}"], (D.y > k).astype(float)).mean() for k in LINES[f]])
            Bs = np.mean([((D[f"{kind}_p{k}"] - (D.y > k)) ** 2).mean() for k in LINES[f]])
            rows.append(dict(family=f, variant=kind, n=len(D), logloss=L, brier=Bs))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "frame":
        frame()
    elif cmd == "dev":
        kinds = tuple(sys.argv[2].split(",")) if len(sys.argv) > 2 else KINDS
        fams = tuple(sys.argv[3].split(",")) if len(sys.argv) > 3 else ("ft", "fh", "corners")
        P = run_variants(kinds, years=range(2016, 2027), fams=fams)
        tag = "_".join(kinds) + "__" + "_".join(fams)
        P.to_parquet(PRIV / f"probs_{tag}.parquet", index=False)
        print(summary(P, DEV, kinds).to_string())


# ============================================================================== frozen layer: walk-forward + export
def layer_columns(F, f, s, day, ents):
    """Design matrix (DataFrame) of the GLM layer for every frame row, the online offsets recomputed with settings s,
    and the final online states (for the export)."""
    th, ta, cc, nt, nc = ents
    y, m = F["y_" + f].to_numpy(float), F["mbase_" + f].to_numpy(float)
    g = GBAR[f]
    (oc,), (ncn,), stc = online([cc], day, y, m, nc, s["tau_c"], s["k_c"], g)
    (oh, oa), (nh, na), stt = online([th, ta], day, y, m, nt, s["tau_t"], s["k_t"], g)
    X = {"lm1": np.log(F["m1_" + f].to_numpy(float)), "lm2": np.log(F["m2_" + f].to_numpy(float)), "co": oc}
    if s["team"] == "sum":
        X["to"] = oh + oa
    elif s["team"] == "sep":
        X["toh"], X["toa"] = oh, oa
    if s.get("nint"):
        X["co_n"] = oc * np.log1p(ncn) / 6
        if "to" in X:
            X["to_n"] = X["to"] * np.log1p(np.minimum(nh, na)) / 4
    std = None
    if s.get("disp"):
        r0 = {"ft": 60.0, "fh": 1e9, "corners": 100.0}[f]
        ok = np.isfinite(y) & np.isfinite(m)
        (dv,), _, std = online([cc], day, np.where(ok, (y - m) ** 2, np.nan), np.where(ok, m + m ** 2 / r0, np.nan),
                               nc, s["tau_c"], 100.0, g)
        X["disp"] = dv
    if s.get("cross"):
        for g2 in ("ft", "fh", "corners"):
            if g2 != f:
                a2, b2 = F["m2_" + g2].to_numpy(float), F["m1_" + g2].to_numpy(float)
                X["x" + g2] = np.log(np.where(np.isfinite(a2), a2, b2))
    return pd.DataFrame(X), dict(comp=stc, team=stt, disp=std)


def walk(settings_path=None):
    """Walk-forward GLM layer with the frozen settings: per year 2016-2026 fitted on Y-6..Y-1; the final fit
    (2021-2026) for the export. Writes private probs and the per-year fits."""
    S = json.loads(Path(settings_path or (RES / "improve_frozen.json")).read_text())["settings"]
    cols = ["gid", "date", "comp", "kh", "ka", "ngh", "nga", "cngh", "cnga"] + \
        [f"{a}_{f}" for a in ("y", "m1", "m2", "mbase") for f in ("ft", "fh", "corners")]
    F = pd.read_parquet(PRIV / "frame.parquet", columns=cols)
    day = F.date.values.astype("datetime64[D]").astype(np.int64)
    teams = pd.Index(sorted(set(F.kh) | set(F.ka)))
    comps = pd.Index(sorted(F.comp.unique()))
    ents = (teams.get_indexer(F.kh), teams.get_indexer(F.ka), comps.get_indexer(F.comp), len(teams), len(comps))
    yr = F.date.dt.year.to_numpy()
    gid2row = pd.Series(np.arange(len(F)), index=F.gid.to_numpy())
    fits, allp, states = {}, [], {}
    for f in ("ft", "fh", "corners"):
        s = S[f]
        X, st = layer_columns(F, f, s, day, ents)
        states[f] = st
        y = F["y_" + f].to_numpy(float)
        okr = np.isfinite(y) & np.isfinite(X.lm1.to_numpy()) & np.isfinite(X.lm2.to_numpy()) & \
            (F.ngh >= 3).to_numpy() & (F.nga >= 3).to_numpy()
        if f == "corners":
            okr &= (F.cngh >= 3).to_numpy() & (F.cnga >= 3).to_numpy()
        B = base_probs(f)
        fits[f] = {}
        for Y in range(2016, 2028):
            tr = okr & (yr >= Y - WIN) & (yr < Y)
            b = poisson_glm(X[tr], y[tr])
            mu_tr = glm_predict(b, X[tr])
            r, platt = calib(mu_tr, y[tr], f)
            fits[f][str(Y)] = dict(b=[float(v) for v in b], cols=list(X.columns), r=float(r),
                                   platt={str(k): list(v) for k, v in platt.items()}, n_train=int(tr.sum()),
                                   train_years=f"{Y - WIN}-{Y - 1}")
            if Y <= 2026:
                Bt = B[B.year == Y]
                rows = gid2row.loc[Bt.gid.to_numpy()].to_numpy()
                mu = glm_predict(b, X.iloc[rows])
                ps = apply_cal(mu, r, platt, f)
                keep = pd.DataFrame({"gid": Bt.gid.to_numpy(), "family": f, "year": Y, "y": Bt.y.to_numpy(),
                                     "comp": F.comp.to_numpy()[rows], "base_mean": Bt[f"{BASE_MODEL[f]}_mean"].to_numpy(),
                                     "imp_mean": mu})
                for k in LINES[f]:
                    keep[f"base_p{k}"] = Bt[f"{BASE_MODEL[f]}_p{k}"].to_numpy()
                    keep[f"imp_p{k}"] = ps[k]
                allp.append(keep)
            print("walk", f, Y, int(tr.sum()), flush=True)
    P = pd.concat(allp, ignore_index=True)
    P.to_parquet(PRIV / "improved_probs.parquet", index=False)
    (PRIV / "fits.json").write_text(json.dumps(fits))
    return F, teams, comps, day, states, fits, S


def export():
    """Committed parameters: params/layer.json (settings + per-year and final fits) and params/online_state.csv.gz
    (competition and team states as of the data end, 15 Dec 2026)."""
    import gzip
    F, teams, comps, day, states, fits, S = walk()
    out = HERE / "params"
    out.mkdir(exist_ok=True)
    last_day = int(day.max())
    rows = []
    active = set(F.kh[F.date >= "2016-01-01"]) | set(F.ka[F.date >= "2016-01-01"])
    for f in ("ft", "fh", "corners"):
        for kind, names in (("comp", comps), ("team", teams), ("disp", comps)):
            st = states[f].get(kind)
            if st is None:
                continue
            for i in np.flatnonzero(st["sn"] > 0):
                if kind == "team" and names[i] not in active:
                    continue
                rows.append((f, kind, names[i], round(float(st["sy"][i]), 4), round(float(st["sm"][i]), 4),
                             round(float(st["sn"][i]), 4), int(st["last"][i])))
    with gzip.open(out / "online_state.csv.gz", "wt", newline="") as fh:
        fh.write("family,kind,key,sy,sm,sn,last\n")
        for r in rows:
            fh.write(",".join('"' + str(v).replace('"', '""') + '"' if isinstance(v, str) else str(v) for v in r) + "\n")
    fr = json.loads((RES / "improve_frozen.json").read_text())
    meta = dict(settings=S, feature_groups=fr.get("feature_groups", {}), gbar=GBAR, win=WIN, state_day=last_day, state_date=str(F.date.max().date()),
                fits=fits, note="walk-forward GLM layer on the base model's means; fit 'Y' uses years Y-6..Y-1 only; "
                                "'2027' is the deployed fit (2021 to 15 Dec 2026). No price is used anywhere.")
    (out / "layer.json").write_text(json.dumps(meta))
    print("exported", len(rows), "state rows", flush=True)


if __name__ == "__main__" and sys.argv[1] == "export":
    export()
