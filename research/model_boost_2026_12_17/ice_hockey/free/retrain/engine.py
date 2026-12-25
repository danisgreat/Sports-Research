"""Full retrain of the free ice hockey model (plan: ../plan_20261223.md, "Round two"). No price is read.

python engine.py tune  TABLE OUT      800 rating settings scored on every league, cumulative at each refit date  -> OUT/tune.pkl
python engine.py walk  TABLE OUT [PLAIN,D1,D2,D3]      walk-forward forecasts of parts A and B, with derived stats if named   -> OUT/walk.pkl
python engine.py final TABLE OUT      the shipped files, fitted on every row of TABLE                             -> OUT/params/

The rating step is the served one (predict_free.Rater); test_retrain.py checks that they agree. A game is forecast from games of earlier days only."""
from __future__ import annotations
import csv, gzip, io, json, math, pickle, sys, time
from pathlib import Path
import numpy as np, pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, gammaln

HERE = Path(__file__).resolve().parent
FREE = HERE.parent
P = json.loads((HERE / "release_settings.json").read_text(encoding="utf8"))      # the release's rating settings and mix: part A of the plan, a fixed input
G = 13
ORIGINAL = [c for c in P["mix"] if c != "_other"]
POOL = {"NHL Preseason": "NHL", "Winter Olympics (men)": "IIHF World Championship"}      # leagues that share one set of ratings: the same teams
MU_WORLD, HOME_WORLD = math.log(P["generic_rate"]), P["generic_home"]
LAM, LAM_OT, MIN_OWN, CAL_DAYS = 1500.0, 50.0, 150, 1461
WEIGHTS = (0.0, 0.25, 0.5, 0.75, 1.0)
KEYS = "k k_mu k_home shrink new_att new_def k_po k_early wx ws".split()
FIXED = dict(gap_days=90, k_pre=0.0, pre_scale=0.75, ew=0.1, n_early=10, home0=0.06)


def dayno(s):
    return pd.Timestamp(s).toordinal() - 719163


REFITS = [dayno(f"{y}-{m}") for y in range(2022, 2027) for m in ("01-01", "07-01")][1:]          # 2022-07 ... 2026-07
END = dayno("2026-12-22")                                                                        # the final fit: every row of the table


def group(comp):
    return {"NHL Preseason": "NHL"}.get(comp, comp) if comp in ("NHL", "NHL Preseason", "AHL", "KHL") else "OTHER FIRST LEAGUES" if comp in ORIGINAL else "ADDED"


def load(path):
    """The rows the ratings may read (column use = "rated"; a table without that column: all). bounded: the day was not printed, the row sits on its last
    possible day (date_to) and lo is its first possible day."""
    d = pd.read_csv(path, low_memory=False)
    if "use" in d:
        d = d[d.use == "rated"].copy()
    lo = pd.to_datetime(d.date_from) if "date_from" in d else pd.Series(pd.NaT, d.index)
    d["bounded"] = lo.notna()
    d["lo"] = d.day.where(lo.isna(), lo.map(lambda t: 0 if pd.isna(t) else t.toordinal() - 719163)).astype(int)
    d["stage"] = d.stage.fillna("REG").astype(str).str.replace(r"^(PLAYOFF|PRESEASON).*", r"\1", regex=True)
    d["pool"] = d.comp.map(lambda c: POOL.get(c, c))
    d["neutral"] = d.neutral.fillna(0).astype(int)
    return d.sort_values(["day", "comp", "home", "away"], kind="stable").reset_index(drop=True)


# ------------------------------------------------------------------------------------------------ rating settings
def served_settings(comp):
    """The settings the release uses for a league: the rater its mix names, with that league's own values."""
    r = P["raters"]["tuned" if P["mix"].get(comp, 1) else "v4"]
    q = {**{k: v for k, v in r.items() if k != "per_pool"}, **r["per_pool"].get(comp, {})}
    return {k: float(q.get(k, 0.0)) for k in KEYS}


