"""Soccer bookmaker-free round (22 December 2026): walk-forward test of the pre-listed pieces in plan.md.

    python lab.py extra              # online features of pieces 3-6 -> <private>/free/extra.parquet
    python lab.py screen             # LAYER, and LAYER + one piece at a time -> results/screen.csv
    python lab.py final              # the combination the rule keeps -> results/final_*.csv, <private>/free/final.parquet
    python lab.py joint              # pieces 7-8: dependence between halves, goals and corners -> results/joint_*.csv
    python export_free.py            # params/free.json + params/state.csv.gz (state to 15 Dec 2026)

Private inputs (env SOCCER_FREE_PRIV, default ~/sports_private_data/model_boost_2026_12_17/soccer): tables/games.parquet,
folds/{model,features,model_probs}.parquet (../experiments.py folds, evaluate) and improve_model/frame.parquet
(../improve_model/improve.py frame). No price or line is read anywhere: a line is only the threshold being asked about.
"""
from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import special
from scipy.optimize import minimize

HERE = Path(__file__).resolve().parent
SOC = HERE.parent
W = HERE.parents[3]
for p in (str(W / "harness"), str(SOC / "improve_model"), str(SOC), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
import model as M  # noqa: E402
import improve as IM  # noqa: E402
from dist import p_over  # noqa: E402

PRIV = Path(os.environ.get("SOCCER_FREE_PRIV", Path.home() / "sports_private_data/model_boost_2026_12_17/soccer"))
OUT = PRIV / "free"
RES = HERE / "results"
BASEP = HERE / "params/base"          # the free model's own ratings and trees (../params belongs to the older models)
LINES = IM.LINES
FAMS = ("ft", "fh", "corners")
DEV, EXPOSED = range(2016, 2023), range(2023, 2027)
WIN = 6
S = json.loads((SOC / "improve_model/results/improve_frozen.json").read_text())["settings"]
COLS = ["gid", "date", "comp", "kh", "ka", "ngh", "nga", "cngh", "cnga"] + \
    [f"{a}_{f}" for a in ("y", "m1", "m2", "mbase") for f in FAMS]


def day_of(d):
    return d.date.values.astype("datetime64[D]").astype(np.int64)


# ------------------------------------------------------------------------------------------ pieces 3-6: features
def stage_features(F, cc, day, is_cup, dated=None):
    """(early, new) of piece STAGE for every row of F (sorted by date), from earlier dates only. `dated`: False where only a last possible
    day is known; such a row counts as a game of its teams, but starts no season."""
    dated = np.ones(len(F), bool) if dated is None else np.asarray(dated)
    # season stage: days since the competition last had a break of 45+ days (known on the day of the game)
    early = np.zeros(len(F))
    order = np.arange(len(F))
    for c, ix in pd.Series(order).groupby(cc):
        ix = ix.to_numpy(); ix = ix[dated[ix]]; d = day[ix]
        if not len(ix):
            continue
        ud = np.unique(d)
        br = np.r_[True, np.diff(ud) >= 45]
        start = np.maximum.accumulate(np.where(br, ud, 0))
        first = ud[0]
        st = start[np.searchsorted(ud, d)]
        early[ix] = np.exp(-(d - st) / 45.0) * (st > first)
    first_day = pd.Series(day).groupby(cc).transform("min").to_numpy()
    # newcomers: a team with fewer than 5 games in this competition over the last 400 days (leagues only)
    kh = pd.factorize(pd.concat([F.kh, F.ka]))[0]
    n = len(F)
    long = pd.DataFrame({"t": kh, "c": np.r_[cc, cc], "d": np.r_[day, day], "row": np.r_[order, order]})
    long = long.sort_values(["t", "c", "d"], kind="stable")
    grp = (long.t.to_numpy().astype(np.int64) * 1000 + long.c.to_numpy())
    d = long.d.to_numpy()
    # position of the first game of the same team-competition within 400 days before d
    key = grp * 100_000 + d
    lo = np.searchsorted(key, grp * 100_000 + d - 400, side="left")
    hi = np.searchsorted(key, key, side="left")          # games on earlier days only
    long["cnt"] = hi - lo
    nc = np.zeros(n)
    np.add.at(nc, long.row.to_numpy(), (long.cnt.to_numpy() < 5).astype(float))
    new = np.where(is_cup | (day - first_day < 400), 0.0, nc)
    return early, new


def extra():
    t = time.time()
    F = pd.read_parquet(PRIV / "improve_model/frame.parquet", columns=COLS)
    g = pd.read_parquet(PRIV / "tables/games.parquet")
    assert (g.kh.to_numpy() == F.kh.to_numpy()).all() and (g.ka.to_numpy() == F.ka.to_numpy()).all()
    day = day_of(F)
    comps = pd.Index(sorted(F.comp.unique()))
    cc = comps.get_indexer(F.comp)
    X = pd.read_parquet(PRIV / "folds/features.parquet", columns=["llh", "lla"])
    E = pd.DataFrame({"gid": F.gid, "ald": np.abs(X.llh - X.lla).to_numpy(), "llh": X.llh, "lla": X.lla})
    one = np.zeros(len(F), int)
    for f in FAMS:
        y, m = F["y_" + f].to_numpy(float), F["mbase_" + f].to_numpy(float)
        g0 = IM.GBAR[f]
        (o,), _, _ = IM.online([cc], day, y, m, len(comps), 120.0, 40.0, g0)
        E["fast_" + f] = o
        (o,), _, _ = IM.online([one], day, y, m, 1, 60.0, 2000.0, g0)
        E["glob_" + f] = o
        ok = np.isfinite(y) & np.isfinite(m)
        (o,), _, _ = IM.online([cc], day, np.where(ok, (y - m) ** 2, np.nan), np.where(ok, m, np.nan), len(comps),
                               1460.0, 100.0, g0)
        E["disp_" + f] = o
        print("online", f, round(time.time() - t), flush=True)
    early, new = stage_features(F, cc, day, (g.cup | g.intl_club).to_numpy(), None if "bounded" not in g else ~g.bounded.to_numpy(bool))
    E["early"], E["new"] = early, new
    print("stage", round(time.time() - t), flush=True)
    # two more learning speeds of the stage-1 ratings
    P = M.Params(**json.loads((BASEP / "stage1_params.json").read_text()))
    e, *_ = M.encode(g)
    for tag, a, b in (("f", 2.5, 3.0), ("s", 0.4, 0.33)):
        Q = replace(P, k_team=P.k_team * a, k_mu=P.k_mu * b, k_fh=P.k_fh * b, k_fht=P.k_fht * a, k_ct=P.k_ct * a, k_cm=P.k_cm * b)
        o, _ = M.run(e, Q)
        for f, v in (("ft", o["lh"] + o["la"]), ("fh", o["lfh"]), ("corners", o["lch"] + o["lca"])):
            E[f"sp{tag}_{f}"] = np.log(v)
        print("speed", tag, round(time.time() - t), flush=True)
    OUT.mkdir(exist_ok=True)
    E.to_parquet(OUT / "extra.parquet", index=False)


# ------------------------------------------------------------------------------------------ distributions
def nb_ll(mu, alpha, y):
    r = 1 / np.maximum(alpha, 1e-6)
    return special.gammaln(y + r) - special.gammaln(r) + r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu))


