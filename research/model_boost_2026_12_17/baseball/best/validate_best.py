"""Out-of-time validation of the best baseball model (predict_best.py) and of every information key it reads.

Usage (from this folder; OMP_NUM_THREADS=1, one process):
    python3 validate_best.py build    # private: walk-forward score distributions for every ablation variant
    python3 validate_best.py score    # results/best_*.csv (aggregates only)
    python3 validate_best.py export   # params/umpires.json (umpire names + shrunk effects per state snapshot)

What is checked (MLB, the only competition with weather, umpires and price archives):
  * Score-model layer (what predict_best does with no price): the 17 Dec ratings model (v1, walk-forward means) times
    the edge round's pre-game factor, refitted every 1 January on 2011..Y-1 (no 2020) exactly as edge.py does, then
    each information key REMOVED the way predict_best removes it: the factor input takes its training mean
    (starters: rotation average). Scored on development seasons 2016-2022 and test seasons 2023-2026 (to 15 Dec 2026).
    Temperature is the day-before forecast where archived (2022+), else the first-pitch reading (an upper bound).
    Wind is the first-pitch reading (no wind-forecast archive; upper bound). Bullpen inputs always take the mean
    (no request key carries them).
  * Market layer (what predict_best does with a price): the market round's frozen specifications with their
    DEVELOPMENT fits (2014-2022, params_market.json "dev_2014_2022"), applied to the test years only, on top of the
    score-model variants above. A missing price is replaced by 0.5 at the request's line (market_p_assumed).
  * No-price precision step: a recalibration logit p = a + b*logit(p_model) (moneyline; totals at the request's line)
    chosen on development years walk-forward, then scored once on the test years.
  * Bet rules: F3 (market round) re-run with predict_best's own opening-time probabilities, test years.

Decision rule declared before scoring: an input may change p only if removing it makes the out-of-time score worse
on BOTH the development and the test years (point estimate) for the metric it acts on (runs deviance for the score
layer; log loss at the price for the market layer).

Private outputs: ~/sports_private_data/model_boost_2026_12_17/baseball/best/. Bookmaker prices never leave it.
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
for p in (BB, BB / "edge", BB / "market"):
    sys.path.insert(0, str(p))
PRIV0 = Path.home() / "sports_private_data/model_boost_2026_12_17/baseball"
PRIV = PRIV0 / "best"
RES = HERE / "results"
DEV = (2016, 2022)
TEST = (2023, 2026)
TEST_END = "2026-12-15"
N_BOOT = 20_000
FEATS = ["temp", "wind_out", "wind_in", "dome", "night", "ump", "opp_pen3", "opp_pen1", "opp_b2b"]
# variant -> (base means, factor inputs that take their training mean, factor on?)
VARIANTS = {
    "full": ("v1", ()),
    "no_starters": ("v1rot", ()),
    "no_weather": ("v1", ("temp", "wind_out", "wind_in", "dome")),
    "no_temp": ("v1", ("temp",)),
    "no_wind": ("v1", ("wind_out", "wind_in")),
    "no_roof": ("v1", ("dome",)),
    "no_umpire": ("v1", ("ump",)),
    "no_night": ("v1", ("night",)),
    "open_time": ("v1", ("wind_out", "wind_in")),  # what is known at the opener (predict_market drops wind there)
    "v1_base": ("v1", "ALL"),  # predict.py with the starters: no factor
    "nothing": ("v1rot", "ALL"),  # predict.py with no information at all
    "edge_v2_fp": ("v1", ()),  # the edge round's v2 as tested: first-pitch temperature and actual bullpen
    # opening-time ablations (wind is never used at the opener)
    "o_no_starters": ("v1rot", ("wind_out", "wind_in")),
    "o_no_temp": ("v1", ("temp", "wind_out", "wind_in")),
    "o_no_roof": ("v1", ("dome", "wind_out", "wind_in")),
    "o_no_umpire": ("v1", ("ump", "wind_out", "wind_in")),
    "o_no_night": ("v1", ("night", "wind_out", "wind_in")),
    # ---- the DEPLOYED configuration (chosen from the ablations above with the declared rule): starters,
    # temperature and wind; the roof flag, umpire and night take their means (a closed roof still means the indoor
    # reading: 72F and no wind, as Retrosheet records dome games). final_open = what is known at the opener (no wind).
    "final": ("v1", ("dome", "ump", "night")),
    "final_no_starters": ("v1rot", ("dome", "ump", "night")),
    "final_no_weather": ("v1", ("temp", "wind_out", "wind_in", "dome", "ump", "night")),
    "final_no_temp": ("v1", ("temp", "dome", "ump", "night")),
    "final_no_wind": ("v1", ("wind_out", "wind_in", "dome", "ump", "night")),
    "final_plus_umpire": ("v1", ("dome", "night")),
    "final_plus_roof": ("v1", ("ump", "night")),
    "final_plus_night": ("v1", ("dome", "ump")),
    "final_open": ("v1", ("wind_out", "wind_in", "dome", "ump", "night")),
    "final_open_no_starters": ("v1rot", ("wind_out", "wind_in", "dome", "ump", "night")),
    "final_open_no_temp": ("v1", ("temp", "wind_out", "wind_in", "dome", "ump", "night")),
    "final_open_plus_umpire": ("v1", ("wind_out", "wind_in", "dome", "night")),
}
DRAWS = {"bootstrap_resamples": 0, "bootstrap_game_draws": 0}


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def sig(z):
    return 1 / (1 + np.exp(-np.asarray(z, float)))


def pdev(y, m):
    with np.errstate(all="ignore"):
        t = np.where(y > 0, y * np.log(y / m), 0.0)
    return 2 * (t - (y - m))


# ===================================================================================================== build
def _feature_matrix(g, side, temp_col, mean_cols, means, use_actual_pen=False):
    opp = "a" if side == "h" else "h"
    dome = g.dome.to_numpy(float)
    X = {"temp": (g[temp_col].to_numpy(float) - 72) / 10, "wind_out": g.wind_out.to_numpy(float) / 10,
         "wind_in": g.wind_in.to_numpy(float) / 10, "dome": dome, "night": g.night.to_numpy(float),
         "ump": g.ump_eff_k300.to_numpy(float) / 8.8,
         "opp_pen3": g[opp + "_pen_outs3"].to_numpy(float) / 27, "opp_pen1": g[opp + "_pen_outs_d1"].to_numpy(float) / 27,
         "opp_b2b": g[opp + "_pen_b2b"].to_numpy(float) / 3}
    for k in FEATS:
        X[k] = np.where(np.isfinite(X[k]), X[k], means[k])
    for k in mean_cols:
        X[k] = np.full(len(g), means[k])
    if not use_actual_pen:
        for k in ("opp_pen3", "opp_pen1", "opp_b2b"):
            X[k] = np.full(len(g), means[k])
    # a closed roof means the indoor reading (Retrosheet records dome games at 72F, no wind): predict_v2 zeroes
    # temperature and wind when the roof is closed, predict_best maps "roof closed" to 72F / no wind. The roof FLAG
    # (dome) itself can still take its mean.
    for k in ("temp", "wind_out", "wind_in"):
        if k not in mean_cols:
            X[k] = np.where(dome == 1.0, 0.0, X[k])
    return np.column_stack([X[k] for k in FEATS])


def build(only=None):
    """only: comma-separated variant names to (re)compute and merge into an existing variants.parquet."""
    only = [v for v in only.split(",")] if only else list(VARIANTS)
    import edge as E
    import model
    import validate as V
    d, st = V.load()
    prm = V.params()
    F, _ = model.run_ratings(d, st, prm)
    log("ratings")
    g = E.base_table()
    fc = pd.read_parquet(PRIV0 / "edge/forecast_temp.parquet")
    g = g.merge(fc, on="gid", how="left")
    g["temp_used"] = np.where(g.temp_fc.notna(), g.temp_fc, g.temp_f)
    ix = pd.Series(d.index, index=d.gid).loc[g.gid].to_numpy()
    w = prm["w_sp"]
    g["rot_h"] = np.exp(F.eta_h.to_numpy()[ix] - w * (F.sp_a.to_numpy()[ix] - F.esp_a.to_numpy()[ix])) / g.lam_h
    g["rot_a"] = np.exp(F.eta_a.to_numpy()[ix] - w * (F.sp_h.to_numpy()[ix] - F.esp_h.to_numpy()[ix])) / g.lam_a
    # walk-forward GLM (edge.py fit, spec glm:pregame_no_lineup), first-pitch temperature in the fit
    X, y, mu, gi, side = E.long_rows(g, E.SETS["pregame_no_lineup"])
    seas2 = np.concatenate([g.season.to_numpy()] * 2)
    n = len(g)
    mult = {v: (np.full(n, np.nan), np.full(n, np.nan)) for v in only}
    coefs = []
    for Y in range(2014, 2027):
        tr = (seas2 >= 2011) & (seas2 < Y) & (seas2 != 2020)
        b, se = E.poisson_offset_fit(X[tr], y[tr], mu[tr])
        means = dict(zip(FEATS, np.nanmean(X[tr], 0)))
        means["temp"] = means["temp"]  # mean of first-pitch temperature rows (as params_v2 means)
        coefs.append({"fit_through": Y - 1, **dict(zip(["intercept"] + FEATS, b))})
        te = (g.season.to_numpy() == Y)
        gy = g.loc[te]
        for v, (base, miss) in ((v, VARIANTS[v]) for v in only):
            for si, s in enumerate(("h", "a")):
                if miss == "ALL":
                    m = np.ones(int(te.sum()))
                else:
                    tcol = "temp_f" if v == "edge_v2_fp" else "temp_used"
                    Xv = _feature_matrix(gy, s, tcol, miss, means, use_actual_pen=(v == "edge_v2_fp"))
                    m = np.exp(b[0] + Xv @ b[1:])
                rot = gy["rot_" + s].to_numpy() if base == "v1rot" else 1.0
                mult[v][si][te] = m * rot
    pd.DataFrame(coefs).to_csv(PRIV / "glm_walkforward_coefs.csv", index=False)
    log("multipliers")
    # deviance rows (all MLB games), per variant
    keep = g.season.between(DEV[0], TEST[1]) & g.date.le(TEST_END)
    out = g.loc[keep, ["gid", "season", "date", "yh", "ya", "hs", "as_", "lam_h", "lam_a", "exp_h", "exp_a",
                       "sched_inn", "temp_used", "temp_f", "dome", "night", "ump_eff_k300", "h_pen_outs3",
                       "a_pen_outs3", "umphome"]].copy()
    for v in only:
        out[f"{v}|mh"] = mult[v][0][keep.to_numpy()]
        out[f"{v}|ma"] = mult[v][1][keep.to_numpy()]
    # score distributions on priced games
    T = pd.read_parquet(PRIV0 / "market/table.parquet", columns=["gid", "total", "total_o", "rl_home"])
    out = out.merge(T, on="gid", how="left")
    priced = out.total.notna() | out.total_o.notna()
    k = np.arange(model.GRID)
    marg = k[:, None] - k[None, :]
    tot = (k[:, None] + k[None, :])
    for v in only:
        ph = np.full(len(out), np.nan)
        res = {c: np.full(len(out), np.nan) for c in ("po_c", "pp_c", "po_o", "pp_o", "mt", "prl", "pprl")}
        lh = (out.lam_h * out[f"{v}|mh"]).to_numpy()
        la = (out.lam_a * out[f"{v}|ma"]).to_numpy()
        for Y in sorted(out.season.unique()):
            sel = np.flatnonzero((out.season.to_numpy() == Y) & priced.to_numpy())
            dp = V.dist_params(d, F, int(Y), ["MLB"])["MLB"]
            for a in range(0, len(sel), 1500):
                s = sel[a:a + 1500]
                P = model.joint_final(lh[s], la[s], dp, out.sched_inn.to_numpy()[s])
                pt = (P * (marg == 0)).sum((1, 2))
                ph[s] = (P * (marg > 0)).sum((1, 2)) / np.clip(1 - pt, 1e-9, None)
                res["mt"][s] = (P * tot).sum((1, 2))
                for sfx, col in (("c", "total"), ("o", "total_o")):
                    L = out[col].to_numpy()[s]
                    Lz = np.nan_to_num(L, nan=-1)[:, None, None]
                    po = (P * (tot[None] > Lz)).sum((1, 2))
                    pp = (P * (tot[None] == Lz)).sum((1, 2))
                    res["po_" + sfx][s] = np.where(np.isfinite(L), po / np.clip(1 - pp, 1e-9, None), np.nan)
                    res["pp_" + sfx][s] = np.where(np.isfinite(L), pp, np.nan)
                rl = np.nan_to_num(out.rl_home.to_numpy()[s], nan=0.0)[:, None, None]
                cov = (P * ((marg[None] + rl) > 0)).sum((1, 2))
                pu = (P * ((marg[None] + rl) == 0)).sum((1, 2))
                res["prl"][s] = cov / np.clip(1 - pu, 1e-9, None)
                res["pprl"][s] = pu
        out[f"{v}|p_home"] = ph
        for c, arr in res.items():
            out[f"{v}|{c}"] = arr
        log("dist", v)
    PRIV.mkdir(parents=True, exist_ok=True)
    if len(only) < len(VARIANTS) and (PRIV / "variants.parquet").exists():
        old = pd.read_parquet(PRIV / "variants.parquet")
        new = out[["gid"] + [c for c in out.columns if "|" in c and c.split("|")[0] in only]]
        old = old.drop(columns=[c for c in new.columns if c != "gid" and c in old.columns])
        out = old.merge(new, on="gid", how="left")
    out = out.copy()
    out.to_parquet(PRIV / "variants.parquet", index=False)
    log("saved", out.shape)


# ===================================================================================================== scoring helpers
def boot_ci(x, seed=20261218):
    """Game-level bootstrap 95% interval of a per-game mean (N_BOOT resamples)."""
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return np.nan, np.nan
    rng = np.random.default_rng(seed)
    means = np.empty(N_BOOT)
    step = max(1, int(2e7 // len(x)))
    for a in range(0, N_BOOT, step):
        kk = min(step, N_BOOT - a)
        idx = rng.integers(0, len(x), size=(kk, len(x)))
        means[a:a + kk] = x[idx].mean(1)
    DRAWS["bootstrap_resamples"] += N_BOOT
    DRAWS["bootstrap_game_draws"] += N_BOOT * len(x)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def ll(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def frames():
    import market as M
    D = M.load()
    D = D.loc[D.season.ge(2014) & D.date.le(TEST_END)].reset_index(drop=True)
    Vt = pd.read_parquet(PRIV / "variants.parquet")
    out = {}
    for fam, when in (("TOTAL", "c"), ("TOTAL", "o"), ("WINNER", "c"), ("WINNER", "o"), ("HANDICAP", "c")):
        R = M.family_frame(D, fam, when)
        R = R.merge(Vt[["gid"] + [c for c in Vt.columns if "|" in c]], on="gid", how="inner")
        R = R.loc[R.y_a.notna()].reset_index(drop=True)
        for v in VARIANTS:
            if fam == "TOTAL":
                R[f"pm|{v}"] = R[f"{v}|po_{when}"]
                R[f"mt|{v}"] = R[f"{v}|mt"]
            elif fam == "WINNER":
                R[f"pm|{v}"] = R[f"{v}|p_home"]
            else:
                R[f"pm|{v}"] = R[f"{v}|prl"]
        out[(fam, when)] = R
    return out


def period_mask(R, per):
    lo, hi = per
    return R.season.between(lo, hi).to_numpy() & R.date.le(TEST_END).to_numpy()


PM_PARAMS = json.loads((BB / "market/params_market.json").read_text())


def market_layer(R, fam, when, v, feat_missing=(), p_mkt=None, fit="dev_2014_2022", fmeans=None):
    """predict_best's market step (same formulas as predict_market/predict_best) on top of score variant v."""
    spec = PM_PARAMS["frozen_model"].get(f"{fam}|{when}")
    pm = R[f"pm|{v}"].to_numpy()
    mk = R.p_mkt.to_numpy() if p_mkt is None else p_mkt
    if spec == "market":
        return mk.copy()
    f = PM_PARAMS["fits"][f"{fam}|{when}|{fit}"]
    lm = logit(mk)
    gap = logit(pm) - lm
    x = {"const": np.ones(len(R)), "logit_mkt": lm, "model_minus_mkt": gap}
    if fam == "TOTAL":
        x.update(market_features(R, v, when, feat_missing, fmeans))
    z = np.zeros(len(R)) if spec in ("blend", "recal") else lm.copy()
    for nm, b in zip(f["names"], f["coef"]):
        z = z + b * x[nm]
    return sig(z)


