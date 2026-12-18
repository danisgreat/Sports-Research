"""Baseball features + models.

Main model ("PRS"): an online log-linear run-scoring rating system per competition
    log E[runs of batting team X vs fielding team Y] = mu_c + hfa_c*home + off_X + def_Y + w*sp_(Y's starter)
                                                       + park_P + log(scheduled innings / 9)
updated after each game day with relative Poisson residuals (results known from date + 1 day). Starter
ratings use the starter's own line where the source has it (MLB Retrosheet, KBO play-by-play) and the team's runs
allowed in his starts otherwise. Unknown starter -> the mean rating of the team's last five starters.

Score distribution: regulation runs per team ~ negative binomial (size r_c) with a shared game-level gamma factor
(variance s2_c) for the home/away correlation; regulation ties go to extra innings (empirical extras archive per
competition, leagues with ties keep a fitted share as ties). Optional stage 2: HistGradientBoosting (Poisson loss)
on rating components + starter/bullpen/rest features, refitted each 1 January.

Baseline ("current approach"): replica of ml/sport_models/engine.py for baseball (rolling window-35 team histories
of runs for/against/margin/abs margin/win/shutout/6+ runs/one-run games + Elo-style rating, ridge alpha=120 on
standardised features for margin and total, refitted each 1 January, archive-weighted empirical distribution).
"""

from __future__ import annotations

import math
from collections import defaultdict, deque
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy import stats
from scipy.special import expit, gammaln

GRID = 41  # runs 0..40

DEFAULT = dict(
    k_off=0.0045, k_def=0.0045, k_sp=0.020, k_park=0.0015, k_mu=0.0015, k_hfa=0.0004,
    rho=0.70, rho_sp=0.80, w_sp=1.0, sp_a=0.5, sp_b=0.3, prior_hfa=0.03,
)
TIE_LEAGUES = {"NPB", "KBO", "CPBL"}
NO_LINE_HOME_WIN_EXPOSURE = 1 - 0.82 / 9  # home wins without a line score: bottom of the 9th usually not batted
WALKOFF = np.array([0.0, 0.883, 0.069, 0.034, 0.014])  # final margin of walk-off wins (Retrosheet 2022-2025)


def day_index(dates):
    return pd.to_datetime(dates).map(pd.Timestamp.toordinal).to_numpy()


@dataclass
class CompState:
    mu: float = math.log(4.4)
    hfa: float = 0.03
    off: dict = field(default_factory=lambda: defaultdict(float))
    dfn: dict = field(default_factory=lambda: defaultdict(float))
    sp: dict = field(default_factory=lambda: defaultdict(float))
    sp_n: dict = field(default_factory=lambda: defaultdict(int))
    sp_last: dict = field(default_factory=dict)
    park: dict = field(default_factory=lambda: defaultdict(float))
    season: dict = field(default_factory=dict)  # team -> last season seen
    sp_season: dict = field(default_factory=dict)
    rotation: dict = field(default_factory=lambda: defaultdict(lambda: deque(maxlen=5)))
    last_day: dict = field(default_factory=dict)
    recent: dict = field(default_factory=lambda: defaultdict(lambda: deque(maxlen=10)))
    pen: dict = field(default_factory=lambda: defaultdict(float))  # bullpen runs-allowed residual (decayed)
    fip: float = 0.3
    n: int = 0


def expected_sp(cs: CompState, team):
    rot = cs.rotation.get(team)
    if not rot:
        return 0.0
    return float(np.mean([cs.sp.get(p, 0.0) for p in rot]))


