#!/usr/bin/env python3
"""Ice hockey (NHL) market-anchored models, 18 December 2026 (MARKET_SPEC.md).

Owner decisions (typed 18 Dec 2026): bookmaker lines and prices may be model INPUTS and priors ("Sure" x2).
So here the market's own de-margined probability is the starting point and only the residual is modelled.

Data (all private, reused from the closing and edge rounds; nothing new downloaded):
  * development: sportsbookreviewsonline NHL archive, games 2016-01-01..2022-12-31 (the archive stops 28 Nov 2022):
    opening + closing moneyline, closing puck line (+-1.5) with prices, opening + closing total with prices;
  * test: Hugging Face minmaxxxer consensus files 2025-26 and 2026-27 (to 14 Dec 2026): no-vig opening and closing
    home-win probability, closing puck-line cover probability, opening and closing total line, closing over
    probability. No raw prices: returns use the no-vig probability plus the development median margin (said so);
  * spot check with real prices: Pinnacle one week (24-31 Oct 2026, HF minmaxxxer/pinnacle-closing-lines-nba-nhl).
  * the model: frozen v4 walk-forward distributions and the edge round's pre-game features (predicted starting goalie,
    travel), read from ~/sports_private_data/.../ice_hockey/edge/tables/ (not edited).
  No public prices exist for 2023-01..2025-06 (SBR 404s), so the test is the two HF seasons.

Models per market (ML = home win incl. OT/SO, PL = home covers the closing puck line, TOT = over the closing total):
  MKT      market de-margined probability (multiplicative)
  CAL      logit p = a*logit(p_mkt) + c                         (favourite-longshot / shading recalibration)
  BLEND    logit p = a*logit(p_mkt) + b*logit(p_model) + c      (encompassing blend)
  BLENDX   BLEND + c'x  (x: back-to-back, rest, predicted-starter goalie quality, travel, early season, play-off)
  GBM      HistGradientBoosting on [logit p_mkt, logit p_model, gap, x], monotone in logit p_mkt, shallow
  MODEL    the model alone (logit p_model)
  LINE     logit p = b*logit(p_model) + c + d'(line features)   (deployable when the request carries no price)
  LINEX    LINE + c'x
Selection: inner walk-forward inside development (fit on 2016..y-1, predict y, y = 2018..2022), mean log loss.
Opening-price models: OPENBL (blend of the opening no-vig probability and the model at the opener, bet at the opener)
and OMOVE (predict the opener-to-close move of the moneyline from the model gap + pre-game features).
Bet rules: residual-model EV rules, pre-registered bias rules (favourite-longshot, home underdog, totals shading,
back-to-back, early season, puck-line favourites), opening-price rules. Every rule tried is counted.

Protocol: every fit, selection and threshold uses games up to 2022-12-31; the test (`test`) is run once with the frozen
models and the frozen primary rule. Intervals: game bootstrap with 1,000,000 draws each (multinomial over exact value
groups / quantile groups with a within-group normal correction; see boot_ci).

Usage (OMP_NUM_THREADS=1, at most 2 processes):
  python3 market.py build    # private per-game table (prices, model probabilities, features)
  python3 market.py dev      # inner walk-forward model choice + development rules + freeze
  python3 market.py test     # frozen models and rules on the test seasons (run once)
  python3 market.py params   # committed parameters for predict_market.py (fit on development years only)
  python3 market.py split    # season split of the frozen rule's test result (descriptive)
"""
import json
import os
import pickle
import re
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
sys.path.insert(0, SPORT)
sys.path.insert(0, os.path.join(SPORT, "edge"))
import model as M  # noqa: E402
import closing as C  # noqa: E402  (read-only reuse: aliases, file list, price conversion)

PRIV_SPORT = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/ice_hockey")
ETAB = os.path.join(PRIV_SPORT, "edge", "tables")
MP = os.path.join(PRIV_SPORT, "market")
RES = os.path.join(HERE, "results")
os.makedirs(MP, exist_ok=True)
os.makedirs(RES, exist_ok=True)

DEV_START, DEV_END = "2016-01-01", "2022-12-31"
TEST_START, TEST_END = "2023-01-01", "2026-12-15"
INNER_YEARS = (2018, 2019, 2020, 2021, 2022)
SEED = 20261218
NB = int(os.environ.get("MARKET_NB", 1_000_000))  # bootstrap draws per reported interval
DRYRUN = os.environ.get("MARKET_DRYRUN") == "1"   # code check of `test` on development rows (no test data read)
if DRYRUN:
    RES = os.path.join(MP, "dryrun_results")
    os.makedirs(RES, exist_ok=True)
MODEL_NAME = "v4"       # frozen boost model (walk-forward)
MODEL_ALT = "v4+goalie_pred+travel"  # pre-game knowable edge variant (report only)
DRAWS = {"n": 0}


# ------------------------------------------------------------------ utilities
def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def sig(z):
    return 1 / (1 + np.exp(-np.asarray(z, float)))


def novig(d1, d2):
    a, b = 1 / np.asarray(d1, float), 1 / np.asarray(d2, float)
    return a / (a + b), a + b - 1


def boot_ci(x, rng, B=NB, K=64, chunk=100_000):
    """Game bootstrap of the mean of x with B draws.
    Values are grouped: every value with frequency >= n/K is its own exact group; the rest are split into
    equal-count quantile groups. A resample's sum is sum_g c_g*m_g + sqrt(sum_g c_g*s2_g)*z with c ~ Multinomial(n,
    group shares) - exact for exact groups, and a within-group normal correction otherwise (groups are narrow).
    Returns (lo, hi, P(mean <= 0))."""
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    n = len(x)
    if n == 0:
        return np.nan, np.nan, np.nan
    vals, cnt = np.unique(x, return_counts=True)
    if len(vals) <= K:
        m, s2, p = vals, np.zeros(len(vals)), cnt / n
    else:
        big = cnt >= n / K
        m, s2, p = list(vals[big]), [0.0] * int(big.sum()), list(cnt[big] / n)
        rest = np.sort(x[~np.isin(x, vals[big])])
        kk = max(1, K - int(big.sum()))
        for g in np.array_split(rest, min(kk, len(rest))):
            if len(g):
                m.append(g.mean())
                s2.append(g.var())
                p.append(len(g) / n)
        m, s2, p = np.array(m), np.array(s2), np.array(p)
        p = p / p.sum()
    out = np.empty(B)
    for s in range(0, B, chunk):
        k = min(chunk, B - s)
        c = rng.multinomial(n, p, size=k).astype(float)
        tot = c @ m
        if s2.any():
            tot = tot + np.sqrt(c @ s2) * rng.standard_normal(k)
        out[s:s + k] = tot / n
    DRAWS["n"] += B
    lo, hi = np.percentile(out, [2.5, 97.5])
    return float(lo), float(hi), float(np.mean(out <= 0))


def wilson(k, n, z=1.96):
    if n == 0:
        return np.nan, np.nan
    ph = k / n
    d = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / d
    h = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def ll(p, y):
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


