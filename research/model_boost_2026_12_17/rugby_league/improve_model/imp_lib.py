"""Shared machinery for the rugby league improvement round (18 December 2026, MODEL agent).

Used by validate_improved.py (fitting and out-of-time checks). predict_improved.py does not import this file: the
deployment path needs numpy only and reads params_improved.json.

Pieces:
  * load()                 the score model's walk-forward fold forecasts (validate.py / search/final_forecasts.npz),
                           the games table and the per-year distribution settings of the best model (earlier years only)
  * probs2()               threshold probabilities exactly as validate.probs, but with per-game margin sd / total sd
                           overrides, so a new spread model can be compared on the same games and thresholds
  * fit_sd_model()         heteroscedastic margin spread per pool (log sd linear in |expected margin|, plus a
                           "top-tier" term for internationals), fitted by maximum likelihood on years Y-6..Y-1 with
                           shrinkage of small pools to their family (hierarchical)
  * player values          ridge plus-minus of the final 17 (minutes proxy by jersey: 1-13 starters, 14-17 bench;
                           position weights) on earlier seasons only -> today's 17 minus the team's recent 17
  * venue familiarity      share of the home team's earlier home games played at today's venue (neutral handling)
"""
from __future__ import annotations

import json
import pickle
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RL = HERE.parent
for p in (str(RL), str(RL / "best"), str(RL / "market"), str(RL.parents[2])):
    if p not in sys.path:
        sys.path.insert(0, p)
PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_league"
IPRIV = PRIV / "improve_model"
IPRIV.mkdir(parents=True, exist_ok=True)

MEN_REP = ["INTL", "ORIGIN"]
WOMEN = ["NRLW", "W_SL", "W_STATE", "W_INTL", "W_ORIGIN"]
FAMILY = {"NRL": "MEN_CLUB", "UK": "MEN_CLUB", "NSW_CUP": "MEN_CLUB", "QLD_CUP": "MEN_CLUB", "INTL": "MEN_REP",
          "ORIGIN": "MEN_CLUB", "NRLW": "WOMEN", "W_SL": "WOMEN", "W_STATE": "WOMEN", "W_INTL": "WOMEN",
          "W_ORIGIN": "WOMEN"}
# men's tier-one test nations (RLIF top tier as used for the World Cup seedings): Australia, New Zealand, England,
# Tonga, Samoa, Fiji, PNG; Great Britain plays as England's tier
TOP_INTL = re.compile(r"^\s*(australia|new zealand|england|great britain|tonga|samoa|fiji|papua new guinea|png)\s*"
                      r"(kangaroos|kiwis|kiwi ferns|jillaroos|lions|knights|xiii|bati|kumuls|orchids)?\s*$", re.I)

_C: dict = {}


def load():
    if "g" not in _C:
        import model
        import validate as V
        g = model.load_table()
        V.set_nmin(g)
        F = dict(np.load(PRIV / "search" / "final_forecasts.npz"))
        _C.update(g=g, F=F, V=V, model=model)
    return _C["g"], _C["F"], _C["V"], _C["model"]


def settings(Y, m=None, t=None):
    """validate.dist_settings for year Y on the committed fold forecasts (cached on disk)."""
    g, F, V, _ = load()
    if m is None:
        key = ("st", Y)
        if key not in _C:
            f = IPRIV / f"dist_settings_{Y}.pkl"
            if f.exists():
                _C[key] = pickle.loads(f.read_bytes())
            else:
                _C[key] = V.dist_settings(g, F["m"], F["t"], Y)
                f.write_bytes(pickle.dumps(_C[key]))
        return _C[key]
    return V.dist_settings(g, m, t, Y)


