"""Walk-forward comparison of the bookmaker-free baseball variants B1-B8 (plan.md; research only).

    python run_free.py prep      # ratings, schedule features, residual states (private cache)
    python run_free.py eval      # variants in order, development 2016-2022 chooses, 2023 to 15 Dec 2026 is the exposed check

Lines: half points at the 20/35/50/65/80% marks of main's own score model for totals; +-1.5 and +-2.5 run lines where main
says 15-85%; the winner. No bookmaker number is read."""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SPORT = HERE.parent
WORK = HERE.parents[3]
OUT = WORK / "agents" / "bsb_cri" / "out"
for p in (SPORT, WORK / "harness", HERE):
    sys.path.insert(0, str(p))
import free_dist as FD  # noqa: E402
import model  # noqa: E402
import score as SC  # noqa: E402
import validate as V  # noqa: E402

T0 = time.time()
YE = range(2016, 2027)
DEV, EXP = (2016, 2022), (2023, 2026)
LAST = "2026-12-15"
SUMMER = {"Triple-A International League", "Triple-A Pacific Coast League", "Mexico LMB", "NPB", "KBO", "CPBL"}
QL = (0.80, 0.65, 0.50, 0.35, 0.20)


def log(*a):
    print(round(time.time() - T0), *a, flush=True)


def group(comp):
    return "MLB" if comp == "MLB" else "summer" if comp in SUMMER else "winter"


# ---------------------------------------------------------------------------------------------- prep
STATES = {"cf": (120.0, 60.0), "cs": (1500.0, 200.0), "bf": (15.0, 25.0), "bs": (60.0, 60.0), "df": (15.0, 25.0),
          "ds": (60.0, 60.0), "pk": (120.0, 100.0)}      # half-life (side rows), shrinkage; fixed before any run


def prep():
    d, st = V.load()
    F, _ = model.run_ratings(d, st, V.params())
    log("ratings")
    d["lam_h"], d["lam_a"] = np.exp(F.eta_h), np.exp(F.eta_a)
    for c in ("rest_h", "rest_a", "sprest_h", "sprest_a", "sp_known_h", "sp_known_a"):
        d[c] = F[c]
    imp = pd.read_parquet(V.data.PRIVATE / "improve_model/imp_variants.parquet", columns=["gid", "imp|mh", "imp|ma"])
    d = d.merge(imp.rename(columns={"imp|mh": "mh", "imp|ma": "ma"}), on="gid", how="left")
    # schedule load: games in the last 7 days, days off, consecutive road games before this one
    n = len(d)
    hist, road = {}, {}
    S = {k: np.zeros(n) for k in ("g7_h", "g7_a", "road_h", "road_a", "gap_h", "gap_a", "dh")}
    order = np.lexsort((d.gid.astype(str), d.day))
    for q in order:
        c, dd = d.comp.iat[q], d.day.iat[q]
        for s, tm in (("h", d.home.iat[q]), ("a", d.away.iat[q])):
            k = (c, tm)
            h = hist.setdefault(k, [])
            prev = [x for x in h if x < dd]
            S["g7_" + s][q] = sum(dd - x <= 7 for x in prev)
            S["gap_" + s][q] = min(30, dd - prev[-1]) if prev else 30
            S["road_" + s][q] = road.get(k, 0)
        for s, tm in (("h", d.home.iat[q]), ("a", d.away.iat[q])):
            k = (c, tm)
            hist[k] = (hist[k] + [dd])[-14:]
            road[k] = 0 if s == "h" else road.get(k, 0) + 1
    for k, v in S.items():
        d[k] = v
    d.to_parquet(OUT / "bb_games.parquet", index=False)
    log("saved", d.shape)


