"""Rugby union model: Kalman attack/defence team strength + competition levels, optional GBM residual stage,
and discrete margin/total distributions with key-number weights.

Everything here is walk-forward safe: `run_ratings` produces, for every game, the prediction made from games dated strictly
before it (all games of one calendar day are predicted before any of that day's results update the state, so known = day+1).
No bookmaker line enters any fit, feature or selection.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict
from datetime import date

import numpy as np
import pandas as pd
from scipy.stats import norm

PRIV_GAMES = "~/sports_private_data/model_boost_2026_12_17/rugby_union/games.csv"


# ----------------------------------------------------------------------------------------------------------------- data
def load_games(path=PRIV_GAMES, through=None):
    d = pd.read_csv(path, low_memory=False, dtype={"home_id": str, "away_id": str, "league_id": str})
    d = d[d.fit_ok.eq(1)].copy()
    if through is not None:
        d = d[d.date <= through]
    # Team keys: ESPN ids where known; other sources mapped onto ESPN ids by exact display name (latest ESPN use).
    e = pd.concat([d[["home", "home_id", "date"]].set_axis(["n", "i", "date"], axis=1),
                   d[["away", "away_id", "date"]].set_axis(["n", "i", "date"], axis=1)])
    e = e[e.i.notna() & e.i.ne("") & e.i.ne("nan")].sort_values("date")
    name2id = dict(zip(e.n, e.i))
    for s in ("home", "away"):
        ids = d[s + "_id"].where(d[s + "_id"].notna() & d[s + "_id"].ne("") & d[s + "_id"].ne("nan"))
        mapped = d[s].map(name2id)
        d[s + "_key"] = np.where(ids.notna(), "e" + ids.astype(str), np.where(mapped.notna(), "e" + mapped.astype(str),
                                                                                 "n" + d[s].astype(str)))
        # Currie Cup provincial squads are not their franchise namesakes (ESPN may share ids): separate keys.
        d[s + "_key"] = d.lane + ":" + np.where(d.competition.eq("Currie Cup"), "cc:", "") + d[s + "_key"]
    d["day"] = pd.to_datetime(d.date).map(date.toordinal)
    d["margin"] = d.home_score - d.away_score
    d["total"] = d.home_score + d.away_score
    d = d.sort_values(["day", "kickoff_utc", "source_ref"], na_position="first").reset_index(drop=True)
    return d


# ------------------------------------------------------------------------------------------------------- rating engine
@dataclass
class Params:
    R: float = 110.0          # observation variance of one team's points (points^2)
    q: float = 0.020          # process variance per day for att and def
    q_break: float = 6.0      # extra variance after a gap of more than 60 days (new season)
    shrink_break: float = 0.80  # multiply att/def by this after a > 60 day gap (regression to the mean)
    P0: float = 30.0          # prior variance of a new team's att and def
    new_att: float = -1.5     # prior mean att of a team new to the data (relative to its competition mean)
    new_def: float = 1.5      # prior mean def (points conceded above the competition mean)
    k_mu: float = 0.020       # learning rate of the competition points-per-team level
    k_home: float = 0.010     # learning rate of the competition home edge
    mu0: float = 23.0
    home0: float = 4.0
    k_cross: float = 0.0      # learning rate of league offsets (club teams' domestic league strength) from cross games
    rho: float = 0.0          # unused (kept for parameter-file compatibility)
    k_th: float = 0.0         # learning rate of a team-specific home edge (travel, venue) on top of the competition edge
    th_shrink: float = 0.9    # season-break shrink of the team home edge


def run_ratings(d: pd.DataFrame, p: Params, return_state: bool = False):
    """Return arrays of pre-game expected home and away points (and features); optionally the final state."""
    n = len(d)
    hk, ak = d.home_key.to_numpy(), d.away_key.to_numpy()
    comp = (d.lane + "/" + d.competition).to_numpy()
    day = d.day.to_numpy()
    neutral = d.neutral.to_numpy().astype(bool)
    hs, as_ = d.home_score.to_numpy(float), d.away_score.to_numpy(float)
    att, dfn, Pa, Pd, last, ngames, form = {}, {}, {}, {}, {}, {}, {}
    mu, home, th = {}, {}, {}
    out = np.empty((n, 12))
    # group by day
    starts = np.r_[0, np.flatnonzero(np.diff(day)) + 1, n]
    for s0, s1 in zip(starts[:-1], starts[1:]):
        # predictions
        for i in range(s0, s1):
            c = comp[i]
            m = mu.setdefault(c, p.mu0)
            h = 0.0 if neutral[i] else home.setdefault(c, p.home0)
            for t in (hk[i], ak[i]):
                if t not in att:
                    att[t], dfn[t], Pa[t], Pd[t], last[t], ngames[t], form[t] = p.new_att, p.new_def, p.P0, p.P0, day[i], 0, 0.0
                gap = day[i] - last[t]
                if gap > 0:
                    if gap > 60:
                        th[t] = th.get(t, 0.0) * p.th_shrink
                        att[t] *= p.shrink_break
                        dfn[t] *= p.shrink_break
                        Pa[t] += p.q_break
                        Pd[t] += p.q_break
                    Pa[t] += p.q * gap
                    Pd[t] += p.q * gap
                    last[t] = day[i]  # variance inflation is applied once per elapsed gap
            a, b = hk[i], ak[i]
            if not neutral[i]:
                h += th.get(a, 0.0)
            eh = m + h / 2 + att[a] + dfn[b]
            ea = m - h / 2 + att[b] + dfn[a]
            out[i] = (eh, ea, Pa[a] + Pd[b], Pa[b] + Pd[a], ngames[a], ngames[b], form[a], form[b], m,
                      home.get(c, p.home0), 0, 0)
        # updates (results known the next day)
        for i in range(s0, s1):
            c = comp[i]
            a, b = hk[i], ak[i]
            eh, ea = out[i, 0], out[i, 1]
            rh, ra = hs[i] - eh, as_[i] - ea
            # home points: att[a] + dfn[b]
            S = Pa[a] + Pd[b] + p.R
            ga, gb = Pa[a] / S, Pd[b] / S
            att[a] += ga * rh
            dfn[b] += gb * rh
            Pa[a] *= 1 - ga
            Pd[b] *= 1 - gb
            S = Pa[b] + Pd[a] + p.R
            ga, gb = Pa[b] / S, Pd[a] / S
            att[b] += ga * ra
            dfn[a] += gb * ra
            Pa[b] *= 1 - ga
            Pd[a] *= 1 - gb
            mu[c] = mu[c] + p.k_mu * ((rh + ra) / 2)
            if not neutral[i]:
                home[c] = home[c] + p.k_home * (rh - ra)
                th[a] = th.get(a, 0.0) + p.k_th * (rh - ra)
            for t, r in ((a, rh - ra), (b, ra - rh)):
                ngames[t] += 1
                form[t] = 0.7 * form[t] + 0.3 * r
                last[t] = day[i] + 1
    if return_state:
        return out, dict(att=att, dfn=dfn, Pa=Pa, Pd=Pd, last=last, ngames=ngames, form=form, mu=mu, home=home, th=th)
    return out


# -------------------------------------------------------------------------------------------------- distributions
def key_weights(values: np.ndarray, mus: np.ndarray, sds: np.ndarray, lo: int, hi: int, shrink: float = 200.0, zq=None):
    """Ratio of observed integer frequencies to the smooth predicted mass, shrunk toward 1 (key numbers)."""
    grid = np.arange(lo, hi + 1)
    exp = np.zeros(len(grid))
    for k0 in range(0, len(mus), 4000):
        m, s = mus[k0:k0 + 4000, None], sds[k0:k0 + 4000, None]
        exp += (shape_cdf((grid + 0.5 - m) / s, zq) - shape_cdf((grid - 0.5 - m) / s, zq)).sum(0)
    obs = np.bincount(np.clip(values.astype(int) - lo, 0, len(grid) - 1), minlength=len(grid))[: len(grid)]
    lam = exp / (exp + shrink)                      # shrink each ratio toward 1 when few games are expected there
    w = lam * obs / np.maximum(exp, 1e-9) + (1 - lam)
    return grid, w


QPROBS = np.linspace(0.0025, 0.9975, 399)


def shape_cdf(z, zq=None):
    """CDF of the standardised residual: empirical quantiles (linear interpolation) with normal tails; normal if zq None."""
    if zq is None:
        return norm.cdf(z)
    zq = np.asarray(zq)
    out = np.interp(z, zq, QPROBS)
    lo, hi = z < zq[0], z > zq[-1]
    out = np.where(lo, norm.cdf(z - zq[0] + norm.ppf(QPROBS[0])), out)
    out = np.where(hi, norm.cdf(z - zq[-1] + norm.ppf(QPROBS[-1])), out)
    return out


def pmf(mu, sd, grid, w, zq=None):
    """Discrete pmf over the integer grid for each row: shape mass on [k-0.5, k+0.5] times key weight, renormalised."""
    m, s = np.asarray(mu)[:, None], np.asarray(sd)[:, None]
    p = shape_cdf((grid + 0.5 - m) / s, zq) - shape_cdf((grid - 0.5 - m) / s, zq)
    p = p * w
    return p / p.sum(1, keepdims=True)


def prob_over(pm, grid, line):
    """P(X > line), P(X == line) for each row (line may be per-row)."""
    line = np.broadcast_to(np.asarray(line, float), (pm.shape[0],))
    gt = (grid[None, :] > line[:, None] + 1e-9)
    eq = np.isclose(grid[None, :], line[:, None])
    return (pm * gt).sum(1), (pm * eq).sum(1)


# -------------------------------------------------------------------------------------- fitted predictive distribution
MGRID = np.arange(-120, 121)
TGRID = np.arange(0, 181)


def _var_design(pm, pt):
    return np.column_stack([np.ones_like(pm), np.clip(pt, 10, 120), np.clip(pm, -60, 60) ** 2])


def fit_dist(pm, pt, m, t, comp, shrink_n=300.0, key_shrink=200.0, use_keys=True, empirical_shape=False,
             shape_m=None, shape_t=None):
    """Fit spread models and key-number weights on (out-of-time) training predictions and outcomes."""
    rm2, rt2 = (m - pm) ** 2, (t - pt) ** 2
    A = _var_design(pm, pt)
    bm = np.linalg.lstsq(A, rm2, rcond=None)[0]
    bt = np.linalg.lstsq(A[:, :2], rt2, rcond=None)[0]
    vm = np.clip(A @ bm, 30, None)
    vt = np.clip(A[:, :2] @ bt, 30, None)
    cm, ct = {}, {}
    for c in np.unique(comp):
        k = comp == c
        n = k.sum()
        lam = n / (n + shrink_n)
        cm[c] = float(lam * rm2[k].mean() / vm[k].mean() + (1 - lam))
        ct[c] = float(lam * rt2[k].mean() / vt[k].mean() + (1 - lam))
    sm = np.sqrt(vm * np.array([cm[c] for c in comp]))
    st = np.sqrt(vt * np.array([ct[c] for c in comp]))
    zqm = zqt = None
    shape_m = shape_m or ("empirical" if empirical_shape else "normal")
    shape_t = shape_t or ("empirical" if empirical_shape else "normal")
    # quantiles of the standardised residual, jittered by U(-0.5, 0.5) to undo integer rounding;
    # "symmetric" pools z and -z (home/away residual symmetry), "empirical" keeps the observed skew
    rng = np.random.default_rng(0)
    zm = (m + rng.uniform(-0.5, 0.5, len(m)) - pm) / sm
    zt = (t + rng.uniform(-0.5, 0.5, len(t)) - pt) / st
    if shape_m == "symmetric":
        zqm = np.quantile(np.r_[zm, -zm], QPROBS)
    elif shape_m == "empirical":
        zqm = np.quantile(zm, QPROBS)
    if shape_t == "empirical":
        zqt = np.quantile(zt, QPROBS)
    elif shape_t == "symmetric":
        zqt = np.quantile(np.r_[zt, -zt], QPROBS)
    if use_keys:
        _, wm = key_weights(m, pm, sm, MGRID[0], MGRID[-1], key_shrink, zqm)
        _, wt = key_weights(t, pt, st, TGRID[0], TGRID[-1], key_shrink, zqt)
    else:
        wm, wt = np.ones(len(MGRID)), np.ones(len(TGRID))
    return dict(bm=bm.tolist(), bt=bt.tolist(), cm=cm, ct=ct, wm=wm.tolist(), wt=wt.tolist(),
                zqm=None if zqm is None else zqm.tolist(), zqt=None if zqt is None else zqt.tolist())


def sds(dist, pm, pt, comp):
    A = _var_design(np.asarray(pm, float), np.asarray(pt, float))
    vm = np.clip(A @ np.asarray(dist["bm"]), 30, None)
    vt = np.clip(A[:, :2] @ np.asarray(dist["bt"]), 30, None)
    sm = np.sqrt(vm * np.array([dist["cm"].get(c, 1.0) for c in comp]))
    st = np.sqrt(vt * np.array([dist["ct"].get(c, 1.0) for c in comp]))
    return sm, st


def pmfs(dist, pm, pt, comp):
    sm, st = sds(dist, pm, pt, comp)
    return (pmf(pm, sm, MGRID, np.asarray(dist["wm"]), dist.get("zqm")),
            pmf(np.clip(pt, 1, 170), st, TGRID, np.asarray(dist["wt"]), dist.get("zqt")))


# ------------------------------------------------------------------------------------ second stage (ridge on features)
def rest_days(d):
    day, hk, ak = d.day.to_numpy(), d.home_key.to_numpy(), d.away_key.to_numpy()
    last, rest = {}, np.zeros((len(d), 2))
    starts = np.r_[0, np.flatnonzero(np.diff(day)) + 1, len(d)]
    for s0, s1 in zip(starts[:-1], starts[1:]):
        for i in range(s0, s1):
            rest[i] = [min(day[i] - last.get(hk[i], day[i] - 60), 60), min(day[i] - last.get(ak[i], day[i] - 60), 60)]
        for i in range(s0, s1):
            last[hk[i]] = day[i]
            last[ak[i]] = day[i]
    return rest


def feature_blocks(d, om, ot, x, comps_list, rest=None):
    """Feature matrices for the margin (XM) and total (XT) ridge stages. om/ot: engine outputs; x: engine.design rows."""
    km, kt = om[:, 0] - om[:, 1], ot[:, 0] + ot[:, 1]
    rest = rest_days(d) if rest is None else rest
    comps = np.column_stack([(d.competition.to_numpy() == c).astype(float) for c in comps_list])
    month = pd.to_datetime(d.date).dt.month.to_numpy()
    F = np.column_stack([km, kt, om[:, 2:10], ot[:, 2:4], ot[:, 8], rest, rest[:, 0] - rest[:, 1],
                         d.neutral.to_numpy(float), comps, np.sin(month / 12 * 2 * np.pi), np.cos(month / 12 * 2 * np.pi)])
    X = np.column_stack([F, np.nan_to_num(x)])
    nl = np.column_stack([np.abs(km), km ** 2, np.abs(km) * kt / 50, np.minimum(np.abs(km), 30)])
    XT = np.column_stack([X, nl])
    XM = np.column_stack([XT, comps * kt[:, None], comps * km[:, None]])
    return XM, XT, km, kt


def ridge_fit(X, y, alpha):
    from sklearn.linear_model import Ridge
    mu, sd = X.mean(0), X.std(0) + 1e-9
    r = Ridge(alpha=alpha).fit((X - mu) / sd, y)
    return dict(mu=mu.tolist(), sd=sd.tolist(), coef=r.coef_.tolist(), b=float(r.intercept_))


def ridge_apply(m, X):
    return ((X - np.asarray(m["mu"])) / np.asarray(m["sd"])) @ np.asarray(m["coef"]) + m["b"]


def engines(d, P):
    om = run_ratings(d, Params(**P["engines"]["margin"]))
    ot = run_ratings(d, Params(**P["engines"]["total"]))
    return om, ot


def design_x(d):
    """The current approach's engine.design rows (used as extra features)."""
    import baseline as B
    from ml.sport_models import engine
    x, _, _ = engine.design("rugby_union", B.frame(d), B.FIELDS)
    return x