def fit_alpha(mu, y, Z):
    """alpha = max(0, a0 + a1 disp + a2 |mismatch|) by NB likelihood."""
    def f(b):
        return -nb_ll(mu, np.maximum(Z @ b, 1e-6), y).mean()
    b0 = np.zeros(Z.shape[1]); b0[0] = 0.02
    r = minimize(f, b0, method="Nelder-Mead", options=dict(xatol=1e-4, fatol=1e-8, maxiter=400))
    return r.x


def smooth_fit(mu, alpha, y, lines):
    """One calibration per family: logit p' = a + b logit p + c z, fitted on rows with p in 0.20-0.80 only."""
    L, Z, O = [], [], []
    sd = np.sqrt(mu + alpha * mu ** 2)
    for k in lines:
        p = p_over(mu, alpha, k)
        u = (p >= .2) & (p <= .8)
        L.append(special.logit(p[u])); Z.append(((k - mu) / sd)[u]); O.append((y > k)[u].astype(float))
    L, Z, O = map(np.concatenate, (L, Z, O))
    A = np.c_[np.ones(len(L)), L, Z]
    prior = np.array([0., 1., 0.])

    def f(b):
        e = A @ b
        q = special.expit(e)
        return (np.logaddexp(0, e) - O * e).sum() + 10 * ((b - prior) ** 2).sum(), A.T @ (q - O) + 20 * (b - prior)
    return minimize(f, prior, jac=True, method="L-BFGS-B").x