def resid_states(d, lh, la):
    """Lagged residual states of both sides' scoring against lam (values before the game day)."""
    n = len(d)
    ex = d[["exp_h", "exp_a"]].to_numpy()
    y = d[["yh", "ya"]].to_numpy(float)
    lam = np.column_stack([lh, la])
    r = np.clip((y - lam * ex) / lam, -1.0, 2.5)
    comp, home, away = d.comp.to_numpy(), d.home.to_numpy(), d.away.to_numpy()
    park = d.park.fillna("?").astype(str).to_numpy()
    day, season, neutral = d.day.to_numpy(), d.season.to_numpy(), d.neutral.to_numpy().astype(bool)
    order = np.argsort(day, kind="stable")
    names = list(STATES)
    Z = np.zeros((n, 2, len(names)))
    st = {}

    def get(k, h, kk):
        s = st.get(k)
        return s[0] / (s[1] + kk) if s else 0.0

    def keys(q, s):
        c = comp[q]
        b, f = (home[q], away[q]) if s == 0 else (away[q], home[q])
        return [("cf", c), ("cs", c), ("bf", c, b), ("bs", c, b), ("df", c, f), ("ds", c, f), ("pk", c, park[q])]
    i = 0
    seas = {}
    while i < n:
        j = i
        while j < n and day[order[j]] == day[order[i]]:
            j += 1
        idx = order[i:j]
        for q in idx:
            for s in (0, 1):
                for k, key in enumerate(keys(q, s)):
                    if key[0] in ("bf", "bs", "df", "ds") and seas.get(key) != season[q]:   # new season: halve
                        if key in st:
                            st[key] = [st[key][0] * 0.5, st[key][1] * 0.5]
                        seas[key] = season[q]
                    if key[0] == "pk" and (park[q] == "?" or neutral[q]):
                        continue
                    Z[q, s, k] = get(key, *STATES[names[k]])
        for q in idx:
            for s in (0, 1):
                for k, key in enumerate(keys(q, s)):
                    if key[0] == "pk" and (park[q] == "?" or neutral[q]):
                        continue
                    dec = 1 - 1 / STATES[names[k]][0]
                    o = st.get(key)
                    st[key] = [r[q, s], 1.0] if o is None else [o[0] * dec + r[q, s], o[1] * dec + 1.0]
        i = j
    return Z, r, st


# ---------------------------------------------------------------------------------------------- distributions
SIZES = (2.0, 2.5, 3.0, 3.5, 4.0, 5.0, 6.5, 9.0, 15.0, 1e6)


def fit_size(lh, la, yh, ya):
    """model.fit_dist's grid (NB size, shared gamma variance), with the pmf taken at the observed runs only."""
    from scipy.special import gammaln
    best = None
    for size in SIZES:
        for s2 in (0.0, 0.015, 0.03, 0.06):
            nodes = model.gamma_nodes(s2)
            tot = np.zeros(len(lh))
            for g in nodes:
                lp = 0.0
                for lam, y in ((lh * g, yh), (la * g, ya)):
                    pr = size / (size + lam)
                    lp = lp + gammaln(y + size) - gammaln(size) - gammaln(y + 1) + size * np.log(pr) + y * np.log1p(-pr)
                tot += np.exp(lp)
            ll = np.log(tot / len(nodes) + 1e-300).mean()
            if best is None or ll > best[0]:
                best = (ll, size, s2)
    return best[1], best[2]


def fit_year(d, lh, la, Y, c, extras_last=False):
    """DistParams of competition c for year Y from Y-3..Y-1 (validate.dist_params, without the calibration step) and the
    rows whose average margin / total frequencies the calibration step matches."""
    prior = d.season.between(Y - 3, Y - 1) & d.stage.eq("REG") & np.isfinite(lh) & np.isfinite(la)
    prior &= ~(d.comp.eq("NPB") & d.season.isin([2020, 2021]))
    pooled_E, _ = V.extras_table(d.loc[prior & d.comp.eq("MLB")])
    sub = d.loc[prior & d.comp.eq(c)]
    if len(sub) < 300:
        sub = d.loc[prior & ~d.comp.isin(["MLB"])]
    ix = sub.index.to_numpy()
    size, s2 = fit_size(lh[ix] * sub.exp_h.to_numpy(), la[ix] * sub.exp_a.to_numpy(), sub.yh.to_numpy(float), sub.ya.to_numpy(float))
    ep = prior & d.comp.eq(c)
    if extras_last and (ep & d.season.eq(Y - 1) & d.reg_ok & d.reg_h.eq(d.reg_a) & d.hs.ne(d.as_)).sum() >= 60:
        ep = ep & d.season.eq(Y - 1)
    E, _ = V.extras_table(d.loc[ep])
    dp = model.DistParams(size=size, s2=s2, extras=E if E is not None else pooled_E)
    xs = sub.loc[sub.reg_ok & sub.reg_h.eq(sub.reg_a) & sub.hs.ne(sub.as_)]
    if len(xs) >= 100:
        dp.x_home = float(np.clip((xs.hs > xs.as_).mean(), 0.45, 0.6))
    if c in model.TIE_LEAGUES:
        Jr = np.zeros(len(ix))
        nodes = model.gamma_nodes(s2)
        for g in nodes:
            Jr += (model.nb_pmf(lh[ix] * g, size) * model.nb_pmf(la[ix] * g, size)).sum(axis=1)
        dp.tie_keep = float(np.clip(sub.hs.eq(sub.as_).sum() / max(Jr.sum() / len(nodes), 1e-9), 0.0, 1.0))
    cs = d.loc[prior & d.comp.eq(c)]
    if len(cs) < 600 and c not in model.TIE_LEAGUES:
        cs = d.loc[prior & d.comp.eq("MLB")]
    return dp, cs