def candidates(n=800, seed=20261223):
    g = np.random.default_rng(seed)
    lu = lambda a, b: np.exp(g.uniform(math.log(a), math.log(b), n))
    c = dict(k=lu(.003, .02), k_mu=lu(.0003, .004), k_home=lu(.0002, .008), shrink=g.uniform(.6, 1, n), new_att=g.uniform(-.15, .05, n), new_def=g.uniform(-.35, 0, n),
             k_po=g.uniform(.25, 1.25, n), k_early=np.maximum(0, g.uniform(-.3, 1.5, n)), wx=g.uniform(0, .7, n), ws=g.uniform(0, .5, n))
    over = np.maximum((c["wx"] + c["ws"]) / .9, 1)
    c["wx"], c["ws"] = c["wx"] / over, c["ws"] / over
    own = {tuple(served_settings(x).values()) for x in ORIGINAL}
    return {k: np.concatenate([c[k], [o[i] for o in sorted(own)]]) for i, k in enumerate(KEYS)}


def ratings(d, q, hide=None, keep=False, extras=False):
    """One pass over the games of ONE pool in day order. q: settings, numbers or arrays (then every column is games x settings).
    All games of a day are forecast before any of them updates. hide: rows that never update anything. keep: also return the state.
    A bounded row updates after the games of its last possible day; for rest days and the summer break it counts as played on its first possible day."""
    q = {**FIXED, **q}
    S = np.shape(q["k"])
    exp, log, mx = (np.exp, np.log, np.maximum) if S else (math.exp, math.log, max)
    orig = d.pool.iloc[0] in ORIGINAL
    mu, home, first, npl, mbar, gpa = (math.log(1.45), q["home0"], int(d.day.iloc[0]), 0, None, None) if orig else (MU_WORLD, HOME_WORLD, int(d.day.iloc[0]), 0, None, None)
    n = len(d)
    out = {k: np.full((n, *S), np.nan, np.float32 if S else float) for k in (("lh", "la") if S else ("lh", "la", "mu", "ewt", "ewm"))}
    aux = {k: np.full(n, np.nan) for k in "rest_h rest_a nh na lev_h lev_a lev_n g7_h g7_a away_run dense_h dense_a hres ares lres fin_h fin_a sav_h sav_a".split()}
    D, H, A, ST = d.day.to_numpy(), d.home.to_numpy(), d.away.to_numpy(), d.stage.to_numpy()
    RH, RA, XH, XA, SH, SA = (d[c].to_numpy(float) for c in ("reg_h", "reg_a", "xg_h", "xg_a", "sa_h", "sa_a"))
    NEU, PRE = d.neutral.to_numpy().astype(bool), (d.comp == "NHL Preseason").to_numpy()
    hide = np.zeros(n, bool) if hide is None else hide
    LO = d.lo.to_numpy() if "lo" in d else D
    T, L = {}, [math.exp(MU_WORLD + HOME_WORLD / 2), math.exp(MU_WORLD - HOME_WORLD / 2), 0]
    lgs = [None, 0.0, 0]                          # season, sum of home margins beyond the ratings, games
    i = 0
    while i < n:
        j = i
        while j < n and D[j] == D[i]:
            j += 1
        dy, pend, level = int(D[i]), [], mbar            # level: the league's scoring level as it stood before this day, as the product reads it
        for r in range(i, j):
            for t in (H[r], A[r]):
                s = T.get(t)
                if s is None:                     # att, def, last day, games, games this season, form total, form margin, | dates, away run, home residual, n, away residual, n, finishing, saving
                    new = dy - first > 200
                    T[t] = [q["new_att"] + 0 if new else 0.0, q["new_def"] + 0 if new else 0.0, None, 0, 0, 0.0, 0.0, [], 0, 0.0, 0, 0.0, 0, 0.0, 0.0]
                elif s[2] is not None and LO[r] - s[2] > q["gap_days"] and not PRE[r]:
                    s[0], s[1], s[5], s[6] = s[0] * q["shrink"], s[1] * q["shrink"], s[5] * .5, s[6] * .5
                    s[4] = 0
                if hide[r]:                       # a hidden season: the summer break counts once, as predict_free does for a club without recent games
                    T[t][2] = dy
            h, a = T[H[r]], T[A[r]]
            sc, hadv = q["pre_scale"] if ST[r] == "PRESEASON" else 1.0, 0.0 if NEU[r] else home
            eh, ea = exp(mu + sc * (hadv / 2 + h[0] - a[1])), exp(mu + sc * (-hadv / 2 + a[0] - h[1]))
            m = 0.5 * (log(eh) + log(ea))
            mbar = m if mbar is None else mbar
            out["lh"][r], out["la"][r] = eh, ea
            if not S:
                out["mu"][r], out["ewt"][r], out["ewm"][r] = mbar if level is None else level, h[5] + a[5], h[6] - a[6]
                known = [30 if x[2] is None else min(dy - x[2], 30) for x in (h, a)] if not hide[r] else [2, 2]
                season = (dy - 181) // 365.25
                for k, v in dict(rest_h=known[0], rest_a=known[1], nh=h[3], na=a[3], lev_h=L[0], lev_a=L[1], lev_n=L[2]).items():
                    aux[k][r] = v
                if extras:
                    for k, x in (("h", h), ("a", a)):
                        aux["g7_" + k][r] = sum(dy - z <= 7 for z in x[7])
                        aux["dense_" + k][r] = float(sum(dy - z <= 3 for z in x[7]) >= 2)
                        aux["fin_" + k][r], aux["sav_" + k][r] = x[13], x[14]
                    aux["away_run"][r] = min(a[8], 6) if a[2] is not None and dy - a[2] <= 7 else 0
                    aux["hres"][r], aux["ares"][r] = h[9] / (h[10] + 40), a[11] / (a[12] + 40)
                    aux["lres"][r] = lgs[1] / (lgs[2] + 150) if lgs[0] == season else 0.0
            if hide[r]:
                continue
            mbar = mbar + 0.01 * (m - mbar)
            kk = q["k"] * (q["k_pre"] if ST[r] == "PRESEASON" else q["k_po"] if ST[r] == "PLAYOFF" else 1.0)
            ks = [kk * (1.0 + q["k_early"]) if s[4] < q["n_early"] and ST[r] != "PRESEASON" else kk for s in (h, a)]
            gh, ga, raw = RH[r], RA[r], None
            if XH[r] == XH[r] and XA[r] == XA[r]:
                g0 = 0.05 if gpa is None else gpa
                shots = SH[r] == SH[r] and SA[r] == SA[r]
                raw = (RH[r] + RA[r]) / max(SH[r] + SA[r], 1) if shots else None
                gh = (1 - q["wx"] - q["ws"]) * RH[r] + q["wx"] * XH[r] + q["ws"] * (SH[r] * g0 if shots else RH[r])
                ga = (1 - q["wx"] - q["ws"]) * RA[r] + q["wx"] * XA[r] + q["ws"] * (SA[r] * g0 if shots else RA[r])
            pend.append((r, h, a, gh, ga, eh, ea, ks, raw))
        for r in range(i, j):
            if hide[r]:
                continue
            for t, away in ((H[r], 0), (A[r], 1)):
                s = T[t]
                s[2] = max(LO[r], s[2] or LO[r]); s[3] += 1; s[4] += ST[r] != "PRESEASON"
                if extras:
                    s[7] = [z for z in s[7] if dy - z <= 7] + [dy]
                    s[8] = s[8] + 1 if away else 0
        for r, h, a, gh, ga, eh, ea, (kh, ka), raw in pend:
            w, rt, rm = q["ew"], (gh + ga) - (eh + ea), (gh - ga) - (eh - ea)
            h[5], a[5] = (1 - w) * h[5] + w * rt, (1 - w) * a[5] + w * rt
            h[6], a[6] = (1 - w) * h[6] + w * rm, (1 - w) * a[6] - w * rm
            h[0] = h[0] + kh * (gh - eh); a[1] = a[1] - ka * (gh - eh); a[0] = a[0] + ka * (ga - ea); h[1] = h[1] - kh * (ga - ea)
            npl += 1
            mu = mu + mx(q["k_mu"], 1.0 / (npl + 10)) * log((gh + ga + 1.0) / (eh + ea + 1.0))
            if not NEU[r]:
                home = home + mx(q["k_home"], 1.0 / (npl + 30)) * rm / (eh + ea + 1.0)
            if raw is not None:
                gpa = 0.995 * (raw if gpa is None else gpa) + 0.005 * raw
            L[2] += 1
            z = max(1.0 / (L[2] + 30), 0.003)
            L[0] += z * (RH[r] - L[0]); L[1] += z * (RA[r] - L[1])
            if extras and ST[r] != "PRESEASON":
                season = (dy - 181) // 365.25
                if lgs[0] != season:
                    lgs = [season, 0.0, 0]
                if not NEU[r]:
                    lgs[1] += rm; lgs[2] += 1
                    h[9] += rm; h[10] += 1; a[11] -= rm; a[12] += 1
                if XH[r] == XH[r]:
                    for s, f, x, f2, x2 in ((h, RH[r], XH[r], RA[r], XA[r]), (a, RA[r], XA[r], RH[r], XH[r])):
                        s[13] += .05 * (f - x - s[13]); s[14] += .05 * (x2 - f2 - s[14])
        i = j
    if keep:
        return {**out, **aux}, dict(teams={t: s[:7] for t, s in T.items()}, pool=[mu, home, first, npl, mbar, gpa])
    return {**out, **aux} if not S else out