def market_features(R, v, when, feat_missing, fmeans):
    m = fmeans
    temp = np.where(np.isfinite(R.temp), R.temp, m["temp"])
    dome = R.dome.to_numpy(float)
    if "dome" in feat_missing:
        dome = np.full(len(R), m["dome"])
    if "temp" in feat_missing:
        temp = np.full(len(R), m["temp"])
    temp = np.where(dome == 1.0, 0.0, temp)
    night = np.full(len(R), m["night"]) if "night" in feat_missing else R.night.to_numpy(float)
    ump = np.full(len(R), m["ump"]) if "ump" in feat_missing else R.ump.to_numpy(float)
    return {"line_minus_8.5": R.line.to_numpy() - 8.5, "model_mean_minus_line": R[f"mt|{v}"].to_numpy() - R.line.to_numpy(),
            "temp": temp, "dome": dome, "night": night, "umpire": ump,
            "bullpen_fatigue": np.full(len(R), m["pen3"]),  # no request key carries bullpen use: always the mean
            "april": R.april.to_numpy(float)}


def dev_feature_means(R):
    d = R.loc[R.season.le(2022)]
    return {"temp": float(np.nanmean(d.temp)), "dome": float(np.nanmean(d.dome)), "night": float(np.nanmean(d.night)),
            "ump": float(np.nanmean(d.ump)), "pen3": float(np.nanmean(d.pen3))}