# ------------------------------------------------------------------------------------------ walk-forward
class Lab:
    def __init__(self):
        F = pd.read_parquet(PRIV / "improve_model/frame.parquet", columns=COLS)
        self.F, self.day, self.yr = F, day_of(F), F.date.dt.year.to_numpy()
        self.teams = pd.Index(sorted(set(F.kh) | set(F.ka)))
        self.comps = pd.Index(sorted(F.comp.unique()))
        self.ents = (self.teams.get_indexer(F.kh), self.teams.get_indexer(F.ka), self.comps.get_indexer(F.comp),
                     len(self.teams), len(self.comps))
        self.E = pd.read_parquet(OUT / "extra.parquet")
        self.X, self.st, self.B, self.row, self.ok = {}, {}, {}, {}, {}
        for f in FAMS:
            self.X[f], self.st[f] = IM.layer_columns(F, f, S[f], self.day, self.ents)
            cols = ["gid", "year", "y"] + [f"{IM.BASE_MODEL[f]}_p{k}" for k in LINES[f]]
            mp = PRIV / "folds/model_probs.parquet"       # the older model, only for comparing; refit.py does without it
            B = pd.read_parquet(mp, filters=[("family", "=", f)], columns=cols) if mp.exists() else pd.DataFrame(columns=cols, dtype=float)
            B.columns = ["gid", "year", "y"] + [f"main_p{k}" for k in LINES[f]]
            self.B[f] = B.reset_index(drop=True)          # gid = row number of games.parquet = frame row
            x = self.X[f]
            ok = np.isfinite(F["y_" + f]) & np.isfinite(x.lm1) & np.isfinite(x.lm2) & (F.ngh >= 3) & (F.nga >= 3)
            if f == "corners":
                ok &= (F.cngh >= 3) & (F.cnga >= 3)
            self.ok[f] = ok.to_numpy()

    def columns(self, f, pieces):
        X = self.X[f].copy()
        E = self.E
        if "FAST" in pieces:
            X["fast"], X["glob"] = E["fast_" + f], E["glob_" + f]
        if "STAGE" in pieces:
            X["early"], X["new"] = E.early, E.new
            X["early_new"], X["early_to"] = E.early * E.new, E.early * X["to"]
        if "SPEED" in pieces:
            X["spf"], X["sps"] = E["spf_" + f], E["sps_" + f]
        return X

    def fit(self, f, pieces, Y, X):
        F = self.F
        y = F["y_" + f].to_numpy(float)
        tr = self.ok[f] & (self.yr >= Y - WIN) & (self.yr < Y)
        b = IM.poisson_glm(X[tr], y[tr])
        mu = IM.glm_predict(b, X[tr])
        out = dict(b=b.tolist(), cols=list(X.columns), n_train=int(tr.sum()), train_years=f"{Y - WIN}-{Y - 1}")
        if "DISP" in pieces:
            Z = np.c_[np.ones(tr.sum()), self.E["disp_" + f].to_numpy()[tr], self.E.ald.to_numpy()[tr]]
            a = fit_alpha(mu, y[tr], Z)
            alpha = np.maximum(Z @ a, 0)
            out["alpha"] = a.tolist()
        else:
            r = M.fit_dispersion(mu, y[tr])
            alpha = np.full(len(mu), 0.0 if r > 1e6 else 1 / r)
            out["r"] = r
        if "CAL" in pieces:
            out["cal"] = smooth_fit(mu, alpha, y[tr], LINES[f]).tolist()
        else:
            out["platt"] = {str(k): list(M.platt_fit(p_over(mu, alpha, k), (y[tr] > k).astype(float))) for k in LINES[f]}
        return out

    def apply(self, f, fit, rows, X):
        mu = IM.glm_predict(np.array(fit["b"]), X.iloc[rows])
        if "alpha" in fit:
            Z = np.c_[np.ones(len(rows)), self.E["disp_" + f].to_numpy()[rows], self.E.ald.to_numpy()[rows]]
            alpha = np.maximum(Z @ np.array(fit["alpha"]), 0)
        else:
            alpha = np.full(len(mu), 0.0 if fit["r"] > 1e6 else 1 / fit["r"])
        ps = {}
        for k in LINES[f]:
            p = p_over(mu, alpha, k)
            if "cal" in fit:
                a, b, c = fit["cal"]
                ps[k] = special.expit(a + b * special.logit(p) + c * (k - mu) / np.sqrt(mu + alpha * mu ** 2))
            else:
                ps[k] = M.platt_apply(p, fit["platt"][str(k)])
        return ps, mu, alpha

    def walk(self, f, pieces, years=range(2016, 2027), last_fit=False):
        X = self.columns(f, pieces)
        B = self.B[f]
        P = {k: np.full(len(B), np.nan) for k in LINES[f]}
        mus, als, fits = np.full(len(B), np.nan), np.full(len(B), np.nan), {}
        for Y in list(years) + ([2027] if last_fit else []):
            fits[str(Y)] = ft = self.fit(f, pieces, Y, X)
            ix = np.flatnonzero(B.year.to_numpy() == Y)
            if Y == 2027 or not len(ix):
                continue
            ps, mu, al = self.apply(f, ft, B.gid.to_numpy()[ix], X)
            mus[ix], als[ix] = mu, al
            for k in LINES[f]:
                P[k][ix] = ps[k]
        return P, mus, als, fits

    def stacked(self, f, years, realistic=True):
        """(row index, line) pairs scored, fixed by MAIN's probability."""
        B = self.B[f]
        yy = B.year.isin(years).to_numpy()
        rows, lines = [], []
        for k in LINES[f]:
            p = B[f"main_p{k}"].to_numpy()
            u = yy & ((p >= .2) & (p <= .8) if realistic else True)
            r = np.flatnonzero(u)
            rows.append(r); lines.append(np.full(len(r), k))
        return np.concatenate(rows), np.concatenate(lines)


