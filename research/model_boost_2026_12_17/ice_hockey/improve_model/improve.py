#!/usr/bin/env python3
"""Ice hockey improvement round, MODEL agent (18 December 2026): development runs.

Protocol: every choice is made on development years (walk-forward predictions for 2016-2022); the test years
2023-01-01..2026-12-15 are touched once, by validate_improved.py, with the frozen choice. Rating tuning uses the
regulation-goal Poisson likelihood of 2013-2022 games (development only).

Subcommands (OMP_NUM_THREADS=1, at most 2 processes):
  repro           rate2 + apply_cal2 with v4 settings reproduce the stored v4 fold predictions
  tune            rating dynamics: season-start gain (k_early, n_early), NHL xG weight wx and shot-attempt weight ws
  walk NAME       walk-forward 2013-2026 for a variant (refit each 1 January on the 4 previous years);
                  NAME in v4, ext, hier, exthier, tuned_<base>; private output walk_<NAME>.pkl
  dev             development comparison (2016-2022) of every walked variant, with and without the rolling post-
                  calibration, against v4 -> results/improve_dev.csv
Private outputs: ~/sports_private_data/model_boost_2026_12_17/ice_hockey/improve_model/
"""
from __future__ import annotations

import json
import os
import pickle
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
for _p in (SPORT, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import imodel as IM  # noqa: E402
import model as M  # noqa: E402
import validate as V  # noqa: E402

PRIV0 = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/ice_hockey")
PRIV = os.path.join(PRIV0, "improve_model")
RES = os.path.join(HERE, "results")
os.makedirs(PRIV, exist_ok=True)
os.makedirs(RES, exist_ok=True)
KM = V.KM
KT = V.KT
WALK_YEARS = range(2013, 2027)
DEV = (2016, 2022)
TEST = ("2023-01-01", "2026-12-15")
FAMILIES = {"WINNER": ("m", [-0.5]), "HANDICAP": ("m", [-2.5, -1.5, 1.5, 2.5]), "PUCKLINE_1.5": ("m", [-1.5, 1.5]),
            "TOTAL": ("t", [3.5, 4.5, 5.5, 6.5, 7.5])}
SEED = 20261218
LOG = []


def log_tried(kind, name, detail):
    LOG.append(dict(kind=kind, name=name, detail=detail, at=time.strftime("%H:%M:%S")))
    p = os.path.join(RES, "improve_tried.csv")
    old = pd.read_csv(p) if os.path.exists(p) else pd.DataFrame()
    pd.concat([old, pd.DataFrame(LOG[-1:])]).to_csv(p, index=False)


def load():
    d = V.load()
    return d


def rater_params(name="v4"):
    p = json.load(open(os.path.join(PRIV0, "rater_params.json")))
    if name != "v4":
        tp = os.path.join(HERE, "params", "rater_tuned.json")
        p = json.load(open(tp))
    return p


# ------------------------------------------------------------------ repro
def cmd_repro():
    d = load()
    p = rater_params()
    t0 = time.time()
    f1 = M.rate(d, p)
    f2 = IM.rate2(d, p)
    print("rate", round(time.time() - t0, 1), "s; max |lh diff|", float(np.max(np.abs(f1["lh"] - f2["lh"]))),
          "max |mu diff|", float(np.max(np.abs(f1["mu"] - f2["mu"]))))
    X = M.rest_features(f2, d.stage.to_numpy())
    cals = pickle.load(open(os.path.join(PRIV0, "walk_cals.pkl"), "rb"))["cals"]
    fp = pd.read_csv(os.path.join(PRIV0, "fold_predictions.csv.gz"), usecols=["b_m-0.5", "b_m1.5", "b_t5.5"])
    yr = d.year.to_numpy()
    comps = d.comp.to_numpy()
    mx = 0.0
    for y in (2016, 2020, 2026):
        ix = np.where(yr == y)[0]
        pm, pt, _ = IM.apply_cal2(cals[y], comps[ix], f2["lh"][ix], f2["la"][ix], X[ix], f2["mu"][ix])
        for col, v in (("b_m-0.5", M.p_margin_gt(pm, -0.5)), ("b_m1.5", M.p_margin_gt(pm, 1.5)), ("b_t5.5", M.p_total_gt(pt, 5.5))):
            mx = max(mx, float(np.nanmax(np.abs(v - fp[col].to_numpy()[ix]))))
    # cal_fit2 with v4 settings equals v4's cal_fit
    c1 = V.cal_fit(d, f1, X, 2019)
    c2 = IM.cal_fit2(d, f2, X, 2019)
    dth = max(float(np.max(np.abs(np.asarray(c1[k]["theta"]) - np.asarray(c2[k]["theta"])))) for k in c1)
    print("max |p diff| vs stored v4 fold predictions:", mx, "; max |theta diff| cal_fit vs cal_fit2:", dth)
    json.dump(dict(max_p_diff=mx, max_theta_diff=dth), open(os.path.join(RES, "improve_repro.json"), "w"), indent=1)


# ------------------------------------------------------------------ tuning of rating dynamics (development only)
TUNE = (2013, 2022)


def cmd_tune():
    d = load()
    yr = d.year.to_numpy()
    rh, ra = d.reg_h.to_numpy(float), d.reg_a.to_numpy(float)
    mask = (yr >= TUNE[0]) & (yr <= TUNE[1])
    pools = np.array([M.pool_of(c) for c in d.comp.to_numpy()])
    base = rater_params()

    def score(p):
        f = IM.rate2(d, p)
        v = M.pois_loglik(f["lh"], f["la"], rh, ra)
        return v

    v0 = score(base)
    s0 = float(v0[mask].mean())
    print("v4 tune ll", s0, flush=True)
    rows = [dict(stage="v4", param="", value="", ll=s0)]
    best = json.loads(json.dumps(base))
    bs = s0
    # 1. global season-start gain
    for ne in (5, 10, 20):
        for ke in (0.25, 0.5, 1.0, 1.5, 2.0):
            p = dict(best, k_early=ke, n_early=ne)
            s = float(score(p)[mask].mean())
            rows.append(dict(stage="global", param=f"k_early,n_early", value=f"{ke},{ne}", ll=s))
            log_tried("rater", f"k_early={ke},n_early={ne}", f"ll {s:.6f} vs {bs:.6f}")
            if s > bs + 1e-6:
                best, bs = p, s
    print("after global", bs, best.get("k_early"), best.get("n_early"), flush=True)
    # 2. per pool (pools with >= 1500 tuning games): k_early only; the NHL also wx and ws
    tp, cnts = np.unique(pools[mask], return_counts=True)
    big = [pl for pl, c in zip(tp, cnts) if c >= 1500]
    per = json.loads(json.dumps(best.get("per_pool", {})))

    def pool_scores(pp_):
        v = score(dict(best, per_pool=pp_))
        return {pl: float(v[mask & (pools == pl)].mean()) for pl in big}

    cur = pool_scores(per)
    for ke in (0.0, 0.25, 0.5, 1.0, 1.5, 2.0, 3.0):
        trial = {pl: dict(per.get(pl, {}), k_early=ke) for pl in big}
        sc = pool_scores({**per, **trial})
        for pl in big:
            log_tried("rater", f"{pl} k_early={ke}", f"ll {sc[pl]:.6f} vs {cur[pl]:.6f}")
            if sc[pl] > cur[pl] + 1e-6:
                per.setdefault(pl, {})["k_early"] = ke
                cur[pl] = sc[pl]
    nhl = mask & (pools == "NHL")
    for wx in (0.0, 0.1, 0.25, 0.4, 0.5, 0.6, 0.75):
        for ws in (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6):
            if wx + ws > 1:
                continue
            pp_ = {**per, "NHL": dict(per.get("NHL", {}), wx=wx, ws=ws)}
            s = float(score(dict(best, per_pool=pp_))[nhl].mean())
            log_tried("rater", f"NHL wx={wx},ws={ws}", f"ll {s:.6f} vs {cur['NHL']:.6f}")
            rows.append(dict(stage="NHL", param="wx,ws", value=f"{wx},{ws}", ll=s))
            if s > cur["NHL"] + 1e-6:
                per = pp_
                cur["NHL"] = s
    for kk in (0.004, 0.005, 0.007, 0.008, 0.01):  # the NHL gain again, now that the update target is less noisy
        pp_ = {**per, "NHL": dict(per.get("NHL", {}), k=kk)}
        s = float(score(dict(best, per_pool=pp_))[nhl].mean())
        log_tried("rater", f"NHL k={kk}", f"ll {s:.6f} vs {cur['NHL']:.6f}")
        rows.append(dict(stage="NHL", param="k", value=f"{kk}", ll=s))
        if s > cur["NHL"] + 1e-6:
            per = pp_
            cur["NHL"] = s
    best["per_pool"] = per
    fin = float(score(best)[mask].mean())
    rows.append(dict(stage="final", param="", value=json.dumps({k: v for k, v in best.items() if k != "per_pool"}), ll=fin))
    print("final", fin, "vs v4", s0, json.dumps(per), flush=True)
    # development-only gain by pool, and the same quantity on 2016-2022 rows only
    v1 = score(best)
    for pl in sorted(set(pools)):
        for lab, a, b in (("tune 2013-2022", 2013, 2022),):
            s = mask & (pools == pl)
            if s.sum():
                rows.append(dict(stage="by_pool", param=pl, value=lab, ll=float((v1[s] - v0[s]).mean())))
    pd.DataFrame(rows).to_csv(os.path.join(RES, "improve_tune.csv"), index=False)
    os.makedirs(os.path.join(HERE, "params"), exist_ok=True)
    json.dump(best, open(os.path.join(HERE, "params", "rater_tuned.json"), "w"), indent=1)


# ------------------------------------------------------------------ walk-forward of a variant
VARIANTS = {"v4": dict(rater="v4", ext=False, hier=False), "ext": dict(rater="v4", ext=True, hier=False),
            "hier": dict(rater="v4", ext=False, hier=True), "exthier": dict(rater="v4", ext=True, hier=True),
            "hier500": dict(rater="v4", ext=False, hier=True, lam=500.0),
            "hiersmall": dict(rater="v4", ext=False, hier=True, small=True)}
_SH = {}


def _variant(name):
    if name in VARIANTS:
        return VARIANTS[name]
    if name.startswith("tuned_"):
        return dict(VARIANTS[name[6:]], rater="tuned")
    raise KeyError(name)


def _worker(y):
    d, f, X, v = _SH["x"]
    if v["ext"] is False and v["hier"] is False:
        return y, V.cal_fit(d, f, X, y)
    lam = v.get("lam", 1500.0)
    return y, IM.cal_fit2(d, f, X, y, ext=v["ext"], hier=v["hier"], lam_grid=lam, lam_glm=lam, small_only=v.get("small", False))


def walk(name, d=None):
    v = _variant(name)
    d = load() if d is None else d
    p = rater_params(v["rater"])
    f = IM.rate2(d, p)
    X = M.rest_features(f, d.stage.to_numpy())
    yr = d.year.to_numpy()
    comps = d.comp.to_numpy()
    ys = [y for y in WALK_YEARS if (yr == y).any()]
    t0 = time.time()
    if name == "v4":
        cached = pickle.load(open(os.path.join(PRIV0, "walk_cals.pkl"), "rb"))
        assert cached["key"] == V._cal_cache_key(d, p)
        cals = cached["cals"]
    else:
        _SH["x"] = (d, f, X, v)
        import multiprocessing as mp
        with mp.get_context("fork").Pool(2) as pool:
            cals = dict(pool.map(_worker, ys))
    n = len(d)
    PMF = np.full((n, 2 * M.G - 1), np.nan, np.float32)
    PTF = np.full((n, 2 * M.G), np.nan, np.float32)
    RT = np.full(n, np.nan, np.float32)
    for y in ys:
        ix = np.where(yr == y)[0]
        pm, pt, pr = IM.apply_cal2(cals[y], comps[ix], f["lh"][ix], f["la"][ix], X[ix], f["mu"][ix])
        PMF[ix], PTF[ix] = pm, pt
        RT[ix] = np.trace(pr, axis1=1, axis2=2)
    out = dict(name=name, variant=v, PMF=PMF, PTF=PTF, RT=RT, cals=cals, rater=p)
    pickle.dump(out, open(os.path.join(PRIV, f"walk_{name}.pkl"), "wb"))
    print("walk", name, round(time.time() - t0), "s", flush=True)
    log_tried("walk", name, json.dumps(v))
    return out


def load_walk(name):
    return pickle.load(open(os.path.join(PRIV, f"walk_{name}.pkl"), "rb"))


# ------------------------------------------------------------------ events, post-calibration, metrics
def gt_matrix(PMF, PTF):
    """P(margin > k) for k = -12.5..11.5 step 1 (25 values incl. the trivial ends) and P(total > k), k=-0.5..24.5."""
    cm = np.cumsum(PMF[:, ::-1], axis=1)[:, ::-1]  # P(m >= j) for j=-12..12
    ct = np.cumsum(PTF[:, ::-1], axis=1)[:, ::-1]  # P(t >= j) for j=0..25
    return cm, ct


def ev_m(PMF, k):
    return M.p_margin_gt(PMF.astype(float), k)


def ev_t(PTF, k):
    return M.p_total_gt(PTF.astype(float), k)


def events(W):
    PMF, PTF = W["PMF"], W["PTF"]
    out = {}
    for k in KM:
        out[("m", k)] = ev_m(PMF, k)
    for k in KT:
        out[("t", k)] = ev_t(PTF, k)
    return out


PLATT_RIDGE = 200.0
PLATT_YEARS = 4


def rolling_platt(d, E, years=range(2016, 2027), group="comp"):
    """For each year y and each competition (or competition pool), fit one map per family (margin events, total
    events) on the out-of-time predictions of years [y-4, y) and apply it to year y. Returns (E2, maps)."""
    yr = d.year.to_numpy()
    grp = d.comp.to_numpy()
    u = (d.hg - d.ag).to_numpy(float)
    v = (d.hg + d.ag).to_numpy(float)
    E2 = {k: np.array(val, float) for k, val in E.items()}
    maps = {}
    for y in years:
        tr_y = (yr >= y - PLATT_YEARS) & (yr < y)
        te_y = yr == y
        for c in np.unique(grp[te_y]):
            tr = tr_y & (grp == c) & np.isfinite(E[("m", -0.5)])
            te = te_y & (grp == c)
            for fam, ks, tgt in (("m", KM, u), ("t", KT, v)):
                if tr.sum() < 300:
                    continue
                P = np.column_stack([E[(fam, k)][tr] for k in ks])
                Y = (tgt[tr][:, None] > ks[None, :]).astype(float)
                w = IM.platt_fit(P, Y, ridge=PLATT_RIDGE)
                maps[(y, c, fam)] = w
                for k in ks:
                    E2[(fam, k)][te] = IM.platt_apply_cdf(E[(fam, k)][te], w)
    return E2, maps


def ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def fam_loss(d, E, sel):
    """Per-game mean log loss and Brier of each family on rows sel."""
    u = (d.hg - d.ag).to_numpy(float)[sel]
    v = (d.hg + d.ag).to_numpy(float)[sel]
    out = {}
    for fam, (kind, ks) in FAMILIES.items():
        tgt = u if kind == "m" else v
        L = np.mean([ll(E[(kind, k)][sel], (tgt > k).astype(float)) for k in ks], axis=0)
        B = np.mean([(E[(kind, k)][sel] - (tgt > k)) ** 2 for k in ks], axis=0)
        out[fam] = (L, B)
    L = np.mean([ll(E[(kind, k)][sel], ((u if kind == "m" else v) > k).astype(float))
                 for kind, ks in (("m", KM), ("t", KT)) for k in ks], axis=0)
    out["ALL11"] = (L, L * np.nan)
    return out


def boot(diff, rng, B=4000):
    diff = np.asarray(diff, float)
    n = len(diff)
    out = np.empty(B)
    step = max(1, 4_000_000 // max(n, 1))
    for s in range(0, B, step):
        k = min(step, B - s)
        out[s:s + k] = diff[rng.integers(0, n, size=(k, n))].mean(axis=1)
    return float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5)), B * n


