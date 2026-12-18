"""Walk-forward search, calibration, Monte Carlo and book-line test for the basketball boost.

python validate.py tune      # rating hyper-parameters per class, chosen on seasons ending before 2016 only
python validate.py fit       # features, yearly-refit GBM + baseline ridge, out-of-time predictions (private)
python validate.py eval      # metrics, calibration, Monte Carlo, results/*.csv, results/simulation.json
python validate.py book      # book-line test against BOOK_LINES.csv (final exam, never tuned on)
python validate.py export    # committed params/ (ratings as of 15 Dec 2026, GBM trees, residual banks)
"""
from __future__ import annotations

import itertools
import json
import math
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model as M  # noqa: E402

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball"
TAB = PRIV / "tables"
RES = HERE / "results"
PAR = HERE / "params"
BOOK = Path("/tmp/claude-0/s/040641852826/scratchpad/book_lines/BOOK_LINES.csv")
TEST_YEARS = range(2012, 2027)
REPORT_YEARS = range(2016, 2027)
SEED = 20261217


def load():
    d = pd.read_parquet(TAB / "games.parquet")
    d["day"] = pd.to_datetime(d.date).map(lambda t: t.toordinal()).astype(int)
    d["season"] = d.season.astype(int)
    d["kl"] = d.competition.map(M.klass)
    return d.sort_values(["day", "competition", "game_id"]).reset_index(drop=True)


def box_dict(d):
    b = pd.read_parquet(TAB / "team_box.parquet")
    tov = b["total_turnovers"].fillna(b.get("turnovers")) if "total_turnovers" in b else b["turnovers"]
    poss = b.field_goals_attempted - b.offensive_rebounds + tov + 0.44 * b.free_throws_attempted
    three = b.three_point_field_goals_attempted / b.field_goals_attempted.replace(0, np.nan)
    b = pd.DataFrame({"game_id": b.game_id, "team_id": b.team_id, "poss": poss, "three": three})
    b = b.loc[(b.poss > 40) & (b.poss < 140)].drop_duplicates(["game_id", "team_id"])
    s = d.loc[d.game_id.str.startswith("espn:"), ["game_id", "home", "away", "home_id", "away_id"]]
    out = {}
    for side in ("home", "away"):
        m = s.merge(b, left_on=["game_id", side + "_id"], right_on=["game_id", "team_id"])
        for g, t, p, th in zip(m.game_id, m[side], m.poss, m.three):
            out[(g, t)] = (float(p), float(th))
    return out


# ------------------------------------------------------------------------------------------- tuning
def score_pass(d, params, lo, hi):
    ph, pa, _, _ = M.run(d, params, collect=False)
    m = (d.date >= lo) & (d.date < hi)
    em = ((d.hs - d.as_) - (ph - pa))[m]
    et = ((d.hs + d.as_) - (ph + pa))[m]
    return float((em ** 2).mean()), float((et ** 2).mean()), int(m.sum())


def tune():
    d = load()
    best = {}
    log = []
    for kl in ("nba", "wnba", "ncaa", "other"):
        sub = d.loc[d.kl.eq(kl) & (d.date < "2016-01-01")].reset_index(drop=True)
        lo = "2008-07-01" if kl != "other" else "2012-07-01"
        p0 = M.DEFAULTS[kl] if not (PAR / "rating_params.json").exists() else params()[kl]
        cur = M.Params(**p0.as_dict())
        mm, mt, n = score_pass(sub, {**M.DEFAULTS, kl: cur}, lo, "2016-01-01")
        vm, vt = mm, mt
        obj = mm / vm + mt / vt
        grid = {"k0": [0.6, 0.8, 1.25, 1.6], "kmin": [0.6, 0.8, 1.25, 1.5], "nh": [0.5, 2.0], "carry": [-0.15, -0.08, 0.08],
                "clip": [0.6, 1.6], "a_mu": [0.25, 4.0], "a_h": [0.25, 4.0], "newc": [0.3, 3.0], "h0": [-1.0, 1.0]}
        for sweep in range(3):
            for name, mults in grid.items():
                for f in mults:
                    trial = M.Params(**cur.as_dict())
                    v = getattr(trial, name)
                    setattr(trial, name, min(0.98, max(0.0, v + f)) if name == "carry" else (v + f if name == "h0" else v * f))
                    a, b, _ = score_pass(sub, {**M.DEFAULTS, kl: trial}, lo, "2016-01-01")
                    o = a / vm + b / vt
                    log.append({"class": kl, "sweep": sweep, "param": name, "value": getattr(trial, name),
                                "mse_margin": a, "mse_total": b, "objective": o})
                    if o < obj - 1e-5:
                        obj, cur = o, trial
                        print(kl, name, getattr(trial, name), round(a, 2), round(b, 2), round(o, 4), flush=True)
        best[kl] = cur.as_dict()
        print(kl, "games", n, "best", best[kl], flush=True)
    RES.mkdir(exist_ok=True)
    pd.DataFrame(log).to_csv(RES / "tuning_log.csv", index=False)
    (PAR / "rating_params.json").write_text(json.dumps(best, indent=1))