def run_ratings(d: pd.DataFrame, st: pd.DataFrame | None, prm: dict | None = None, collect=True, states=None):
    """Walk through games in date order. Returns (features DataFrame aligned with d, states)."""
    p = {**DEFAULT, **(prm or {})}
    states = states if states is not None else {}
    lines = {}
    if st is not None and len(st):
        for g, side, r, outs, bf, k, bb, hr in st[["gid", "side", "r", "outs", "bf", "k", "bb", "hr"]].itertuples(index=False):
            lines[(g, side)] = (r, outs, bf, k, bb, hr)
    comp = d.comp.to_numpy()
    home = d.home.to_numpy()
    away = d.away.to_numpy()
    hsp = d.home_sp.to_numpy()
    asp = d.away_sp.to_numpy()
    park = d.park.to_numpy()
    season = d.season.to_numpy()
    regular = (d.stage.to_numpy() == "REG") if "stage" in d else np.ones(len(d), bool)
    neutral = d.neutral.to_numpy().astype(bool)
    sched = d.sched_inn.to_numpy().astype(float)
    gid = d.gid.to_numpy()
    reg_h = d.reg_h.to_numpy(float) if "reg_h" in d else np.full(len(d), np.nan)
    reg_a = d.reg_a.to_numpy(float) if "reg_a" in d else np.full(len(d), np.nan)
    hs = d.hs.to_numpy(float)
    as_ = d.as_.to_numpy(float)
    # Exposure: share of the scheduled innings each side batted (home skips the last half-inning when ahead).
    hb = d.h_bat.to_numpy(float) if "h_bat" in d else np.full(len(d), np.nan)
    ab = d.a_bat.to_numpy(float) if "a_bat" in d else np.full(len(d), np.nan)
    exp_h = np.where(np.isfinite(hb), np.clip(hb / sched, 0.3, 1.0), np.where(hs > as_, NO_LINE_HOME_WIN_EXPOSURE, 1.0))
    exp_a = np.where(np.isfinite(ab), np.clip(ab / sched, 0.3, 1.0), 1.0)
    day = day_index(d.date)
    n = len(d)
    F = {k: np.zeros(n) for k in (
        "eta_h", "eta_a", "mu", "hfa", "off_h", "def_h", "off_a", "def_a", "sp_h", "sp_a", "park",
        "sp_known_h", "sp_known_a", "spn_h", "spn_a", "sprest_h", "sprest_a", "rest_h", "rest_a",
        "form_h", "form_a", "pen_h", "pen_a", "esp_h", "esp_a", "n_h", "n_a")} if collect else None
    order = np.argsort(day, kind="stable")
    i = 0
    rho, rho_sp = p["rho"], p["rho_sp"]
    while i < n:
        j = i
        while j < n and day[order[j]] == day[order[i]]:
            j += 1
        idx = order[i:j]
        pend = []
        for t in idx:
            c = comp[t]
            cs = states.get(c)
            if cs is None:
                cs = states[c] = CompState(hfa=p["prior_hfa"])
            for team in (home[t], away[t]):
                if cs.season.get(team) != season[t]:
                    if team in cs.season:
                        cs.off[team] *= rho
                        cs.dfn[team] *= rho
                        cs.pen[team] *= rho
                    cs.season[team] = season[t]
            for sp in (hsp[t], asp[t]):
                if sp and cs.sp_season.get(sp) != season[t]:
                    if sp in cs.sp_season:
                        cs.sp[sp] *= rho_sp
                    cs.sp_season[sp] = season[t]
            sh = cs.sp.get(hsp[t], 0.0) if hsp[t] else expected_sp(cs, home[t])
            sa = cs.sp.get(asp[t], 0.0) if asp[t] else expected_sp(cs, away[t])
            ha = 0.0 if neutral[t] else cs.hfa
            pk = 0.0 if neutral[t] else cs.park.get(park[t], 0.0)
            lsch = math.log(sched[t] / 9.0)
            eta_h = cs.mu + ha + cs.off[home[t]] + cs.dfn[away[t]] + p["w_sp"] * sa + pk + lsch
            eta_a = cs.mu + cs.off[away[t]] + cs.dfn[home[t]] + p["w_sp"] * sh + pk + lsch
            if collect:
                F["eta_h"][t], F["eta_a"][t] = eta_h, eta_a
                F["mu"][t], F["hfa"][t], F["park"][t] = cs.mu, ha, pk
                F["off_h"][t], F["def_h"][t] = cs.off[home[t]], cs.dfn[home[t]]
                F["off_a"][t], F["def_a"][t] = cs.off[away[t]], cs.dfn[away[t]]
                F["sp_h"][t], F["sp_a"][t] = sh, sa
                F["esp_h"][t], F["esp_a"][t] = expected_sp(cs, home[t]), expected_sp(cs, away[t])
                F["sp_known_h"][t], F["sp_known_a"][t] = float(bool(hsp[t])), float(bool(asp[t]))
                F["spn_h"][t] = cs.sp_n.get(hsp[t], 0) if hsp[t] else -1
                F["spn_a"][t] = cs.sp_n.get(asp[t], 0) if asp[t] else -1
                F["sprest_h"][t] = min(30, day[t] - cs.sp_last.get(hsp[t], day[t] - 30)) if hsp[t] else -1
                F["sprest_a"][t] = min(30, day[t] - cs.sp_last.get(asp[t], day[t] - 30)) if asp[t] else -1
                F["rest_h"][t] = min(10, day[t] - cs.last_day.get(home[t], day[t] - 10))
                F["rest_a"][t] = min(10, day[t] - cs.last_day.get(away[t], day[t] - 10))
                rh, ra = cs.recent.get(home[t]), cs.recent.get(away[t])
                F["form_h"][t] = np.mean(rh) if rh else 0.0
                F["form_a"][t] = np.mean(ra) if ra else 0.0
                F["pen_h"][t], F["pen_a"][t] = cs.pen.get(home[t], 0.0), cs.pen.get(away[t], 0.0)
                F["n_h"][t] = cs.sp_n.get("team:" + home[t], 0)
                F["n_a"][t] = cs.sp_n.get("team:" + away[t], 0)
            pend.append((t, cs, eta_h, eta_a, sh, sa))
        for t, cs, eta_h, eta_a, sh, sa in pend:
            # Regulation runs where the line score is known; otherwise the final score.
            if np.isfinite(reg_h[t]) and np.isfinite(reg_a[t]):
                yh, ya = reg_h[t], reg_a[t]
            else:
                yh, ya = hs[t], as_[t]
            # Poisson score with exposure, scaled by the full-game mean (not by mean x exposure: the home side's
            # exposure depends on the score, and a ratio residual would then be biased upward).
            lh, la = math.exp(eta_h), math.exp(eta_a)
            gh = max(-1.0, min(2.5, (yh - lh * exp_h[t]) / lh))
            ga = max(-1.0, min(2.5, (ya - la * exp_a[t]) / la))
            cs.off[home[t]] += p["k_off"] * gh
            cs.off[away[t]] += p["k_off"] * ga
            cs.dfn[away[t]] += p["k_def"] * gh
            cs.dfn[home[t]] += p["k_def"] * ga
            if regular[t]:  # league scoring level from regular-season games only
                cs.mu += p["k_mu"] * (gh + ga) / 2
            if not neutral[t]:
                cs.hfa += p["k_hfa"] * (gh - ga) / 2
                cs.park[park[t]] += p["k_park"] * (gh + ga) / 2
            for side, sp, g_team, lam, team in (("home", hsp[t], ga, la, home[t]), ("away", asp[t], gh, lh, away[t])):
                cs.recent[team].append(((yh - lh * exp_h[t]) if side == "home" else (ya - la * exp_a[t])) - g_team * lam)
                cs.sp_n["team:" + team] = cs.sp_n.get("team:" + team, 0) + 1
                cs.last_day[team] = day[t]
                if not sp:
                    continue
                ln = lines.get((gid[t], side))
                if ln is not None and ln[1] + ln[2] > 0:
                    r, outs, bf, k, bb, hr = ln
                    allowed = ya if side == "home" else yh
                    g_line = (r - lam * outs / 27.0) / lam
                    raw = 13 * hr + 3 * bb - 2 * k
                    cs.fip = 0.999 * cs.fip + 0.001 * (raw / max(outs, 1))
                    g_fip = (raw - cs.fip * outs) / 9.0 / lam
                    g_sp = p["sp_a"] * g_line + p["sp_b"] * g_fip + (1 - p["sp_a"] - p["sp_b"]) * g_team
                    rel = 27.0 - outs
                    if rel > 0:
                        pen_g = (allowed - r - lam * rel / 27.0) / lam
                        cs.pen[team] = 0.97 * cs.pen[team] + 0.03 * max(-1.0, min(2.0, pen_g))
                else:
                    g_sp = g_team
                cs.sp[sp] += p["k_sp"] * max(-1.0, min(2.5, g_sp))
                cs.sp_n[sp] = cs.sp_n.get(sp, 0) + 1
                cs.sp_last[sp] = day[t]
                if regular[t]:  # expected starter = recent regular-season rotation
                    cs.rotation[team].append(sp)
        i = j
    return (pd.DataFrame(F, index=d.index) if collect else None), states