# ------------------------------------------------------------------ probabilities on the validation thresholds
def probs2(m, t, mask, sdm_game=None, sdt_game=None, years=range(2016, 2027), st_from=None, lump_pow=1.0):
    """P(margin > MARGIN_K) and P(total > typical + TOTAL_D) for rows in mask, as validate.probs, with optional
    per-game margin / total sd (NaN -> the best model's sd). The settings (widths, lumps, beta) come from the
    committed fold forecasts unless st_from='own' (refitted on m, t)."""
    g, F, V, model = load()
    n = len(g)
    PM = np.full((n, len(V.MARGIN_K)), np.nan)
    PT = np.full((n, len(V.TOTAL_D)), np.nan)
    TK = np.full((n, len(V.TOTAL_D)), np.nan)
    PW = np.full(n, np.nan)                  # P(home win | no draw)
    yr = g.year.to_numpy()
    pool = g.pool.to_numpy()
    women = g.pool.str.startswith("W").to_numpy() | (g.pool == "NRLW").to_numpy()
    for Y in years:
        st, lumps = settings(Y) if st_from is None else settings(Y, m, t)
        for p in V.SEL_POOLS:
            te = (yr == Y) & (pool == p) & mask & np.isfinite(m) & np.isfinite(t)
            if not te.any():
                continue
            s = st[p]
            sdm, sdt = V.sd_for(s, m[te], t[te], None)
            if sdm_game is not None:
                o = sdm_game[te]
                sdm = np.where(np.isfinite(o), o, sdm)
            if sdt_game is not None:
                o = sdt_game[te]
                sdt = np.where(np.isfinite(o), o, sdt)
            lm, lt = lumps["W" if women[te][0] else "M"]
            Pm = model.pmf(m[te], sdm, model.MGRID, lm ** lump_pow, 0.0)
            Pt = V.mixture_totals(Pm, m[te], t[te], sdm, sdt, s)
            for j, k in enumerate(V.MARGIN_K):
                PM[te, j] = (Pm * (model.MGRID[None, :] > k)).sum(1)
            tk = np.round(s["typical_total"]) + 0.5 + V.TOTAL_D
            TK[te] = tk
            for j, k in enumerate(tk):
                PT[te, j] = (Pt * (model.TGRID[None, :] > k)).sum(1)
            pw = (Pm * (model.MGRID[None, :] > 0)).sum(1)
            pl = (Pm * (model.MGRID[None, :] < 0)).sum(1)
            PW[te] = pw / np.maximum(pw + pl, 1e-12)
    return PM, PT, TK, PW


def losses(PM, PT, TK, PW):
    """Per-game mean threshold log loss (margin, total), winner log loss and Brier (draws: NaN)."""
    g, F, V, _ = load()
    mm, tt = g.margin.to_numpy(float), g.total.to_numpy(float)
    ym = (mm[:, None] > V.MARGIN_K[None, :]).astype(float)
    yt = (tt[:, None] > TK).astype(float)
    pm = np.clip(PM, 1e-6, 1 - 1e-6)
    pt = np.clip(PT, 1e-6, 1 - 1e-6)
    lm = -(ym * np.log(pm) + (1 - ym) * np.log(1 - pm)).mean(1)
    lt = -(yt * np.log(pt) + (1 - yt) * np.log(1 - pt)).mean(1)
    yw = np.where(mm > 0, 1.0, np.where(mm < 0, 0.0, np.nan))
    pw = np.clip(PW, 1e-6, 1 - 1e-6)
    lw = -(yw * np.log(pw) + (1 - yw) * np.log(1 - pw))
    bw = (PW - yw) ** 2
    bm = ((PM - ym) ** 2).mean(1)
    bt = ((PT - yt) ** 2).mean(1)
    return dict(lm=lm, lt=lt, lw=lw, bw=bw, bm=bm, bt=bt)


