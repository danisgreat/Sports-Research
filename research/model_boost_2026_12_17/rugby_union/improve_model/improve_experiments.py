"""Rugby union improvement round, MODEL agent (18 December 2026): development and test of the candidate cells.

    OMP_NUM_THREADS=1 IMPROVE_DEV_ONLY=1 python3 improve_experiments.py build    # build per-game / per-line frames (private)
    OMP_NUM_THREADS=1 IMPROVE_DEV_ONLY=1 python3 improve_experiments.py dev      # fit + choose on dev only, write preregistration
    OMP_NUM_THREADS=1 python3 improve_experiments.py test                         # ONE pass on 2023-01-01..2026-12-15, frozen cells

Protocol (IMPROVE_SPEC.md / EDGE_SPEC.md): every choice (variant, coefficients) is made on games up to 31 Dec 2022.
`dev` writes results/improve_preregistered.csv (+ private copy) before any test number exists; `test` refuses to run
without it and never refits. Deployment rule, stated before the test pass: a cell is used by predict_improved.py only
if it gains on dev (leave-one-year-out) and its test difference vs best/predict_best.py is not worse (95% game-bootstrap
interval includes 0 or lies below 0).

Main new idea: a MARKET-CONDITIONED SCORE DISTRIBUTION. The score model's discrete margin/total distribution machinery
(model.fit_dist: spread depending on projection and total, competition scale, key-number weights) is refitted with the
market's own implied projections (the margin and total at which the de-margined consensus prices are fair) instead of
the score model's. Any one quoted price (handicap, total or 1x2) then prices every other line and family of the game:
  T_H(line) = P(home covers line), T_W = P(home wins | not drawn), T_T(line) = P(over line).
best/predict_best.py answers 0.5 for a handicap/total line with no price AT that line, and the score model for a
winner contract with no winner price, even when the request carries prices at other lines.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
UP = HERE.parent
ROOT = UP.parents[2]
for _p in (HERE, UP / "best", UP / "market", UP, ROOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import model as M  # noqa: E402

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_union"
OUT = PRIV / "improve_model"
RES = HERE / "results"
DEV_ONLY = os.environ.get("IMPROVE_DEV_ONLY") == "1"
SEED = 20261219
B_BOOT = 5000
DRAWS = {"n": 0}
DEV_YEARS = list(range(2016, 2023))
LOGIT_CLIP = 1e-4


# ================================================================================================ small helpers
def ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def logit(p):
    p = np.clip(np.asarray(p, float), LOGIT_CLIP, 1 - LOGIT_CLIP)
    return np.log(p / (1 - p))


def sig(z):
    return 1 / (1 + np.exp(-np.asarray(z, float)))


def boot_diff(a, b, groups, rng, B=B_BOOT):
    """mean(a - b) over rows; 95% interval from a bootstrap over groups (games)."""
    d = np.asarray(a, float) - np.asarray(b, float)
    s = pd.Series(d).groupby(np.asarray(groups)).agg(["sum", "count"])
    gs, gc = s["sum"].to_numpy(), s["count"].to_numpy(float)
    if len(gs) < 2:
        return float(d.mean()) if len(d) else np.nan, np.nan, np.nan
    lo_, hi_ = [], []
    for k0 in range(0, B, 500):
        idx = rng.integers(0, len(gs), (min(500, B - k0), len(gs)))
        DRAWS["n"] += idx.size
        bs = gs[idx].sum(1) / gc[idx].sum(1)
        lo_.append(bs)
    bs = np.concatenate(lo_)
    return float(d.mean()), float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))


def fit_logistic(X, y, w=None, l2=1e-4):
    """Unpenalised (tiny ridge) logistic regression by Newton steps; X includes its own intercept column if wanted."""
    X, y = np.asarray(X, float), np.asarray(y, float)
    w = np.ones(len(y)) if w is None else np.asarray(w, float)
    b = np.zeros(X.shape[1])
    for _ in range(50):
        p = sig(X @ b)
        g = X.T @ (w * (p - y)) + l2 * b
        H = (X * (w * p * (1 - p))[:, None]).T @ X + l2 * np.eye(X.shape[1])
        step = np.linalg.solve(H, g)
        b -= step
        if np.abs(step).max() < 1e-9:
            break
    return b


# ===================================================================== market-conditioned distribution (the core)
def margin_pmf(D, mu, tau, comp):
    sm, _ = M.sds(D, mu, tau, comp)
    return M.pmf(np.asarray(mu, float), sm, M.MGRID, np.asarray(D["wm"]), D.get("zqm"))


def total_pmf(D, mu, tau, comp):
    _, st = M.sds(D, mu, tau, comp)
    return M.pmf(np.clip(np.asarray(tau, float), 1, 170), st, M.TGRID, np.asarray(D["wt"]), D.get("zqt"))


def p_cover(D, mu, tau, comp, Lh):
    """P(home margin + Lh > 0 | not a push) for home line Lh."""
    fm = margin_pmf(D, mu, tau, comp)
    a, b = M.prob_over(fm, M.MGRID, -np.asarray(Lh, float))
    return a / np.clip(1 - b, 1e-12, None), b


def p_over(D, mu, tau, comp, T):
    ft = total_pmf(D, mu, tau, comp)
    a, b = M.prob_over(ft, M.TGRID, np.asarray(T, float))
    return a / np.clip(1 - b, 1e-12, None), b


def _bisect(f, target, lo, hi, it=28):
    lo, hi = np.array(lo, float), np.array(hi, float)
    for _ in range(it):
        mid = (lo + hi) / 2
        v = f(mid)
        up = v < target
        lo = np.where(up, mid, lo)
        hi = np.where(up, hi, mid)
    return (lo + hi) / 2


def chunked(fn, n, *arrays, size=3000):
    out = []
    for k0 in range(0, n, size):
        out.append(fn(*[a[k0:k0 + size] for a in arrays]))
    return np.concatenate(out) if out else np.array([])


def solve_tau(D, p_o, T, comp, mu_guess):
    """Market total: the projection tau at which P(over T | not push) equals the de-margined over price."""
    def one(p_o, T, comp, mu):
        return _bisect(lambda t: p_over(D, mu, t, comp, T)[0], p_o, T - 25, T + 25)
    return chunked(one, len(T), np.asarray(p_o, float), np.asarray(T, float), np.asarray(comp), np.asarray(mu_guess, float))


def solve_mu_line(D, p_h, Lh, comp, tau):
    """Market margin: the projection mu at which P(home covers Lh | not push) equals the de-margined handicap price."""
    def one(p_h, Lh, comp, tau):
        return _bisect(lambda m: p_cover(D, m, tau, comp, Lh)[0], p_h, -Lh - 30, -Lh + 30)
    return chunked(one, len(Lh), np.asarray(p_h, float), np.asarray(Lh, float), np.asarray(comp), np.asarray(tau, float))


def solve_mu_win(D, p2, comp, tau):
    """Market margin from the 1x2 price de-margined to 2-way: P(home wins | not drawn) = p2."""
    def one(p2, comp, tau):
        return _bisect(lambda m: p_cover(D, m, tau, comp, np.zeros(len(m)))[0], p2, np.full(len(p2), -90.0),
                       np.full(len(p2), 90.0), it=32)
    return chunked(one, len(p2), np.clip(np.asarray(p2, float), 0.003, 0.997), np.asarray(comp), np.asarray(tau, float))


def fit_market_dist(L, p_h, T, p_o, m, t, comp, iters=2):
    """Fit model.fit_dist on market-implied projections (games with both a handicap and a total consensus)."""
    mu, tau = -np.asarray(L, float), np.asarray(T, float)
    D = M.fit_dist(mu, tau, m, t, comp)
    for _ in range(iters):
        tau = solve_tau(D, p_o, T, comp, mu)
        mu = solve_mu_line(D, p_h, L, comp, tau)
        D = M.fit_dist(mu, tau, m, t, comp)
    return D


def implied(D, G):
    """Market projections for each game row of G (columns L, p_h, T, p_o, p2, pt_model, ck)."""
    n = len(G)
    comp = G.ck.to_numpy()
    T, p_o = G["T"].to_numpy(float), G.p_o.to_numpy(float)
    L, p_h, p2 = G.L.to_numpy(float), G.p_h.to_numpy(float), G.p2.to_numpy(float)
    hasT = np.isfinite(T) & np.isfinite(p_o)
    hasL = np.isfinite(L) & np.isfinite(p_h)
    has2 = np.isfinite(p2)
    mu0 = np.where(hasL, -np.nan_to_num(L), 0.0)
    tau = G.pt_model.to_numpy(float).copy()
    tau = np.where(np.isfinite(tau), tau, 45.0)
    if hasT.any():
        tau[hasT] = solve_tau(D, p_o[hasT], T[hasT], comp[hasT], mu0[hasT])
    muH = np.full(n, np.nan)
    muW = np.full(n, np.nan)
    if hasL.any():
        muH[hasL] = solve_mu_line(D, p_h[hasL], L[hasL], comp[hasL], tau[hasL])
    if has2.any():
        muW[has2] = solve_mu_win(D, p2[has2], comp[has2], tau[has2])
    return tau, muH, muW


# ================================================================================================= build frames
def build():
    import validate_best as VB
    t0 = time.time()
    O = VB.orient_games()
    O = O[O.per.isin(["dev", "test", "hidden"]) & O.matched & O.ix.notna()].copy()
    O["ix"] = O.ix.astype(int)
    d = VB._games_with_folds()
    ck = (d.lane + "/" + d.competition).to_numpy()
    G = pd.DataFrame(dict(game_id=O.game_id.to_numpy(), per=O.per.to_numpy(), year=O.year.astype(int).to_numpy(),
                          date=O.date.astype(str).to_numpy(), ix=O.ix.to_numpy(), comp=O.comp.to_numpy(),
                          ck=ck[O.ix.to_numpy()], flipped=O.flipped.to_numpy(bool), L=O.L.to_numpy(float),
                          p_h=O.sp_p_h.to_numpy(float), T=O.to_line.to_numpy(float), p_o=O.to_pmkt.to_numpy(float),
                          p2=(O.h2h_ph / (O.h2h_ph + O.h2h_pa)).to_numpy(float),
                          sp_avg_h=O.sp_avg_h.to_numpy(float), sp_avg_aw=O.sp_avg_aw.to_numpy(float),
                          sp_best_h=O.sp_best_h.to_numpy(float), sp_best_aw=O.sp_best_aw.to_numpy(float),
                          to_avg_a=O.to_avg_a.to_numpy(float), to_avg_b=O.to_avg_b.to_numpy(float),
                          to_best_a=O.to_best_a.to_numpy(float), to_best_b=O.to_best_b.to_numpy(float),
                          h2h_avg_h=O.h2h_avg_h.to_numpy(float), h2h_avg_a=O.h2h_avg_a.to_numpy(float),
                          margin=O.margin.to_numpy(float), total=O.total.to_numpy(float),
                          pm_model=d.pm.to_numpy(float)[O.ix.to_numpy()], pt_model=d.pt.to_numpy(float)[O.ix.to_numpy()],
                          source_ref=d.source_ref.to_numpy()[O.ix.to_numpy()]))
    # check the over orientation: to_pmkt should be the de-margined price of to_avg_a (over)
    chk = (1 / G.to_avg_a) / (1 / G.to_avg_a + 1 / G.to_avg_b)
    k = chk.notna() & G.p_o.notna()
    print("to_pmkt vs over devig (avg-price based, so only roughly equal):", float((chk[k] - G.p_o[k]).abs().median()))
    # score model at the consensus lines (walk-forward distributions fitted on earlier years) + winner
    pw, pdr, pc = VB.model_win_probs(G.ix.to_numpy(), G.year.to_numpy(), L=np.nan_to_num(G.L.to_numpy()))
    G["pmod_win"] = pw / np.clip(1 - pdr, 1e-9, None)         # P(home wins | not drawn)
    G["pmod_win_u"] = pw
    G["pmod_h"] = np.where(np.isfinite(G.L), pc, np.nan)
    G["pmod_o"] = O.pmod_o.to_numpy(float)
    # improve_data features (refreshed lineups, neutral flags)
    sys.path.insert(0, str(UP / "improve_data"))
    import features as F
    GF = F.load_game_features().drop_duplicates("source_ref").set_index("source_ref")
    for c in ("dsel", "neutral_fix", "neutral_old"):
        G[c] = G.source_ref.map(GF[c]).astype(float).to_numpy()
    G["dexp"] = experience_index(G.source_ref)
    G.to_pickle(OUT / "games.pkl")
    # every quoted line (closing, mean de-margined price over the books at that line), our orientation
    bk = pd.read_pickle(PRIV / "market/book_rows.pkl")
    bk = bk[bk.game_id.isin(G.game_id)]
    A = bk.groupby(["game_id", "mkt", "line"]).agg(pnv=("pnv", "mean"), books=("bookmaker", "nunique"),
                                                  pa_best=("pa", "max"), pb_best=("pb", "max"),
                                                  pa_avg=("pa", "mean"), pb_avg=("pb", "mean")).reset_index()
    A = A.merge(G[["game_id", "per", "year", "ix", "ck", "flipped", "L", "T", "margin", "total"]], on="game_id")
    sp = A.mkt.eq("spread").to_numpy()
    f = A.flipped.to_numpy(bool)
    A["fam"] = np.where(sp, "HANDICAP", "TOTAL")
    A["line_o"] = np.where(sp & f, -A.line, A.line)                      # home line / total line, our orientation
    A["p_a"] = np.where(sp & f, 1 - A.pnv, A.pnv)                         # home cover / over, de-margined
    A["main"] = np.where(sp, np.isclose(A.line_o, A.L), np.isclose(A.line_o, A["T"]))
    A["y"] = np.where(sp, M_settle(A.margin + A.line_o), M_settle(A.total - A.line_o))
    # score model at each line (walk-forward distributions of the year)
    import validate as V
    pm, pt = d.pm.to_numpy(float), d.pt.to_numpy(float)
    years = sorted(set(A.year))
    dists = V.dist_by_year(d, pm, pt, years)
    A["pmod"] = np.nan
    for yr in years:
        k = (A.year == yr).to_numpy()
        ix = A.ix.to_numpy()[k]
        fm, ft = M.pmfs(dists[yr], pm[ix], pt[ix], ck[ix])
        lo = A.line_o.to_numpy()[k]
        isp = sp[k]
        a, b = M.prob_over(fm, M.MGRID, -lo)
        c, e = M.prob_over(ft, M.TGRID, lo)
        A.loc[k, "pmod"] = np.where(isp, a / np.clip(1 - b, 1e-9, None), c / np.clip(1 - e, 1e-9, None))
    A.to_pickle(OUT / "lines.pkl")
    print(f"build: {len(G)} games, {len(A)} quoted lines, {time.time() - t0:.0f}s")


def M_settle(x):
    x = np.asarray(x, float)
    return np.where(x > 0, 1.0, np.where(x < 0, 0.0, np.nan))


def experience_index(refs):
    """Home minus away mean log(1 + earlier starts) of each starting XV (player values proxy; ids within one source)."""
    lu = pd.read_parquet(PRIV / "improve_data/tables/lineups.parquet")
    lu = lu[lu.jn.between(1, 15)].copy()
    lu = lu.sort_values(["date", "source_ref"])
    lu["key"] = lu.src.astype(str).replace({"2": "1"}) + ":" + lu.player_id.astype(str)
    # starts strictly before the game's date
    first = lu.groupby(["key", "date"]).size().rename("n").reset_index()
    first["cum"] = first.groupby("key").n.cumsum() - first.n
    lu = lu.merge(first[["key", "date", "cum"]], on=["key", "date"])
    lu["v"] = np.log1p(lu.cum)
    g = lu.groupby(["source_ref", "side"]).v.agg(["mean", "size"]).reset_index()
    g = g[g["size"] >= 13]
    h = g[g.side.eq("home")].set_index("source_ref")["mean"]
    a = g[g.side.eq("away")].set_index("source_ref")["mean"]
    r = pd.Series(refs)
    return (r.map(h) - r.map(a)).astype(float).to_numpy()


# ===================================================================================== transfers, dev LOYO + test
def add_transfers(G, A):
    """Market-dist transfers. Dev rows: dist fitted on the OTHER dev years (leave-one-year-out); test rows: dist
    fitted on all dev years (2016-2022). Returns G, A with columns tau, muH, muW and transfers."""
    both = G.per.eq("dev") & G.L.notna() & G.p_h.notna() & G["T"].notna() & G.p_o.notna() & G.margin.notna()

    def fit(mask):
        s = G[mask]
        return fit_market_dist(s.L.to_numpy(), s.p_h.to_numpy(), s["T"].to_numpy(), s.p_o.to_numpy(),
                               s.margin.to_numpy(), s.total.to_numpy(), s.ck.to_numpy())
    Dall = fit(both)
    json.dump(Dall, open(OUT / "market_dist_dev.json", "w"))
    folds = {yr: fit(both & G.year.ne(yr)) for yr in DEV_YEARS}
    G = G.copy()
    for c in ("tau", "muH", "muW"):
        G[c] = np.nan
    groups = [(G.per.eq("dev") & G.year.eq(yr), folds[yr]) for yr in DEV_YEARS] + [(~G.per.eq("dev"), Dall)]
    A = A.copy()
    for c in ("T_line", "T_lineW", "pushT"):
        A[c] = np.nan
    for mask, D in groups:
        if not mask.any():
            continue
        s = G[mask]
        tau, muH, muW = implied(D, s)
        G.loc[mask, "tau"], G.loc[mask, "muH"], G.loc[mask, "muW"] = tau, muH, muW
        s = G[mask]
        comp = s.ck.to_numpy()
        # winner from the handicap price, handicap (main line) from the 1x2 price
        ok = np.isfinite(muH)
        tw = np.full(len(s), np.nan)
        if ok.any():
            tw[ok] = p_cover(D, muH[ok], tau[ok], comp[ok], np.zeros(ok.sum()))[0]
        G.loc[mask, "TW_fromH"] = tw
        ok2 = np.isfinite(muW) & np.isfinite(s.L.to_numpy())
        th = np.full(len(s), np.nan)
        if ok2.any():
            th[ok2] = p_cover(D, muW[ok2], tau[ok2], comp[ok2], s.L.to_numpy()[ok2])[0]
        G.loc[mask, "TH_fromW"] = th
        # every quoted line of these games, from the MAIN-line price of the same family (and from 1x2 for handicaps)
        am = A.game_id.isin(s.game_id).to_numpy()
        a = A[am]
        gi = s.set_index("game_id")
        mu_a = a.game_id.map(gi.muH).to_numpy(float)
        muw_a = a.game_id.map(gi.muW).to_numpy(float)
        tau_a = a.game_id.map(gi.tau).to_numpy(float)
        ck_a = a.ck.to_numpy()
        lo = a.line_o.to_numpy(float)
        isp = a.fam.eq("HANDICAP").to_numpy()
        out = np.full(len(a), np.nan)
        outw = np.full(len(a), np.nan)
        k = isp & np.isfinite(mu_a)
        if k.any():
            out[k] = chunked(lambda m, t, c, l: p_cover(D, m, t, c, l)[0], k.sum(), mu_a[k], tau_a[k], ck_a[k], lo[k])
        k = isp & np.isfinite(muw_a)
        if k.any():
            outw[k] = chunked(lambda m, t, c, l: p_cover(D, m, t, c, l)[0], k.sum(), muw_a[k], tau_a[k], ck_a[k], lo[k])
        hasT = a.game_id.map(gi["T"]).notna().to_numpy() & a.game_id.map(gi.p_o).notna().to_numpy()
        k = ~isp & hasT
        if k.any():
            mu_for_t = np.where(np.isfinite(mu_a), mu_a, 0.0)
            out[k] = chunked(lambda m, t, c, l: p_over(D, m, t, c, l)[0], k.sum(), mu_for_t[k], tau_a[k], ck_a[k], lo[k])
        A.loc[am, "T_line"] = out
        A.loc[am, "T_lineW"] = outw
    return G, A


# ======================================================================================================= cells
def design(name, s):
    """Feature matrix for a cell's candidate variant on frame s. Every variant includes an intercept."""
    one = np.ones(len(s))
    if name == "platt_T":
        return np.column_stack([one, logit(s.T_)])
    if name == "T_plus_model":
        return np.column_stack([one, logit(s.T_), logit(s.pmod_)])
    if name == "own_plus_T":
        return np.column_stack([one, logit(s.own), logit(s.T_)])
    if name == "own_platt":
        return np.column_stack([one, logit(s.own)])
    if name == "model_platt":
        return np.column_stack([one, logit(s.pmod_)])
    if name == "own_plus_T_model":
        return np.column_stack([one, logit(s.own), logit(s.T_), logit(s.pmod_)])
    if name == "own_plus_dsel":
        return np.column_stack([one, logit(s.own), np.nan_to_num(s.dsel), np.nan_to_num(s.dexp)])
    raise KeyError(name)