# ----------------------------------------------------------------------------------------------- distributions

def nb_pmf(mean, size, kmax=GRID):
    """NB pmf on 0..kmax-1 for an array of means (broadcast); size=np.inf -> Poisson."""
    k = np.arange(kmax)
    mean = np.asarray(mean, float)[..., None]
    if np.ndim(size):
        size = np.asarray(size, float)[..., None]
        pr = size / (size + mean)
        logp = gammaln(k + size) - gammaln(size) - gammaln(k + 1) + size * np.log(pr) + k * np.log1p(-pr)
        return np.exp(logp)
    if not np.isfinite(size):
        logp = k * np.log(mean) - mean - gammaln(k + 1)
    else:
        pr = size / (size + mean)
        logp = gammaln(k + size) - gammaln(size) - gammaln(k + 1) + size * np.log(pr) + k * np.log1p(-pr)
    return np.exp(logp)


def gamma_nodes(s2, m=7):
    if s2 <= 0:
        return np.array([1.0])
    a = 1.0 / s2
    q = (np.arange(m) + 0.5) / m
    x = stats.gamma.ppf(q, a, scale=1.0 / a)
    return x / x.mean()


@dataclass
class DistParams:
    size: float = 6.0
    s2: float = 0.02
    tie_keep: float = 0.0  # share of regulation ties that stay ties (leagues with ties)
    x_home: float = 0.52  # base P(home wins in extras)
    x_beta: float = 0.9  # extras win prob slope on log(lam_h/lam_a)
    extras: np.ndarray = None  # pmf over (winner extra runs, loser extra runs) 0..9 x 0..9
    w_margin: np.ndarray = None  # calibration weights on final margin -MW..MW (fitted on earlier seasons)
    w_total: np.ndarray = None  # calibration weights on final total 0..TW