def take(P, rows, lines):
    out = np.empty(len(rows))
    for k in np.unique(lines):
        u = lines == k
        out[u] = P[k][rows[u]]
    return out


def compare(L, f, new, old, years, realistic=True, reps=1000):
    import score as SC
    r, k = L.stacked(f, years, realistic)
    y = (L.B[f].y.to_numpy()[r] > k).astype(float)
    a, b = take(new, r, k), take(old, r, k)
    d = SC.paired(a, b, y, r, reps=reps)
    br = SC.paired(a, b, y, r, loss=SC.brier, reps=200)
    d.update(brier_new=br["new"], brier_old=br["old"], slope_new=SC.slope(a, y)[0], slope_old=SC.slope(b, y)[0])
    return d


def main_p(L, f):
    return {k: L.B[f][f"main_p{k}"].to_numpy() for k in LINES[f]}


def screen():
    L = Lab()
    rows = []
    OUT.mkdir(exist_ok=True)
    for f in FAMS:
        t = time.time()
        base, mu, al, _ = L.walk(f, ())
        m = main_p(L, f)
        for yrs, tag in ((DEV, "dev"), (EXPOSED, "exposed")):
            for real in (True, False):
                rows.append(dict(family=f, variant="LAYER", against="MAIN", years=tag, lines="realistic" if real else "all",
                                 **compare(L, f, base, m, yrs, real)))
        for v in ("CAL", "DISP", "FAST", "STAGE", "SPEED"):
            P, *_ = L.walk(f, (v,))
            for yrs, tag in ((DEV, "dev"), (EXPOSED, "exposed")):
                rows.append(dict(family=f, variant=v, against="LAYER", years=tag, lines="realistic",
                                 **compare(L, f, P, base, yrs)))
            print(f, v, round(time.time() - t), "s", rows[-2]["diff"], rows[-2]["lo"], rows[-2]["hi"], "| exposed",
                  rows[-1]["diff"], rows[-1]["lo"], rows[-1]["hi"], flush=True)
            pd.DataFrame(rows).to_csv(RES / "screen.csv", index=False)
    print(pd.DataFrame(rows).to_string())