def tune(d, out):
    """Cumulative regulation-goal log-likelihood of every setting per league at each refit date (games since 2013, both clubs with 5 earlier games)."""
    C, cuts, res = candidates(), REFITS + [END], {}
    for pool, x in d.groupby("pool", sort=False):
        t0 = time.time()
        x = x.reset_index(drop=True)
        f = ratings(x, C)
        cnt, ok = {}, np.zeros(len(x), bool)
        for i, (h, a) in enumerate(zip(x.home, x.away)):
            ok[i] = cnt.get(h, 0) >= 5 and cnt.get(a, 0) >= 5
            cnt[h] = cnt.get(h, 0) + 1; cnt[a] = cnt.get(a, 0) + 1
        ok &= (x.day >= dayno("2013-01-01")).to_numpy() & ~x.bounded.to_numpy()
        lh, la = np.log(f["lh"]).astype(float), np.log(f["la"]).astype(float)
        ll = x.reg_h.to_numpy(float)[:, None] * lh - np.exp(lh) + x.reg_a.to_numpy(float)[:, None] * la - np.exp(la)
        res[pool] = {t: (ll[ok & (x.day < t).to_numpy()].sum(0), int((ok & (x.day < t).to_numpy()).sum())) for t in cuts}
        print(f"{pool}: {len(x)} games, {time.time() - t0:.0f} s", flush=True)
    pickle.dump((C, res), open(Path(out) / "tune.pkl", "wb"))


