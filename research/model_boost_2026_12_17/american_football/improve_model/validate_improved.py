"""Improvement round, American football MODEL agent (18 December 2026): development choice, single test, live params.

    python validate_improved.py dev     -> results/improve_dev.csv, params/frozen_choices.json (choices on <= 2022 only)
    python validate_improved.py test    -> results/improve_compare.csv, results/improve_test_detail.csv (runs ONCE)
    python validate_improved.py export  -> params/improve_params.json (live fits on every game up to 15 Dec 2026)
    python validate_improved.py consistency -> results/improve_consistency.csv (predict_improved replayed as of dates)

What is compared with best/predict_best.py, on the same held-out games and at the lines it serves:

  HANDICAP / TOTAL : p for the side given that the game is decided stays exactly best's (market, or the college totals
                     residual model); what can change is P(push) on whole-number lines. Candidates:
                       P0  best: the score model's pmf evaluated at the line (NFL v2, others v1)
                       P1  line-anchored pmf (anchor.py): Student-t centred on the line, scale by |line| (and total
                           line), key-number weights, fitted on earlier seasons' closing lines and results
                       P2  logistic stack of P0 and P1 (fitted on earlier seasons' out-of-time values)
                     Metric: 3-way log loss / Brier over (side A, push, side B) with best's p(decided) as the side split.
  WINNER, the request also carries the spread (no moneyline Price):
                       W0  best: p_model (the score model)
                       W1  anchored P(win) from the spread (and total) line
                       W2  logistic stack of W0 and W1
  WINNER, no spread and no moneyline Price (e.g. "Chiefs ML / Raiders ML"):
                       R0  best: p_model
                       R1  recalibrated p_model: logit p' = a + b logit p (+ cross-division terms for NCAA FBS),
                           fitted on earlier seasons, per competition
  WINNER with a moneyline Price: best uses the de-margined price; unchanged (nothing new beat it).

Walk-forward everywhere: the fit used for calendar year Y uses only games dated before 1 January Y (closing lines from
2012, score-model forecasts from 2016). Development years scored: 2017-2022. Test years: 2023-01-01..2026-12-15.
Selection rule (pre-declared, development only): in each segment the candidate with the lowest development log loss is
chosen, and it replaces best only if its development mean difference against best is below 0. The test stage reads the
frozen choices and runs once (a marker file in the private folder refuses a second run).
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import time

os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PARENT = os.path.dirname(HERE)
RES = os.path.join(HERE, "results")
PAR = os.path.join(HERE, "params")
for p in (RES, PAR):
    os.makedirs(p, exist_ok=True)
sys.path.insert(0, PARENT)
sys.path.insert(0, HERE)
import model as M  # noqa: E402
import experiments as Xp  # noqa: E402
import anchor as A  # noqa: E402

PRIV = os.path.join(M.PRIV, "improve_model")
os.makedirs(PRIV, exist_ok=True)
SEED = 20261218
DEV_YEARS = range(2017, 2023)
TEST_START, TEST_END = "2023-01-01", "2026-12-15"
FIT_FROM = 2012
STACK_FROM = 2016
DRAWS = {"n": 0}
GRPS = ("NFL", "NCAA")
COMPS = ("NFL", "NFL Preseason", "NCAA FBS", "NCAA FCS", "CFL")
CANDIDATES_TRIED = {"push": ["P1 anchored", "P2 stack"], "winner_spread": ["W1 anchored", "W2 stack"],
                    "winner_noline": ["R1 recalibrated"],
                    "anchored-fit versions": ["v1: shared Nelder-Mead (stuck scale slope, first dev run)",
                                              "v2: explicit initial simplex (used)"]}


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ============================================================================================================ data
def games_table():
    """One row per game with a closing spread and/or total (NFL and college), plus best's own values at those lines."""
    R = pd.read_parquet(os.path.join(M.PRIV, "market", "rows.parquet"))
    R = R[R.grp.isin(GRPS)]
    v1 = dict(np.load(os.path.join(M.PRIV, "folds/new.npz")))
    v2 = dict(np.load(os.path.join(M.PRIV, "edge/folds/v2close.npz")))
    sp = R[R.fam.eq("SP")].set_index("row")
    to = R[R.fam.eq("TO")].set_index("row")
    rows = np.union1d(sp.index.to_numpy(), to.index.to_numpy())
    base = pd.concat([sp, to])
    base = base[~base.index.duplicated()].reindex(rows)
    G = pd.DataFrame(dict(row=rows, grp=base.grp.to_numpy(), comp=base.comp.to_numpy(), date=base.date.to_numpy(),
                          hs=base.hs.to_numpy(float), as_=base.as_.to_numpy(float)))
    G["yr"] = G.date.str[:4].astype(int)
    G["L_sp"] = sp.L.reindex(rows).to_numpy(float)
    G["L_to"] = to.L.reindex(rows).to_numpy(float)
    G["q_sp"] = sp.p_mkt.reindex(rows).to_numpy(float)   # best's p(home covers | decided) = de-margined close, or 0.5
    G["q_to_mkt"] = to.p_mkt.reindex(rows).to_numpy(float)
    G["has_mod"] = np.isfinite(v1["mu_m"][rows])
    # best's push at the line and p_model win probability: NFL v2, college v1
    pp_sp = np.full(len(G), np.nan)
    pp_to = np.full(len(G), np.nan)
    pwin = np.full(len(G), np.nan)
    for i, (r, g, Ls, Lt) in enumerate(zip(G.row, G.grp, G.L_sp, G.L_to)):
        z = v2 if g == "NFL" else v1
        if not np.isfinite(z["mu_m"][r]):
            continue
        pm, pt = z["pm"][r].astype(float), z["pt"][r].astype(float)
        if np.isfinite(Ls):
            pp_sp[i] = pm[np.abs(M.MR + Ls) < 1e-9].sum()
        if np.isfinite(Lt):
            pp_to[i] = pt[np.abs(M.TR - Lt) < 1e-9].sum()
        w, l_ = pm[M.MR > 0].sum(), pm[M.MR < 0].sum()
        pwin[i] = w / (w + l_)
    G["pp_sp_best"], G["pp_to_best"], G["pwin_best"] = pp_sp, pp_to, pwin
    # best's p(over | decided) for college totals is the frozen market-residual model
    VB = _load("af_vb_for_improve", os.path.join(PARENT, "best", "validate_best.py"))
    PRM = json.load(open(os.path.join(PARENT, "market/params/market_params.json")))
    q_to = G.q_to_mkt.to_numpy(float).copy()
    x = to.reindex(rows)
    sel = (G.grp.eq("NCAA") & np.isfinite(G.L_to) & G.has_mod).to_numpy()
    xx = x[sel].reset_index()
    q_to[sel] = VB.apply_fit(PRM["segments"]["NCAA TO"]["fit"], VB.MK.design(xx, "NCAA", "TO"))
    G["q_to"] = q_to
    # moneyline (NFL) de-margined price where it exists
    G["ml_p"] = sp.ml_p_home.reindex(rows).to_numpy(float) if "ml_p_home" in sp else np.nan
    G["has_ml"] = np.isfinite(VB.MK.devig(sp.ml_home.reindex(rows).to_numpy(float), sp.ml_away.reindex(rows).to_numpy(float)))
    G["m"] = G.hs - G.as_
    G["t"] = G.hs + G.as_
    return G