def params():
    p = json.loads((PAR / "rating_params.json").read_text())
    return {k: M.Params(**v) for k, v in p.items()}


# ------------------------------------------------------------------------------------------- fit
VARIANTS = {"fast": 2.5, "slow": 0.4}
EXTRA = ["rm_fast", "rt_fast", "rm_slow", "rt_slow"]


def scaled(p, f):
    out = {}
    for k, v in p.items():
        q = M.Params(**v.as_dict())
        q.k0, q.kmin = v.k0 * f, v.kmin * f
        out[k] = q
    return out


def passes():
    """All sequential passes, cached: main rater + context, fast/slow raters, baseline design."""
    f = TAB / "passes.npz"
    d = load()
    if f.exists():
        z = np.load(f)
        return d, z["X"], z["xb"], z["okb"]
    box = box_dict(d)
    p = params()
    ph, pa, X, rater = M.run(d, p, box=box)
    ext = []
    for name, fac in VARIANTS.items():
        a, b, _, _ = M.run(d, scaled(p, fac), collect=False)
        ext += [a - b, a + b]
    X = np.column_stack([X, *ext])
    xb, okb = M.baseline_features(d)
    np.savez_compressed(f, X=X, xb=xb, okb=okb)
    return d, X, xb, okb


GBM = dict(max_iter=300, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=200, l2_regularization=1.0)


def fit(tag="main", cols=None, years=TEST_YEARS, gbm=None):
    from sklearn.ensemble import HistGradientBoostingRegressor
    t0 = time.time()
    d, X, xb, okb = passes()
    names = M.CTX + EXTRA
    cols = cols or names
    ix = [names.index(c) for c in cols]
    ym = (d.hs - d.as_).to_numpy(float)
    yt = (d.hs + d.as_).to_numpy(float)
    rm, rt = X[:, 0], X[:, 1]
    known = d.day.to_numpy() + 1
    year = d.date.str[:4].astype(int).to_numpy()
    ok = (X[:, 13] >= 1) & (X[:, 14] >= 1) & (X[:, 23] >= 50)
    pred = {k: np.full(len(d), np.nan) for k in ("base_m", "base_t", "rate_m", "rate_t", "gbm_m", "gbm_t")}
    pred["rate_m"][:] = rm
    pred["rate_t"][:] = rt
    for y in years:
        cut = date(y, 1, 1).toordinal()
        test = year == y
        tr = (known <= cut) & ok & (year >= y - 12)
        trb = (known <= cut) & okb
        if test.sum() == 0:
            continue
        mb = M.ridge_fit(xb[trb], np.column_stack([ym[trb], yt[trb]]))
        pb = M.ridge_predict(mb, xb[test])
        pred["base_m"][test], pred["base_t"][test] = pb[:, 0], pb[:, 1]
        for tgt, yy, r in (("gbm_m", ym, rm), ("gbm_t", yt, rt)):
            g = HistGradientBoostingRegressor(**(gbm or GBM), random_state=SEED)
            g.fit(X[tr][:, ix], yy[tr] - r[tr])
            pred[tgt][test] = r[test] + g.predict(X[test][:, ix])
        print(tag, y, int(test.sum()), int(tr.sum()), round(time.time() - t0), "s", flush=True)
    out = d[["date", "competition", "home", "away", "hs", "as_", "neutral", "stage", "kl", "season", "game_id"]].copy()
    for k, v in pred.items():
        out[k] = v
    out["ok"] = ok
    out["okb"] = okb
    for k, name in enumerate(names):
        out["x_" + name] = X[:, k]
    out.to_parquet(TAB / f"oot_{tag}.parquet", index=False)
    print("done", round(time.time() - t0), "s")
    return out


# ------------------------------------------------------------------------------------------- distributions
EDGES = [0, 3, 6, 11, 21]
SHRINK = 300.0