# ------------------------------------------------------------------------------------------ the rule, then the tables
def final():
    """Apply the rule of plan.md to screen.csv, score the kept combination, write tables and the walk-forward curves."""
    import score as SC
    import dist as D
    L = Lab()
    scr = pd.read_csv(RES / "screen.csv")
    choice, rows, yrs_rows, cal, cur = {}, [], [], [], []
    for f in FAMS:
        d = scr[(scr.family == f) & (scr.against == "LAYER") & (scr.years == "dev")]
        kept = tuple(d[d.hi < 0].variant)
        base, *_ = L.walk(f, ())
        m = main_p(L, f)
        P, mu, al, fits = L.walk(f, kept, last_fit=True)
        c = {t: compare(L, f, P, base, y, reps=1000) for t, y in (("dev", DEV), ("exposed", EXPOSED))} if kept else {}
        cm = compare(L, f, P, m, EXPOSED, reps=1000)
        ok = bool(kept) and c["dev"]["hi"] < 0 and c["exposed"]["diff"] <= 0 and cm["diff"] <= 0
        if kept and not ok:
            P, mu, al, fits = L.walk(f, (), last_fit=True)
        choice[f] = dict(screened_in=list(kept), served=list(kept) if ok else [], passed=ok,
                         check={k: {q: v[q] for q in ("diff", "lo", "hi")} for k, v in c.items()})
        (OUT / f"fits_{f}.json").write_text(json.dumps(fits))
        for yr, tag in ((DEV, "2016-2022 development"), (EXPOSED, "2023-2026 exposed")):
            for real in (True, False):
                for old, nm in ((m, "MAIN"), (base, "LAYER")):
                    rows.append(dict(family=f, against=nm, years=tag, lines="realistic" if real else "all served",
                                     **compare(L, f, P, old, yr, real, reps=4000)))
        for Y in range(2016, 2027):
            yrs_rows.append(dict(family=f, year=Y, against="MAIN", **compare(L, f, P, m, [Y])))
        for yr, tag in ((DEV, "dev"), (EXPOSED, "exposed")):
            r, k = L.stacked(f, yr, True)
            y = (L.B[f].y.to_numpy()[r] > k).astype(float)
            for nm, q in (("MAIN", m), ("FREE", P)):
                for b, n, pm, om in SC.calibration(take(q, r, k), y, 20):
                    cal.append(dict(family=f, years=tag, model=nm, bin=b, rows=n, mean_p=pm, observed=om))
        z = L.B[f][["gid", "year", "y"]].assign(family=f, mu=mu, alpha=al)
        for k in LINES[f]:
            z[f"p{k}"] = P[k]
        cur.append(z)
        print(f, choice[f], flush=True)
        pd.DataFrame(rows).to_csv(RES / "final_compare.csv", index=False)
    pd.DataFrame(yrs_rows).to_csv(RES / "final_by_year.csv", index=False)
    pd.DataFrame(cal).to_csv(RES / "final_calibration.csv", index=False)
    pd.concat(cur).to_parquet(OUT / "final.parquet", index=False)
    (RES / "choice.json").write_text(json.dumps(choice, indent=1))
    print(pd.DataFrame(rows).drop(columns=["rows"]).round(5).to_string())