def cmd_dev(names):
    d = load()
    rng = np.random.default_rng(SEED)
    yr = d.year.to_numpy()
    comps = d.comp.to_numpy()
    W0 = load_walk("v4")
    E0 = events(W0)
    dev = (yr >= DEV[0]) & (yr <= DEV[1]) & np.isfinite(E0[("m", -0.5)])
    cands = {}
    for nm in names:
        E = events(load_walk(nm))
        cands[nm] = E
        E2, _ = rolling_platt(d, E, years=range(DEV[0], DEV[1] + 1))
        cands[nm + "+platt"] = E2
    rows = []
    draws = 0
    groups = [("ALL", None), ("NHL", "NHL"), ("AHL", "AHL"), ("KHL", "KHL"), ("Europe+other", "EU")]
    for nm, E in cands.items():
        for gname, g in groups:
            s = dev & np.isfinite(E[("m", -0.5)])
            if g == "EU":
                s &= ~np.isin(comps, ["NHL", "AHL", "KHL"])
            elif g:
                s &= comps == g
            A = fam_loss(d, E, s)
            R = fam_loss(d, E0, s)
            for fam in list(FAMILIES) + ["ALL11"]:
                dl = A[fam][0] - R[fam][0]
                lo, hi, dr = boot(dl, rng)
                draws += dr
                rows.append(dict(period="dev 2016-2022", candidate=nm, reference="v4", group=gname, family=fam,
                                 games=int(s.sum()), ll_cand=float(A[fam][0].mean()), ll_ref=float(R[fam][0].mean()),
                                 ll_diff=float(dl.mean()), lo=lo, hi=hi,
                                 brier_diff=float(np.nanmean(A[fam][1] - R[fam][1])) if fam != "ALL11" else np.nan))
        log_tried("dev-eval", nm, "dev 2016-2022 vs v4")
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(RES, "improve_dev.csv"), index=False)
    with pd.option_context("display.width", 220, "display.max_rows", 500):
        print(out[out.family.isin(["WINNER", "HANDICAP", "TOTAL", "ALL11"])][
            ["candidate", "group", "family", "games", "ll_diff", "lo", "hi"]].to_string())
    _sim("dev", draws)