def week_boot(a, b, day, n=2000, seed=1):
    """mean(b - a) and 95% interval resampling whole weeks (games within a round are dependent)."""
    ok = np.isfinite(a) & np.isfinite(b)
    a, b, day = a[ok], b[ok], day[ok]
    rng = np.random.default_rng(seed)
    u, inv = np.unique(day // 7, return_inverse=True)
    d = b - a
    s = np.bincount(inv, d, minlength=len(u))
    c = np.bincount(inv, minlength=len(u))
    k = rng.integers(0, len(u), (n, len(u)))
    st = s[k].sum(1) / np.maximum(c[k].sum(1), 1)
    return float(d.mean()), float(np.quantile(st, 0.025)), float(np.quantile(st, 0.975))


# ------------------------------------------------------------------ margin spread model
def _norm_cdf(x):
    from scipy.special import ndtr
    return ndtr(x)


def interval_ll(r, sd):
    """log P(margin residual in [r-0.5, r+0.5]) under normal(0, sd) (whole-point margins)."""
    return np.log(np.maximum(_norm_cdf((r + 0.5) / sd) - _norm_cdf((r - 0.5) / sd), 1e-12))


def top_pair(g):
    """1 when both teams of a men's international are tier-one nations."""
    h = g.home_name.astype(str).str.match(TOP_INTL)
    a = g.away_name.astype(str).str.match(TOP_INTL)
    return (g.pool.isin(["INTL", "W_INTL"]) & h & a).to_numpy(float)


def fit_sd_model(m, Y, variant="slope", k_shrink=300.0, window=6):
    """Per pool: log sd = a + b * |mu| / 10 (+ c * top_pair for INTL), maximum likelihood on years Y-window..Y-1
    with a ridge pull of (a, b) towards the pool's family fit (k_shrink games of prior weight).
    variant: 'flat' (b=0, shrunk a), 'slope', 'slope+tier'. Returns {pool: dict(a, b, c)}."""
    from scipy.optimize import minimize
    g, F, V, _ = load()
    yr = g.year.to_numpy()
    pool = g.pool.to_numpy()
    r_all = g.margin.to_numpy(float) - m
    win = (yr >= Y - window) & (yr < Y) & np.isfinite(m)
    tp = top_pair(g)

    def fit(msk, prior=None, w_prior=0.0, use_b=True, use_c=False):
        r, am, c = r_all[msk], np.abs(m[msk]) / 10.0, tp[msk]
        x0 = np.array([np.log(max(np.std(r), 5.0)), 0.0, 0.0]) if prior is None else np.array(prior, float)

        def nll(th):
            a, b, cc = th
            b = b if use_b else 0.0
            cc = cc if use_c else 0.0
            sd = np.exp(a + b * am + cc * c)
            v = -interval_ll(r, sd).sum()
            if prior is not None:      # k_shrink games' worth of information pulling towards the family fit
                v += w_prior * ((a - prior[0]) ** 2 + (b - prior[1]) ** 2 * float(np.mean(am ** 2) + 1e-3))
            return v
        res = minimize(nll, x0, method="Nelder-Mead", options=dict(xatol=1e-4, fatol=1e-3, maxiter=2000))
        a, b, cc = res.x
        return [float(a), float(b if use_b else 0.0), float(cc if use_c else 0.0)]

    fam_fit = {}
    for fam in set(FAMILY.values()):
        ps = [p for p, f in FAMILY.items() if f == fam]
        msk = win & np.isin(pool, ps)
        fam_fit[fam] = fit(msk, use_b=(variant != "flat")) if msk.sum() >= 100 else None
    out = {}
    for p in V.SEL_POOLS:
        msk = win & (pool == p)
        prior = fam_fit.get(FAMILY[p])
        n = int(msk.sum())
        if prior is None:
            continue
        if n < 30:
            th = list(prior)
        else:
            th = fit(msk, prior=prior, w_prior=k_shrink,
                     use_b=(variant != "flat"), use_c=(variant == "slope+tier" and p in ("INTL", "W_INTL")))
        out[p] = dict(a=th[0], b=th[1], c=th[2], n=n)
    return out


def sd_from_model(par, pool, mu, top=None):
    s = par.get(pool)
    if s is None:
        return np.full(np.shape(mu), np.nan)
    v = s["a"] + s["b"] * np.abs(mu) / 10.0
    if top is not None:
        v = v + s.get("c", 0.0) * top
    return np.exp(v)


# ------------------------------------------------------------------ player values from the final 17 (NRL, RLP pages)
SPINE = {"FB", "FE", "HB", "HK"}


def lineups():
    """RLP final team lists (best/lineups.py): one row per (game, side, player) with position (B = bench)."""
    if "lu" not in _C:
        Lu = pd.read_csv(PRIV / "best" / "lineups_private.csv", dtype={"match_id": str})
        Lu["date"] = Lu.date.astype(str)
        Lu["day"] = pd.to_datetime(Lu.date).map(pd.Timestamp.toordinal)
        _C["lu"] = Lu.sort_values(["day", "match_id", "side", "jersey"]).reset_index(drop=True)
    return _C["lu"]


def player_weight(pos, w_bench, w_spine):
    """Minutes proxy x position weight: starters 1, bench w_bench; spine (FB, FE, HB, HK) x w_spine."""
    pos = np.asarray(pos)
    w = np.where(pos == "B", w_bench, 1.0)
    return w * np.where(np.isin(pos, list(SPINE)), w_spine, 1.0)


def player_values(Lu, games, upto_day, half_life_days=540.0, lam=8.0, w_bench=0.45, w_spine=1.5, rookie_games=8,
                  resid=None):
    """Ridge plus-minus: target_i = sum_home w_p v_p - sum_away w_p v_p + h (home term) + rookie term, on games before
    upto_day, weighted exp(-age * ln2 / half_life). target = the game's margin (or `resid`, a residual against the
    team-rating model, when given). Returns (values dict player_id -> v, rookie coefficient, home term)."""
    from scipy.sparse import csr_matrix
    from scipy.sparse.linalg import lsqr
    G = games[games.day < upto_day]
    if len(G) < 100:
        return {}, 0.0, 0.0
    S = Lu[Lu.match_id.isin(G.match_id)]
    pid = S.player_id.to_numpy()
    u, inv = np.unique(pid, return_inverse=True)
    gi = pd.Series(np.arange(len(G)), index=G.match_id.to_numpy())
    row = gi[S.match_id].to_numpy()
    sgn = np.where(S.side.to_numpy() == "home", 1.0, -1.0)
    w = player_weight(S.pos.to_numpy(), w_bench, w_spine) * sgn
    # rookie column: players with fewer than rookie_games earlier appearances in the table at that game
    nprev = S.groupby("player_id").cumcount().to_numpy()
    rook = np.bincount(row, weights=np.where(nprev < rookie_games, w, 0.0), minlength=len(G))
    hf = G.home_flag.to_numpy(float)
    X = csr_matrix((w, (row, inv)), shape=(len(G), len(u)))
    from scipy.sparse import hstack
    X = hstack([X, csr_matrix(np.column_stack([rook, hf]))]).tocsr()
    y = (G.margin.to_numpy(float) if resid is None else resid[G.index.to_numpy()])
    age = (upto_day - G.day.to_numpy()).astype(float)
    sw = np.sqrt(np.exp(-age * np.log(2) / half_life_days))
    from scipy.sparse import diags
    Xw = diags(sw) @ X
    # ridge on players only (rookie and home terms nearly free): augment with sqrt(lam) * I rows
    k = len(u)
    pen = np.r_[np.full(k, np.sqrt(lam)), [0.05, 0.05]]
    from scipy.sparse import vstack
    A = vstack([Xw, diags(pen)]).tocsr()
    b = np.r_[y * sw, np.zeros(k + 2)]
    sol = lsqr(A, b, atol=1e-8, btol=1e-8, iter_lim=5000)[0]
    return dict(zip(u.tolist(), sol[:k].tolist())), float(sol[k]), float(sol[k + 1])


def lineup_strength_features(g, refit_days=30, window=5, **kw):
    """Walk-forward per NRL game with a final 17: values refitted every `refit_days` on earlier games only.
    S = sum w_p v_p of today's 17 (+ rookie term); typ = mean S of the team's previous `window` 17s valued with the
    same (current) values. Returns DataFrame indexed like g with S_home, S_away, typ_home, typ_away, dS (lineup change,
    home minus away) and sS (full lineup strength difference)."""
    Lu = lineups()
    G = g[(g.pool == "NRL") & g.match_id.astype(str).isin(set(Lu.match_id))].copy()
    G["match_id"] = G.match_id.astype(str)
    Lu = Lu[Lu.match_id.isin(set(G.match_id))].copy()
    nprev = Lu.groupby("player_id").cumcount().to_numpy()
    Lu["nprev"] = nprev
    out = pd.DataFrame(np.nan, index=g.index, columns=["S_home", "S_away", "typ_home", "typ_away", "dS", "sS", "n_hist"])
    by_game = {mid: grp for mid, grp in Lu.groupby("match_id", sort=False)}
    team_hist: dict = {}
    days = np.sort(G.day.unique())
    cur_fit_day, vals, rook = None, {}, 0.0
    w_bench, w_spine, rg = kw.get("w_bench", 0.45), kw.get("w_spine", 1.5), kw.get("rookie_games", 8)

    def strength(players):
        # players: list of (player_id, pos, nprev)
        s = 0.0
        for p, pos, n in players:
            wt = float(player_weight(np.array([pos]), w_bench, w_spine)[0])
            s += wt * (vals.get(p, 0.0) + (rook if n < rg else 0.0))
        return s
    for d in days:
        if cur_fit_day is None or d - cur_fit_day >= refit_days:
            vals, rook, _ = player_values(Lu, G, d, **kw)
            cur_fit_day = d
        todays = G[G.day == d]
        recs = []
        for i, r in zip(todays.index, todays.itertuples()):
            grp = by_game.get(r.match_id)
            if grp is None:
                continue
            rec = {}
            for side in ("home", "away"):
                T = grp[grp.side == side]
                team = T.team.iloc[0] if len(T) else None
                pl = list(zip(T.player_id, T.pos, T.nprev))
                hist = team_hist.get(team, [])[-window:]
                rec[f"S_{side}"] = strength(pl)
                rec[f"typ_{side}"] = float(np.mean([strength(h) for h in hist])) if hist else np.nan
                rec[f"n_{side}"] = len(hist)
                recs.append((team, pl))
            out.loc[i, ["S_home", "S_away", "typ_home", "typ_away"]] = [rec["S_home"], rec["S_away"], rec["typ_home"],
                                                                      rec["typ_away"]]
            out.loc[i, "n_hist"] = min(rec["n_home"], rec["n_away"])
        for team, pl in recs:          # whole-day batches: today's lists join the history after the day
            if team is not None:
                team_hist.setdefault(team, []).append(pl)
    out["dS"] = (out.S_home - out.typ_home) - (out.S_away - out.typ_away)
    out["sS"] = out.S_home - out.S_away
    return out


# ------------------------------------------------------------------ venue familiarity (neutral-venue handling)
def venue_features(g, years=3.0, min_home=6):
    """Per game, from EARLIER games only (previous `years` years, same pool): h_share = share of the listed home
    team's home games played at today's venue; a_share = share of the away team's home games at today's venue;
    away_ground = 1 when the listed home team rarely plays here (h_share < 0.1, at least min_home earlier home games)
    -> a 'home' game at a neutral or the opponent's ground (Magic Round, Las Vegas, regional and interstate games).
    neutral = 1 for games the table lists without a home side (home_flag 0)."""
    v = g.venue.fillna("").astype(str).str.lower().str.replace(r"[^a-z0-9]+", " ", regex=True).str.strip().to_numpy()
    pool, home, away = g.pool.to_numpy(), g.home.to_numpy(), g.away.to_numpy()
    day, hf = g.day.to_numpy(), g.home_flag.to_numpy(float)
    from collections import defaultdict, deque
    hist = defaultdict(deque)            # (pool, team) -> deque of (day, venue) of home games
    out = np.full((len(g), 4), np.nan)
    horizon = int(365 * years)
    order = np.argsort(day, kind="stable")
    i = 0
    n = len(order)
    while i < n:
        j = i
        while j < n and day[order[j]] == day[order[i]]:
            j += 1
        idx = order[i:j]
        for k in idx:
            res = []
            for team in (home[k], away[k]):
                q = hist[(pool[k], team)]
                while q and q[0][0] < day[k] - horizon:
                    q.popleft()
                nh = len(q)
                sh = sum(1 for _, vv in q if vv == v[k]) / nh if nh and v[k] else np.nan
                res.append((nh, sh))
            (nh_h, sh_h), (nh_a, sh_a) = res
            away_ground = float(hf[k] == 1 and nh_h >= min_home and np.isfinite(sh_h) and sh_h < 0.1)
            out[k] = [sh_h, sh_a, away_ground, float(hf[k] == 0)]
        for k in idx:
            if hf[k] == 1 and v[k]:
                hist[(pool[k], home[k])].append((day[k], v[k]))
        i = j
    return pd.DataFrame(out, index=g.index, columns=["h_share", "a_share", "away_ground", "neutral"])