# ------------------------------------------------------------------------------------------ pieces 7 and 8
PAIRS_GOALS = [(.5, 1.5), (.5, 2.5), (.5, 3.5), (1.5, 2.5), (1.5, 3.5)]
PAIRS_CORNERS = [("ft", 2.5, 9.5), ("ft", 2.5, 10.5), ("ft", 3.5, 9.5), ("fh", .5, 9.5), ("fh", 1.5, 10.5)]


def joint_test():
    """Four-cell log loss of real contract pairs: product of the two p, joint with independence, joint with the
    dependence fitted on years Y-6..Y-1. All versions have the same margins, so only the dependence is judged."""
    import score as SC
    import dist as D
    Z = pd.read_parquet(OUT / "final.parquet")
    fits = {f: json.loads((OUT / f"fits_{f}.json").read_text()) for f in FAMS}
    W_ = {f: Z[Z.family == f].set_index("gid") for f in FAMS}
    g = W_["ft"][["year", "y", "mu", "alpha"]].join(W_["fh"][["y", "mu", "alpha"]], rsuffix="_fh", how="inner")
    g = g.join(W_["corners"][["y", "mu", "alpha"]], rsuffix="_c", how="left").reset_index()
    ms = g.mu - g.mu_fh
    e1, e2 = g.y_fh - g.mu_fh, (g.y - g.y_fh) - ms
    zg, zc = (g.y - g.mu) / np.sqrt(g.mu + g.alpha * g.mu ** 2), (g.y_c - g.mu_c) / np.sqrt(g.mu_c + g.alpha_c * g.mu_c ** 2)
    par, out = [], []
    # years 2016-2018 have no earlier walk-forward means to fit on, so the test starts in 2019
    for Y in range(2019, 2028):
        tr = ((g.year < Y) & (g.year >= Y - WIN)).to_numpy()
        th = float((e1 * e2)[tr].sum() / (g.mu_fh * ms)[tr].sum())
        q = tr & zc.notna().to_numpy()
        ph = float((zg * zc)[q].mean())
        par.append(dict(year=Y, theta_halves=th, phi_goals_corners=ph, games=int(tr.sum()), corner_games=int(q.sum())))
        G = g[g.year == Y]
        for i in range(0, len(G), 4000):
            B = G.iloc[i:i + 4000]
            cu = {f: D.curve(B[m], B[a], fits[f][str(Y)]["platt"], f) for f, m, a in
                  (("ft", "mu", "alpha"), ("fh", "mu_fh", "alpha_fh"))}
            pt, pf = D.pmf(cu["ft"]), D.pmf(cu["fh"])
            Qs = [D.goals_grid(B.mu_fh.to_numpy(), B.mu.to_numpy(), x, pf, pt) for x in (0.0, th)]
            for lh, lt in PAIRS_GOALS:
                po, qo = cu["fh"][:, int(lh)], cu["ft"][:, int(lt)]
                u = (po > .2) & (po < .8) & (qo > .2) & (qo < .8)
                oh, ot = (B.y_fh > lh).to_numpy(), (B.y > lt).to_numpy()
                cells = [np.where(oh, po, 1 - po) * np.where(ot, qo, 1 - qo)]
                for Q in Qs:
                    a, b = int(lh) + 1, int(lt) + 1
                    oo = Q[:, a:, b:].sum((1, 2))
                    cells.append(np.where(oh, np.where(ot, oo, po - oo), np.where(ot, qo - oo, 1 - po - qo + oo)))
                    if len(cells) == 2:
                        both0 = oo
                    both = oo
                out.append(pd.DataFrame(dict(kind="FH x FT", pair=f"FH {lh} & FT {lt}", year=Y, gid=B.gid.to_numpy()[u],
                                             product=cells[0][u], indep=cells[1][u], dep=cells[2][u], both=(oh & ot)[u],
                                             p_both_product=(po * qo)[u], p_both_indep=both0[u], p_both=both[u])))
            C = np.flatnonzero(B.y_c.notna().to_numpy())
            if len(C):
                Bc = B.iloc[C]
                cc = D.curve(Bc.mu_c, Bc.alpha_c, fits["corners"][str(Y)]["platt"], "corners")
                pc = D.pmf(cc)
                R = {"ft": D.corner_grid(pt[C], pc, ph)}
                # first-half goals see corners only through the 90-minute total
                cond = R["ft"] / np.maximum(pt[C][:, :, None], 1e-300)
                R["fh"] = np.einsum("nat,ntc->nac", Qs[1][C], cond)
                for f, lg, lc in PAIRS_CORNERS:
                    po, qo = cu[f][C, int(lg)], cc[:, int(lc)]
                    u = (po > .2) & (po < .8) & (qo > .2) & (qo < .8)
                    og, oc = ((Bc.y if f == "ft" else Bc.y_fh) > lg).to_numpy(), (Bc.y_c > lc).to_numpy()
                    oo = R[f][:, int(lg) + 1:, int(lc) + 1:].sum((1, 2))
                    ind = np.where(og, po, 1 - po) * np.where(oc, qo, 1 - qo)
                    dep = np.where(og, np.where(oc, oo, po - oo), np.where(oc, qo - oo, 1 - po - qo + oo))
                    out.append(pd.DataFrame(dict(kind="goals x corners", pair=f"{f.upper()} {lg} & C {lc}", year=Y,
                                                 gid=Bc.gid.to_numpy()[u], product=ind[u], indep=ind[u], dep=dep[u],
                                                 both=(og & oc)[u], p_both_product=(po * qo)[u], p_both_indep=(po * qo)[u],
                                                 p_both=oo[u])))
        print(Y, par[-1], flush=True)
    O = pd.concat(out, ignore_index=True)
    rows = []
    for (kind, tag), q in O.groupby(["kind", np.where(O.year <= 2022, "2019-2022 development", "2023-2026 exposed")]):
        for new, old in (("indep", "product"), ("dep", "indep")):
            if (q[new] == q[old]).all():
                continue
            d = SC.paired(q[new], q[old], np.ones(len(q)), q.gid.to_numpy(), reps=2000)
            rows.append(dict(kind=kind, years=tag, pair="all", new=new, old=old, **{k: d[k] for k in ("games", "rows", "diff", "lo", "hi")}))
        for pr, z in q.groupby("pair"):
            rows.append(dict(kind=kind, years=tag, pair=pr, new="both sides over", games=len(z), observed=z.both.mean(),
                             product=z.p_both_product.mean(), independent_joint=z.p_both_indep.mean(), served_joint=z.p_both.mean()))
    pd.DataFrame(rows).to_csv(RES / "joint_test.csv", index=False)
    pd.DataFrame(par).to_csv(RES / "joint_params.csv", index=False)
    R = pd.DataFrame(rows)
    R = R[(R.pair == "all") & (R.new == "dep")].set_index(["kind", R[(R.pair == "all") & (R.new == "dep")].years.str[10:]])
    keep = {k: bool(R.loc[(n, "development"), "hi"] < 0 and R.loc[(n, "exposed"), "diff"] <= 0)
            for k, n in (("halves", "FH x FT"), ("corners", "goals x corners"))}
    (RES / "joint_keep.json").write_text(json.dumps(keep))
    print(keep)
    print(pd.DataFrame(rows).round(5).to_string())


if __name__ == "__main__":
    {"extra": extra, "screen": screen, "final": final, "joint": joint_test}[sys.argv[1]]()