def fit_variant(name, s, offset_own=False):
    X = design(name, s)
    return fit_logistic(X, s.y.to_numpy())


def apply_variant(name, b, s):
    return sig(design(name, s) @ b)


def comp_offsets(s, K=300.0):
    """Shrunk per-competition intercept on top of logit(own): residual log-odds mean, shrunk toward 0."""
    z = logit(s.own)
    out = {}
    for c, g in s.groupby("comp"):
        p = sig(logit(g.own))
        r = (g.y - p).sum()                         # score residual; one Newton step from 0
        h = (p * (1 - p)).sum()
        out[c] = float(r / (h + K * 0.25))
    return out


def cells_frames(G, A):
    """Frames for each cell: columns own (best's input price p, or NaN), T_ (transfer), pmod_ (score model), y,
    best (predict_best's p for that configuration), group (game_id), per, year, comp."""
    import predict_best as PB
    fr = {}
    gm = G.margin.notna()
    # ---- HANDICAP / TOTAL lines away from the consensus (main) line
    for fam in ("HANDICAP", "TOTAL"):
        a = A[A.fam.eq(fam) & ~A.main & A.y.notna() & A.T_line.notna() & A.pmod.notna()].copy()
        a["own"], a["T_"], a["pmod_"], a["comp"] = a.p_a, a.T_line, a.pmod, a.game_id.map(G.set_index("game_id").comp)
        a["dist"] = (a.p_a - 0.5).abs()
        # 1) no price at that line, the main line's price given: best = 0.5 (assumed)
        b = a.copy()
        b["best"] = 0.5
        fr[f"{fam}_otherline_mainprice"] = b
        # 2) price given at that line too: best = its de-margined price
        c = a.copy()
        c["best"] = c.own
        fr[f"{fam}_otherline_ownprice"] = c
    # ---- HANDICAP main line
    s = G[gm & G.L.notna() & G.p_h.notna() & G.pmod_h.notna()].copy()
    s["y"] = M_settle(s.margin + s.L)
    s = s[s.y.notna()]
    s["own"], s["T_"], s["pmod_"] = s.p_h, s.TH_fromW, s.pmod_h
    s["best"] = s.own
    fr["HANDICAP_main_price"] = s.copy()                                   # D cells
    e = s[s.T_.notna()].copy()
    e["best"] = 0.5
    fr["HANDICAP_main_only1x2"] = e                                        # E1
    n = s.copy()
    n["best"] = 0.5
    fr["HANDICAP_main_noprice"] = n                                        # G1
    # ---- TOTAL main line
    s = G[gm & G["T"].notna() & G.p_o.notna() & G.pmod_o.notna()].copy()
    s["y"] = M_settle(s.total - s["T"])
    s = s[s.y.notna()]
    s["own"], s["T_"], s["pmod_"] = s.p_o, np.nan, s.pmod_o
    s["best"] = s.own
    fr["TOTAL_main_price"] = s.copy()                                      # F cells
    n = s.copy()
    n["best"] = 0.5
    fr["TOTAL_main_noprice"] = n                                           # G2
    # ---- WINNER (not drawn at 80 minutes)
    s = G[gm & G.margin.ne(0) & G.pmod_win.notna()].copy()
    s["y"] = (s.margin > 0).astype(float)
    s["pmod_"], s["T_"], s["own"] = s.pmod_win, s.TW_fromH, s.p2
    s["best_blend"] = [PB.combine("WINNER", a, b, c)[0] if np.isfinite(a) else np.nan
                       for a, b, c in zip(s.p2, s.pmod_win, s.pmod_win_u)]
    w1 = s[s.own.notna() & s.T_.notna()].copy()
    w1["best"] = w1.best_blend
    fr["WINNER_1x2_and_hcp"] = w1                                          # W1
    w2 = s[s.T_.notna()].copy()
    w2["best"] = w2.pmod_                                                  # request without a winner price
    fr["WINNER_hcp_only"] = w2                                             # W2
    w3 = s.copy()
    w3["best"] = w3.pmod_
    fr["WINNER_noprice"] = w3                                              # W3
    return fr


