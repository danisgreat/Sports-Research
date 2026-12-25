"""Walk-forward fitting of the bookmaker-free cricket variants (research; writes only private or results files).

For year Y everything is fitted on innings before 1 January Y; residual states and joint ratings use innings before the
game day / the game's month. See plan.md for the variant list and the keep rule, run_free.py for the comparisons."""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import free_lab as L  # noqa: E402

FIRST_Y = 2013
SPEC = {"comp_fast": (8.0, 6.0), "comp_slow": (40.0, 15.0), "fam": (150.0, 30.0), "venue": (20.0, 6.0),
        "bat": (12.0, 5.0), "bowl": (12.0, 5.0)}      # half-life, shrinkage (the 18 Dec branch's fixed settings)
SEASON_GAP = 45


# ------------------------------------------------------------------------------------------------ residual states
def blank():
    return {k: {} for k in SPEC} | {"season": {}}


def _get(st, name, key):
    s = st[name].get(key)
    return s[0] / (s[1] + SPEC[name][1]) if s else 0.0


def state_row(st, ids, day, gap=None):
    """ids: dict comp, fam, venue, bat, bowl. gap overrides the days since the competition's previous game."""
    se = st["season"].get(ids["comp"])
    g = max(min(day - se[0], 365), 0) if se else 365
    if gap is not None:
        g = gap
    n = (0 if g > SEASON_GAP else se[1]) if se else 0
    return [_get(st, "comp_fast", ids["comp"]), _get(st, "comp_slow", ids["comp"]), _get(st, "fam", ids["fam"]),
            _get(st, "venue", ids["venue"]) if ids["venue"] != "?" else 0.0, _get(st, "bat", ids["bat"]),
            _get(st, "bowl", ids["bowl"]), math.log1p(g), math.log1p(n)]


def state_update(st, ids, day, r):
    c = ids["comp"]
    se = st["season"].get(c)
    st["season"][c] = [day, 1] if se is None or day - se[0] > SEASON_GAP else [day, se[1] + 1]
    if r is None or not math.isfinite(r):
        return
    r = max(min(r, 1.0), -0.8)
    for name, key in (("comp_fast", c), ("comp_slow", c), ("fam", ids["fam"]), ("venue", ids["venue"]),
                      ("bat", ids["bat"]), ("bowl", ids["bowl"])):
        dec = 1 - 1 / SPEC[name][0]
        s = st[name].get(key)
        st[name][key] = [r, 1.0] if s is None else [s[0] * dec + r, s[1] * dec + 1.0]


def ids_of(t):
    M = L.M
    f2 = ["T20" if f == "HUN" else f for f in t.fmt]
    intl = t.team_type.eq("international").to_numpy()
    return dict(comp=t.comp.astype(str).to_numpy(), fam=np.array([f"{f}|{g}|{int(i)}" for f, g, i in zip(f2, t.gender, intl)]),
                venue=np.array([M.venue_key(v if isinstance(v, str) else "") for v in t.venue]),
                bat=np.array([f"{M.canon(a)}|{f}|{g}" for a, f, g in zip(t.bat, f2, t.gender)]),
                bowl=np.array([f"{M.canon(a)}|{f}|{g}" for a, f, g in zip(t.bowl, f2, t.gender)]))


def states(t, ids, r, have):
    """Lagged residual-state features for every row; also the final state."""
    day = t.day.to_numpy()
    order = np.lexsort((t.inns.to_numpy(), day))
    Z = np.zeros((len(t), 8))
    st = blank()
    names = list(ids)
    rows = list(zip(*[ids[k] for k in names]))
    i = 0
    while i < len(order):
        j = i
        while j < len(order) and day[order[j]] == day[order[i]]:
            j += 1
        for q in order[i:j]:
            Z[q] = state_row(st, dict(zip(names, rows[q])), day[q])
        for q in order[i:j]:
            state_update(st, dict(zip(names, rows[q])), day[q], r[q] if have[q] else None)
        i = j
    return Z, st


# ------------------------------------------------------------------------------------------------ joint ridge ratings
LAM = {"comp": 15.0, "bat": 20.0, "bowl": 20.0, "venue": 20.0}
HALF = 365.0
YEARS_BACK = 4


def joint_fit(ids, inns2, day, r, rows, now):
    """Decayed ridge on r = comp + bat + bowl + venue + inns2 effects, all solved together. Returns {effect: {id: value}}."""
    from scipy.sparse import coo_matrix
    w = np.exp2(-(now - day[rows]) / HALF)
    maps, off = {}, 1
    I, J = [np.arange(len(rows))], [np.zeros(len(rows), int)]
    V = [np.ones(len(rows))]
    for e in LAM:
        u, inv = np.unique(ids[e][rows], return_inverse=True)
        maps[e] = (u, off)
        I.append(np.arange(len(rows)))
        J.append(off + inv)
        V.append(np.ones(len(rows)))
        off += len(u)
    I.append(np.arange(len(rows)))
    J.append(np.full(len(rows), off))
    V.append(inns2[rows])
    X = coo_matrix((np.concatenate(V), (np.concatenate(I), np.concatenate(J))), shape=(len(rows), off + 1)).tocsr()
    XtW = X.multiply(w[:, None]).tocsr().T
    A = (XtW @ X).toarray()
    lam = np.full(off + 1, 1e-3)
    for e, (u, o) in maps.items():
        lam[o:o + len(u)] = LAM[e]
    A[np.diag_indices_from(A)] += lam
    b = np.linalg.solve(A, XtW @ r[rows])
    return {e: dict(zip(u.tolist(), b[o:o + len(u)].tolist())) for e, (u, o) in maps.items()}


