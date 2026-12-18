"""Out-of-time validation of the rugby union best model (predict_best.py), 18 December 2026.

    OMP_NUM_THREADS=1 python3 validate_best.py            # every stage
    OMP_NUM_THREADS=1 python3 validate_best.py base       # one stage: base | market | altlines | quotes | winner | watch | check

What it checks (BEST_SPEC.md, item 3): on the years each component was tested, predict_best is at least as good as each
component it uses, and what each information key is worth (ablation: the same games with the key present and absent).

* Components and their held-out years
  - base score model (../predict.py): walk-forward, refit each 1 January; confirmation years 2021-2026 (REPORT.md).
  - market round (../market/predict_market.py): development <= 2022-12-31, test 2023-01-01..2026-12-15 (REPORT_MARKET.md).
* predict_best's probability is computed here with the SAME function it uses live (predict_best.combine_pair), fed with
  the walk-forward model probabilities and the historical prices; stage `check` runs predict_best.predict() itself on
  real test-year games (as_of replays) and confirms it gives the same numbers.
* Nothing here is fitted on test years. The only new fitted piece considered in this round (an opening-to-latest-quote
  move term, stage `quotes`) is fitted on development years and kept only if it is not worse on the test years.

Private inputs (never committed): ~/sports_private_data/model_boost_2026_12_17/rugby_union/{games.csv,
fold_predictions.npz, market/games_market.pkl, market/book_rows.pkl, market/history.pkl}. Writes results/best_*.csv
(aggregates only) and private per-game frames to ~/sports_private_data/model_boost_2026_12_17/rugby_union/best/.
"""
from __future__ import annotations

import inspect
import json
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
UP = HERE.parent
ROOT = UP.parents[2]
for p in (HERE, UP / "market", UP, ROOT):
    sys.path.insert(0, str(p))

import model as M  # noqa: E402
import market as MK  # noqa: E402  (../market/market.py: orient, settle, periods)

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_union"
OUT = PRIV / "best"
RES = HERE / "results"
SEED = 20261218
B_BOOT = 5000
DRAWS = {"n": 0}


# ======================================================================================================== helpers
def ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def boot_mean_diff(a, b, groups=None, rng=None, B=B_BOOT):
    """Mean of a-b with a (game-)bootstrap 95% interval."""
    d = np.asarray(a, float) - np.asarray(b, float)
    if groups is not None:
        s = pd.Series(d).groupby(np.asarray(groups)).agg(["sum", "count"])
        gs, gc = s["sum"].to_numpy(), s["count"].to_numpy(float)
    else:
        gs, gc = d, np.ones_like(d)
    if len(gs) < 2:
        return float(d.mean()) if len(d) else np.nan, np.nan, np.nan
    idx = rng.integers(0, len(gs), (B, len(gs)))
    DRAWS["n"] += idx.size
    bs = gs[idx].sum(1) / gc[idx].sum(1)
    return float(d.mean()), float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))


def roi_boot(prof, groups, rng, B=B_BOOT):
    prof = np.asarray(prof, float)
    if len(prof) == 0:
        return np.nan, np.nan, np.nan
    s = pd.Series(prof).groupby(np.asarray(groups)).agg(["sum", "count"])
    gs, gc = s["sum"].to_numpy(), s["count"].to_numpy(float)
    idx = rng.integers(0, len(gs), (B, len(gs)))
    DRAWS["n"] += idx.size
    bs = gs[idx].sum(1) / gc[idx].sum(1)
    return float(prof.mean()), float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))


def orient_games():
    G = pd.read_pickle(PRIV / "market/games_market.pkl")
    O = MK.orient(G)
    return O


# ============================================================================== stage base: Venue / Rest ablation
def _run_ratings_with_home_edge():
    """model.run_ratings, unchanged except that output column 10 carries the home edge the engine WOULD add if the
    game were not flagged neutral (competition edge + team home edge): what a request without its Venue line gets."""
    src = inspect.getsource(M.run_ratings)
    old = "home.get(c, p.home0), 0, 0)"
    assert src.count(old) == 1
    src = src.replace(old, "home.get(c, p.home0), home.get(c, p.home0) + th.get(a, 0.0), 0)")
    src = src.replace("def run_ratings(", "def run_ratings_h(")
    ns = dict(M.__dict__)
    exec(compile(src, "run_ratings_h", "exec"), ns)
    return ns["run_ratings_h"]