MISSING_OF = {"no_temp": ("temp",), "no_roof": ("dome",), "no_umpire": ("ump",), "no_night": ("night",),
              "no_weather": ("temp", "dome")}


# ===================================================================================================== score
def score(parts="all"):
    """parts: "all" or "market" (sections 3, 2 and 4 only; section 1 is kept from the last full run)."""
    import market as M
    RES.mkdir(exist_ok=True)
    Vt = pd.read_parquet(PRIV / "variants.parquet")
    if parts == "market":
        FR = frames()
        return _score_market(M, FR)
    # ---- 1. score-model layer: runs deviance (all MLB games) and probability scores at the market lines.
    # Each variant is compared with its reference: final_open* -> final_open, final* -> final (DEPLOYED),
    # o_* -> open_time, everything else -> full (all predict_v2 inputs).
    def ref_of(v):
        if v.startswith("final_open"):
            return "final_open"
        if v.startswith("final"):
            return "final"
        return "open_time" if v.startswith("o_") else "full"

    rows = []
    for per_name, per in (("dev 2016-2022", DEV), ("test 2023-2026", TEST)):
        s = Vt.season.between(*per).to_numpy() & Vt.date.le(TEST_END).to_numpy() & np.isfinite(Vt["full|mh"]).to_numpy()
        Z = Vt.loc[s]
        yh, ya = Z.yh.to_numpy(float), Z.ya.to_numpy(float)
        base = {}
        for v in VARIANTS:
            mh = (Z.lam_h * Z.exp_h * Z[f"{v}|mh"]).to_numpy()
            ma = (Z.lam_a * Z.exp_a * Z[f"{v}|ma"]).to_numpy()
            base[v] = (pdev(yh, mh) + pdev(ya, ma)) / 2  # per team-game, one value per game
        for v in VARIANTS:
            r_ = ref_of(v)
            diff = base[v] - base[r_]
            lo, hi = boot_ci(diff) if v != r_ else (np.nan, np.nan)
            rows.append({"layer": "score", "metric": "runs_poisson_deviance_per_team_game", "period": per_name,
                         "variant": v, "reference": r_, "n_games": int(s.sum()), "value": float(base[v].mean()),
                         "minus_reference": float(diff.mean()), "diff_lo": lo, "diff_hi": hi})
    FR = frames()
    for (fam, when), R in FR.items():
        if fam == "HANDICAP":
            continue
        for per_name, per in (("dev 2016-2022", DEV), ("test 2023-2026", TEST)):
            s = period_mask(R, per) & np.isfinite(R["pm|full"].to_numpy())
            Z = R.loc[s]
            y = Z.y_a.to_numpy()
            for v in list(VARIANTS) + ["MARKET"]:
                r_ = ref_of(v) if v != "MARKET" else "final"
                ref = ll(y, Z[f"pm|{r_}"].to_numpy())
                p = Z.p_mkt.to_numpy() if v == "MARKET" else Z[f"pm|{v}"].to_numpy()
                l_ = ll(y, p)
                lo, hi = boot_ci(l_ - ref) if v != r_ else (np.nan, np.nan)
                rows.append({"layer": "score", "metric": f"logloss_{fam}_{'open' if when == 'o' else 'close'}_line",
                             "period": per_name, "variant": v, "reference": r_, "n_games": int(s.sum()),
                             "value": float(l_.mean()), "brier": float(((p - y) ** 2).mean()),
                             "minus_reference": float((l_ - ref).mean()), "diff_lo": lo, "diff_hi": hi})
        log("score layer", fam, when)
    S1 = pd.DataFrame(rows)
    S1.to_csv(RES / "best_ablation_score_layer.csv", index=False)
    return _score_market(M, FR)