def calibrate_dp(dp, cs, lh, la, cval):
    """Margin / total weights matched on earlier seasons, the mean joint taken by interpolation on the grid."""
    if len(cs) < 300:
        return dp
    ix = cs.index.to_numpy()
    s9 = cs.sched_inn.eq(9).to_numpy()
    ix, cs = ix[s9], cs.loc[s9]
    Jg = FD.grid_joint(dp, 9, cval, False)
    dp.w_margin, dp.w_total = model.fit_calibration(FD.mean_joint(Jg, lh[ix], la[ix])[None], cs.margin.to_numpy(), cs.total.to_numpy())
    return dp


def price(d, lh, la, rows, cval=0.0, extras_last=False, tag=""):
    """(total pmf [n, 81], margin pmf [n, 81]) for the given rows; tables cached per variant tag, competition, year."""
    T = np.full((len(d), 81), np.nan, np.float32)
    D = np.full((len(d), 81), np.nan, np.float32)
    for (c, Y), h in d.loc[rows].groupby(["comp", "season"]):
        f = OUT / f"bbdp_{tag}_{c.replace(' ', '')}_{Y}.npz"
        if f.exists():
            z = np.load(f)
            tabs = {k: z[k] for k in z.files}
        else:
            dp, cs = fit_year(d, lh, la, Y, c, extras_last)
            dp = calibrate_dp(dp, cs, lh, la, cval)
            tabs = {}
            for s in sorted(h.sched_inn.unique()):
                tabs[f"T{s}"], tabs[f"D{s}"] = FD.tables(dp, s, cval)
            np.savez_compressed(f, **tabs)
        for s, hh in h.groupby("sched_inn"):
            ix = hh.index.to_numpy()
            T[ix] = FD.look(tabs[f"T{s}"], lh[ix], la[ix])
            D[ix] = FD.look(tabs[f"D{s}"], lh[ix], la[ix])
    return T, D


def lines_of(T, D, rows):
    """Half-point total lines at main's quantiles and home margin lines, as index arrays."""
    ST = 1 - np.cumsum(T, 1)                                  # P(total > k), k = 0..80 -> line k + .5
    Lt = np.stack([np.abs(ST - q).argmin(1) for q in QL], 1)  # k
    return Lt


def probs(T, D, Lt):
    ST = 1 - np.cumsum(T, 1)
    po = np.take_along_axis(ST, Lt, 1)
    z = FD.GRID - 1
    cum = np.cumsum(D[:, ::-1], 1)[:, ::-1]                  # P(margin >= i - z)
    pm = np.stack([cum[:, z + k] for k in (3, 2, -1, -2)], 1)  # home margin > 2.5, 1.5, -1.5, -2.5
    ph = cum[:, z + 1] / np.maximum(1 - D[:, z], 1e-9)
    return po, pm, ph


