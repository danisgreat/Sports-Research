"""Measured value of the new information blocks (DATA improvement round, 18 Dec 2026). No network.

    python value.py cfb_qb      college starting-QB block as a stage-4 residual ridge on top of the 17 Dec model (v1)
    python value.py nfl_inj     NFL injury-report block on top of the edge round's v2close (QB + weather + travel)

Protocol (same as the edge round's stage 4): for test year Y the ridge is fitted on out-of-time residuals of years
2014..Y-1 (4-year half-life); the ridge penalty, and whether to use the block at all, are chosen on the development
years 2016-2022 only, by MAE. The test years 2023-2026 (to 15 Dec 2026) are scored once. The stage-3 distributions
(scale, key-number weights) are the v1 fits, unchanged. Differences carry game-bootstrap 95% intervals (2,000 draws).
Writes results/value_<block>.csv and results/value_<block>_alpha_dev.csv.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
PARENT = os.path.dirname(HERE)
sys.path.insert(0, PARENT)
sys.path.insert(0, os.path.join(PARENT, "edge"))
import model as M  # noqa: E402
import experiments as Xp  # noqa: E402
import edge as E  # noqa: E402  (read-only reuse: _ridge, pmfs)
import features as F  # noqa: E402

RES = os.path.join(HERE, "results")
os.makedirs(RES, exist_ok=True)
ALPHAS = (1.0, 10.0, 100.0, 1000.0, 3000.0, 10000.0)
YEARS = range(2016, 2027)
B = 2000


def _design(X, cols_m, cols_t):
    return {"m": X[cols_m].to_numpy(float), "t": X[cols_t].to_numpy(float)}


def walk(d, A, r, grp_mask, alpha, start=2014):
    yr = d.date.str[:4].astype(int).to_numpy()
    adj = np.zeros(len(d))
    coefs = {}
    for Y in YEARS:
        tr = np.where(grp_mask & (yr >= start) & (yr < Y) & np.isfinite(r) & np.isfinite(A).all(1))[0]
        te = np.where(grp_mask & (yr == Y) & np.isfinite(A).all(1))[0]
        if len(tr) < 200 or not len(te):
            continue
        w = 0.5 ** ((Y - 1 - yr[tr]) / 4.0)
        b = E._ridge(A[tr], r[tr], w, alpha)
        adj[te] = A[te] @ b
        coefs[Y] = b.tolist()
    return adj, coefs


def boot_diff(a, b, n=B, seed=7):
    """mean(a - b) and a game-bootstrap 95% interval (a, b per-game losses)."""
    rng = np.random.default_rng(seed)
    dlt = a - b
    idx = rng.integers(0, len(dlt), size=(n, len(dlt)))
    bs = dlt[idx].mean(1)
    return float(dlt.mean()), float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))


def per_game(d, pm, pt, cm, ct, mask):
    """Per-game losses behind Xp.prob_metrics (margin/total log loss averaged over the 5 thresholds, winner Brier)."""
    m = (d.hs - d.as_).to_numpy(float)[mask]
    t = (d.hs + d.as_).to_numpy(float)[mask]
    off = np.array([-7, -3, 0, 3, 7]) + 0.5
    out = {}
    for name, pmf, sup, y, c in (("margin", pm[mask], M.MR, m, cm), ("total", pt[mask], M.TR, t, ct)):
        k = np.floor(c[mask])[:, None] + off
        p = np.clip(M.cdf_probs(pmf.astype(float), sup, k), 1e-6, 1 - 1e-6)
        o = (y[:, None] > k).astype(float)
        out[name + "_logloss"] = -(o * np.log(p) + (1 - o) * np.log(1 - p)).mean(1)
    pw = M.cdf_probs(pm[mask].astype(float), M.MR, np.zeros((mask.sum(), 1)))[:, 0]
    pl = 1 - M.cdf_probs(pm[mask].astype(float), M.MR, -np.ones((mask.sum(), 1)))[:, 0]
    pwin = np.clip(pw / np.maximum(pw + pl, 1e-9), 1e-6, 1 - 1e-6)
    o = (m > 0).astype(float)
    wb = (pwin - o) ** 2
    wb[m == 0] = np.nan
    out["winner_brier"] = wb
    return out


def run_block(tag, d, X, cols, groups, base_tag="v1"):
    """cols: {"m": [...], "t": [...]}; groups: {name: boolean mask over d}."""
    yr = d.date.str[:4].astype(int).to_numpy()
    s2 = pd.read_parquet(os.path.join(M.PRIV, "folds/stage2.parquet"))
    if base_tag == "v1":
        v = np.load(os.path.join(M.PRIV, "folds/new.npz"))
        base = {"m": s2.ens_m.to_numpy(float), "t": s2.ens_t.to_numpy(float)}
    else:
        v = np.load(os.path.join(M.PRIV, "edge", "folds", f"{base_tag}.npz"))
        base = {"m": v["mu_m"].astype(float), "t": v["mu_t"].astype(float)}
    y = {"m": (d.hs - d.as_).to_numpy(float), "t": (d.hs + d.as_).to_numpy(float)}
    dev = (yr >= 2016) & (yr <= 2022)
    A = _design(X, cols["m"], cols["t"])
    adj = {"m": np.zeros(len(d)), "t": np.zeros(len(d))}
    tried, sel = [], {}
    for g, gm in groups.items():
        for kind in ("m", "t"):
            r = y[kind] - base[kind]
            k = dev & gm & np.isfinite(r)
            mae0 = np.abs(r[k]).mean()
            best = (mae0, None, None)
            for a in ALPHAS:
                ad, coefs = walk(d, A[kind], r, gm, a)
                mae = np.abs(r[k] - ad[k]).mean()
                tried.append(dict(block=tag, group=g, kind=kind, alpha=a, dev_games=int(k.sum()), dev_mae_base=mae0,
                                  dev_mae=mae))
                if mae < best[0] - 1e-4:
                    best = (mae, a, (ad, coefs))
            if best[1] is not None:
                sel[f"{g}|{kind}"] = dict(alpha=best[1], coefs={str(Yy): c for Yy, c in best[2][1].items()},
                                          names=cols[kind])
                adj[kind][gm] = best[2][0][gm]
    pd.DataFrame(tried).to_csv(os.path.join(RES, f"value_{tag}_alpha_dev.csv"), index=False)
    json.dump(sel, open(os.path.join(RES, f"value_{tag}_selected.json"), "w"), indent=1)
    rows = np.where(np.isfinite(v["pm"][:, 0]))[0]
    mu_m, mu_t = base["m"] + adj["m"], base["t"] + adj["t"]
    np.savez_compressed(os.path.join(F.PRIV, f"value_{tag}_adj.npz"), adj_m=adj["m"], adj_t=adj["t"])
    pm1, pt1 = E.pmfs(d, mu_m, mu_t, rows)
    pm0, pt0 = v["pm"], v["pt"]
    cm, ct = v["mu_m"], v["mu_t"]  # thresholds centred on the base model for both (same as edge metrics)
    have = np.isfinite(pm0[:, 0]) & np.isfinite(pm1[:, 0])
    out = []
    for period, pk in (("dev 2016-2022", dev), ("test 2023-2026", yr >= 2023)):
        for g, gm in groups.items():
            k = have & pk & gm
            if not k.any():
                continue
            L0 = per_game(d, pm0, pt0, cm, ct, k)
            L1 = per_game(d, pm1, pt1, cm, ct, k)
            L0["margin_mae"] = np.abs(y["m"][k] - v["mu_m"][k])
            L1["margin_mae"] = np.abs(y["m"][k] - mu_m[k])
            L0["total_mae"] = np.abs(y["t"][k] - v["mu_t"][k])
            L1["total_mae"] = np.abs(y["t"][k] - mu_t[k])
            for met in ("margin_mae", "total_mae", "margin_logloss", "total_logloss", "winner_brier"):
                a, b = L1[met], L0[met]
                ok = np.isfinite(a) & np.isfinite(b)
                dm, lo, hi = boot_diff(a[ok], b[ok])
                out.append(dict(block=tag, period=period, group=g, metric=met, games=int(ok.sum()),
                                base=float(b[ok].mean()), with_block=float(a[ok].mean()), diff=dm, lo=lo, hi=hi))
    res = pd.DataFrame(out)
    res.to_csv(os.path.join(RES, f"value_{tag}.csv"), index=False)
    print(res.to_string())
    return res


def cfb_qb():
    d = M.load()
    X = F.college_qb(d)
    for s in ("h", "a"):  # unknown QB -> zeros already; keep known flags as inputs
        pass
    X["chg_diff"] = X.cqb_change_h - X.cqb_change_a
    X["new_diff"] = X.cqb_new_h - X.cqb_new_a
    X["delta_diff"] = X.cqb_delta_h - X.cqb_delta_a
    X["val_diff"] = X.cqb_val_h - X.cqb_val_a
    X["chg_sum"] = X.cqb_change_h + X.cqb_change_a
    X["new_sum"] = X.cqb_new_h + X.cqb_new_a
    X["delta_sum"] = X.cqb_delta_h + X.cqb_delta_a
    X["val_sum"] = X.cqb_val_h + X.cqb_val_a
    X["known_both"] = X.cqb_known_h * X.cqb_known_a
    cols = {"m": ["chg_diff", "new_diff", "delta_diff", "val_diff"],
            "t": ["chg_sum", "new_sum", "delta_sum", "val_sum", "known_both"]}
    groups = {"NCAA FBS": d.comp.eq("NCAA FBS").to_numpy(), "NCAA FCS": d.comp.eq("NCAA FCS").to_numpy()}
    X = X.fillna(0.0)
    return run_block("cfb_qb", d, X, cols, groups)


def nfl_inj():
    d = M.load()
    X = F.nfl_injuries(d).fillna(0.0)
    for c in ("out_off", "out_def", "q_off", "q_def", "out_starters_off", "out_starters_def"):
        X[c + "_diff"] = X[f"inj_{c}_h"] - X[f"inj_{c}_a"]
        X[c + "_sum"] = X[f"inj_{c}_h"] + X[f"inj_{c}_a"]
    cols = {"m": ["out_off_diff", "out_def_diff", "q_off_diff", "q_def_diff"],
            "t": ["out_off_sum", "out_def_sum", "q_off_sum", "q_def_sum"]}
    groups = {"NFL": d.comp.eq("NFL").to_numpy()}
    return run_block("nfl_inj", d, X, cols, groups, base_tag="v2close")


def cfb_absent():
    d = M.load()
    X = F.college_absent(d).fillna(0.0)
    X["share_diff"] = X.cab_absent_share_h - X.cab_absent_share_a
    X["share_sum"] = X.cab_absent_share_h + X.cab_absent_share_a
    X["n_diff"] = X.cab_absent_n_h - X.cab_absent_n_a
    X["n_sum"] = X.cab_absent_n_h + X.cab_absent_n_a
    cols = {"m": ["share_diff", "n_diff"], "t": ["share_sum", "n_sum"]}
    groups = {"NCAA FBS": d.comp.eq("NCAA FBS").to_numpy(), "NCAA FCS": d.comp.eq("NCAA FCS").to_numpy()}
    return run_block("cfb_absent", d, X, cols, groups)


def at_line():
    """Does the closing / opening line already price the new information? For each block with a saved walk-forward
    adjustment (value_<block>_adj.npz), the side outcome at the line (cover / over, pushes dropped) is regressed on the
    adjustment by logistic regression with the line's 0.5 as offset: slope fitted on development years 2016-2022,
    scored once on 2023-2026 (log loss against 0.5; game-bootstrap interval). A slope near 0 = already priced."""
    d = M.load()
    yr = d.date.str[:4].astype(int).to_numpy()
    mk = pd.read_csv(os.path.join(os.path.dirname(F.PRIV), "edge", "market.csv")).set_index("row")
    o = F.openers(d, market=mk.reset_index())
    m = (d.hs - d.as_).to_numpy(float)
    t = (d.hs + d.as_).to_numpy(float)
    out = []
    # the edge round's NFL QB + weather + travel block (v2close minus v1 means) as a further "block"
    v1 = np.load(os.path.join(M.PRIV, "folds/new.npz"))
    v2 = np.load(os.path.join(M.PRIV, "edge", "folds", "v2close.npz"))
    np.savez_compressed(os.path.join(F.PRIV, "value_nfl_v2close_adj.npz"),
                        adj_m=np.nan_to_num(v2["mu_m"] - v1["mu_m"]), adj_t=np.nan_to_num(v2["mu_t"] - v1["mu_t"]))
    for tag, comps in (("cfb_qb", ["NCAA FBS"]), ("nfl_inj", ["NFL"]), ("cfb_absent", ["NCAA FBS"]),
                       ("nfl_v2close", ["NFL"])):
        p = os.path.join(F.PRIV, f"value_{tag}_adj.npz")
        if not os.path.exists(p):
            continue
        z = np.load(p)
        for fam, adj, y, linecol in (("spread", z["adj_m"], m, "spread_home"), ("total", z["adj_t"], t, "total")):
            if not np.any(adj):
                continue
            for when in ("op", "cl"):
                line = o[f"{when}_{linecol}"].to_numpy(float)
                k = d.comp.isin(comps).to_numpy() & np.isfinite(line) & (adj != 0)
                res = (y + line) if fam == "spread" else (y - line)  # > 0: home covers / over
                k &= res != 0
                ob = (res > 0).astype(float)
                x = adj / 10.0
                dev, te = k & (yr >= 2016) & (yr <= 2022), k & (yr >= 2023)
                if dev.sum() < 200 or te.sum() < 100:
                    continue
                b = 0.0
                for _ in range(50):  # Newton steps, slope only (offset 0 = the line's 0.5)
                    pp = 1 / (1 + np.exp(-b * x[dev]))
                    g = ((ob[dev] - pp) * x[dev]).sum()
                    h = (pp * (1 - pp) * x[dev] ** 2).sum() + 1e-9
                    b += g / h
                pt = np.clip(1 / (1 + np.exp(-b * x[te])), 1e-6, 1 - 1e-6)
                ll1 = -(ob[te] * np.log(pt) + (1 - ob[te]) * np.log(1 - pt))
                ll0 = np.full(te.sum(), np.log(2.0))
                dm, lo, hi = boot_diff(ll1, ll0)
                hit = float(((pt > 0.5) == (ob[te] == 1)).mean())
                out.append(dict(block=tag, family=fam, line="opening" if when == "op" else "closing", dev_games=int(dev.sum()),
                                slope_dev=b, test_games=int(te.sum()), test_logloss_vs_half=dm, lo=lo, hi=hi,
                                test_side_hit=hit))
    res = pd.DataFrame(out)
    res.to_csv(os.path.join(RES, "value_at_line.csv"), index=False)
    print(res.to_string())


if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    globals()[sys.argv[1]]()