def _sim(stage, n):
    p = os.path.join(RES, "improve_simulation.json")
    s = json.load(open(p)) if os.path.exists(p) else {}
    s[stage] = dict(game_bootstrap_draws=int(n), at=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()))
    s["draws"] = int(sum(v["game_bootstrap_draws"] for k, v in s.items() if isinstance(v, dict)))
    json.dump(s, open(p, "w"), indent=1)


# ------------------------------------------------------------------ NHL market lines (SBR development; prices never fitted here except
# where the market round's own pieces are refitted on development years: the totals recalibration and OPENBL)
def _mk():
    os.environ.setdefault("MARKET_NB", "20000")
    sys.path.insert(0, os.path.join(SPORT, "market"))
    import market as MK
    return MK


def market_frame(W, g=None):
    """market games table with the model columns m_* recomputed from walk W at the market's own lines."""
    MK = _mk()
    if g is None:
        g = pd.read_pickle(os.path.join(PRIV0, "market", "games.pkl")).drop_duplicates(["source", "row"]).reset_index(drop=True)
    B = pickle.load(open(os.path.join(PRIV0, "edge", "tables", "base_inputs.pkl"), "rb"))
    gi = B["nhl"].gi.to_numpy()[g.row.to_numpy().astype(int)]
    pm, pt = W["PMF"][gi].astype(float), W["PTF"][gi].astype(float)
    g = g.copy()
    s = g.pl_h.to_numpy(float)
    g["m_ml"] = M.p_margin_gt(pm, np.zeros(len(g)))
    sz = np.where(np.isfinite(s), s, -1.5)
    g["m_pl"] = np.where(np.isfinite(s), M.p_margin_gt(pm, -sz), np.nan)
    for lab, col in (("tot", "tc"), ("tot_o", "to")):
        L = g[col].to_numpy(float)
        Lz = np.where(np.isfinite(L), L, 5.5)
        pov, peq = M.p_total_gt(pt, Lz), M.p_total_eq(pt, Lz)
        g[f"m_{lab}"] = np.where(np.isfinite(L), pov / np.clip(1 - peq, 1e-9, None), np.nan)
        g[f"m_{lab}_push"] = np.where(np.isfinite(L), peq, np.nan)
    return g


