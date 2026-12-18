"""American football model (model boost, 17 Dec 2026): Kalman offence/defence ratings + stacked regressors + discrete
outcome distributions with key-number weights.

Stage 1  rate(): per pool (NFL, NFL preseason, NCAA all divisions, CFL) each team has an offence rating O and a defence
         rating D in points, with a shared variance P (Kalman filter). Expected home points = mu + h/2 + O_home - D_away,
         away points = mu - h/2 + O_away - D_home. Results of day t update the state only after every game of day t has
         been predicted (results known at date + 1). Between seasons ratings regress towards a slow per-team programme
         mean and P grows. New teams start at their division's current mean.
Stage 2  stacked regressors (ridge / sklearn HistGradientBoosting) on the stage-1 features, refit each 1 January.
Stage 3  outcome distributions: integer margin and total pmfs = discretised Student-t around the stage-2 mean with a
         scale that depends on the competition and the mismatch, multiplied by key-number weights learned on earlier
         seasons (3, 7, 10, 14 ... for margins; ties near zero for NCAA where overtime always decides).
"""
from __future__ import annotations

import math
import os

import numpy as np
import pandas as pd

PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/american_football")
TABLE = os.path.join(PRIV, "tables/games.csv")
EPOCH = pd.Timestamp("1970-01-01")

# Default stage-1 parameters per pool (tuned by tune.py on seasons before 2016; see results/tuning.csv).
DEFAULTS = {
    "NFL": dict(sig2=100.0, q_day=0.010, q_season=4.0, P0=30.0, rho=0.70, w_prog=0.30, clip=21.0, h=2.0, mu_a=0.01),
    "NFLPRE": dict(sig2=100.0, q_day=0.0, q_season=2.0, P0=6.0, rho=0.80, w_prog=0.50, clip=21.0, h=1.0, mu_a=0.03),
    "NCAA": dict(sig2=120.0, q_day=0.010, q_season=15.0, P0=60.0, rho=0.60, w_prog=0.35, clip=28.0, h=3.0, mu_a=0.005),
    "CFL": dict(sig2=110.0, q_day=0.010, q_season=6.0, P0=30.0, rho=0.65, w_prog=0.30, clip=21.0, h=2.0, mu_a=0.02),
}
COMPS = ["NFL", "NFL Preseason", "NCAA FBS", "NCAA FCS", "NCAA D2/D3", "CFL"]
DIVS = ["fbs", "fcs", "ii", "iii", "na", "NFL", "CFL"]


def load(path=TABLE):
    d = pd.read_csv(path, low_memory=False, dtype={"home": str, "away": str})
    d["day"] = ((pd.to_datetime(d.date) - EPOCH).dt.days).astype(int)
    d["neutral"] = d.neutral.astype(bool)
    d["rpool"] = np.where(d.comp.eq("NFL Preseason"), "NFLPRE", d.pool)
    for c in ["div_home", "div_away", "conf_home", "conf_away"]:
        d[c] = d[c].fillna("na" if c.startswith("div") else "")
    return d.sort_values(["day", "pool", "home"]).reset_index(drop=True)


class Team:
    __slots__ = ("O", "D", "P", "season", "n", "last", "pO", "pD", "prevS", "games", "_div")

    def __init__(self, O, D, P, season):
        self.O, self.D, self.P, self.season = O, D, P, season
        self.n, self.last, self.pO, self.pD, self.prevS, self.games = 0, None, O, D, O + D, 0