def default_extras():
    e = np.zeros((10, 10))
    e[1, 0], e[2, 0], e[3, 0], e[2, 1], e[3, 1], e[4, 1] = 0.55, 0.13, 0.05, 0.12, 0.04, 0.02
    e[1, 1], e[3, 2], e[4, 0], e[2, 2] = 0.04, 0.02, 0.01, 0.02
    return e / e.sum()


MW, TW = 15, 30


def apply_calibration(J, dp):
    """Reweight the joint pmf so earlier seasons' average final-margin and total frequencies are matched."""
    if dp.w_margin is None and dp.w_total is None:
        return J
    k = np.arange(GRID)
    marg = np.clip(k[:, None] - k[None, :], -MW, MW) + MW
    tot = np.clip(k[:, None] + k[None, :], 0, TW)
    if dp.w_margin is not None:
        J = J * np.asarray(dp.w_margin)[marg][None]
        J /= J.sum(axis=(1, 2), keepdims=True)
    if dp.w_total is not None:
        J = J * np.asarray(dp.w_total)[tot][None]
        J /= J.sum(axis=(1, 2), keepdims=True)
    return J


MARGIN_BINS = np.array([-MW - 1, -6, -4, -3, -2, -1, 0, 1, 2, 3, 4, 6, MW + 1])  # bin edges (left-closed)


def fit_calibration(J, margin, total, c=0.002, lo=0.75, hi=1.33):
    """Ratios of observed to predicted final-margin and total frequencies on coarse bins (two IPF passes).

    Margin bins: <=-6, -5..-4, -3, -2, -1, 0, 1, 2, 3, 4..5, >=6. Total bins: deciles of the observed totals."""
    k = np.arange(GRID)
    marg = np.clip(k[:, None] - k[None, :], -MW, MW)
    tot = np.clip(k[:, None] + k[None, :], 0, TW)
    mbin = np.searchsorted(MARGIN_BINS, marg, side="right") - 1
    tedges = np.unique(np.quantile(np.clip(total, 0, TW), np.linspace(0, 1, 9)[1:-1]).round())
    tbin = np.searchsorted(tedges, tot, side="right")
    nm, nt = len(MARGIN_BINS) - 1, len(tedges) + 1
    em = np.bincount(np.searchsorted(MARGIN_BINS, np.clip(margin, -MW, MW), side="right") - 1, minlength=nm) / len(margin)
    et = np.bincount(np.searchsorted(tedges, np.clip(total, 0, TW), side="right"), minlength=nt) / len(total)
    wm, wt = np.ones(nm), np.ones(nt)
    P = J.mean(axis=0)
    for _ in range(3):
        Q = P * wm[mbin] * wt[tbin]
        Q /= Q.sum()
        pm = np.bincount(mbin.ravel(), weights=Q.ravel(), minlength=nm)
        wm = np.clip(wm * (em + c) / (pm + c), lo, hi)
        Q = P * wm[mbin] * wt[tbin]
        Q /= Q.sum()
        pt = np.bincount(tbin.ravel(), weights=Q.ravel(), minlength=nt)
        wt = np.clip(wt * (et + c) / (pt + c), lo, hi)
    # expand to per-value weight vectors (margin -MW..MW, total 0..TW)
    wmv = wm[np.searchsorted(MARGIN_BINS, np.arange(-MW, MW + 1), side="right") - 1]
    wtv = wt[np.searchsorted(tedges, np.arange(TW + 1), side="right")]
    return wmv, wtv