def new_settings(tuned, pool, t):
    """The mean of the ten best settings of a league at refit date t; its score is pulled toward all leagues with 1,500 games."""
    C, res = tuned
    N = sum(v[t][1] for v in res.values())
    al = sum(v[t][0] for v in res.values()) / N
    ll, n = res[pool][t] if pool in res else (0.0, 0)
    best = np.argsort(-(ll + LAM * al))[:10]
    return {k: float(C[k][best].mean()) for k in KEYS}


# ------------------------------------------------------------------------------------------------ calibration
_X = np.arange(G)
_D = _X[:, None] - _X[None, :]
_LF = gammaln(_X + 1)
BOUNDS = [(-.5, .5), (-.3, .3), (-1.5, 1.5), (-1.5, 1.5), (-1.5, 1.5), (-.7, .4), (0, .5), (-2.5, .3)]
B0, B1, B2 = ((np.abs(_D) == k).astype(float) for k in (0, 1, 2))


def features(f, stage, extra=()):
    c = [f["rest_h"] <= 1, f["rest_a"] <= 1, f["rest_h"] >= 4, f["rest_a"] >= 4, stage == "PLAYOFF", stage == "PRESEASON", f["nh"] < 10, f["na"] < 10,
         np.clip(f["ewt"], -4, 4), np.clip(f["ewm"], -4, 4)]
    return np.column_stack(c + [f[k] for k in extra]).astype(float)