# ---------------------------------------------------------------------------------------------- stage-2 run means
def stage2(d, lh, la, Z, r, extra=None, alpha=300.0, years=range(2012, 2028), scope=None):
    """lam x (1 + ridge(states [, extra])) by group, fitted on earlier years (side rows)."""
    G = np.array([group(c) for c in d.comp])
    out = np.column_stack([lh, la]).copy()
    season = d.season.to_numpy()
    fits = {}
    X = Z if extra is None else np.concatenate([Z, extra], 2)
    ok = np.isfinite(r).all(1) & np.isfinite(X).all((1, 2)) & np.isfinite(lh)
    for g in ("MLB", "summer", "winter"):
        if scope and g not in scope:
            continue
        for Y in years:
            tr = ok & (G == g) & (season < Y) & (season >= Y - 8)
            te = ok & (G == g) & (season == Y)
            if tr.sum() < 1500:
                continue
            A, b = X[tr].reshape(-1, X.shape[2]), r[tr].ravel()
            mu, sd = A.mean(0), A.std(0) + 1e-9
            A = (A - mu) / sd
            co = np.linalg.solve(A.T @ A + alpha * np.eye(A.shape[1]), A.T @ (b - b.mean()))
            fits[(g, Y)] = dict(mu=mu, sd=sd, coef=co, b=b.mean())
            if te.any():
                f = np.clip(((X[te] - mu) / sd) @ co + b.mean(), -0.2, 0.2)
                out[te] = out[te] * (1 + f)
    return out[:, 0], out[:, 1], fits


# ---------------------------------------------------------------------------------------------- scoring
def ev(d, new, old, Lt, rows, fam, raw=False):
    """paired() of one family on the given game rows."""
    if fam == "ALL":
        parts = [ev(d, new, old, Lt, rows, f, raw=True) for f in ("TOTAL", "HANDICAP", "WINNER")]
        a, b, y, g = (np.concatenate([p[k] for p in parts]) for k in range(4))
        return summary(a, b, y, g)
    i = np.where(rows)[0]
    tot, mar = d.total.to_numpy()[i], d.margin.to_numpy()[i]
    gid = d.gid.astype(str).to_numpy()[i]
    if fam == "TOTAL":
        a, b = new[0][i], old[0][i]
        y = (tot[:, None] > Lt[i] + 0.5).astype(float)
        m = np.ones(a.shape, bool)
    elif fam == "HANDICAP":
        a, b = new[1][i], old[1][i]
        y = (mar[:, None] > np.array([2.5, 1.5, -1.5, -2.5])).astype(float)
        m = (b > 0.15) & (b < 0.85)
    else:
        a, b = new[2][i][:, None], old[2][i][:, None]
        y = (mar[:, None] > 0).astype(float)
        m = (mar != 0)[:, None]
    g = np.repeat(gid[:, None], a.shape[1], 1)
    a, b = np.clip(a, 1e-4, 1 - 1e-4), np.clip(b, 1e-4, 1 - 1e-4)
    return (a[m], b[m], y[m], g[m]) if raw else summary(a[m], b[m], y[m], g[m])


def summary(a, b, y, g):
    r = SC.paired(a, b, y, g, reps=1000)
    r["brier"], r["brier_old"] = float(((a - y) ** 2).mean()), float(((b - y) ** 2).mean())
    r["slope"], r["slope_old"] = SC.slope(a, y)[0], SC.slope(b, y)[0]
    return r


def show(d, name, new, old, Lt, G, recs, groups=("MLB", "summer", "winter"), fams=("ALL", "TOTAL", "HANDICAP", "WINNER")):
    keep = {}
    for g in groups:
        for fam in fams:
            s = ""
            res = {}
            for per, lab in ((DEV, "dev"), (EXP, "exposed")):
                rows = (G == g) & d.season.between(*per).to_numpy() & np.isfinite(new[2]) & np.isfinite(old[2])
                r = res[lab] = ev(d, new, old, Lt, rows, fam)
                recs.append(dict(step=name, group=g, family=fam, period=lab, **{k: round(v, 5) for k, v in r.items()}))
                s += f" {lab} {r['new']:.5f} {r['diff']:+.5f} ({r['lo']:+.5f},{r['hi']:+.5f}) s{r['slope']:.2f}/{r['slope_old']:.2f} |"
            keep[(g, fam)] = res["dev"]["hi"] < 0 and res["exposed"]["diff"] <= 0
            log(f"{name:12s} {g:7s}{fam:9s}{s} {'KEEP' if keep[(g, fam)] else ''}")
    return keep