def all_games_winner():
    """Every game of the five competitions with a walk-forward forecast (for the no-line WINNER family)."""
    d = M.load()
    v1 = dict(np.load(os.path.join(M.PRIV, "folds/new.npz")))
    v2 = dict(np.load(os.path.join(M.PRIV, "edge/folds/v2close.npz")))
    ok = np.isfinite(v1["mu_m"]) & d.comp.isin(COMPS).to_numpy()
    idx = np.flatnonzero(ok)
    pw = np.full(len(d), np.nan)
    for z, mask in ((v1, ~d.comp.eq("NFL").to_numpy()), (v2, d.comp.eq("NFL").to_numpy())):
        j = idx[mask[idx]]
        pm = z["pm"][j].astype(float)
        w, l_ = pm[:, M.MR > 0].sum(1), pm[:, M.MR < 0].sum(1)
        pw[j] = w / np.maximum(w + l_, 1e-12)
    W = pd.DataFrame(dict(row=idx, comp=d.comp.to_numpy()[idx], date=d.date.to_numpy()[idx],
                          m=(d.hs - d.as_).to_numpy(float)[idx], pwin_best=pw[idx],
                          cross=(d.div_home.eq("fbs") != d.div_away.eq("fbs")).to_numpy()[idx]
                          & d.comp.isin(["NCAA FBS", "NCAA FCS"]).to_numpy()[idx],
                          fbs_home=d.div_home.eq("fbs").to_numpy()[idx]))
    W["yr"] = W.date.str[:4].astype(int)
    return W


