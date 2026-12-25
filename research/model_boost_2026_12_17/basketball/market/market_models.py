"""Models, bet rules, development selection and the one-time test for market.py (see its docstring).

Every probability here is for the HOME side covering the spread or the OVER, relative to a given line (close or open).
The market's own probability is the de-margined price (0.5 at a -110/-110 two-way line); models act on its logit:
    logit p = logit p_market + f(x),  f fitted on development games (where p_market = 0.5, so a = 1 is fixed).
"""
from __future__ import annotations

import json
import math
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")

HERE = Path(__file__).resolve().parent
PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball"
MP = PRIV / "market"
RES = HERE / "results"
SEED = 20261218
NBA, NCAA, WNBA = "Basketball/NBA", "Basketball/NCAA Division I Men", "Basketball/WNBA"
DEC110 = 1 + 100 / 110
BE = 110 / 210
B_BOOT = 1_000_000
DEV_END, TEST_START, TEST_END = "2022-12-31", "2023-01-01", "2026-12-15"
COMPS = {"NBA": NBA, "NCAA": NCAA}
INNER = {"NBA": range(2016, 2023), "NCAA": range(2016, 2022)}
TAUS = [0.5238, 0.53, 0.54, 0.55, 0.56]
SRC_PREC = {"dev": {"SBR": 0, "KYLE": 1}, "test": {"ESPN": 0, "CORE": 1, "SBR": 2, "KYLE": 3}}
DRAWS = {"bootstrap": 0, "monte_carlo": 0}
LOG = []


def logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def sig(x):
    return 1 / (1 + np.exp(-x))


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def boot(ret, gid, B=B_BOOT, seed=SEED, win=None):
    """Game-cluster bootstrap with B resamples (>= 1,000,000) of the return per bet and of the hit rate.  Exact multinomial
    form: resampling G games with replacement = multinomial counts over the distinct per-game tuples
    (return sum, bets, wins, decided bets)."""
    ret = np.asarray(ret, float)
    if len(ret) < 5:
        return {}
    win = np.zeros(len(ret)) * np.nan if win is None else np.asarray(win, float)
    uk, inv = np.unique(np.asarray(gid), return_inverse=True)
    s = np.round(np.bincount(inv, weights=ret), 6)
    n = np.bincount(inv).astype(float)
    w = np.bincount(inv, weights=np.nan_to_num(win))
    d = np.bincount(inv, weights=np.isfinite(win).astype(float))
    tup, cnt = np.unique(np.column_stack([s, n, w, d]), axis=0, return_counts=True)
    G = len(uk)
    pv = cnt / cnt.sum()
    rng = np.random.default_rng(seed)
    r_out, h_out = np.empty(B), np.empty(B)
    ch = max(1000, min(100_000, int(2e7 // max(len(pv), 1))))
    for i0 in range(0, B, ch):
        m = rng.multinomial(G, pv, size=min(ch, B - i0)).astype(float)
        r_out[i0:i0 + len(m)] = (m @ tup[:, 0]) / (m @ tup[:, 1])
        h_out[i0:i0 + len(m)] = (m @ tup[:, 2]) / np.maximum(m @ tup[:, 3], 1)
    DRAWS["bootstrap"] += B
    return {"ret_lo": float(np.quantile(r_out, 0.025)), "ret_hi": float(np.quantile(r_out, 0.975)),
            "p_boot_ret_gt0": float((r_out > 0).mean()), "hit_boot_lo": float(np.quantile(h_out, 0.025)),
            "hit_boot_hi": float(np.quantile(h_out, 0.975))}


def null_sim(b, B=B_BOOT, seed=SEED + 1):
    """Monte Carlo under 'the market is right': each bet wins with the de-margined market probability of its side;
    B simulated seasons of the same bets at the same prices.  Returns the simulated mean return's 2.5/97.5% points and
    the share of simulations at least as good as the observed return (one-sided p-value)."""
    d = b.loc[b.win.notna()]
    if len(d) < 5:
        return {}
    q = np.round(d.q_side.to_numpy(), 3)
    dec = np.round(d.dec.to_numpy(), 3)
    cat, cnt = np.unique(np.column_stack([q, dec]), axis=0, return_counts=True)
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    ch = max(1000, min(100_000, int(2e7 // len(cat))))
    for i0 in range(0, B, ch):
        k = rng.binomial(cnt[None, :], cat[None, :, 0], size=(min(ch, B - i0), len(cat)))
        out[i0:i0 + len(k)] = (k @ cat[:, 1] - cnt.sum()) / len(b)
    DRAWS["monte_carlo"] += B * len(d)
    obs = b.ret.mean()
    return {"null_ret_lo": float(np.quantile(out, 0.025)), "null_ret_hi": float(np.quantile(out, 0.975)),
            "null_p_value": float((out >= obs).mean())}


# ============================================================================================ frames
def load():
    g = pd.read_parquet(MP / "mk_games.parquet")
    g = g.loc[g.period.isin(["dev", "test"])].copy()
    # edge-round availability features (lagged 'played in the team's previous game', ridge refit each 1 Jan on earlier
    # years): snapshot taken once, used for dev and test alike
    snap = MP / "edge_variants_snapshot.parquet"
    src = PRIV / "edge/games_variants.parquet"
    if not snap.exists() and src.exists():
        pd.read_parquet(src)[["game_id", "mu_m_base", "mu_t_base", "mu_m_lag", "mu_t_lag"]].to_parquet(snap, index=False)
    if snap.exists():
        v = pd.read_parquet(snap)
        v["av_m"] = v.mu_m_lag - v.mu_m_base
        v["av_t"] = v.mu_t_lag - v.mu_t_base
        g = g.merge(v[["game_id", "av_m", "av_t"]], on="game_id", how="left")
    else:
        g["av_m"] = g["av_t"] = np.nan
    g["av_m"] = g.av_m.fillna(0.0)
    g["av_t"] = g.av_t.fillna(0.0)
    g["prec"] = [SRC_PREC[p].get(s, 9) for p, s in zip(g.period, g.source)]
    g["clab"] = np.where(g.competition.eq(NBA), "NBA", np.where(g.competition.eq(NCAA), "NCAA", "WNBA"))
    return g


def primary(g):
    """one row per game: the highest-precedence source of its period"""
    return g.sort_values(["game_id", "prec"]).drop_duplicates("game_id").reset_index(drop=True)


def devig(d1, d2):
    a, b = 1 / d1, 1 / d2
    return a / (a + b)


def frame(g, fam, when):
    """Per-game rows for family 'S' (spread, home side) or 'T' (total, over side) at the close or open."""
    if fam == "S":
        L = g.spread_home if when == "close" else g.spread_open
        pm = g.pm_close if when == "close" else g.pm_open
        res = g.margin + L
        d1 = g.dec_home_spread if when == "close" else g.dec_home_spread_open
        d2 = g.dec_away_spread if when == "close" else g.dec_away_spread_open
        other = g.spread_open if when == "close" else g.spread_home
    else:
        L = g.total if when == "close" else g.total_open
        pm = g.pt_close if when == "close" else g.pt_open
        res = g.tot_pts - L
        d1 = g.dec_over if when == "close" else g.dec_over_open
        d2 = g.dec_under if when == "close" else g.dec_under_open
        other = g.total_open if when == "close" else g.total
    f = pd.DataFrame({"game_id": g.game_id, "date": g.date, "year": g.year, "period": g.period, "clab": g.clab,
                      "source": g.source, "L": L.astype(float), "pm": pm.astype(float), "res": res.astype(float)})
    ok_price = d1.between(1.6, 2.4) & d2.between(1.6, 2.4)
    f["d1"] = np.where(ok_price, d1, DEC110)
    f["d2"] = np.where(ok_price, d2, DEC110)
    assumed = (g.spread_price_assumed if fam == "S" else g.total_price_assumed).fillna(1).to_numpy() != 0
    f["price_real"] = ok_price.to_numpy() & ~g.source.isin(["SBR", "KYLE"]).to_numpy() & ~assumed
    f["pmk"] = devig(f.d1, f.d2)
    f["y"] = np.where(f.res == 0, np.nan, (f.res > 0).astype(float))
    # features
    nmin = np.minimum(g.x_n_h.fillna(0), g.x_n_a.fillna(0))
    f["lp"] = logit(f.pm.to_numpy())
    f["early"] = (nmin < 8).astype(float).to_numpy()
    f["playoff"] = g.x_playoff.fillna(0).to_numpy()
    f["neutral"] = g.neutral.fillna(0).astype(float).to_numpy()
    f["b2b_h"] = g.x_b2b_h.fillna(0).to_numpy()
    f["b2b_a"] = g.x_b2b_a.fillna(0).to_numpy()
    f["rest_d"] = (g.x_rest_h.clip(0, 4).fillna(2) - g.x_rest_a.clip(0, 4).fillna(2)).to_numpy()
    f["move"] = (L - other).to_numpy() if when == "close" else np.nan      # close - open (close) only
    if fam == "S":
        f["absL"] = f.L.abs() / 10
        f["homefav"] = (f.L < 0).astype(float)
        f["big"] = (f.L.abs() >= 10).astype(float)
        f["av"] = g.av_m.to_numpy() / 5
        f["pace"] = 0.0
        f["move"] = -f["move"]       # positive = market moved toward the home side
    else:
        f["absL"] = (f.L - g.x_comp_mu.to_numpy()) / 10
        f["homefav"] = 0.0
        f["big"] = 0.0
        f["pace"] = ((g.x_pace_h.fillna(0) + g.x_pace_a.fillna(0)) / 2).to_numpy()
        f["av"] = g.av_t.to_numpy() / 5
    f = f.loc[np.isfinite(f.L) & np.isfinite(f.pm)].reset_index(drop=True)
    return f


VARIANTS = {
    "lp": ["lp"],
    "line": ["lp", "absL", "homefav", "big"],
    "ctx": ["lp", "absL", "homefav", "big", "pace", "early", "playoff", "neutral", "b2b_h", "b2b_a", "rest_d", "av"],
    "ctx_move": ["lp", "absL", "homefav", "big", "pace", "early", "playoff", "neutral", "b2b_h", "b2b_a", "rest_d", "av",
                 "move"],
    "gbm": ["lp", "absL", "homefav", "big", "pace", "early", "playoff", "neutral", "b2b_h", "b2b_a", "rest_d", "av"],
}


class Resid:
    """f(x) fitted with logit(p_market) as offset (0 on development games at -110)."""

    def __init__(self, variant, C=0.05):
        self.v, self.cols, self.C = variant, VARIANTS[variant], C

    def fit(self, f):
        d = f.loc[f.y.notna()]
        X = d[self.cols].to_numpy(float)
        if self.v == "gbm":
            mono = [1] + [0] * (len(self.cols) - 1)
            self.m = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.03, max_iter=150, min_samples_leaf=400,
                                                    l2_regularization=10.0, monotonic_cst=mono, random_state=SEED)
            self.m.fit(X, d.y.to_numpy())
        else:
            self.mu, self.sd = X.mean(0), X.std(0)
            self.sd[self.sd < 1e-9] = 1.0          # constant columns (e.g. homefav for totals) drop out
            if "lp" in self.cols:              # keep lp unscaled-centred so its coefficient reads as a shrink factor
                i = self.cols.index("lp")
                self.mu[i], self.sd[i] = 0.0, 1.0
            self.m = LogisticRegression(C=self.C, max_iter=500)
            self.m.fit((X - self.mu) / self.sd, d.y.to_numpy())
        return self

    def f(self, f):
        X = f[self.cols].to_numpy(float)
        if self.v == "gbm":
            return logit(self.m.predict_proba(X)[:, 1])
        return (X - self.mu) / self.sd @ self.m.coef_[0] + self.m.intercept_[0]

    def predict(self, f):
        return sig(logit(f.pmk.to_numpy()) + self.f(f))

    def params(self):
        if self.v == "gbm":
            return {"variant": self.v}
        b = self.m.coef_[0] / self.sd
        a = self.m.intercept_[0] - (self.mu / self.sd) @ self.m.coef_[0]
        return {"variant": self.v, "cols": self.cols, "intercept": float(a), "coef": [float(x) for x in b]}


def ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def bets_from(f, p, tau):
    """bet the side whose expected return at its price is at least tau*1.909-1 (= p >= tau at -110)."""
    e_min = tau * DEC110 - 1
    ev_h = p * f.d1.to_numpy() - 1
    ev_a = (1 - p) * f.d2.to_numpy() - 1
    side = np.where(ev_h >= ev_a, 1, 0)
    ev = np.maximum(ev_h, ev_a)
    take = ev >= e_min
    y = f.y.to_numpy()
    dec = np.where(side == 1, f.d1, f.d2)
    win = np.where(np.isnan(y), np.nan, np.where(side == 1, y, 1 - y))
    ret = np.where(np.isnan(win), 0.0, np.where(win == 1, dec - 1, -1.0))
    b = pd.DataFrame({"game_id": f.game_id, "tk": take, "side": side, "win": win, "ret": ret, "dec": dec,
                      "p_side": np.where(side == 1, p, 1 - p), "source": f.source, "price_real": f.price_real,
                      "q_side": np.where(side == 1, f.pmk, 1 - f.pmk)})
    return b.loc[b.tk].reset_index(drop=True)


def summ(b, label, B=B_BOOT, **kw):
    dec = b.loc[b.win.notna()]
    k, n = int(dec.win.sum()), len(dec)
    lo, hi = wilson(k, n)
    r = {"label": label, **kw, "bets": len(b), "decided": n, "wins": k, "hit": k / n if n else np.nan,
         "hit_lo": lo, "hit_hi": hi, "ret": b.ret.mean() if len(b) else np.nan,
         "real_price_share": b.price_real.mean() if len(b) else np.nan}
    if len(b) >= 5 and B:
        r.update(boot(b.ret.to_numpy(), b.game_id.to_numpy(), B, win=b.win.to_numpy()))
        if "q_side" in b:
            r.update(null_sim(b, B))
    return r


# ============================================================================================ development
def inner_oot(f, variant, years, C=0.05):
    """walk-forward inside development: each year predicted by a model fitted on earlier development years."""
    p = np.full(len(f), np.nan)
    for y in years:
        tr = (f.year < y) & (f.period == "dev")
        te = (f.year == y) & (f.period == "dev")
        if tr.sum() < 500 or te.sum() == 0:
            continue
        if variant == "ctx_move":
            tr = tr & f.move.notna()
            if tr.sum() < 500:
                continue
        ff = f if variant != "ctx_move" else f.assign(move=f.move.fillna(0))
        m = Resid(variant, C).fit(ff.loc[tr])
        p[te.to_numpy()] = m.predict(ff.loc[te])
    return p


def move_model_oot(g, fam, years, lam=50.0):
    """Opening-line model: predict (close - open), oriented to the home/over side, from the model's distance to the
    opener and context; ridge refit each year on earlier development years."""
    fo = frame(g, fam, "open")
    fc = frame(g, fam, "close")[["game_id", "L"]].rename(columns={"L": "Lc"})
    fo = fo.merge(fc, on="game_id", how="left")
    mv = fo.Lc - fo.L
    fo["mv"] = -mv if fam == "S" else mv          # positive = toward home / over
    sdm = 1.0
    X = np.column_stack([np.ones(len(fo)), fo.lp, fo.absL, fo.homefav, fo.early, fo.b2b_h, fo.b2b_a, fo.rest_d, fo.av])
    pred = np.full(len(fo), np.nan)
    coefs = {}
    for y in list(years) + ["final"]:
        tr = ((fo.year < y) if y != "final" else fo.year.notna()) & (fo.period == "dev") & fo.mv.notna()
        if tr.sum() < 500:
            continue
        A = X[tr.to_numpy()]
        beta = np.linalg.solve(A.T @ A + lam * np.eye(A.shape[1]), A.T @ fo.mv[tr].to_numpy())
        coefs[y] = beta
        if y != "final":
            te = ((fo.year == y) & (fo.period == "dev")).to_numpy()
            pred[te] = X[te] @ beta
    fo["pred_mv"] = pred
    return fo, coefs, X, sdm


def cmd_dev():
    t0 = time.time()
    RES.mkdir(exist_ok=True)
    g = primary(load())
    rows, sel, frozen = [], [], {"created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "rules": {}}
    n_tried = 0
    for lab, comp in COMPS.items():
        gc = g.loc[g.clab.eq(lab)]
        for fam in ("S", "T"):
            for when in ("close", "open"):
                f = frame(gc, fam, when)
                fd = f.loc[f.period.eq("dev")].reset_index(drop=True)
                years = INNER[lab]
                ev = fd.year.isin(years) & fd.y.notna()
                base_ll = math.log(2)
                best = None
                for v in VARIANTS:
                    if when == "open" and v == "ctx_move":
                        continue
                    Cs = [0.01, 0.1, 1.0] if v != "gbm" else [None]
                    for Cc in Cs:
                        n_tried += 1
                        p = inner_oot(fd, v, years, Cc if Cc else 0.05)
                        okp = ev & np.isfinite(p)
                        if okp.sum() < 300:
                            continue
                        L_ = ll(p[okp], fd.y[okp].to_numpy())
                        br = float(np.mean((p[okp] - fd.y[okp]) ** 2))
                        row = {"comp": lab, "family": fam, "when": when, "variant": v, "C": Cc, "n": int(okp.sum()),
                               "logloss": L_, "logloss_market": base_ll, "brier": br, "brier_market": 0.25,
                               "ll_gain_x1000": 1000 * (base_ll - L_)}
                        # bet-rule grid on the same inner out-of-time predictions (-110 both sides in development)
                        for tau in TAUS:
                            b = bets_from(fd.loc[okp].reset_index(drop=True), p[okp], tau)
                            row[f"bets_{tau}"] = len(b)
                            row[f"ret_{tau}"] = b.ret.mean() if len(b) else np.nan
                        rows.append(row)
                        if v != "gbm" and (best is None or L_ < best[2]):
                            best = (v, Cc, L_, p)
                if best is None:
                    continue
                v, Cc, L_, p = best
                okp = ev & np.isfinite(p)
                # threshold: best inner-OOT return with >= 150 bets (count every tau as a rule tried)
                cand = []
                for tau in TAUS:
                    b = bets_from(fd.loc[okp].reset_index(drop=True), p[okp], tau)
                    if len(b) >= 150:
                        cand.append((b.ret.mean(), tau, len(b)))
                n_tried += len(TAUS)
                cand.sort(reverse=True)
                tau = cand[0][1] if cand else None
                bd = bets_from(fd.loc[okp].reset_index(drop=True), p[okp], tau) if tau else pd.DataFrame()
                s = summ(bd, "market_residual_inner_oot", comp=lab, family=fam, when=when, variant=v, C=Cc, tau=tau) \
                    if len(bd) else {"label": "market_residual_inner_oot", "comp": lab, "family": fam, "when": when}
                sel.append(s)
                # deployable variant (only inputs a request carries: the model's forecast and the line)
                dep = min([r for r in rows if r["comp"] == lab and r["family"] == fam and r["when"] == when
                           and r["variant"] in ("lp", "line")], key=lambda r: r["logloss"])
                mfit = Resid(v, Cc).fit(fd if v != "ctx_move" else fd.loc[fd.move.notna()])
                mdep = Resid(dep["variant"], dep["C"]).fit(fd)
                frozen["rules"][f"{lab}|{fam}|{when}"] = {
                    "model": mfit.params(), "C": Cc, "tau": tau, "dev_inner_ret": cand[0][0] if cand else None,
                    "dev_inner_bets": cand[0][2] if cand else 0, "deployable": mdep.params(), "deployable_C": dep["C"],
                    "deployable_ll_gain_x1000": dep["ll_gain_x1000"], "selected_ll_gain_x1000": 1000 * (base_ll - L_)}
                print(lab, fam, when, "best", v, Cc, round(1000 * (base_ll - L_), 3), "tau", tau, cand[:1], flush=True)
            # opening-line move model
            fo, coefs, X, _ = move_model_oot(gc, fam, INNER[lab])
            fd = fo.loc[fo.period.eq("dev") & fo.pred_mv.notna()].reset_index(drop=True)
            r2 = float(1 - np.nanmean((fd.mv - fd.pred_mv) ** 2) / np.nanvar(fd.mv)) if len(fd) else np.nan
            cand = []
            for k in (0.5, 1.0, 1.5, 2.0):
                n_tried += 1
                side = np.where(fd.pred_mv > 0, 1, 0)
                take = fd.pred_mv.abs() >= k
                y = fd.y.to_numpy()
                win = np.where(np.isnan(y), np.nan, np.where(side == 1, y, 1 - y))
                ret = np.where(np.isnan(win), 0.0, np.where(win == 1, DEC110 - 1, -1.0))
                bb = pd.DataFrame({"game_id": fd.game_id, "win": win, "ret": ret, "price_real": False})[take.to_numpy()]
                clv = np.where(side == 1, fd.mv, -fd.mv)[take.to_numpy()]
                clv = clv[np.isfinite(clv)]
                rows.append({"comp": lab, "family": fam, "when": "open", "variant": f"move_k{k}", "n": len(fd),
                             "move_r2": r2, f"bets_k": len(bb), "ret_k": bb.ret.mean() if len(bb) else np.nan,
                             "clv_toward_share": float(np.nanmean(clv > 0)) if len(clv) else np.nan,
                             "clv_mean_pts": float(np.nanmean(clv)) if len(clv) else np.nan})
                if len(bb) >= 150:
                    cand.append((bb.ret.mean(), k, len(bb)))
            cand.sort(reverse=True)
            frozen["rules"][f"{lab}|{fam}|move"] = {"coef_final": [float(x) for x in coefs.get("final", [])],
                                                    "k": cand[0][1] if cand else None,
                                                    "dev_inner_ret": cand[0][0] if cand else None,
                                                    "dev_inner_bets": cand[0][2] if cand else 0, "move_r2_inner": r2}
            print(lab, fam, "move r2", round(r2, 4), cand[:1], flush=True)
    # literature bias rules (pre-registered definitions, no tuning) on development years
    brules = bias_rules(g.loc[g.period.eq("dev")])
    n_tried += len(set((r["rule"], r["comp"]) for r in brules))
    frozen["n_models_and_rules_tried_dev"] = n_tried
    last = g.sort_values("date").groupby("competition").tail(200).groupby("competition").x_comp_mu.mean()
    frozen["comp_mu_latest"] = {k: float(v) for k, v in last.items()}
    pd.DataFrame(rows).to_csv(RES / "market_dev_models.csv", index=False)
    pd.DataFrame(sel).to_csv(RES / "market_dev_selected.csv", index=False)
    pd.DataFrame(brules).to_csv(RES / "market_dev_bias_rules.csv", index=False)
    # pre-registration: NCAA totals (the one market where the score model added information beyond the close)
    frozen["preregistered"] = {
        "hypothesis": "NCAA D-I men totals: the frozen market-residual model (NCAA|T|close, NCAA|T|open) bets at "
                      "DraftKings close/open prices in 2025-26 and 2026-27 return more than 0 per bet",
        "rules": ["NCAA|T|close", "NCAA|T|open", "NCAA|T|move"], "test_source": "ESPN pickcenter (DraftKings), real prices",
        "success": "game-bootstrap 95% interval of return per bet above 0 (1,000,000 resamples)",
        "registered_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    frozen["bootstrap_draws_dev"] = DRAWS["bootstrap"]
    frozen["null_monte_carlo_draws_dev"] = DRAWS["monte_carlo"]
    (RES / "market_frozen.json").write_text(json.dumps(frozen, indent=1, default=float))
    print("tried", n_tried, "dev done", round(time.time() - t0), "s; bootstrap draws", DRAWS["bootstrap"], flush=True)


def bias_rules(g, B=B_BOOT):
    """Pre-registered literature rules (fixed definitions, flat 1 unit, at the close; -110 where no price)."""
    out = []
    for lab in ("NBA", "NCAA"):
        gc = g.loc[g.clab.eq(lab)]
        fs, ft = frame(gc, "S", "close"), frame(gc, "T", "close")
        gi = gc.set_index("game_id")

        def mk(f, side, take, name):
            y = f.y.to_numpy()
            win = np.where(np.isnan(y), np.nan, np.where(side == 1, y, 1 - y))
            dec = np.where(side == 1, f.d1, f.d2)
            ret = np.where(np.isnan(win), 0.0, np.where(win == 1, dec - 1, -1.0))
            b = pd.DataFrame({"game_id": f.game_id, "win": win, "ret": ret, "price_real": f.price_real, "dec": dec,
                              "q_side": np.where(side == 1, f.pmk, 1 - f.pmk)})[take]
            out.append(summ(b, "bias", B, rule=name, comp=lab))

        home_dog = (fs.L > 0).to_numpy()
        mk(fs, np.ones(len(fs), int), home_dog, "home_underdog_ATS")
        mk(ft, np.zeros(len(ft), int), np.ones(len(ft), bool), "under_all")
        b2b = gi.reindex(fs.game_id)
        bh, ba = b2b.x_b2b_h.fillna(0).to_numpy(), b2b.x_b2b_a.fillna(0).to_numpy()
        take = (bh != ba)
        mk(fs, np.where(bh > ba, 0, 1), take, "against_back_to_back_team_ATS")
        # early-season over-reaction: in a team's first 8 games, bet against the side the line moved toward
        fo = gc.set_index("game_id").reindex(fs.game_id)
        mvh = -(fo.spread_home.to_numpy() - fo.spread_open.to_numpy())    # + = toward home
        early = (fs.early.to_numpy() == 1) & np.isfinite(mvh) & (np.abs(mvh) >= 1)
        mk(fs, np.where(mvh > 0, 0, 1), early, "early_season_fade_line_move_ATS")
        # favourite-longshot on the moneyline
        ml = gc.loc[gc.ml_home.notna() & gc.ml_away.notna() & (gc.margin != 0)]
        dh = ml.ml_home.map(lambda a: 1 + (a / 100 if a > 0 else 100 / -a)).to_numpy()
        da = ml.ml_away.map(lambda a: 1 + (a / 100 if a > 0 else 100 / -a)).to_numpy()
        ph = devig(dh, da)
        yh = (ml.margin > 0).to_numpy().astype(float)
        fav_h = ph >= 0.5
        pf = np.where(fav_h, ph, 1 - ph)
        for name, take, side in (("ML_heavy_favourite_p>=0.75", pf >= 0.75, fav_h),
                                 ("ML_longshot_p<=0.25", pf >= 0.75, ~fav_h)):
            win = np.where(side, yh, 1 - yh)
            dec = np.where(side, dh, da)
            ret = np.where(win == 1, dec - 1, -1.0)
            b = pd.DataFrame({"game_id": ml.game_id, "win": win, "ret": ret, "dec": dec,
                              "q_side": np.where(side, ph, 1 - ph),
                              "price_real": ~ml.source.isin(["SBR", "KYLE"])})[take]
            out.append(summ(b, "bias", B, rule=name, comp=lab))
    return out


# ============================================================================================ test (ONCE)
def apply_frozen(fz, gc, lab, fam, when):
    f = frame(gc, fam, when)
    r = fz["rules"].get(f"{lab}|{fam}|{when}")
    if r is None or r["model"].get("variant") == "gbm":
        return f, None, r
    cols, a, b = r["model"]["cols"], r["model"]["intercept"], np.array(r["model"]["coef"])
    X = f[cols].to_numpy(float)
    if "move" in cols:
        X = np.nan_to_num(X)
    p = sig(logit(f.pmk.to_numpy()) + a + X @ b)
    return f, p, r


def cmd_test():
    t0 = time.time()
    fz = json.loads((RES / "market_frozen.json").read_text())
    gall = load()
    g = primary(gall)
    rows, cal = [], []
    for lab in ("NBA", "NCAA"):
        gc = g.loc[g.clab.eq(lab) & g.period.eq("test")]
        for fam in ("S", "T"):
            for when in ("close", "open"):
                f, p, r = apply_frozen(fz, gc, lab, fam, when)
                if p is None:
                    continue
                okp = np.isfinite(p)
                f, p = f.loc[okp].reset_index(drop=True), p[okp]
                d = f.y.notna().to_numpy()
                y = f.y.to_numpy()[d]
                base = {"comp": lab, "family": fam, "when": when, "variant": r["model"]["variant"], "tau": r["tau"]}
                rows.append({"label": "fit", **base, "n": int(d.sum()), "logloss_model": ll(p[d], y),
                             "logloss_market": ll(f.pmk.to_numpy()[d], y), "brier_model": float(np.mean((p[d] - y) ** 2)),
                             "brier_market": float(np.mean((f.pmk.to_numpy()[d] - y) ** 2)),
                             "logloss_score_model_only": ll(f.pm.to_numpy()[d], y)})
                if r["tau"] is not None:
                    b = bets_from(f, p, r["tau"])
                    rows.append(summ(b, "frozen_rule", **base, sources="all"))
                    for src, bs in b.groupby("source"):
                        rows.append(summ(bs, "frozen_rule_by_source", **base, sources=src))
                    if when == "close":
                        # CLV of closing-model bets is undefined; for open bets: did the close move toward the bet?
                        pass
                    else:
                        fc = frame(gc, fam, "close")[["game_id", "L"]].rename(columns={"L": "Lc"})
                        bb = b.merge(f[["game_id", "L"]], on="game_id").merge(fc, on="game_id", how="left")
                        mv = bb.Lc - bb.L
                        tow = np.where(bb.side == 1, -mv if fam == "S" else mv, mv if fam == "S" else -mv)
                        tow = tow[np.isfinite(tow)]
                        rows[-1 - (len(b.source.unique()))].update({"clv_toward_share": float(np.nanmean(tow > 0)),
                                                                    "clv_mean_pts": float(np.nanmean(tow))})
                # deployable variant: fit quality only
                dp = r["deployable"]
                X = f[dp["cols"]].to_numpy(float)
                pd_ = sig(logit(f.pmk.to_numpy()) + dp["intercept"] + X @ np.array(dp["coef"]))
                rows.append({"label": "fit_deployable", **base, "variant": dp["variant"], "n": int(d.sum()),
                             "logloss_model": ll(pd_[d], y), "logloss_market": ll(f.pmk.to_numpy()[d], y)})
                # calibration of the frozen model, test games, deciles of p
                q = pd.qcut(p[d], 10, labels=False, duplicates="drop")
                for k in np.unique(q):
                    cal.append({**base, "decile": int(k), "n": int((q == k).sum()), "p_mean": float(p[d][q == k].mean()),
                                "y_mean": float(y[q == k].mean())})
            # opening move model
            mr = fz["rules"].get(f"{lab}|{fam}|move")
            if mr and mr["k"] is not None and mr["coef_final"]:
                fo = frame(gc, fam, "open")
                fc = frame(gc, fam, "close")[["game_id", "L"]].rename(columns={"L": "Lc"})
                fo = fo.merge(fc, on="game_id", how="left")
                X = np.column_stack([np.ones(len(fo)), fo.lp, fo.absL, fo.homefav, fo.early, fo.b2b_h, fo.b2b_a,
                                     fo.rest_d, fo.av])
                pm_ = X @ np.array(mr["coef_final"])
                side = np.where(pm_ > 0, 1, 0)
                take = np.abs(pm_) >= mr["k"]
                y_ = fo.y.to_numpy()
                win = np.where(np.isnan(y_), np.nan, np.where(side == 1, y_, 1 - y_))
                dec = np.where(side == 1, fo.d1, fo.d2)
                ret = np.where(np.isnan(win), 0.0, np.where(win == 1, dec - 1, -1.0))
                b = pd.DataFrame({"game_id": fo.game_id, "win": win, "ret": ret, "price_real": fo.price_real, "dec": dec,
                                  "q_side": np.where(side == 1, fo.pmk, 1 - fo.pmk), "source": fo.source})[take]
                mv = (fo.Lc - fo.L).to_numpy()
                tow = np.where(side == 1, -mv if fam == "S" else mv, mv if fam == "S" else -mv)[take]
                tow = tow[np.isfinite(tow)]
                s = summ(b, "frozen_rule", comp=lab, family=fam, when="open", variant="move_model", tau=mr["k"],
                         sources="all")
                s.update({"clv_toward_share": float(np.nanmean(tow > 0)), "clv_mean_pts": float(np.nanmean(tow)),
                          "move_r2_test": float(1 - np.nanmean((np.where(fam == "S", -(fo.Lc - fo.L), fo.Lc - fo.L) - pm_) ** 2)
                                                / np.nanvar(np.where(fam == "S", -(fo.Lc - fo.L), fo.Lc - fo.L)))})
                rows.append(s)
    # bias rules on test years
    br = bias_rules(g.loc[g.period.eq("test")])
    # WNBA: no development lines exist (ESPN 2026 only); descriptive only, never a rule
    wn = g.loc[g.clab.eq("WNBA")]
    for fam in ("S", "T"):
        f = frame(wn, fam, "close")
        d = f.y.notna()
        if d.sum():
            rows.append({"label": "wnba_descriptive", "comp": "WNBA", "family": fam, "when": "close", "n": int(d.sum()),
                         "logloss_market": ll(f.pmk[d].to_numpy(), f.y[d].to_numpy()),
                         "logloss_score_model_only": ll(f.pm[d].to_numpy(), f.y[d].to_numpy()),
                         "over_or_home_rate": float(f.y[d].mean())})
    pd.DataFrame(rows).to_csv(RES / "market_test.csv", index=False)
    pd.DataFrame(br).to_csv(RES / "market_test_bias_rules.csv", index=False)
    pd.DataFrame(cal).to_csv(RES / "market_test_calibration.csv", index=False)
    sim = {"bootstrap_resamples_test": DRAWS["bootstrap"], "null_monte_carlo_bet_draws_test": DRAWS["monte_carlo"],
           "B_per_interval": B_BOOT}
    (RES / "market_simulation_test.json").write_text(json.dumps(sim, indent=1))
    print("test done", round(time.time() - t0), "s", sim, flush=True)


def cmd_export():
    """committed parameters for predict_market.py (deployable variants: inputs a request carries)."""
    fz = json.loads((RES / "market_frozen.json").read_text())
    out = {"created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "fitted_on": f"games <= {DEV_END}",
           "comp_mu_latest": fz["comp_mu_latest"], "models": {}, "rules": {}}
    for lab in ("NBA", "NCAA"):
        for fam in ("S", "T"):
            r = fz["rules"][f"{lab}|{fam}|close"]
            out["models"][f"{lab}|{fam}"] = r["deployable"]
            for when in ("close", "open"):
                rr = fz["rules"].get(f"{lab}|{fam}|{when}", {})
                out["rules"][f"{lab}|{fam}|{when}"] = {"tau": rr.get("tau"), "research_model": rr.get("model")}
    (HERE / "params_market.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out["models"], indent=1))