def _score_market(M, FR):

    # ---- 3 (run first: the market-layer table uses it). No-price precision step: recalibration
    # logit p = a + b*logit(p_model) chosen on development years walk-forward, then scored once on the test years.
    rows, recal = [], {}
    for (fam, when) in (("WINNER", "c"), ("TOTAL", "c")):
        R = FR[(fam, when)]
        pm = R["pm|final"].to_numpy()
        ok = np.isfinite(pm)
        y = R.y_a.to_numpy()
        lp = logit(pm)
        p_wf = np.full(len(R), np.nan)
        for Y in range(DEV[0], DEV[1] + 1):
            tr = ok & R.season.between(2014, Y - 1).to_numpy()
            te = ok & (R.season.to_numpy() == Y)
            b, _ = M.fit_logit(np.column_stack([np.ones(tr.sum()), lp[tr]]), y[tr])
            p_wf[te] = sig(b[0] + b[1] * lp[te])
        dv = ok & R.season.between(*DEV).to_numpy()
        d_model, d_recal = ll(y[dv], pm[dv]), ll(y[dv], p_wf[dv])
        lo, hi = boot_ci(d_recal - d_model)
        trd = ok & R.season.between(2014, 2022).to_numpy()
        b, se = M.fit_logit(np.column_stack([np.ones(trd.sum()), lp[trd]]), y[trd])
        adopt = bool(np.mean(d_recal - d_model) < 0 and hi < 0)
        tt = ok & period_mask(R, TEST)
        t_model, t_recal = ll(y[tt], pm[tt]), ll(y[tt], sig(b[0] + b[1] * lp[tt]))
        tlo, thi = boot_ci(t_recal - t_model)
        rows.append({"family": fam, "line": "request line (closing line in the archive)" if fam == "TOTAL" else "",
                     "dev_games": int(dv.sum()), "dev_ll_model": float(d_model.mean()), "dev_ll_recal": float(d_recal.mean()),
                     "dev_diff_lo": lo, "dev_diff_hi": hi, "adopted_on_dev": adopt, "a": float(b[0]), "b": float(b[1]),
                     "b_se": float(se[1]), "test_games": int(tt.sum()), "test_ll_model": float(t_model.mean()),
                     "test_ll_recal": float(t_recal.mean()), "test_diff_lo": tlo, "test_diff_hi": thi})
        recal[fam] = {"a": float(b[0]), "b": float(b[1]), "adopted": adopt, "fit": "dev 2014-2022, model = final",
                      "confirmed_on_test": bool(adopt and float(np.mean(t_recal - t_model)) < 0)}
    S3 = pd.DataFrame(rows)
    S3.to_csv(RES / "best_noprice_recalibration.csv", index=False)
    (PRIV / "recal.json").write_text(json.dumps(recal, indent=1))

    # ---- 2. market layer on the test years (development fits only): the DEPLOYED best vs each component it uses,
    # and with each information key removed (or added back)
    rows = []
    for (fam, when), R in FR.items():
        fm = dev_feature_means(R)
        te = period_mask(R, TEST) & np.isfinite(R["pm|full"].to_numpy())
        Z = R.loc[te].reset_index(drop=True)
        y = Z.y_a.to_numpy()
        if fam == "HANDICAP":
            cands = {"BEST with price (market itself)": Z.p_mkt.to_numpy(),
                     "BEST without price (score model, final)": Z["pm|final"].to_numpy(),
                     "component: base predict.py, starters": Z["pm|v1_base"].to_numpy(),
                     "without Starting pitchers (no price)": Z["pm|final_no_starters"].to_numpy()}
        elif when == "c":
            ml = lambda v, **kw: market_layer(Z, fam, when, v, fmeans=fm, **kw)
            rc = recal.get(fam, {})
            noprice = (sig(rc["a"] + rc["b"] * logit(Z["pm|final"])) if fam == "TOTAL" else Z["pm|final"].to_numpy())
            cands = {"BEST with price": ml("final"),
                     "component: market only (no-vig price)": Z.p_mkt.to_numpy(),
                     "component: predict_market as committed (all predict_v2 inputs)": ml("full"),
                     "component: edge predict_v2, all inputs, no price": Z["pm|full"].to_numpy(),
                     "component: base predict.py with starters, no price": Z["pm|v1_base"].to_numpy(),
                     "BEST without price (deployed no-price rule)": noprice,
                     "BEST, price replaced by 0.5 at the line": ml("final", p_mkt=np.full(len(Z), 0.5)),
                     "BEST without price, minus Starting pitchers": (sig(rc["a"] + rc["b"] * logit(Z["pm|final_no_starters"]))
                                                                     if fam == "TOTAL" else Z["pm|final_no_starters"].to_numpy()),
                     "BEST without price, minus Weather": (sig(rc["a"] + rc["b"] * logit(Z["pm|final_no_weather"]))
                                                           if fam == "TOTAL" else Z["pm|final_no_weather"].to_numpy()),
                     "minus Starting pitchers": ml("final_no_starters"),
                     "minus Weather": ml("final_no_weather"),
                     "minus Weather temperature": ml("final_no_temp"),
                     "minus Weather wind": ml("final_no_wind"),
                     "plus Umpire (not used)": ml("final_plus_umpire"),
                     "plus roof flag (not used)": ml("final_plus_roof"),
                     "plus night (not used)": ml("final_plus_night")}
        else:
            # at the opener the frozen market-residual spec also reads night (derived from the start time, no request
            # line): kept, because removing it worsens the test-years log loss and its development coefficient is
            # positive (+0.046, z 1.5). Umpire and the roof flag take their means (see the rows "plus ...").
            ml = lambda v, miss=("dome", "ump"), **kw: market_layer(Z, fam, when, v, feat_missing=miss,
                                                                     fmeans=fm, **kw)
            cands = {"BEST with price": ml("final_open"),
                     "component: market only (no-vig price)": Z.p_mkt.to_numpy(),
                     "component: predict_market as committed (all inputs known at the opener)": ml("open_time", ()),
                     "component: score model only (final_open)": Z["pm|final_open"].to_numpy(),
                     "BEST, price replaced by 0.5 at the line": ml("final_open", p_mkt=np.full(len(Z), 0.5)),
                     "minus Starting pitchers": ml("final_open_no_starters"),
                     "minus Weather temperature": ml("final_open_no_temp", ("temp", "dome", "ump")),
                     "minus night (derived from the start time)": ml("final_open", ("dome", "night", "ump")),
                     "plus Umpire (not used)": ml("final_open_plus_umpire", ("dome",)),
                     "plus roof flag (not used)": ml("final_open", ("ump",))}
        refname = next(iter(cands))
        ref = ll(y, cands[refname])
        for name, p in cands.items():
            p = np.asarray(p, float)
            l_ = ll(y, p)
            lo, hi = boot_ci(l_ - ref) if name != refname else (np.nan, np.nan)
            rows.append({"layer": "market", "family": fam, "price": "open" if when == "o" else "close",
                         "period": "test 2023-2026", "candidate": name, "n_games": len(Z), "logloss": float(l_.mean()),
                         "brier": float(((p - y) ** 2).mean()), "minus_best": float((l_ - ref).mean()),
                         "diff_lo": lo, "diff_hi": hi})
        log("market layer", fam, when)
    S2 = pd.DataFrame(rows)
    S2.to_csv(RES / "best_ablation_market_layer.csv", index=False)

    # ---- 4. F3 with predict_best's own opening-time probabilities (test years), plus R-rules for reference
    R = FR[("TOTAL", "o")]
    fm = dev_feature_means(R)
    te = period_mask(R, TEST) & np.isfinite(R["pm|open_time"].to_numpy())
    Z = R.loc[te].reset_index(drop=True)
    om = PM_PARAMS["fits"]["TOTAL|o|opener_move|dev_2014_2022"]
    lm = logit(Z.p_mkt_o)
    xf = market_features(Z, "open_time", "o", (), fm)
    xv = [np.ones(len(Z)), logit(Z["pm|open_time"]) - lm, lm, xf["temp"], xf["dome"], xf["night"], xf["umpire"],
          xf["bullpen_fatigue"], xf["line_minus_8.5"], xf["april"]]
    pc = sig(lm + sum(b * v for b, v in zip(om["coef"], xv)))
    rows = []
    for name, p, push in (("F3 (opener model, EV>=2%) with predict_best open-time inputs", pc, Z["open_time|pp_o"]),):
        B = M.bet_rows(Z, p, 0.02, push=push.to_numpy())
        n = len(B)
        dec = B.win.notna()
        lo, hi = boot_ci(B.ret.to_numpy()) if n else (np.nan, np.nan)
        wl, wh = M.wilson(int((B.win == 1).sum()), int(dec.sum()))
        rows.append({"rule": name, "period": "test 2023-2026", "bets": n, "won": int((B.win == 1).sum()),
                     "decided": int(dec.sum()), "hit_rate": float((B.win[dec] == 1).mean()) if n else np.nan,
                     "hit_lo": wl, "hit_hi": wh, "break_even": float((1 / B.dec).mean()) if n else np.nan,
                     "return": float(B.ret.mean()) if n else np.nan, "ret_lo": lo, "ret_hi": hi,
                     "return_2026": float(B.ret[B.season.eq(2026)].mean()) if n else np.nan,
                     "bets_2026": int(B.season.eq(2026).sum())})
    S4 = pd.DataFrame(rows)
    S4.to_csv(RES / "best_rules_recheck.csv", index=False)
    print(S4.to_string())
    json.dump({"bootstrap": DRAWS, "n_boot_per_interval": N_BOOT}, open(RES / "best_simulation.json", "w"), indent=1)
    print(DRAWS)