# ============================================================================================ fitting (walk-forward)
def _fit_scale(y, mu, kind, nu, w_key, extra):
    """Maximum discrete likelihood of s = a + b*|mu|/10 (+ c*extra) with an explicit initial simplex (the shared
    experiments.fit_scale starts Nelder-Mead with a 0.00025 step on the zero entries, which left b and c at ~0 for the
    NFL in the first development run)."""
    from scipy.optimize import minimize
    support = M.MR if kind == "margin" else M.TR
    x = np.abs(mu) if kind == "margin" else mu
    ex = np.zeros_like(mu) if extra is None else extra

    def nll(th):
        s = np.clip(th[0] + th[1] * x / 10 + th[2] * ex, 3.0, 60.0)
        return -Xp._t_loglik(y, mu, s, nu, support, w_key, kind)

    a0 = float(np.std(y - mu)) * 0.85
    th0 = np.array([a0, 0.0, 0.0])
    simplex = np.array([th0, th0 + [1.5, 0, 0], th0 + [0, 0.5, 0], th0 + [0, 0, 0.5]])
    if extra is None:
        simplex = simplex[:3, :2]
        th0 = th0[:2]
        f2 = lambda t: nll(np.r_[t, 0.0])  # noqa: E731
        r = minimize(f2, th0, method="Nelder-Mead", options=dict(initial_simplex=simplex, xatol=1e-3, fatol=1e-7,
                                                                  maxiter=400))
        return np.r_[r.x, 0.0]
    r = minimize(nll, th0, method="Nelder-Mead", options=dict(initial_simplex=simplex, xatol=1e-3, fatol=1e-7,
                                                              maxiter=600))
    return r.x


def fit_dist2(y, mu, kind, nu, extra=None, rounds=3, n_scale=6000):
    w = np.ones(61) if kind == "margin" else np.ones(len(M.TR))
    sub = np.random.default_rng(1).permutation(len(y))[:n_scale]
    th = None
    for _ in range(rounds):
        th = _fit_scale(y[sub], mu[sub], kind, nu, w, None if extra is None else extra[sub])
        x = np.abs(mu) if kind == "margin" else mu
        ex = np.zeros_like(mu) if extra is None else extra
        s = np.clip(th[0] + th[1] * x / 10 + th[2] * ex, 3.0, 60.0)
        w = M.fit_key_weights(mu, s, y, None, nu, kind)
    return th, w


def fit_anchor(G, grp, before_year=None, before_date=None):
    """Anchored margin and total distributions from closing lines and results of earlier games."""
    g = G[G.grp.eq(grp) & (G.yr >= FIT_FROM)]
    if before_year is not None:
        g = g[g.yr < before_year]
    if before_date is not None:
        g = g[g.date <= before_date]
    gs = g[np.isfinite(g.L_sp)]
    ex = np.where(np.isfinite(gs.L_to), (gs.L_to - A.LEVEL[grp]) / 10.0, 0.0)
    thm, wm = fit_dist2(gs.m.to_numpy(float), -gs.L_sp.to_numpy(float), "margin", 8.0, extra=ex)
    gt = g[np.isfinite(g.L_to)]
    tht, wt = fit_dist2(gt.t.to_numpy(float), gt.L_to.to_numpy(float), "total", 12.0)
    return dict(grp=grp, thm=[float(v) for v in thm], wm=[float(v) for v in wm], nu_m=8.0,
                tht=[float(v) for v in tht[:2]], wt=[float(v) for v in wt], nu_t=12.0, n_sp=int(len(gs)), n_to=int(len(gt)))


def anchored_values(par, Ls, Lt):
    """P(push) at the spread, P(push) at the total, P(home wins | decided) from the spread (NaN where no line)."""
    n = len(Ls)
    pps, ppt, pw = np.full(n, np.nan), np.full(n, np.nan), np.full(n, np.nan)
    s = np.isfinite(Ls)
    if s.any():
        pm = A.anchored_margin(par, Ls[s], Lt[s])
        pps[s] = A.push_margin(pm, Ls[s])
        pw[s] = A.win_tie(pm)[0]
    t = np.isfinite(Lt)
    if t.any():
        ppt[t] = A.push_total(A.anchored_total(par, Lt[t]), Lt[t])
    return pps, ppt, pw


def fit_logit(X, y, l2=1e-3):
    """Small L2 logistic regression by Newton steps; X without intercept. Returns [c0, c1, ...]."""
    Z = np.c_[np.ones(len(X)), X]
    b = np.zeros(Z.shape[1])
    for _ in range(50):
        p = A.sigm(Z @ b)
        g = Z.T @ (p - y) + l2 * np.r_[0, b[1:]] * len(y)
        H = (Z * (p * (1 - p))[:, None]).T @ Z + l2 * len(y) * np.diag(np.r_[0, np.ones(len(b) - 1)])
        step = np.linalg.solve(H + 1e-9 * np.eye(len(b)), g)
        b -= step
        if np.abs(step).max() < 1e-8:
            break
    return [float(v) for v in b]


