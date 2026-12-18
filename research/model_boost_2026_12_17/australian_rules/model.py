"""Australian rules model boost: features, rating engine, stage-2 regressions, outcome distributions.

Everything a game sees is known before it: ratings update after each game; a result is "known" the day after it was
played (date + 1). Stage-2 regressions and residual distributions are refitted each 1 January on earlier games only.

Pieces
  prep(d)              venue/travel/familiarity/rest features (prior games only) + quarter-length factor.
  rate(d, p)           attack/defence ratings in points (per competition), updated on a blend of actual points and
                       scoring-shot-expected points; drifting league mean; season regression; home edge from travel,
                       interstate status and ground familiarity (scaled to the competition's scoring level).
  stage2 features      rating projections + components + lagged form/statistics -> ridge / GBM for margin and total.
  ResidualModel        heteroscedastic scale + empirical standardized residual pairs (margin, total) from earlier years:
                       joint simulation of integer home/away scores; extra time for finals.
  baseline_*           the repository's current approach (ml/sport_models/engine.design + refresh/fit ridge +
                       engine.distribution kernel archive) on this same table.
"""
from __future__ import annotations

import bisect
import math
from datetime import date

import numpy as np
import pandas as pd

# ------------------------------------------------------------------ geography
CAPITAL = {  # lat, lon of the state's main AFL city
    "VIC": (-37.81, 144.96), "NSW": (-33.87, 151.21), "QLD": (-27.47, 153.03), "SA": (-34.93, 138.60),
    "WA": (-31.95, 115.86), "TAS": (-41.44, 147.14), "ACT": (-35.28, 149.13), "NT": (-12.46, 130.84),
    "NZ": (-41.29, 174.78), "CHN": (31.23, 121.47),
}


def km(a, b):
    (la1, lo1), (la2, lo2) = CAPITAL.get(a, CAPITAL["VIC"]), CAPITAL.get(b, CAPITAL["VIC"])
    p1, p2, dl = math.radians(la1), math.radians(la2), math.radians(lo2 - lo1)
    c = math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(dl)
    return 6371.0 * math.acos(max(-1.0, min(1.0, c)))


def length_factor(comp: str, d: str) -> float:
    """Playing-time factor: AFL 20-minute quarters (16 in 2020); AFLW 15-minute quarters to April 2022, 17 after."""
    if comp == "AFL":
        return 0.8 if d[:4] == "2020" else 1.0
    return 1.0 if d >= "2022-06-01" else 15.0 / 17.0


# ------------------------------------------------------------------ preparation
def prep(d: pd.DataFrame) -> pd.DataFrame:
    d = d.copy().sort_values(["date", "start_utc", "comp", "home"], na_position="first").reset_index(drop=True)
    d["day"] = [date.fromisoformat(x).toordinal() for x in d.date]
    d["known"] = d.day + 1
    d["year"] = d.date.str[:4].astype(int)
    d["margin"] = (d.hs - d.as_).astype(float)
    d["total"] = (d.hs + d.as_).astype(float)
    d["hshots"] = (d.hg + d.hb).astype(float)
    d["ashots"] = (d.ag + d.ab).astype(float)
    d["final"] = d.stage.eq("FINAL").astype(float)
    d["lenf"] = [length_factor(c, x) for c, x in zip(d.comp, d.date)]
    d["home_inter"] = (d.home_state != d.venue_state).astype(float)
    d["away_inter"] = (d.away_state != d.venue_state).astype(float)
    d["home_km"] = [km(a, b) for a, b in zip(d.home_state, d.venue_state)]
    d["away_km"] = [km(a, b) for a, b in zip(d.away_state, d.venue_state)]
    # familiarity = games at this venue in the previous 3 years (prior dates only); rest days; games this season
    seen_v: dict = {}
    last: dict = {}
    fam_h, fam_a, rest_h, rest_a = [], [], [], []
    for c, h, a, v, day in zip(d.comp, d.home, d.away, d.venue, d.day):
        out = []
        for t in (h, a):
            lst = seen_v.get((c, t, v), [])
            lo = bisect.bisect_left(lst, day - 3 * 365)
            hi = bisect.bisect_left(lst, day)
            out.append(hi - lo)
        fam_h.append(out[0])
        fam_a.append(out[1])
        for t, r in ((h, rest_h), (a, rest_a)):
            r.append(min(day - last.get((c, t), day - 60), 60))
        for t in (h, a):
            seen_v.setdefault((c, t, v), []).append(day)
            last[(c, t)] = day
    d["fam_h"], d["fam_a"] = fam_h, fam_a
    d["fam_diff"] = np.log1p(d.fam_h) - np.log1p(d.fam_a)
    d["rest_h"], d["rest_a"] = rest_h, rest_a
    d["rest_diff"] = np.clip(d.rest_h, 4, 14) - np.clip(d.rest_a, 4, 14)
    return d