EXTRA = {"PLAIN": (), "D1": ("g7_h", "g7_a", "away_run", "dense_h", "dense_a"), "D2": ("hres", "ares", "lres"), "D3": ("fin_h", "fin_a", "sav_h", "sav_a")}


def glm(X, lh, la, rh, ra, ridge, prior=None):
    n, m = X.shape
    g0 = np.zeros(2 * m) if prior is None else prior

    def f(g):
        a, b = np.log(lh) + X @ g[:m], np.log(la) + X @ g[m:]
        ea, eb, dg = np.exp(a), np.exp(b), g - g0
        lam = 0.0 if prior is None else LAM
        return (-(rh * a - ea + ra * b - eb).sum() + ridge * (g @ g) + lam * (dg @ dg)) / n, (np.concatenate([-(X.T @ (rh - ea)), -(X.T @ (ra - eb))]) + 2 * ridge * g + 2 * lam * dg) / n
    return minimize(f, g0.copy(), jac=True, method="L-BFGS-B").x


def grid_nll(th, l1, l2, mu, rh, ra, prior):
    """Mean negative log-likelihood of the regulation score under the served grid, with its exact gradient."""
    c, ch, t0, t1, t2, r, s, k = th
    n, m = len(l1), 0.5 * (l1 + l2)
    rho, ek = math.exp(r), math.exp(k)
    W = np.exp(t0 * B0 + t1 * B1 + t2 * B2)
    base = mu + ek * (m - mu)
    a0, b0 = base + rho * (l1 - m) + c + ch, base + rho * (l2 - m) + c - ch
    lw = np.log(W)[rh, ra]
    parts = []
    for sg in (1, -1):
        a, b = a0 + sg * s, b0 + sg * s
        U, V = np.exp(np.outer(a, _X) - _LF), np.exp(np.outer(b, _X) - _LF)
        UW = U @ W
        Z = (UW * V).sum(1)
        ex, ey = (((U * _X) @ W) * V).sum(1) / Z, (UW * V * _X).sum(1) / Z
        q = [((U @ (W * B)) * V).sum(1) / Z for B in (B0, B1, B2)]
        lp = rh * a + ra * b - _LF[rh] - _LF[ra] + lw - np.log(Z)
        da, db = rh - ex, ra - ey
        d = np.abs(rh - ra)
        g = np.column_stack([da + db, da - db, (d == 0) - q[0], (d == 1) - q[1], (d == 2) - q[2], rho * (da * (l1 - m) + db * (l2 - m)), sg * (da + db), ek * (m - mu) * (da + db)])
        parts.append((lp, g))
    top = np.maximum(parts[0][0], parts[1][0])
    p = [np.exp(x[0] - top) for x in parts]
    tot = p[0] + p[1]
    val, grad = -(np.log(0.5 * tot) + top).mean() + 0.5e-3 * th @ th, -((p[0] / tot)[:, None] * parts[0][1] + (p[1] / tot)[:, None] * parts[1][1]).mean(0) + 1e-3 * th
    if prior is not None:
        val += LAM * ((th - prior) @ (th - prior)) / n
        grad += 2 * LAM * (th - prior) / n
    return val, grad


def fit_grid(l1, l2, mu, rh, ra, prior=None):
    x0 = np.array([0, 0, 0, 0, 0, 0, 0.1, 0]) if prior is None else np.clip(prior, [b[0] for b in BOUNDS], [b[1] for b in BOUNDS])
    rh, ra = np.minimum(rh, G - 1).astype(int), np.minimum(ra, G - 1).astype(int)
    return minimize(grid_nll, x0, args=(np.log(l1), np.log(l2), mu, rh, ra, prior), jac=True, method="L-BFGS-B", bounds=BOUNDS).x