# candidate variants per cell (all pre-registered here, before any test pass)
CELLS = {
    "HANDICAP_otherline_mainprice": ["platt_T", "T_plus_model"],
    "TOTAL_otherline_mainprice": ["platt_T", "T_plus_model"],
    "HANDICAP_otherline_ownprice": ["own_platt", "own_plus_T", "own_plus_T_model"],
    "TOTAL_otherline_ownprice": ["own_platt", "own_plus_T", "own_plus_T_model"],
    "HANDICAP_main_price": ["own_platt", "own_plus_T", "own_plus_T_model", "own_plus_dsel", "comp_offset"],
    "HANDICAP_main_only1x2": ["platt_T", "T_plus_model"],
    "HANDICAP_main_noprice": ["model_platt"],
    "TOTAL_main_price": ["own_platt", "comp_offset", "comp_offset_recent"],
    "TOTAL_main_noprice": ["model_platt"],
    "WINNER_1x2_and_hcp": ["blend_plus_T", "blend_plus_T_free"],
    "WINNER_hcp_only": ["platt_T", "T_plus_model"],
    "WINNER_noprice": ["model_platt"],
}
FAMILY = {k: k.split("_")[0] for k in CELLS}


def run_variant(cell, var, tr, te):
    """Fit `var` on tr (dev rows), predict te. Returns (pred, params)."""
    if var in ("comp_offset", "comp_offset_recent"):
        trr = tr if var == "comp_offset" else tr[tr.year >= tr.year.max() - 1]
        off = comp_offsets(trr)
        return sig(logit(te.own) + te.comp.map(off).fillna(0.0).to_numpy()), off
    if var.startswith("blend_plus_T"):
        if var == "blend_plus_T":       # keep best's blend, add the handicap-transfer term on top (offset form)
            X = np.column_stack([np.ones(len(tr)), logit(tr.T_) - logit(tr.best)])
            b = fit_logistic_offset(X, tr.y.to_numpy(), logit(tr.best))
            Xe = np.column_stack([np.ones(len(te)), logit(te.T_) - logit(te.best)])
            return sig(logit(te.best) + Xe @ b), b.tolist()
        X = np.column_stack([np.ones(len(tr)), logit(tr.own), logit(tr.pmod_win_u), logit(tr.T_)])
        b = fit_logistic(X, tr.y.to_numpy())
        Xe = np.column_stack([np.ones(len(te)), logit(te.own), logit(te.pmod_win_u), logit(te.T_)])
        return sig(Xe @ b), b.tolist()
    if var == "own_plus_dsel":
        tr = tr.assign(dsel=tr.dsel.fillna(0), dexp=tr.dexp.fillna(0))
        te = te.assign(dsel=te.dsel.fillna(0), dexp=te.dexp.fillna(0))
    b = fit_variant(var, tr)
    return apply_variant(var, b, te), b.tolist()