def walkoff_matrix(kmax=16):
    """W[e, w]: final walk-off margin w when the deciding half-inning would have produced an excess e."""
    W = np.zeros((kmax, kmax))
    for e in range(1, kmax):
        for w in range(1, e):
            W[e, w] = WALKOFF[w] if w < len(WALKOFF) else 0.0
        W[e, e] = 1.0 - W[e, :e].sum()
    return W


def joint_final(lh, la, dp: DistParams, sched=None):
    """Final-score joint pmf [n, GRID, GRID] (home, away) for arrays of full-regulation means.

    The home team does not bat in the last scheduled half-inning when ahead and stops scoring once it takes the
    lead in its last half-inning (walk-off margins from Retrosheet). Regulation ties go to extra innings
    (empirical extras table) or stay ties (tie_keep, leagues with ties)."""
    lh, la = np.asarray(lh, float), np.asarray(la, float)
    n = len(lh)
    S = np.full(n, 9.0) if sched is None else np.asarray(sched, float)
    f = (S - 1) / S
    size = dp.size if np.isfinite(dp.size) else 1e6
    K = 16
    W = walkoff_matrix(K)
    nodes = gamma_nodes(dp.s2)
    J = np.zeros((n, GRID, GRID))
    tie = np.zeros((n, GRID))
    tri = np.tril(np.ones((GRID, GRID), bool), -1)  # i > j : home already ahead after the top of the last inning
    for g in nodes:
        P8 = nb_pmf(lh * f * g, size * f)  # home runs in the first S-1 innings
        Q = nb_pmf(lh * (1 - f) * g, size * (1 - f), K)  # home runs in its last half-inning
        PA = nb_pmf(la * g, size)  # away runs over S innings
        J8 = P8[:, :, None] * PA[:, None, :]
        J += np.where(tri, J8, 0.0)
        for j in range(GRID):
            col = J8[:, : j + 1, j]  # home trailing or level: H8 = i <= j
            conv = np.zeros((n, j + 1 + K))
            for k in range(K):
                conv[:, k: k + j + 1] += col * Q[:, k: k + 1]
            J[:, :j, j] += conv[:, :j]
            tie[:, j] += conv[:, j]
            exc = conv[:, j + 1: j + K]  # excess e = 1..K-1
            margin = exc @ W[1:K, :]  # final walk-off margin pmf
            for w in range(1, K):
                if j + w < GRID:
                    J[:, j + w, j] += margin[:, w]
    J /= len(nodes)
    tie /= len(nodes)
    J[:, np.arange(GRID), np.arange(GRID)] += tie * dp.tie_keep
    move = tie * (1 - dp.tie_keep)
    px = expit(np.log(dp.x_home / (1 - dp.x_home)) + dp.x_beta * np.log(lh / la))
    E = dp.extras if dp.extras is not None else default_extras()
    for w in range(E.shape[0]):
        for l in range(E.shape[1]):
            if E[w, l] <= 0:
                continue
            for t in range(GRID - w):
                if t + l >= GRID:
                    continue
                m = move[:, t] * E[w, l]
                J[:, t + w, t + l] += m * px
                J[:, t + l, t + w] += m * (1 - px)
    J = J / J.sum(axis=(1, 2), keepdims=True)
    return apply_calibration(J, dp)


