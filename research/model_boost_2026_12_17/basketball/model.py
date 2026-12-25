"""Basketball model boost (17 December 2026): sequential score ratings + lagged context + GBM residual stage.

Layers
  1. ScoreRater: per-pool offence/defence ratings in points, per-competition mean and home edge, Kalman-like
     gains that shrink with games played, between-season carry-over, newcomer prior, preseason down-weight.
     Every prediction for a game on day D uses only games dated before D (date + 1 day rule).
  2. Context features (all lagged): rest days, back-to-back, games in last 7 days, travel proxy (consecutive
     away games), season progress, rating uncertainty, form residual EWMA, pace and shooting EWMA from lagged
     team boxes (NBA / NCAA / WNBA only), competition level statistics.
  3. HistGradientBoosting on the rating residual for margin and total, refit each 1 January on earlier rows.
  4. Distribution: margin and total residuals are scaled by a per-competition, per-uncertainty sigma estimated
     out of time; probabilities come from the empirical standardised residual distribution of earlier years
     (captures the overtime bump at margin 0 and the heavier right tail of totals).
Baseline (current repository approach, reproduced): ml/sport_models/engine.py rolling 18-game means of points
for/against/margin/|margin|/win + logistic Elo step 0.20 + rest counts + league means, standardised, ridge alpha 120,
refit each 1 January.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict

import numpy as np
import pandas as pd

PRESEASON = "Basketball/NBA Preseason"


def pool_of(comp: str) -> str:
    return "Basketball/NBA" if comp == PRESEASON else comp


def klass(comp: str) -> str:
    if comp in ("Basketball/NBA", PRESEASON):
        return "nba"
    if comp == "Basketball/NCAA Division I Men":
        return "ncaa"
    if comp == "Basketball/WNBA":
        return "wnba"
    return "other"


@dataclass
class Params:
    k0: float = 0.20        # gain for a team's first game of a season
    kmin: float = 0.045     # long-run gain
    nh: float = 12.0        # games for the gain to decay by e
    carry: float = 0.70     # share of rating carried into a new season
    clip: float = 30.0      # residual clip (points per team score)
    a_mu: float = 0.004     # competition scoring mean step
    a_h: float = 0.003      # competition home-edge step
    w_pre: float = 0.25     # update weight of NBA preseason games
    newc: float = 0.05      # newcomer prior step
    h0: float = 3.0         # initial home edge (points, margin)

    def as_dict(self):
        return asdict(self)


DEFAULTS = {
    "nba": Params(k0=0.16, kmin=0.035, nh=15, carry=0.72, clip=25, h0=3.0),
    "ncaa": Params(k0=0.22, kmin=0.05, nh=10, carry=0.62, clip=30, h0=3.5),
    "wnba": Params(k0=0.18, kmin=0.045, nh=10, carry=0.65, clip=25, h0=2.5),
    "other": Params(k0=0.20, kmin=0.05, nh=10, carry=0.60, clip=30, h0=3.5),
}


class ScoreRater:
    """State is plain dicts so it serialises to JSON."""

    def __init__(self, params: dict[str, Params]):
        self.p = params
        self.teams: dict[str, dict[str, list]] = {}   # pool -> team -> [o, d, n, season, last_day, nseason_total]
        self.comps: dict[str, list] = {}               # comp -> [mu, h, n, sd_m, sd_t]
        self.newc: dict[str, list] = {}                # pool -> [po, pd]

    # ---------------------------------------------------------------- helpers
    def comp(self, c, first_total=None):
        if c not in self.comps:
            mu = (first_total or 160.0) / 2
            self.comps[c] = [mu, self.p[klass(c)].h0, 0, 12.0, 18.0]
        return self.comps[c]

    def team(self, pool, t, season):
        tp = self.teams.setdefault(pool, {})
        nc = self.newc.setdefault(pool, [0.0, 0.0])
        if t not in tp:
            tp[t] = [nc[0], nc[1], 0, season, 0, 0]
        r = tp[t]
        if r[3] != season:
            c = self.p[klass(pool)].carry
            r[0] *= c
            r[1] *= c
            r[2] = 0
            r[3] = season
        return r

    def expect(self, c, pool, a, b, neutral, season):
        cs = self.comp(c)
        ra, rb = self.team(pool, a, season), self.team(pool, b, season)
        h = 0.0 if neutral else cs[1] / 2
        return cs[0] + h + ra[0] - rb[1], cs[0] - h + rb[0] - ra[1], ra, rb, cs

    def update(self, c, pool, a, b, neutral, season, day, hs, as_):
        p = self.p[klass(c)]
        cs = self.comp(c, hs + as_)
        ph, pa, ra, rb, cs = self.expect(c, pool, a, b, neutral, season)
        e1 = max(-p.clip, min(p.clip, hs - ph))
        e2 = max(-p.clip, min(p.clip, as_ - pa))
        w = p.w_pre if c == PRESEASON else 1.0
        ka = (p.kmin + (p.k0 - p.kmin) * math.exp(-ra[2] / p.nh)) * w
        kb = (p.kmin + (p.k0 - p.kmin) * math.exp(-rb[2] / p.nh)) * w
        nc = self.newc[pool]
        for r, eo, ed in ((ra, e1, e2), (rb, e2, e1)):
            if r[5] == 0:  # newcomer: learn the pool's prior for unseen teams
                nc[0] += p.newc * (eo - nc[0])
                nc[1] += p.newc * (-ed - nc[1])
        ra[0] += ka * e1
        rb[1] -= kb * e1
        rb[0] += kb * e2
        ra[1] -= ka * e2
        cs[0] += p.a_mu * (e1 + e2) / 2 * (4 if cs[2] < 50 else 1)
        if not neutral:
            cs[1] += p.a_h * (e1 - e2) * (4 if cs[2] < 50 else 1)
        cs[2] += 1
        for r in (ra, rb):
            r[2] += 1
            r[4] = day
            r[5] += 1
        return ph, pa


# -------------------------------------------------------------------- feature pass
CTX = ["rm", "rt", "neutral", "rest_h", "rest_a", "b2b_h", "b2b_a", "g7_h", "g7_a", "road_h", "road_a",
       "n_h", "n_a", "ntot_h", "ntot_a", "form_h", "form_a", "pace_h", "pace_a", "three_h", "three_a",
       "comp_mu", "comp_h", "comp_n", "playoff", "month", "kl"]


def make_row(rater, ctx, c, home, away, neu, season, day, stage, month):
    pool = pool_of(c)
    ph, pa, ra, rb, cs = rater.expect(c, pool, home, away, neu, season)
    row = np.full(len(CTX), np.nan)
    ch, ca = ctx.get((pool, home)), ctx.get((pool, away))
    row[0], row[1], row[2] = ph - pa, ph + pa, float(neu)
    for off, cx, r in ((0, ch, ra), (1, ca, rb)):
        if cx is not None:
            rest = day - cx["last"]
            row[3 + off] = min(rest, 10)
            row[5 + off] = float(rest == 1)
            row[7 + off] = sum(1 for d0 in cx["recent"] if day - d0 <= 7)
            row[9 + off] = cx["road"]
            row[15 + off] = cx["form"]
            row[17 + off] = cx["pace"]
            row[19 + off] = cx["three"]
        row[11 + off] = min(r[2], 40)
        row[13 + off] = min(r[5], 200)
    row[21], row[22], row[23] = cs[0], cs[1], min(cs[2], 3000)
    row[24] = float(str(stage) not in ("REG", "REG2", "NBA_CUP", "PRESEASON", "GROUP", "TOP16"))
    row[25] = month
    row[26] = KL_ID[klass(c)]
    return ph, pa, row


KL_ID = {"nba": 0, "ncaa": 1, "wnba": 2, "other": 3}


def update_ctx(ctx, pool, t, day, home_side, neu, res, bx):
    cx = ctx.setdefault((pool, t), {"last": day, "recent": [], "road": 0, "form": 0.0, "pace": np.nan,
                                    "three": np.nan})
    cx["last"] = day
    cx["recent"] = cx["recent"][-6:] + [day]
    cx["road"] = 0 if (home_side or neu) else cx["road"] + 1
    cx["form"] = 0.8 * cx["form"] + 0.2 * res
    if bx is not None:
        cx["pace"] = bx[0] if np.isnan(cx["pace"]) else 0.85 * cx["pace"] + 0.15 * bx[0]
        cx["three"] = bx[1] if np.isnan(cx["three"]) else 0.85 * cx["three"] + 0.15 * bx[1]


def run(df: pd.DataFrame, params: dict[str, Params], box: dict | None = None, collect=True, probes=None,
        rater=None, ctx=None):
    """Sequential pass. Returns pre-game rating predictions and lagged context features, and the rater.

    df must be sorted by date and carry: day (ordinal), season, competition, home, away, hs, as_, neutral, stage.
    box: optional {(game_id, team_name): (poss, three_rate)} postgame stats, entering only after the game's day.
    probes: optional list of dicts (day, competition, home, away, neutral, season, stage, month) evaluated with
    the state as of the start of their day (only games dated earlier). Returns rows in probe order.
    """
    rater = rater or ScoreRater(params)
    ctx = {} if ctx is None else ctx
    n = len(df)
    out = np.full((n, len(CTX)), np.nan) if collect else None
    ph_all = np.empty(n)
    pa_all = np.empty(n)
    days = df.day.to_numpy()
    comps = df.competition.to_numpy()
    homes = df.home.to_numpy()
    aways = df.away.to_numpy()
    hss = df.hs.to_numpy(float)
    ass = df.as_.to_numpy(float)
    neus = df.neutral.to_numpy().astype(bool)
    seas = df.season.to_numpy()
    stages = df.stage.to_numpy()
    gids = df.game_id.to_numpy()
    undated = df.undated.to_numpy(int) if "undated" in df else np.zeros(n, int)   # results known only by a last possible day: they move ratings, not rest or form
    month = pd.to_datetime(df.date).dt.month.to_numpy() if n else []
    pr = sorted(range(len(probes or [])), key=lambda q: probes[q]["day"])
    prow = [None] * len(probes or [])
    pi = 0

    def flush_probes(upto):
        nonlocal pi
        while pi < len(pr) and probes[pr[pi]]["day"] <= upto:
            q = probes[pr[pi]]
            prow[pr[pi]] = make_row(rater, ctx, q["competition"], q["home"], q["away"], bool(q["neutral"]),
                                    q["season"], q["day"], q.get("stage", "REG"), q["month"])
            pi += 1

    i = 0
    while i < n:
        j = i
        while j < n and days[j] == days[i]:
            j += 1
        flush_probes(days[i])
        for k in range(i, j):
            if collect:
                ph, pa, out[k] = make_row(rater, ctx, comps[k], homes[k], aways[k], neus[k], seas[k], days[k],
                                          stages[k], month[k])
            else:
                ph, pa, *_ = rater.expect(comps[k], pool_of(comps[k]), homes[k], aways[k], neus[k], seas[k])
            ph_all[k], pa_all[k] = ph, pa
        for k in range(i, j):
            c = comps[k]
            pool = pool_of(c)
            ph, pa = ph_all[k], pa_all[k]
            rater.update(c, pool, homes[k], aways[k], neus[k], seas[k], days[k], hss[k], ass[k])
            if collect and not undated[k]:
                res = (hss[k] - ph) - (ass[k] - pa)
                for t, hside, r in ((homes[k], True, res), (aways[k], False, -res)):
                    update_ctx(ctx, pool, t, days[k], hside, neus[k], r,
                               None if box is None else box.get((gids[k], t)))
        i = j
    flush_probes(10 ** 9)
    if probes is not None:
        return ph_all, pa_all, out, rater, ctx, prow
    return ph_all, pa_all, out, rater


# -------------------------------------------------------------------- baseline (current approach)
def baseline_features(df: pd.DataFrame, window=18):
    """Reproduces ml/sport_models/engine.py design() for basketball without box fields."""
    import heapq
    n = len(df)
    teams, groups = {}, {}
    X = np.full((n, 1 + 2 + 1 + 2 * 11), np.nan)
    ok = np.zeros(n, bool)
    pending = []

    def blank(k):
        return {"n": 0, "last": 0, "rating": 0.0, "history": [None] * k, "surface": {}, "recent": []}

    def advance(t, vals, day, grp, inc, win):
        t["n"] += 1
        t["last"] = day
        t["recent"] = t["recent"][-12:] + [day]
        t["rating"] += inc
        t["surface"][grp] = t["surface"].get(grp, 0.0) + inc
        for q, x in enumerate(vals):
            old = t["history"][q]
            t["history"][q] = float(x if old is None else old + (x - old) / min(win, t["n"]))

    def side(t, day, grp):
        age = day - t["last"] if t["last"] else 30
        decay = 0.5 ** (max(age - 45, 0) / 220)
        return [t["rating"] * decay, t["surface"].get(grp, 0.0) * decay, math.log1p(min(100, t["n"])),
                math.log1p(min(age, 30)), sum(day - d0 <= 7 for d0 in t["recent"]), float(age > 45),
                *[np.nan if v is None else v for v in t["history"]]]

    days = df.day.to_numpy()
    for i, g in enumerate(df[["competition", "home", "away", "hs", "as_", "neutral"]].itertuples(index=False)):
        day = days[i]
        while pending and pending[0][0] <= day:
            _, _, a, b, lg, pf, pa, y, neu, grp, d0 = heapq.heappop(pending)
            change = 0.20 * (y - 1 / (1 + math.exp(-(a["rating"] - b["rating"] + (0.0 if neu else 0.22)))))
            advance(a, [pf, pa, pf - pa, abs(pf - pa), y], d0, grp, change, window)
            advance(b, [pa, pf, pa - pf, abs(pf - pa), 1 - y], d0, grp, -change, window)
            advance(lg, [pf + pa, pf - pa], d0, grp, 0.0, 200)
        pool = pool_of(g.competition)
        tp = teams.setdefault(pool, {})
        a = tp.setdefault(g.home, blank(5))
        b = tp.setdefault(g.away, blank(5))
        lg = groups.setdefault(g.competition, blank(2))
        L, R = side(a, day, g.competition), side(b, day, g.competition)
        X[i] = [float(not g.neutral), *[np.nan if v is None else v for v in lg["history"]], abs(L[0] - R[0]),
                *[v - w for v, w in zip(L, R)], *[v + w for v, w in zip(L, R)]]
        ok[i] = lg["n"] >= 50 and min(a["n"], b["n"]) >= 4
        heapq.heappush(pending, (day + 1, i, a, b, lg, g.hs, g.as_, float(g.hs > g.as_), bool(g.neutral),
                                 g.competition, day))
    return X, ok


def ridge_fit(x, y, alpha=120.0):
    count = np.maximum(1, np.isfinite(x).sum(axis=0))
    avg = np.nansum(x, axis=0) / count
    scale = np.sqrt(np.nansum((x - avg) ** 2, axis=0) / count)
    scale[scale < 1e-6] = 1.0
    z = np.nan_to_num((x - avg) / scale).clip(-5, 5)
    z1 = np.column_stack([z, np.ones(len(z))])
    reg = np.eye(z1.shape[1]) * alpha
    reg[-1, -1] = 0
    coef = np.linalg.solve(z1.T @ z1 + reg, z1.T @ y)
    return avg, scale, coef


def ridge_predict(m, x):
    avg, scale, coef = m
    z = np.nan_to_num((x - avg) / scale).clip(-5, 5)
    return np.column_stack([z, np.ones(len(z))]) @ coef