class Rater:
    """Sequential state for one or more pools. Use .features(row) before .update(row) for the day's games."""

    def __init__(self, params=None):
        self.prm = {k: dict(v) for k, v in DEFAULTS.items()}
        if params:
            for k, v in params.items():
                self.prm.setdefault(k, {}).update(v)
        self.teams = {}  # (pool, team) -> Team
        self.mu = {}  # pool -> mean points per team
        self.divmean = {}  # (pool, div) -> [sumO, sumD, n] of current teams (refreshed lazily)

    def _div_prior(self, pool, div, day):
        vals = [(t.O, t.D) for (pl, _), t in self.teams.items()
                if pl == pool and getattr(t, "_div", None) == div and t.last is not None and day - t.last < 400]
        if len(vals) >= 5:
            a = np.array(vals)
            return float(a[:, 0].mean()), float(a[:, 1].mean())
        if pool == "NCAA":
            return {"fbs": (0.0, 0.0), "fcs": (-6.0, -6.0), "ii": (-10.0, -10.0), "iii": (-14.0, -14.0)}.get(div, (-12.0, -12.0))
        return 0.0, 0.0

    def team(self, pool, name, div, season, day):
        key = (pool, name)
        t = self.teams.get(key)
        p = self.prm[pool]
        if t is None:
            O, D = self._div_prior(pool, div, day)
            t = Team(O, D, p["P0"], season)
            t._div = div
            self.teams[key] = t
        else:
            if t.season != season:
                # programme mean update, regression and uncertainty growth at a new season
                w = p["w_prog"]
                t.pO += w * (t.O - t.pO)
                t.pD += w * (t.D - t.pD)
                t.prevS = t.O + t.D
                t.O = t.pO + p["rho"] * (t.O - t.pO)
                t.D = t.pD + p["rho"] * (t.D - t.pD)
                t.P = min(t.P + p["q_season"], p["P0"] * 2)
                t.season, t.n = season, 0
            elif t.last is not None:
                t.P += p["q_day"] * min(day - t.last, 60)
            if div not in ("na",):
                t._div = div
        return t

    def features(self, pool, home, away, divh, diva, season, day, neutral):
        p = self.prm[pool]
        th = self.team(pool, home, divh, season, day)
        ta = self.team(pool, away, diva, season, day)
        mu = self.mu.get(pool, {"NFL": 21.5, "NFLPRE": 19.0, "NCAA": 27.0, "CFL": 25.0}[pool])
        h = 0.0 if neutral else p["h"]
        eh = th.O - ta.D
        ea = ta.O - th.D
        return th, ta, mu, h, eh, ea

    def update(self, pool, th, ta, mu, h, eh, ea, hs, as_):
        p = self.prm[pool]
        c = p["clip"]
        rh = max(-c, min(c, hs - (mu + h / 2 + eh)))
        ra = max(-c, min(c, as_ - (mu - h / 2 + ea)))
        S = th.P + ta.P + p["sig2"]
        kh, ka = th.P / S, ta.P / S
        th.O += kh * rh
        ta.D -= ka * rh
        ta.O += ka * ra
        th.D -= kh * ra
        # two observations per game: shrink the variance accordingly
        th.P *= (1 - kh) ** 1.0
        ta.P *= (1 - ka) ** 1.0
        self.mu[pool] = mu + p["mu_a"] * ((hs + as_) / 2 - mu)


FEATS = ["r_margin", "r_total", "eh", "ea", "Ph", "Pa", "nh", "na", "gh", "ga", "rest_h", "rest_a", "neutral", "post",
         "conf_game", "prog_diff", "prev_diff", "mu", "h", "div_h", "div_a", "comp_i", "nfl_diff", "nfl_sum",
         "month", "dow"]


def rate(d, params=None, return_state=False):
    """Pre-game features for every row of d (sorted by day). Results of a day enter after all games of that day."""
    R = Rater(params)
    n = len(d)
    out = np.full((n, len(FEATS)), np.nan)
    pending = []
    cur = None
    cols = d[["rpool", "home", "away", "div_home", "div_away", "season", "day", "neutral", "hs", "as_", "stage",
              "conf_game", "comp"]].itertuples(index=False, name=None)
    comp_ix = {c: i for i, c in enumerate(COMPS)}
    div_ix = {c: i for i, c in enumerate(DIVS)}
    for i, (pool, home, away, dh, da, season, day, neutral, hs, as_, stage, cg, comp) in enumerate(cols):
        if day != cur:
            for args in pending:
                R.update(*args)
            pending = []
            cur = day
        th, ta, mu, h, eh, ea = R.features(pool, home, away, dh, da, season, day, neutral)
        rest_h = min(day - th.last, 30) if th.last is not None else 30
        rest_a = min(day - ta.last, 30) if ta.last is not None else 30
        nfl_diff = nfl_sum = 0.0
        if pool == "NFLPRE":
            # regular-season NFL strength (read only) for preseason games
            nh = R.teams.get(("NFL", home))
            na = R.teams.get(("NFL", away))
            if nh is not None and na is not None:
                sh = nh.O + nh.D if nh.season == season else nh.pO + nh.pD + R.prm["NFL"]["rho"] * (nh.O + nh.D - nh.pO - nh.pD)
                sa = na.O + na.D if na.season == season else na.pO + na.pD + R.prm["NFL"]["rho"] * (na.O + na.D - na.pO - na.pD)
                nfl_diff, nfl_sum = sh - sa, sh + sa
        out[i] = [eh - ea + h, 2 * mu + eh + ea, eh, ea, th.P, ta.P, th.n, ta.n, th.games, ta.games, rest_h, rest_a,
                  float(neutral), float(stage == "POST"), float(cg), (th.pO + th.pD) - (ta.pO + ta.pD),
                  th.prevS - ta.prevS, mu, h, div_ix.get(dh, 4), div_ix.get(da, 4), comp_ix.get(comp, 0),
                  nfl_diff, nfl_sum, 0.0, 0.0]
        th.n += 1
        ta.n += 1
        th.games += 1
        ta.games += 1
        th.last = ta.last = day
        pending.append((pool, th, ta, mu, h, eh, ea, hs, as_))
    for args in pending:
        R.update(*args)
    F = pd.DataFrame(out, columns=FEATS, index=d.index)
    dts = pd.to_datetime(d.date)
    F["month"], F["dow"] = dts.dt.month.to_numpy(), dts.dt.dayofweek.to_numpy()
    return (F, R) if return_state else F