def sigma_tables(o, mcol, tcol, before_year, span=6):
    """Per-competition residual sd (shrunk to class), uncertainty multipliers and standardised residual banks,
    using only out-of-time residuals from the `span` years before `before_year`."""
    yr = o.date.str[:4].astype(int)
    h = o.loc[(yr < before_year) & (yr >= before_year - span) & o[mcol].notna() & o.ok]
    rm = (h.hs - h.as_) - h[mcol]
    rt = (h.hs + h.as_) - h[tcol]
    cls, comp = {}, {}
    for kl, ix in h.groupby("kl").groups.items():
        cls[kl] = (float(np.sqrt((rm[ix] ** 2).mean())), float(np.sqrt((rt[ix] ** 2).mean())))
    for c, ix in h.groupby("competition").groups.items():
        kl = M.klass(c)
        n = len(ix)
        vm = (n * (rm[ix] ** 2).mean() + SHRINK * cls[kl][0] ** 2) / (n + SHRINK)
        vt = (n * (rt[ix] ** 2).mean() + SHRINK * cls[kl][1] ** 2) / (n + SHRINK)
        comp[c] = (float(np.sqrt(vm)), float(np.sqrt(vt)))
    nmin = np.minimum(h.x_n_h.fillna(0), h.x_n_a.fillna(0)).to_numpy()
    b = np.searchsorted(EDGES, nmin, side="right") - 1
    sm = np.array([comp[c][0] for c in h.competition])
    st = np.array([comp[c][1] for c in h.competition])
    mult, bank = {}, {}
    for kl in cls:
        k = (h.kl == kl).to_numpy()
        mult[kl] = []
        for e in range(len(EDGES)):
            q = k & (b == e)
            if q.sum() >= 200:
                mult[kl].append((float(np.sqrt(((rm.to_numpy()[q] / sm[q]) ** 2).mean())),
                                 float(np.sqrt(((rt.to_numpy()[q] / st[q]) ** 2).mean()))))
            else:
                mult[kl].append((1.0, 1.0))
        fm = np.array([mult[kl][e][0] for e in b[k]])
        ft = np.array([mult[kl][e][1] for e in b[k]])
        zm = rm.to_numpy()[k] / (sm[k] * fm)
        zt = rt.to_numpy()[k] / (st[k] * ft)
        bank[kl] = (zm, zt)
    return {"class": cls, "comp": comp, "mult": mult, "edges": EDGES}, bank


def game_sigma(tab, o):
    sm = np.array([tab["comp"].get(c, tab["class"].get(M.klass(c), (12.0, 18.0)))[0] for c in o.competition])
    st = np.array([tab["comp"].get(c, tab["class"].get(M.klass(c), (12.0, 18.0)))[1] for c in o.competition])
    nmin = np.minimum(o.x_n_h.fillna(0), o.x_n_a.fillna(0)).to_numpy()
    b = np.searchsorted(EDGES, nmin, side="right") - 1
    fm = np.array([tab["mult"].get(k, [(1, 1)] * 5)[e][0] for k, e in zip(o.kl, b)])
    ft = np.array([tab["mult"].get(k, [(1, 1)] * 5)[e][1] for k, e in zip(o.kl, b)])
    return sm * fm, st * ft


def p_over_bank(mu, sd, zs, k):
    """P(round(mu + sd z) > k) for half lines, z from sorted bank zs (exact empirical CDF)."""
    z = (k - mu) / sd
    return 1 - np.searchsorted(zs, z, side="right") / len(zs)


def norm_sf(x):
    from scipy.special import ndtr
    return 1 - ndtr(x)


def thresholds(o, comp_mu):
    km = np.array([-9.5, -5.5, -2.5, 0.0, 2.5, 5.5, 9.5])
    tot = np.round(comp_mu)[:, None] + np.array([-10, -5, 0, 5, 10])[None, :] + 0.5
    return km, tot


def scores(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean()), float(((p - y) ** 2).mean())