def joint_ratings(t, ids, r, have, start=2013):
    """Features J (comp, bat, bowl, venue) for every row from monthly refits on innings before the month; last fit."""
    day, inns2 = t.day.to_numpy(), t.inns2.to_numpy()
    sex = t.gender.to_numpy()
    grp = np.where(t.fmt.eq("ODI"), "ODI", "T20")
    ym = t.year.to_numpy() * 12 + t.date.dt.month.to_numpy() - 1
    J = np.zeros((len(t), 4))
    last = {}
    r = np.clip(np.where(have, r, 0.0), -0.8, 1.0)
    from datetime import date
    for g in ("T20", "ODI"):
        for s in ("male", "female"):
            base = (grp == g) & (sex == s)
            if not (base & have).any():
                continue
            for m in list(range(start * 12, 2027 * 12)) + [None]:
                now = date(m // 12, m % 12 + 1, 1).toordinal() if m is not None else int(day.max()) + 1
                te = np.where(base & (ym == m))[0] if m is not None else np.array([], int)
                if m is not None and not len(te):
                    continue
                rows = np.where(base & have & (day < now) & (day >= now - YEARS_BACK * 365))[0]
                if len(rows) < 100:
                    continue
                fit = joint_fit(ids, inns2, day, r, rows, now)
                if m is None:
                    last[f"{g}|{s}"] = fit
                for k, e in enumerate(LAM):
                    if len(te):
                        J[te, k] = [fit[e].get(x, 0.0) for x in ids[e][te]]
    return J, last


def phases(t):
    """Runs in the powerplay / middle / death relative to the competition's lagged mean of that phase (NaN = unknown)."""
    odi, hun = t.fmt.eq("ODI").to_numpy(), t.fmt.eq("HUN").to_numpy()
    p1 = np.select([odi, hun], [t.y_o10, t.y_o5], t.y_o6).astype(float)
    v1 = np.select([odi, hun], [t.valid_o10, t.valid_o5], t.valid_o6).astype(bool)
    c2 = np.where(odi, t.y_o40, t.y_o15).astype(float)
    v2 = np.where(odi, t.valid_o40, t.valid_o15).astype(bool)
    tot, vt = t.y_total.to_numpy(float), t.valid_total.to_numpy(bool) & t.inns.eq(1).to_numpy()
    ys = [(p1, v1), (c2 - p1, v1 & v2), (tot - c2, v2 & vt)]
    day, comp = t.day.to_numpy(), t.comp.astype(str).to_numpy()
    fam = np.array([f"{a}|{b}" for a, b in zip(t.fmt, t.gender)])
    order = np.argsort(day, kind="stable")
    out = []
    for y, v in ys:
        v = v & np.isfinite(y)
        rel = np.full(len(t), np.nan)
        C, Fm = {}, {}
        i = 0
        while i < len(order):
            j = i
            while j < len(order) and day[order[j]] == day[order[i]]:
                j += 1
            for q in order[i:j]:
                if v[q]:
                    f = Fm.get(fam[q])
                    c = C.get(comp[q], [0.0, 0.0])
                    if f and f[1] > 20:
                        fm = f[0] / f[1]
                        base = (c[0] + 20 * fm) / (c[1] + 20)
                        rel[q] = y[q] / base - 1 if base > 0 else np.nan
            for q in order[i:j]:
                if v[q]:
                    for D, k, h in ((Fm, fam[q], 400.0), (C, comp[q], 80.0)):
                        s = D.get(k, [0.0, 0.0])
                        D[k] = [s[0] * (1 - 1 / h) + y[q], s[1] * (1 - 1 / h) + 1]
            i = j
        out.append(rel)
    return out


# ------------------------------------------------------------------------------------------------ stage-2 mean
def ridge_fit(Z, r, alpha):
    mu, sd = Z.mean(0), Z.std(0) + 1e-9
    X = (Z - mu) / sd
    b0 = r.mean()
    A = X.T @ X + alpha * np.eye(X.shape[1])
    return dict(mu=mu, sd=sd, coef=np.linalg.solve(A, X.T @ (r - b0)), b=b0)


def ridge_apply(m, Z, clip=0.25):
    return np.clip((Z - m["mu"]) / m["sd"] @ m["coef"] + m["b"], -clip, clip)


def make_dist(resid, mu, bw=0.12):
    A = np.column_stack([np.ones_like(mu), mu])
    a, b = np.linalg.lstsq(A, np.abs(resid) * math.sqrt(math.pi / 2), rcond=None)[0]
    d = {"sd_a": float(a), "sd_b": float(b), "sd_min": 3.0, "bw": bw}
    z = resid / L.sd_of(d, mu)
    d["zq"] = np.quantile(z, np.linspace(0.0005, 0.9995, 1000))
    return d, z


def family_dists(resid, mu, fam, k_scale=300.0, k_shape=800.0):
    """Pooled dist plus, per family, a shrunk spread multiplier and a shape mixed with the pooled shape."""
    d, z = make_dist(resid, mu)
    out = {"*": d}
    az = np.abs(z).mean()
    for f in np.unique(fam):
        r = fam == f
        n = int(r.sum())
        s = (n * np.abs(z[r]).mean() / az + k_scale) / (n + k_scale)
        w = n / (n + k_shape)
        q = np.linspace(0.0005, 0.9995, 1000)
        zz = np.quantile(z[r] / s, q) if n >= 50 else d["zq"]
        out[f] = {"sd_a": d["sd_a"] * s, "sd_b": d["sd_b"] * s, "sd_min": 3.0, "bw": d["bw"], "zq": w * zz + (1 - w) * d["zq"]}
    return out