def pick(cond, new, old):
    """Per-row choice between two (over, margin, home) probability sets."""
    return tuple(np.where(cond.reshape((-1,) + (1,) * (n.ndim - 1)), n, o) for n, o in zip(new, old))


def calib(d, P, Lt, G, fam, years=YE, k=300.0):
    """Per group: logit slope/intercept on Y-6..Y-1 out-of-time rows, shrunk to the identity."""
    import math as _m
    lo = lambda p: np.log(np.clip(p, 1e-4, 1 - 1e-4) / (1 - np.clip(p, 1e-4, 1 - 1e-4)))
    idx = {"TOTAL": 0, "HANDICAP": 1, "WINNER": 2}[fam]
    Q = P[idx].copy()
    tot, mar, sea = d.total.to_numpy(), d.margin.to_numpy(), d.season.to_numpy()
    y = {"TOTAL": tot[:, None] > Lt + 0.5, "HANDICAP": mar[:, None] > np.array([2.5, 1.5, -1.5, -2.5]), "WINNER": mar > 0}[fam].astype(float)
    ok = np.isfinite(P[2]) & ((mar != 0) if fam == "WINNER" else True)
    for g in ("MLB", "summer", "winter"):
        for Y in years:
            tr = ok & (G == g) & (sea < Y) & (sea >= Y - 6)
            te = np.isfinite(P[2]) & (G == g) & (sea == Y)
            if tr.sum() < 500 or not te.any():
                continue
            x, yy = lo(P[idx][tr]).ravel(), y[tr].ravel()
            a, b = 0.0, 1.0
            for _ in range(20):
                p = 1 / (1 + np.exp(-(a + b * x)))
                w = p * (1 - p)
                gr = np.array([(yy - p).sum() - k * a, ((yy - p) * x).sum() - k * (b - 1)])
                H = np.array([[w.sum() + k, (w * x).sum()], [(w * x).sum(), (w * x * x).sum() + k]])
                s = np.linalg.solve(H, gr)
                a, b = a + s[0], b + s[1]
            CAL[(fam, g, Y)] = (a, b)
            Q[te] = 1 / (1 + np.exp(-(a + b * lo(P[idx][te]))))
    out = list(P)
    out[idx] = Q
    return tuple(out)


CAL = {}