def stage_base():
    """Walk-forward of the base model (same code path as model.predict_points: engines online, ridge refit each
    1 January on earlier games) with, for every test game, three extra predictions made from the SAME fitted models:
      no_venue : a neutral-venue game treated as a home game of the first-named side (request without 'Venue: ... (neutral)')
      no_rest  : rest days unknown (both sides set to the training median)
      neither  : both missing
    Distributions per year are fitted on earlier years' (full-information) out-of-time predictions only."""
    import validate as V
    t0 = time.time()
    cfg = json.loads((UP / "params/config.json").read_text())
    d = M.load_games()
    rr = _run_ratings_with_home_edge()
    om = rr(d, M.Params(**cfg["engines"]["margin"]))
    ot = rr(d, M.Params(**cfg["engines"]["total"]))
    x = M.design_x(d)
    neutral = d.neutral.to_numpy().astype(bool)
    rest = M.rest_days(d)
    med = float(np.median(rest[d.lane.eq("15s").to_numpy()]))
    variants = {}
    # full information
    variants["full"] = (d, om, ot, x, rest)
    # no venue: engines add the home edge; the ridge sees neutral=0; the design row's 'not neutral' flag becomes 1
    om_nv, ot_nv = om.copy(), ot.copy()
    for o in (om_nv, ot_nv):
        h = np.where(neutral, o[:, 10], 0.0)
        o[:, 0] += h / 2
        o[:, 1] -= h / 2
    x_nv = x.copy()
    x_nv[neutral, 0] = 1.0
    d_nv = d.assign(neutral=0.0)
    variants["no_venue"] = (d_nv, om_nv, ot_nv, x_nv, rest)
    rest_c = np.full_like(rest, med)
    variants["no_rest"] = (d, om, ot, x, rest_c)
    variants["neither"] = (d_nv, om_nv, ot_nv, x_nv, rest_c)
    mats = {k: M.feature_blocks(v[0], v[1], v[2], v[3], cfg["comps"], rest=v[4]) for k, v in variants.items()}
    y = d.date.str[:4].astype(int).to_numpy()
    known = d.day.to_numpy() + 1
    lane = d.lane.eq("15s").to_numpy()
    m, t = d.margin.to_numpy(float), d.total.to_numpy(float)
    preds = {k: [v[2].copy(), v[3].copy()] for k, v in mats.items()}      # engines-only default (7s / early years)
    XM, XT = mats["full"][0], mats["full"][1]
    for yr in range(2010, 2027):
        start = date(yr, 1, 1).toordinal()
        tr = lane & (known <= start) & (y >= cfg["train_from"])
        te = lane & (y == yr)
        if tr.sum() < 1000 or not te.any():
            continue
        rm = M.ridge_fit(XM[tr], m[tr], cfg["alpha_m"])
        rt = M.ridge_fit(XT[tr], t[tr], cfg["alpha_t"])
        for k, v in mats.items():
            preds[k][0][te] = M.ridge_apply(rm, v[0][te])
            preds[k][1][te] = M.ridge_apply(rt, v[1][te])
    f = np.load(PRIV / "fold_predictions.npz")
    same = np.nanmax(np.abs(preds["full"][0] - f["pm"])), np.nanmax(np.abs(preds["full"][1] - f["pt"]))
    print(f"base: walk-forward reproduces fold_predictions.npz to {same[0]:.2e} / {same[1]:.2e} points")
    comp = (d.lane + "/" + d.competition).to_numpy()
    years = list(range(2010, 2027))
    dists = V.dist_by_year(d, preds["full"][0], preds["full"][1], years)
    # P(home wins | not drawn) and P(home covers | consensus close) per variant; outcome rows only
    O = orient_games()
    O = O[O.matched & O.ix.notna()].copy()
    O["ix"] = O.ix.astype(int)
    rows = []
    rng = np.random.default_rng(SEED)
    per_game = dict(ix=np.arange(len(d)), year=y, comp=comp, neutral=neutral, margin=m, total=t)
    for k in variants:
        per_game[f"pm_{k}"], per_game[f"pt_{k}"] = preds[k][0], preds[k][1]
    pg = pd.DataFrame(per_game)
    pg.to_pickle(OUT / "base_ablation_games.pkl")
    win = {k: np.full(len(d), np.nan) for k in variants}
    cov = {k: np.full(len(d), np.nan) for k in variants}
    over = {k: np.full(len(d), np.nan) for k in variants}
    Lh = np.full(len(d), np.nan)
    Lt = np.full(len(d), np.nan)
    Lh[O.ix.to_numpy()] = O.L.to_numpy()
    Lt[O.ix.to_numpy()] = O.to_line.to_numpy()
    for yr in years:
        k = (y == yr) & lane
        for v in variants:
            fm, ft = M.pmfs(dists[yr], preds[v][0][k], preds[v][1][k], comp[k])
            pw, _ = M.prob_over(fm, M.MGRID, 0.0)
            pl, pz = M.prob_over(fm, M.MGRID, -0.0 - 1e-12)
            dr = (fm * (M.MGRID[None, :] == 0)).sum(1)
            win[v][k] = pw / np.clip(1 - dr, 1e-9, None)
            a, b = M.prob_over(fm, M.MGRID, np.nan_to_num(-Lh[k]))
            cov[v][k] = np.where(np.isfinite(Lh[k]), a / np.clip(1 - b, 1e-9, None), np.nan)
            a, b = M.prob_over(ft, M.TGRID, np.nan_to_num(Lt[k]))
            over[v][k] = np.where(np.isfinite(Lt[k]), a / np.clip(1 - b, 1e-9, None), np.nan)
    ywin = np.where(m > 0, 1.0, np.where(m < 0, 0.0, np.nan))
    ycov = MK.settle(m + Lh)
    yover = MK.settle(t - Lt)
    for span, (y0, y1) in {"confirmation 2021-2026": (2021, 2026), "market test 2023-2026": (2023, 2026),
                           "walk-forward 2016-2026": (2016, 2026),
                           "engine-tuning years 2010-2015 (only years with neutral-flagged games)": (2010, 2015)}.items():
        for subset, sel in (("all 15s games", np.ones(len(d), bool)), ("neutral-venue games", neutral)):
            base_k = lane & (y >= y0) & (y <= y1) & sel & np.isfinite(m)
            if span.startswith("market"):
                base_k &= np.isfinite(Lh) | np.isfinite(Lt)
            for v in ("no_venue", "no_rest", "neither"):
                if not base_k.any():
                    continue
                r = dict(stage="base", span=span, subset=subset, ablation=f"{v} vs full", n_games=int(base_k.sum()))
                for name, full, ab in (("margin_abs_err", np.abs(m - preds["full"][0]), np.abs(m - preds[v][0])),
                                       ("total_abs_err", np.abs(t - preds["full"][1]), np.abs(t - preds[v][1]))):
                    kk = base_k & np.isfinite(full) & np.isfinite(ab)
                    r[f"{name}_full"] = float(full[kk].mean())
                    r[f"{name}_diff"], r[f"{name}_diff_lo"], r[f"{name}_diff_hi"] = boot_mean_diff(ab[kk], full[kk], rng=rng)
                for name, P_, Y in (("winner_logloss", win, ywin), ("handicap_logloss_at_close", cov, ycov),
                                    ("total_logloss_at_close", over, yover)):
                    kk = base_k & np.isfinite(P_["full"]) & np.isfinite(P_[v]) & np.isfinite(Y)
                    if kk.sum() < 20:
                        continue
                    a_, b_ = ll(P_[v][kk], Y[kk]), ll(P_["full"][kk], Y[kk])
                    r[f"{name}_n"] = int(kk.sum())
                    r[f"{name}_full"] = float(b_.mean())
                    r[f"{name}_diff"], r[f"{name}_diff_lo"], r[f"{name}_diff_hi"] = boot_mean_diff(a_, b_, rng=rng)
                rows.append(r)
    R = pd.DataFrame(rows)
    R.to_csv(RES / "best_ablation_base.csv", index=False)
    print(f"base: rest median {med}, {neutral[lane].sum()} neutral 15s games; {time.time() - t0:.0f}s")
    return R



# ====================================================================== helpers shared by the market-based stages
def _pb():
    import predict_best as PB
    return PB


