"""Market-anchored MLB models (18 December 2026): start from the bookmaker's own probability and model only the
residual -- where, and by how much, the MLB market tends to be wrong.

Owner decisions (typed 18 Dec 2026): closing lines may be stored ("Sure") and bookmaker lines may be model INPUTS and
priors ("Sure"). Goal: "beat the sports books".

Usage (from this folder; OMP_NUM_THREADS=1, at most 2 processes):
    python3 market.py build    # one private table: open/close prices, model probabilities, pre-game features
    python3 market.py dev      # walk-forward inside development years (fit on seasons < Y, score Y, Y = 2014..2022)
    python3 market.py test     # frozen models + frozen rules, once, on 2023-01-01 .. 2026-12-15
    python3 market.py export   # committed parameters for predict_market.py (fitted on 2010-2022 and 2010-2026)

Protocol: development = games up to 31 Dec 2022 (2010-2022; scored walk-forward 2014-2022). Test = 2023-01-01 ..
2026-12-15, touched once with the frozen models (fitted on 2010-2022 only) and the frozen bet rules.
Every interval is a game-level bootstrap with 1,000,000 resamples (exact multinomial over the distinct per-game
values, see boot()).

Inputs (all private, reused from earlier rounds; nothing downloaded here):
  edge/lines_oc.parquet          opening + closing moneylines and totals (SBR 2010-21, mirror 2022-Aug 2025, ESPN after)
  edge/probs.parquet             walk-forward model score distributions (v1 17 Dec model; v2 = v1 x pre-game factor)
  edge/features.parquet          Retrosheet pre-game features (weather at first pitch, umpire, bullpen, lineups, park)
  edge/forecast_temp.parquet     day-before temperature forecast 2022-2026 (Open-Meteo previous runs)
  closing/joined.parquet + contracts_starters.parquet   closing run lines (+-1.5) with prices and the v1 P(cover)
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BB = HERE.parent
sys.path.insert(0, str(BB))
sys.path.insert(0, str(BB / "edge"))
PRIV0 = Path.home() / "sports_private_data/model_boost_2026_12_17/baseball"
PRIV = PRIV0 / "market"
RES = HERE / "results"
DEV_END = "2022-12-31"
TEST_START, TEST_END = "2023-01-01", "2026-12-15"
N_BOOT = 1_000_000
SEED = 20261218
MODELS = ["v1", "v1rot", "v2:glm:pregame_no_lineup", "v2:glm:pregame_all", "v2:glm:open_safe", "v2:glm:open_safe_fc"]
DRAWS = {"bootstrap_game_draws": 0, "bootstrap_resamples": 0}


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def american_to_dec(a):
    a = np.asarray(a, float)
    with np.errstate(all="ignore"):
        return np.where(a > 0, 1 + a / 100, np.where(a < 0, 1 + 100 / np.abs(a), np.nan))


def novig(a, b):
    ia, ib = 1 / american_to_dec(a), 1 / american_to_dec(b)
    return ia / (ia + ib)


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def sigmoid(z):
    return 1 / (1 + np.exp(-np.asarray(z, float)))


# ===================================================================================================== build
def build():
    import edge as E
    X = E.market_frame()  # lines (open/close, in-play and typo guards) + scores + walk-forward probs
    log("market_frame", X.shape)
    T = np.arange(81)
    out = X[["gid", "season", "date", "source", "stage", "hs", "as_", "ml_home_o", "ml_away_o", "ml_home", "ml_away",
             "total_o", "over_px_o", "under_px_o", "total", "over_px", "under_px"]].copy()
    for m in MODELS:
        pmf = X[[f"{m}|t{t}" for t in T]].to_numpy()
        out[f"{m}|p_home"] = X[f"{m}|p_home"].to_numpy()
        out[f"{m}|mean_tot"] = (pmf * T).sum(1)
        for sfx, ln in (("c", X.total.to_numpy(float)), ("o", X.total_o.to_numpy(float))):
            L = np.nan_to_num(ln, nan=-1)[:, None]
            po, pp = (pmf * (T > L)).sum(1), (pmf * (T == L)).sum(1)
            po = np.where(np.isfinite(ln), po, np.nan)
            out[f"{m}|p_over_{sfx}"] = po / np.clip(1 - pp, 1e-9, None)
            out[f"{m}|p_push_{sfx}"] = np.where(np.isfinite(ln), pp, np.nan)
        # model probability of over at the CLOSING line minus at the OPENING line (converts a moved close to the open line)
    v1 = X[[f"v1|t{t}" for t in T]].to_numpy()
    for sfx, ln in (("c", X.total.to_numpy(float)), ("o", X.total_o.to_numpy(float))):
        L = np.nan_to_num(ln, nan=-1)[:, None]
        out[f"v1|raw_over_{sfx}"] = np.where(np.isfinite(ln), (v1 * (T > L)).sum(1), np.nan)
        out[f"v1|raw_under_{sfx}"] = np.where(np.isfinite(ln), (v1 * (T < L)).sum(1), np.nan)
    del X
    g = E.base_table()
    F = g[["gid", "site", "umphome", "night", "dome", "temp_f", "temp_known", "wind_out", "wind_in", "ump_eff_k300",
           "h_pen_outs3", "a_pen_outs3", "h_pen_outs_d1", "a_pen_outs_d1", "h_pen_b2b", "a_pen_b2b",
           "h_lineup_dev", "a_lineup_dev", "lam_h", "lam_a", "exp_h", "exp_a", "home", "away"]].copy()
    out = out.merge(F, on="gid", how="left")
    fc = pd.read_parquet(PRIV0 / "edge/forecast_temp.parquet")
    out = out.merge(fc, on="gid", how="left")
    # closing run line (+-1.5) and the v1 model's P(home covers) from the closing-line round
    J = pd.read_parquet(PRIV0 / "closing/joined.parquet", columns=["gid", "rl_home", "rl_home_px", "rl_away_px",
                                                                     "suspected_live"])
    J = J.loc[~J.suspected_live].drop(columns="suspected_live").drop_duplicates("gid")
    C = pd.read_parquet(PRIV0 / "closing/contracts_starters.parquet", columns=["gid", "family", "p_a", "p_push"])
    C = C.loc[C.family.eq("HANDICAP")].drop_duplicates("gid")[["gid", "p_a", "p_push"]].rename(
        columns={"p_a": "v1|p_rl_home", "p_push": "v1|p_rl_push"})
    out = out.merge(J, on="gid", how="left").merge(C, on="gid", how="left")
    out.loc[~out.rl_home.abs().eq(1.5), ["rl_home", "rl_home_px", "rl_away_px"]] = np.nan
    PRIV.mkdir(parents=True, exist_ok=True)
    out.to_parquet(PRIV / "table.parquet", index=False)
    log("table", out.shape, out.groupby("source").size().to_dict())
    return out


def load():
    D = pd.read_parquet(PRIV / "table.parquet")
    D["month"] = pd.to_datetime(D.date).dt.month
    D["temp_open"] = np.where(D.temp_fc.notna(), D.temp_fc, D.temp_f)  # forecast where archived (2022+)
    return D


# ===================================================================================================== families
def family_frame(D, fam, when):
    """One row per game for a family at the opening ('o') or closing ('c') price.
    side A = home (WINNER, HANDICAP) or over (TOTAL). Returns market no-vig p_mkt, decimal prices, outcome y_a
    (NaN on push), model probabilities, and the residual-model feature matrix columns."""
    s = "_o" if when == "o" else ""
    hs, as_ = D.hs.to_numpy(float), D.as_.to_numpy(float)
    R = pd.DataFrame({"gid": D.gid, "season": D.season, "date": D.date, "source": D.source, "month": D.month,
                      "site": D.site.fillna("UNK")})
    if fam == "WINNER":
        a, b = D["ml_home" + s], D["ml_away" + s]
        R["line"] = 0.0
        R["y_a"] = np.where(hs > as_, 1.0, np.where(hs < as_, 0.0, np.nan))
        for m in MODELS:
            R[f"pm|{m}"] = D[f"{m}|p_home"].to_numpy()
        R["push_m"] = 0.0
        R["pm|v2open"] = np.where(np.isfinite(R["pm|v2:glm:open_safe_fc"]), R["pm|v2:glm:open_safe_fc"],
                                  R["pm|v2:glm:open_safe"])
    elif fam == "TOTAL":
        a, b = D["over_px" + s], D["under_px" + s]
        ln = D["total" + s].to_numpy(float)
        R["line"] = ln
        tot = hs + as_
        R["y_a"] = np.where(tot > ln, 1.0, np.where(tot < ln, 0.0, np.nan))
        for m in MODELS:
            R[f"pm|{m}"] = D[f"{m}|p_over_{when}"].to_numpy()
            R[f"mt|{m}"] = D[f"{m}|mean_tot"].to_numpy()
        R["push_m"] = D[f"v1|p_push_{when}"].to_numpy()
        fcok = np.isfinite(R["pm|v2:glm:open_safe_fc"])
        for c in ("pm", "mt"):
            R[f"{c}|v2open"] = np.where(fcok, R[f"{c}|v2:glm:open_safe_fc"], R[f"{c}|v2:glm:open_safe"])
    else:  # HANDICAP: closing run line only
        assert when == "c"
        a, b = D.rl_home_px, D.rl_away_px
        rl = D.rl_home.to_numpy(float)
        R["line"] = rl
        mg = hs - as_ + rl
        R["y_a"] = np.where(mg > 0, 1.0, np.where(mg < 0, 0.0, np.nan))
        pr, pp = D["v1|p_rl_home"].to_numpy(), D["v1|p_rl_push"].to_numpy()
        R["pm|v1"] = pr / np.clip(1 - pp, 1e-9, None)
        R["push_m"] = 0.0
    R["px_a"], R["px_b"] = a.to_numpy(float), b.to_numpy(float)
    R["dec_a"], R["dec_b"] = american_to_dec(R.px_a), american_to_dec(R.px_b)
    R["p_mkt"] = (1 / R.dec_a) / (1 / R.dec_a + 1 / R.dec_b)
    R["overround"] = 1 / R.dec_a + 1 / R.dec_b - 1
    # market at the other time (for movement features and CLV)
    if fam == "WINNER":
        R["p_mkt_o"] = novig(D.ml_home_o, D.ml_away_o)
        R["p_mkt_c"] = novig(D.ml_home, D.ml_away)
    elif fam == "TOTAL":
        R["p_mkt_o"] = novig(D.over_px_o, D.under_px_o)
        R["p_mkt_c"] = novig(D.over_px, D.under_px)
        R["line_o"], R["line_c"] = D.total_o.to_numpy(float), D.total.to_numpy(float)
        # closing market re-expressed at the OPENING line: shift the closing no-vig P(over) by the v1 model's
        # probability mass between the two lines (exact under the model's total distribution shape)
        dpo = (D["v1|raw_over_o"] - D["v1|raw_over_c"]).to_numpy()
        R["p_close_at_open_line"] = np.clip(R.p_mkt_c + dpo, 0.01, 0.99)
    else:
        R["p_mkt_o"] = np.nan
        R["p_mkt_c"] = R.p_mkt
    # pre-game features (side A perspective)
    R["temp"] = ((D.temp_open if when == "o" else D.temp_f).to_numpy() - 72) / 10
    R["wind_out"] = D.wind_out.to_numpy() / 10
    R["wind_in"] = D.wind_in.to_numpy() / 10
    R["dome"] = D.dome.to_numpy()
    R["night"] = D.night.to_numpy()
    R["ump"] = D.ump_eff_k300.to_numpy() / 8.8
    R["pen3"] = (D.h_pen_outs3 + D.a_pen_outs3).to_numpy() / 54
    R["pen_diff"] = (D.a_pen_outs3 - D.h_pen_outs3).to_numpy() / 27  # away pen more tired -> good for home
    R["lineup_sum"] = (D.h_lineup_dev + D.a_lineup_dev).to_numpy() * 10
    R["lineup_diff"] = (D.h_lineup_dev - D.a_lineup_dev).to_numpy() * 10
    R["april"] = (D.month <= 4).astype(float).to_numpy()
    R["sept"] = (D.month >= 9).astype(float).to_numpy()
    R["starter_info"] = logit(D["v1|p_home"]) - logit(D["v1rot|p_home"])  # starter vs rotation average
    R["hs"], R["as_"] = hs, as_
    R = R.loc[np.isfinite(R.p_mkt) & np.isfinite(R.dec_a) & np.isfinite(R.dec_b)].reset_index(drop=True)
    return R


# ===================================================================================================== logistic fit
def fit_logit(X, y, off=None, l2=None, iters=60, w=None):
    """L2-regularised logistic regression with optional offset (Newton). l2: per-column penalty array (0 = free)."""
    n, k = X.shape
    off = np.zeros(n) if off is None else off
    w = np.ones(n) if w is None else w
    pen = np.zeros(k) if l2 is None else np.asarray(l2, float)
    b = np.zeros(k)
    for _ in range(iters):
        z = X @ b + off
        p = sigmoid(z)
        g = X.T @ (w * (y - p)) - pen * b
        H = (X * (w * p * (1 - p))[:, None]).T @ X + np.diag(pen) + 1e-9 * np.eye(k)
        step = np.linalg.solve(H, g)
        b += step
        if np.max(np.abs(step)) < 1e-9:
            break
    cov = np.linalg.pinv(H)
    return b, np.sqrt(np.clip(np.diag(cov), 0, None))


# model specifications: name -> (family list, when list, feature builder)
def design(R, spec, fam, when, sites=None):
    """Feature matrix for a residual specification. Column 0 is always the intercept; the offset is logit(p_mkt)
    except in 'recal' specs, where logit(p_mkt) is a free column (slope != 1 = favourite-longshot / shading)."""
    lm = logit(R.p_mkt)
    cols, names, pen = [np.ones(len(R))], ["const"], [0.0]

    def add(x, nm, p=1.0):
        cols.append(np.nan_to_num(np.asarray(x, float))), names.append(nm), pen.append(p)

    if spec in ("recal", "blend", "blend_x", "blend_x_park"):
        add(lm, "logit_mkt", 0.0)
    mdl = {"o": "v2open", "c": "v2:glm:pregame_all"}[when] if fam != "HANDICAP" else "v1"
    if spec in ("blend", "blend_x", "blend_x_park", "resid_x"):
        add(logit(R[f"pm|{mdl}"]) - lm, "model_minus_mkt", 1.0)
    if spec in ("blend_x", "blend_x_park", "resid_x"):
        if fam == "TOTAL":
            add(R.line - 8.5, "line_minus_8.5", 10.0)
            add(R[f"mt|{mdl}"] - R.line, "model_mean_minus_line", 10.0)
            add(R.temp, "temp", 10.0)
            add(R.dome, "dome", 10.0)
            add(R.night, "night", 10.0)
            add(R.ump, "umpire", 10.0)
            add(R.pen3, "bullpen_fatigue", 10.0)
            add(R.april, "april", 10.0)
            if when == "c":
                add(R.wind_out, "wind_out", 10.0)
                add(R.wind_in, "wind_in", 10.0)
                add(R.lineup_sum, "lineups", 10.0)
                add(logit(R.p_close_at_open_line) - logit(R.p_mkt_o), "move_open_to_close", 10.0)
        else:
            add(lm * (lm > 0), "fav_extra_slope_home", 10.0)
            add(R.starter_info, "starter_info", 10.0)
            add(R.pen_diff, "bullpen_diff", 10.0)
            add(R.april * lm, "april_x_mkt", 10.0)
            if fam == "WINNER" and when == "c":
                add(R.lineup_diff, "lineup_diff", 10.0)
                add(logit(R.p_mkt_c) - logit(R.p_mkt_o), "move_open_to_close", 10.0)
    if spec == "blend_x_park" and fam == "TOTAL" and sites is not None:
        for s_ in sites:
            add((R.site == s_).astype(float), f"park:{s_}", 200.0)  # strongly shrunk park effects
    X = np.column_stack(cols)
    off = np.zeros(len(R)) if spec in ("recal", "blend", "blend_x", "blend_x_park") else lm
    if spec == "market":
        off = lm
    return X, off, names, np.array(pen)


SPECS = ["market", "recal", "blend", "blend_x", "blend_x_park", "resid_x"]


def predict_spec(Rtr, Rte, spec, fam, when):
    sites = sorted(Rtr.site.value_counts().loc[lambda s: s >= 150].index) if spec == "blend_x_park" else None
    if spec == "market":
        return Rte.p_mkt.to_numpy(), None
    Xtr, otr, names, pen = design(Rtr, spec, fam, when, sites)
    m = Rtr.y_a.notna().to_numpy() & np.isfinite(otr)
    b, se = fit_logit(Xtr[m], Rtr.y_a.to_numpy()[m], otr[m], pen)
    Xte, ote, _, _ = design(Rte, spec, fam, when, sites)
    return sigmoid(Xte @ b + ote), {"names": names, "coef": b.tolist(), "se": se.tolist(), "sites": sites}


# ===================================================================================================== bootstrap
def boot(values, n_boot=N_BOOT, seed=SEED, q=(2.5, 97.5), max_bins=64):
    """Game-level bootstrap of a per-game mean with n_boot (default 1,000,000) resamples. One value per game. Poisson
    bootstrap (each game drawn Poisson(1) times; Hanley & MacGibbon 2006, Chamandy et al. 2012) evaluated over the
    distinct values: counts_k ~ Poisson(G * share_k), resample mean = sum(c_k u_k) / sum(c_k). Values with more than
    `max_bins` distinct levels are grouped into quantile bins and the lost within-bin variance is added back as a
    normal term, so the bootstrap variance is moment-exact."""
    x = np.asarray(values, float)
    x = x[np.isfinite(x)]
    G = len(x)
    if G == 0:
        return np.nan, np.nan
    u, inv = np.unique(np.round(x, 6), return_inverse=True)
    extra_var = 0.0
    if len(u) > max_bins:
        qs = np.unique(np.quantile(x, np.linspace(0, 1, max_bins + 1)))
        bins = np.clip(np.searchsorted(qs, x, side="right") - 1, 0, len(qs) - 2)
        nb = len(qs) - 1
        cnt = np.bincount(bins, minlength=nb).astype(float)
        sm = np.bincount(bins, weights=x, minlength=nb)
        keep = cnt > 0
        mu = sm[keep] / cnt[keep]
        within = (np.bincount(bins, weights=x * x, minlength=nb)[keep] - cnt[keep] * mu ** 2).sum() / G
        extra_var = max(within, 0.0) / G
        u, lam = mu, cnt[keep]
    else:
        lam = np.bincount(inv).astype(float)
    rng = np.random.default_rng(seed)
    means = np.empty(n_boot)
    step = max(1, int(1.6e7 // len(u)))
    for a in range(0, n_boot, step):
        k = min(step, n_boot - a)
        c = rng.poisson(lam, size=(k, len(u))).astype(float)
        means[a:a + k] = (c @ u) / np.maximum(c.sum(1), 1.0)
    if extra_var > 0:
        means += rng.normal(0, np.sqrt(extra_var), n_boot)
    DRAWS["bootstrap_game_draws"] += int(n_boot) * G
    DRAWS["bootstrap_resamples"] += int(n_boot)
    lo, hi = np.percentile(means, q)
    return float(lo), float(hi)


def wilson(k, n, z=1.96):
    if n == 0:
        return np.nan, np.nan
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return c - h, c + h


# ===================================================================================================== bets
def bet_rows(R, p, min_ev, push=None, side_filter=None):
    """Bet the side with the higher expected return at the offered price when that EV >= min_ev.
    p = P(side A wins | decided). Returns per-game return (push refunds) and side."""
    pu = np.zeros(len(R)) if push is None else np.nan_to_num(push)
    pa = p * (1 - pu)
    ev_a = pa * R.dec_a.to_numpy() + pu - 1
    ev_b = (1 - pa - pu) * R.dec_b.to_numpy() + pu - 1
    side_a = ev_a >= ev_b
    ev = np.where(side_a, ev_a, ev_b)
    sel = ev >= min_ev
    if side_filter is not None:
        sel &= side_filter(R, side_a)
    y = R.y_a.to_numpy()
    dec = np.where(side_a, R.dec_a, R.dec_b)
    win = np.where(np.isnan(y), np.nan, np.where(side_a, y, 1 - y))
    ret = np.where(np.isnan(win), 0.0, np.where(win == 1, dec - 1, -1.0))
    return pd.DataFrame({"gid": R.gid.to_numpy(), "season": R.season.to_numpy(), "source": R.source.to_numpy(),
                         "side_a": side_a, "ev": ev, "dec": dec, "win": win, "ret": ret,
                         "p_side": np.where(side_a, p, 1 - p),
                         "mkt_side": np.where(side_a, R.p_mkt, 1 - R.p_mkt)})[sel].reset_index(drop=True)


def summarize(B, with_boot=True):
    if len(B) == 0:
        return {"bets": 0}
    d = B.loc[B.win.notna()]
    k, n = int(d.win.sum()), len(d)
    wl, wh = wilson(k, n)
    out = {"bets": len(B), "decided": n, "wins": k, "hit_rate": k / n if n else np.nan, "wilson_lo": wl,
           "wilson_hi": wh, "breakeven_hit": float((1 / B.dec).mean()), "mean_dec": float(B.dec.mean()),
           "roi": float(B.ret.mean())}
    if with_boot:
        out["roi_lo"], out["roi_hi"] = boot(B.ret.to_numpy())
        out["boot_resamples"] = N_BOOT
    return out


def scores(R, p):
    m = R.y_a.notna().to_numpy() & np.isfinite(p)
    y = R.y_a.to_numpy()[m]
    pm, pk = np.clip(p[m], 1e-6, 1 - 1e-6), np.clip(R.p_mkt.to_numpy()[m], 1e-6, 1 - 1e-6)
    ll_m = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    ll_k = -(y * np.log(pk) + (1 - y) * np.log(1 - pk))
    return {"n": int(m.sum()), "brier_model": float(((pm - y) ** 2).mean()), "brier_market": float(((pk - y) ** 2).mean()),
            "logloss_model": float(ll_m.mean()), "logloss_market": float(ll_k.mean()),
            "_ll_diff": ll_m - ll_k}


# ===================================================================================================== CLV / opener model
def opener_move_fit(Rtr, Rte, fam):
    """Opening-line model: predict the closing no-vig probability (re-expressed at the opening line) from the opener
    plus the model's opening-time view and pre-game information (ridge on the logit move). Returns predicted close p."""
    def X_of(R):
        lm = logit(R.p_mkt_o)
        mdl = "v2open"
        cols = [np.ones(len(R)), logit(R[f"pm|{mdl}"]) - lm, lm]
        if fam == "TOTAL":
            cols += [R.temp, R.dome, R.night, R.ump, R.pen3, R.line - 8.5, R.april]
        else:
            cols += [R.starter_info, R.pen_diff, R.april * lm]
        return np.column_stack([np.nan_to_num(np.asarray(c, float)) for c in cols])
    tgt = "p_close_at_open_line" if fam == "TOTAL" else "p_mkt_c"
    ytr = logit(Rtr[tgt]) - logit(Rtr.p_mkt_o)
    Xtr = X_of(Rtr)
    m = np.isfinite(ytr) & np.isfinite(Rtr.p_mkt_o.to_numpy())
    lam = np.r_[0.0, np.full(Xtr.shape[1] - 1, 5.0)]
    A = Xtr[m].T @ Xtr[m] + np.diag(lam)
    b = np.linalg.solve(A, Xtr[m].T @ ytr[m])
    pred = sigmoid(logit(Rte.p_mkt_o) + X_of(Rte) @ b)
    r2 = 1 - np.nanvar(ytr[m] - Xtr[m] @ b) / np.nanvar(ytr[m])
    return pred, b, float(r2)


def clv_share(B, R):
    """Share of bets where the market moved toward the bet side between open and close (games that moved)."""
    Z = R.set_index("gid").loc[B.gid]
    if "p_close_at_open_line" in Z:
        mv = Z.p_close_at_open_line.to_numpy() - Z.p_mkt_o.to_numpy()
    else:
        mv = Z.p_mkt_c.to_numpy() - Z.p_mkt_o.to_numpy()
    mv = np.where(np.abs(mv) < 0.002, 0.0, mv)
    ok = np.isfinite(mv) & (mv != 0)
    tow = np.where(B.side_a.to_numpy(), mv > 0, mv < 0)
    return float(tow[ok].mean()) if ok.any() else np.nan, int(ok.sum())


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "build"
    if cmd == "build":
        build()
    else:
        import market_run as MR  # dev / test / export live in market_run.py
        getattr(MR, cmd)()