def eval():
    d = pd.read_parquet(OUT / "bb_games.parquet")
    d = d.loc[d.date.astype(str).str[:10] <= LAST].reset_index(drop=True)
    G = np.array([group(c) for c in d.comp])
    rows = d.season.between(2014, 2026).to_numpy()
    recs = []
    lh0, la0 = d.lam_h.to_numpy(float), d.lam_a.to_numpy(float)
    T, D = price(d, lh0, la0, rows, tag="base")
    Lt = lines_of(T, D, rows)
    old = probs(T, D, Lt)
    log("base priced", int(np.isfinite(old[2]).sum()))
    ident = ev(d, old, old, Lt, (G == "MLB") & d.season.between(2016, 2022).to_numpy(), "ALL")
    log("MLB base slope", ident["slope"])
    best = {g: old for g in ("MLB", "summer", "winter")}
    spec = {g: [] for g in best}
    lam = {g: (lh0, la0) for g in best}

    def cur():
        out = old
        for g in best:
            out = pick(G == g, best[g], out)
        return out

    def take(name, new, lams, keep, groups):
        for g in groups:
            if keep[(g, "ALL")]:
                best[g] = new
                spec[g].append(name)
                if lams is not None:
                    lam[g] = lams
    # B1 improved MLB run factor
    f = d.mh.notna().to_numpy() & (G == "MLB")
    lh1, la1 = np.where(f, lh0 * d.mh.fillna(1), lh0), np.where(f, la0 * d.ma.fillna(1), la0)
    n1 = probs(*price(d, lh1, la1, rows & (G == "MLB"), tag="imp"), Lt)
    take("B1", n1, (lh1, la1), show(d, "B1 imp", n1, cur(), Lt, G, recs, ("MLB",)), ("MLB",))

    def lam_now():
        a, b = lh0.copy(), la0.copy()
        for g in best:
            a[G == g], b[G == g] = lam[g][0][G == g], lam[g][1][G == g]
        return a, b
    # B3 / B4 residual states, then parks
    a, b = lam_now()
    zf = OUT / ("bb_Z_" + ("imp" if "B1" in spec["MLB"] else "base") + ".npz")
    if zf.exists():
        z = np.load(zf)
        Z, r = z["Z"], z["r"]
    else:
        Z, r, _ = resid_states(d, a, b)
        np.savez_compressed(zf, Z=Z.astype(np.float32), r=r.astype(np.float32))
    log("states")
    for name, cols in (("B3 drift", [0, 1, 2, 3, 4, 5]), ("B4 park", [0, 1, 2, 3, 4, 5, 6])):
        x, y, fits = stage2(d, a, b, Z[:, :, cols], r)
        tag = name.split()[0]
        n3 = probs(*price(d, x, y, rows, tag=tag), Lt)
        for g in best:
            if (g, 2026) in fits:
                log("  coef", g, dict(zip(np.array(list(STATES))[cols], fits[(g, 2026)]["coef"].round(4))))
        take(tag, n3, (x, y), show(d, name, n3, cur(), Lt, G, recs), list(best))
    # B2 dispersion slope: c chosen every year on earlier years' total log loss, per group
    a, b = lam_now()
    P = {0.0: probs(*price(d, a, b, rows, tag="kept" + "".join(spec["MLB"] + spec["summer"] + spec["winter"])), Lt)}
    for c in (-2.0, -1.0, 1.0):
        P[c] = probs(*price(d, a, b, rows, cval=c, tag=f"kept{c:+.0f}" + "".join(spec["MLB"] + spec["summer"] + spec["winter"])), Lt)
        log("size slope", c)
    y = (d.total.to_numpy()[:, None] > Lt + 0.5).astype(float)
    new = [x.copy() for x in P[0.0]]
    chosen = {}
    sea = d.season.to_numpy()
    for g in best:
        for Y in YE:
            tr = (G == g) & (sea < Y) & (sea >= 2014) & np.isfinite(P[0.0][2])
            c = min(P, key=lambda q: SC.logloss(np.clip(P[q][0][tr], 1e-4, 1 - 1e-4), y[tr]).mean()) if tr.any() else 0.0
            chosen[(g, Y)] = c
            te = (G == g) & (sea == Y)
            for k in range(3):
                new[k][te] = P[c][k][te]
    log("size slopes", {str(k): v for k, v in chosen.items() if k[1] in (2016, 2020, 2023, 2026)})
    take("B2", tuple(new), None, show(d, "B2 size", tuple(new), cur(), Lt, G, recs), list(best))
    # B7 extras table from the last season only
    n7 = probs(*price(d, a, b, rows, extras_last=True, tag="B7" + "".join(spec["MLB"] + spec["summer"] + spec["winter"])), Lt)
    show(d, "B7 extras", n7, P[0.0], Lt, G, recs)
    # B5 / B6 calibration per family
    for name, fam in (("B5 caltot", "TOTAL"), ("B6 calmar", "HANDICAP"), ("B6 calwin", "WINNER")):
        n5 = calib(d, cur(), Lt, G, fam)
        kp = show(d, name, n5, cur(), Lt, G, recs, fams=(fam,))
        for g in best:
            if kp[(g, fam)]:
                best[g] = n5
                spec[g].append(name.replace(" ", ":"))
        log("  cal", {f"{k[1]}{k[2]}": tuple(round(v, 3) for v in x) for k, x in CAL.items() if k[0] == fam and k[2] in (2019, 2026)})
    log("KEPT", spec)
    show(d, "kept vs main", cur(), old, Lt, G, recs)
    pd.DataFrame(recs).to_csv(OUT / "bb_steps.csv", index=False)
    (OUT / "bb_spec.json").write_text(json.dumps({"spec": spec, "size": {f"{g}|{Y}": c for (g, Y), c in chosen.items()}}))
    b_ = cur()
    np.savez_compressed(OUT / "bb_best.npz", po=b_[0], pm=b_[1], ph=b_[2], opo=old[0], opm=old[1], oph=old[2], Lt=Lt)


