"""Research library for the bookmaker-free cricket model (22 Dec 2026). Not imported by predict_free.py's serving path
except for the pure distribution helpers (dist_table, p_first, p_chase). No price or line is read anywhere here.

Every innings of every match gets two walk-forward means from the 17 Dec models (year-Y model fitted before Y): as if
it batted first (inns2 = 0) and, for early overs, as if it chased (inns2 = 1). One match gives two contract rows, one
per named side; `order` says whether that side really batted first. Pre-toss probability = 0.5 * first + 0.5 * chase.
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SPORT = HERE.parent
if str(SPORT) not in sys.path:
    sys.path.insert(0, str(SPORT))
import model as M  # noqa: E402

PRIV = Path(os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/cricket"))
KEYS = ("T20_total", "T20_p", "T20_o10", "ODI_total", "ODI_o10", "ODI_o5")
LAST = "2026-12-15"
QL = (0.80, 0.65, 0.50, 0.35, 0.20)
ZG = np.linspace(-7, 7, 2801)


# ------------------------------------------------------------------------------------------------ distributions
def dist_table(d):
    """Smoothed residual CDF of a dist {zq, bw} on the fixed grid ZG (interpolated later)."""
    from scipy.special import ndtr
    zq = np.asarray(d["zq"], float)
    return ndtr((ZG[:, None] - zq[None, :]) / d["bw"]).mean(1)


def F(tab, z):
    return np.interp(z, ZG, tab, left=0.0, right=1.0)


def Q(tab, u):
    keep = np.r_[True, np.diff(tab) > 1e-12]
    return np.interp(u, tab[keep], ZG[keep])


def sd_of(d, mu):
    return np.maximum(d["sd_a"] + d["sd_b"] * np.asarray(mu, float), d.get("sd_min", 3.0))


def p_first(tab, mu, sd, L):
    """P(Y > L) of an innings batting first (L: rows x lines, half points)."""
    return 1 - F(tab, (L - mu[:, None]) / sd[:, None])


NODES = 48


def p_chase(tab, muT, sdT, muU, sdU, rho, ov, L, tabU=None):
    """P(chaser's total > L). T = the defending total, U = the chaser's unconstrained innings, Gaussian copula rho.
    U > T ends the chase at T + 1 + overshoot. Exact in U, 48 equal-probability nodes in T."""
    from scipy.special import ndtr, ndtri
    tabU = tab if tabU is None else tabU
    u = (np.arange(NODES) + 0.5) / NODES
    a = ndtri(u)
    zt = Q(tab, u)
    c = math.sqrt(max(1 - rho * rho, 1e-9))
    tail = np.r_[np.cumsum(ov[::-1])[::-1], 0.0]           # P(overshoot >= k)
    out = np.zeros(L.shape)
    T = np.rint(np.maximum(muT[:, None] + sdT[:, None] * zt[None, :], 0))   # rows x nodes

    def sf(x, k):                                             # P(U > x | node k), x half point
        g = np.clip(F(tabU, (x - muU[:, None]) / sdU[:, None]), 1e-9, 1 - 1e-9)
        return 1 - ndtr((ndtri(g) - rho * a[k]) / c)

    for k in range(NODES):
        Tk = T[:, [k]]
        over = Tk > L                                          # target above the line: chaser needs U > L
        need = np.clip(np.ceil(L - Tk - 1).astype(int), 0, len(ov))   # runs past the target needed on the winning ball
        out += np.where(over, sf(L, k), sf(Tk + 0.5, k) * tail[need])
    return out / NODES


# ------------------------------------------------------------------------------------------------ data
def load():
    import pandas as pd
    t = pd.read_parquet(PRIV / "features.parquet")
    keep = t.date <= pd.Timestamp(LAST)                      # the Drive table also holds 7 matches of 16 Dec: clean-test days stay out
    assert not keep.iloc[int(keep.sum()):].any()             # sorted by date, so row numbers do not move
    t = t.loc[keep].reset_index(drop=True)
    n = len(t)
    t["year"] = t.date.dt.year
    t["day"] = t.date.map(lambda d: d.toordinal())
    t["inns2"] = (t.inns == 2).astype(float)
    t["y_pmain"] = np.select([t.fmt.eq("ODI"), t.fmt.eq("HUN")], [t.y_o10, t.y_o5], t.y_o6)
    t["valid_pmain"] = np.select([t.fmt.eq("ODI"), t.fmt.eq("HUN")], [t.valid_o10, t.valid_o5], t.valid_o6).astype(bool)
    assert n == len(t)
    return t


def committed():
    return json.loads((SPORT / "params" / "model_params.json").read_text())


def wf_means(t, years=range(2012, 2027)):
    """{key: (mu_first, mu_chase)} for every row of t with the year's walk-forward model (cached privately)."""
    f = HERE.parents[3] / "agents" / "bsb_cri" / "out" / "wf_means.npz"
    if f.exists():
        z = np.load(f)
        return {k: (z[k + "|f"][:len(t)], z[k + "|c"][:len(t)]) for k in KEYS}
    chosen = committed()["chosen"]
    year, odi = t.year.to_numpy(), t.fmt.eq("ODI").to_numpy()
    out = {}
    for key in KEYS:
        grp = odi if key.startswith("ODI") else ~odi
        a = np.full((2, len(t)), np.nan)
        for Y in years:
            p = PRIV / "wf_models" / f"{key}_{Y}.json"
            r = grp & (year == Y)
            if not p.exists() or not r.any():
                continue
            m = json.loads(p.read_text())[chosen[key]]
            X = np.array(t.loc[r, m["cols"]].to_numpy(float), copy=True)
            for i in (0, 1):
                if "inns2" in m["cols"]:
                    X[:, m["cols"].index("inns2")] = i
                a[i, r] = M.predict_mean(m, X)
        out[key] = (a[0], a[1])
        print("means", key, flush=True)
    np.savez_compressed(f, **{k + "|" + s: v for k, (x, y) in out.items() for s, v in (("f", x), ("c", y))})
    return out


def group_of(comp, gender, team_type, fmt):
    """Reporting group of a match."""
    c = str(comp).lower()
    if fmt == "ODI":
        return f"ODI {'women' if gender == 'female' else 'men'}"
    if "big bash" in c or "wbbl" in c or c == "bbl":
        return "WBBL" if gender == "female" else "BBL"
    if fmt == "HUN":
        return "Hundred"
    if team_type == "international":
        return "T20I women" if gender == "female" else "T20I men"
    return "T20 leagues women (other)" if gender == "female" else "T20 leagues men (other)"


def pairs(t, key):
    """Match rows (index of first innings a, second innings b), outcomes and validity of both contracts."""
    by = {(m, i): k for k, (m, i) in enumerate(zip(t.match_id, t.inns))}
    P = np.array([(by[(m, 1)], by[(m, 2)]) for (m, i) in by if i == 1 and (m, 2) in by])
    a, b = P[:, 0], P[:, 1]
    odi = t.fmt.eq("ODI").to_numpy()
    grp = odi if key.startswith("ODI") else (t.fmt.eq("T20").to_numpy() if key == "T20_o10" else ~odi)
    if key.endswith("total"):
        alloc = 50 if key.startswith("ODI") else 20
        y, v = t.y_total.to_numpy(float), t.valid_total.to_numpy(bool)
        tot, tr = t.total.to_numpy(float), t.target_runs.to_numpy(float)
        y1, v1, y2 = y[a], v[a], tot[b]
        v2 = (t.target_overs.to_numpy()[b] == alloc) & (t.sched_overs.to_numpy()[a] >= alloc) & (
            (tot[b] >= tr[b]) | t.allout.to_numpy()[b] | t.full_alloc.to_numpy()[b])
    else:
        c = {"T20_p": "pmain", "T20_o10": "o10", "ODI_o10": "o10", "ODI_o5": "o5"}[key]
        y, v = t["y_" + c].to_numpy(float), t["valid_" + c].to_numpy(bool)
        y1, v1, y2, v2 = y[a], v[a], y[b], v[b]
    ok = grp[a] & v1 & v2 & np.isfinite(y1) & np.isfinite(y2) & (t.date.to_numpy()[a] <= np.datetime64(LAST))
    a, b = a[ok], b[ok]
    g = [group_of(c, x, tt, f) for c, x, tt, f in zip(t.comp.to_numpy()[a], t.gender.to_numpy()[a],
                                                     t.team_type.to_numpy()[a], t.fmt.to_numpy()[a])]
    return dict(a=a, b=b, y1=y1[ok], y2=y2[ok], year=t.year.to_numpy()[a], mid=t.match_id.to_numpy()[a].astype(str),
                group=np.array(g))