def oof_anchored(G, years):
    """Walk-forward anchored values for each calendar year in `years` (fit on years before)."""
    out = {k: np.full(len(G), np.nan) for k in ("pps", "ppt", "pw")}
    fits = {}
    for Y in years:
        for grp in GRPS:
            te = (G.grp.eq(grp) & G.yr.eq(Y)).to_numpy()
            if not te.any():
                continue
            par = fit_anchor(G, grp, before_year=Y)
            fits[(Y, grp)] = par
            a, b, c = anchored_values(par, G.L_sp.to_numpy(float)[te], G.L_to.to_numpy(float)[te])
            out["pps"][te], out["ppt"][te], out["pw"][te] = a, b, c
            print("anchored fit", Y, grp, par["n_sp"], par["n_to"], flush=True)
    for k, v in out.items():
        G[k + "_anc"] = v
    return fits


def push_rows(G, fam):
    L = G.L_sp if fam == "SP" else G.L_to
    whole = np.isfinite(L) & (np.abs(L - np.round(L)) < 1e-9)
    if fam == "SP":
        y = np.where(G.m + G.L_sp > 0, 0, np.where(G.m + G.L_sp < 0, 2, 1))
    else:
        y = np.where(G.t - G.L_to > 0, 0, np.where(G.t - G.L_to < 0, 2, 1))
    return whole.to_numpy(), y


def stack_push(G, fam, Y, grp):
    """Stack coefficients for year Y: logit pp = c0 + c1 logit(best) + c2 logit(anchored), on earlier OOF rows."""
    whole, y = push_rows(G, fam)
    k = "sp" if fam == "SP" else "to"
    tr = whole & G.grp.eq(grp).to_numpy() & (G.yr >= STACK_FROM).to_numpy() & (G.yr < Y).to_numpy() & \
        np.isfinite(G[f"pp_{k}_best"]).to_numpy() & np.isfinite(G[f"pp{k[0]}_anc"]).to_numpy()
    X = np.c_[A.logit(G[f"pp_{k}_best"].to_numpy()[tr]), A.logit(G[f"pp{k[0]}_anc"].to_numpy()[tr])]
    return fit_logit(X, (y[tr] == 1).astype(float), l2=1e-2)


def stack_win(G, Y, grp):
    tr = G.grp.eq(grp).to_numpy() & (G.yr >= STACK_FROM).to_numpy() & (G.yr < Y).to_numpy() & \
        np.isfinite(G.pwin_best).to_numpy() & np.isfinite(G.pw_anc).to_numpy() & (G.m != 0).to_numpy()
    X = np.c_[A.logit(G.pwin_best.to_numpy()[tr]), A.logit(G.pw_anc.to_numpy()[tr])]
    return fit_logit(X, (G.m.to_numpy()[tr] > 0).astype(float), l2=1e-3)


def recal_design(W, comp):
    z = A.logit(W.pwin_best.to_numpy())
    if comp == "NCAA FBS":
        c = W.cross.to_numpy().astype(float)
        sgn = np.where(W.fbs_home.to_numpy(), 1.0, -1.0) * c
        return np.c_[z, c * z, sgn]
    return z[:, None]


def recal_fit(W, comp, Y=None, before_date=None):
    tr = W.comp.eq(comp).to_numpy() & (W.yr >= STACK_FROM).to_numpy() & (W.m != 0).to_numpy()
    if Y is not None:
        tr &= (W.yr < Y).to_numpy()
    if before_date is not None:
        tr &= (W.date <= before_date).to_numpy()
    x = W[tr]
    return fit_logit(recal_design(x, comp), (x.m.to_numpy() > 0).astype(float), l2=1e-3)