def summarize(J, margins=(-2.5, -1.5, 1.5, 2.5), totals=None):
    """Return dict of arrays: p_home_win, p_tie, P(margin>k) for k list, P(total>k), mean margin/total."""
    n = J.shape[0]
    k = np.arange(GRID)
    marg = k[:, None] - k[None, :]
    tot = k[:, None] + k[None, :]
    out = {
        "p_home": (J * (marg > 0)).sum(axis=(1, 2)),
        "p_tie": (J * (marg == 0)).sum(axis=(1, 2)),
        "mean_margin": (J * marg).sum(axis=(1, 2)),
        "mean_total": (J * tot).sum(axis=(1, 2)),
    }
    for m in margins:
        out[f"m>{m}"] = (J * (marg > m)).sum(axis=(1, 2))
    for t in totals or []:
        out[f"t>{t}"] = (J * (tot > t)).sum(axis=(1, 2))
        if float(t).is_integer():
            out[f"t={t}"] = (J * (tot == t)).sum(axis=(1, 2))
    return out


def fit_dist(lh, la, yh, ya, tie_league=False, prior=None):
    """Grid-fit size and s2 by regulation log-likelihood (no extras), tie_keep by moments."""
    yh = np.clip(np.asarray(yh, int), 0, GRID - 1)
    ya = np.clip(np.asarray(ya, int), 0, GRID - 1)
    best = None
    rng = np.random.default_rng(0)
    if len(lh) > 3000:
        s = rng.choice(len(lh), 3000, replace=False)
        lh, la, yh, ya = lh[s], la[s], yh[s], ya[s]
    for size in (2.0, 2.5, 3.0, 3.5, 4.0, 5.0, 6.5, 9.0, 15.0, np.inf):
        for s2 in (0.0, 0.015, 0.03, 0.06):
            nodes = gamma_nodes(s2)
            L = np.zeros(len(lh))
            for g in nodes:
                L += nb_pmf(lh * g, size)[np.arange(len(lh)), yh] * nb_pmf(la * g, size)[np.arange(len(la)), ya]
            ll = np.log(L / len(nodes) + 1e-300).mean()
            if best is None or ll > best[0]:
                best = (ll, size, s2)
    return best[1], best[2]


# ----------------------------------------------------------------------------------------------- baseline replica

def baseline_features(d: pd.DataFrame, window=35):
    """Replica of ml/sport_models/engine.py design() for baseball (team histories, Elo-style rating)."""
    import heapq

    def blank(k):
        return {"n": 0, "last": 0, "rating": 0.0, "history": [None] * k, "recent": []}

    def advance(team, values, dday, win, inc):
        team["n"] += 1
        team["last"] = dday
        team["recent"] = team["recent"][-12:] + [dday]
        team["rating"] += inc
        for i, x in enumerate(values):
            old = team["history"][i]
            team["history"][i] = float(x if old is None else old + (x - old) / min(win, team["n"]))

    def side(t, dday):
        age = dday - t["last"] if t["last"] else 30
        decay = 0.5 ** (max(age - 45, 0) / 220)
        return [t["rating"] * decay, t["rating"] * decay, math.log1p(min(100, t["n"])), math.log1p(min(age, 30)),
                sum(dday - x <= 7 for x in t["recent"]), float(age > 45),
                *[np.nan if v is None else v for v in t["history"]]]

    teams, groups = {}, {}
    pending, X, ok = [], [], []
    day = day_index(d.date)
    hs, as_ = d.hs.to_numpy(float), d.as_.to_numpy(float)
    neutral = d.neutral.to_numpy().astype(bool)

    def flush(upto):
        while pending and pending[0][0] <= upto:
            _, i, lg, a, b = heapq.heappop(pending)
            pf, pa = hs[i], as_[i]
            y = 1.0 if pf > pa else (0.0 if pf < pa else 0.5)
            da = [float(pf == 0), float(pf >= 6), float(abs(pf - pa) == 1)]
            db = [float(pa == 0), float(pa >= 6), float(abs(pf - pa) == 1)]
            ch = 0.20 * (y - expit(a["rating"] - b["rating"] + (0.0 if neutral[i] else 0.22)))
            advance(a, [pf, pa, pf - pa, abs(pf - pa), y, *da, *db], day[i], window, ch)
            advance(b, [pa, pf, pa - pf, abs(pf - pa), 1 - y, *db, *da], day[i], window, -ch)
            advance(lg, [pf - pa, pf + pa], day[i], 200, 0.0)

    order = np.argsort(day, kind="stable")
    rows = [None] * len(d)
    comp, home, away = d.comp.to_numpy(), d.home.to_numpy(), d.away.to_numpy()
    for i in order:
        flush(day[i] - 1)  # results known from the next day
        pool = teams.setdefault(comp[i], {})
        a = pool.setdefault(home[i], blank(11))
        b = pool.setdefault(away[i], blank(11))
        lg = groups.setdefault(comp[i], blank(2))
        L, R = side(a, day[i]), side(b, day[i])
        rows[i] = [float(not neutral[i]), *[np.nan if v is None else v for v in lg["history"]], abs(L[0] - R[0]),
                   *[v - w for v, w in zip(L, R)], *[v + w for v, w in zip(L, R)]]
        ok.append((i, lg["n"] >= 50 and min(a["n"], b["n"]) >= 4))
        heapq.heappush(pending, (day[i], int(i), lg, a, b))
    valid = np.zeros(len(d), bool)
    for i, v in ok:
        valid[i] = v
    return np.asarray(rows, float), valid