def predict_points(d, P, first_year=2010, last_year=2026):
    """Walk-forward point predictions: engines online; ridge stages refitted each 1 January on earlier 15s games."""
    om, ot = engines(d, P)
    x = design_x(d)
    XM, XT, km, kt = feature_blocks(d, om, ot, x, P["comps"])
    y = d.date.str[:4].astype(int).to_numpy()
    known = d.day.to_numpy() + 1
    lane = d.lane.eq("15s").to_numpy()
    m, t = d.margin.to_numpy(float), d.total.to_numpy(float)
    pm, pt = km.copy(), kt.copy()          # 7s lane and years before the first refit: engines only
    for yr in range(first_year, last_year + 1):
        start = date(yr, 1, 1).toordinal()
        tr = lane & (known <= start) & (y >= P["train_from"])
        te = lane & (y == yr)
        if tr.sum() < 1000 or not te.any():
            continue
        pm[te] = ridge_apply(ridge_fit(XM[tr], m[tr], P["alpha_m"]), XM[te])
        pt[te] = ridge_apply(ridge_fit(XT[tr], t[tr], P["alpha_t"]), XT[te])
    return pm, pt, dict(km=km, kt=kt)


# ------------------------------------------------------------------------------------------- single-game prediction
def engine_row(st, p: Params, hk, ak, comp, day, neutral):
    """The 12 engine outputs run_ratings would give for one new game after the state `st` (no mutation)."""
    def team(t):
        if t not in st["att"]:
            return p.new_att, p.new_def, p.P0, p.P0, 0, 0.0, 0.0
        a, d_, Pa, Pd = st["att"][t], st["dfn"][t], st["Pa"][t], st["Pd"][t]
        th = st["th"].get(t, 0.0)
        gap = day - st["last"][t]
        if gap > 0:
            if gap > 60:
                th *= p.th_shrink
                a, d_, Pa, Pd = a * p.shrink_break, d_ * p.shrink_break, Pa + p.q_break, Pd + p.q_break
            Pa, Pd = Pa + p.q * gap, Pd + p.q * gap
        return a, d_, Pa, Pd, st["ngames"][t], st["form"][t], th
    m = st["mu"].get(comp, p.mu0)
    h0 = 0.0 if neutral else st["home"].get(comp, p.home0)
    A, Bt = team(hk), team(ak)
    h = h0 + (0.0 if neutral else A[6])
    eh = m + h / 2 + A[0] + Bt[1]
    ea = m - h / 2 + Bt[0] + A[1]
    return np.array([eh, ea, A[2] + Bt[3], Bt[2] + A[3], A[4], Bt[4], A[5], Bt[5], m,
                     st["home"].get(comp, p.home0), 0, 0], float)


