"""Soccer model: online dynamic Poisson ratings (stage 1) + gradient-boosted Poisson mean correction (stage 2) +
calibrated count distributions for first-half goals, 90-minute goals and corners.

Stage 1 walks the games in date order. Every game of a date is predicted from the state left by earlier dates only
(results are treated as known the day after the game), then the date's results update the state:
  log lam_home = mu[c] + home[c]*(1-neutral) + att[h] - dfn[a] + (S[pool h] - S[pool a]) / 2
  log lam_away = mu[c] + att[a] - dfn[h] + (S[pool a] - S[pool h]) / 2
  first-half mean = sigmoid(fh[c] + fht[h] + fht[a]) * (lam_home + lam_away)
  corners: log cor_home = cm[c] + chome[c] + catt[h] - cdef[a]; log cor_away = cm[c] + catt[a] - cdef[h]
Updates are Poisson score (gradient) steps; a team's step shrinks with its games played; long breaks pull ratings
back toward zero; competition parameters learn slowly. S is a strength offset per country pool learned only from
games between clubs of different pools (European and continental cups).

Stage 2 (HistGradientBoostingRegressor, Poisson loss) refits each 1 January on earlier games only and predicts the
three means from stage-1 outputs and lagged team form (exponentially weighted goals, half-time goals, corners,
shots). Distribution: negative binomial with dispersion and a logit (Platt) recalibration per family, both fitted on
earlier years only.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict

import numpy as np
import pandas as pd
from scipy import special, stats

FAMILIES = ("fh", "ft", "corners")


@dataclass
class Params:
    k_team: float = 0.045       # base step for team attack/defence (log scale per goal of error)
    k_new: float = 0.10         # extra step for teams with few games (decays with games played)
    n_half: float = 12.0        # games for the extra step to halve
    k_mu: float = 0.004         # competition mean step
    k_home: float = 0.002       # competition home edge step
    k_pool: float = 0.02        # country-pool strength step (cross-pool games only)
    tau_break: float = 400.0    # days: a long break shrinks ratings by exp(-(gap-60)/tau)
    k_fh: float = 0.004         # competition first-half share step
    k_fht: float = 0.003        # team first-half tendency step
    k_ct: float = 0.020         # team corner step
    k_cm: float = 0.003         # competition corner mean step
    new_att: float = -0.05      # prior for a team's first game in a competition pool
    ew: float = 0.08            # EWMA weight for form features
    mu0: float = 0.30           # log goals per team at a new competition (~1.35)
    home0: float = 0.12
    fh0: float = -0.22          # logit first-half share (~0.445)
    cm0: float = 1.62           # log corners per team (~5.0)
    chome0: float = 0.10


def encode(d: pd.DataFrame):
    """Integer-coded arrays for the rating loop. Pools = the country part of a team key."""
    teams = pd.Index(sorted(set(d.kh) | set(d.ka)))
    comps = pd.Index(sorted(d.comp.unique()))
    pools = pd.Index(sorted({k.split("|", 1)[0] for k in teams}))
    tpool = np.array([pools.get_loc(k.split("|", 1)[0]) for k in teams])
    e = dict(
        h=teams.get_indexer(d.kh), a=teams.get_indexer(d.ka), c=comps.get_indexer(d.comp),
        day=(d.date.values.astype("datetime64[D]").astype(np.int64)), neutral=d.neutral.fillna(0).to_numpy(int),
        fth=d.ft_h.to_numpy(float), fta=d.ft_a.to_numpy(float), hth=d.ht_h.to_numpy(float), hta=d.ht_a.to_numpy(float),
        ch=d.c_h.to_numpy(float), ca=d.c_a.to_numpy(float), sh=d.s_h.to_numpy(float), sa=d.s_a.to_numpy(float),
        sth=d.st_h.to_numpy(float), sta=d.st_a.to_numpy(float), tpool=tpool,
        # played, but its goals must not be fitted: cup seasons without the ties that went to extra time (23 December 2026)
        blank=d["goals_blank"].to_numpy(bool) if "goals_blank" in d else np.zeros(len(d), bool),
        # day known only between date_from and date (25 December 2026): the row stands on the last possible day
        bnd=d["bounded"].to_numpy(bool) if "bounded" in d else np.zeros(len(d), bool),
    )
    e["dfr"] = np.where(e["bnd"], d["date_from"].values.astype("datetime64[D]").astype(np.int64), e["day"]) if e["bnd"].any() else e["day"]
    return e, teams, comps, pools


FORM = ("gf", "ga", "hf", "ha", "cf", "ca", "sf", "sa", "tf", "ta")  # goals, half-time goals, corners, shots, on target


def run(e, P: Params, state=None, upto=None, record=True):
    """Walk all games; return pre-game outputs (dict of arrays) and the final state."""
    n = len(e["h"])
    nt, nc = len(e["tpool"]), int(e["c"].max()) + 1 if n else 0
    if state is None:
        state = new_state(nt, nc, int(e["tpool"].max()) + 1, P)
    att, dfn, fht, catt, cdef = state["att"], state["dfn"], state["fht"], state["catt"], state["cdef"]
    ng, last, cng = state["ng"], state["last"], state["cng"]
    mu, home, fh, cm, chome, S = state["mu"], state["home"], state["fh"], state["cm"], state["chome"], state["S"]
    cn, ccn, fhn = state["cn"], state["ccn"], state["fhn"]
    form = state["form"]
    und = state.setdefault("und", [False] * nt)      # True: the last game on file is a bounded one, so the rest days are not known
    tpool = e["tpool"]
    H, A, C, DAY, NEU = e["h"].tolist(), e["a"].tolist(), e["c"].tolist(), e["day"].tolist(), e["neutral"].tolist()
    FTH, FTA, HTH, HTA = e["fth"].tolist(), e["fta"].tolist(), e["hth"].tolist(), e["hta"].tolist()
    CH, CA, SH, SA, STH, STA = (e[k].tolist() for k in ("ch", "ca", "sh", "sa", "sth", "sta"))
    BLANK = e["blank"].tolist() if "blank" in e else [False] * n
    BND = e["bnd"].tolist() if "bnd" in e else [False] * n
    DFR = e["dfr"].tolist() if "dfr" in e else DAY

    def rest(t, d0):
        if last[t] <= 0:
            return 30
        gap = d0 - last[t]
        return min(max(gap, 7), 30) if und[t] else min(gap, 30)      # at least `gap` days after a bounded game; 7 = usual
    out = {k: np.full(n, np.nan) for k in ("lh", "la", "lfh", "fhs", "lch", "lca", "mu", "home", "cm", "S_d", "ngh", "nga",
                                           "cngh", "cnga", "resth", "resta", "cn", "ccn", "fhn")} if record else None
    if record:
        for k in FORM:
            out["h_" + k] = np.full(n, np.nan)
            out["a_" + k] = np.full(n, np.nan)
    k_team, k_new, n_half, tau = P.k_team, P.k_new, P.n_half, P.tau_break
    ew = P.ew
    i = 0
    stop = n if upto is None else upto
    exp, isnan = math.exp, math.isnan
    while i < stop:
        d0 = DAY[i]
        j = i
        while j < stop and DAY[j] == d0:
            j += 1
        # break shrink, then predictions for the whole date
        for g in range(i, j):
            if BND[g]:
                continue
            for t in (H[g], A[g]):
                if last[t] > 0:
                    gap = d0 - last[t]
                    if gap > 60:
                        f = exp(-(gap - 60) / tau)
                        att[t] *= f; dfn[t] *= f; fht[t] *= f; catt[t] *= f; cdef[t] *= f
                        last[t] = d0 - 60
                elif ng[t] == 0:
                    att[t] = P.new_att; dfn[t] = P.new_att
        preds = []
        for g in range(i, j):
            if BND[g]:
                preds.append((0.0,) * 6)
                continue
            h, a, c = H[g], A[g], C[g]
            sd = (S[tpool[h]] - S[tpool[a]]) * 0.5
            ho = home[c] * (1 - NEU[g])
            lh = exp(mu[c] + ho + att[h] - dfn[a] + sd)
            la = exp(mu[c] + att[a] - dfn[h] - sd)
            z = fh[c] + fht[h] + fht[a]
            s = 1.0 / (1.0 + exp(-z))
            lch = exp(cm[c] + chome[c] * (1 - NEU[g]) + catt[h] - cdef[a])
            lca = exp(cm[c] + catt[a] - cdef[h])
            preds.append((lh, la, s, lch, lca, sd))
            if record:
                out["lh"][g] = lh; out["la"][g] = la; out["fhs"][g] = s; out["lfh"][g] = s * (lh + la)
                out["lch"][g] = lch; out["lca"][g] = lca; out["mu"][g] = mu[c]; out["home"][g] = ho
                out["cm"][g] = cm[c]; out["S_d"][g] = sd; out["ngh"][g] = ng[h]; out["nga"][g] = ng[a]
                out["cngh"][g] = cng[h]; out["cnga"][g] = cng[a]
                out["resth"][g] = rest(h, d0)
                out["resta"][g] = rest(a, d0)
                out["cn"][g] = cn[c]; out["ccn"][g] = ccn[c]; out["fhn"][g] = fhn[c]
                fh_, fa_ = form[h], form[a]
                for q, k in enumerate(FORM):
                    out["h_" + k][g] = fh_[q]
                    out["a_" + k][g] = fa_[q]
        # updates
        seen = set()
        for g, (lh, la, s, lch, lca, sd) in zip(range(i, j), preds):
            h, a, c = H[g], A[g], C[g]
            yh, ya = FTH[g], FTA[g]
            goals = not (isnan(yh) or isnan(ya))
            if not goals and not BLANK[g]:
                continue   # query row (no result): predicted, never learned from
            if BND[g]:
                # one after the other from the ratings of this moment: a whole season may stand on one day
                for t in (h, a):
                    if last[t] > 0:
                        gap = DFR[g] - last[t]       # idle time that is certain
                        if gap > 60:
                            f = exp(-(gap - 60) / tau)
                            att[t] *= f; dfn[t] *= f; fht[t] *= f; catt[t] *= f; cdef[t] *= f
                    elif ng[t] == 0:
                        att[t] = P.new_att; dfn[t] = P.new_att
                    last[t] = max(last[t], DFR[g])
                    seen.add(t)
                sd = (S[tpool[h]] - S[tpool[a]]) * 0.5
                lh = exp(mu[c] + home[c] * (1 - NEU[g]) + att[h] - dfn[a] + sd)
                la = exp(mu[c] + att[a] - dfn[h] - sd)
            if goals:
                eh, ea = yh - lh, ya - la
                kh = k_team + k_new * 0.5 ** (ng[h] / n_half)
                ka = k_team + k_new * 0.5 ** (ng[a] / n_half)
                att[h] += kh * eh; dfn[h] -= kh * ea
                att[a] += ka * ea; dfn[a] -= ka * eh
                km = P.k_mu * (1 + 20 * 0.5 ** (cn[c] / 50))
                mu[c] += km * (eh + ea) * 0.5
                if NEU[g] == 0:
                    home[c] += P.k_home * (1 + 20 * 0.5 ** (cn[c] / 50)) * (eh - ea) * 0.5
                ph, pa = tpool[h], tpool[a]
                if ph != pa:
                    S[ph] += P.k_pool * (eh - ea) * 0.5
                    S[pa] -= P.k_pool * (eh - ea) * 0.5
                cn[c] += 1
                ng[h] += 1; ng[a] += 1
            if BND[g]:
                for t, x, y in ((h, yh, ya), (a, ya, yh)):
                    f = form[t]
                    for q, v in ((0, x), (1, y)):
                        if not isnan(v):
                            f[q] = v if isnan(f[q]) else f[q] + ew * (v - f[q])
                continue
            last[h] = DAY[g]; last[a] = DAY[g]; und[h] = und[a] = False
            xh, xa = HTH[g], HTA[g]
            have_ht = goals and not (isnan(xh) or isnan(xa))
            if have_ht:
                y = xh + xa
                tot = lh + la
                # gradient of Poisson log-lik wrt logit share: (y - s*tot) * (1 - s)
                gr = (y - s * tot) * (1 - s)
                fh[c] += P.k_fh * (1 + 20 * 0.5 ** (fhn[c] / 50)) * gr
                fht[h] += P.k_fht * gr; fht[a] += P.k_fht * gr
                fhn[c] += 1
            xch, xca = CH[g], CA[g]
            have_c = not (isnan(xch) or isnan(xca))
            if have_c:
                ech, eca = xch - lch, xca - lca
                kc = P.k_ct * (1 + 3 * 0.5 ** (cng[h] / n_half)) / 5.0
                kc2 = P.k_ct * (1 + 3 * 0.5 ** (cng[a] / n_half)) / 5.0
                catt[h] += kc * ech; cdef[h] -= kc * eca
                catt[a] += kc2 * eca; cdef[a] -= kc2 * ech
                kcm = P.k_cm * (1 + 20 * 0.5 ** (ccn[c] / 50)) / 5.0
                cm[c] += kcm * (ech + eca) * 0.5
                if NEU[g] == 0:
                    chome[c] += kcm * (ech - eca) * 0.5
                ccn[c] += 1
                cng[h] += 1; cng[a] += 1
            # form (EWMA); NaN-aware
            for t, vals in ((h, (yh, ya, xh, xa, xch, xca, SH[g], SA[g], STH[g], STA[g])),
                            (a, (ya, yh, xa, xh, xca, xch, SA[g], SH[g], STA[g], STH[g]))):
                f = form[t]
                for q in range(10):
                    v = vals[q]
                    if not isnan(v):
                        f[q] = v if isnan(f[q]) else f[q] + ew * (v - f[q])
        for t in seen:
            if last[t] < d0:
                last[t] = d0; und[t] = True
        i = j
    return out, state


def new_state(nt, nc, npool, P: Params):
    return dict(att=[0.0] * nt, dfn=[0.0] * nt, fht=[0.0] * nt, catt=[0.0] * nt, cdef=[0.0] * nt, ng=[0] * nt,
                cng=[0] * nt, last=[0] * nt, mu=[P.mu0] * nc, home=[P.home0] * nc, fh=[P.fh0] * nc, cm=[P.cm0] * nc,
                chome=[P.chome0] * nc, S=[0.0] * npool, cn=[0] * nc, ccn=[0] * nc, fhn=[0] * nc,
                form=[[float("nan")] * 10 for _ in range(nt)])


# ----------------------------------------------------------------------------- stage 2 features
def features(o: dict, d: pd.DataFrame) -> pd.DataFrame:
    X = pd.DataFrame({
        "llh": np.log(o["lh"]), "lla": np.log(o["la"]), "lsum": np.log(o["lh"] + o["la"]),
        "ldiff": np.log(o["lh"]) - np.log(o["la"]), "lfh": np.log(o["lfh"]), "fhs": o["fhs"],
        "llch": np.log(o["lch"]), "llca": np.log(o["lca"]), "mu": o["mu"], "home": o["home"], "cm": o["cm"],
        "S_d": o["S_d"], "ngh": np.log1p(o["ngh"]), "nga": np.log1p(o["nga"]), "cngh": np.log1p(o["cngh"]),
        "cnga": np.log1p(o["cnga"]), "resth": o["resth"], "resta": o["resta"], "cn": np.log1p(o["cn"]),
        "ccn": np.log1p(o["ccn"]), "fhn": np.log1p(o["fhn"]),
        "month": d.date.dt.month.to_numpy(), "neutral": d.neutral.fillna(0).to_numpy(float),
        "women": d.women.to_numpy(float), "intl": d.intl_club.to_numpy(float), "cup": d.cup.to_numpy(float),
    })
    for k in FORM:
        X["h_" + k] = o["h_" + k]
        X["a_" + k] = o["a_" + k]
    X["form_tot"] = X.h_gf + X.h_ga + X.a_gf + X.a_ga
    X["form_cor"] = X.h_cf + X.h_ca + X.a_cf + X.a_ca
    return X


# ----------------------------------------------------------------------------- distributions
def nb_pmf_grid(mean, r, kmax):
    """P(X = 0..kmax) for negative binomial with mean and size r (r=inf -> Poisson). Vectorised over mean."""
    mean = np.asarray(mean, float)[:, None]
    k = np.arange(kmax + 1)[None, :]
    if r is None or not np.isfinite(r) or r > 1e6:
        return stats.poisson.pmf(k, mean)
    p = r / (r + mean)
    return stats.nbinom.pmf(k, r, p)


def over_prob(mean, r, line, kmax=None):
    """P(X > line) and P(X == line) (push when line integer)."""
    line = float(line)
    kmax = kmax or int(max(40, line * 3 + 10))
    pmf = nb_pmf_grid(mean, r, kmax)
    cdf = np.cumsum(pmf, axis=1)
    fl = int(math.floor(line))
    under_eq = cdf[:, min(fl, kmax)]
    push = pmf[:, fl] if abs(line - fl) < 1e-9 else np.zeros(len(pmf))
    over = 1 - under_eq
    return np.clip(over, 1e-9, 1 - 1e-9), push


def platt_apply(p, ab):
    a, b = ab
    z = special.logit(np.clip(p, 1e-9, 1 - 1e-9))
    return special.expit(a + b * z)


def platt_fit(p, y, w=None):
    """Logistic recalibration logit(p') = a + b*logit(p); tiny ridge toward identity."""
    from scipy.optimize import minimize
    z = special.logit(np.clip(p, 1e-6, 1 - 1e-6))
    w = np.ones_like(z) if w is None else w

    def f(t):
        q = special.expit(t[0] + t[1] * z)
        ll = -(w * (y * np.log(q + 1e-12) + (1 - y) * np.log(1 - q + 1e-12))).sum()
        return ll + 10.0 * (t[0] ** 2 + (t[1] - 1) ** 2)
    r = minimize(f, [0.0, 1.0], method="L-BFGS-B")
    return tuple(float(v) for v in r.x)


def fit_dispersion(mean, y, grid=(2, 3, 5, 8, 12, 20, 35, 60, 100, 200, 1e9)):
    """NB size r maximising log-likelihood of counts y given means (r=1e9 ~ Poisson)."""
    best, br = -np.inf, 1e9
    y = np.asarray(y, int)
    for r in grid:
        if r >= 1e8:
            ll = stats.poisson.logpmf(y, mean).sum()
        else:
            ll = stats.nbinom.logpmf(y, r, r / (r + mean)).sum()
        if ll > best:
            best, br = ll, r
    return float(br)