def candidates(G, W, years):
    """All candidate values for the scored years (walk-forward: each year's fits use only earlier years)."""
    for c in ("pps_stack", "ppt_stack", "pw_stack"):
        G[c] = np.nan
    W["pw_recal"] = np.nan
    coefs = {}
    for Y in years:
        for grp in GRPS:
            te = (G.grp.eq(grp) & G.yr.eq(Y)).to_numpy()
            if not te.any():
                continue
            for fam, k in (("SP", "sp"), ("TO", "to")):
                cf = stack_push(G, fam, Y, grp)
                coefs[(Y, grp, "push " + fam)] = cf
                G.loc[te, f"pp{k[0]}_stack"] = A.stack(cf, G[f"pp_{k}_best"].to_numpy()[te], G[f"pp{k[0]}_anc"].to_numpy()[te])
            cf = stack_win(G, Y, grp)
            coefs[(Y, grp, "win")] = cf
            G.loc[te, "pw_stack"] = A.stack(cf, G.pwin_best.to_numpy()[te], G.pw_anc.to_numpy()[te])
        for comp in COMPS:
            te = (W.comp.eq(comp) & W.yr.eq(Y)).to_numpy()
            if not te.any():
                continue
            cf = recal_fit(W, comp, Y=Y)
            coefs[(Y, comp, "recal")] = cf
            z = recal_design(W[te], comp)
            W.loc[te, "pw_recal"] = A.sigm(cf[0] + z @ np.array(cf[1:]))
    return coefs


# ============================================================================================================ scoring
def ll3(q, pp, y):
    """3-way log loss and Brier with outcomes 0 = side A, 1 = push, 2 = side B."""
    P = np.c_[q * (1 - pp), pp, (1 - q) * (1 - pp)]
    P = np.clip(P, 1e-9, 1)
    O = np.eye(3)[y]
    return -np.log((P * O).sum(1)), ((P - O) ** 2).sum(1)


def ll2(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p)), (p - y) ** 2