def fit_final(d, P, through, pm_wf=None, pt_wf=None):
    """Final fit on every game in d (all dated before `through`): engine states, design state, ridge stages, and the
    distribution fitted on walk-forward (out-of-time) predictions of those same games."""
    import copy
    import baseline as B
    P = copy.deepcopy(P)
    if pm_wf is None:
        last_year = int(str(through)[:4])
        pm_wf, pt_wf, _ = predict_points(d, P, last_year=last_year)
        # games of the as-of year after 1 January were predicted by the 1 January refit: still out of time
    from ml.sport_models import engine
    om, so = run_ratings(d, Params(**P["engines"]["margin"]), return_state=True)
    ot, sto = run_ratings(d, Params(**P["engines"]["total"]), return_state=True)
    x, _, dstate = engine.design("rugby_union", B.frame(d), B.FIELDS)
    XM, XT, km, kt = feature_blocks(d, om, ot, x, P["comps"])
    y = d.date.str[:4].astype(int).to_numpy()
    lane = d.lane.eq("15s").to_numpy()
    tr = lane & (y >= P["train_from"])
    m, t = d.margin.to_numpy(float), d.total.to_numpy(float)
    P["ridge_m"] = ridge_fit(XM[tr], m[tr], P["alpha_m"])
    P["ridge_t"] = ridge_fit(XT[tr], t[tr], P["alpha_t"])
    comp = (d.lane + "/" + d.competition).to_numpy()
    ok = (y >= 2010) & np.isfinite(pm_wf) & np.isfinite(pt_wf)
    P["dist"] = fit_dist(pm_wf[ok], pt_wf[ok], m[ok], t[ok], comp[ok])
    P["through"] = through
    last = {}
    for k, dd in zip(np.r_[d.home_key.to_numpy(), d.away_key.to_numpy()], np.r_[d.day.to_numpy(), d.day.to_numpy()]):
        last[k] = max(last.get(k, 0), int(dd))
    teams = {}
    for side in ("home", "away"):
        for k, n, c, dd in zip(d[side + "_key"], d[side], d.competition, d.day):
            v = teams.setdefault(k, {"name": n, "comps": {}, "last": 0})
            if dd >= v["last"]:
                v["name"], v["last"] = n, int(dd)
            v["comps"][c] = max(v["comps"].get(c, 0), int(dd))
    state = dict(as_of=through, engines=dict(margin=so, total=sto), design=dstate, last_played=last, teams=teams)
    return P, state