def evaluate(tag="ext", draws=1024):
    from scipy.special import ndtr
    rng = np.random.default_rng(SEED)
    o = pd.read_parquet(TAB / f"oot_{tag}.parquet")
    o = o.loc[o.ok & o.okb & o.base_m.notna() & o.gbm_m.notna()].reset_index(drop=True)
    yr = o.date.str[:4].astype(int).to_numpy()
    ym = (o.hs - o.as_).to_numpy(float)
    yt = (o.hs + o.as_).to_numpy(float)
    recs, calib, mc_rows = [], [], []
    total_draws = 0
    probs = {k: [] for k in ("idx", "fam", "k", "y", "p_new", "p_base", "p_mc", "kind")}
    for y in REPORT_YEARS:
        t = yr == y
        if not t.any():
            continue
        g = o.loc[t]
        tab_n, bank_n = sigma_tables(o.assign(ok=True), "gbm_m", "gbm_t", y)
        tab_b, _ = sigma_tables(o.assign(ok=True, x_n_h=99, x_n_a=99), "base_m", "base_t", y)
        sm, st = game_sigma(tab_n, g)
        bm = np.array([tab_b["comp"].get(c, tab_b["class"].get(M.klass(c), (12.0, 18.0)))[0] for c in g.competition])
        bt = np.array([tab_b["comp"].get(c, tab_b["class"].get(M.klass(c), (12.0, 18.0)))[1] for c in g.competition])
        km, kt = thresholds(g, g.x_comp_mu.to_numpy() * 2)
        mu_m, mu_t = g.gbm_m.to_numpy(), g.gbm_t.to_numpy()
        b_m, b_t = g.base_m.to_numpy(), g.base_t.to_numpy()
        # pseudo-lines: the baseline's own rounded mean + 0.5 (book lines sit near an expectation)
        pl_m = np.floor(b_m) + 0.5
        pl_t = np.floor(b_t) + 0.5
        idx = np.flatnonzero(t)
        kls = g.kl.to_numpy()
        # Monte Carlo: draws per game from the class bank of joint standardised residuals
        p_mc_m = np.zeros((len(g), len(km) + 1))
        p_mc_t = np.zeros((len(g), kt.shape[1] + 1))
        for kl in np.unique(kls):
            q = np.flatnonzero(kls == kl)
            zm_b, zt_b = bank_n.get(kl, bank_n["ncaa"])
            for s0 in range(0, len(q), 2000):
                qq = q[s0:s0 + 2000]
                pick = rng.integers(0, len(zm_b), size=(len(qq), draws))
                sim_m = np.rint(mu_m[qq, None] + sm[qq, None] * zm_b[pick])
                sim_t = np.rint(mu_t[qq, None] + st[qq, None] * zt_b[pick])
                total_draws += sim_m.size
                for j, k in enumerate(km):
                    p_mc_m[qq, j] = (sim_m > k).mean(1) if k != 0 else ((sim_m > 0).mean(1) + 0.5 * (sim_m == 0).mean(1))
                p_mc_m[qq, -1] = (sim_m > pl_m[qq, None]).mean(1)
                for j in range(kt.shape[1]):
                    p_mc_t[qq, j] = (sim_t > kt[qq, j][:, None]).mean(1)
                p_mc_t[qq, -1] = (sim_t > pl_t[qq, None]).mean(1)
        for fam, mu, sd, bmu, bsd, ks, yy, pl, pmc in (
                ("margin", mu_m, sm, b_m, bm, np.broadcast_to(km, (len(g), len(km))), ym[t], pl_m, p_mc_m),
                ("total", mu_t, st, b_t, bt, kt, yt[t], pl_t, p_mc_t)):
            allk = np.column_stack([ks, pl])
            for j in range(allk.shape[1]):
                k = allk[:, j]
                pn = np.array([p_over_bank(mu[i], sd[i], np.sort(bank_n.get(kls[i], bank_n["ncaa"])[0 if fam == "margin" else 1]), k[i])
                               for i in range(0)]) if False else None
                zs = {kl: np.sort(bank_n.get(kl, bank_n["ncaa"])[0 if fam == "margin" else 1]) for kl in np.unique(kls)}
                pn = np.empty(len(g))
                for kl, zz in zs.items():
                    q = kls == kl
                    pn[q] = p_over_bank(mu[q], sd[q], zz, k[q])
                pb = norm_sf((k - bmu) / bsd)
                outcome = (yy > k).astype(float)
                kind = "pseudo_line" if j == allk.shape[1] - 1 else "grid"
                for arr, v in zip(("idx", "fam", "k", "y", "p_new", "p_base", "p_mc", "kind"),
                                  (idx, [fam] * len(g), k, outcome, pn, pb, pmc[:, j], [kind] * len(g))):
                    probs[arr].append(np.asarray(v))
        print("eval", y, len(g), total_draws, flush=True)
    P = pd.DataFrame({k: np.concatenate(v) for k, v in probs.items()})
    P["year"] = yr[P.idx]
    P["kl"] = o.kl.to_numpy()[P.idx]
    P["competition"] = o.competition.to_numpy()[P.idx]
    P.to_parquet(TAB / f"probs_{tag}.parquet", index=False)
    # point metrics on the same games
    rows = []
    g = o.loc[(yr >= REPORT_YEARS[0])]
    for keys, h in [(("all", "all"), g)] + [(("class", k), v) for k, v in g.groupby("kl")] + \
            [(("competition", k), v) for k, v in g.groupby("competition") if len(v) >= 300]:
        r = {"level": keys[0], "group": keys[1], "games": len(h)}
        for mname in ("base", "rate", "gbm"):
            em = (h.hs - h.as_) - h[mname + "_m"]
            et = (h.hs + h.as_) - h[mname + "_t"]
            r.update({f"{mname}_margin_mae": em.abs().mean(), f"{mname}_margin_rmse": np.sqrt((em ** 2).mean()),
                      f"{mname}_total_mae": et.abs().mean(), f"{mname}_total_rmse": np.sqrt((et ** 2).mean())})
        rows.append(r)
    pts = pd.DataFrame(rows)
    pts.to_csv(RES / "point_metrics.csv", index=False, float_format="%.4f")
    by_year = []
    for y, h in g.groupby(g.date.str[:4]):
        r = {"year": y, "games": len(h)}
        for mname in ("base", "gbm"):
            r[mname + "_margin_mae"] = ((h.hs - h.as_) - h[mname + "_m"]).abs().mean()
            r[mname + "_total_mae"] = ((h.hs + h.as_) - h[mname + "_t"]).abs().mean()
        by_year.append(r)
    pd.DataFrame(by_year).to_csv(RES / "point_metrics_by_year.csv", index=False, float_format="%.4f")
    # probability metrics
    prow = []
    for keys, h in [(("all", fam, kind), v) for (fam, kind), v in P.groupby(["fam", "kind"])] + \
            [(("class:" + kl, fam, kind), v) for (kl, fam, kind), v in P.groupby(["kl", "fam", "kind"])]:
        ln, bn = scores(h.p_new.to_numpy(), h.y.to_numpy())
        lb, bb = scores(h.p_base.to_numpy(), h.y.to_numpy())
        lm, bm_ = scores(h.p_mc.to_numpy(), h.y.to_numpy())
        prow.append({"group": keys[0], "family": keys[1], "thresholds": keys[2], "n": len(h), "logloss_new": ln,
                     "logloss_base": lb, "logloss_new_mc": lm, "brier_new": bn, "brier_base": bb, "brier_new_mc": bm_})
    pd.DataFrame(prow).to_csv(RES / "prob_metrics.csv", index=False, float_format="%.5f")
    # calibration deciles
    cal = []
    for (fam, kind), h in P.groupby(["fam", "kind"]):
        for mname in ("p_new", "p_base"):
            dec = np.minimum((h[mname] * 10).astype(int), 9)
            for d_, v in h.groupby(dec):
                cal.append({"family": fam, "thresholds": kind, "model": mname, "decile": int(d_), "n": len(v),
                            "mean_p": v[mname].mean(), "observed": v.y.mean()})
    pd.DataFrame(cal).to_csv(RES / "calibration.csv", index=False, float_format="%.4f")
    sim = {"draws": int(total_draws), "draws_per_game": draws, "games": int(len(o.loc[yr >= REPORT_YEARS[0]])),
           "method": "joint standardised out-of-time residual bootstrap per class, scaled by game sigma, rounded"}
    (RES / "simulation.json").write_text(json.dumps(sim, indent=1))
    print(pts.head(6).round(3).to_string())
    print(pd.DataFrame(prow).head(8).round(4).to_string())
    return sim


