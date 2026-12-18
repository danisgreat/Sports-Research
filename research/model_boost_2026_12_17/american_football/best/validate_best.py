"""Out-of-time validation of the best American football model (predict_best.py), 18 December 2026.

    python validate_best.py            -> results/best_*.csv, results/best_simulation.json

What it checks, on the years each component was tested (development 2016/2017-2022, test 2023-01-01..2026-12-15):

  A. Score model (p_model), NFL only, with and without each information key. The v2 stage-4 coefficients are the
     committed walk-forward ones (params_v2/stage4.json: year Y uses a fit on 2013..Y-1). A missing key is filled the
     way predict_best fills it live:
       - QB missing   -> each team's usual starter (for games where the starter changed, the change/new/value inputs
                         are set to 0; where he did not change the inputs are already what "usual starter" gives);
       - Weather missing -> the stadium's average wind/cold for that month (outdoor), roof kept (it comes from the venue).
     Metrics: margin and total MAE, log loss of P(margin > k) and P(total > k) at k = centre + {-7,-3,0,3,7} + 0.5,
     winner Brier; game-bootstrap intervals for the test-year differences.

  B. Probability of the side at the line (what predict_best returns as p), test years 2023-2026, against the outcome
     at the closing line: score model v1 and v2 at the line, the market (de-margined closing price; 0.5 where no price),
     the market at an assumed 0.5 (no Price line), the frozen market-residual models (market/params/market_params.json,
     fitted on games up to 31 Dec 2022) with all inputs and with each input missing, and the composite that
     predict_best uses. Development-year (2017-2022 forward folds) scores are read from market/results.

  C. The WATCH rules (frozen rules whose test-year return interval includes 0 but whose return was positive with a
     Monte Carlo null p < 0.05), copied from the market and edge rounds' test tables (no new test-year betting run).

Inputs are private (~/sports_private_data/model_boost_2026_12_17/american_football/...); nothing is downloaded.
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
os.makedirs(RES, exist_ok=True)
sys.path.insert(0, PARENT)
import model as M  # noqa: E402
import experiments as Xp  # noqa: E402,F401  (edge.pmfs imports it)

PRIV = os.path.join(M.PRIV, "best")
os.makedirs(PRIV, exist_ok=True)
SEED = 20261218
BOOT = 10_000
DRAWS = {"n": 0}


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MK = _load("af_market_mod", os.path.join(PARENT, "market", "market.py"))   # read-only reuse
ED = _load("af_edge_mod", os.path.join(PARENT, "edge", "edge.py"))         # read-only reuse


def boot_diff(a, b, games, rng, B=BOOT):
    """Mean of (a - b) with a game-level bootstrap 95% interval."""
    v = np.asarray(a, float) - np.asarray(b, float)
    ok = np.isfinite(v)
    v, g = v[ok], np.asarray(games)[ok]
    ug, inv = np.unique(g, return_inverse=True)
    s = np.bincount(inv, weights=v, minlength=len(ug))
    c = np.bincount(inv, minlength=len(ug)).astype(float)
    n = len(ug)
    out = np.empty(B)
    step = max(1, int(5e6 // n))
    for i in range(0, B, step):
        k = min(step, B - i)
        ix = rng.integers(0, n, (k, n), dtype=np.int32)
        out[i:i + k] = s[ix].sum(1) / c[ix].sum(1)
    DRAWS["n"] += B * n
    return float(v.mean()), float(np.quantile(out, 0.025)), float(np.quantile(out, 0.975))


# ===================================================================================== A. score model, NFL ablation
def per_game_losses(d, pm, pt, cm, ct, idx):
    """Per-game mean log loss over the threshold grid (margin, total) and winner Brier, as Xp.prob_metrics."""
    m = (d.hs - d.as_).to_numpy(float)[idx]
    t = (d.hs + d.as_).to_numpy(float)[idx]
    off = np.array([-7, -3, 0, 3, 7]) + 0.5
    out = {}
    for name, pmf, sup, y, ctr in (("margin", pm[idx], M.MR, m, cm[idx]), ("total", pt[idx], M.TR, t, ct[idx])):
        k = np.floor(ctr)[:, None] + off
        p = np.clip(M.cdf_probs(pmf.astype(float), sup, k), 1e-6, 1 - 1e-6)
        o = (y[:, None] > k).astype(float)
        out[name + "_ll"] = -(o * np.log(p) + (1 - o) * np.log(1 - p)).mean(1)
    pw = M.cdf_probs(pm[idx].astype(float), M.MR, np.zeros((len(idx), 1)))[:, 0]
    pl = 1 - M.cdf_probs(pm[idx].astype(float), M.MR, -np.ones((len(idx), 1)))[:, 0]
    pwin = np.clip(pw / np.maximum(pw + pl, 1e-9), 1e-6, 1 - 1e-6)
    out["winner_brier"] = np.where(m != 0, (pwin - (m > 0)) ** 2, np.nan)
    return out


def score_model_ablation(rng):
    d = M.load()
    X = pd.read_parquet(os.path.join(ED.PRIV, "features_edge.parquet")).reindex(d.index)
    s2 = pd.read_parquet(os.path.join(M.PRIV, "folds/stage2.parquet"))
    v1 = dict(np.load(os.path.join(M.PRIV, "folds/new.npz")))
    v2c = dict(np.load(os.path.join(ED.PRIV, "folds/v2close.npz")))  # the edge round's final folds (04:15 UTC)
    v2o = dict(np.load(os.path.join(ED.PRIV, "folds/v2open.npz")))
    s4 = json.load(open(os.path.join(PARENT, "edge/params_v2/stage4.json")))["coefs"]
    yr = d.date.str[:4].astype(int).to_numpy()
    nfl = d.comp.eq("NFL").to_numpy() & np.isfinite(v1["pm"][:, 0]) & (yr >= 2016) & (yr <= 2026)
    rows = np.flatnonzero(nfl)
    # climate default for missing weather: stadium x month average of the clipped wind / cold inputs, outdoor games
    nv = pd.read_csv(os.path.join(M.PRIV, "closing", "nflverse_games_full.csv"), low_memory=False,
                     usecols=["game_id", "stadium_id"])
    st = d.source_ref.astype(str).map(dict(zip(nv.game_id.astype(str), nv.stadium_id.astype(str)))).fillna("")
    month = d.date.str[5:7].to_numpy()

    def design(Xv):
        out = {}
        for kind in ("m", "t"):
            A, names = ED.design(Xv, d, "NFL", kind, "close")
            out[kind] = (A, names)
        return out

    def adjust(Dsg):
        adj = {"m": np.zeros(len(d)), "t": np.zeros(len(d))}
        for kind in ("m", "t"):
            A, names = Dsg[kind]
            for Y in range(2016, 2027):
                te = rows[yr[rows] == Y]
                cf = s4[str(Y)][kind]
                b = np.array([cf.get(n, 0.0) for n in names])
                adj[kind][te] = A[te] @ b
        return adj

    full = design(X)
    # check: committed coefficients reproduce the stored v2close walk-forward means
    adj = adjust(full)
    mu_m_full = s2.ens_m.to_numpy(float) + adj["m"]
    mu_t_full = s2.ens_t.to_numpy(float) + adj["t"]
    err = float(np.nanmax(np.abs(mu_m_full[rows] - v2c["mu_m"][rows])) + np.nanmax(np.abs(mu_t_full[rows] - v2c["mu_t"][rows])))
    print("reproduction error of v2close means:", err, flush=True)
    Xq = X.copy()
    for s in ("h", "a"):
        ch = Xq[f"qb_change_{s}"].fillna(0).to_numpy() == 1
        for c in (f"qb_change_{s}", f"qb_new_{s}", f"qb_delta_{s}"):
            Xq.loc[ch, c] = 0.0

    def climate_fill(Dsg):
        A, names = Dsg["t"]
        A = A.copy()
        iw, ic, ii = names.index("wind"), names.index("cold"), names.index("indoor")
        key = pd.Series(st.to_numpy() + "|" + month)
        outdoor = A[:, ii] == 0
        have = outdoor & np.isfinite(X.wx_wind.to_numpy(float))
        for j in (iw, ic):
            mean = pd.Series(A[have, j]).groupby(key[have].to_numpy()).mean()
            fill = key.map(mean).to_numpy(float)
            A[outdoor, j] = np.nan_to_num(fill[outdoor], nan=float(A[have, j].mean()))
        return dict(Dsg, t=(A, names))

    variants = {"v2 all info": full, "v2 without QB": design(Xq), "v2 without weather": climate_fill(full),
                "v2 without QB or weather": climate_fill(design(Xq))}
    Z = {"v1 (score history only)": (v1["pm"], v1["pt"], v1["mu_m"], v1["mu_t"]),
         "v2 travel only (v2open)": (v2o["pm"], v2o["pt"], v2o["mu_m"], v2o["mu_t"])}
    for nm, Dsg in variants.items():
        a = adjust(Dsg)
        mm = s2.ens_m.to_numpy(float) + a["m"]
        mt = s2.ens_t.to_numpy(float) + a["t"]
        pm, pt = ED.pmfs(d, mm, mt, rows)
        Z[nm] = (pm, pt, mm, mt)
    cm, ct = v1["mu_m"], v1["mu_t"]
    mres = (d.hs - d.as_).to_numpy(float)
    tres = (d.hs + d.as_).to_numpy(float)
    out, per = [], {}
    for period, pk in (("development 2016-2022", yr <= 2022), ("test 2023-2026", yr >= 2023)):
        idx = rows[pk[rows]]
        for nm, (pm, pt, mm, mt) in Z.items():
            L = per_game_losses(d, pm, pt, cm, ct, idx)
            per[(period, nm)] = dict(L, mae_m=np.abs(mres[idx] - mm[idx]), mae_t=np.abs(tres[idx] - mt[idx]))
            out.append(dict(period=period, model=nm, games=len(idx), margin_mae=float(np.abs(mres[idx] - mm[idx]).mean()),
                            total_mae=float(np.abs(tres[idx] - mt[idx]).mean()),
                            margin_logloss=float(L["margin_ll"].mean()), total_logloss=float(L["total_ll"].mean()),
                            winner_brier=float(np.nanmean(L["winner_brier"]))))
        # differences vs the full model with game-bootstrap intervals
        for nm in Z:
            if nm == "v2 all info":
                continue
            a, b = per[(period, "v2 all info")], per[(period, nm)]
            for met in ("mae_m", "mae_t", "margin_ll", "total_ll", "winner_brier"):
                mean, lo, hi = boot_diff(a[met], b[met], idx, rng)
                out.append(dict(period=period, model=f"DIFF v2 all info minus [{nm}]", metric=met, diff=mean,
                                diff_lo=lo, diff_hi=hi, games=len(idx)))
    T = pd.DataFrame(out)
    T.to_csv(os.path.join(RES, "best_score_model_ablation.csv"), index=False)
    print(T.to_string(), flush=True)
    return T, err


# ================================================================== B. probability at the line (what p is), test years
def apply_fit(fit, X):
    z = np.full(len(X), fit["b0"])
    for c, m, s, b in zip(fit["cols"], fit["mu"], fit["sd"], fit["coef"]):
        z = z + b * ((X[c].to_numpy(float) if c in X else 0.0) - m) / s
    return 1 / (1 + np.exp(-z))


# The composite used by predict_best: the market-residual model is used for p only where its out-of-time log loss is
# below the market's BOTH on the test years AND on development forward folds + test years pooled; otherwise p is the
# market's probability. Information keys enter p only where their test-year ablation lowers log loss.
COMPOSITE = {"NFL SP": "market", "NFL TO": "market", "NCAA SP": "market", "NCAA TO": "residual", "NFL ML": "market"}


def _src(pooled, test_d):
    return "residual" if (pooled < 0 and test_d < 0) else "market"


def line_ablation(rng):
    PRM = json.load(open(os.path.join(PARENT, "market/params/market_params.json")))
    R = MK.load_rows()
    v2 = dict(np.load(os.path.join(ED.PRIV, "folds/v2close.npz")))
    out, sel = [], []
    devm = pd.read_csv(os.path.join(PARENT, "market/results/market_dev_models.csv"))
    tst = pd.read_csv(os.path.join(PARENT, "market/results/market_test_scores.csv"))
    for seg in ("NFL SP", "NFL TO", "NCAA SP", "NCAA TO"):
        grp, fam = seg.split()
        x = R[R.test & R.has_mod & R.grp.eq(grp) & R.fam.eq(fam)].reset_index(drop=True)
        y = np.where(x.res > 0, 1.0, np.where(x.res < 0, 0.0, np.nan))
        ok = np.isfinite(y)
        x, y = x[ok].reset_index(drop=True), y[ok]
        fit = PRM["segments"][seg]["fit"]

        def resid(xx):
            return apply_fit(fit, MK.design(xx, grp, fam))

        cand = {"score model v1 at the line": x.p_mod.to_numpy(float),
                "market (de-margined price; 0.5 if none)": x.p_mkt.to_numpy(float),
                "market assumed 0.5 (no Price line)": np.full(len(x), 0.5),
                "market-residual, all inputs": resid(x)}
        if grp == "NFL":
            r = x.row.to_numpy()
            if fam == "SP":
                vv = M.MR[None, :] + x.L.to_numpy(float)[:, None]
                pA, pB = (v2["pm"][r] * (vv > 0)).sum(1), (v2["pm"][r] * (vv < 0)).sum(1)
            else:
                LL = x.L.to_numpy(float)[:, None]
                pA, pB = (v2["pt"][r] * (M.TR[None, :] > LL)).sum(1), (v2["pt"][r] * (M.TR[None, :] < LL)).sum(1)
            cand["score model v2 at the line"] = pA / np.maximum(pA + pB, 1e-12)
            xp = x.copy()
            xp["p_mkt"] = 0.5
            cand["market-residual, Price missing"] = resid(xp)
            xq = x.copy()
            for s in ("h", "a"):
                ch = xq[f"qb_change_{s}"].to_numpy() == 1
                for c in (f"qb_change_{s}", f"qb_new_{s}", f"qb_delta_{s}"):
                    xq.loc[ch, c] = 0.0
            cand["market-residual, QB missing"] = resid(xq)
            if fam == "TO":
                xw = x.copy()
                xw["wind"], xw["temp"] = np.nan, np.nan
                xw.loc[xw.indoor == 1, ["wind", "temp"]] = [0.0, 70.0]
                cand["market-residual, Weather missing"] = resid(xw)
        xn = x.copy()
        xn["neutral"] = 0.0
        cand["market-residual, Venue (neutral) missing"] = resid(xn)
        # composite = what predict_best returns as p
        comp_src = COMPOSITE[seg]
        cand["BEST (predict_best p)"] = cand["market-residual, all inputs"] if comp_src == "residual" else \
            cand["market (de-margined price; 0.5 if none)"]
        games = x.row.to_numpy()
        pmk = x.p_mkt.to_numpy(float)
        llm = MK.scores(y, pmk, pmk)[1]
        best_ll = MK.scores(y, cand["BEST (predict_best p)"], pmk)[0]
        for nm, p in cand.items():
            ll, _, br, brm = MK.scores(y, p, pmk)
            dm = boot_diff(ll, llm, games, rng)
            db = boot_diff(best_ll, ll, games, rng) if nm != "BEST (predict_best p)" else (0.0, 0.0, 0.0)
            out.append(dict(segment=seg, candidate=nm, n=len(y), logloss=float(ll.mean()), brier=float(br.mean()),
                            logloss_market=float(llm.mean()), d_vs_market=dm[0], d_vs_market_lo=dm[1],
                            d_vs_market_hi=dm[2], best_minus_this=db[0], best_minus_this_lo=db[1],
                            best_minus_this_hi=db[2]))
        # selection record (development forward folds 2017-2022 + test years)
        mdl = PRM["segments"][seg]["model"]
        dv = devm[(devm.segment == seg) & (devm.model == mdl)].iloc[0]
        tv = tst[tst.model.str.startswith(f"primary {seg} ")].iloc[0]
        pooled = (dv.d_logloss * dv.n + tv.d_logloss * tv.n) / (dv.n + tv.n)
        sel.append(dict(segment=seg, residual_model=mdl, dev_n=int(dv.n), dev_d_logloss_vs_market=dv.d_logloss,
                        test_n=int(tv.n), test_d_logloss_vs_market=tv.d_logloss, test_lo=tv.d_logloss_lo,
                        test_hi=tv.d_logloss_hi, pooled_d=pooled,
                        p_source=_src(pooled, tv.d_logloss), composite=comp_src))
    # NFL moneyline (WINNER contracts with a moneyline Price)
    mlx, MX = MK.ml_rows(R)
    te = mlx.test.to_numpy()
    x, Xm = mlx[te].reset_index(drop=True), MX[te].reset_index(drop=True)
    y = np.where(x.res > 0, 1.0, np.where(x.res < 0, 0.0, np.nan))
    ok = np.isfinite(y)
    x, Xm, y = x[ok].reset_index(drop=True), Xm[ok].reset_index(drop=True), y[ok]
    r = x.row.to_numpy()
    w, l_ = (v2["pm"][r] * (M.MR > 0)).sum(1), (v2["pm"][r] * (M.MR < 0)).sum(1)
    pmk = x.p_mkt.to_numpy(float)
    cand = {"score model v1": x.p_mod.to_numpy(float), "score model v2": w / (w + l_),
            "market (de-margined moneyline)": pmk,
            "moneyline blend (frozen)": apply_fit(PRM["moneyline"]["NFL"]["fit"], Xm)}
    cand["BEST (predict_best p)"] = pmk
    llm = MK.scores(y, pmk, pmk)[1]
    best_ll = MK.scores(y, pmk, pmk)[0]
    for nm, p in cand.items():
        ll, _, br, _ = MK.scores(y, p, pmk)
        dm = boot_diff(ll, llm, r, rng)
        db = boot_diff(best_ll, ll, r, rng)
        out.append(dict(segment="NFL ML", candidate=nm, n=len(y), logloss=float(ll.mean()), brier=float(br.mean()),
                        logloss_market=float(llm.mean()), d_vs_market=dm[0], d_vs_market_lo=dm[1], d_vs_market_hi=dm[2],
                        best_minus_this=db[0], best_minus_this_lo=db[1], best_minus_this_hi=db[2]))
    dv = pd.read_csv(os.path.join(PARENT, "market/results/market_dev_ml.csv"))
    dvb = dv[(dv.model == "blend")].iloc[0]
    tv = tst[tst.model.str.startswith("moneyline NFL")].iloc[0]
    n_dev = int(((mlx.dev) & mlx.season.ge(2017)).sum())
    pooled = ((dvb.logloss - dvb.logloss_mkt) * n_dev + tv.d_logloss * tv.n) / (n_dev + tv.n)
    sel.append(dict(segment="NFL ML", residual_model="blend", dev_n=n_dev, dev_d_logloss_vs_market=dvb.logloss - dvb.logloss_mkt,
                    test_n=int(tv.n), test_d_logloss_vs_market=tv.d_logloss, test_lo=tv.d_logloss_lo,
                    test_hi=tv.d_logloss_hi, pooled_d=pooled, p_source=_src(pooled, tv.d_logloss),
                    composite=COMPOSITE["NFL ML"]))
    T = pd.DataFrame(out)
    S = pd.DataFrame(sel)
    T.to_csv(os.path.join(RES, "best_line_ablation.csv"), index=False)
    S.to_csv(os.path.join(RES, "best_p_source_selection.csv"), index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 20):
        print(T.to_string(), flush=True)
        print(S.to_string(), flush=True)
    assert all(S.p_source == S.composite), "composite does not follow the rule"
    return T, S


# ======================================================================================== C. WATCH rules (copied)
WATCH = [
    # (name used in predict_best, source table, rule text in that table)
    ("college opening spread, predicted move >= 1.5", "market/results/market_test.csv", "opening NCAA SP move thr 1.5"),
    ("college opening total, predicted move >= 1.5", "market/results/market_test.csv", "opening NCAA TO move thr 1.5"),
    ("college totals residual, EV >= 0 at -110", "market/results/market_test.csv",
     "primary NCAA TO l2_0.003 ev>=0.0 (reference)"),
    ("college totals residual, frozen EV >= 0.05", "market/results/market_test.csv", "primary NCAA TO l2_0.003 ev>=0.05"),
    ("NFL totals residual, EV >= 0.02 at the real price", "market/results/market_test.csv",
     "primary NFL TO l2_0.003 ev>=0.02"),
]


def watch_table():
    rows = []
    for nm, f, rule in WATCH:
        t = pd.read_csv(os.path.join(PARENT, f))
        r = t[t.rule == rule].iloc[0]
        rows.append(dict(watch=nm, source=f, rule=rule, frozen=r.kind in ("primary", "opening"), bets=int(r.bets),
                         hit=r.hit, hit_lo=r.hit_lo, hit_hi=r.hit_hi, ret=r.roi, ret_lo=r.roi_lo, ret_hi=r.roi_hi,
                         mc_null_p=r.get("p_null_mc", np.nan), bonferroni_p=r.get("bonferroni_p", np.nan),
                         passed=bool(r.roi_lo > 0 and r.kind in ("primary", "opening"))))
    e = pd.read_csv(os.path.join(PARENT, "edge/results/edge_test_run2_fcsfix.csv"))  # the disclosed second run
    h4 = e[e.astype(str).apply(lambda s: s.str.startswith("H4")).any(axis=1)]
    if len(h4):
        r = h4.iloc[0]
        g = lambda *ks: next((r[k] for k in ks if k in r.index), np.nan)  # noqa: E731
        rows.append(dict(watch="college opener, model differs from the opener by >= 0.08 (edge H4)",
                         source="edge/results/edge_test_run2_fcsfix.csv", rule="H4", frozen=True, bets=g("bets", "n"),
                         hit=g("hit", "hit_rate"), hit_lo=g("hit_lo", "wilson_lo"), hit_hi=g("hit_hi", "wilson_hi"),
                         ret=g("ret", "roi", "return"), ret_lo=g("ret_lo", "roi_lo", "return_lo"),
                         ret_hi=g("ret_hi", "roi_hi", "return_hi"), mc_null_p=np.nan, bonferroni_p=np.nan, passed=False))
    T = pd.DataFrame(rows)
    T.to_csv(os.path.join(RES, "best_watch_rules.csv"), index=False)
    print(T.to_string(), flush=True)
    return T


def consistency(rng, n_per=8):
    """predict_best itself, replayed as of each game's date, against the composite p used above (sampled test games).
    The college totals p must equal the frozen residual model on the stored walk-forward forecast; spreads and NFL
    totals must equal the market's 0.5 (no price given)."""
    sys.path.insert(0, os.path.abspath(os.path.join(PARENT, "../../..")))
    import predict_best as PB
    PRM = json.load(open(os.path.join(PARENT, "market/params/market_params.json")))
    d = M.load()
    R = MK.load_rows()
    out = []
    for seg in ("NCAA TO", "NCAA SP", "NFL TO"):
        grp, fam = seg.split()
        x = R[R.test & R.has_mod & R.grp.eq(grp) & R.fam.eq(fam) & (R.res != 0)].reset_index(drop=True)
        x = x.iloc[rng.choice(len(x), n_per, replace=False)]
        for _, r in x.iterrows():
            g = d.iloc[int(r.row)]
            comp = {"NCAA FBS": "NCAAF", "NCAA FCS": "NCAA FCS", "NFL": "NFL"}[g.comp]
            game = dict(sport="American Football", competition=comp, home=g.home_name, away=g.away_name,
                        scheduled_start=f"{g.date}T13:00:00-05:00", neutral=bool(g.neutral), info={})
            L = float(r.L)
            if fam == "SP":
                cs = [dict(label="L1", family="HANDICAP", side="HOME", line=str(L)),
                      dict(label="L1", family="HANDICAP", side="AWAY", line=str(-L))]
            else:
                cs = [dict(label="L2", family="TOTAL", side="OVER", line=str(L)),
                      dict(label="L2", family="TOTAL", side="UNDER", line=str(L))]
            rows = PB.predict(game, cs, as_of=g.date)
            pA = rows[0]["p"] / (1 - rows[0].get("p_push", 0.0))
            want = float(apply_fit(PRM["segments"][seg]["fit"], MK.design(pd.DataFrame([r]), grp, fam))[0]) \
                if COMPOSITE[seg] == "residual" else 0.5
            pmod = rows[0]["p_model"] / (1 - rows[0].get("p_push", 0.0))
            out.append(dict(segment=seg, date=g.date, home=g.home_name, away=g.away_name, line=L,
                            predict_best_p=pA, composite_p=want, abs_diff=abs(pA - want),
                            predict_best_p_model=pmod, walk_forward_p_model=float(r.p_mod) if grp != "NFL" else np.nan))
            print(out[-1], flush=True)
    T = pd.DataFrame(out)
    T.to_csv(os.path.join(RES, "best_consistency.csv"), index=False)
    return T


def main():
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    A, err = score_model_ablation(rng)
    B, S = line_ablation(rng)
    watch_table()
    K = consistency(rng)
    print("consistency: max |predict_best p - composite p| =", K.abs_diff.max())
    json.dump(dict(draws=DRAWS["n"], bootstrap_resamples=BOOT, v2_reproduction_max_error=err,
                   run=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), seconds=round(time.time() - t0, 1)),
              open(os.path.join(RES, "best_simulation.json"), "w"), indent=1)
    print("draws", DRAWS["n"], "seconds", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