def boot_diff(a, b, games, rng, B):
    v = np.asarray(a, float) - np.asarray(b, float)
    ok = np.isfinite(v)
    v, g = v[ok], np.asarray(games)[ok]
    if not len(v):
        return np.nan, np.nan, np.nan
    ug, inv = np.unique(g, return_inverse=True)
    s = np.bincount(inv, weights=v, minlength=len(ug))
    c = np.bincount(inv, minlength=len(ug)).astype(float)
    n = len(ug)
    out = np.empty(B)
    step = max(1, int(4e6 // n))
    for i in range(0, B, step):
        k = min(step, B - i)
        ix = rng.integers(0, n, (k, n), dtype=np.int32)
        out[i:i + k] = s[ix].sum(1) / c[ix].sum(1)
    DRAWS["n"] += B * n
    return float(v.mean()), float(np.quantile(out, 0.025)), float(np.quantile(out, 0.975))


def segments(G, W):
    """(family, segment, rows mask over G or W, metric fn) -> per-row losses per candidate."""
    segs = []
    for grp in GRPS:
        for fam, k, qcol in (("HANDICAP", "s", "q_sp"), ("TOTAL", "t", "q_to")):
            famk = "SP" if fam == "HANDICAP" else "TO"
            whole, y = push_rows(G, famk)
            L = G.L_sp if famk == "SP" else G.L_to
            mask = (G.grp.eq(grp) & np.isfinite(L) & G.has_mod & np.isfinite(G[qcol])).to_numpy()
            q = G[qcol].to_numpy(float)
            # side A = home covers / over; q is best's p(A | decided)
            cand = {}
            best_pp = G[f"pp_{'sp' if k == 's' else 'to'}_best"].to_numpy(float)
            for nm, pp in (("P0 best", best_pp), ("P1 anchored", G[f"pp{k}_anc"].to_numpy(float)),
                           ("P2 stack", G[f"pp{k}_stack"].to_numpy(float))):
                pp = np.where(whole, pp, 0.0)  # half-point lines: no push for anyone
                cand[nm] = ll3(q, np.nan_to_num(pp), y)
            segs.append((fam, f"{grp} {fam} (push on whole lines; side split = best)", mask, cand, G.row.to_numpy()))
        # WINNER with the spread in the request (no moneyline Price)
        mask = (G.grp.eq(grp) & np.isfinite(G.L_sp) & G.has_mod & (G.m != 0)).to_numpy()
        y = (G.m.to_numpy() > 0).astype(float)
        cand = {"W0 best": ll2(G.pwin_best.to_numpy(float), y), "W1 anchored": ll2(G.pw_anc.to_numpy(float), y),
                "W2 stack": ll2(G.pw_stack.to_numpy(float), y)}
        if grp == "NFL":
            cand["reference: moneyline market"] = ll2(np.where(G.has_ml, G.ml_p, np.nan), y)
        segs.append(("WINNER", f"{grp} WINNER, spread in the request, no moneyline Price", mask, cand, G.row.to_numpy()))
    for comp in COMPS:
        mask = (W.comp.eq(comp) & (W.m != 0) & np.isfinite(W.pwin_best)).to_numpy()
        y = (W.m.to_numpy() > 0).astype(float)
        cand = {"R0 best": ll2(W.pwin_best.to_numpy(float), y), "R1 recalibrated": ll2(W.pw_recal.to_numpy(float), y)}
        segs.append(("WINNER", f"{comp} WINNER, no line and no Price", mask, cand, W.row.to_numpy()))
    return segs


def score(G, W, period_mask_G, period_mask_W, rng, B):
    out = []
    for fam, seg, mask, cand, games in segments(G, W):
        pmask = period_mask_W if "no line" in seg else period_mask_G
        m = mask & pmask
        names = list(cand)
        b_ll, b_br = cand[names[0]]
        for nm in names:
            ll, br = cand[nm]
            ok = m & np.isfinite(ll)
            if not ok.any():
                continue
            okb = ok & np.isfinite(b_ll)
            dl = boot_diff(ll[okb], b_ll[okb], games[okb], rng, B) if nm != names[0] else (0.0, 0.0, 0.0)
            db = boot_diff(br[okb], b_br[okb], games[okb], rng, B) if nm != names[0] else (0.0, 0.0, 0.0)
            out.append(dict(family=fam, segment=seg, candidate=nm, n=int(ok.sum()), logloss=float(ll[ok].mean()),
                            brier=float(br[ok].mean()), d_logloss_vs_best=dl[0], d_ll_lo=dl[1], d_ll_hi=dl[2],
                            d_brier_vs_best=db[0], d_br_lo=db[1], d_br_hi=db[2]))
    return pd.DataFrame(out)


# ============================================================================================================ stages
def _prepare(years):
    G = games_table()
    W = all_games_winner()
    oof_anchored(G, sorted(set(range(2014, max(years) + 1))))
    coefs = candidates(G, W, years)
    return G, W, coefs


def dev():
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    G, W, coefs = _prepare(DEV_YEARS)
    pg = G.yr.isin(DEV_YEARS).to_numpy()
    pw = W.yr.isin(DEV_YEARS).to_numpy()
    T = score(G, W, pg, pw, rng, 10_000)
    T.to_csv(os.path.join(RES, "improve_dev.csv"), index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 20):
        print(T.to_string())
    # frozen choices: lowest development log loss; replaces best only if its mean difference is below 0
    # Selection rule v2 (adopted after the first development run, before any test-year run): a candidate replaces
    # best only if its development bootstrap interval of the log-loss difference is entirely below 0; among those, the
    # lowest development log loss. Rule v1 (lowest mean, adopt if the mean difference < 0) is kept for the record: it
    # picked two fragile stacks (NFL totals push, interval -0.0063..+0.0072; NCAA spreads push) and the NCAA FBS
    # recalibration (-0.0003, interval -0.0016..+0.0010), which v2 rejects.
    choice, choice_v1 = {}, {}
    for seg, t in T.groupby("segment", sort=False):
        t = t[~t.candidate.str.startswith("reference")]
        b = t.iloc[t.logloss.argmin()]
        use1 = b.candidate if (b.d_logloss_vs_best < 0) else t.iloc[0].candidate
        choice_v1[seg] = use1
        ok = t[t.d_ll_hi < 0]
        if len(ok):
            c = ok.iloc[ok.logloss.argmin()]
            choice[seg] = dict(candidate=c.candidate, dev_d_logloss=float(c.d_logloss_vs_best), dev_lo=float(c.d_ll_lo),
                               dev_hi=float(c.d_ll_hi))
        else:
            choice[seg] = dict(candidate=t.iloc[0].candidate, dev_d_logloss=0.0, dev_lo=0.0, dev_hi=0.0)
    json.dump(dict(choices=choice, selection_rule="v2: dev interval of the difference vs best entirely below 0",
                   choices_rule_v1_not_used=choice_v1, candidates_tried=CANDIDATES_TRIED,
                   n_candidates=sum(len(v) for v in CANDIDATES_TRIED.values()), n_selection_rules=2,
                   n_segments=len(choice), dev_years=[min(DEV_YEARS), max(DEV_YEARS)],
                   written=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())),
              open(os.path.join(PAR, "frozen_choices.json"), "w"), indent=1)
    print(json.dumps(choice, indent=1))
    json.dump(dict(dev_draws=DRAWS["n"]), open(os.path.join(PRIV, "dev_draws.json"), "w"))
    print("dev seconds", round(time.time() - t0, 1), "draws", DRAWS["n"])


def test():
    marker = os.path.join(PRIV, "TEST_TOUCHED")
    if os.path.exists(marker):
        raise SystemExit("the test years were already run once (" + open(marker).read().strip() + "); refusing")
    open(marker, "w").write(time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()))
    t0 = time.time()
    rng = np.random.default_rng(SEED + 1)
    FZ = json.load(open(os.path.join(PAR, "frozen_choices.json")))["choices"]
    years = range(2023, 2027)
    G, W, coefs = _prepare(years)
    pg = ((G.date >= TEST_START) & (G.date <= TEST_END)).to_numpy()
    pw = ((W.date >= TEST_START) & (W.date <= TEST_END)).to_numpy()
    T = score(G, W, pg, pw, rng, 20_000)
    T.to_csv(os.path.join(RES, "improve_test_detail.csv"), index=False)
    # comparison table: per segment, best vs the frozen choice; per family, pooled over segments
    rows = []
    fam_parts = {}
    for fam, seg, mask, cand, games in segments(G, W):
        pmask = pw if "no line" in seg else pg
        m = mask & pmask
        ch = FZ[seg]["candidate"]
        b_ll, b_br = list(cand.values())[0]
        i_ll, i_br = cand[ch]
        ok = m & np.isfinite(b_ll) & np.isfinite(i_ll)
        dl = boot_diff(i_ll[ok], b_ll[ok], games[ok], rng, 20_000)
        db = boot_diff(i_br[ok], b_br[ok], games[ok], rng, 20_000)
        rows.append(dict(level="segment", family=fam, segment=seg, improved=ch, n=int(ok.sum()),
                         logloss_best=float(b_ll[ok].mean()), logloss_improved=float(i_ll[ok].mean()),
                         d_logloss=dl[0], d_logloss_lo=dl[1], d_logloss_hi=dl[2],
                         brier_best=float(b_br[ok].mean()), brier_improved=float(i_br[ok].mean()),
                         d_brier=db[0], d_brier_lo=db[1], d_brier_hi=db[2]))
        key = fam if "no line" not in seg else "WINNER (no line)"
        if fam == "WINNER" and "no line" not in seg:
            key = "WINNER (spread in request)"
        fam_parts.setdefault(key, []).append((i_ll[ok], b_ll[ok], i_br[ok], b_br[ok],
                                              np.char.add(seg[:4], games[ok].astype(str))))
    for key, parts in fam_parts.items():
        il, bl, ib, bb, gg = (np.concatenate([p[j] for p in parts]) for j in range(5))
        dl = boot_diff(il, bl, gg, rng, 20_000)
        db = boot_diff(ib, bb, gg, rng, 20_000)
        rows.append(dict(level="family", family=key, segment="all segments", improved="frozen choices", n=len(il),
                         logloss_best=float(bl.mean()), logloss_improved=float(il.mean()), d_logloss=dl[0],
                         d_logloss_lo=dl[1], d_logloss_hi=dl[2], brier_best=float(bb.mean()),
                         brier_improved=float(ib.mean()), d_brier=db[0], d_brier_lo=db[1], d_brier_hi=db[2]))
    C = pd.DataFrame(rows)
    C["better"] = C.d_logloss_hi < 0
    C["worse"] = C.d_logloss_lo > 0
    C.to_csv(os.path.join(RES, "improve_compare.csv"), index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 20):
        print(T.to_string())
        print(C.to_string())
    dd = json.load(open(os.path.join(PRIV, "dev_draws.json")))["dev_draws"]
    json.dump(dict(draws=DRAWS["n"] + dd, test_draws=DRAWS["n"], dev_draws=dd,
                   run=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), seconds=round(time.time() - t0, 1)),
              open(os.path.join(RES, "improve_simulation.json"), "w"), indent=1)
    print("test seconds", round(time.time() - t0, 1), "draws", DRAWS["n"])