# ------------------------------------------------------------------------------------------- export
GENERIC_COMP = [80.0, 3.5, 0, 12.0, 18.0]
SNAP = "2025-07-01"


def tree_json(g, X):
    trees = []
    for pr in g._predictors:
        nd = pr[0].nodes
        trees.append([nd["feature_idx"].tolist(), nd["num_threshold"].tolist(),
                      nd["missing_go_to_left"].astype(int).tolist(), nd["left"].tolist(), nd["right"].tolist(),
                      nd["is_leaf"].astype(int).tolist(), np.round(nd["value"], 7).tolist()])
    base = float(np.ravel(g._baseline_prediction)[0])
    import predict as P
    chk = [P._tree_predict(trees, base, list(x)) for x in X[:50]]
    np.testing.assert_allclose(chk, g.predict(X[:50]), atol=1e-4)
    return {"trees": trees, "base": base}


def rater_json(r):
    return {"teams": r.teams, "comps": r.comps, "newc": r.newc}


def ctx_json(ctx):
    def f(v):
        return None if v != v else round(float(v), 4)
    return {f"{p}|{t}": [int(c["last"]), [int(x) for x in c["recent"]], int(c["road"]), round(float(c["form"]), 4),
                         f(c["pace"]), f(c["three"])] for (p, t), c in ctx.items()}