def sched():
    """Schedule load: days off, games in 7 days, consecutive road games, doubleheaders as extra ridge inputs (walk-forward), and what a
    7-inning doubleheader game costs when it is priced as 9 innings."""
    d = pd.read_parquet(OUT / "bb_games.parquet")
    d = d.loc[d.date.astype(str).str[:10] <= LAST].reset_index(drop=True)
    G = np.array([group(c) for c in d.comp])
    rows = d.season.between(2014, 2026).to_numpy()
    lh, la = d.lam_h.to_numpy(float), d.lam_a.to_numpy(float)
    f = d.mh.notna().to_numpy() & (G == "MLB")
    lh, la = np.where(f, lh * d.mh.fillna(1), lh), np.where(f, la * d.ma.fillna(1), la)
    ex = d[["exp_h", "exp_a"]].to_numpy()
    lam = np.column_stack([lh, la])
    r = np.clip((d[["yh", "ya"]].to_numpy(float) - lam * ex) / lam, -1.0, 2.5)
    names = ["bat_day_off", "bat_3plus_off", "bat_games7", "bat_road_trip", "field_day_off", "field_3plus_off", "field_games7", "field_road_trip"]
    side = lambda s: np.column_stack([(d["gap_" + s] == 2), d["gap_" + s].between(3, 29), np.minimum(d["g7_" + s], 8), np.minimum(d["road_" + s], 9)]).astype(float)
    H, A = side("h"), side("a")
    Z = np.stack([np.column_stack([H, A]), np.column_stack([A, H])], 1)
    x, y, fits = stage2(d, lh, la, Z, r)
    price_ = lambda a, b: (price(d, a, b, rows & (G == "MLB"), tag="imp"), price(d, a, b, rows & (G != "MLB"), tag="base"))
    mix = lambda t: tuple(np.where((G == "MLB")[:, None], p, q) for p, q in zip(*t))
    T0_, D0_ = price(d, d.lam_h.to_numpy(float), d.lam_a.to_numpy(float), rows, tag="base")
    Lt = lines_of(T0_, D0_, rows)
    old, new = probs(*mix(price_(lh, la)), Lt), probs(*mix(price_(x, y)), Lt)
    recs = []
    show(d, "schedule", new, old, Lt, G, recs)
    eff = []
    for g in ("MLB", "summer", "winter"):
        m = fits[(g, 2027)]
        q = (G == g) & d.season.between(2019, 2026).to_numpy()
        eff.append(dict(group=g, mean_runs=round(float(np.nanmean(lam[q])), 2), **{k: round(float(c / s * np.nanmean(lam[q])), 3) for k, c, s in zip(names, m["coef"], m["sd"])}))
    print(pd.DataFrame(eff).to_string())
    pd.DataFrame(eff).to_csv(OUT / "bb_sched_effect.csv", index=False)
    # 7-inning games priced as 9
    q = rows & (d.sched_inn == 7).to_numpy() & (G != "MLB") & (d.season >= 2016).to_numpy()
    d9 = d.copy()
    d9["sched_inn"] = 9
    T9, D9 = np.full_like(T0_, np.nan), np.full_like(D0_, np.nan)
    for (c, Y), h in d.loc[q].groupby(["comp", "season"]):
        z = np.load(OUT / f"bbdp_base_{c.replace(' ', '')}_{Y}.npz")
        if "T9" in z.files:
            ix = h.index.to_numpy()
            T9[ix], D9[ix] = FD.look(z["T9"], lh[ix] * 9 / 7, la[ix] * 9 / 7), FD.look(z["D9"], lh[ix] * 9 / 7, la[ix] * 9 / 7)
    nine = probs(T9, D9, Lt)
    for lab, a, b in (("2016-2022", 2016, 2022), ("2023-2026", 2023, 2026)):
        w = q & d.season.between(a, b).to_numpy() & np.isfinite(nine[2]) & np.isfinite(old[2])
        for fam in ("TOTAL", "HANDICAP", "WINNER"):
            e = ev(d, old, nine, Lt, w, fam)
            recs.append(dict(step="7-inning game: 7 innings vs priced as 9", group="not MLB", family=fam, period=lab, **{k: round(v, 5) for k, v in e.items()}))
            log("7 inn", lab, fam, round(e["new"], 4), round(e["old"], 4), round(e["diff"], 4), round(e["lo"], 4), round(e["hi"], 4), e["games"])
    pd.DataFrame(recs).to_csv(OUT / "bb_sched.csv", index=False)