def fit_logistic_offset(X, y, off, l2=1e-4):
    b = np.zeros(X.shape[1])
    for _ in range(50):
        p = sig(off + X @ b)
        g = X.T @ (p - y) + l2 * b
        H = (X * (p * (1 - p))[:, None]).T @ X + l2 * np.eye(X.shape[1])
        step = np.linalg.solve(H, g)
        b -= step
        if np.abs(step).max() < 1e-9:
            break
    return b


def dev_stage():
    G = pd.read_pickle(OUT / "games.pkl")
    A = pd.read_pickle(OUT / "lines.pkl")
    if not DEV_ONLY:
        raise SystemExit("run the dev stage with IMPROVE_DEV_ONLY=1")
    G = G[G.per.eq("dev") | G.per.eq("hidden")]
    A = A[A.game_id.isin(G.game_id)]
    t0 = time.time()
    G, A = add_transfers(G, A)
    G.to_pickle(OUT / "games_T.pkl")
    A.to_pickle(OUT / "lines_T.pkl")
    print(f"transfers {time.time() - t0:.0f}s")
    fr = cells_frames(G[G.per.eq("dev")], A[A.per.eq("dev")])
    rng = np.random.default_rng(SEED)
    rows, pre = [], []
    for cell, variants in CELLS.items():
        s = fr[cell]
        s = s[s.year.isin(DEV_YEARS)]
        if "ownprice" in cell or cell.endswith("main_price") or cell == "WINNER_1x2_and_hcp":
            s = s[np.isfinite(s.own)]
        need = ["y", "best"] + (["T_"] if any(v in ("platt_T", "T_plus_model", "own_plus_T", "own_plus_T_model")
                                              or v.startswith("blend") for v in variants) else [])
        s = s.dropna(subset=need)
        if cell == "WINNER_1x2_and_hcp":
            s = s.dropna(subset=["own"])
        base_ll = ll(s.best, s.y)
        best_var, best_gain = None, 0.0
        for var in variants:
            pred = np.full(len(s), np.nan)
            for yr in DEV_YEARS:                      # leave-one-year-out within dev
                tr, te = s[s.year.ne(yr)], s.year.eq(yr).to_numpy()
                if te.sum() == 0 or len(tr) < 50:
                    continue
                pred[te] = run_variant(cell, var, tr, s[te])[0]
            k = np.isfinite(pred)
            m_, lo, hi = boot_diff(ll(pred[k], s.y[k]), base_ll[k], s.game_id.to_numpy()[k], rng)
            rows.append(dict(cell=cell, family=FAMILY[cell], variant=var, period="dev (LOYO 2016-2022)", n=int(k.sum()),
                             games=int(s.game_id[k].nunique()), logloss_best=float(base_ll[k].mean()),
                             logloss_new=float(ll(pred[k], s.y[k]).mean()), diff=m_, lo=lo, hi=hi,
                             brier_best=float(np.mean((s.best[k] - s.y[k]) ** 2)),
                             brier_new=float(np.mean((pred[k] - s.y[k]) ** 2))))
            if m_ < best_gain and hi < 0:          # selection rule: dev gain whose 95% interval is below 0
                best_var, best_gain = var, m_
        if best_var is not None:
            _, params = run_variant(cell, best_var, s, s.iloc[:1])
        else:
            params = None
        pre.append(dict(cell=cell, family=FAMILY[cell], chosen=best_var or "none (no dev gain: keep best)",
                        dev_gain=best_gain, params=json.dumps(params), n_dev=len(s)))
        print(cell, best_var, round(best_gain, 5), f"{time.time() - t0:.0f}s")
    R = pd.DataFrame(rows)
    R.to_csv(RES / "improve_dev.csv", index=False)
    P = pd.DataFrame(pre)
    P["written_utc"] = pd.Timestamp.now("UTC").isoformat()
    P["cells_tried"] = len(R)
    P.to_csv(RES / "improve_preregistered.csv", index=False)
    P.to_csv(OUT / "preregistered_before_test.csv", index=False)
    print(R[["cell", "variant", "n", "logloss_best", "logloss_new", "diff", "lo", "hi"]].round(5).to_string())
    print(P[["cell", "chosen", "dev_gain"]].to_string())