def export():
    """Committed parameters for predict_improved.py. Anchored fits per calendar year Y (fitted on games dated before
    1 January Y, as in the walk-forward test), so that a prediction as of a past date uses only earlier games; key
    2027 = every game up to 15 Dec 2026 (live)."""
    G = games_table()
    FZ = json.load(open(os.path.join(PAR, "frozen_choices.json")))
    out = dict(note="improvement round 18 Dec 2026; anchored[grp][Y] is fitted on closing lines and results dated "
                    "before 1 January Y (2027: up to 2026-12-15); see validate_improved.py",
               choices={k: v["candidate"] for k, v in FZ["choices"].items()}, anchored={})
    for grp in GRPS:
        out["anchored"][grp] = {}
        for Y in range(2017, 2028):
            par = fit_anchor(G, grp, before_year=Y) if Y < 2027 else fit_anchor(G, grp, before_date=TEST_END)
            par["wm"] = [round(v, 6) for v in par["wm"]]
            par["wt"] = [round(v, 6) for v in par["wt"]]
            out["anchored"][grp][str(Y)] = par
            print("export", grp, Y, par["n_sp"], par["n_to"], flush=True)
    json.dump(out, open(os.path.join(PAR, "improve_params.json"), "w"))
    print("export ok", os.path.getsize(os.path.join(PAR, "improve_params.json")), "bytes")