# ------------------------------------------------------------------ build
def parse_sbr_puckline():
    """Closing puck line and its price per team row (16-column SBR seasons: col 10 = line, col 11 = price)."""
    out = {}
    for s in C.SBR_SEASONS:
        h = open(os.path.join(C.CL, "sbr", f"nhl-odds-{s}.htm"), encoding="utf8", errors="replace").read()
        rows = []
        for tr in re.findall(r"<tr.*?</tr>", h, re.S):
            c = [re.sub(r"<[^>]+>", "", x).strip() for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
            if len(c) == 16 and c[2] in ("V", "H", "N"):
                rows.append(c)
        y1 = int(s[:4])
        for a, b in zip(rows[0::2], rows[1::2]):
            mmdd = int(a[0])
            mo, dy = mmdd // 100, mmdd % 100
            yr = y1 if (len(s) == 4 or mo >= 10) else y1 + 1
            n = C._num
            out[(s, f"{yr:04d}-{mo:02d}-{dy:02d}", a[3], b[3])] = (n(a[10]), n(a[11]), n(b[10]), n(b[11]))
    return out


def rest_and_phase(nhl):
    """Days since each side's previous NHL game, back-to-back flags, team game number in the season."""
    d = nhl[["date", "home", "away", "stage"]].copy()
    d["day"] = pd.to_datetime(d.date).map(pd.Timestamp.toordinal)
    dd = pd.to_datetime(d.date)
    d["season"] = np.where(dd.dt.month >= 8, dd.dt.year, dd.dt.year - 1)
    long = pd.concat([pd.DataFrame(dict(i=d.index, team=d.home, day=d.day, season=d.season, side="h")),
                      pd.DataFrame(dict(i=d.index, team=d.away, day=d.day, season=d.season, side="a"))])
    long = long.sort_values(["team", "day", "i"])
    long["prev"] = long.groupby("team").day.shift(1)
    long["rest"] = (long.day - long.prev).fillna(30).clip(upper=30)
    long["gn"] = long.groupby(["team", "season"]).cumcount() + 1
    out = pd.DataFrame(index=d.index)
    for sd in ("h", "a"):
        x = long[long.side == sd].set_index("i")
        out[f"rest_{sd}"] = x.rest.reindex(d.index).to_numpy()
        out[f"gn_{sd}"] = x.gn.reindex(d.index).to_numpy()
    out["b2b_h"] = (out.rest_h == 1).astype(float)
    out["b2b_a"] = (out.rest_a == 1).astype(float)
    out["season"] = d.season.to_numpy()
    return out


def pinnacle_rows(nhl):
    p = os.path.join(PRIV_SPORT, "edge", "raw", "hf", "pinnacle__pinnacle_closing_lines_nba_nhl_2026_10.csv")
    x = pd.read_csv(p)
    x = x[x.league == "NHL"]
    nday = pd.to_datetime(nhl.date).map(pd.Timestamp.toordinal).to_numpy()
    rows = []
    for _, r in x.iterrows():
        h = C.HF_ALIAS.get(r.home_team, r.home_team)
        a = C.HF_ALIAS.get(r.away_team, r.away_team)
        day = pd.Timestamp(r.start_time_utc[:10]).toordinal()
        m = np.where((nhl.home.to_numpy() == h) & (nhl.away.to_numpy() == a) & (np.abs(nday - day) <= 1))[0]
        if len(m) != 1:
            continue
        i = m[0]
        sp = float(r.spread_close_line)  # home spread (sign as the file gives it for the home side)
        rows.append(dict(source="PIN", row=i, tdate=nhl.date.iat[i],
                         dmlo_h=r.moneyline_open_home, dmlo_a=r.moneyline_open_away,
                         dmlc_h=r.moneyline_close_home, dmlc_a=r.moneyline_close_away,
                         pl_h=sp, dpl_h=r.spread_close_home, dpl_a=r.spread_close_away,
                         to=r.total_open_line, tc=r.total_close_line, dto_over=r.total_open_over,
                         dto_under=r.total_open_under, dtc_over=r.total_close_over, dtc_under=r.total_close_under))
    return pd.DataFrame(rows), int(len(x))


def cmd_build():
    B = pickle.load(open(os.path.join(ETAB, "base_inputs.pkl"), "rb"))
    nhl = B["nhl"]
    res = pickle.load(open(os.path.join(ETAB, "model_dists.pkl"), "rb"))
    j = pd.read_pickle(os.path.join(ETAB, "market_joined.pkl"))
    F = pd.read_csv(os.path.join(ETAB, "feat_g_365_1500.csv"))  # frozen goalie hyper-parameters of the edge round
    fr = json.load(open(os.path.join(ETAB, "frozen_hyper.json")))
    assert (fr["half_life"], fr["prior"]) == (365.0, 1500.0)
    flip = j.flipped.to_numpy(bool)
    # ---- puck line: SBR (closing line + prices per team row), HF (closing home spread + no-vig cover probability)
    pl = parse_sbr_puckline()
    plh, dplh, dpla = np.full(len(j), np.nan), np.full(len(j), np.nan), np.full(len(j), np.nan)
    for k, r in enumerate(j.itertuples()):
        if r.source != "SBR":
            continue
        v = pl.get((r.season, r.date, r.away_src, r.home_src))
        if v is None:
            continue
        la, pa, lh, ph = v
        if flip[k]:
            la, pa, lh, ph = lh, ph, la, pa
        plh[k], dplh[k], dpla[k] = lh, C.american_to_dec(np.array([ph]))[0], C.american_to_dec(np.array([pa]))[0]
    hf = []
    for ds, fn in C.HF_FILES:
        if fn.endswith(".csv"):
            hf.append(pd.read_csv(os.path.join(C.CL, "hf", ds.replace("/", "_") + "__" + fn)))
    hf = pd.concat(hf, ignore_index=True).drop_duplicates("game_id")
    hfk = {(r.date_et, r.home_team, r.away_team): r for r in hf.itertuples()}
    hf_sp, hf_cov, hf_osp = np.full(len(j), np.nan), np.full(len(j), np.nan), np.full(len(j), np.nan)
    for k, r in enumerate(j.itertuples()):
        if r.source != "HF":
            continue
        h = hfk.get((r.date, r.home_src, r.away_src))
        if h is None:
            continue
        sp, cv, osp = float(h.close_spread_home), float(h.close_home_cover_prob), float(h.open_spread_home)
        if flip[k]:
            sp, cv, osp = -sp, 1 - cv, -osp
        hf_sp[k], hf_cov[k], hf_osp[k] = sp, cv, osp
    j["pl_h"] = np.where(j.source == "SBR", plh, hf_sp)
    j["dpl_h"], j["dpl_a"] = dplh, dpla
    j["hf_pl_cover_h"], j["hf_open_pl_h"] = hf_cov, hf_osp
    # HF over probability is not orientation dependent; HF opening/closing ML already oriented by the edge join
    pj, pn = pinnacle_rows(nhl)
    keep = ["source", "row", "tdate", "dmlo_h", "dmlo_a", "dmlc_h", "dmlc_a", "to", "tc", "dto_over", "dto_under",
            "dtc_over", "dtc_under", "hf_po_home", "hf_pc_home", "pc_over", "pl_h", "dpl_h", "dpl_a", "hf_pl_cover_h"]
    g = pd.concat([j[keep], pj.reindex(columns=keep)], ignore_index=True)
    r = g.row.to_numpy(int)
    sbr_like = g.source.isin(["SBR", "PIN"]).to_numpy()
    # ---- market no-vig probabilities (home win, home cover, over), opening and closing, and the overrounds
    pc_s, mc_ml = novig(g.dmlc_h, g.dmlc_a)
    po_s, mo_ml = novig(g.dmlo_h, g.dmlo_a)
    g["q_ml_c"] = np.where(sbr_like, pc_s, g.hf_pc_home)
    g["q_ml_o"] = np.where(sbr_like, po_s, g.hf_po_home)
    g["ov_ml_c"], g["ov_ml_o"] = np.where(sbr_like, mc_ml, np.nan), np.where(sbr_like, mo_ml, np.nan)
    ppl, mpl = novig(g.dpl_h, g.dpl_a)
    g["q_pl_c"] = np.where(sbr_like, ppl, g.hf_pl_cover_h)
    g["ov_pl_c"] = np.where(sbr_like, mpl, np.nan)
    poc, mtc = novig(g.dtc_over, g.dtc_under)
    poo, mto = novig(g.dto_over, g.dto_under)
    g["q_tot_c"] = np.where(sbr_like, poc, g.pc_over)
    g["q_tot_o"] = np.where(sbr_like, poo, np.nan)
    g["ov_tot_c"], g["ov_tot_o"] = np.where(sbr_like, mtc, np.nan), np.where(sbr_like, mto, np.nan)
    # ---- outcomes (results-table orientation)
    hg, ag = nhl.hg.to_numpy(float)[r], nhl.ag.to_numpy(float)[r]
    g["hg"], g["ag"] = hg, ag
    mg, tt = hg - ag, hg + ag
    g["y_ml"] = (mg > 0).astype(float)
    s = g.pl_h.to_numpy(float)
    g["y_pl"] = np.where(np.isfinite(s), (mg + s > 0).astype(float), np.nan)
    g.loc[np.isfinite(s) & (mg + s == 0), "y_pl"] = np.nan
    T = g.tc.to_numpy(float)
    g["y_tot"] = np.where(np.isfinite(T) & (tt != T), (tt > T).astype(float), np.nan)
    To = g.to.to_numpy(float)
    g["y_tot_o"] = np.where(np.isfinite(To) & (tt != To), (tt > To).astype(float), np.nan)
    # ---- model probabilities at the market's own lines (walk-forward distributions, never fitted on prices)
    for name, tag in ((MODEL_NAME, "m"), (MODEL_ALT, "g")):
        pm, pt = res[name]
        pm, pt = pm[r], pt[r]
        g[f"{tag}_ml"] = M.p_margin_gt(pm, np.zeros(len(g)))
        sz = np.where(np.isfinite(s), s, -1.5)
        g[f"{tag}_pl"] = np.where(np.isfinite(s), M.p_margin_gt(pm, -sz), np.nan)
        for lab, L in (("tot", T), ("tot_o", To)):
            Lz = np.where(np.isfinite(L), L, 5.5)
            pov, peq = M.p_total_gt(pt, Lz), M.p_total_eq(pt, Lz)
            g[f"{tag}_{lab}"] = np.where(np.isfinite(L), pov / np.clip(1 - peq, 1e-9, None), np.nan)
            g[f"{tag}_{lab}_push"] = np.where(np.isfinite(L), peq, np.nan)
    # ---- pre-game features (all knowable before the game: schedule, earlier goalie starts, arena table)
    RP = rest_and_phase(nhl)
    for c in RP.columns:
        g[c] = RP[c].to_numpy()[r]
    dq_h = np.nan_to_num((F.q_pred_h - F.q_norm_h).to_numpy())
    dq_a = np.nan_to_num((F.q_pred_a - F.q_norm_a).to_numpy())
    g["dq_h"], g["dq_a"] = dq_h[r], dq_a[r]
    g["new_h"], g["new_a"] = np.nan_to_num(F.new_pred_h.to_numpy())[r], np.nan_to_num(F.new_pred_a.to_numpy())[r]
    g["km_h"], g["km_a"] = np.nan_to_num(F.km_h.to_numpy())[r] / 1000, np.nan_to_num(F.km_a.to_numpy())[r] / 1000
    g["playoff"] = (nhl.stage.to_numpy()[r] == "PLAYOFF").astype(float)
    g["early"] = ((g.gn_h <= 20) | (g.gn_a <= 20)).astype(float)
    g["year"] = pd.to_datetime(g.tdate).dt.year
    g.to_pickle(os.path.join(MP, "games.pkl"))
    summ = g.groupby("source").agg(games=("row", "size"), first=("tdate", "min"), last=("tdate", "max"),
                                   ml=("q_ml_c", lambda v: int(np.isfinite(v).sum())),
                                   pl=("q_pl_c", lambda v: int(np.isfinite(v).sum())),
                                   tot=("q_tot_c", lambda v: int(np.isfinite(v).sum())))
    print(summ.to_string())
    print("pinnacle joined", len(pj), "of", pn)
    summ.reset_index().to_csv(os.path.join(RES, "market_data_coverage.csv"), index=False)


# ------------------------------------------------------------------ design matrices per market
def side_x(g):
    """Home-perspective pre-game residual features (ML, PL)."""
    return np.column_stack([g.b2b_h - g.b2b_a, np.minimum(g.rest_h, 4) - np.minimum(g.rest_a, 4),
                            g.dq_h - g.dq_a, g.new_h - g.new_a, g.km_h - g.km_a, g.playoff, g.early]).astype(float)


def tot_x(g):
    return np.column_stack([g.b2b_h + g.b2b_a, g.dq_h + g.dq_a, g.new_h + g.new_a, g.km_h + g.km_a, g.playoff,
                            g.early, g.tc - 6.0]).astype(float)


XNAMES = {"side": ["b2b_diff", "rest_diff", "goalie_dq_diff", "goalie_new_diff", "km_diff", "playoff", "early"],
          "tot": ["b2b_sum", "goalie_dq_sum", "goalie_new_sum", "km_sum", "playoff", "early", "line_minus_6"]}


def market_cols(mk):
    """(market prob column, model prob column, outcome column, x builder, line-feature builder)"""
    if mk == "ML":
        return "q_ml_c", "m_ml", "y_ml", side_x, lambda g: np.zeros((len(g), 0))
    if mk == "PL":
        return "q_pl_c", "m_pl", "y_pl", side_x, lambda g: np.column_stack([(g.pl_h < 0).astype(float)])
    return "q_tot_c", "m_tot", "y_tot", tot_x, lambda g: np.column_stack([g.tc - 6.0, (g.tc % 1 == 0).astype(float)])


MODELS = ("MKT", "CAL", "BLEND", "BLENDX", "GBM", "MODEL", "LINE", "LINEX")


def design(g, mk, kind):
    qc, mc, yc, xf, lf = market_cols(mk)
    lq, lm = logit(g[qc]), logit(g[mc])
    if kind == "CAL":
        return np.column_stack([lq])
    if kind == "BLEND":
        return np.column_stack([lq, lm])
    if kind == "BLENDX":
        return np.column_stack([lq, lm, xf(g)])
    if kind == "GBM":
        return np.column_stack([lq, lm, lm - lq, xf(g)])
    if kind == "MODEL":
        return np.column_stack([lm])
    if kind == "LINE":
        return np.column_stack([lm, lf(g)])
    if kind == "LINEX":
        return np.column_stack([lm, lf(g), xf(g)])
    raise ValueError(kind)


class Fitted:
    def __init__(self, kind, mk):
        self.kind, self.mk = kind, mk

    def fit(self, g):
        qc, mc, yc, xf, lf = market_cols(self.mk)
        y = g[yc].to_numpy(float)
        if self.kind == "MKT":
            return self
        X = design(g, self.mk, self.kind)
        if self.kind == "GBM":
            from sklearn.ensemble import HistGradientBoostingClassifier
            mono = [1, 0, 0] + [0] * (X.shape[1] - 3)
            self.m = HistGradientBoostingClassifier(max_depth=2, learning_rate=0.03, max_iter=150, l2_regularization=5.0,
                                                    min_samples_leaf=300, monotonic_cst=mono, random_state=SEED)
            self.m.fit(X, y)
            return self
        from scipy.optimize import minimize
        self.mu = X.mean(0)
        self.sd = X.std(0) + 1e-9
        if self.kind in ("CAL", "BLEND", "MODEL"):  # keep raw logit scale for interpretability (a, b slopes)
            self.mu, self.sd = np.zeros(X.shape[1]), np.ones(X.shape[1])
        if self.kind in ("BLENDX", "LINE", "LINEX"):  # the first columns (logits) on raw scale too
            k0 = 2 if self.kind == "BLENDX" else 1
            self.mu[:k0], self.sd[:k0] = 0, 1
        Z = (X - self.mu) / self.sd
        Z1 = np.column_stack([np.ones(len(Z)), Z])
        lam = 1.0  # small ridge on non-intercept terms (per game: lam/n)

        def f(w):
            z = Z1 @ w
            p = sig(z)
            v = np.mean(np.logaddexp(0, z) - y * z) + lam * (w[1:] @ w[1:]) / len(y)
            gr = Z1.T @ (p - y) / len(y)
            gr[1:] += 2 * lam * w[1:] / len(y)
            return v, gr
        w0 = np.zeros(Z1.shape[1])
        w0[1] = 1.0
        self.w = minimize(f, w0, jac=True, method="L-BFGS-B").x
        return self

    def predict(self, g):
        qc = market_cols(self.mk)[0]
        if self.kind == "MKT":
            return np.clip(g[qc].to_numpy(float), 1e-6, 1 - 1e-6)
        X = design(g, self.mk, self.kind)
        if self.kind == "GBM":
            return self.m.predict_proba(X)[:, 1]
        Z = (X - self.mu) / self.sd
        return sig(self.w[0] + Z @ self.w[1:])

    def params(self):
        if self.kind in ("MKT", "GBM"):
            return None
        names = {"CAL": ["logit_p_mkt"], "BLEND": ["logit_p_mkt", "logit_p_model"], "MODEL": ["logit_p_model"]}
        side = "tot" if self.mk == "TOT" else "side"
        lfn = {"ML": [], "PL": ["home_is_favourite"], "TOT": ["line_minus_6", "integer_line"]}[self.mk]
        names["BLENDX"] = ["logit_p_mkt", "logit_p_model"] + XNAMES[side]
        names["LINE"] = ["logit_p_model"] + lfn
        names["LINEX"] = ["logit_p_model"] + lfn + XNAMES[side]
        # convert to raw-scale coefficients
        b = self.w[1:] / self.sd
        c = self.w[0] - float((self.w[1:] * self.mu / self.sd).sum())
        return dict(intercept=float(c), **{n: float(v) for n, v in zip(names[self.kind], b)})


def valid_rows(g, mk):
    qc, mc, yc, _, _ = market_cols(mk)
    ok = np.isfinite(g[qc]) & np.isfinite(g[mc]) & np.isfinite(g[yc]) & (g[qc] > 0) & (g[qc] < 1)
    if mk == "PL":
        ok &= g.pl_h.abs() == 1.5
    if mk == "TOT":
        ok &= np.isfinite(g.tc)
    return g[ok.to_numpy()].copy()


def dev_rows(g):
    return g[(g.source == "SBR") & (g.tdate >= DEV_START) & (g.tdate <= DEV_END)].copy()


def test_rows(g, src="HF"):
    if DRYRUN:  # development rows 2021-2022 stand in for the test (code check only)
        x = g[(g.source == "SBR") & (g.tdate >= "2021-01-01") & (g.tdate <= DEV_END)].copy()
        return x if src == "HF" else x.iloc[:0]
    return g[(g.source == src) & (g.tdate >= TEST_START) & (g.tdate <= TEST_END)].copy()


# ------------------------------------------------------------------ prices and bets
def margins(gd):
    return dict(ml_c=float(np.nanmedian(gd.ov_ml_c)), ml_o=float(np.nanmedian(gd.ov_ml_o)),
                pl_c=float(np.nanmedian(gd.ov_pl_c)), tot_c=float(np.nanmedian(gd.ov_tot_c)),
                tot_o=float(np.nanmedian(gd.ov_tot_o)))


def close_prices(g, mk, mg):
    """Decimal closing prices (side A = home / over, side B = away / under). Real prices for SBR and PIN; HF: the
    consensus no-vig probability with the development median closing margin of the market."""
    real = g.source.isin(["SBR", "PIN"]).to_numpy()
    if mk == "ML":
        a, b, q, m = g.dmlc_h, g.dmlc_a, g.q_ml_c, mg["ml_c"]
    elif mk == "PL":
        a, b, q, m = g.dpl_h, g.dpl_a, g.q_pl_c, mg["pl_c"]
    else:
        a, b, q, m = g.dtc_over, g.dtc_under, g.q_tot_c, mg["tot_c"]
    q = q.to_numpy(float)
    da = np.where(real, a, 1 / (q * (1 + m)))
    db = np.where(real, b, 1 / ((1 - q) * (1 + m)))
    return da, db


def open_prices(g, mk, mg):
    real = g.source.isin(["SBR", "PIN"]).to_numpy()
    if mk == "ML":
        q = g.q_ml_o.to_numpy(float)
        return (np.where(real, g.dmlo_h, 1 / (q * (1 + mg["ml_o"]))),
                np.where(real, g.dmlo_a, 1 / ((1 - q) * (1 + mg["ml_o"]))), q)
    # totals: the HF main line is the one closest to 50/50 -> assume a fair 50/50 opening with the dev margin
    q = np.where(real, g.q_tot_o, 0.5)
    return (np.where(real, g.dto_over, 1 / (0.5 * (1 + mg["tot_o"]))),
            np.where(real, g.dto_under, 1 / (0.5 * (1 + mg["tot_o"]))), q)


def bets_from(g, mk, pick_a, pick_b, da, db, y, clv=None):
    """Flat 1-unit bets; pick_a/pick_b boolean masks for side A (home/over) or B (away/under)."""
    side_a = pick_a & ~pick_b
    sel = (pick_a | pick_b) & np.isfinite(da) & np.isfinite(db)
    dec = np.where(side_a, da, db)[sel]
    yy = y[sel]
    win = np.where(side_a[sel], yy, 1 - yy)
    ret = np.where(np.isnan(win), 0.0, np.where(win == 1, dec - 1, -1.0))
    out = pd.DataFrame(dict(date=g.tdate.to_numpy()[sel], win=win, dec=dec, ret=ret))
    if clv is not None:
        out["clv"] = clv[sel]
    return out


def summarise(b, rng, label):
    dec = b[np.isfinite(b.win)]
    k, n = int(dec.win.sum()), len(dec)
    lo, hi = wilson(k, n)
    r = dict(rule=label, bets=int(len(b)), decided=n, hit=k / n if n else np.nan, hit_lo=lo, hit_hi=hi,
             breakeven=float(np.mean(1 / dec.dec)) if n else np.nan,
             roi=float(b.ret.mean()) if len(b) else np.nan)
    r["roi_lo"], r["roi_hi"], r["p_roi_le_0"] = boot_ci(b.ret.to_numpy(), rng) if len(b) else (np.nan,) * 3
    if "clv" in b and len(b):
        c = b.clv.dropna()
        r["clv"] = float(c.mean()) if len(c) else np.nan
        r["clv_n"] = int(len(c))
    return r


# ---- rule definitions. Each returns (pick_a, pick_b, price kind) on a table g with model predictions attached.
def bias_rules():
    R = {}
    R["B01 ML all closing favourites"] = ("ML", lambda g: (g.q_ml_c > 0.5, g.q_ml_c < 0.5))
    R["B02 ML all closing underdogs"] = ("ML", lambda g: (g.q_ml_c < 0.5, g.q_ml_c > 0.5))
    R["B03 ML heavy favourites (p>=0.65)"] = ("ML", lambda g: (g.q_ml_c >= 0.65, g.q_ml_c <= 0.35))
    R["B04 ML longshots (p<=0.35)"] = ("ML", lambda g: (g.q_ml_c <= 0.35, g.q_ml_c >= 0.65))
    R["B05 ML home underdogs"] = ("ML", lambda g: (g.q_ml_c < 0.5, g.q_ml_c > 9))
    R["B06 ML against a back-to-back side vs a rested side"] = (
        "ML", lambda g: ((g.b2b_a == 1) & (g.b2b_h == 0), (g.b2b_h == 1) & (g.b2b_a == 0)))
    R["B07 PL favourites -1.5"] = ("PL", lambda g: (g.pl_h < 0, g.pl_h > 0))
    R["B08 PL underdogs +1.5"] = ("PL", lambda g: (g.pl_h > 0, g.pl_h < 0))
    R["B09 TOT all overs"] = ("TOT", lambda g: (g.tc > 0, g.tc < 0))
    R["B10 TOT all unders"] = ("TOT", lambda g: (g.tc < 0, g.tc > 0))
    R["B11 TOT unders when line >= 6.5"] = ("TOT", lambda g: (g.tc < 0, g.tc >= 6.5))
    R["B12 TOT overs when line <= 5.5"] = ("TOT", lambda g: (g.tc <= 5.5, g.tc < 0))
    R["B13 TOT overs when a side is on a back-to-back"] = ("TOT", lambda g: ((g.b2b_h + g.b2b_a) >= 1, g.tc < 0))
    R["B14 ML early season, model side when |model-market|>=0.05"] = (
        "ML", lambda g: ((g.early == 1) & (g.m_ml - g.q_ml_c >= 0.05), (g.early == 1) & (g.q_ml_c - g.m_ml >= 0.05)))
    return R


def residual_rule_masks(p, da, db, thr):
    ev_a = p * da - 1
    ev_b = (1 - p) * db - 1
    a = (ev_a >= thr) & (ev_a >= ev_b)
    b = (ev_b >= thr) & (ev_b > ev_a)
    return a, b


RES_THR = (0.0, 0.02, 0.04)


# ------------------------------------------------------------------ opening-price models
def open_design(g, mk, kind):
    if mk == "ML":
        lq, lm = logit(g.q_ml_o), logit(g.m_ml)
        x = side_x(g)
    else:
        lq, lm = logit(g.q_tot_o.fillna(0.5)), logit(g.m_tot_o)
        x = tot_x(g.assign(tc=g.to))
    if kind == "OPENBL":
        return np.column_stack([lq, lm])
    if kind == "OPENBLX":
        return np.column_stack([lq, lm, x])
    raise ValueError(kind)


def fit_logit(X, y, lam=1.0):
    from scipy.optimize import minimize
    Z1 = np.column_stack([np.ones(len(X)), X])

    def f(w):
        z = Z1 @ w
        v = np.mean(np.logaddexp(0, z) - y * z) + lam * (w[1:] @ w[1:]) / len(y)
        gr = Z1.T @ (sig(z) - y) / len(y)
        gr[1:] += 2 * lam * w[1:] / len(y)
        return v, gr
    w0 = np.zeros(Z1.shape[1])
    w0[1] = 1.0
    return minimize(f, w0, jac=True, method="L-BFGS-B").x


def fit_ols(X, y, lam=1.0):
    Z1 = np.column_stack([np.ones(len(X)), X])
    A = Z1.T @ Z1 + lam * np.diag([0] + [1] * X.shape[1])
    return np.linalg.solve(A, Z1.T @ y)


def omove_design(g):
    lq, lm = logit(g.q_ml_o), logit(g.m_ml)
    return np.column_stack([lm - lq, g.dq_h - g.dq_a, g.b2b_h - g.b2b_a, g.new_h - g.new_a])


def open_valid(g, mk):
    if mk == "ML":
        ok = np.isfinite(g.q_ml_o) & np.isfinite(g.y_ml) & np.isfinite(g.q_ml_c)
    else:
        ok = np.isfinite(g.to) & np.isfinite(g.y_tot_o) & np.isfinite(g.m_tot_o)
    return g[ok.to_numpy()].copy()


# ------------------------------------------------------------------ dev
def inner_walk(gm, mk, kinds):
    """Inner walk-forward predictions inside development: fit on SBR 2016..y-1, predict y."""
    preds = {k: np.full(len(gm), np.nan) for k in kinds}
    yr = gm.year.to_numpy()
    for y in INNER_YEARS:
        tr, te = (yr < y), (yr == y)
        if not te.any():
            continue
        for k in kinds:
            f = Fitted(k, mk).fit(gm[tr])
            preds[k][te] = f.predict(gm[te])
    return preds


def cmd_dev():
    t0 = time.time()
    g = pd.read_pickle(os.path.join(MP, "games.pkl"))
    gd = dev_rows(g)
    mg = margins(gd)
    rng = np.random.default_rng(SEED)
    rows_m, rows_r, chosen = [], [], {}
    count = dict(models=0, rules=0)
    inner_store = {}
    bets_store = {}
    for mk in ("ML", "PL", "TOT"):
        gm = valid_rows(gd, mk)
        yc = market_cols(mk)[2]
        preds = inner_walk(gm, mk, MODELS)
        count["models"] += len(MODELS)
        ins = np.isin(gm.year.to_numpy(), INNER_YEARS)
        y = gm[yc].to_numpy(float)[ins]
        base = ll(preds["MKT"][ins], y)
        for k in MODELS:
            p = preds[k][ins]
            d = ll(p, y) - base
            lo, hi, _ = boot_ci(d, rng)
            rows_m.append(dict(market=mk, model=k, period="dev inner walk 2018-2022", games=int(ins.sum()),
                               logloss=float(ll(p, y).mean()), brier=float(np.mean((p - y) ** 2)),
                               ll_minus_market=float(d.mean()), ll_diff_lo=lo, ll_diff_hi=hi))
        # choose: priced model with the lowest inner-walk log loss; the market itself wins ties/unless clearly better
        priced = [k for k in ("MKT", "CAL", "BLEND", "BLENDX", "GBM")]
        ll_of = {k: float(ll(preds[k][ins], y).mean()) for k in MODELS}
        best = min(priced, key=lambda k: ll_of[k])
        noprice = min(("MODEL", "LINE", "LINEX"), key=lambda k: ll_of[k])
        chosen[mk] = dict(priced=best, noprice=noprice, ll=ll_of)
        print(mk, "inner-walk log loss", {k: round(v, 5) for k, v in ll_of.items()}, "->", best, noprice, flush=True)
        inner_store[mk] = (gm, preds, ins)
        # residual EV rules at the closing price with the chosen priced model and the BLEND (inner-walk predictions)
        gi = gm[ins]
        da, db = close_prices(gi, mk, mg)
        gi_h = gi.assign(source="HF")  # replay with test-style assumed prices (no-vig close + median margin)
        da_h, db_h = close_prices(gi_h, mk, mg)
        for k in sorted({"BLEND"} | ({best} - {"MKT"})):
            p = preds[k][ins]
            for thr in RES_THR:
                a, b = residual_rule_masks(p, da, db, thr)
                bt = bets_from(gi, mk, a, b, da, db, gi[yc].to_numpy(float))
                lab = f"R {mk} {k} EV>={thr:.2f} at close"
                rows_r.append(dict(period="dev inner walk 2018-2022 (SBR closing prices)", market=mk, kind="residual",
                                   model=k, thr=thr, **summarise(bt, rng, lab)))
                bets_store[lab] = bt
                count["rules"] += 1
                a, b = residual_rule_masks(p, da_h, db_h, thr)
                bt = bets_from(gi_h, mk, a, b, da_h, db_h, gi[yc].to_numpy(float))
                rows_r.append(dict(period="dev replay, assumed prices (test-style)", market=mk, kind="replay",
                                   model=k, thr=thr, **summarise(bt, rng, lab)))
    # bias rules, full development 2016-2022 at SBR closing prices
    for lab, (mk, fn) in bias_rules().items():
        gm = valid_rows(gd, mk)
        a, b = fn(gm)
        a, b = a.to_numpy(bool), b.to_numpy(bool)
        da, db = close_prices(gm, mk, mg)
        bt = bets_from(gm, mk, a, b, da, db, gm[market_cols(mk)[2]].to_numpy(float))
        rows_r.append(dict(period="dev 2016-2022 (SBR closing prices)", market=mk, kind="bias", model="-", thr=np.nan,
                           **summarise(bt, rng, lab)))
        bets_store[lab] = bt
        count["rules"] += 1
    # opening-price models (inner walk), bet at the opener, CLV vs the close
    for mk in ("ML", "TOT"):
        go = open_valid(gd, mk)
        yr = go.year.to_numpy()
        yc = "y_ml" if mk == "ML" else "y_tot_o"
        pr = {k: np.full(len(go), np.nan) for k in ("OPENMKT", "OPENBL", "OPENBLX", "OMOVE")}
        pr_h = {k: np.full(len(go), np.nan) for k in ("OPENBL", "OPENBLX", "OMOVE")}
        go_h = go.assign(source="HF")
        if mk == "TOT":  # test-style: no opening total price -> market input 0.5 at the opening line
            go_h["q_tot_o"] = np.nan
        for yy in INNER_YEARS:
            tr, te = yr < yy, yr == yy
            for k in ("OPENBL", "OPENBLX"):
                w = fit_logit(open_design(go[tr], mk, k), go[tr][yc].to_numpy(float))
                pr[k][te] = sig(np.column_stack([np.ones(te.sum()), open_design(go[te], mk, k)]) @ w)
                pr_h[k][te] = sig(np.column_stack([np.ones(te.sum()), open_design(go_h[te], mk, k)]) @ w)
            if mk == "ML":
                X = omove_design(go[tr])
                w = fit_ols(X, logit(go[tr].q_ml_c) - logit(go[tr].q_ml_o))
                pr["OMOVE"][te] = sig(logit(go[te].q_ml_o) + np.column_stack([np.ones(te.sum()), omove_design(go[te])]) @ w)
                pr_h["OMOVE"][te] = pr["OMOVE"][te]
        q0 = go.q_ml_o.to_numpy(float) if mk == "ML" else go.q_tot_o.to_numpy(float)
        pr["OPENMKT"] = q0
        count["models"] += 3 if mk == "ML" else 2
        ins = np.isin(yr, INNER_YEARS) & np.isfinite(q0)
        y = go[yc].to_numpy(float)[ins]
        base = ll(q0[ins], y)
        for k, p in pr.items():
            if not np.isfinite(p[ins]).all():
                continue
            d = ll(p[ins], y) - base
            lo, hi, _ = boot_ci(d, rng)
            rows_m.append(dict(market=mk + "_OPEN", model=k, period="dev inner walk 2018-2022", games=int(ins.sum()),
                               logloss=float(ll(p[ins], y).mean()), brier=float(np.mean((p[ins] - y) ** 2)),
                               ll_minus_market=float(d.mean()), ll_diff_lo=lo, ll_diff_hi=hi))
        gi = go[ins]
        da, db, _ = open_prices(gi, mk, mg)
        clv_a, clv_b = open_clv(gi, mk)
        for k in (("OPENBL", "OPENBLX", "OMOVE") if mk == "ML" else ("OPENBL", "OPENBLX")):
            for thr in RES_THR:
                a, b = residual_rule_masks(pr[k][ins], da, db, thr)
                clv = np.where(a, clv_a, clv_b)
                bt = bets_from(gi, mk, a, b, da, db, gi[yc].to_numpy(float), clv=clv)
                lab = f"O {mk} {k} EV>={thr:.2f} at open"
                rows_r.append(dict(period="dev inner walk 2018-2022 (SBR opening prices)", market=mk, kind="opening",
                                   model=k, thr=thr, **summarise(bt, rng, lab)))
                bets_store[lab] = bt
                count["rules"] += 1
                gh = go_h[ins]
                dah, dbh, _ = open_prices(gh, mk, mg)
                ch_a, ch_b = open_clv(gh, mk)
                a, b = residual_rule_masks(pr_h[k][ins], dah, dbh, thr)
                bt = bets_from(gh, mk, a, b, dah, dbh, gi[yc].to_numpy(float), clv=np.where(a, ch_a, ch_b))
                rows_r.append(dict(period="dev replay, assumed prices (test-style)", market=mk, kind="replay",
                                   model=k, thr=thr, **summarise(bt, rng, lab)))
    rm = pd.DataFrame(rows_m)
    rr = pd.DataFrame(rows_r)
    rm.to_csv(os.path.join(RES, "market_models_dev.csv"), index=False)
    rr.to_csv(os.path.join(RES, "market_rules_dev.csv"), index=False)
    print(rm.to_string(), flush=True)
    print(rr[["rule", "period", "bets", "hit", "roi", "roi_lo", "roi_hi"]].to_string(), flush=True)
    # freeze the primary rule: the highest development lower 95% bound of the return among rules with >= 200 bets
    # (decided before the test; ranks by evidence rather than by the raw ROI, which favours small noisy rules).
    # It "qualifies" only if that bound is above 0 (if none qualifies the best one is still frozen and reported).
    cand = rr[(rr.bets >= 200) & (rr.kind != "replay")].sort_values("roi_lo", ascending=False)
    top = cand.iloc[0].to_dict()
    frozen = dict(primary_rule=top["rule"], market=top["market"], kind=top["kind"], model=top["model"],
                  thr=None if pd.isna(top["thr"]) else float(top["thr"]), dev_bets=int(top["bets"]),
                  dev_roi=float(top["roi"]), dev_roi_lo=float(top["roi_lo"]), dev_roi_hi=float(top["roi_hi"]),
                  qualifies_dev=bool(top["roi_lo"] > 0), rules_tried=int(count["rules"]),
                  models_tried=int(count["models"]), chosen=chosen, margins=mg,
                  dev_rules_with_lo_above_0=int(((rr.roi_lo > 0) & (rr.kind != "replay")).sum()))
    json.dump(frozen, open(os.path.join(MP, "frozen.json"), "w"), indent=1, default=float)
    json.dump(frozen, open(os.path.join(RES, "market_frozen.json"), "w"), indent=1, default=float)
    print("FROZEN", json.dumps(frozen, default=float, indent=1), flush=True)
    bt = bets_store[frozen["primary_rule"]]
    yy = pd.to_datetime(bt.date).dt.year
    by = [dict(set="dev", year=int(y), **summarise(bt[yy == y], rng, frozen["primary_rule"])) for y in sorted(set(yy))]
    pd.DataFrame(by).to_csv(os.path.join(RES, "market_frozen_rule_by_year_dev.csv"), index=False)
    print(pd.DataFrame(by).to_string(), flush=True)
    flb(gd, rng, "dev 2016-2022 SBR")
    sim_note("dev")
    print("dev seconds", round(time.time() - t0), flush=True)


def open_clv(g, mk):
    """1 when the close moved toward the side (ML: no-vig close prob above open; totals: line moved toward the side,
    or same line and the side's no-vig probability rose). HF totals with no line move carry no CLV information."""
    if mk == "ML":
        a = np.array((g.q_ml_c > g.q_ml_o).to_numpy(), dtype=float)
        b = np.array((g.q_ml_c < g.q_ml_o).to_numpy(), dtype=float)
        tie = np.isclose(g.q_ml_c.to_numpy(float), g.q_ml_o.to_numpy(float))
        a[tie], b[tie] = np.nan, np.nan
        return a, b
    same = (g.tc == g.to).to_numpy()
    real = g.source.isin(["SBR", "PIN"]).to_numpy()
    qo, qc = g.q_tot_o.to_numpy(float), g.q_tot_c.to_numpy(float)
    a = np.where(same, np.where(real, (qc > qo).astype(float), np.nan), (g.tc > g.to).to_numpy(float))
    b = np.where(same, np.where(real, (qc < qo).astype(float), np.nan), (g.tc < g.to).to_numpy(float))
    tie = same & real & np.isclose(qc, qo)
    a[tie], b[tie] = np.nan, np.nan
    return a, b


def flb(g, rng, label, write=True):
    """Favourite-longshot table: closing no-vig ML probability (favourite's side) in bins vs actual win rate."""
    gm = valid_rows(g, "ML")
    qf = np.maximum(gm.q_ml_c, 1 - gm.q_ml_c).to_numpy()
    yf = np.where(gm.q_ml_c >= 0.5, gm.y_ml, 1 - gm.y_ml)
    bins = [0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 1.0]
    rows = []
    for lo_, hi_ in zip(bins[:-1], bins[1:]):
        s = (qf >= lo_) & (qf < hi_)
        if s.sum() == 0:
            continue
        d = yf[s] - qf[s]
        lo, hi, _ = boot_ci(d, rng)
        rows.append(dict(set=label, fav_prob_bin=f"{lo_:.2f}-{hi_:.2f}", games=int(s.sum()), implied=float(qf[s].mean()),
                         actual=float(yf[s].mean()), actual_minus_implied=float(d.mean()), diff_lo=lo, diff_hi=hi))
    out = pd.DataFrame(rows)
    p = os.path.join(RES, "market_flb_calibration.csv")
    if write:
        old = pd.read_csv(p) if os.path.exists(p) else pd.DataFrame()
        if len(old):
            old = old[old.set != label]
        pd.concat([old, out], ignore_index=True).to_csv(p, index=False)
    print(out.to_string(), flush=True)
    return out


def sim_note(stage):
    p = os.path.join(RES, "market_simulation.json")
    d = json.load(open(p)) if os.path.exists(p) else {}
    d[f"bootstrap_draws_{stage}"] = int(DRAWS["n"])
    d["draws"] = int(sum(v for k, v in d.items() if k.startswith("bootstrap_draws_")))
    d["draws_per_interval"] = NB
    json.dump(d, open(p, "w"), indent=1)


# ------------------------------------------------------------------ test (run once)
def cmd_test():
    g = pd.read_pickle(os.path.join(MP, "games.pkl"))
    fr = json.load(open(os.path.join(MP, "frozen.json")))
    flag = os.path.join(MP, "DRYRUN_DONE" if DRYRUN else "TEST_DONE")
    if os.path.exists(flag) and "--again" not in sys.argv and not DRYRUN:
        raise SystemExit("test already run once (TEST_DONE); refusing to re-run")
    gd = dev_rows(g)
    mg = fr["margins"]
    rng = np.random.default_rng(SEED + 1)
    rows_m, rows_r = [], []
    fitted = {}
    for src in ("HF", "PIN"):
        gt_all = test_rows(g, src)
        for mk in ("ML", "PL", "TOT"):
            gm_d = valid_rows(gd, mk)
            gt = valid_rows(gt_all, mk)
            if len(gt) == 0:
                continue
            yc = market_cols(mk)[2]
            y = gt[yc].to_numpy(float)
            preds = {}
            for k in MODELS:
                if (mk, k) not in fitted:
                    fitted[(mk, k)] = Fitted(k, mk).fit(gm_d)
                preds[k] = fitted[(mk, k)].predict(gt)
            base = ll(preds["MKT"], y)
            for k in MODELS:
                p = preds[k]
                d = ll(p, y) - base
                lo, hi, _ = boot_ci(d, rng)
                db_ = (p - y) ** 2 - (preds["MKT"] - y) ** 2
                blo, bhi, _ = boot_ci(db_, rng)
                rows_m.append(dict(market=mk, model=k, period=f"test {src}", games=len(gt), logloss=float(ll(p, y).mean()),
                                   brier=float(np.mean((p - y) ** 2)), ll_minus_market=float(d.mean()), ll_diff_lo=lo,
                                   ll_diff_hi=hi, brier_minus_market=float(db_.mean()), brier_diff_lo=blo,
                                   brier_diff_hi=bhi, chosen_priced=(k == fr["chosen"][mk]["priced"]),
                                   chosen_noprice=(k == fr["chosen"][mk]["noprice"])))
            da, db = close_prices(gt, mk, mg)
            for k in sorted({"BLEND"} | ({fr["chosen"][mk]["priced"]} - {"MKT"})):
                for thr in RES_THR:
                    a, b = residual_rule_masks(preds[k], da, db, thr)
                    bt = bets_from(gt, mk, a, b, da, db, y)
                    lab = f"R {mk} {k} EV>={thr:.2f} at close"
                    rows_r.append(dict(period=f"test {src}", market=mk, kind="residual", model=k, thr=thr,
                                       frozen=(lab == fr["primary_rule"]), **summarise(bt, rng, lab)))
        for lab, (mk, fn) in bias_rules().items():
            gm = valid_rows(gt_all, mk)
            if len(gm) == 0:
                continue
            a, b = fn(gm)
            da, db = close_prices(gm, mk, mg)
            bt = bets_from(gm, mk, a.to_numpy(bool), b.to_numpy(bool), da, db, gm[market_cols(mk)[2]].to_numpy(float))
            rows_r.append(dict(period=f"test {src}", market=mk, kind="bias", model="-", thr=np.nan,
                               frozen=(lab == fr["primary_rule"]), **summarise(bt, rng, lab)))
        for mk in ("ML", "TOT"):
            go_d = open_valid(gd, mk)
            go = open_valid(gt_all, mk)
            if len(go) == 0:
                continue
            yc = "y_ml" if mk == "ML" else "y_tot_o"
            y = go[yc].to_numpy(float)
            pr = {}
            for k in ("OPENBL", "OPENBLX"):
                w = fit_logit(open_design(go_d, mk, k), go_d[yc].to_numpy(float))
                pr[k] = sig(np.column_stack([np.ones(len(go)), open_design(go, mk, k)]) @ w)
            if mk == "ML":
                w = fit_ols(omove_design(go_d), logit(go_d.q_ml_c) - logit(go_d.q_ml_o))
                pr["OMOVE"] = sig(logit(go.q_ml_o) + np.column_stack([np.ones(len(go)), omove_design(go)]) @ w)
            q0 = go.q_ml_o.to_numpy(float) if mk == "ML" else go.q_tot_o.fillna(0.5).to_numpy(float)
            base = ll(q0, y)
            for k, p in [("OPENMKT", q0)] + list(pr.items()):
                d = ll(p, y) - base
                lo, hi, _ = boot_ci(d, rng)
                rows_m.append(dict(market=mk + "_OPEN", model=k, period=f"test {src}", games=len(go),
                                   logloss=float(ll(p, y).mean()), brier=float(np.mean((p - y) ** 2)),
                                   ll_minus_market=float(d.mean()), ll_diff_lo=lo, ll_diff_hi=hi))
            da, db, _ = open_prices(go, mk, mg)
            clv_a, clv_b = open_clv(go, mk)
            for k in pr:
                for thr in RES_THR:
                    a, b = residual_rule_masks(pr[k], da, db, thr)
                    bt = bets_from(go, mk, a, b, da, db, y, clv=np.where(a, clv_a, clv_b))
                    lab = f"O {mk} {k} EV>={thr:.2f} at open"
                    rows_r.append(dict(period=f"test {src}", market=mk, kind="opening", model=k, thr=thr,
                                       frozen=(lab == fr["primary_rule"]), **summarise(bt, rng, lab)))
    rm, rr = pd.DataFrame(rows_m), pd.DataFrame(rows_r)
    rm.to_csv(os.path.join(RES, "market_models_test.csv"), index=False)
    rr.to_csv(os.path.join(RES, "market_rules_test.csv"), index=False)
    print(rm.to_string(), flush=True)
    print(rr[["rule", "period", "bets", "hit", "breakeven", "roi", "roi_lo", "roi_hi", "frozen"]].to_string(), flush=True)
    flb(test_rows(g, "HF"), rng, "test HF 2025-26/2026-27")
    open(flag, "w").write(time.strftime("%Y-%m-%d %H:%M:%S"))
    sim_note("test")


# ------------------------------------------------------------------ committed parameters for predict_market.py
def cmd_params():
    g = pd.read_pickle(os.path.join(MP, "games.pkl"))
    fr = json.load(open(os.path.join(MP, "frozen.json")))
    gd = dev_rows(g)
    out = dict(fit_window=[DEV_START, DEV_END], source="sportsbookreviewsonline NHL archive (development years only)",
               base_model="research/model_boost_2026_12_17/ice_hockey/predict.py (v4)", margins=fr["margins"],
               chosen={mk: {k: fr["chosen"][mk][k] for k in ("priced", "noprice")} for mk in fr["chosen"]},
               models={})
    for mk in ("ML", "PL", "TOT"):
        gm = valid_rows(gd, mk)
        out["models"][mk] = {}
        for k in ("CAL", "BLEND", "MODEL", "LINE"):
            out["models"][mk][k] = Fitted(k, mk).fit(gm).params()
        out["models"][mk]["games"] = int(len(gm))
    go = open_valid(gd, "ML")
    w = fit_logit(open_design(go, "ML", "OPENBL"), go.y_ml.to_numpy(float))
    out["models"]["ML_OPEN"] = dict(OPENBL=dict(intercept=float(w[0]), logit_p_mkt_open=float(w[1]),
                                                logit_p_model=float(w[2])), games=int(len(go)))
    go = open_valid(gd, "TOT")
    w = fit_logit(open_design(go, "TOT", "OPENBL"), go.y_tot_o.to_numpy(float))
    out["models"]["TOT_OPEN"] = dict(OPENBL=dict(intercept=float(w[0]), logit_p_mkt_open=float(w[1]),
                                                 logit_p_model=float(w[2])), games=int(len(go)))
    json.dump(out, open(os.path.join(HERE, "params_market.json"), "w"), indent=1)
    rows = []
    for mk, d in out["models"].items():
        for k, v in d.items():
            if isinstance(v, dict):
                for n, c in v.items():
                    rows.append(dict(market=mk, model=k, term=n, coef=c))
    pd.DataFrame(rows).to_csv(os.path.join(RES, "market_coefficients.csv"), index=False)
    print(json.dumps(out, indent=1))


# ------------------------------------------------------------------ descriptive season split of the single test run
def cmd_split():
    """Season split of the frozen rule's test result (same frozen model and rule; no new choice)."""
    g = pd.read_pickle(os.path.join(MP, "games.pkl"))
    fr = json.load(open(os.path.join(MP, "frozen.json")))
    assert fr["primary_rule"] == "O TOT OPENBL EV>=0.00 at open"
    mg = fr["margins"]
    rng = np.random.default_rng(SEED + 7)
    go_d = open_valid(dev_rows(g), "TOT")
    w = fit_logit(open_design(go_d, "TOT", "OPENBL"), go_d.y_tot_o.to_numpy(float))
    rows = []
    for src in ("HF", "PIN"):
        go = open_valid(test_rows(g, src), "TOT")
        p = sig(np.column_stack([np.ones(len(go)), open_design(go, "TOT", "OPENBL")]) @ w)
        da, db, _ = open_prices(go, "TOT", mg)
        ca, cb = open_clv(go, "TOT")
        a, b = residual_rule_masks(p, da, db, 0.0)
        bt = bets_from(go, "TOT", a, b, da, db, go.y_tot_o.to_numpy(float), clv=np.where(a, ca, cb))
        bt["over"] = np.where(a, 1, 0)[(a | b)]
        d = pd.to_datetime(bt.date)
        bt["season"] = np.where(d.dt.month >= 8, d.dt.year, d.dt.year - 1)
        for s_, x in bt.groupby("season"):
            rows.append(dict(set=f"test {src}", season=f"{s_}-{str(s_ + 1)[2:]}", share_over=float(x.over.mean()),
                             **summarise(x, rng, fr["primary_rule"])))
        rows.append(dict(set=f"test {src}", season="all", share_over=float(bt.over.mean()),
                         **summarise(bt, rng, fr["primary_rule"])))
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(RES, "market_frozen_rule_by_season_test.csv"), index=False)
    print(out.to_string())
    sim_note("test_split")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    {"build": cmd_build, "dev": cmd_dev, "test": cmd_test, "params": cmd_params, "split": cmd_split}[cmd]()