# ----------------------------------------------------------------------------------------------------------------------
# Stage 3: discrete outcome distributions
# ----------------------------------------------------------------------------------------------------------------------
MR = np.arange(-120, 121)  # margin support
TR = np.arange(0, 181)  # total support


_ABS_ONEHOT = (np.abs(MR)[:, None] == np.arange(61)[None, :]).astype(float)


def t_pdf(z, nu):
    return (1 + z * z / nu) ** (-(nu + 1) / 2)


def margin_pmf(mu, s, w_key, nu=8.0):
    """mu, s arrays (n,); w_key: weights over |m| for m in 0..60 (beyond 60: 1). Returns (n, len(MR))."""
    z = (MR[None, :] - mu[:, None]) / s[:, None]
    f = t_pdf(z, nu)
    w = np.ones(len(MR))
    am = np.abs(MR)
    inside = am <= 60
    w[inside] = w_key[am[inside]]
    f = f * w[None, :]
    return f / f.sum(axis=1, keepdims=True)


def total_pmf(mu, s, w_key, nu=10.0):
    z = (TR[None, :] - mu[:, None]) / s[:, None]
    f = t_pdf(z, nu) * w_key[None, :]
    return f / f.sum(axis=1, keepdims=True)


def fit_key_weights(resid_mu, resid_s, y, support, nu, kind, iters=6, cap=4.0, smooth=0.0):
    """Multiplicative weights so that the expected count of each outcome matches the observed count on training data."""
    if kind == "margin":
        w = np.ones(61)
    else:
        w = np.ones(len(TR))
    for _ in range(iters):
        if kind == "margin":
            P = margin_pmf(resid_mu, resid_s, w, nu)
            exp = P.sum(axis=0) @ _ABS_ONEHOT
            obs = np.bincount(np.minimum(np.abs(y).astype(int), 61), minlength=62)[:61]
        else:
            P = total_pmf(resid_mu, resid_s, w, nu)
            exp = P.sum(axis=0)
            obs = np.bincount(np.clip(y, 0, len(TR) - 1).astype(int), minlength=len(TR))
        ratio = (obs + 0.5 + smooth) / (exp + 0.5 + smooth)
        w = np.clip(w * ratio, 1e-3, cap)
    return w


def cdf_probs(pmf, support, thresholds):
    """P(X > k) for each threshold k (n, K); thresholds (n, K) or (K,)."""
    th = np.broadcast_to(np.asarray(thresholds, float), (pmf.shape[0],) + np.shape(thresholds)[-1:])
    cum = np.cumsum(pmf, axis=1)  # P(X <= support[j])
    # P(X > k) = 1 - P(X <= floor(k))
    idx = np.floor(th).astype(int) - support[0]
    idx = np.clip(idx, -1, len(support) - 1)
    le = np.where(idx >= 0, np.take_along_axis(cum, np.maximum(idx, 0), axis=1), 0.0)
    return 1 - le


def point_prob(pmf, support, k):
    k = np.asarray(k)
    idx = (np.round(k).astype(int) - support[0])
    ok = (idx >= 0) & (idx < len(support)) & (np.abs(k - np.round(k)) < 1e-9)
    idx = np.clip(idx, 0, len(support) - 1)
    v = np.take_along_axis(pmf, idx.reshape(len(pmf), -1), axis=1).reshape(k.shape) if k.ndim else pmf[:, idx]
    return np.where(ok, v, 0.0)


# ----------------------------------------------------------------------------------------------------------------------
# Portable gradient-boosting trees (sklearn HistGradientBoostingRegressor -> JSON -> numpy-free evaluation)
# ----------------------------------------------------------------------------------------------------------------------
def export_hgb(g, decimals=6):
    trees = []
    for it in g._predictors:
        p = it[0]
        n = p.nodes
        trees.append({
            "f": n["feature_idx"].astype(int).tolist(),
            "t": [round(float(x), decimals) for x in n["num_threshold"]],
            "ml": n["missing_go_to_left"].astype(int).tolist(),
            "l": n["left"].astype(int).tolist(), "r": n["right"].astype(int).tolist(),
            "leaf": n["is_leaf"].astype(int).tolist(),
            "v": [round(float(x), decimals) for x in n["value"]],
            "cat": n["is_categorical"].astype(int).tolist(), "bi": n["bitset_idx"].astype(int).tolist(),
            "bits": p.raw_left_cat_bitsets.astype(np.int64).tolist(),
        })
    return {"base": float(np.ravel(g._baseline_prediction)[0]), "trees": trees}


def hgb_eval(model, x):
    """Evaluate an exported model on one feature vector (list of floats)."""
    total = model["base"]
    for t in model["trees"]:
        i = 0
        while not t["leaf"][i]:
            v = x[t["f"][i]]
            if v != v:  # NaN
                left = bool(t["ml"][i])
            elif t["cat"][i]:
                c = int(v)
                bits = t["bits"][t["bi"][i]]
                left = c >= 0 and (bits[c // 32] >> (c % 32)) & 1 == 1
            else:
                left = v <= t["t"][i]
            i = t["l"][i] if left else t["r"][i]
        total += t["v"][i]
    return total