def consistency(n_per=6):
    """predict_improved replayed as of the game date on sampled test games, against the validated values."""
    sys.path.insert(0, os.path.abspath(os.path.join(PARENT, "../../..")))
    import predict_improved as PI
    rng = np.random.default_rng(SEED + 2)
    G = games_table()
    d = M.load()
    par = json.load(open(os.path.join(PAR, "improve_params.json")))
    out = []
    for grp in GRPS:
        x = G[G.grp.eq(grp) & (G.date >= TEST_START) & np.isfinite(G.L_sp) & np.isfinite(G.L_to) & G.has_mod
              & (np.abs(G.L_sp - np.round(G.L_sp)) < 1e-9)]
        x = x.iloc[rng.choice(len(x), min(n_per, len(x)), replace=False)]
        for _, r in x.iterrows():
            g = d.iloc[int(r.row)]
            comp = {"NCAA FBS": "NCAAF", "NCAA FCS": "NCAA FCS", "NFL": "NFL"}[g.comp]
            game = dict(sport="American Football", competition=comp, home=g.home_name, away=g.away_name,
                        scheduled_start=f"{g.date}T13:00:00-05:00", neutral=bool(g.neutral), info={})
            cs = [dict(label="L1", family="HANDICAP", side="HOME", line=str(r.L_sp)),
                  dict(label="L1", family="HANDICAP", side="AWAY", line=str(-r.L_sp)),
                  dict(label="L2", family="TOTAL", side="OVER", line=str(r.L_to)),
                  dict(label="L2", family="TOTAL", side="UNDER", line=str(r.L_to)),
                  dict(label="L3", family="WINNER", side="HOME", line=""),
                  dict(label="L3", family="WINNER", side="AWAY", line="")]
            rows = PI.predict(game, cs, as_of=g.date)
            brows = PI.PB.predict(game, cs, as_of=g.date)
            pa = par["anchored"][grp][g.date[:4]]
            pps, ppt, pwa = anchored_values(pa, np.array([r.L_sp]), np.array([r.L_to]))
            ch = par["choices"]
            want_sp = pps[0] if ch[f"{grp} HANDICAP (push on whole lines; side split = best)"] == "P1 anchored" \
                else brows[0].get("p_push", 0.0)
            want_to = ppt[0] if ch[f"{grp} TOTAL (push on whole lines; side split = best)"] == "P1 anchored" \
                else brows[2].get("p_push", 0.0)
            want_w = pwa[0] if ch[f"{grp} WINNER, spread in the request, no moneyline Price"] == "W1 anchored" \
                else brows[4]["p"] / (1 - brows[4].get("p_push", 0.0))
            q_sp_b = brows[0]["p"] / (1 - brows[0].get("p_push", 0.0))
            q_sp_i = rows[0]["p"] / (1 - rows[0].get("p_push", 0.0))
            out.append(dict(grp=grp, date=g.date, home=g.home_name, away=g.away_name, L_sp=r.L_sp, L_to=r.L_to,
                            pi_push_sp=rows[0].get("p_push", 0.0), anchored_push_sp=float(pps[0]),
                            pi_push_to=rows[2].get("p_push", 0.0), anchored_push_to=float(ppt[0]),
                            pi_win=rows[4]["p"] / (1 - rows[4].get("p_push", 0.0)), anchored_win=float(pwa[0]),
                            expected_push_sp=float(want_sp), expected_push_to=float(want_to), expected_win=float(want_w),
                            side_split_best=q_sp_b, side_split_improved=q_sp_i,
                            max_abs_diff=float(max(abs(rows[0].get("p_push", 0.0) - want_sp),
                                                   abs(rows[2].get("p_push", 0.0) - want_to),
                                                   abs(rows[4]["p"] / (1 - rows[4].get("p_push", 0.0)) - want_w),
                                                   abs(q_sp_b - q_sp_i))),
                            basis=rows[4]["basis"][:120]))
            print(out[-1], flush=True)
    T = pd.DataFrame(out)
    T.to_csv(os.path.join(RES, "improve_consistency.csv"), index=False)
    return T


if __name__ == "__main__":
    {"dev": dev, "test": test, "export": export, "consistency": consistency}[sys.argv[1]]()