def fit_ot(l1, l2, won, prior=None):
    x, n = np.log(l1 / l2), len(l1)

    def f(b):
        z = b[0] + b[1] * x
        e, dg = expit(z) - won, b - (0 if prior is None else prior)
        lam = 1e-3 if prior is None else LAM_OT / n
        return (np.logaddexp(0, z) - won * z).mean() + lam * dg @ dg, np.array([e.mean(), (e * x).mean()]) + 2 * lam * dg
    return minimize(f, np.array([0, .5]) if prior is None else prior.copy(), jac=True, method="L-BFGS-B").x


def calibrate(d, f, X, t):
    """{league: settings} from the four years before day t; every league with 150 games gets its own, pulled toward all leagues together."""
    day, comp = d.day.to_numpy(), d.comp.to_numpy()
    w = (day < t) & (day >= t - CAL_DAYS)
    if "bounded" in d:
        w &= ~d.bounded.to_numpy()
    rh, ra, lh, la, mu = d.reg_h.to_numpy(float), d.reg_a.to_numpy(float), f["lh"], f["la"], f["mu"]
    tied, won = (d.decided == "TIE").to_numpy(), (d.final_h > d.final_a).to_numpy(float)
    m, out = X.shape[1], {}

    def one(w, pr):
        g = glm(X[w], lh[w], la[w], rh[w], ra[w], 5.0 if pr is None else 20.0, None if pr is None else np.concatenate([pr["gh"], pr["ga"]]))
        l1, l2 = lh * np.exp(X @ g[:m]), la * np.exp(X @ g[m:])
        th = fit_grid(l1[w], l2[w], mu[w], rh[w], ra[w], None if pr is None else pr["theta"])
        o = w & (rh == ra) & ~tied
        be = fit_ot(l1[o], l2[o], won[o], None if pr is None else pr["beta"]) if pr is None or o.sum() >= 20 else pr["beta"]
        return dict(gh=g[:m], ga=g[m:], theta=th, beta=be, n=int(w.sum()))
    out["_pooled"] = one(w, None)
    for c in np.unique(comp[w]):
        wc = w & (comp == c)
        if wc.sum() >= MIN_OWN:
            out[c] = one(wc, out["_pooled"])
            if tied[wc].any():                    # level after overtime counts as a draw outside the play-offs: the share of level games that stay level
                lv = wc & (rh == ra) & (d.stage != "PLAYOFF").to_numpy()
                out[c]["draw"] = float(tied[lv].mean())
    return out


def dists(cal, comp, stage, lh, la, X, mu):
    """Final margin (-12..12) and total (0..25) probabilities per game."""
    n = len(lh)
    pm, pt, tie = np.zeros((n, 2 * G - 1)), np.zeros((n, 2 * G)), np.zeros(n)
    for c in np.unique(comp):
        i = np.where(comp == c)[0]
        k = cal.get(c, cal["_pooled"])
        l1, l2 = np.log(lh[i]) + X[i] @ k["gh"], np.log(la[i]) + X[i] @ k["ga"]
        cc, ch, t0, t1, t2, r, s, kk = k["theta"]
        m = 0.5 * (l1 + l2)
        base, W = mu[i] + math.exp(kk) * (m - mu[i]), np.exp(t0 * B0 + t1 * B1 + t2 * B2)
        pr = 0
        for sg in (s, -s):
            U = np.exp(np.outer(base + math.exp(r) * (l1 - m) + cc + ch + sg, _X) - _LF)
            V = np.exp(np.outer(base + math.exp(r) * (l2 - m) + cc - ch + sg, _X) - _LF)
            q = U[:, :, None] * V[:, None, :] * W
            pr = pr + 0.5 * q / q.sum((1, 2), keepdims=True)
        ot = expit(k["beta"][0] + k["beta"][1] * (l1 - l2))
        dr = np.where(stage[i] == "PLAYOFF", 0.0, k.get("draw", 0.0))
        for z in range(-(G - 1), G):
            if z:
                pm[i, G - 1 + z] = pr[:, _D == z].sum(1)
        lv = pr[:, _X, _X]
        pm[i, G] += ot * (1 - dr) * lv.sum(1); pm[i, G - 2] += (1 - ot) * (1 - dr) * lv.sum(1); pm[i, G - 1] = dr * lv.sum(1)
        tot = _X[:, None] + _X[None, :]
        for z in range(2 * G - 1):
            pt[i, z] = pr[:, (tot == z) & (_D != 0)].sum(1)
        pt[i[:, None], 2 * _X + 1] += (1 - dr)[:, None] * lv
        pt[i[:, None], 2 * _X] += dr[:, None] * lv
        tie[i] = lv.sum(1)
    return pm, pt, tie