def test_stage():
    if DEV_ONLY:
        raise SystemExit("test stage is not available in dev-only mode")
    pre_p = OUT / "preregistered_before_test.csv"
    if not pre_p.exists():
        raise SystemExit("no preregistration: run the dev stage first")
    P = pd.read_csv(pre_p).set_index("cell")
    G = pd.read_pickle(OUT / "games.pkl")
    A = pd.read_pickle(OUT / "lines.pkl")
    t0 = time.time()
    G, A = add_transfers(G, A)
    G.to_pickle(OUT / "games_T_all.pkl")
    A.to_pickle(OUT / "lines_T_all.pkl")
    print(f"transfers {time.time() - t0:.0f}s")
    fr = cells_frames(G, A)
    rng = np.random.default_rng(SEED + 7)
    rows = []
    for cell in CELLS:
        var = P.loc[cell, "chosen"]
        s = fr[cell]
        need = ["y", "best"] + (["T_"] if ("T" in var or var.startswith("blend")) else []) + \
               (["own"] if cell == "WINNER_1x2_and_hcp" else [])
        s = s.dropna(subset=[c for c in need if c in s])
        dev = s[s.per.eq("dev") & s.year.isin(DEV_YEARS)]
        te = s[s.per.eq("test")]
        if var.startswith("none"):
            pred = te.best.to_numpy()
        else:
            pred, params = run_variant(cell, var, dev, te)      # same fit as the preregistered params (dev rows)
            prm = json.loads(P.loc[cell, "params"])
            if isinstance(params, dict):
                assert all(abs(params[k] - prm[k]) < 1e-9 for k in prm), cell
            else:
                assert np.allclose(np.array(params), np.array(prm), atol=1e-6), (cell, params, prm)
        m_, lo, hi = boot_diff(ll(pred, te.y), ll(te.best, te.y), te.game_id.to_numpy(), rng)
        mb, blo, bhi = boot_diff((pred - te.y) ** 2, (te.best - te.y) ** 2, te.game_id.to_numpy(), rng)
        rows.append(dict(cell=cell, family=FAMILY[cell], variant=var, period="test 2023-01-01..2026-12-15", n=len(te),
                         games=int(te.game_id.nunique()), logloss_best=float(ll(te.best, te.y).mean()),
                         logloss_improved=float(ll(pred, te.y).mean()), diff=m_, lo=lo, hi=hi,
                         brier_best=float(np.mean((te.best - te.y) ** 2)), brier_improved=float(np.mean((pred - te.y) ** 2)),
                         brier_diff=mb, brier_lo=blo, brier_hi=bhi))
        te = te.assign(pred=pred)
        te.to_pickle(OUT / f"test_{cell}.pkl")
        print(cell, var, len(te), round(m_, 5), round(lo, 5), round(hi, 5))
    R = pd.DataFrame(rows)
    R["verdict"] = np.where(R.variant.str.startswith("none"), "same as best",
                            np.where(R.hi < 0, "BETTER", np.where(R.lo > 0, "WORSE", "not worse")))
    R.to_csv(RES / "improve_test_cells.csv", index=False)
    print(R[["cell", "variant", "n", "logloss_best", "logloss_improved", "diff", "lo", "hi", "verdict"]].round(5).to_string())
    json.dump({"draws": DRAWS["n"]}, open(OUT / "simulation_test.json", "w"))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    RES.mkdir(parents=True, exist_ok=True)
    st = sys.argv[1] if len(sys.argv) > 1 else "dev"
    {"build": build, "dev": dev_stage, "test": test_stage}[st]()