# ===================================================================================================== export
def export():
    """Umpire table for predict_best: Retrosheet ID -> name (biodata umpires0.csv) and the shrunk effect (k = 300,
    as edge.py) from games dated strictly before each state snapshot."""
    import edge as E
    g = E.base_table()
    bio = pd.read_csv(PRIV / "raw/biodata/umpires0.csv")
    names = {r.id: f"{r.firstname} {r.lastname}".strip() for r in bio.itertuples() if isinstance(r.firstname, str)}
    snaps = sorted(p.name[6:-8] for p in (BB / "state").glob("state_*.json.gz"))
    out = {"note": "home-plate umpire effect in runs per game above the 17 Dec model's out-of-time expectation, "
                   "shrunk: sum(residual) / (games + 300); games dated before the snapshot only. Names: Retrosheet "
                   "biodata umpires0.csv.", "k": 300, "names": {}, "effects": {}, "games": {}}
    used = set()
    for tag in snaps:
        h = g.loc[g.date.lt(tag) & g.umphome.ne("unknown") & g.umphome.notna()]
        last3 = h.loc[h.date.ge(f"{int(tag[:4]) - 3}")]
        agg = h.groupby("umphome").res_tot.agg(["sum", "size"])
        agg = agg.loc[agg.index.isin(last3.umphome.unique())]  # umpires active in the previous three seasons
        out["effects"][tag] = {u: round(float(r["sum"] / (r["size"] + 300)), 4) for u, r in agg.iterrows()}
        out["games"][tag] = {u: int(r["size"]) for u, r in agg.iterrows()}
        used |= set(agg.index)
    out["names"] = {u: names.get(u, "") for u in sorted(used)}
    (HERE / "params").mkdir(exist_ok=True)
    (HERE / "params/umpires.json").write_text(json.dumps(out, separators=(",", ":")))
    rc = PRIV / "recal.json"
    if rc.exists():
        (HERE / "params/recal.json").write_text(rc.read_text())
    print(len(out["names"]), {t: len(v) for t, v in out["effects"].items()})


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "score"
    if cmd == "build":
        build(sys.argv[2] if len(sys.argv) > 2 else None)
    elif cmd == "score":
        score(sys.argv[2] if len(sys.argv) > 2 else "all")
    else:
        {"export": export}[cmd]()