# ------------------------------------------------------------------------------------------------ runs
def rate_all(d, settings, hide=None, extras=False):
    """ratings() league by league, put back in table order. settings: {pool: q}."""
    F0 = {}
    for pool, x in d.groupby("pool", sort=False):
        f = ratings(x, settings[pool], None if hide is None else hide[x.index.to_numpy()], extras=extras)
        for k, v in f.items():
            F0.setdefault(k, np.full(len(d), np.nan))[x.index.to_numpy()] = v
    return F0


def walk(d, tuned, names, hide=None, log=print):
    """Forecasts of parts A and B for every game from the first refit date on; each stretch uses settings and calibration fitted on earlier games only."""
    day, comp, stage, pools = d.day.to_numpy(), d.comp.to_numpy(), d.stage.to_numpy(), list(d.pool.unique())
    extras = list(names) != ["PLAIN"]
    fa = rate_all(d, {p: served_settings(p) for p in pools}, hide, extras)
    res = {(part, n): [np.full((len(d), 2 * G - 1), np.nan, np.float32), np.full((len(d), 2 * G), np.nan, np.float32)] for part in "AB" for n in names}
    aux = {k: fa[k] for k in ("nh", "na", "lev_h", "lev_a", "lev_n")}
    level = [np.full((len(d), 2 * G - 1), np.nan, np.float32), np.full((len(d), 2 * G), np.nan, np.float32)]
    for a, b in zip(REFITS, REFITS[1:] + [END + 1]):
        t0 = time.time()
        now = np.where((day >= a) & (day < b))[0]
        fb = rate_all(d, {p: new_settings(tuned, p, a) for p in pools}, hide, extras)
        for part, f in (("A", fa), ("B", fb)):
            for n in names:
                f0 = {k: np.nan_to_num(v) if k in EXTRA["D3"] else v for k, v in f.items()} if extras else f
                X = features(f0, stage, EXTRA[n])
                cal = calibrate(d if hide is None else d[~hide], f if hide is None else {k: v[~hide] for k, v in f.items()}, X if hide is None else X[~hide], a)
                r = res[part, n]
                r[0][now], r[1][now], _ = dists(cal, comp[now], stage[now], f["lh"][now], f["la"][now], X[now], f["mu"][now])
                if part == "A" and n == "PLAIN":
                    h, w = fa["lev_h"][now], fa["lev_a"][now]
                    level[0][now], level[1][now], _ = dists(cal, comp[now], stage[now], h, w, np.zeros((len(now), X.shape[1])), 0.5 * np.log(h * w))
        log(f"refit {a} done: {len(now)} games forecast, {time.time() - t0:.0f} s", flush=True)
    return res, level, aux


if __name__ == "__main__":
    cmd, table, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    d = load(table)
    if cmd == "tune":
        tune(d, out)
    elif cmd == "walk":
        tuned = pickle.load(open(out / "tune.pkl", "rb"))
        res, level, aux = walk(d, tuned, sys.argv[4].split(",") if len(sys.argv) > 4 else ["PLAIN"])
        pickle.dump(dict(res=res, level=level, aux=aux), open(out / "walk.pkl", "wb"))
        d.to_pickle(out / "games.pkl")
    elif cmd == "final":
        import ship
        ship.write(d, pickle.load(open(out / "tune.pkl", "rb")), out)
