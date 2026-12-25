"""Stage-2 corrections on top of the best cricket model (MODEL agent, improvement round, 18 December 2026).

Research only. Pure numpy/pandas helpers shared by experiments.py (walk-forward selection and test), fit_final.py
(committed parameters) and predict_improved.py (prediction time). No network, no fitting on import.

The base model (../model.py, ../validate.py) gives, for every innings, a walk-forward mean mu of the target and a
predictive distribution: standardised residual quantiles zq with sd = a + b * mu. Stage 2 adds, all strictly lagged:

  residual states   exponentially weighted, shrunk means of the base model's OWN out-of-time relative residual
                    (y / mu - 1) by competition (fast and slow), by format family (fmt x gender x international), by
                    venue, by batting side and by bowling side, and the competition's season clock (days since its
                    previous game, games since the season started). These carry scoring inflation the level term has
                    not caught up with (T20 franchise-league era, Impact Player rule) and venue / team biases left after
                    the base model's own shrunk venue and team terms.
  mean correction   mu2 = mu * (1 + ridge(Z)), ridge fitted on earlier years' out-of-time rows only.
  scale correction  sd2 = sd(mu2) * s(Z), s = ridge on |z| (half-normal moment), clipped, earlier years only.
  shape             standardised residual quantiles re-estimated from earlier years after both corrections.
A residual state is updated only by innings whose result is known (the day after the game), using the walk-forward
mean of that innings' year, so a game on day D never sees its own or a later result.
"""
from __future__ import annotations

import math
import re

import numpy as np

# residual-state settings, fixed before any test (count-based half-lives in innings; k = shrinkage pseudo-count)
STATE_SPEC = {
    "comp_fast": dict(h=8.0, k=6.0),
    "comp_slow": dict(h=40.0, k=15.0),
    "fam": dict(h=150.0, k=30.0),
    "venue": dict(h=20.0, k=6.0),
    "bat": dict(h=12.0, k=5.0),
    "bowl": dict(h=12.0, k=5.0),
}
SEASON_GAP = 45   # days without a game in the competition that start a new season
RESID_COLS = ["r_comp_fast", "r_comp_slow", "r_fam", "r_venue", "r_bat", "r_bowl", "season_gap", "season_n"]


def venue_key(v: str) -> str:
    v = (v or "").split(",")[0].lower()
    v = re.sub(r"[^a-z0-9 ]", " ", v)
    v = re.sub(r"\b(the|cricket|ground|stadium|international|oval|park)\b", " ", v)
    return " ".join(v.split()) or "?"


RENAMED = {
    "Royal Challengers Bangalore": "Royal Challengers Bengaluru", "Kings XI Punjab": "Punjab Kings",
    "Delhi Daredevils": "Delhi Capitals", "Rising Pune Supergiants": "Rising Pune Supergiant",
    "Sharjah Warriors": "Sharjah Warriorz", "Manchester Originals": "Manchester Super Giants",
    "Northern Superchargers": "Sunrisers Leeds", "Oval Invincibles": "MI London",
    "Trinidad & Tobago Red Steel": "Trinbago Knight Riders", "St Lucia Zouks": "St Lucia Kings",
    "St Lucia Stars": "St Lucia Kings", "Barbados Tridents": "Barbados Royals",
}


def team_id(team: str, fmt: str, gender: str) -> str:
    return f"{RENAMED.get(team, team)}|{'T20' if fmt == 'HUN' else fmt}|{gender}"


def fam_id(fmt: str, gender: str, intl: bool) -> str:
    return f"{'T20' if fmt == 'HUN' else fmt}|{gender}|{int(bool(intl))}"


def blank() -> dict:
    return {name: {} for name in STATE_SPEC} | {"season": {}}


def _get(state, name, key):
    s = state[name].get(key)
    if not s:
        return 0.0
    return s[0] / (s[1] + STATE_SPEC[name]["k"])


def row_features(state: dict, comp: str, fam: str, venue: str, bat: str, bowl: str, day: int,
                 venue_known: bool = True) -> list[float]:
    """Stage-2 residual features for one innings (state holds results of days before `day` only)."""
    se = state["season"].get(comp)
    gap = max(min(day - se[0], 365), 0) if se else 365   # 0 when a live state already holds later games
    n_season = (0 if gap > SEASON_GAP else se[1]) if se else 0
    return [_get(state, "comp_fast", comp), _get(state, "comp_slow", comp), _get(state, "fam", fam),
            _get(state, "venue", venue) if venue_known else 0.0, _get(state, "bat", bat), _get(state, "bowl", bowl),
            math.log1p(gap), math.log1p(n_season)]


