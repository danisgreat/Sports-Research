"""Rugby league margin/total model: online team ratings (strength for margin, pace for total) with tier offsets,
an optional stacked ridge layer, and a discrete ("lumpy") score-difference / total distribution.

Every prediction for a game uses only results of games dated at least one day earlier (state is updated in whole-day
batches after all of that day's games are predicted). Hyper-parameters and distribution settings are chosen by
walk-forward selection on earlier years only (validate.py).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

# ------------------------------------------------------------------ competition grouping
# "group" sets the league level (mean points, home edge); "tier" is a team's league for cross-league games.
EXCLUDE_ROUND = re.compile(r"world club|tour\b|world cup|warm-?up|exhibition|nines|test", re.I)
CUP_ROUND = re.compile(r"^(challenge cup|national league cup|league 1 cup|1895|championship cup|ipro|"
                       r"northern rail cup|lb cup|cup -)", re.I)


def comp_group(pool: str, comp: str, rnd: str = "") -> str | None:
    n = comp.lower()
    rnd = "" if not isinstance(rnd, str) else rnd
    if EXCLUDE_ROUND.search(rnd) and pool not in ("INTL", "W_INTL"):
        return None
    if pool == "UK" and CUP_ROUND.search(rnd):
        return "UK_CUP"
    if pool == "UK":
        if re.search(r"challenge cup|1895|national league cup|league cup|magic|qualifiers", n):
            return "UK_CUP" if "magic" not in n else "SL"
        if re.search(r"super league|super 8", n):
            return "SL"
        if re.search(r"league 1|league one|national league two|second division|championship 1", n):
            return "L1"
        return "CHAMP"
    if pool == "NRL" and "magic" in n:
        return "NRL"
    return pool


LEAGUE_GROUPS = {"SL", "CHAMP", "L1"}


@dataclass
class Params:
    k_m: float = 0.10          # margin-strength learning rate (share of residual)
    k_t: float = 0.05          # pace learning rate
    k_h: float = 0.004         # home-edge learning rate (per group)
    k_mu: float = 0.004        # league mean-points learning rate (per group)
    k_off: float = 0.05        # tier offset learning rate (cross-league games)
    boost: float = 1.5         # extra learning for a team's first games: k*(1+boost*exp(-n/8))
    carry_m: float = 0.70      # strength kept per 365 days of inactivity (applied when the gap is > 30 days)
    carry_t: float = 0.60
    clip: float = 40.0         # residual clip (points) for the margin update
    h0: float = 4.0            # initial home edge
    new_k: float = 0.3         # learning rate for the newcomer prior
    final_h: float = 0.5       # share of the home edge kept in finals (venues are often neutral-ish)


def _decay(x, gap, carry):
    return x * (carry ** (gap / 365.0)) if gap > 30 else x


def rating_pass(g: pd.DataFrame, p: Params, record_state: bool = False):
    """g sorted by day. Returns dict of arrays (pre-game expectations and features) and optionally the final state."""
    n = len(g)
    em, et = np.zeros(n), np.zeros(n)
    feats = np.zeros((n, 10))
    pools = g["pool"].to_numpy()
    groups = g["group"].to_numpy()
    hk = (g["pool"] + ":" + g["home"]).to_numpy()
    ak = (g["pool"] + ":" + g["away"]).to_numpy()
    days = g["day"].to_numpy()
    hs = g["home_score"].to_numpy(float)
    as_ = g["away_score"].to_numpy(float)
    homef = g["home_flag"].to_numpy(float)
    fin = g["is_final"].to_numpy(bool)

    S, T, N, LAST, TIER = {}, {}, {}, {}, {}
    H, MU, NG = {}, {}, {}
    OFF = {}
    NEWS, NEWT = {}, {}
    pending = []
    cur_day = None

    def team_state(k, grp, day):
        if k not in S:
            pool = k.split(":", 1)[0]
            S[k] = NEWS.get(pool, 0.0)
            T[k] = NEWT.get(pool, 0.0)
            N[k] = 0
            LAST[k] = day
        gap = day - LAST[k]
        return gap

    def tier_of(k, grp):
        if grp in LEAGUE_GROUPS:
            return grp
        return TIER.get(k, grp)

    def flush():
        for (i, k1, k2, grp, t1, t2, hflag, f, d) in pending:
            r_h, r_a = hs[i] - (et[i] + em[i]) / 2, as_[i] - (et[i] - em[i]) / 2
            rm = float(np.clip((hs[i] - as_[i]) - em[i], -p.clip, p.clip))
            rt = (hs[i] + as_[i]) - et[i]
            for k, sgn in ((k1, 1), (k2, -1)):
                kk = 1 + p.boost * math.exp(-N[k] / 8.0)
                S[k] += sgn * p.k_m * kk * rm / 2
                T[k] += p.k_t * kk * rt / 2
                N[k] += 1
                LAST[k] = d
                pool = k.split(":", 1)[0]
                if N[k] == 10:  # newcomer prior: where teams sit after their first 10 games in a pool
                    NEWS[pool] = NEWS.get(pool, 0.0) + p.new_k * (S[k] - NEWS.get(pool, 0.0))
                    NEWT[pool] = NEWT.get(pool, 0.0) + p.new_k * (T[k] - NEWT.get(pool, 0.0))
            if grp in LEAGUE_GROUPS:
                TIER[k1] = grp
                TIER[k2] = grp
            if t1 != t2:
                OFF[t1] = OFF.get(t1, 0.0) + p.k_off * rm / 2
                OFF[t2] = OFF.get(t2, 0.0) - p.k_off * rm / 2
            H[grp] = H.get(grp, p.h0) + p.k_h * rm * hflag
            MU[grp] = MU[grp] + p.k_mu * rt
            NG[grp] = NG.get(grp, 0) + 1
        pending.clear()

    for i in range(n):
        d = days[i]
        if cur_day is None or d != cur_day:
            flush()
            cur_day = d
        grp = groups[i]
        k1, k2 = hk[i], ak[i]
        gap1 = team_state(k1, grp, d)
        gap2 = team_state(k2, grp, d)
        # inactivity decay toward 0 (applied once, persisted)
        if gap1 > 30:
            S[k1] = _decay(S[k1], gap1, p.carry_m)
            T[k1] = _decay(T[k1], gap1, p.carry_t)
            LAST[k1] = d
        if gap2 > 30:
            S[k2] = _decay(S[k2], gap2, p.carry_m)
            T[k2] = _decay(T[k2], gap2, p.carry_t)
            LAST[k2] = d
        if grp not in MU:
            MU[grp] = 2 * 20.0 if not grp.startswith("W") else 2 * 16.0
        t1, t2 = tier_of(k1, grp), tier_of(k2, grp)
        h = H.get(grp, p.h0) * homef[i] * (p.final_h if fin[i] else 1.0)
        off = OFF.get(t1, 0.0) - OFF.get(t2, 0.0) if t1 != t2 else 0.0
        em[i] = h + S[k1] - S[k2] + off
        et[i] = MU[grp] + T[k1] + T[k2]
        feats[i] = [S[k1] - S[k2], h, off, T[k1] + T[k2], MU[grp], min(N[k1], 30), min(N[k2], 30),
                    min(gap1, 30) - min(gap2, 30), NG.get(grp, 0), float(fin[i])]
        pending.append((i, k1, k2, grp, t1, t2, homef[i], fin[i], d))
    flush()
    out = dict(em=em, et=et, feats=feats)
    if record_state:
        out["state"] = dict(S=S, T=T, N=N, LAST=LAST, TIER=TIER, H=H, MU=MU, NG=NG, OFF=OFF, NEWS=NEWS, NEWT=NEWT)
    return out


FEATURE_NAMES = ["s_diff", "home_edge", "tier_off", "pace_sum", "league_mu", "n_home", "n_away", "rest_diff",
                 "group_games", "final"]


# ------------------------------------------------------------------ discrete score distributions
MGRID = np.arange(-130, 131)
TGRID = np.arange(0, 181)


def lump_weights(values: np.ndarray, grid: np.ndarray, centre: np.ndarray, scale: float, smooth: float = 3.0):
    """Ratio of observed frequency to a smoothed frequency, per grid value (score 'lumpiness': 2, 4, 6, 12 ...).
    values: observed outcomes; centre: the model mean for each (so that residual structure is removed)."""
    # pool absolute values for the margin (symmetric) or the raw values for totals
    obs = np.bincount(np.searchsorted(grid, values).clip(0, len(grid) - 1), minlength=len(grid)).astype(float)
    k = np.exp(-0.5 * (np.arange(-15, 16) / smooth) ** 2)
    k /= k.sum()
    sm = np.convolve(obs, k, mode="same")
    w = (obs + 1.0) / (sm + 1.0)
    return w


def margin_lumps(margins: np.ndarray) -> np.ndarray:
    a = np.abs(margins).astype(int)
    a = a[a <= 130]
    obs = np.bincount(a, minlength=131).astype(float)
    k = np.exp(-0.5 * (np.arange(-12, 13) / 3.0) ** 2)
    k /= k.sum()
    sm = np.convolve(np.r_[obs[12:0:-1], obs, np.zeros(12)], k, mode="same")[12:12 + 131]
    w = (obs + 2.0) / (sm + 2.0)
    w[0] = (obs[0] / 2 + 1.0) / (sm[0] / 2 + 1.0) if sm[0] > 0 else 1.0  # 0 counted once on the signed grid
    return np.r_[w[:0:-1], w]  # signed grid -130..130


def total_lumps(totals: np.ndarray) -> np.ndarray:
    t = totals.astype(int).clip(0, 180)
    obs = np.bincount(t, minlength=181).astype(float)
    k = np.exp(-0.5 * (np.arange(-12, 13) / 3.0) ** 2)
    k /= k.sum()
    sm = np.convolve(obs, k, mode="same")
    return (obs + 2.0) / (sm + 2.0)


def pmf(mu: np.ndarray, sd: np.ndarray, grid: np.ndarray, lumps: np.ndarray | None, df: float = 0.0):
    """Rows: games; columns: grid. Normal (df=0) or Student-t kernel times lump weights, renormalised."""
    z = (grid[None, :] - mu[:, None]) / sd[:, None]
    if df > 0:
        dens = (1 + z * z / df) ** (-(df + 1) / 2)
    else:
        dens = np.exp(-0.5 * z * z)
    if lumps is not None:
        dens = dens * lumps[None, :]
    return dens / dens.sum(axis=1, keepdims=True)


def prob_above(P: np.ndarray, grid: np.ndarray, k: np.ndarray):
    """P(X > k) for each row, k per row (array)."""
    return (P * (grid[None, :] > k[:, None])).sum(axis=1)


def prob_eq(P, grid, k):
    return (P * (grid[None, :] == k[:, None])).sum(axis=1)


# ------------------------------------------------------------------ stacked ridge (optional second layer)
def ridge_fit(X, y, w=None, alpha=10.0):
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd[sd < 1e-9] = 1.0
    Z = (X - mu) / sd
    Z1 = np.c_[np.ones(len(Z)), Z]
    W = np.ones(len(Z)) if w is None else w
    A = Z1.T @ (Z1 * W[:, None]) + alpha * np.diag([0.0] + [1.0] * Z.shape[1])
    b = Z1.T @ (y * W)
    coef = np.linalg.solve(A, b)
    return dict(mu=mu.tolist(), sd=sd.tolist(), coef=coef.tolist())


def ridge_predict(m, X):
    Z = (X - np.asarray(m["mu"])) / np.asarray(m["sd"])
    c = np.asarray(m["coef"])
    return c[0] + Z @ c[1:]


# ------------------------------------------------------------------ the training table
GAMES = None


def load_table(path=None) -> pd.DataFrame:
    """GAMES.csv (data.py output) -> model frame sorted by day, with group, keys and flags."""
    from pathlib import Path
    path = path or Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_league/tables/GAMES.csv"
    g = pd.read_csv(path, dtype={"match_id": str, "home_key": str, "away_key": str}, low_memory=False)
    g["group"] = [comp_group(p, c, r) for p, c, r in zip(g.pool, g.comp_name, g["round"])]
    g = g[g.group.notna()].copy()
    g["home"] = g.home_key.map(canon)
    g["away"] = g.away_key.map(canon)
    g = g[g.home != g.away].copy()
    g["day"] = pd.to_datetime(g.date).map(pd.Timestamp.toordinal)
    g["year"] = g.date.str[:4].astype(int)
    magic = g.comp_name.str.contains("magic", case=False) | g["round"].fillna("").str.contains("magic", case=False)
    g["is_final"] = g.is_final.astype(bool) | magic
    g["home_flag"] = g.home_flag.astype(float)
    g["margin"] = g.home_score - g.away_score
    g["total"] = g.home_score + g.away_score
    return g.sort_values(["day", "match_id"]).reset_index(drop=True)


# RLP season slugs that changed for the same club (same pool); left: alias, right: canonical
ALIASES = {
    # NRL
    "cronulla": "cronulla-sutherland-sharks", "sharks": "cronulla-sutherland-sharks", "melbourne": "melbourne-storm",
    "canterbury-bulldogs": "canterbury-bankstown-bulldogs", "bulldogs": "canterbury-bankstown-bulldogs",
    "auckland": "warriors", "new-zealand-warriors": "warriors", "sydney-city": "sydney-roosters",
    "northern-eagles": "manly-warringah-sea-eagles", "st-george-dragons": "st-george-illawarra-dragons",
    "balmain-tigers": "wests-tigers", "western-suburbs-magpies": "wests-tigers",
    # Super League / UK
    "salford-reds": "salford-red-devils", "salford-city-reds": "salford-red-devils", "salford-rlfc": "salford-red-devils",
    "wakefield-trinity-wildcats": "wakefield-trinity", "hull-sharks": "hull-fc", "leigh-centurions": "leigh-leopards",
    "halifax-blue-sox": "halifax-panthers", "halifax-rlfc": "halifax-panthers", "celtic-2000": "celtic-crusaders",
    "harlequins": "london-broncos", "york-city-knights": "york-knights", "huddersfield-sheffield": "huddersfield-giants",
    "barrow-border-raiders": "barrow-raiders", "whitehaven-warriors": "whitehaven-rlfc", "doncaster-dragons": "doncaster-rlfc",
    "doncaster-lakers": "doncaster-rlfc", "hunslet-hawks": "hunslet-rlfc",
}


def canon(k: str) -> str:
    k = str(k)
    return ALIASES.get(k, k)


# ------------------------------------------------------------------ decayed least-squares ("Massey") ratings
def massey_pass(g: pd.DataFrame, tau_m: float, lam_m: float, tau_t: float, lam_t: float, final_h: float = 0.5,
                return_state: bool = False):
    """Per pool, before each game day: solve weighted ridge least squares on all earlier games with weights
    exp(-age/tau). Margin: m = h_group*home_flag + s_H - s_A. Total: t = mu_group + t_H + t_A.
    Team terms are shrunk to 0 with lam (in game-weight units); group terms get a tiny ridge."""
    em = np.full(len(g), np.nan)
    et = np.full(len(g), np.nan)
    states = {}
    for pool, ix in g.groupby("pool").indices.items():
        sub = g.iloc[ix]
        teams = pd.Index(sorted(set(sub.home) | set(sub.away)))
        grps = pd.Index(sorted(set(sub.group)))
        nt, ng = len(teams), len(grps)
        hi = teams.get_indexer(sub.home)
        ai = teams.get_indexer(sub.away)
        gi = grps.get_indexer(sub.group)
        hf = sub.home_flag.to_numpy(float) * np.where(sub.is_final.to_numpy(bool), final_h, 1.0)
        mm = sub.margin.to_numpy(float)
        tt = sub.total.to_numpy(float)
        days = sub.day.to_numpy()
        N = nt + ng
        Am, bm = np.zeros((N, N)), np.zeros(N)
        At, bt = np.zeros((N, N)), np.zeros(N)
        Rm = np.diag([lam_m] * nt + [1e-3] * ng)
        Rt = np.diag([lam_t] * nt + [1e-3] * ng)
        # group mean prior for totals (avoids an unidentified mu before data)
        last = None
        order = np.arange(len(sub))
        ud, starts = np.unique(days, return_index=True)
        ends = np.r_[starts[1:], len(days)]
        sol_m = np.zeros(N)
        sol_t = np.zeros(N)
        prior_mu = 40.0 if not pool.startswith("W") and pool != "NRLW" else 34.0
        for d, s0, s1 in zip(ud, starts, ends):
            if last is not None:
                Am *= np.exp(-(d - last) / tau_m); bm *= np.exp(-(d - last) / tau_m)
                At *= np.exp(-(d - last) / tau_t); bt *= np.exp(-(d - last) / tau_t)
            last = d
            seen = np.diag(Am)[nt:] > 1e-9
            if Am.any():
                sol_m = np.linalg.solve(Am + Rm, bm)
                # mu prior: add a weak pseudo-observation pulling group means to prior_mu
                sol_t = np.linalg.solve(At + Rt + np.diag([0] * nt + [0.5] * ng),
                                        bt + np.r_[np.zeros(nt), 0.5 * prior_mu * np.ones(ng)])
            for j in order[s0:s1]:
                h, a, k = hi[j], ai[j], nt + gi[j]
                em[ix[j]] = sol_m[k] * hf[j] + sol_m[h] - sol_m[a] if seen[gi[j]] else 4.0 * hf[j]
                et[ix[j]] = (sol_t[k] if np.diag(At)[k] > 1e-9 else prior_mu) + sol_t[h] + sol_t[a]
            for j in order[s0:s1]:
                h, a, k = hi[j], ai[j], nt + gi[j]
                x = np.zeros(N); x[h] = 1; x[a] = -1; x[k] = hf[j]
                Am += np.outer(x, x); bm += x * mm[j]
                x = np.zeros(N); x[h] = 1; x[a] = 1; x[k] = 1
                At += np.outer(x, x); bt += x * tt[j]
        if return_state:
            sol_m = np.linalg.solve(Am + Rm, bm)
            sol_t = np.linalg.solve(At + Rt + np.diag([0] * nt + [0.5] * ng),
                                    bt + np.r_[np.zeros(nt), 0.5 * prior_mu * np.ones(ng)])
            states[pool] = dict(teams=list(teams), groups=list(grps), s=sol_m[:nt].tolist(), h=sol_m[nt:].tolist(),
                                t=sol_t[:nt].tolist(), mu=sol_t[nt:].tolist(), last_day=int(last),
                                weight=np.diag(Am)[:nt].tolist())
    return (em, et, states) if return_state else (em, et)


def recent_counts(g: pd.DataFrame, years: float = 3.0) -> np.ndarray:
    """For each game: the smaller of the two teams' numbers of games in the same pool in the previous `years` years
    (games before the game's day only)."""
    from collections import defaultdict, deque
    hist = defaultdict(deque)
    out = np.zeros(len(g))
    span = int(365 * years)
    pend, cur = [], None
    for i, (p, h, a, d) in enumerate(zip(g.pool, g.home, g.away, g.day)):
        if d != cur:
            for k, dd in pend:
                hist[k].append(dd)
            pend, cur = [], d
        c = []
        for k in (p + ":" + h, p + ":" + a):
            q = hist[k]
            while q and q[0] < d - span:
                q.popleft()
            c.append(len(q))
            pend.append((k, d))
        out[i] = min(c)
    return out


def counts_at(g: pd.DataFrame, day: int, years: float = 3.0) -> dict:
    """Team -> games in the previous `years` years before `day` (keys 'POOL:team')."""
    s = g[(g.day < day) & (g.day >= day - int(365 * years))]
    k = pd.concat([s.pool + ":" + s.home, s.pool + ":" + s.away])
    return k.value_counts().to_dict()


def total_given_margin(Pm: np.ndarray, mu_m: float, mu_t: float, sdm: float, beta: float, sdc: float,
                       ndtr=None) -> np.ndarray:
    """Total distribution implied by the margin distribution and T | M ~ normal(mu_t + beta(|M| - E|M|), sdc) on the
    whole numbers with the parity of M, at least |M| (home and away scores are non-negative integers)."""
    if ndtr is None:
        from scipy.special import ndtr
    keep = Pm > 1e-7
    m = MGRID[keep]
    pm = Pm[keep] / Pm[keep].sum()
    a = np.abs(m)
    ea = float((np.abs(MGRID) * Pm).sum())
    c = mu_t + beta * (a - ea)
    t = TGRID[None, :]
    par_ok = (t - a[:, None]) % 2 == 0
    hi = ndtr((t + 1 - c[:, None]) / sdc)
    lo = ndtr((t - 1 - c[:, None]) / sdc)
    P = np.where(par_ok, hi - lo, 0.0)
    # mass below |m| goes to t = |m|
    below = ndtr((a - 1 - c) / sdc)
    P[np.arange(len(a)), a.clip(0, TGRID[-1])] += below
    P[t < a[:, None]] = 0.0
    P /= P.sum(1, keepdims=True)
    return pm @ P