def full_state(d, box, p):
    _, _, _, main, ctx, _ = M.run(d, p, box=box, probes=[])
    fast = M.run(d, scaled(p, VARIANTS["fast"]), collect=False)[3]
    slow = M.run(d, scaled(p, VARIANTS["slow"]), collect=False)[3]
    return {"main": rater_json(main), "fast": rater_json(fast), "slow": rater_json(slow), "ctx": ctx_json(ctx),
            "last_date": d.date.max()}


def export(tag="ext"):
    import gzip
    from sklearn.ensemble import HistGradientBoostingRegressor
    d, X, xb, okb = passes()
    names = M.CTX + EXTRA
    p = params()
    box = box_dict(d)
    ym = (d.hs - d.as_).to_numpy(float)
    yt = (d.hs + d.as_).to_numpy(float)
    known = d.day.to_numpy() + 1
    year = d.date.str[:4].astype(int).to_numpy()
    ok = (X[:, 13] >= 1) & (X[:, 14] >= 1) & (X[:, 23] >= 50)
    gbm = {}
    for which, cut_s in (("y2026", "2026-01-01"), ("final", "2026-12-16")):
        cut = date.fromisoformat(cut_s).toordinal()
        y0 = int(cut_s[:4]) - 12
        tr = (known <= cut) & ok & (year >= y0)
        gbm[which] = {}
        for tgt, yy, r in (("margin", ym, X[:, 0]), ("total", yt, X[:, 1])):
            import pickle
            pk = TAB / f"gbm_{which}_{tgt}.pkl"   # private cache of the fitted object (never committed)
            if pk.exists():
                g = pickle.loads(pk.read_bytes())
            else:
                g = HistGradientBoostingRegressor(**GBM, random_state=SEED).fit(X[tr], yy[tr] - r[tr])
                pk.write_bytes(pickle.dumps(g))
            gbm[which][tgt] = tree_json(g, X[tr][-200:])
        print("gbm", which, int(tr.sum()), flush=True)
    o = pd.read_parquet(TAB / f"oot_{tag}.parquet")
    o = o.loc[o.ok & o.gbm_m.notna()]
    sig, bank = {}, {}
    for which, by in (("y2026", 2026), ("final", 2027)):
        tab, bk = sigma_tables(o.assign(ok=True), "gbm_m", "gbm_t", by)
        sig[which] = tab
        bank[which] = {kl: {"m": np.round(np.quantile(zm, np.linspace(0, 1, 1001)), 4).tolist(),
                            "t": np.round(np.quantile(zt, np.linspace(0, 1, 1001)), 4).tolist(), "n": int(len(zm))}
                       for kl, (zm, zt) in bk.items()}
    models = {"rating_params": {k: v.as_dict() for k, v in p.items()}, "features": names, "gbm": gbm,
              "sigma": sig, "bank": bank, "generic_comp": GENERIC_COMP, "variants": VARIANTS}
    PAR.mkdir(exist_ok=True)
    (PAR / "models.json.gz").write_bytes(gzip.compress(json.dumps(models, separators=(",", ":")).encode(), mtime=0))
    fin = full_state(d, box, p)
    (PAR / "state_final.json.gz").write_bytes(gzip.compress(json.dumps(fin, separators=(",", ":"), default=lambda v: v.item()).encode(), mtime=0))
    old = d.loc[d.date < SNAP].reset_index(drop=True)
    snap = full_state(old, box, p)
    (PAR / "state_snapshot.json.gz").write_bytes(gzip.compress(json.dumps(snap, separators=(",", ":"), default=lambda v: v.item()).encode(), mtime=0))
    rec = d.loc[d.date >= SNAP, ["date", "competition", "home", "away", "hs", "as_", "neutral", "stage", "season",
                                 "game_id"]].copy()
    for side in ("home", "away"):
        v = [box.get((g, t)) for g, t in zip(rec.game_id, rec[side])]
        rec[side + "_poss"] = [round(x[0], 3) if x else "" for x in v]
        rec[side + "_three"] = [round(x[1], 4) if x else "" for x in v]
    rec.to_csv(PAR / "recent_games.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    # ratings table as of 15 Dec 2026 (human readable)
    rows = []
    for pool, tp in fin["main"]["teams"].items():
        cs = fin["main"]["comps"].get(pool, [np.nan, np.nan])
        for t, v in tp.items():
            if v[4] >= date(2025, 7, 1).toordinal():
                rows.append({"pool": pool, "team": t, "offence": round(v[0], 2), "defence": round(v[1], 2),
                             "net": round(v[0] + v[1], 2), "games_season": v[2],
                             "last_game": date.fromordinal(v[4]).isoformat()})
    pd.DataFrame(rows).sort_values(["pool", "net"], ascending=[True, False]).to_csv(
        PAR / "team_ratings_2026-12-15.csv", index=False)
    for f in PAR.iterdir():
        print(f.name, f.stat().st_size)


# ------------------------------------------------------------------------------------------- book-line test
def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)