def update(state: dict, comp: str, fam: str, venue: str, bat: str, bowl: str, day: int, r: float | None):
    """Add one finished innings (relative residual r of the base model's walk-forward mean; None = no result)."""
    se = state["season"].get(comp)
    if se is None or day - se[0] > SEASON_GAP:
        state["season"][comp] = [day, 1]
    else:
        state["season"][comp] = [day, se[1] + 1]
    if r is None or not math.isfinite(r):
        return
    r = max(min(r, 1.0), -0.8)
    for name, key in (("comp_fast", comp), ("comp_slow", comp), ("fam", fam), ("venue", venue), ("bat", bat),
                      ("bowl", bowl)):
        dec = 1 - 1 / STATE_SPEC[name]["h"]
        s = state[name].get(key)
        if s is None:
            state[name][key] = [r, 1.0]
        else:
            state[name][key] = [s[0] * dec + r, s[1] * dec + 1.0]


# --------------------------------------------------------------------------------------------- distributions
def ndtr(x):
    from scipy.special import ndtr as _n
    return _n(x)


def cdf(zq, bw, x):
    """Smoothed empirical CDF (same as model.cdf, vectorised with scipy's ndtr)."""
    zq = np.asarray(zq, float)
    x = np.atleast_1d(np.asarray(x, float)).ravel()
    out = np.empty(len(x))
    for s in range(0, len(x), 20000):
        out[s:s + 20000] = ndtr((x[s:s + 20000, None] - zq[None, :]) / bw).mean(1)
    return out


def sd_of(d: dict, mu):
    return np.maximum(d["sd_a"] + d["sd_b"] * np.asarray(mu, float), d.get("sd_min", 3.0))


def make_dist(resid, mu, bw=0.12):
    """As ../validate.make_dist: sd = a + b mu by least squares on |resid|, smoothed empirical shape."""
    resid, mu = np.asarray(resid, float), np.asarray(mu, float)
    A = np.column_stack([np.ones_like(mu), mu])
    a, b = np.linalg.lstsq(A, np.abs(resid) * math.sqrt(math.pi / 2), rcond=None)[0]
    d = {"sd_a": float(a), "sd_b": float(b), "sd_min": 3.0, "bw": bw}
    z = resid / sd_of(d, mu)
    d["zq"] = np.round(np.quantile(z, np.linspace(0.0005, 0.9995, 1000)), 5).tolist()
    d["n"] = int(len(z))
    return d


# --------------------------------------------------------------------------------------------- stage-2 model
def design(Z: np.ndarray, spec: dict) -> np.ndarray:
    Z = np.where(np.isfinite(Z), Z, np.asarray(spec["med"])[None, :])
    return (Z - np.asarray(spec["mu"])) / np.asarray(spec["sd"])


def apply(m: dict, mu, Zm, Zs):
    """(mu2, sd2) for base means mu and stage-2 inputs (mean inputs Zm, scale inputs Zs; None when unused)."""
    mu = np.asarray(mu, float)
    mu2 = mu.copy()
    if m.get("mean"):
        mm = m["mean"]
        corr = design(Zm, mm) @ np.asarray(mm["coef"]) + mm["b"]
        mu2 = mu * (1 + np.clip(corr, -mm["clip"], mm["clip"]))
    sd2 = sd_of(m["dist"], mu2)
    if m.get("scale"):
        ms = m["scale"]
        s = design(Zs, ms) @ np.asarray(ms["coef"]) + ms["b"]
        sd2 = sd2 * np.clip(s, ms["lo"], ms["hi"])
    return mu2, sd2


def p_over(m: dict, mu2, sd2, L):
    """P(Y > line) for rows of a line matrix L (half-point lines) or integer lines (continuity +-0.5 outside)."""
    L = np.asarray(L, float)
    if L.ndim == 1:
        L = L[:, None]
    x = ((L - mu2[:, None]) / sd2[:, None]).ravel()
    return (1 - cdf(m["dist"]["zq"], m["dist"]["bw"], x)).reshape(L.shape)


def prob_over(m: dict, mu2: float, sd2: float, line: float) -> tuple[float, float]:
    """(P(Y > line), P(Y == line)) for one innings (integer lines push), as model.prob_over."""
    zq, bw = m["dist"]["zq"], m["dist"]["bw"]
    if float(line) == int(line):
        hi = 1 - cdf(zq, bw, [(line + 0.5 - mu2) / sd2])[0]
        lo = 1 - cdf(zq, bw, [(line - 0.5 - mu2) / sd2])[0]
        return float(hi), float(lo - hi)
    return float(1 - cdf(zq, bw, [(line - mu2) / sd2])[0]), 0.0