# ------------------------------------------------------------------ rating engine
DEFAULT = dict(k=0.075, k_t=0.075, k_early=1.3, early_n=6, k_L=0.004, w_pts=0.2, regress=0.7, regress_t=0.7,
               new_team=-30.0, h0=0.0, h_inter=5.0, h_km=1.5, h_fam=3.0, gap=100, final_k=1.0)


def rate(d: pd.DataFrame, p: dict, return_state: bool = False):
    """Sequential attack/defence ratings per competition. Returns predicted home/away score (pre-game) and
    rating components. Updates use only the game itself, after it (no look-ahead)."""
    n = len(d)
    eh = np.empty(n)
    ea = np.empty(n)
    hga = np.empty(n)
    rdiff = np.empty(n)
    rsum = np.empty(n)
    Lcol = np.empty(n)
    comp = d.comp.to_numpy()
    home = d.home.to_numpy()
    away = d.away.to_numpy()
    day = d.day.to_numpy()
    hs = d.hs.to_numpy(float)
    as_ = d.as_.to_numpy(float)
    hsh = d.hshots.to_numpy(float)
    ash = d.ashots.to_numpy(float)
    lenf = d.lenf.to_numpy(float)
    hi = d.home_inter.to_numpy(float)
    ai = d.away_inter.to_numpy(float)
    hk = d.home_km.to_numpy(float)
    ak = d.away_km.to_numpy(float)
    fd = d.fam_diff.to_numpy(float)
    fin = d.final.to_numpy(float)
    k, k_early, early_n, k_L, w = p["k"], p["k_early"], p["early_n"], p["k_L"], p["w_pts"]
    regress, new_team, gap = p["regress"], p["new_team"], p["gap"]
    h0, h_inter, h_km, h_fam = p["h0"], p["h_inter"], p["h_km"], p["h_fam"]
    final_k = p.get("final_k", 1.0)
    k_t = p.get("k_t", k)
    k_L_w = p.get("k_L_w", p["k_L"])
    regress_t = p.get("regress_t", regress)
    L = {"AFL": 90.0, "AFLW": 34.0}
    PPS = {"AFL": 3.7, "AFLW": 3.2}
    REF = 90.0
    A: dict = {}
    D: dict = {}
    last: dict = {}
    nseas: dict = {}
    for i in range(n):
        c = comp[i]
        if c not in L:
            L[c] = 80.0
            PPS[c] = 3.6
        ths, tas = (c, home[i]), (c, away[i])
        for t in (ths, tas):
            if t not in A:
                A[t] = new_team / 2
                D[t] = new_team / 2
                last[t] = day[i]
                nseas[t] = 0
            elif day[i] - last[t] > gap:
                s_, t_ = (A[t] + D[t]) * regress, (A[t] - D[t]) * regress_t
                A[t], D[t] = (s_ + t_) / 2, (s_ - t_) / 2
                nseas[t] = 0
        Lc = L[c] * lenf[i]
        sc = Lc / REF
        H = sc * (h0 + h_inter * (ai[i] - hi[i]) + h_km * (ak[i] - hk[i]) / 1000.0 + h_fam * fd[i])
        mh = Lc + (A[ths] - D[tas]) * sc + H / 2
        ma = Lc + (A[tas] - D[ths]) * sc - H / 2
        eh[i], ea[i], hga[i], Lcol[i] = mh, ma, H, Lc
        rdiff[i] = ((A[ths] + D[ths]) - (A[tas] + D[tas])) * sc
        rsum[i] = ((A[ths] - D[ths]) + (A[tas] - D[tas])) * sc
        # observation: blend of actual points and shot-based points (accuracy regresses to the league rate)
        oh = w * hs[i] + (1 - w) * hsh[i] * PPS[c]
        oa = w * as_[i] + (1 - w) * ash[i] * PPS[c]
        e1 = (oh - mh) / sc
        e2 = (oa - ma) / sc
        fh = (k_early if nseas[ths] < early_n else 1.0) * (final_k if fin[i] else 1.0)
        fa = (k_early if nseas[tas] < early_n else 1.0) * (final_k if fin[i] else 1.0)
        em, et = e1 - e2, e1 + e2
        # strength (A+D) moves with the margin error, scoring tendency (A-D) with the total error
        A[ths] += fh * (k * em + k_t * et) / 2
        D[ths] += fh * (k * em - k_t * et) / 2
        A[tas] += fa * (-k * em + k_t * et) / 2
        D[tas] += fa * (-k * em - k_t * et) / 2
        L[c] += (k_L_w if c != "AFL" else k_L) * ((hs[i] + as_[i]) / 2 / lenf[i] - L[c])
        tot_sh = hsh[i] + ash[i]
        if tot_sh > 0:
            PPS[c] += 0.01 * ((hs[i] + as_[i]) / tot_sh - PPS[c])
        nseas[ths] += 1
        nseas[tas] += 1
        last[ths] = last[tas] = day[i]
    out = dict(eh=eh, ea=ea, hga=hga, rdiff=rdiff, rsum=rsum, L=Lcol)
    if return_state:
        return out, dict(A=A, D=D, L=L, PPS=PPS, last=last, nseas=nseas)
    return out