def book(tag="ext", boot=100000):
    import predict as P
    if not BOOK.exists():
        print("BOOK_LINES.csv not present")
        return
    b = pd.read_csv(BOOK)
    b = b.loc[b.sport.eq("Basketball") & b.family.isin(["TOTAL", "HANDICAP", "WINNER"]) & b.period.eq("FULL_GAME")
              & b.result.isin(["WIN", "LOSS", "PUSH"])].copy()
    d, X, xb, okb = passes()
    p = params()
    box = box_dict(d)
    models = json.loads(__import__("gzip").decompress((PAR / "models.json.gz").read_bytes()))
    fin = json.loads(__import__("gzip").decompress((PAR / "state_final.json.gz").read_bytes()))
    known = {c.split("/", 1)[1].lower(): c for c in fin["main"]["comps"]}
    games = b[["date", "competition", "home", "away", "neutral"]].drop_duplicates().reset_index(drop=True)
    probes, info = [], []
    for g in games.itertuples(index=False):
        comp = known.get(str(g.competition).lower()) or P.competition_of(str(g.competition))
        if comp is None:
            comp = "Basketball/__generic__"
        pool = M.pool_of(comp)
        day = date.fromisoformat(g.date).toordinal()
        h, wh = P.resolve(str(g.home), pool, fin["main"]["teams"], day)
        a, wa = P.resolve(str(g.away), pool, fin["main"]["teams"], day)
        info.append({"comp": comp, "home_m": h, "away_m": a, "why": f"{wh}; {wa}"})
        probes.append({"day": day, "competition": comp, "home": h or "__unknown_home__",
                       "away": a or "__unknown_away__", "neutral": bool(g.neutral == 1),
                       "season": P.season_of(comp, date.fromisoformat(g.date)), "stage": "REG",
                       "month": int(g.date[5:7])})

    def run_with(params_, collect):
        rr = M.ScoreRater(params_)
        rr.comps["Basketball/__generic__"] = list(GENERIC_COMP)
        return M.run(d, params_, box=box if collect else None, probes=probes, rater=rr)[5]

    main = run_with(p, True)
    fast = run_with(scaled(p, VARIANTS["fast"]), False)
    slow = run_with(scaled(p, VARIANTS["slow"]), False)
    gm, sg, bk = models["gbm"]["y2026"], models["sigma"]["y2026"], models["bank"]["y2026"]
    dist = []
    for q, (pr, inf) in enumerate(zip(probes, info)):
        row = list(main[q][2]) + [fast[q][0] - fast[q][1], fast[q][0] + fast[q][1],
                                  slow[q][0] - slow[q][1], slow[q][0] + slow[q][1]]
        mu_m = row[0] + P._tree_predict(gm["margin"]["trees"], gm["margin"]["base"], row)
        mu_t = row[1] + P._tree_predict(gm["total"]["trees"], gm["total"]["base"], row)
        comp = pr["competition"]
        kl = M.klass(comp)
        sm, st = sg["comp"].get(comp, sg["class"][kl])
        nmin = min(np.nan_to_num(row[11]), np.nan_to_num(row[12]))
        e = sum(nmin >= x for x in sg["edges"]) - 1
        fm, ft = sg["mult"][kl][max(e, 0)]
        if inf["home_m"] is None or inf["away_m"] is None:
            fm, ft = fm * 1.25, ft * 1.15
        dist.append({"mu_m": mu_m, "mu_t": mu_t, "sd_m": sm * fm, "sd_t": st * ft, "kl": kl, **inf,
                     "rating_m": row[0], "rating_t": row[1]})
    games = pd.concat([games, pd.DataFrame(dist)], axis=1)
    b = b.merge(games, on=["date", "competition", "home", "away", "neutral"], how="left")
    ps, pushes = [], []
    for r in b.itertuples(index=False):
        line = float(r.line) if r.family != "WINNER" else 0.0
        if r.family == "TOTAL":
            over, push = P.prob_over(r.mu_t, r.sd_t, bk[r.kl]["t"], line)
            pv = over if r.side == "OVER" else 1 - over - push
        else:
            k = -line if r.side == "HOME" else line
            over, push = P.prob_over(r.mu_m, r.sd_m, bk[r.kl]["m"], k)
            pv = over if r.side == "HOME" else 1 - over - push
        ps.append(pv / max(1 - push, 1e-9))
        pushes.append(push)
    b["p"] = ps
    b["p_push"] = pushes
    b["known_teams"] = b.home_m.notna() & b.away_m.notna() & ~b.comp.eq("Basketball/__generic__")
    keep = ["card_id", "date", "competition", "comp", "home", "away", "home_m", "away_m", "family", "side", "line",
            "result", "synthetic_side", "p", "p_push", "mu_m", "sd_m", "mu_t", "sd_t", "known_teams"]
    b[keep].to_csv(RES / "book_line_predictions.csv", index=False, float_format="%.4f")
    dec = b.loc[b.result.isin(["WIN", "LOSS"])].copy()
    dec["y"] = dec.result.eq("WIN").astype(float)
    rng = np.random.default_rng(SEED)
    out = []
    for label, h in [("all", dec), ("known teams and competition", dec.loc[dec.known_teams])] + \
            [("family " + f, v) for f, v in dec.groupby("family")] + \
            [("class " + k, v) for k, v in dec.groupby("kl")]:
        if not len(h):
            continue
        brier = float(((h.p - h.y) ** 2).mean())
        r = {"subset": label, "rows": len(h), "brier": brier, "brier_coin": 0.25}
        for thr in (0.0, 0.03, 0.05, 0.08):
            s = h.loc[(h.p - 0.5) > thr] if thr > 0 else h.loc[h.p > 0.5]
            k, n = int(s.y.sum()), len(s)
            lo, hi = wilson(k, n)
            r[f"n_{thr}"] = n
            r[f"hit_{thr}"] = k / n if n else np.nan
            r[f"lo_{thr}"], r[f"hi_{thr}"] = lo, hi
        # cluster bootstrap over games of the p>0.5 hit rate, and a permutation null (shuffled probabilities)
        s = h.loc[h.p > 0.5]
        if len(s) >= 5:
            keys = s.date + "|" + s.home
            uk, inv = np.unique(keys, return_inverse=True)
            ys = np.bincount(inv, weights=s.y.to_numpy(), minlength=len(uk))
            ns = np.bincount(inv, minlength=len(uk))
            pick = rng.integers(0, len(uk), size=(boot, len(uk)))
            hb = ys[pick].sum(1) / ns[pick].sum(1)
            r["boot_lo"], r["boot_hi"] = np.quantile(hb, [0.025, 0.975])
            r["boot_p_above_breakeven"] = float((hb > 0.5238).mean())
            perm = np.empty(min(boot, 20000))
            pv, yv = h.p.to_numpy(), h.y.to_numpy()
            for i in range(len(perm)):
                pp = rng.permutation(pv)
                perm[i] = yv[pp > 0.5].mean()
            r["perm_p_value"] = float((perm >= s.y.mean()).mean())
        out.append(r)
    res = pd.DataFrame(out)
    res.to_csv(RES / "book_line_test.csv", index=False, float_format="%.4f")
    sim = json.loads((RES / "simulation.json").read_text()) if (RES / "simulation.json").exists() else {}
    sim["book_bootstrap_resamples"] = boot
    (RES / "simulation.json").write_text(json.dumps(sim, indent=1))
    pd.set_option("display.width", 250)
    print(res.round(4).to_string())


if __name__ == "__main__":
    {"tune": tune, "fit": fit, "eval": evaluate, "export": export, "book": book}[sys.argv[1]](*sys.argv[2:])
