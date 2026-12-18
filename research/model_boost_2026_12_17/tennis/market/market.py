"""Tennis market-anchored model (18 December 2026; owner decisions of 18 Dec allow bookmaker lines as model INPUTS).

Market: ATP/WTA tour match winner (the only tennis market with a historical price archive we hold). Closing match
odds come from the tennis-data.co.uk yearly workbooks in two labelled third-party GitHub copies already downloaded by
../closing.py (raw files and the joined table are private: ~/sports_private_data/model_boost_2026_12_17/tennis/
closing/). Nothing is downloaded here.

Idea: start from the market's de-margined probability q and model only the residual,
    logit p = a*logit q (+ tier/surface slopes)  + b*logit p_model  + c'x
with p_model the boosted model's walk-forward P(match win) (full_ixcal, ../closing.py predict()) and x the v2
schedule/fatigue/form features of ../edge (pre-game by construction; see edge/REPORT_EDGE.md).

Protocol (MARKET_SPEC.md): development = matches up to 31 Dec 2022 (2016-2022; walk-forward within it: each year
2018-2022 predicted by fits on 2016..year-1). Every model, de-margin method and bet rule tried is counted. The test
years 2023-01-01 .. 2026 (data end: ATP 29 Aug 2026, WTA 27 Jun 2026) are touched once by `test`, with the model and
bet rule frozen by `dev` in results/market_frozen.json.

Run (OMP_NUM_THREADS=1):  python3 -I market.py build | dev | test | export | all
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
TENNIS = HERE.parent
PRIVATE = Path.home() / "sports_private_data/model_boost_2026_12_17/tennis"
CLOSE = PRIVATE / "closing"
EDGE_PRIV = PRIVATE / "edge"
OUT = PRIVATE / "market"
RES = HERE / "results"
DEV_END = 2022
DEV_YEARS = list(range(2016, 2023))
WF_YEARS = list(range(2018, 2023))
SEED = 20261218
SCHED = ["g_prev", "tb_prev", "dec_prev", "g7", "n7", "n14", "lnrest", "layoff", "ret60", "unk_win", "unk_gs",
         "n_unk", "sv_dev", "rt_dev"]
TIERS = ["ATP Slam", "ATP 1000/F", "ATP 500", "ATP 250", "WTA Slam", "WTA 1000/F", "WTA 500", "WTA 250"]
SURFS = ["Hard", "Clay", "Grass"]
BOOKS = ["PS", "B365", "Max", "Avg"]
DRAWS = {"bootstrap": 0}


# ------------------------------------------------------------------ helpers
def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def sig(z):
    return 1.0 / (1.0 + np.exp(-np.asarray(z, float)))


def ll(p, y):
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def fit_logistic(X, y, offset=None, l2=None, iters=60):
    """Newton logistic regression (no intercept: rows are randomly oriented, every input is antisymmetric).
    l2: per-coefficient ridge penalty (vector or scalar). Returns beta, standard errors."""
    n, k = X.shape
    off = np.zeros(n) if offset is None else offset
    lam = np.zeros(k) if l2 is None else np.broadcast_to(np.asarray(l2, float), (k,))
    b = np.zeros(k)
    for _ in range(iters):
        p = sig(off + X @ b)
        g = X.T @ (y - p) - lam * b
        H = (X * (p * (1 - p))[:, None]).T @ X + np.diag(lam) + 1e-9 * np.eye(k)
        step = np.linalg.solve(H, g)
        b += step
        if np.abs(step).max() < 1e-10:
            break
    se = np.sqrt(np.diag(np.linalg.inv(H)))
    return b, se


def boot_mean(x, rng, B=10000):
    x = np.asarray(x, float)
    n = len(x)
    if n == 0:
        return np.nan, np.nan
    bs = np.empty(B)
    step = max(1, int(2e7 // n))
    for i in range(0, B, step):
        m = min(step, B - i)
        bs[i:i + m] = x[rng.integers(0, n, (m, n))].mean(axis=1)
    DRAWS["bootstrap"] += B * n
    return float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))


# ------------------------------------------------------------------ de-margin
def demargin(oa, ob, method):
    pa, pb = 1 / oa, 1 / ob
    s = pa + pb
    if method == "prop":
        return pa / s
    if method == "add":
        return np.clip(pa - (s - 1) / 2, 1e-4, 1 - 1e-4)
    if method == "power":   # find k with pa^k + pb^k = 1
        lo, hi = np.full_like(pa, 0.5), np.full_like(pa, 2.0)
        for _ in range(60):
            k = (lo + hi) / 2
            f = pa ** k + pb ** k - 1
            hi = np.where(f < 0, k, hi)
            lo = np.where(f >= 0, k, lo)
        return pa ** ((lo + hi) / 2)
    if method == "shin":    # Shin (1993): q_i = (sqrt(z^2 + 4(1-z) pi_i^2 / S) - z) / (2(1-z)), sum q = 1
        lo, hi = np.zeros_like(pa), np.full_like(pa, 0.4)

        def qs(z, p):
            return (np.sqrt(z * z + 4 * (1 - z) * p * p / s) - z) / (2 * (1 - z))
        for _ in range(60):
            z = (lo + hi) / 2
            f = qs(z, pa) + qs(z, pb) - 1
            hi = np.where(f < 0, z, hi)
            lo = np.where(f >= 0, z, lo)
        z = (lo + hi) / 2
        qa, qb = qs(z, pa), qs(z, pb)
        return qa / (qa + qb)
    raise ValueError(method)


# ------------------------------------------------------------------ build
def tier_of(comp: str) -> str:
    tour = comp.split()[0]
    if "Grand Slam" in comp:
        t = "Slam"
    elif "1000" in comp or "Finals" in comp:
        t = "1000/F"
    elif "500" in comp:
        t = "500"
    else:
        t = "250"
    return f"{tour} {t}"


def v2_score(F, a_or_b):
    """Raw clipped/scaled schedule features of one side (A or B) of the edge frame."""
    pv = json.loads((TENNIS / "edge/params_v2.json").read_text())
    out = {}
    for c in SCHED:
        v = F[f"{a_or_b}_{c}"].to_numpy(float)
        lim = pv["clip"].get(c)
        if lim is not None:
            v = np.clip(v, -lim, lim)
        out[c] = v / pv["scale"][c]
    return out, pv


def build():
    j = pd.read_parquet(CLOSE / "joined_pred.parquet")
    n0 = len(j)
    j = j[j.Comment.astype(str).str.strip().eq("Completed") & j.complete.astype(bool) & j.p_a_win.notna()
          & j.in_fold_pred.astype(bool)].copy()
    j["row_id"] = j.row_id.astype(int)
    F = pd.read_parquet(EDGE_PRIV / "features_edge.parquet")
    F = F[F.row_id.isin(j.row_id)].set_index("row_id").loc[j.row_id.to_numpy()].reset_index()
    assert (F.row_id.to_numpy() == j.row_id.to_numpy()).all()
    a, pv = v2_score(F, "a")
    b, _ = v2_score(F, "b")
    flip = (j.row_id.to_numpy() % 2 == 1)          # side X = table A on even row_id, table B on odd
    sgn = np.where(flip, -1.0, 1.0)
    a_win = j.a_is_td_winner.to_numpy(bool)
    d = pd.DataFrame({
        "row_id": j.row_id.to_numpy(), "date": j.Date.to_numpy(), "year": j.Date.dt.year.to_numpy(),
        "tour": np.where(j.tour.to_numpy() == "M", "ATP", "WTA"), "competition": j.competition.to_numpy(),
        "surface": j.Surface.to_numpy(), "best_of": j["Best of"].to_numpy(), "round": j.Round.to_numpy(),
        "y": np.where(flip, ~a_win, a_win).astype(float),
        "p_model": np.where(flip, 1 - j.p_a_win.to_numpy(), j.p_a_win.to_numpy()),
    })
    d["tier"] = [tier_of(c) for c in d.competition]
    for c in SCHED:
        d[f"d_{c}"] = sgn * (a[c] - b[c])
    beta = pv["beta_m"]
    d["s_v2"] = sum(beta[f"d_{c}"] * d[f"d_{c}"] for c in SCHED)
    for bk in BOOKS:
        ow, ol = j[f"{bk}W"].to_numpy(float), j[f"{bk}L"].to_numpy(float)
        ok = (ow > 1) & (ol > 1)
        oa = np.where(a_win, ow, ol)     # price of table A
        ob = np.where(a_win, ol, ow)
        d[f"o_{bk}_x"] = np.where(ok, np.where(flip, ob, oa), np.nan)
        d[f"o_{bk}_o"] = np.where(ok, np.where(flip, oa, ob), np.nan)
    # the price one could actually take: Pinnacle close, else the OddsPortal average close (2026: Pinnacle missing)
    has_ps = d.o_PS_x.notna() & d.o_PS_o.notna()
    d["src"] = np.where(has_ps, "PS", "Avg")
    d["o_x"] = np.where(has_ps, d.o_PS_x, d.o_Avg_x)
    d["o_o"] = np.where(has_ps, d.o_PS_o, d.o_Avg_o)
    d = d[d.o_x.notna() & d.o_o.notna()].reset_index(drop=True)
    d["margin"] = 1 / d.o_x + 1 / d.o_o - 1
    OUT.mkdir(parents=True, exist_ok=True)
    d.to_parquet(OUT / "frame.parquet")
    rec = {"joined_rows": n0, "frame_rows": len(d), "dev_rows": int((d.year <= DEV_END).sum()),
           "test_rows": int((d.year > DEV_END).sum()), "mean_y": float(d.y.mean()),
           "price_source_counts": d.src.value_counts().to_dict(),
           "test_last_date": str(pd.Timestamp(d.date.max()).date())}
    print(rec)
    (OUT / "build_receipt.json").write_text(json.dumps(rec, indent=1))
    return d


# ------------------------------------------------------------------ design matrices
def onehot(v, levels):
    return np.column_stack([(v == l).astype(float) for l in levels])


DIFFS = [f"d_{c}" for c in SCHED]


def design(d, name):
    """Returns X, l2 (ridge) for model `name`. All columns antisymmetric in the side orientation."""
    lq = logit(d.q.to_numpy())
    lm = logit(d.p_model.to_numpy())
    T = onehot(d.tier.to_numpy(), TIERS)
    S = onehot(d.surface.to_numpy(), SURFS)
    cols, l2 = [], []
    if name == "flb":
        cols, l2 = [lq[:, None]], [0.0]
    elif name in ("flb_ts", "full"):
        cols = [lq[:, None] * T, lq[:, None] * S[:, 1:]]
        l2 = [1.0] * 8 + [5.0] * 2
    else:
        cols, l2 = [lq[:, None]], [0.0]
    if name in ("blend", "blend_v2", "blend_x", "full"):
        cols.append(lm[:, None])
        l2.append(0.0)
    if name == "blend_v2":
        cols.append(d.s_v2.to_numpy()[:, None])
        l2.append(0.0)
    if name in ("blend_x", "full"):
        cols.append(d[DIFFS].to_numpy())
        l2 += [20.0] * len(DIFFS)
    return np.hstack(cols), np.array(l2)


LOGIT_MODELS = ["flb", "flb_ts", "blend", "blend_v2", "blend_x", "full"]


def gbm_fit_predict(tr, te):
    from sklearn.ensemble import HistGradientBoostingClassifier

    def feats(d, s):
        cols = [s * logit(d.q.to_numpy()), s * logit(d.p_model.to_numpy()), s * d.s_v2.to_numpy()]
        cols += [s * d[c].to_numpy() for c in DIFFS]
        return np.column_stack(cols + [onehot(d.tier.to_numpy(), TIERS), onehot(d.surface.to_numpy(), SURFS)])
    Xtr = np.vstack([feats(tr, 1), feats(tr, -1)])
    ytr = np.concatenate([tr.y.to_numpy(), 1 - tr.y.to_numpy()])
    m = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=200,
                                       l2_regularization=1.0, random_state=0)
    m.fit(Xtr, ytr)
    p1 = m.predict_proba(feats(te, 1))[:, 1]
    p2 = m.predict_proba(feats(te, -1))[:, 1]
    return (p1 + 1 - p2) / 2   # symmetrised


def fit_predict(name, tr, te):
    if name == "gbm":
        return gbm_fit_predict(tr, te), None
    X, l2 = design(tr, name)
    b, se = fit_logistic(X, tr.y.to_numpy(), l2=l2)
    Xt, _ = design(te, name)
    return sig(Xt @ b), (b, se)


# ------------------------------------------------------------------ bet rules
def returns(d, p_side_x, rule):
    """Flat 1-unit bets at the takeable price (Pinnacle close, else OddsPortal average close).
    Returns (mask of games bet, side is X?, return per bet)."""
    q = d.q.to_numpy()
    ox, oo = d.o_x.to_numpy(), d.o_o.to_numpy()
    y = d.y.to_numpy()
    kind, thr = rule
    if kind == "value":
        evx = p_side_x * ox - 1
        evo = (1 - p_side_x) * oo - 1
        bx = evx > thr
        bo = (evo > thr) & ~bx
        bet, side_x = bx | bo, bx
    elif kind == "fav":          # back the market favourite when q_fav >= thr (favourite-longshot bias)
        fx = q >= 0.5
        qf = np.where(fx, q, 1 - q)
        bet, side_x = qf >= thr, fx
    elif kind == "fav_slam":
        fx = q >= 0.5
        qf = np.where(fx, q, 1 - q)
        bet, side_x = (qf >= thr) & d.tier.str.contains("Slam").to_numpy(), fx
    elif kind == "fresh":        # back the side the v2 schedule/form score favours by >= thr logits
        s = d.s_v2.to_numpy()
        bet, side_x = np.abs(s) >= thr, s > 0
    else:
        raise ValueError(kind)
    win = np.where(side_x, y == 1, y == 0)
    price = np.where(side_x, ox, oo)
    ret = np.where(win, price - 1, -1.0)
    return bet, side_x, ret


def price_at(d, side_x, book):
    return np.where(side_x, d[f"o_{book}_x"].to_numpy(), d[f"o_{book}_o"].to_numpy())


VALUE_MODELS = ["flb", "flb_ts", "blend", "blend_v2", "blend_x", "full", "gbm"]
VALUE_THR = [0.0, 0.02, 0.05]
BIAS_RULES = [("fav", 0.80), ("fav_slam", 0.65), ("fresh", 0.10), ("fresh", 0.20)]
MIN_DEV_BETS = 300


# ------------------------------------------------------------------ development
def add_q(d, method):
    d = d.copy()
    d["q"] = demargin(d.o_x.to_numpy(), d.o_o.to_numpy(), method)
    return d


def dev():
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    d0 = pd.read_parquet(OUT / "frame.parquet")
    d0 = d0[d0.year <= DEV_END].reset_index(drop=True)
    # 1) de-margin method (no fit): pick by log loss on 2016-2022
    rows = []
    for m in ("prop", "add", "power", "shin"):
        q = demargin(d0.o_x.to_numpy(), d0.o_o.to_numpy(), m)
        rows.append({"stage": "demargin", "model": m, "years": "2016-2022", "n": len(d0),
                     "logloss": ll(q, d0.y.to_numpy()).mean(), "brier": ((q - d0.y) ** 2).mean()})
    dm = pd.DataFrame(rows)
    method = dm.sort_values("logloss").model.iloc[0]
    d = add_q(d0, method)
    # 2) walk-forward 2018-2022 for every model
    preds = {m: np.full(len(d), np.nan) for m in ["market"] + VALUE_MODELS}
    preds["market"] = d.q.to_numpy().copy()
    coefs = []
    for Y in WF_YEARS:
        tr, te_ix = d[d.year < Y], np.flatnonzero(d.year.to_numpy() == Y)
        te = d.iloc[te_ix]
        for m in VALUE_MODELS:
            p, bs = fit_predict(m, tr, te)
            preds[m][te_ix] = p
            if bs is not None and m in ("blend", "blend_v2"):
                coefs.append({"fit_through": Y - 1, "model": m, "beta": [round(float(x), 4) for x in bs[0]],
                              "se": [round(float(x), 4) for x in bs[1]]})
        print("dev", Y, f"{time.time() - t0:.0f}s", flush=True)
    wf = d.year.isin(WF_YEARS).to_numpy()
    y = d.y.to_numpy()
    for m, p in preds.items():
        for Y in WF_YEARS + ["2018-2022"]:
            s = wf if Y == "2018-2022" else (d.year.to_numpy() == Y)
            rows.append({"stage": "model_walkforward", "model": m, "years": str(Y), "n": int(s.sum()),
                         "logloss": ll(p[s], y[s]).mean(), "brier": ((p[s] - y[s]) ** 2).mean(),
                         "d_logloss_vs_market": (ll(p[s], y[s]) - ll(preds["market"][s], y[s])).mean()})
    res = pd.DataFrame(rows)
    # 3) bet rules on the 2018-2022 walk-forward predictions (all at the takeable price)
    dd = d[wf].reset_index(drop=True)
    brows = []
    rules = [("value", m, t) for m in VALUE_MODELS for t in VALUE_THR] + [(k, None, t) for k, t in BIAS_RULES]
    for kind, m, t in rules:
        p = preds[m][wf] if m else dd.q.to_numpy()
        bet, side_x, ret = returns(dd, p, (kind, t))
        r = ret[bet]
        lo, hi = boot_mean(r, rng, 2000)
        by_year = [float(ret[bet & (dd.year.to_numpy() == Y)].mean()) for Y in WF_YEARS]
        brows.append({"rule": f"{kind}:{m or '-'}:{t}", "kind": kind, "model": m or "", "thr": t,
                      "bets": int(bet.sum()), "hit": float(np.where(side_x, dd.y == 1, dd.y == 0)[bet].mean())
                      if bet.any() else np.nan, "roi": float(r.mean()) if len(r) else np.nan, "roi_lo": lo,
                      "roi_hi": hi, "years_positive": int(sum(x > 0 for x in by_year if x == x)),
                      "roi_by_year": json.dumps([round(x, 4) for x in by_year])})
    br = pd.DataFrame(brows)
    # selection rule (fixed before the run): probability model = lowest pooled walk-forward log loss among the
    # fitted models; bet rule = highest pooled 2018-2022 return among rules with >= 300 bets.
    wfres = res[(res.stage == "model_walkforward") & (res.years == "2018-2022") & (res.model != "market")]
    best_model = wfres.sort_values("logloss").model.iloc[0]
    ok = br[br.bets >= MIN_DEV_BETS].sort_values("roi", ascending=False)
    best_rule = ok.iloc[0].to_dict()
    # 4) refit frozen models on all of 2016-2022
    frozen = {"demargin": method, "model": best_model, "rule": best_rule["rule"],
              "rule_dev": {k: best_rule[k] for k in ("bets", "hit", "roi", "roi_lo", "roi_hi", "years_positive")},
              "selection": "model: lowest pooled 2018-2022 walk-forward log loss among fitted models; rule: highest "
                           "pooled 2018-2022 return at Pinnacle-else-average close among rules with >= 300 bets",
              "tried": {"demargin_methods": 4, "probability_models": len(VALUE_MODELS),
                        "bet_rules": len(rules)},
              "dev_years": "2016-2022 (walk-forward predictions 2018-2022)", "test_years": "2023-2026"}
    fits = {}
    for m in sorted(set(LOGIT_MODELS)):
        X, l2 = design(d, m)
        b, se = fit_logistic(X, d.y.to_numpy(), l2=l2)
        fits[m] = {"beta": b.tolist(), "se": se.tolist()}
    frozen["fits_2016_2022"] = fits
    # deployable games-line shift: logit p = logit m + k1*(logit p_model - logit q) + k2*s_v2, reparametrised from
    # blend_v2 (a*lq + b*lm + c*s): k1 = b, a + b = market slope
    bv = fits["blend_v2"]["beta"]
    frozen["deploy"] = {"market_slope": bv[0] + bv[1], "k1_model_minus_market": bv[1], "k2_v2_shift": bv[2],
                        "se": fits["blend_v2"]["se"], "basis": "blend_v2 refit on 2016-2022 match-winner closes"}
    # FLB slopes by tier and surface (descriptive)
    RES.mkdir(exist_ok=True)
    res.to_csv(RES / "market_dev_models.csv", index=False)
    br.to_csv(RES / "market_dev_rules.csv", index=False)
    pd.DataFrame(coefs).to_csv(RES / "market_dev_blend_coefs.csv", index=False)
    (RES / "market_frozen.json").write_text(json.dumps(frozen, indent=1, default=float))
    print(dm.to_string())
    print(wfres.to_string())
    print(br.sort_values("roi", ascending=False).head(12).to_string())
    print("frozen:", frozen["model"], frozen["rule"], frozen["deploy"])
    _sim_write()


# ------------------------------------------------------------------ test (touched once)
def flb_table(d, p_col="q"):
    bins = [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
    rows = []
    # favourite view: each game once, from the market favourite's side
    fav_x = d.q.to_numpy() >= 0.5
    qf = np.where(fav_x, d.q, 1 - d.q)
    yf = np.where(fav_x, d.y, 1 - d.y)
    of = np.where(fav_x, d.o_x, d.o_o)
    ou = np.where(fav_x, d.o_o, d.o_x)
    for grp_name, grp in [("all", np.full(len(d), "all"))] + [("tier", d.tier.to_numpy()),
                                                              ("surface", d.surface.to_numpy())]:
        for g in sorted(set(grp)):
            s = grp == g
            for lo_, hi_ in [(0.5, 0.65), (0.65, 0.8), (0.8, 0.9), (0.9, 1.01)]:
                k = s & (qf >= lo_) & (qf < hi_)
                if k.sum() < 30:
                    continue
                rows.append({"group": grp_name, "value": g, "fav_q_bin": f"{lo_:.2f}-{min(hi_, 1):.2f}",
                             "n": int(k.sum()), "mean_q_fav": qf[k].mean(), "fav_win_rate": yf[k].mean(),
                             "fav_minus_q": yf[k].mean() - qf[k].mean(),
                             "roi_back_fav": np.where(yf[k] == 1, of[k] - 1, -1).mean(),
                             "roi_back_dog": np.where(yf[k] == 0, ou[k] - 1, -1).mean()})
    return pd.DataFrame(rows)


def test():
    rng = np.random.default_rng(SEED + 1)
    fz = json.loads((RES / "market_frozen.json").read_text())
    d = pd.read_parquet(OUT / "frame.parquet")
    d = add_q(d, fz["demargin"])
    tr, te = d[d.year <= DEV_END].reset_index(drop=True), d[d.year > DEV_END].reset_index(drop=True)
    y = te.y.to_numpy()
    out = []
    preds = {"market": te.q.to_numpy()}
    for m in sorted(set([fz["model"], "blend", "blend_v2", "flb", "flb_ts"])):
        preds[m], _ = fit_predict(m, tr, te)
    # 1) probability scores vs the market (frozen models; the selected one is fz['model'])
    n = len(te)
    for m, p in preds.items():
        dl = ll(p, y) - ll(preds["market"], y)
        lo, hi = boot_mean(dl, rng, 5000)
        dbr = (p - y) ** 2 - (preds["market"] - y) ** 2
        blo, bhi = boot_mean(dbr, rng, 5000)
        out.append({"section": "scores", "slice": "all", "model": m, "selected": m == fz["model"], "n": n,
                    "logloss": ll(p, y).mean(), "brier": ((p - y) ** 2).mean(), "d_logloss": dl.mean(),
                    "d_logloss_lo": lo, "d_logloss_hi": hi, "d_brier": dbr.mean(), "d_brier_lo": blo,
                    "d_brier_hi": bhi})
    for col in ("tour", "tier", "surface", "year", "src"):
        for g, s in te.groupby(col).groups.items():
            s = np.asarray(s)
            for m in ("market", fz["model"]):
                p = preds[m][s]
                out.append({"section": "scores", "slice": f"{col}={g}", "model": m, "selected": m == fz["model"],
                            "n": len(s), "logloss": ll(p, y[s]).mean(), "brier": ((p - y[s]) ** 2).mean(),
                            "d_logloss": (ll(p, y[s]) - ll(preds["market"][s], y[s])).mean()})
    # 2) frozen bet rule, once
    kind, m, t = fz["rule"].split(":")
    p = preds.get(m) if m != "-" else te.q.to_numpy()
    if p is None:
        p, _ = fit_predict(m, tr, te)
    bet, side_x, ret = returns(te, p, (kind, float(t)))
    r = ret[bet]
    lo, hi = boot_mean(r, rng, 10000)
    hit = np.where(side_x, y == 1, y == 0)[bet]
    wl, wh = wilson(int(hit.sum()), int(bet.sum()))
    be = (1 / np.where(side_x, te.o_x, te.o_o))[bet]
    out.append({"section": "frozen_rule", "slice": "all", "model": fz["rule"], "n": int(bet.sum()),
                "hit": hit.mean(), "hit_lo": wl, "hit_hi": wh, "mean_breakeven": be.mean(), "roi": r.mean(),
                "roi_lo": lo, "roi_hi": hi, "price": "Pinnacle close (2026: OddsPortal average close)"})
    for book in ("PS", "Avg", "B365", "Max"):
        pr = price_at(te, side_x, book)
        k = bet & np.isfinite(pr)
        rb = np.where(np.where(side_x, y == 1, y == 0), pr - 1, -1.0)[k]
        blo, bhi = boot_mean(rb, rng, 5000)
        out.append({"section": "frozen_rule_by_price", "slice": book, "model": fz["rule"], "n": int(k.sum()),
                    "roi": rb.mean(), "roi_lo": blo, "roi_hi": bhi,
                    "price": {"PS": "Pinnacle close", "Avg": "OddsPortal average close", "B365": "Bet365 close",
                              "Max": "best close across books (optimistic, not one takeable book)"}[book]})
    for Y in sorted(te.year.unique()):
        k = bet & (te.year.to_numpy() == Y)
        out.append({"section": "frozen_rule_by_year", "slice": str(Y), "model": fz["rule"], "n": int(k.sum()),
                    "roi": ret[k].mean() if k.any() else np.nan})
    # 3) the residual: does anything add to the close on the test years? (descriptive refit on test years)
    for name in ("blend", "blend_v2"):
        X, l2 = design(te, name)
        b, se = fit_logistic(X, y, l2=l2)
        labels = ["logit_q", "logit_p_model", "s_v2"][:len(b)]
        for lab, bb, ss in zip(labels, b, se):
            out.append({"section": "residual_test_years_refit", "slice": name, "model": lab, "n": n,
                        "coef": bb, "se": ss, "z": bb / ss})
    # offset test of the v2 features alone given the close (likelihood-ratio)
    off = logit(te.q.to_numpy())
    b0, _ = fit_logistic(off[:, None], y)
    l0 = ll(sig(off * b0[0]), y).sum()
    Xs = np.column_stack([off, te[DIFFS].to_numpy()])
    b1, se1 = fit_logistic(Xs, y)
    l1 = ll(sig(Xs @ b1), y).sum()
    out.append({"section": "residual_test_years_refit", "slice": "LR test: 14 v2 features given the close",
                "model": "chi2_14", "n": n, "coef": 2 * (l0 - l1), "se": np.nan, "z": np.nan})
    for c, bb, ss in zip(DIFFS, b1[1:], se1[1:]):
        out.append({"section": "residual_test_years_refit", "slice": "v2 features given the close", "model": c,
                    "n": n, "coef": bb, "se": ss, "z": bb / ss})
    res = pd.DataFrame(out)
    res.to_csv(RES / "market_test.csv", index=False)
    # 4) favourite-longshot bias by tier and surface: dev and test (market only, descriptive)
    fl = pd.concat([flb_table(tr).assign(period="dev 2016-2022"), flb_table(te).assign(period="test 2023-2026")])
    fl.to_csv(RES / "market_flb.csv", index=False)
    # FLB slope (a in logit p = a logit q) by tier and surface, dev and test
    srows = []
    for per, dd in (("dev 2016-2022", tr), ("test 2023-2026", te)):
        for col in ("tier", "surface", None):
            groups = dd.groupby(col).groups.items() if col else [("all", dd.index)]
            for g, s in groups:
                x = dd.loc[s]
                b, se = fit_logistic(logit(x.q.to_numpy())[:, None], x.y.to_numpy())
                srows.append({"period": per, "group": col or "all", "value": g, "n": len(x),
                              "flb_slope": b[0], "se": se[0], "margin": x.margin.mean()})
    pd.DataFrame(srows).to_csv(RES / "market_flb_slopes.csv", index=False)
    # calibration deciles of market and selected model on test
    cal = []
    for m in ("market", fz["model"]):
        p = preds[m]
        qs = np.quantile(p, np.linspace(0, 1, 11))
        ix = np.clip(np.searchsorted(qs, p, side="right") - 1, 0, 9)
        for k in range(10):
            s = ix == k
            cal.append({"model": m, "decile": k + 1, "n": int(s.sum()), "mean_p": p[s].mean(), "obs": y[s].mean()})
    pd.DataFrame(cal).to_csv(RES / "market_test_calibration.csv", index=False)
    print(res.to_string(max_rows=200))
    print(pd.DataFrame(srows).to_string())
    _sim_write()


# ------------------------------------------------------------------ book-line rows (owner's logged games lines)
def booklines():
    """Applies the deployable shift to the owner's logged tennis games lines (BOOK_LINES; final exam, never tuned).
    Uses the edge agent's per-row p_base / p_v2 (same as v2's exam) and market_p = 0.5 at the request line."""
    fz = json.loads((RES / "market_frozen.json").read_text())
    k1, k2 = fz["deploy"]["k1_model_minus_market"], fz["deploy"]["k2_v2_shift"]
    b = pd.read_csv(EDGE_PRIV / "booklines_v2_rows.csv")
    b = b[b.family.isin(["HANDICAP", "TOTAL"]) & b.p_base.notna() & b.result.isin(["WIN", "LOSS"])].copy()
    lb, lv = logit(b.p_base), logit(b.p_v2)
    b["p_mkt"] = sig(k1 * lb + k2 * (lv - lb))
    b["win"] = (b.result == "WIN").astype(float)
    rows = []
    rng = np.random.default_rng(SEED + 2)
    for name, p in (("v2 (model only)", b.p_v2.to_numpy()), ("market-anchored (line = 50%)", b.p_mkt.to_numpy())):
        for thr in (0.0, 0.01, 0.03):
            s = np.abs(p - 0.5) > thr
            # bet the side the model prefers: logged rows come as both sides; keep rows with p > 0.5
            k = s & (p > 0.5)
            w = b.win.to_numpy()[k]
            lo, hi = wilson(int(w.sum()), int(k.sum()))
            ret = np.where(w == 1, 0.91, -1.0)
            games = b.game_key.to_numpy()[k]
            ug = np.unique(games)
            gi = {g: i for i, g in enumerate(ug)}
            gidx = np.array([gi[g] for g in games])
            bs = []
            for _ in range(5000):
                pick = rng.integers(0, len(ug), len(ug))
                cnt = np.bincount(pick, minlength=len(ug))
                wts = cnt[gidx]
                bs.append((ret * wts).sum() / max(wts.sum(), 1))
            DRAWS["bootstrap"] += 5000 * len(ug)
            rows.append({"model": name, "abs_p_minus_half_gt": thr, "bets": int(k.sum()),
                         "games": len(ug), "hit": w.mean() if len(w) else np.nan, "wilson_lo": lo, "wilson_hi": hi,
                         "roi_at_assumed_1.91": ret.mean() if len(ret) else np.nan,
                         "roi_lo": float(np.quantile(bs, 0.025)), "roi_hi": float(np.quantile(bs, 0.975)),
                         "mean_abs_p_minus_half": float(np.abs(p[k] - 0.5).mean()) if k.any() else np.nan})
    r = pd.DataFrame(rows)
    r.to_csv(RES / "market_booklines.csv", index=False)
    print(r.to_string())
    _sim_write()


def _sim_write():
    f = RES / "market_simulation.json"
    old = json.loads(f.read_text()) if f.exists() else {"bootstrap_draws": 0}
    old["bootstrap_draws"] = int(old.get("bootstrap_draws", 0)) + DRAWS["bootstrap"]
    old["note"] = "game-bootstrap resample draws (resampled indices) across dev/test/book-line runs"
    f.write_text(json.dumps(old, indent=1))
    DRAWS["bootstrap"] = 0


# ------------------------------------------------------------------ export deployable params
def export():
    fz = json.loads((RES / "market_frozen.json").read_text())
    slopes = pd.read_csv(RES / "market_flb_slopes.csv")
    X_labels = {"flb_ts": [f"lq*{t}" for t in TIERS] + [f"lq*{s}" for s in SURFS[1:]],
                "blend_v2": ["lq", "lm", "s_v2"], "blend": ["lq", "lm"], "flb": ["lq"],
                "blend_x": ["lq", "lm"] + DIFFS, "full": [f"lq*{t}" for t in TIERS] + [f"lq*{s}" for s in SURFS[1:]]
                + ["lm"] + DIFFS}
    params = {
        "version": "market-anchored tennis 2026-12-18",
        "demargin": fz["demargin"],
        "winner_model": fz["model"] if fz["model"] in X_labels else "blend_v2",
        "winner_fits": {m: {"labels": X_labels[m], "beta": fz["fits_2016_2022"][m]["beta"]}
                        for m in X_labels},
        "tiers": TIERS, "surfaces": SURFS,
        "deploy": fz["deploy"],
        "frozen_rule": fz["rule"],
        "note": "Fitted on 2016-2022 ATP/WTA tour match-winner closing prices (de-margined). Games handicap/total "
                "lines were never price-tested: their shift reuses the match-winner weights k1/k2 (an assumption).",
    }
    (HERE / "params_market.json").write_text(json.dumps(params, indent=1))
    print(json.dumps(params["deploy"], indent=1))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    steps = {"build": [build], "dev": [dev], "test": [test], "booklines": [booklines], "export": [export],
             "all": [build, dev, test, booklines, export]}[cmd]
    for f in steps:
        f()