# ------------------------------------------------------------------ lagged form and statistics
def lagged(d: pd.DataFrame, stats: pd.DataFrame | None, r: dict, half=6.0):
    """Exponentially weighted team histories (half-life in games) of rating residuals and box statistics.
    Each game sees only earlier games."""
    n = len(d)
    comp, home, away = d.comp.to_numpy(), d.home.to_numpy(), d.away.to_numpy()
    resid_m = (d.margin.to_numpy() - (r["eh"] - r["ea"]))
    acc_h = d.hg.to_numpy(float) / np.maximum(d.hshots.to_numpy(float), 1)
    acc_a = d.ag.to_numpy(float) / np.maximum(d.ashots.to_numpy(float), 1)
    keys = ["i50_share", "clr_share", "cp_share", "tk_share"]
    S = {}
    if stats is not None and len(stats):
        st = stats.copy()
        st["k"] = list(zip(st.date, st.team))
        S = {kk: v for kk, v in zip(st.k, st[["inside_50s", "clearances", "contested_possessions", "tackles"]].to_numpy(float))}
    lam = 0.5 ** (1 / half)
    state: dict = {}
    F = np.full((n, 2, 2 + len(keys)), np.nan)
    pend = []
    dates = d.date.to_numpy()
    days = d.day.to_numpy()
    j = 0
    for i in range(n):
        while j < i and days[j] + 1 <= days[i]:
            # apply game j
            sh = S.get((dates[j], home[j]))
            sa = S.get((dates[j], away[j]))
            for side, t, rm, acc, mine, theirs in ((0, home[j], resid_m[j], acc_h[j], sh, sa), (1, away[j], -resid_m[j], acc_a[j], sa, sh)):
                key = (comp[j], t)
                s = state.setdefault(key, dict(w=0.0, v=np.zeros(2 + len(keys)), wv=np.zeros(2 + len(keys))))
                x = np.full(2 + len(keys), np.nan)
                x[0], x[1] = rm, acc
                if mine is not None and theirs is not None:
                    tot = mine + theirs
                    with np.errstate(invalid="ignore", divide="ignore"):
                        x[2:] = np.where(tot > 0, mine / tot, np.nan)
                ok = np.isfinite(x)
                s["v"] = s["v"] * lam
                s["wv"] = s["wv"] * lam
                s["v"][ok] += x[ok]
                s["wv"][ok] += 1.0
            j += 1
        for side, t in ((0, home[i]), (1, away[i])):
            s = state.get((comp[i], t))
            if s is not None:
                with np.errstate(invalid="ignore", divide="ignore"):
                    F[i, side] = np.where(s["wv"] > 0.5, s["v"] / s["wv"], np.nan)
    names = ["form_resid", "accuracy"] + keys
    out = {}
    for k_, nm in enumerate(names):
        out[nm + "_diff"] = F[:, 0, k_] - F[:, 1, k_]
        out[nm + "_sum"] = F[:, 0, k_] + F[:, 1, k_]
    return pd.DataFrame(out, index=d.index), state