def market_dev(names):
    """Development (SBR 2018-2022 inner walk, as the market round): the no-price NHL pieces and the WATCH rule with
    each walk's model in place of v4."""
    MK = _mk()
    rng = np.random.default_rng(SEED + 5)
    g0 = pd.read_pickle(os.path.join(PRIV0, "market", "games.pkl")).drop_duplicates(["source", "row"]).reset_index(drop=True)
    gd0 = MK.dev_rows(g0)
    mg = json.load(open(os.path.join(PRIV0, "market", "frozen.json")))["margins"]
    rows, store = [], {}
    for nm in ["v4"] + [x for x in names if x != "v4"]:
        gd = market_frame(load_walk(nm), gd0)
        for mk in ("ML", "PL", "TOT"):
            gm = MK.valid_rows(gd, mk)
            yr = gm.year.to_numpy()
            y = gm[MK.market_cols(mk)[2]].to_numpy(float)
            raw = gm[MK.market_cols(mk)[1]].to_numpy(float)
            rec = np.full(len(gm), np.nan)
            for yy in MK.INNER_YEARS:
                tr, te = yr < yy, yr == yy
                rec[te] = MK.Fitted("MODEL", mk).fit(gm[tr]).predict(gm[te])
            ins = np.isin(yr, MK.INNER_YEARS)
            store[(nm, mk)] = (gm.row.to_numpy()[ins], y[ins], raw[ins], rec[ins])
        for mk in ("ML", "TOT"):
            go = MK.open_valid(gd, mk)
            yr = go.year.to_numpy()
            yc = "y_ml" if mk == "ML" else "y_tot_o"
            pr = np.full(len(go), np.nan)
            for yy in MK.INNER_YEARS:
                tr, te = yr < yy, yr == yy
                w = MK.fit_logit(MK.open_design(go[tr], mk, "OPENBL"), go[tr][yc].to_numpy(float))
                pr[te] = MK.sig(np.column_stack([np.ones(te.sum()), MK.open_design(go[te], mk, "OPENBL")]) @ w)
            ins = np.isin(yr, MK.INNER_YEARS) & np.isfinite(go.q_ml_o if mk == "ML" else go.q_tot_o).to_numpy()
            y = go[yc].to_numpy(float)[ins]
            store[(nm, mk + "_OPEN")] = (go.row.to_numpy()[ins], y, pr[ins], pr[ins])
            if mk == "TOT":
                gi_ = go[ins]
                da, db, _ = MK.open_prices(gi_, mk, mg)
                ca, cb = MK.open_clv(gi_, mk)
                a, b = MK.residual_rule_masks(pr[ins], da, db, 0.0)
                bt = MK.bets_from(gi_, mk, a, b, da, db, y, clv=np.where(a, ca, cb))
                rows.append(dict(kind="WATCH rule (OPENBL EV>=0 at the opening total), SBR real opening prices",
                                 model=nm, period="dev inner walk 2018-2022", **MK.summarise(bt, rng, "WATCH")))
        log_tried("market-dev", nm, "NHL no-price pieces + WATCH rule, SBR 2018-2022 inner walk")
    out = []
    for (nm, mk), (rw, y, raw, rec) in store.items():
        if nm == "v4":
            continue
        rw0, y0, raw0, rec0 = store[("v4", mk)]
        assert (rw0 == rw).all()
        for lab, a_, b_ in (("raw", raw, raw0), ("recalibrated (MODEL, inner walk)", rec, rec0)):
            dl = ll(a_, y) - ll(b_, y)
            lo, hi, _ = boot(dl, rng, 20000)
            out.append(dict(kind=f"NHL {mk} at the SBR line, {lab}", model=nm, period="dev inner walk 2018-2022",
                            games=len(y), ll_cand=float(ll(a_, y).mean()), ll_v4=float(ll(b_, y).mean()),
                            ll_diff=float(dl.mean()), lo=lo, hi=hi))
    R = pd.concat([pd.DataFrame(out), pd.DataFrame(rows)], ignore_index=True)
    R.to_csv(os.path.join(RES, "improve_market_dev.csv"), index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(R.to_string())


# ------------------------------------------------------------------ export of the frozen variant for base_improved.py
STATE_DATE = "2026-12-15"


def _cal_json(cal):
    return {k: dict(gh=[round(float(x), 6) for x in v["gh"]], ga=[round(float(x), 6) for x in v["ga"]],
                    theta=[round(float(x), 6) for x in v["theta"]], beta=[round(float(x), 6) for x in v["beta"]],
                    n=int(v["n"])) for k, v in cal.items()}


def cmd_export():
    import csv
    fr = json.load(open(os.path.join(RES, "improve_frozen.json")))
    name = fr["variant"]
    v = _variant(name)
    d = load()
    dd = d[d.date <= STATE_DATE].reset_index(drop=True)
    p = rater_params(v["rater"])
    f, st = IM.rate2(dd, p, return_state=True)
    X = M.rest_features(f, dd.stage.to_numpy())
    W = load_walk(name)
    cals = {str(y): _cal_json(W["cals"][y]) for y in range(2016, 2027)}
    lam = v.get("lam", 1500.0)
    if v["ext"] is False and v["hier"] is False:
        c27 = V.cal_fit(dd, f, X, 2027)
    else:
        c27 = IM.cal_fit2(dd, f, X, 2027, ext=v["ext"], hier=v["hier"], lam_grid=lam, lam_glm=lam,
                          small_only=v.get("small", False))
    cals["2027"] = _cal_json(c27)
    state_day = int(pd.Timestamp(STATE_DATE).timestamp() // 86400)
    m = dd.year >= 2020
    P = dict(version="ice_hockey improved 2026-12-18 (" + name + ")", state_date=STATE_DATE, state_day=state_day,
             rater=p, cal=cals, platt={}, generic_team_rate=float(np.exp(np.mean(np.log((dd.reg_h[m] + dd.reg_a[m]).clip(lower=0.5) / 2)))),
             generic_home=float(np.median(list(st["home"].values()))), rows_used=int(len(dd)), last_result_date=str(dd.date.max()),
             market=fr.get("market_params", {}))
    os.makedirs(os.path.join(HERE, "params"), exist_ok=True)
    json.dump(P, open(os.path.join(HERE, "params", "improved_params.json"), "w"), indent=0)
    with open(os.path.join(HERE, "params", "state_improved.csv"), "w", newline="", encoding="utf8") as fh:
        w = csv.writer(fh)
        w.writerow(["pool", "team", "att", "dfn", "ewt", "ewm", "last_day", "last_date", "n", "since"])
        for k in sorted(st["att"]):
            pl, tm = k.split("|", 1)
            if st["last"][k] is not None and state_day - st["last"][k] > 3 * 365:
                continue
            ld = st["last"][k]
            w.writerow([pl, tm, round(st["att"][k], 5), round(st["dfn"][k], 5), round(st["ewt"][k], 4), round(st["ewm"][k], 4),
                        ld, str(pd.Timestamp(ld * 86400, unit="s").date()) if ld is not None else "", st["cnt"][k], st["since"][k]])
    with open(os.path.join(HERE, "params", "pools_improved.csv"), "w", newline="", encoding="utf8") as fh:
        w = csv.writer(fh)
        w.writerow(["pool", "mu", "home", "first_day", "games", "mbar"])
        for pl in sorted(st["mu"]):
            w.writerow([pl, round(st["mu"][pl], 6), round(st["home"][pl], 6), st["pool_first"][pl], st["npl"][pl],
                        round(st["mbar"][pl], 6)])
    print("exported", name, len(dd), "rows; last", dd.date.max())


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "repro"
    if cmd == "repro":
        cmd_repro()
    elif cmd == "tune":
        cmd_tune()
    elif cmd == "walk":
        for nm in sys.argv[2:]:
            walk(nm)
    elif cmd == "dev":
        cmd_dev(sys.argv[2:])
    elif cmd == "export":
        cmd_export()
    elif cmd == "mdev":
        market_dev(sys.argv[2:])