def devig(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return (1 / a) / (1 / a + 1 / b)


def model_win_probs(ix, year, shift=None, L=None):
    """Walk-forward P(home wins) and P(draw at 80) for fit-table rows ix (distributions fitted on earlier years).
    shift: points added to the margin projection (lineup term C4); L: home line, to also return P(home covers | decided)."""
    import validate as V
    d = M.load_games()
    f = np.load(PRIV / "fold_predictions.npz")
    pm, pt = f["pm"], f["pt"]
    comp = (d.lane + "/" + d.competition).to_numpy()
    yrs = sorted(set(int(v) for v in year))
    dists = V.dist_by_year(d, pm, pt, yrs)
    pw, pd_, pc = np.full(len(ix), np.nan), np.full(len(ix), np.nan), np.full(len(ix), np.nan)
    sh = np.zeros(len(ix)) if shift is None else np.asarray(shift, float)
    for yr in yrs:
        k = np.asarray(year) == yr
        fm, _ = M.pmfs(dists[yr], pm[ix[k]] + sh[k], pt[ix[k]], comp[ix[k]])
        pw[k] = (fm * (M.MGRID[None, :] > 0)).sum(1)
        pd_[k] = (fm * (M.MGRID[None, :] == 0)).sum(1)
        if L is not None:
            a, b = M.prob_over(fm, M.MGRID, -np.asarray(L, float)[k])
            pc[k] = a / np.clip(1 - b, 1e-9, None)
    return (pw, pd_) if L is None else (pw, pd_, pc)


def score_rows(rows, fam, per, variant, p, y, ref=None, rng=None, extra=None):
    p, y = np.asarray(p, float), np.asarray(y, float)
    k = np.isfinite(p) & np.isfinite(y)
    r = dict(family=fam, period=per, variant=variant, n=int(k.sum()), logloss=float(ll(p[k], y[k]).mean()),
             brier=float(np.mean((p[k] - y[k]) ** 2)))
    if ref is not None:
        rp = np.asarray(ref, float)
        kk = k & np.isfinite(rp)
        r["logloss_minus_best"], r["lo"], r["hi"] = boot_mean_diff(ll(p[kk], y[kk]), ll(rp[kk], y[kk]), rng=rng)
    if extra:
        r.update(extra)
    rows.append(r)


def single_book_p(O, mkt):
    """De-margined probability of side a (Kaggle orientation) from ONE book at the consensus line: bet365 when it
    quotes that line, else the book quoting most lines overall (what a one-book request supplies)."""
    bk = pd.read_pickle(PRIV / "market/book_rows.pkl")
    bk = bk[bk.mkt.eq(mkt)]
    col = "sp_line" if mkt == "spread" else "to_line"
    x = bk.merge(O[["game_id", col]], on="game_id")
    x = x[np.isclose(x.line, x[col])]
    freq = bk.bookmaker.value_counts()
    x["rank"] = np.where(x.bookmaker.eq("bet365"), -1, x.bookmaker.map(freq).rank(ascending=False, method="dense"))
    x = x.sort_values(["game_id", "rank", "bookmaker"]).groupby("game_id").head(1)
    return O.game_id.map(x.set_index("game_id").pnv), O.game_id.map(x.set_index("game_id").bookmaker)


# ============================================================ stage market: best vs components, Price / Book ablation
def stage_market():
    PB = _pb()
    rng = np.random.default_rng(SEED + 1)
    O = orient_games()
    O = O[O.per.isin(["dev", "test"])].copy()
    rows, roi_rows = [], []
    for fam, L, pa, pb, pmod, ycol in (("HANDICAP", "L", "sp_avg_h", "sp_avg_aw", "pmod_h", None),
                                       ("TOTAL", "to_line", "to_avg_a", "to_avg_b", "pmod_o", None)):
        s = O[O[L].notna() & O[pa].notna() & O[pb].notna()].copy()
        y = MK.settle(s.margin + s.L) if fam == "HANDICAP" else MK.settle(s.total - s.to_line)
        p_avg = devig(s[pa], s[pb])                                   # a request quoting the average book price
        p_best = np.array([PB.combine(fam, v, 0.5)[0] for v in p_avg])
        mkt = "spread" if fam == "HANDICAP" else "total"
        one, onebook = single_book_p(s, mkt)
        one = np.where(s.flipped & (fam == "HANDICAP"), 1 - one, one)
        p_one = np.array([PB.combine(fam, v, 0.5)[0] if np.isfinite(v) else np.nan for v in one])
        p_none = np.array([PB.combine(fam, None, 0.5)[0] for _ in range(len(s))])
        has_model = s[pmod].notna().to_numpy()
        for per in ("dev", "test"):
            k = (s.per.eq(per)).to_numpy() & np.isfinite(y)
            km = k & has_model
            span = "2016-2022 (dev)" if per == "dev" else "2023-01-01..2026-12-15 (test)"
            for sub, kk in (("all priced games", k), ("games with a model prediction", km)):
                ex = dict(span=span, subset=sub)
                score_rows(rows, fam, per, "BEST: predict_best with Price (average book price at the consensus line)",
                           p_best[kk], y[kk], extra=ex)
                score_rows(rows, fam, per, "component: market round (predict_market V0) = same function", p_best[kk], y[kk],
                           p_best[kk], rng, ex)
                score_rows(rows, fam, per, "ablation: Price from ONE book (bet365 if quoted)", p_one[kk], y[kk], p_best[kk], rng,
                           dict(ex, n_books=int(np.isfinite(p_one[kk]).sum())))
                score_rows(rows, fam, per, "ablation: no Price (market_p 0.5 assumed)", p_none[kk], y[kk], p_best[kk], rng, ex)
                if sub.startswith("games with"):
                    score_rows(rows, fam, per, "component: base score model only (p_model)", s[pmod].to_numpy()[kk], y[kk],
                               p_best[kk], rng, ex)
            # Book / line shopping: every side at the consensus line, average vs best price (flat stakes)
            for side, yy, pav, pbe in (("a", y, s[pa], s["sp_best_h" if fam == "HANDICAP" else "to_best_a"]),
                                       ("b", 1 - y, s[pb], s["sp_best_aw" if fam == "HANDICAP" else "to_best_b"])):
                kk = k & np.isfinite(yy)
                g = s.game_id.to_numpy()[kk]
                pr_avg = MK.profit(yy[kk], pav.to_numpy()[kk])
                pr_best = MK.profit(yy[kk], pbe.to_numpy()[kk])
                roi_rows.append(dict(family=fam, period=per, side=side, bets=int(kk.sum()),
                                     roi_avg=float(pr_avg.mean()), roi_best=float(pr_best.mean()),
                                     gain=float((pr_best - pr_avg).mean())))
            kk = k
            g = np.r_[s.game_id.to_numpy()[kk], s.game_id.to_numpy()[kk]]
            ya, yb = y[kk], 1 - y[kk]
            pr_avg = np.r_[MK.profit(ya, s[pa].to_numpy()[kk]), MK.profit(yb, s[pb].to_numpy()[kk])]
            bcol = ("sp_best_h", "sp_best_aw") if fam == "HANDICAP" else ("to_best_a", "to_best_b")
            pr_best = np.r_[MK.profit(ya, s[bcol[0]].to_numpy()[kk]), MK.profit(yb, s[bcol[1]].to_numpy()[kk])]
            ok = np.isfinite(np.r_[ya, yb])
            m_, lo, hi = boot_mean_diff(pr_best[ok], pr_avg[ok], g[ok], rng)
            ra = roi_boot(pr_avg[ok], g[ok], rng)
            rb = roi_boot(pr_best[ok], g[ok], rng)
            roi_rows.append(dict(family=fam, period=per, side="both (every side, flat stake)", bets=int(ok.sum()),
                                 roi_avg=ra[0], roi_avg_lo=ra[1], roi_avg_hi=ra[2], roi_best=rb[0], roi_best_lo=rb[1],
                                 roi_best_hi=rb[2], gain=m_, gain_lo=lo, gain_hi=hi,
                                 mean_books_at_line=float(s.sp_n_at.to_numpy()[kk].mean() if fam == "HANDICAP" else s.to_n_at.to_numpy()[kk].mean())))
    # WINNER
    s = O[O.h2h_ph.notna() & O.matched & O.ix.notna() & O.margin.ne(0) & O.margin.notna()].copy()
    s["ix"] = s.ix.astype(int)
    pw, pdr = model_win_probs(s.ix.to_numpy(), s.year.to_numpy())
    pcond = pw / np.clip(1 - pdr, 1e-9, None)
    y = (s.margin > 0).astype(float).to_numpy()
    pm2 = (s.h2h_ph / (s.h2h_ph + s.h2h_pa)).to_numpy()
    p_best = np.array([PB.combine("WINNER", a, b, c)[0] for a, b, c in zip(pm2, pcond, pw)])
    p_nop = np.array([PB.combine("WINNER", None, b, c)[0] for b, c in zip(pcond, pw)])
    for per in ("dev", "test"):
        k = s.per.eq(per).to_numpy()
        span = "2008-2022 (dev: the blend was fitted here)" if per == "dev" else "2023-01-01..2026-12-15 (test)"
        ex = dict(span=span, subset="matched games with 1x2 prices, not drawn")
        score_rows(rows, "WINNER", per, "BEST: predict_best with Price (winner blend)", p_best[k], y[k], extra=ex)
        score_rows(rows, "WINNER", per, "component: market round blend (predict_market V1) = same coefficients", p_best[k],
                   y[k], p_best[k], rng, ex)
        score_rows(rows, "WINNER", per, "component: market only (1x2 de-margined to 2-way)", pm2[k], y[k], p_best[k], rng, ex)
        score_rows(rows, "WINNER", per, "component: base score model only = ablation: no Price", p_nop[k], y[k], p_best[k], rng, ex)
    R = pd.DataFrame(rows)
    R.to_csv(RES / "best_components.csv", index=False)
    pd.DataFrame(roi_rows).to_csv(RES / "best_line_shopping.csv", index=False)
    print(R[R.period.eq("test")][["family", "subset", "variant", "n", "logloss", "logloss_minus_best", "lo", "hi"]]
          .round(5).to_string())
    return R


# ============================================== stage altlines: is Price needed when the request's line is not the main one
def stage_altlines():
    import closing as CL
    rng = np.random.default_rng(SEED + 2)
    O = orient_games()
    O = O[O.per.eq("test") & O.matched & O.ix.notna()].copy()
    bk = pd.read_pickle(PRIV / "market/book_rows.pkl")
    x = bk[bk.game_id.isin(O.game_id)].groupby(["game_id", "mkt", "line"]).agg(pnv=("pnv", "mean"), books=("bookmaker", "nunique")).reset_index()
    x = x.merge(O[["game_id", "ix", "year", "flipped", "kmargin", "ktotal", "sp_line", "to_line"]], on="game_id")
    sp = x.mkt.eq("spread").to_numpy()
    x["main"] = np.where(sp, np.isclose(x.line, x.sp_line), np.isclose(x.line, x.to_line))
    z = pd.DataFrame(dict(ix=x.ix.astype(int), year=x.year, L=np.where(sp, np.where(x.flipped, -x.line, x.line), np.nan),
                          total_line=np.where(sp, np.nan, x.line)))
    z = CL.model_probs(z, _games_with_folds())
    ph = (z.p_home_cover / (1 - z.p_sp_push).clip(lower=1e-9)).to_numpy()
    ph = np.where(x.flipped, 1 - ph, ph)
    po = (z.p_over / (1 - z.p_to_push).clip(lower=1e-9)).to_numpy()
    x["pmod"] = np.where(sp, ph, po)
    x["y"] = MK.settle(np.where(sp, x.kmargin + x.line, x.ktotal - x.line))
    x["dist"] = (x.pnv - 0.5).abs()
    x.to_pickle(OUT / "altlines_test.pkl")
    rows = []
    for fam, mk in (("HANDICAP", "spread"), ("TOTAL", "total")):
        for sub, sel in (("main (consensus) line", x.main), ("other lines, market p within 0.40-0.60", ~x.main & x.dist.le(0.10)),
                         ("other lines, market p outside 0.40-0.60", ~x.main & x.dist.gt(0.10)), ("all quoted lines", x.main | ~x.main)):
            k = (x.mkt.eq(mk) & sel & x.y.notna() & x.pmod.notna()).to_numpy()
            ex = dict(span="2023-01-01..2026-12-15 (test)", subset=sub, games=int(x.game_id[k].nunique()))
            pb_ = x.pnv.to_numpy()
            score_rows(rows, fam, "test", "BEST: Price given at that line (books' mean de-margined p)", pb_[k], x.y[k], extra=ex)
            score_rows(rows, fam, "test", "ablation: no Price (market_p 0.5 assumed)", np.full(k.sum(), 0.5), x.y[k], pb_[k], rng, ex)
            score_rows(rows, fam, "test", "component: base score model at that line", x.pmod.to_numpy()[k], x.y[k], pb_[k], rng, ex)
    R = pd.DataFrame(rows)
    R.to_csv(RES / "best_altlines.csv", index=False)
    print(R[["family", "subset", "variant", "n", "logloss", "logloss_minus_best", "lo", "hi"]].round(4).to_string())
    return R


def _games_with_folds():
    d = M.load_games()
    f = np.load(PRIV / "fold_predictions.npz")
    d["pm"], d["pt"] = f["pm"], f["pt"]
    return d


# ===================================================== stage quotes: Opening vs Price vs Close (bet365 / WH / bwin moves)
def stage_quotes():
    """Each book's first and last quote at a fixed line (odds_history): first = what an 'Opening:' line gives, last =
    a 'Close:' (or a Price taken near kick-off). Also one new candidate, fixed before the test pass: a move term
    logit p = logit p_last + beta * (logit p_last - logit p_first), beta fitted on dev; kept only if test log loss is
    not worse than p_last alone."""
    from scipy.optimize import minimize_scalar
    rng = np.random.default_rng(SEED + 3)
    O = orient_games()
    H = pd.read_pickle(PRIV / "market/history.pkl")
    x = H.merge(O[["game_id", "per", "kmargin", "ktotal"]], on="game_id")
    x = x[x.per.isin(["dev", "test"])].copy()
    sp = x.market.eq("spread")
    x["y"] = MK.settle(np.where(sp, x.kmargin + x.line, x.ktotal - x.line))
    x = x[x.y.notna()]
    x["p0"], x["p1"] = devig(x.pa0, x.pb0), devig(x.pa1, x.pb1)
    lg = lambda p: np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
    rows = []
    betas = {}
    for fam, mk in (("HANDICAP", "spread"), ("TOTAL", "total")):
        dv = x[x.market.eq(mk) & x.per.eq("dev")]
        mv = lg(dv.p1) - lg(dv.p0)
        res = minimize_scalar(lambda b: ll(1 / (1 + np.exp(-(lg(dv.p1) + b * mv))), dv.y).mean(), bounds=(-3, 3), method="bounded")
        betas[fam] = float(res.x)
        for per in ("dev", "test"):
            s = x[x.market.eq(mk) & x.per.eq(per)]
            ex = dict(span="2016-2022 (dev)" if per == "dev" else "2023-01-01..2026-12-15 (test)",
                      median_hours_first=float(s.hrs0.median()), median_hours_last=float(s.hrs1.median()),
                      games=int(s.game_id.nunique()), moved_share=float((s.p1 != s.p0).mean()))
            pmove = 1 / (1 + np.exp(-(lg(s.p1) + betas[fam] * (lg(s.p1) - lg(s.p0)))))
            score_rows(rows, fam, per, "BEST: latest quote (Close, or Price near kick-off)", s.p1, s.y, extra=ex)
            score_rows(rows, fam, per, "ablation: Opening only (first quote)", s.p0, s.y, s.p1, rng, ex)
            score_rows(rows, fam, per, "ablation: no price (0.5)", np.full(len(s), 0.5), s.y, s.p1, rng, ex)
            score_rows(rows, fam, per, f"candidate: latest + Opening move term (beta {betas[fam]:+.3f}, dev fit)", pmove, s.y,
                       s.p1, rng, ex)
    R = pd.DataFrame(rows)
    R.to_csv(RES / "best_quotes.csv", index=False)
    (OUT / "quote_betas.json").write_text(json.dumps(betas))
    print(R[["family", "period", "variant", "n", "logloss", "logloss_minus_best", "lo", "hi"]].round(5).to_string())
    return R


# ============================================== stage lineups: team selection (Kaggle lineups table, MIT, public)
LINEUP_DIR = OUT / "raw_kaggle_lineups"


def selection_index():
    """Per Kaggle game and side: share of today's starting XV's places held by regular starters = mean over today's
    starters of (starts in the team's previous 10 games with a lineup) / 10. Needs >= 5 earlier lineups within 400 days.
    Starters are shirts 1-15. Uses only lineups of games dated before the game (a team is named ~48 h before kick-off; the table holds the match
    -day team, so late changes are included: a small, stated look-ahead)."""
    lu = pd.read_parquet(LINEUP_DIR / "lineups.parquet")
    g = pd.read_parquet(PRIV / "closing/raw/kaggle_archangel0x01_rugby/games.parquet")[["game_id", "sport", "date"]]
    lu = lu.merge(g, on="game_id")
    lu = lu[lu.sport.eq("union")].copy()          # the 'starter' flag is empty after 2016: shirts 1-15 start
    lu["jn"] = pd.to_numeric(lu.jersey, errors="coerce")
    lu = lu[lu.jn.between(1, 15)]
    lu["day"] = pd.to_datetime(lu.date).map(lambda t: t.toordinal())
    out = []
    for team, t in lu.groupby("team"):
        games = t.groupby(["game_id", "day", "side"]).player_id.apply(lambda s: set(s.astype(str))).reset_index()
        games = games.sort_values(["day", "game_id"])
        hist = []
        for r in games.itertuples():
            prev = [h for h in hist if h[0] < r.day and r.day - h[0] <= 400][-10:]
            if len(prev) >= 5:
                cnt = {}
                for _, ps in prev:
                    for p_ in ps:
                        cnt[p_] = cnt.get(p_, 0) + 1
                sel = float(np.mean([cnt.get(p_, 0) / len(prev) for p_ in r.player_id])) if r.player_id else np.nan
            else:
                sel = np.nan
            out.append(dict(game_id=r.game_id, side=r.side, sel=sel, n_prev=len(prev), n_starters=len(r.player_id)))
            hist.append((r.day, r.player_id))
    S = pd.DataFrame(out)
    S = S[S.n_starters >= 13]
    W = S.pivot_table(index="game_id", columns="side", values="sel").rename(columns={"home": "sel_h_k", "away": "sel_a_k"})
    return W.reset_index()


def stage_lineups():
    """Four cells, fixed before any test-year number was looked at (written to results/best_lineups_preregistered.csv
    in a dev-only pass first: BEST_DEV_ONLY=1). Each adds the team-selection index to the deployed component:
      C1 HANDICAP: logit p = logit p_market + c + b*dsel          (dsel = sel_home - sel_away)
      C2 TOTAL:    logit p = logit p_market + c + b*(ssel - mean_dev)
      C3 WINNER:   logit p = logit p_blend + c + b*dsel
      C4 base score model margin: margin = pm + c + g*dsel (OLS), scored by margin MAE
    A cell would be deployed only if it gains on dev (leave-one-year-out) AND is not worse on test."""
    import os
    from scipy.optimize import minimize
    dev_only = os.environ.get("BEST_DEV_ONLY") == "1"
    PB = _pb()
    rng = np.random.default_rng(SEED + 4)
    W = selection_index()
    O = orient_games().merge(W, on="game_id", how="left")
    O = O[O.per.isin(["dev", "test"])].copy()
    f = O.flipped.to_numpy()
    O["sel_h"] = np.where(f, O.sel_a_k, O.sel_h_k)
    O["sel_a"] = np.where(f, O.sel_h_k, O.sel_a_k)
    O["dsel"] = O.sel_h - O.sel_a
    O["ssel"] = O.sel_h + O.sel_a
    lg = lambda p: np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
    cov = O.groupby("per").apply(lambda t: pd.Series(dict(games=len(t), with_selection=int(t.dsel.notna().sum()))))
    rows = []
    ssel_mean = float(O.loc[O.per.eq("dev"), "ssel"].mean())

    def fit_offset(off, xf, y):
        def nll(th):
            z = off + th[0] + th[1] * xf
            return ll(1 / (1 + np.exp(-z)), y).mean()
        return minimize(nll, np.zeros(2), method="Nelder-Mead", options=dict(xatol=1e-6, fatol=1e-9)).x

    cells = []
    s = O[O.L.notna() & O.sp_avg_h.notna() & O.dsel.notna()].copy()
    s["y"] = MK.settle(s.margin + s.L)
    s["off"] = lg(devig(s.sp_avg_h, s.sp_avg_aw))
    s["xf"] = s.dsel
    cells.append(("C1 HANDICAP market + selection", s[s.y.notna()]))
    s = O[O.to_line.notna() & O.to_avg_a.notna() & O.ssel.notna()].copy()
    s["y"] = MK.settle(s.total - s.to_line)
    s["off"] = lg(devig(s.to_avg_a, s.to_avg_b))
    s["xf"] = s.ssel - ssel_mean
    cells.append(("C2 TOTAL market + selection", s[s.y.notna()]))
    s = O[O.h2h_ph.notna() & O.matched & O.ix.notna() & O.margin.ne(0) & O.margin.notna() & O.dsel.notna()].copy()
    s["ix"] = s.ix.astype(int)
    pw, pdr = model_win_probs(s.ix.to_numpy(), s.year.to_numpy())
    pm2 = (s.h2h_ph / (s.h2h_ph + s.h2h_pa)).to_numpy()
    s["off"] = lg(np.array([PB.combine("WINNER", a, b / max(1 - c, 1e-9), b)[0] for a, b, c in zip(pm2, pw, pdr)]))
    s["y"] = (s.margin > 0).astype(float)
    s["xf"] = s.dsel
    cells.append(("C3 WINNER blend + selection", s))
    for name, s in cells:
        dv = s[s.per.eq("dev")]
        th = fit_offset(dv.off.to_numpy(), dv.xf.to_numpy(), dv.y.to_numpy())
        # leave-one-year-out on dev
        lo_gain = []
        for yr in sorted(dv.year.unique()):
            a, b = dv[dv.year.ne(yr)], dv[dv.year.eq(yr)]
            t2 = fit_offset(a.off.to_numpy(), a.xf.to_numpy(), a.y.to_numpy())
            pz = 1 / (1 + np.exp(-(b.off + t2[0] + t2[1] * b.xf)))
            lo_gain.append(ll(1 / (1 + np.exp(-b.off)), b.y) - ll(pz, b.y))
        lo_gain = np.concatenate([np.asarray(v) for v in lo_gain])
        r = dict(cell=name, dev_n=len(dv), coef_c=float(th[0]), coef_b=float(th[1]), dev_loyo_logloss_gain=float(lo_gain.mean()),
                 dev_selected=bool(lo_gain.mean() > 0))
        if not dev_only:
            te = s[s.per.eq("test")]
            p0 = 1 / (1 + np.exp(-te.off.to_numpy()))
            p1 = 1 / (1 + np.exp(-(te.off.to_numpy() + th[0] + th[1] * te.xf.to_numpy())))
            r.update(test_n=len(te), test_logloss_without=float(ll(p0, te.y).mean()), test_logloss_with=float(ll(p1, te.y).mean()))
            r["test_diff"], r["test_diff_lo"], r["test_diff_hi"] = boot_mean_diff(ll(p1, te.y), ll(p0, te.y), rng=rng)
        rows.append(r)
    # C4 base model margin
    s = O[O.matched & O.ix.notna() & O.dsel.notna() & O.pm.notna() & O.margin.notna()].copy()
    dv = s[s.per.eq("dev")]
    A = np.column_stack([np.ones(len(dv)), dv.dsel])
    cf = np.linalg.lstsq(A, (dv.margin - dv.pm).to_numpy(), rcond=None)[0]
    lo_gain = []
    for yr in sorted(dv.year.unique()):
        a, b = dv[dv.year.ne(yr)], dv[dv.year.eq(yr)]
        c2 = np.linalg.lstsq(np.column_stack([np.ones(len(a)), a.dsel]), (a.margin - a.pm).to_numpy(), rcond=None)[0]
        lo_gain.append(np.abs(b.margin - b.pm) - np.abs(b.margin - b.pm - c2[0] - c2[1] * b.dsel))
    lo_gain = np.concatenate([np.asarray(v) for v in lo_gain])
    r = dict(cell="C4 base model margin + selection (MAE, points)", dev_n=len(dv), coef_c=float(cf[0]), coef_b=float(cf[1]),
             dev_loyo_mae_gain=float(lo_gain.mean()), dev_selected=bool(lo_gain.mean() > 0))
    if not dev_only:
        te = s[s.per.eq("test")]
        e0 = np.abs(te.margin - te.pm).to_numpy()
        e1 = np.abs(te.margin - te.pm - cf[0] - cf[1] * te.dsel).to_numpy()
        r.update(test_n=len(te), test_mae_without=float(e0.mean()), test_mae_with=float(e1.mean()))
        r["test_diff"], r["test_diff_lo"], r["test_diff_hi"] = boot_mean_diff(e1, e0, rng=rng)
    rows.append(r)
    if not dev_only:
        # consequences of C4 for the score model's own probabilities (reported, nothing selected on them)
        te = s[s.per.eq("test") & s.L.notna()].copy()
        shift = cf[0] + cf[1] * te.dsel.to_numpy()
        for lab, shf in (("without", None), ("with", shift)):
            pw, pdr, pc = model_win_probs(te.ix.astype(int).to_numpy(), te.year.to_numpy(), shf, te.L.to_numpy())
            te[f"pwin_{lab}"], te[f"pcov_{lab}"] = pw / np.clip(1 - pdr, 1e-9, None), pc
        for name, yv, col in (("C4 consequence: score-model WINNER log loss (= WINNER p without Price)",
                               np.where(te.margin > 0, 1.0, np.where(te.margin < 0, 0.0, np.nan)), "pwin"),
                              ("C4 consequence: score-model HANDICAP log loss at the consensus close (p_model)",
                               MK.settle(te.margin + te.L), "pcov")):
            k = np.isfinite(yv)
            a_, b_ = ll(te[f"{col}_with"].to_numpy()[k], yv[k]), ll(te[f"{col}_without"].to_numpy()[k], yv[k])
            r = dict(cell=name, test_n=int(k.sum()), test_logloss_without=float(b_.mean()), test_logloss_with=float(a_.mean()))
            r["test_diff"], r["test_diff_lo"], r["test_diff_hi"] = boot_mean_diff(a_, b_, rng=rng)
            rows.append(r)
    R = pd.DataFrame(rows)
    if dev_only:
        R.assign(registered_utc=pd.Timestamp.utcnow().strftime("%Y-%m-%dT%H:%MZ")).to_csv(RES / "best_lineups_preregistered.csv", index=False)
    else:
        R.to_csv(RES / "best_lineups.csv", index=False)
    cov.reset_index().to_csv(RES / "best_lineups_coverage.csv", index=False)
    print(cov.to_string())
    print(R.round(5).to_string())
    return R


# ======================================================= stage watch: the WATCH rules reproduce the market round's numbers
def stage_watch():
    PB = _pb()
    rng = np.random.default_rng(SEED + 5)
    O = orient_games()
    O = O[O.per.isin(["dev", "test"])]
    rows = []
    for fam, L, pmod, pa_avg, pb_avg, pa_best, pb_best in (
            ("HANDICAP", "L", "pmod_h", "sp_avg_h", "sp_avg_aw", "sp_best_h", "sp_best_aw"),
            ("TOTAL", "to_line", "pmod_o", "to_avg_a", "to_avg_b", "to_best_a", "to_best_b")):
        s = O[O[L].notna() & O[pmod].notna() & O[pa_avg].notna()].copy()
        y = MK.settle(s.margin + s.L) if fam == "HANDICAP" else MK.settle(s.total - s.to_line)
        A, Bs = ("HOME", "AWAY") if fam == "HANDICAP" else ("OVER", "UNDER")
        for side in (A, Bs):
            a = side == A
            pside = s[pmod] if a else 1 - s[pmod]
            line = (s.L if a else -s.L) if fam == "HANDICAP" else s.to_line
            names = [PB.watch_rules(fam, side, c, bool(n), l, ps) for c, n, l, ps in
                     zip(s.comp, s.neutral.fillna(0), line, pside)]
            s[f"w_{side}"] = names
        for rule in PB.WATCH_RULES:
            for per in ("dev", "test"):
                acc = {"avg": [[], [], []], "best": [[], [], []]}
                for side in (A, Bs):
                    a = side == A
                    k = (s.per.eq(per) & s[f"w_{side}"].map(lambda v: rule in v)).to_numpy()
                    if k.sum() == 0:
                        continue
                    yy = (y if a else 1 - y)[k]
                    ok = np.isfinite(yy)
                    for pr, col in (("avg", pa_avg if a else pb_avg), ("best", pa_best if a else pb_best)):
                        acc[pr][0].append(yy[ok])
                        acc[pr][1].append(s[col].to_numpy()[k][ok])
                        acc[pr][2].append(s.game_id.to_numpy()[k][ok])
                for pr, (ys, ps, gs) in acc.items():
                    if not ys:
                        continue
                    yy, pp, g = np.concatenate(ys), np.concatenate(ps), np.concatenate(gs)
                    m_, lo, hi = roi_boot(MK.profit(yy, pp), g, rng)
                    rows.append(dict(rule=rule, family=fam, period=per, price=pr, bets=len(yy), hit=float(yy.mean()),
                                     roi=m_, roi_lo=lo, roi_hi=hi, mean_price=float(pp.mean())))
    R = pd.DataFrame(rows)
    R.to_csv(RES / "best_watch.csv", index=False)
    print(R[R.period.eq("test")].round(4).to_string())
    return R


# ========================================= stage check: predict_best.predict() itself on real test-year games (as_of)
def stage_check():
    PB = _pb()
    O = orient_games()
    d = M.load_games()
    O = O[O.per.eq("test") & O.matched & O.ix.notna() & O.L.notna() & O.to_line.notna() & O.sp_avg_h.notna()
          & O.to_avg_a.notna() & O.pmod_h.notna()].copy()
    O["ix"] = O.ix.astype(int)
    rng = np.random.default_rng(SEED + 6)
    pick = []
    for comp in ("NPC", "Japan League One", "Tests", "United Rugby Championship", "Top 14", "Premiership", "Super Rugby",
                 "Champions Cup"):
        c = O[O.comp.eq(comp)]
        if len(c):
            pick += list(c.sample(min(2, len(c)), random_state=int(rng.integers(1e9))).index)
    rows = []
    for i in pick:
        r = O.loc[i]
        g = d.loc[r.ix]
        L, T = float(r.L), float(r.to_line)
        info = {"price": [f"{g.home} {L:+g} @ {r.sp_avg_h:.6f}; {g.away} {-L:+g} @ {r.sp_avg_aw:.6f}; "
                          f"Over {T:g} @ {r.to_avg_a:.6f}; Under {T:g} @ {r.to_avg_b:.6f}"]}
        game = dict(sport="Rugby Union", competition=g.competition, home=g.home, away=g.away,
                    scheduled_start=f"{g.date}T12:00:00+00:00", neutral=bool(g.neutral), info=info)
        cs = [dict(label="L1", family="HANDICAP", side="HOME", line=f"{L:g}"), dict(label="L1", family="HANDICAP", side="AWAY", line=f"{-L:g}"),
              dict(label="L2", family="TOTAL", side="OVER", line=f"{T:g}"), dict(label="L2", family="TOTAL", side="UNDER", line=f"{T:g}")]
        out = PB.predict(game, cs, as_of=g.date)
        ph = out[0]["p"] / (1 - out[0]["p_push"])
        po = out[2]["p"] / (1 - out[2]["p_push"])
        rows.append(dict(game_id=int(r.game_id), competition=g.competition, date=g.date,
                         p_home_cover=ph, p_vectorised=float(devig(r.sp_avg_h, r.sp_avg_aw)),
                         p_over=po, p_over_vectorised=float(devig(r.to_avg_a, r.to_avg_b)),
                         p_model_home=out[0]["p_model"], p_model_walkforward=float(r.pmod_h),
                         bets=";".join(sorted({o["bet"] for o in out})), quality=out[0]["quality"],
                         pairs_sum=float(out[0]["p"] + out[1]["p"] + out[0]["p_push"])))
    R = pd.DataFrame(rows)
    R["abs_diff_p"] = np.maximum((R.p_home_cover - R.p_vectorised).abs(), (R.p_over - R.p_over_vectorised).abs())
    R["abs_diff_p_model"] = (R.p_model_home - R.p_model_walkforward).abs()
    R.drop(columns=["game_id"]).to_csv(RES / "best_check.csv", index=False)
    print(R.round(4).to_string())
    assert (R.abs_diff_p < 1e-5).all() and not R.bets.str.contains(r"(^|;)BET").any()
    return R


# ================================================== stage params: write the committed parameter files predict_best reads
def stage_params():
    """best/params/best_params.json (frozen dev-fitted coefficients and which pieces are switched on, with the test
    evidence) and best/params/recent_starters.csv.gz (shirts 1-15 of every union game with a lineup since 2022-01-01,
    Kaggle archangel0x01 lineups table, MIT; names are public team-sheet facts, no prices)."""
    pre = pd.read_csv(RES / "best_lineups_preregistered.csv").set_index("cell")
    tst = pd.read_csv(RES / "best_lineups.csv").set_index("cell")
    q = pd.read_csv(RES / "best_quotes.csv")
    betas = json.loads((OUT / "quote_betas.json").read_text())

    def qrow(fam, per, pref):
        r = q[q.family.eq(fam) & q.period.eq(per) & q.variant.str.startswith(pref)].iloc[0]
        return r
    move = {}
    for fam in ("HANDICAP", "TOTAL"):
        dv, te = qrow(fam, "dev", "candidate"), qrow(fam, "test", "candidate")
        on = bool(dv.logloss_minus_best < 0 and te.logloss_minus_best <= 0)
        move[fam] = dict(beta=betas[fam], on=on, dev_logloss_change=float(dv.logloss_minus_best),
                         test_logloss_change=float(te.logloss_minus_best), test_lo=float(te.lo), test_hi=float(te.hi),
                         test_n=int(te.n))
    cells = {}
    for key, name, metric in (("C1", "C1 HANDICAP market + selection", "logloss"), ("C2", "C2 TOTAL market + selection", "logloss"),
                              ("C3", "C3 WINNER blend + selection", "logloss"),
                              ("C4", "C4 base model margin + selection (MAE, points)", "mae")):
        p_, t_ = pre.loc[name], tst.loc[name]
        on = bool(p_.dev_selected) and float(t_.test_diff) <= 0
        cells[key] = dict(name=name, c=float(p_.coef_c), b=float(p_.coef_b), on=on, dev_selected=bool(p_.dev_selected),
                          test_change=float(t_.test_diff), test_lo=float(t_.test_diff_lo), test_hi=float(t_.test_diff_hi),
                          test_n=int(t_.test_n), metric=metric)
    lu = pd.read_parquet(LINEUP_DIR / "lineups.parquet")
    g = pd.read_parquet(PRIV / "closing/raw/kaggle_archangel0x01_rugby/games.parquet")[["game_id", "sport", "date"]]
    x = lu.merge(g, on="game_id")
    x = x[x.sport.eq("union") & pd.to_numeric(x.jersey, errors="coerce").between(1, 15) & (x.date >= "2022-01-01")]
    x = x[["team", "date", "game_id", "player_id", "player_name"]].sort_values(["team", "date", "game_id"])
    (HERE / "params").mkdir(exist_ok=True)
    x.to_csv(HERE / "params/recent_starters.csv.gz", index=False, compression="gzip")
    P = dict(version="2026-12-18.1", built=time.strftime("%Y-%m-%d"),
             opening_move=move, lineup_cells=cells,
             lineup=dict(window=10, min_prev=5, max_days=400, data_from="2022-01-01", data_through=str(x.date.max()),
                         source="Kaggle archangel0x01/rugby-results-closing-odds-and-match-stats lineups.parquet (MIT), "
                                "sha256 82a9b4530e60260149bc119b4a65d3f4aafeb169c4ce11d1694ea1a876592cc1"),
             rest=dict(note="rest days enter the base model's ridge stage; a Rest line replaces the computed value"),
             watch_rules="see predict_best.WATCH_RULES (numbers from ../market/results/market_hints.csv, market_bias_rules.csv)")
    (HERE / "params/best_params.json").write_text(json.dumps(P, indent=1))
    print(json.dumps(dict(move=move, cells=cells), indent=1))
    print("recent_starters rows", len(x), "bytes", (HERE / "params/recent_starters.csv.gz").stat().st_size)


# ====================================== stage summary: one row per information key + requirements.json (from the CSVs)
def stage_summary():
    C = pd.read_csv(RES / "best_components.csv")
    A = pd.read_csv(RES / "best_altlines.csv")
    Q = pd.read_csv(RES / "best_quotes.csv")
    Lb = pd.read_csv(RES / "best_lineups.csv").set_index("cell")
    S = pd.read_csv(RES / "best_line_shopping.csv")
    Bz = pd.read_csv(RES / "best_ablation_base.csv")

    def fmt(m, lo, hi, nd=4, pct=False):
        if pct:
            return f"{100 * m:+.2f} [{100 * lo:+.2f}, {100 * hi:+.2f}] points of return"
        return f"{m:+.{nd}f} [{lo:+.{nd}f}, {hi:+.{nd}f}]"

    def c(fam, sub, var, per="test"):
        r = C[C.family.eq(fam) & C.period.eq(per) & C.variant.str.startswith(var) & (C.subset.eq(sub) if sub else True)].iloc[0]
        return fmt(r.logloss_minus_best, r.lo, r.hi, 5), int(r.n)

    def a(fam, sub, var):
        r = A[A.family.eq(fam) & A.subset.eq(sub) & A.variant.str.startswith(var)].iloc[0]
        return fmt(r.logloss_minus_best, r.lo, r.hi, 4), int(r.n)

    def q(fam, var, per="test"):
        r = Q[Q.family.eq(fam) & Q.period.eq(per) & Q.variant.str.startswith(var)].iloc[0]
        return fmt(r.logloss_minus_best, r.lo, r.hi, 5), int(r.n)

    def b(span, sub, abl, col):
        r = Bz[Bz.span.eq(span) & Bz.subset.eq(sub) & Bz.ablation.eq(abl)].iloc[0]
        return fmt(r[f"{col}_diff"], r[f"{col}_diff_lo"], r[f"{col}_diff_hi"], 4), int(r.n_games)

    def shop(fam):
        r = S[S.family.eq(fam) & S.period.eq("test") & S.side.str.startswith("both")].iloc[0]
        return fmt(r.gain, r.gain_lo, r.gain_hi, pct=True), int(r.bets)

    def lu(cell, kind="logloss"):
        r = Lb.loc[cell]
        return fmt(r.test_diff, r.test_diff_lo, r.test_diff_hi, 4 if kind == "logloss" else 3), int(r.test_n)

    W = "WINNER"
    rows = [
        dict(key="price", level="REQUIRED", format="Price: Leinster -8.5 @ 1.91; Munster +8.5 @ 1.91 (both sides of every "
             "line; decimal, American or fractional odds; add (Book) after a price to give several books)",
             changes_p="yes: HANDICAP/TOTAL p is the de-margined price; WINNER p is the market+model blend",
             value_test="log loss change when missing (test 2023-26; positive = worse): handicap at the consensus line "
                        f"{c('HANDICAP', 'all priced games', 'ablation: no Price')[0]} (n={c('HANDICAP', 'all priced games', 'ablation: no Price')[1]}); "
                        f"total at the consensus line {c('TOTAL', 'all priced games', 'ablation: no Price')[0]}; handicap at lines away from even money "
                        f"{a('HANDICAP', 'other lines, market p outside 0.40-0.60', 'ablation')[0]} (n={a('HANDICAP', 'other lines, market p outside 0.40-0.60', 'ablation')[1]} quoted lines); "
                        f"total away from even money {a('TOTAL', 'other lines, market p outside 0.40-0.60', 'ablation')[0]}; "
                        f"winner (score model instead) {c(W, None, 'component: base score model only')[0]}",
             if_missing="market_p = 0.5 at the request's line is ASSUMED (market_p_assumed=True), quality MINIMAL; right only "
                        "if the line is the book's main line; never a bet",
             available="when the market opens (about a week before club games); best taken after the teams are named",
             source="the owner's bookmaker screen at bet time (public odds archives: aussportsbetting is behind a Cloudflare "
                    "challenge and oddsportal's archive is disallowed by robots, so neither is used)"),
        dict(key="book", level="RECOMMENDED", format="Book: bet365 (or a (Book) tag after each price in the Price line)",
             changes_p="no (several books' prices are averaged; the best price is reported for the return)",
             value_test=f"line shopping, best of the books quoting the consensus line vs their average price, every side, flat "
                        f"stakes, test 2023-26: handicap {shop('HANDICAP')[0]} (n={shop('HANDICAP')[1]} bets), total {shop('TOTAL')[0]}; "
                        f"one book instead of the consensus for p: handicap log loss {c('HANDICAP', 'all priced games', 'ablation: Price from ONE book')[0]}",
             if_missing="prices treated as one unnamed book; quality PARTIAL",
             available="same as Price", source="the owner's accounts; give each book's price at the same line"),
        dict(key="bet time", level="RECOMMENDED", format="Bet time: 26 December 2026 20:00 AEDT",
             changes_p="no (used to warn when a WATCH rule is read far from kick-off)",
             value_test="WATCH rules were measured at closing prices; model-side bets at bet365/William Hill/bwin opening prices "
                        "(median 23 h before kick-off) lost: handicap -8.1% [-16.0, 0.0] on 2023-26 (../market O1)",
             if_missing="the price is assumed to be close to kick-off; quality PARTIAL", available="at the request",
             source="the owner"),
        dict(key="lineups", level="RECOMMENDED", format="Lineups: Leinster: player 1, ..., player 15 (starters first; one line "
             "per team or both teams separated by ';')",
             changes_p="yes: margin projection (p_model, WINNER without prices) and WINNER with prices; not HANDICAP/TOTAL p",
             value_test=f"test 2023-26: score-model margin MAE {lu('C4 base model margin + selection (MAE, points)', 'mae')[0]} points "
                        f"(n={lu('C4 base model margin + selection (MAE, points)', 'mae')[1]}); score-model WINNER log loss "
                        f"{lu('C4 consequence: score-model WINNER log loss (= WINNER p without Price)')[0]}; WINNER blend with prices "
                        f"{lu('C3 WINNER blend + selection')[0]} (n={lu('C3 WINNER blend + selection')[1]}); added to the handicap "
                        f"price it was worse: {lu('C1 HANDICAP market + selection')[0]} (not used); total: not selected on dev",
             if_missing="no lineup term; quality PARTIAL; the price may predate team news",
             available="when teams are named: usually 24-48 h before club games, 48-72 h before Tests",
             source="official team announcements (URC, Premiership Rugby, EPCR, Super Rugby, LNR, unions) or RugbyPass "
                    "(ALLOWED in the source audit); history: Kaggle archangel0x01 lineups table (MIT, through 18 Oct 2026)"),
        dict(key="close", level="OPTIONAL", format="Close: Leinster -8.5 @ 1.87; Munster +8.5 @ 1.95",
             changes_p="yes: the latest quote sets p (market_p stays the Price you can take)",
             value_test=f"same book, same line, last vs first quote (median 3 h vs 23 h before kick-off), test 2023-26: using "
                        f"the first quote instead costs handicap {q('HANDICAP', 'ablation: Opening only')[0]} (n={q('HANDICAP', 'ablation: Opening only')[1]}), "
                        f"total {q('TOTAL', 'ablation: Opening only')[0]} (n={q('TOTAL', 'ablation: Opening only')[1]})",
             if_missing="p from Price", available="at kick-off (useful afterwards for closing-line value records)",
             source="the owner's book at kick-off"),
        dict(key="opening", level="OPTIONAL", format="Opening: Leinster -8.5 @ 2.00; Munster +8.5 @ 1.80 (posted 22 December 2026 10:00 AEDT)",
             changes_p="yes, HANDICAP only and only with a later Price/Close at the same line: move term (dev-fitted beta)",
             value_test=f"move term vs latest quote alone, test 2023-26: handicap {q('HANDICAP', 'candidate')[0]} (not worse, so kept); "
                        f"total {q('TOTAL', 'candidate')[0]} (not kept)",
             if_missing="no move term", available="when the market opens", source="the owner's book"),
        dict(key="rest", level="OPTIONAL", format="Rest: Leinster 7; Munster 6 (days since each team's last game)",
             changes_p="yes, through the score model (p_model; WINNER without prices)",
             value_test=f"rest unknown vs known, walk-forward 2016-26: margin MAE {b('walk-forward 2016-2026', 'all 15s games', 'no_rest vs full', 'margin_abs_err')[0]} "
                        f"(n={b('walk-forward 2016-2026', 'all 15s games', 'no_rest vs full', 'margin_abs_err')[1]}); confirmation 2021-26 total MAE "
                        f"{b('confirmation 2021-2026', 'all 15s games', 'no_rest vs full', 'total_abs_err')[0]}",
             if_missing="computed from the committed results (stale for games after 15 Dec 2026 until results are refreshed)",
             available="from the fixture list", source="competition fixture pages / committed results"),
        dict(key="venue", level="OPTIONAL", format="Venue: Aviva Stadium (add 'neutral' if neither side is at home)",
             changes_p="no", value_test=f"not measurable out of time: 0 neutral-flagged games in 2016-26; 2010-15 (91 games) margin MAE "
             f"{b('engine-tuning years 2010-2015 (only years with neutral-flagged games)', 'neutral-venue games', 'no_venue vs full', 'margin_abs_err')[0]} without it",
             if_missing="home side as written ('Home side: neutral' in the header still sets the score model's neutral flag)",
             available="fixture list", source="competition fixture pages"),
        dict(key="out", level="OPTIONAL", format="Out: Leinster: Caelan Doris; Munster: none", changes_p="no",
             value_test="not measured (no free timestamped injury history); team selection (Lineups) carries most of it",
             if_missing="nothing", available="through the week; final at team naming", source="team announcements"),
        dict(key="referee", level="OPTIONAL", format="Referee: Andrew Brace", changes_p="no", value_test="not measured",
             if_missing="nothing", available="appointments about a week before", source="World Rugby / competition officials announcements"),
        dict(key="weather", level="OPTIONAL", format="Weather: 8C, wind 20 km/h, light rain", changes_p="no",
             value_test="not measured (no allowed free historical weather source: Open-Meteo is BLOCKED_FOR_AI in the source audit)",
             if_missing="nothing", available="forecast 1-3 days before", source="none validated"),
        dict(key="round", level="OPTIONAL", format="Round: Final", changes_p="no", value_test="not measured",
             if_missing="nothing (lines settle on 80 minutes; knockout games that went to extra time are not in any fit)",
             available="fixture list", source="competition pages"),
        dict(key="notes", level="OPTIONAL", format="Notes: free text", changes_p="no", value_test="ignored",
             if_missing="nothing", available="any time", source="-"),
    ]
    T = pd.DataFrame(rows)
    T.to_csv(RES / "best_info_values.csv", index=False)
    req = dict(sport="Rugby Union", model="research/model_boost_2026_12_17/rugby_union/best/predict_best.py",
               version="RU-best 2026-12-18.1", required_rule="REQUIRED means: without it the model's probability should "
               "not be used for a bet", keys=rows,
               would_help_no_free_history=[
                   dict(key="out", how_to_start="record each team-naming article (URL, time published) with the players "
                        "missing, in a private CSV per game, before the bet"),
                   dict(key="referee", how_to_start="record the officials announcement (URL, time) for every requested game"),
                   dict(key="weather", how_to_start="record the forecast text and its issue time at bet time from a source the "
                        "audit allows (or the owner), and the observed conditions afterwards"),
                   dict(key="price timeline", how_to_start="keep the Opening / Price / Bet time / Close lines of every request in "
                        "the private book-lines log: they are the only way to test early-price rules on the owner's own books"),
                   dict(key="announced vs match-day XV", how_to_start="save the announced XV with its time; the Kaggle table "
                        "holds the match-day XV, so late changes cannot be separated today")])
    (HERE / "requirements.json").write_text(json.dumps(req, indent=1, ensure_ascii=False))
    print(T[["key", "level", "value_test"]].to_string())


# ============================================================================================ main
STAGES = {}


def main(argv):
    OUT.mkdir(parents=True, exist_ok=True)
    RES.mkdir(parents=True, exist_ok=True)
    todo = argv or list(STAGES)
    for s in todo:
        STAGES[s]()
    print("bootstrap draws:", DRAWS["n"])


STAGES.update(base=stage_base, market=stage_market, altlines=stage_altlines, quotes=stage_quotes,
              lineups=stage_lineups, params=stage_params, watch=stage_watch, check=stage_check,
              summary=stage_summary)

if __name__ == "__main__":
    main(sys.argv[1:])