def design(d: pd.DataFrame, r: dict, lag: pd.DataFrame | None):
    """Stage-2 design matrix (all pre-game)."""
    X = pd.DataFrame(index=d.index)
    X["m_rate"] = r["eh"] - r["ea"]
    X["t_rate"] = r["eh"] + r["ea"]
    X["hga"] = r["hga"]
    X["rdiff"] = r["rdiff"]
    X["rsum"] = r["rsum"]
    X["L"] = r["L"]
    X["final"] = d.final.to_numpy()
    X["inter_diff"] = (d.away_inter - d.home_inter).to_numpy()
    X["km_diff"] = (d.away_km - d.home_km).to_numpy() / 1000
    X["fam_diff"] = d.fam_diff.to_numpy()
    X["rest_diff"] = d.rest_diff.to_numpy()
    X["aflw"] = d.comp.eq("AFLW").astype(float).to_numpy()
    if lag is not None:
        for c in lag.columns:
            X[c] = lag[c].to_numpy()
    return X


# ------------------------------------------------------------------ outcome distribution
class ResidualModel:
    """Joint (margin, total) predictive distribution from earlier out-of-time residuals.

    margin = mu_m + s_m * z_m, total = mu_t + s_t * z_t, with (z_m, z_t) resampled as pairs from standardized earlier
    residuals (keeps blowout/total correlation and the tails), s = a + b * expected total (heteroscedastic).
    """

    def __init__(self, mu_m, mu_t, m, t, jitter=0.15):
        mu_m, mu_t, m, t = map(np.asarray, (mu_m, mu_t, m, t))
        rm, rt = m - mu_m, t - mu_t
        X = np.column_stack([np.ones_like(mu_t), mu_t])
        # mean absolute residual ~ linear in expected total; *sqrt(pi/2) -> sd for a normal-ish shape
        self.cm = np.linalg.lstsq(X, np.abs(rm), rcond=None)[0] * math.sqrt(math.pi / 2)
        self.ct = np.linalg.lstsq(X, np.abs(rt), rcond=None)[0] * math.sqrt(math.pi / 2)
        sm, st = self.scale(mu_t)
        self.z = np.column_stack([rm / sm, rt / st])
        self.z -= self.z.mean(axis=0)
        self.jitter = jitter

    def scale(self, mu_t):
        mu_t = np.asarray(mu_t, float)
        sm = np.maximum(self.cm[0] + self.cm[1] * mu_t, 0.15 * mu_t)
        st = np.maximum(self.ct[0] + self.ct[1] * mu_t, 0.08 * mu_t)
        return sm, st

    def to_json(self):
        return dict(cm=self.cm.tolist(), ct=self.ct.tolist(), z=np.round(self.z, 4).tolist(), jitter=self.jitter)

    @classmethod
    def from_json(cls, j):
        o = cls.__new__(cls)
        o.cm, o.ct, o.z, o.jitter = np.asarray(j["cm"]), np.asarray(j["ct"]), np.asarray(j["z"]), j["jitter"]
        return o

    def simulate(self, mu_m, mu_t, draws, rng, final=False, p_home=None):
        """Integer home/away scores, shape (draws,). Finals: level at the siren -> extra time (two short halves)."""
        sm, st = self.scale(mu_t)
        idx = rng.integers(0, len(self.z), draws)
        z = self.z[idx] + self.jitter * rng.standard_normal((draws, 2))
        m = mu_m + sm * z[:, 0]
        t = np.maximum(mu_t + st * z[:, 1], np.abs(m) + 2)
        h = np.round((t + m) / 2)
        a = np.round((t - m) / 2)
        h, a = np.maximum(h, 0), np.maximum(a, 0)
        if final:
            lvl = h == a
            while lvl.any():
                k = int(lvl.sum())
                # extra time ~ 6 minutes + time-on: about 7% of a game's scoring per side, edge from the pre-game margin
                share = 0.07
                eh_ = rng.poisson(max(share * (mu_t + mu_m) / 2, 0.5) / 3.7, k)
                ea_ = rng.poisson(max(share * (mu_t - mu_m) / 2, 0.5) / 3.7, k)
                gh = rng.binomial(eh_, 0.53)
                ga = rng.binomial(ea_, 0.53)
                h[lvl] += 6 * gh + (eh_ - gh)
                a[lvl] += 6 * ga + (ea_ - ga)
                lvl = h == a
        return h, a

    def _grids(self):
        if getattr(self, "_g", None) is None:
            from scipy.special import ndtr
            out = []
            for col in range(2):
                z = np.sort(self.z[:, col])
                z = z[:: max(1, len(z) // 3000)]
                h = max(self.jitter, 1e-3)
                grid = np.linspace(z[0] - 5 * h, z[-1] + 5 * h, 1201)
                cdf = np.zeros_like(grid)
                for chunk in np.array_split(z, max(1, len(z) // 500)):
                    cdf += ndtr((grid[:, None] - chunk[None, :]) / h).sum(axis=1)
                out.append((grid, cdf / len(z)))
            self._g = out
        return self._g

    def cdf_probs(self, mu_m, mu_t, km, kt):
        """P(margin > k), P(total > k) for half-point k by the jittered empirical z CDF (vectorised over games)."""
        (gm, cm), (gt, ct) = self._grids()
        sm, st = self.scale(mu_t)
        mu_m, mu_t = np.asarray(mu_m, float), np.asarray(mu_t, float)
        km, kt = np.asarray(km, float), np.asarray(kt, float)
        pm = 1 - np.interp((km[None, :] - mu_m[:, None]) / sm[:, None], gm, cm, left=0.0, right=1.0)
        pt = 1 - np.interp((kt[None, :] - mu_t[:, None]) / st[:, None], gt, ct, left=0.0, right=1.0)
        return pm, pt


# ------------------------------------------------------------------ baseline (repository's current approach)
def baseline_frame(d: pd.DataFrame, stats: pd.DataFrame | None):
    """The table in the shape ml.sport_models.engine.design expects, with the AFL box fields
    (scoring_shots, accuracy, inside_50_share, clearance_differential)."""
    b = pd.DataFrame({
        "competition": "Australian Football/" + d.comp, "group": "Australian Football/" + d.comp,
        "a": d.home, "b": d.away, "day": d.day, "known": d.known, "neutral": False,
        "pf": d.hs.astype(float), "pa": d.as_.astype(float), "u": d.margin, "v": d.total,
        "y": np.where(d.margin > 0, 1.0, np.where(d.margin < 0, 0.0, 0.5)), "date": d.date,
    })
    b["a_scoring_shots"], b["b_scoring_shots"] = d.hshots, d.ashots
    b["a_accuracy"] = d.hg / d.hshots.clip(lower=1)
    b["b_accuracy"] = d.ag / d.ashots.clip(lower=1)
    b["a_inside_50_share"] = b["b_inside_50_share"] = np.nan
    b["a_clearance_differential"] = b["b_clearance_differential"] = np.nan
    if stats is not None and len(stats):
        S = stats.set_index(["date", "team"])[["inside_50s", "clearances"]].astype(float)
        S = S[~S.index.duplicated(keep=False)]
        for side, team, opp in (("a", d.home, d.away), ("b", d.away, d.home)):
            mi = pd.MultiIndex.from_arrays([d.date, team])
            oi = pd.MultiIndex.from_arrays([d.date, opp])
            mine = S.reindex(mi).to_numpy()
            theirs = S.reindex(oi).to_numpy()
            with np.errstate(invalid="ignore", divide="ignore"):
                b[side + "_inside_50_share"] = mine[:, 0] / (mine[:, 0] + theirs[:, 0])
                b[side + "_clearance_differential"] = mine[:, 1] - theirs[:, 1]
    return b, ["scoring_shots", "accuracy", "inside_50_share", "clearance_differential"]


def league_recent(d: pd.DataFrame, half: float = 40.0) -> np.ndarray:
    """Exponentially weighted league mean total (per competition, per full-length game) over earlier games only
    (results known the day after), times this game's length factor."""
    n = len(d)
    out = np.full(n, np.nan)
    lam = 0.5 ** (1 / half)
    s, w = {}, {}
    comp, day, tot, lenf = d.comp.to_numpy(), d.day.to_numpy(), d.total.to_numpy(float), d.lenf.to_numpy(float)
    j = 0
    for i in range(n):
        while j < i and day[j] + 1 <= day[i]:
            c = comp[j]
            s[c] = s.get(c, 0.0) * lam + tot[j] / lenf[j]
            w[c] = w.get(c, 0.0) * lam + 1.0
            j += 1
        c = comp[i]
        if w.get(c, 0) > 5:
            out[i] = s[c] / w[c] * lenf[i]
    return out