def ablate():
    """MLB: what the kept factor is worth when an input is missing at serving time (starters / weather), and schedule load."""
    import importlib.util as iu
    sp = iu.spec_from_file_location("imp18", SPORT / "improve_model/improve.py")
    I = iu.module_from_spec(sp)
    sp.loader.exec_module(I)
    g = I.prepared(I.CHOSEN["park_k"], I.CHOSEN["season_w"])
    feats = I.SETS[I.CHOSEN["set"]]
    X, _, _ = I.long_xy(g, feats, "temp_used")
    co = json.loads((I.PRIV / "imp_coefs.json").read_text())["coefs"]["imp"]
    n = len(g)
    sea = g.season.to_numpy()
    WX, SPF = ["temp", "wind_out", "wind_in"], ["sp_v1", "sp_kbb", "sp_hr", "sp_bb", "sp_few", "sp_v1_x_few", "sp_long"]
    mult = {}
    # usual temperature of the park and month from EARLIER seasons (what predict_free uses when no temperature is given)
    g["mon"] = pd.to_datetime(g.date).dt.month
    tx = X[:n, 0]
    clim = np.full(n, np.nan)
    for Y in range(2014, 2027):
        tr, te = sea < Y, sea == Y
        sm = pd.Series(tx[tr]).groupby([g.site.to_numpy()[tr], g.mon.to_numpy()[tr]]).agg(["mean", "size"])
        mm = pd.Series(tx[tr]).groupby(g.mon.to_numpy()[tr]).mean()
        clim[te] = [sm["mean"].get((a, b)) if sm["size"].get((a, b), 0) >= 15 else mm.get(b, 0.0) for a, b in zip(g.site[te], g.mon[te])]
    for tag, miss in (("full", []), ("noweather", WX), ("climate", WX), ("nosp", SPF), ("nolong", ["sp_long"]), ("neither", WX + SPF)):
        m = np.full(2 * n, np.nan)
        for Y, c in co.items():
            te = np.concatenate([sea == int(Y)] * 2)
            Q = X[te].copy()
            for f in miss:
                Q[:, feats.index(f)] = c["means"][feats.index(f)]
            if tag in ("climate", "neither"):
                Q[:, 0] = np.concatenate([clim, clim])[te]
            m[te] = np.exp(c["b"][0] + Q @ np.array(c["b"][1:]))
        mult[tag] = pd.DataFrame({"gid": g.gid, "mh": m[:n], "ma": m[n:]})
    d = pd.read_parquet(OUT / "bb_games.parquet")
    d = d.loc[d.date.astype(str).str[:10] <= LAST].reset_index(drop=True)
    G = np.array([group(c) for c in d.comp])
    rows = d.season.between(2014, 2026).to_numpy() & (G == "MLB")
    lh0, la0 = d.lam_h.to_numpy(float), d.lam_a.to_numpy(float)
    T, D = price(d, lh0, la0, rows, tag="base")
    Lt = lines_of(T, D, rows)
    old = probs(T, D, Lt)
    recs = []
    for tag, m in mult.items():
        x = d[["gid"]].merge(m, on="gid", how="left")
        lh, la = lh0 * x.mh.fillna(1).to_numpy(), la0 * x.ma.fillna(1).to_numpy()
        # tables fitted with the full factor: only the means change when an input is missing
        new = probs(*price(d, lh, la, rows, tag="imp"), Lt)
        if tag == "full":
            full = new
        show(d, "main->" + tag, new, old, Lt, G, recs, ("MLB",))
        if tag != "full":
            show(d, tag + "->full", full, new, Lt, G, recs, ("MLB",), ("ALL",))
    pd.DataFrame(recs).to_csv(OUT / "bb_ablate.csv", index=False)


if __name__ == "__main__":
    globals()[sys.argv[1]]()