def ridge_fit(x, y, w=None, alpha=120.0):
    from sklearn.linear_model import Ridge
    w = np.ones(len(x)) if w is None else w
    mask = np.isfinite(x)
    cnt = np.maximum(1e-9, w @ mask)
    mean = w @ np.where(mask, x, 0) / cnt
    scale = np.sqrt(w @ np.where(mask, (x - mean) ** 2, 0) / cnt)
    scale[scale < 1e-6] = 1
    z = np.nan_to_num((x - mean) / scale).clip(-5, 5)
    reg = Ridge(alpha=alpha).fit(z, y, sample_weight=w)
    return {"avg": mean, "scale": scale, "coef": reg.coef_, "offset": reg.intercept_}


def ridge_predict(m, x):
    z = np.nan_to_num((x - m["avg"]) / m["scale"]).clip(-5, 5)
    return z @ np.asarray(m["coef"]).T + m["offset"]


def archive_weights(archive_pred, query, archive_actual):
    """engine.distribution(): kernel weights over an earlier archive of (pred margin, pred total)."""
    scale = np.maximum(archive_pred.std(axis=0), 0.12 * archive_actual.std(axis=0)).clip(0.15)
    dist = (((archive_pred[None, :, :] - query[:, None, :]) / scale) ** 2).sum(axis=2)
    k = min(39, dist.shape[1] - 1)
    width = np.maximum(0.22, np.partition(dist, k, axis=1)[:, k])
    w = np.exp(-0.5 * (dist - dist.min(axis=1, keepdims=True)) / width[:, None])
    w = 0.95 * w / w.sum(axis=1, keepdims=True) + 0.05 / dist.shape[1]
    return w


# ----------------------------------------------------------------------------------------------- stage 2 (GBM)

S2_COLS = ["eta", "off_bat", "def_fld", "sp_fld", "esp_fld", "sp_known", "spn_fld", "sprest_fld", "pen_fld",
           "pen_bat", "park", "home", "rest_bat", "rest_fld", "form_bat", "form_fld", "mu", "lsched", "month",
           "comp_code", "sp_bat", "def_bat", "off_fld"]


def side_rows(d: pd.DataFrame, F: pd.DataFrame, comp_codes: dict):
    """Two rows per game: home batting, away batting. Returns X (2n x k) aligned [home..., away...]."""
    n = len(d)
    month = pd.to_datetime(d.date).dt.month.to_numpy()
    cc = d.comp.map(comp_codes).fillna(-1).to_numpy()
    lsched = np.log(d.sched_inn.to_numpy() / 9.0)
    neutral = d.neutral.to_numpy().astype(float)

    def block(b, f, home_flag):
        return np.column_stack([
            F["eta_" + b], F["off_" + b], F["def_" + f], F["sp_" + f], F["esp_" + f], F["sp_known_" + f],
            np.minimum(F["spn_" + f], 60), F["sprest_" + f], F["pen_" + f], F["pen_" + b], F["park"],
            home_flag, F["rest_" + b], F["rest_" + f], F["form_" + b], F["form_" + f], F["mu"], lsched, month, cc,
            F["sp_" + b], F["def_" + b], F["off_" + f]])

    return np.vstack([block("h", "a", 1 - neutral), block("a", "h", np.zeros(n))])


def gbm_fit(X, y, w=None, seed=0):
    from sklearn.ensemble import HistGradientBoostingRegressor
    m = HistGradientBoostingRegressor(loss="poisson", learning_rate=0.05, max_iter=250, max_leaf_nodes=31,
                                      min_samples_leaf=200, l2_regularization=1.0, random_state=seed,
                                      categorical_features=[S2_COLS.index("comp_code")])
    m.fit(X, y, sample_weight=w)
    return m
