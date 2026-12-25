"""Full retrain of the no-odds American football model, 23 Dec 2026 ("Round two" of plan_20261223.md). No price is read.
    python retrain.py table     # data/american_football/final_training/{games,after_cutoff}.csv.gz
    python retrain.py walk      # refit every year 2016-2026: release, retrain, three groups of derived stats
    python retrain.py score     # results/retrain.csv
    python retrain.py proof     # the same fit on the release's table gives the release's files back
    python retrain.py final     # free/params/retrain_20261223.json: the fit on every game finished by the cutoff      (about 2 minutes)
    python retrain.py handover verify     # copies of the other inputs into final_training, and a refit from that folder alone
Cutoff set by the owner: 22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00Z."""
import json
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lines as Z  # noqa: E402
import walk as W  # noqa: E402

M, E, V1, V2 = W.M, W.E, W.V1, W.V2
FT = W.SW + "/data/american_football/final_training"
OLD = W.SW + "/training/model_boost_2026_12_17/american_football"
NEW = W.SW + "/data/american_football/"
CUTOFF, LAST_DAY = "2026-12-21T13:00Z", "2026-12-20"          # every game of the US date 20 December was over by the cutoff, none of 21 December was
T0 = time.time()
GROUPS = {"D1": ["fm_h", "fm_a", "ft_h", "ft_a", "sos_h", "sos_a"], "D2": ["edge", "split_h", "split_a"], "D3": ["vol_h", "vol_a", "luck_h", "luck_a", "load_h", "load_a"]}


def log(*a):
    print(round(time.time() - T0), *a, flush=True)


def table():
    os.makedirs(FT, exist_ok=True)
    d = pd.read_csv(OLD + "/tables/games.csv", low_memory=False, dtype=str)
    out = []
    for f in ("new_results.csv", "after_cutoff_results.csv"):
        n = pd.read_csv(NEW + f, dtype=str)
        for c in ("div_home", "div_away"):
            n.loc[n.pool.eq("NFL"), c] = "NFL"
        n["roof"] = n.get("roof")
        out.append(n)
    new, late = out
    assert (new.over_by_utc < CUTOFF).all() and (late.over_by_utc >= CUTOFF).all() and new.date.max() <= LAST_DAY
    g = pd.concat([d, new[[c for c in d.columns if c in new]]], ignore_index=True)
    assert not g.duplicated(["comp", "date", "home", "away"]).any() and not (set(g.columns) & W.ODDS)
    g.to_csv(FT + "/games.csv.gz", index=False)
    late[[c for c in [*d.columns, "start_utc", "over_by_utc"] if c in late]].to_csv(FT + "/after_cutoff.csv.gz", index=False)
    new[["source_ref", "home_qb_id", "away_qb_id", "home_qb", "away_qb"]][new.pool.eq("NFL")].to_csv(FT + "/nfl_starters_new_games.csv", index=False)
    print(len(d), "+", len(new), "=", len(g), "| after the cutoff", len(late), "|", new.comp.value_counts().to_dict(), "|", g.source.value_counts().to_dict())


def derived(d, F):
    """D1-D3, each value from games of earlier days."""
    S = {}

    class Rec(M.Rater):
        def features(self, pool, home, away, *a):
            x = super().features(pool, home, away, *a)
            S.setdefault("r", []).append((x[0].O + x[0].D, x[1].O + x[1].D))
            return x
    keep, M.Rater = M.Rater, Rec
    try:
        F2 = M.rate(d, E.stage1_params())
    finally:
        M.Rater = keep
    assert np.allclose(F2.r_margin, F.r_margin)
    st = np.array(S["r"])
    m, t = (d.hs - d.as_).to_numpy(float), (d.hs + d.as_).to_numpy(float)
    rm, rt = np.clip(m - F.r_margin.to_numpy(), -35, 35), np.clip(t - F.r_total.to_numpy(), -40, 40)
    from math import erf
    won = np.array([(np.sign(x) + 1) / 2 - 0.5 * (1 + erf(x / 13.0 / 2 ** 0.5)) for x in m])
    X = {c: np.zeros(len(d)) for g in GROUPS.values() for c in g}
    H, edge, pend, cur = {}, {}, [], None
    keys = list(zip(d.rpool, d.home, d.away, d.comp, d.day, d.season, d.neutral))

    def read(k, day, sea):
        h = H.get(k)
        if h is None:
            return 0.0, 0.0, 0.0, 0.0, 13.0, 0.0, 0.0
        l10 = h["r"][-10:]
        sos = np.mean([v for s, v in h["opp"] if s == sea]) if any(s == sea for s, _ in h["opp"]) else 0.0
        w = 0.5 ** ((day - h["last"]) / 730)
        sp = h["hs"] * w / (h["hn"] * w + 8) - h["as"] * w / (h["an"] * w + 8)
        return h["fm"] / (h["fw"] + 1), h["ft"] / (h["fw"] + 1), sos, sp, ((13.0 ** 2 * 6 + sum(v * v for v, _ in l10)) / (6 + len(l10))) ** 0.5, sum(v for _, v in l10), float(sum(day - q <= 28 for q in h["days"]))
    for i, (pool, a, b, comp, day, sea, neu) in enumerate(keys):
        if day != cur:
            for j in pend:
                p, ha, aw, c, dy, se, ne = keys[j]
                if not ne:
                    e = edge.get(c, (0.0, 0.0))
                    f = 0.5 ** (1 / 400)
                    edge[c] = (e[0] * f + rm[j], e[1] * f + 1)
                for k, s, o in (((p, ha), 1, st[j, 1]), ((p, aw), -1, st[j, 0])):
                    h = H.setdefault(k, dict(fm=0.0, ft=0.0, fw=0.0, r=[], opp=[], hs=0.0, hn=0.0, last=dy, days=[], **{"as": 0.0, "an": 0.0}))
                    w = 0.5 ** ((dy - h["last"]) / 730)
                    for q in ("hs", "hn", "as", "an"):
                        h[q] *= w
                    z = 0.5 ** 0.5
                    h["fm"], h["ft"], h["fw"] = h["fm"] * z + s * rm[j], h["ft"] * z + rt[j], h["fw"] * z + 1
                    if not ne:
                        h["hs" if s == 1 else "as"] += s * rm[j]
                        h["hn" if s == 1 else "an"] += 1
                    h["r"], h["opp"], h["days"], h["last"] = (h["r"] + [(rm[j], s * won[j])])[-10:], (h["opp"] + [(se, o)])[-16:], (h["days"] + [dy])[-8:], dy
            pend, cur = [], day
        x, y = read((pool, a), day, sea), read((pool, b), day, sea)
        for n, u, v in zip(("fm", "ft", "sos", "split", "vol", "luck", "load"), x, y):
            X[n + "_h"][i], X[n + "_a"][i] = u, v
        e = edge.get(comp, (0.0, 0.0))
        X["edge"][i] = 0.0 if neu else e[0] / (e[1] + 50)
        if neu:
            X["split_h"][i] = X["split_a"][i] = 0.0
        pend.append(i)
    return pd.DataFrame(X, index=d.index)


def stage2(d, F, years, extra=None):
    """Ridge and tree of final.py for each year: out-of-time means of that year's NFL, FBS and FCS games."""
    from sklearn.ensemble import HistGradientBoostingRegressor
    from sklearn.linear_model import Ridge
    import final as FI
    yr = d.date.str[:4].astype(int).to_numpy()
    X, _ = E.design_lin(F, M.COMPS)
    XT = F[E.TREE].to_numpy(float)
    if extra is not None:
        A = extra.to_numpy(float)
        pro = (~d.comp.str.startswith("NCAA")).to_numpy(float)[:, None]
        X, XT = np.column_stack([X, A * pro, A * (1 - pro)]), np.column_stack([XT, A])
    start = np.array([E.TRAIN_FROM.get(p, 2012) for p in d.rpool])
    y = {"m": (d.hs - d.as_).to_numpy(float) - F.r_margin.to_numpy(), "t": (d.hs + d.as_).to_numpy(float) - F.r_total.to_numpy()}
    base = {"m": F.r_margin.to_numpy(), "t": F.r_total.to_numpy()}
    out = {k: np.full(len(d), np.nan) for k in "mt"}
    for year in years:
        jan = (pd.Timestamp(f"{year}-01-01") - M.EPOCH).days
        tr = (d.day.to_numpy() < jan) & (d.season.to_numpy() >= start)
        te = np.where((yr == year) & d.comp.isin(["NFL", "NCAA FBS", "NCAA FCS"]).to_numpy())[0]
        w = E.weights(d[tr], year, FI.HALF_LIFE)
        a, s = X[tr].mean(0), X[tr].std(0) + 1e-9
        for k in "mt":
            r = Ridge(alpha=3.0).fit((X[tr] - a) / s, y[k][tr], sample_weight=w)
            g = HistGradientBoostingRegressor(loss="squared_error", random_state=0, **FI.HGB).fit(XT[tr], y[k][tr], sample_weight=w)
            out[k][te] = base[k][te] + 0.5 * (r.predict((X[te] - a) / s) + g.predict(XT[te]))
        log("  fitted", year, int(tr.sum()), "games" + ("" if extra is None else " + " + ",".join(extra.columns[:2])))
    return out["m"], out["t"]


def walk():
    d, F = E.features(M.load(OLD + "/tables/games.csv"))
    B = pd.read_pickle(W.WORK + "/base.pkl")
    G = F.copy()
    G.loc[d.comp.eq("NFL"), "conf_game"] = 0.0                 # what the release sent for the NFL
    s, r0 = W.base_means(d, G), W.base_means(d, F)
    i = np.where(np.isfinite(r0[0]))[0]
    assert (d.source_ref.to_numpy()[i] == B.source_ref.to_numpy()).all()
    yrs = range(2016, 2027)
    r = stage2(d, F, yrs)
    gap = [np.nanmax(np.abs(r[k][i] - r0[k][i])) for k in (0, 1)]
    log("refit of every year against the committed fits, largest gap in points: margin %.2g, total %.2g over %d games" % (*gap, len(i)))
    out = pd.DataFrame(dict(source_ref=B.source_ref, S_m=s[0][i], S_t=s[1][i], R_m=r[0][i], R_t=r[1][i]))
    X = derived(d, F)
    X.assign(comp=d.comp).groupby("comp").mean().round(2).to_csv(W.WORK + "/derived_means.csv")
    X.to_parquet(W.WORK + "/derived.parquet")
    log("derived stats")
    for g, c in GROUPS.items():
        q = stage2(d, F, yrs, X[c])
        out[g + "_m"], out[g + "_t"] = q[0][i], q[1][i]
    out.to_parquet(W.WORK + "/retrain_means.parquet", index=False)


def score():
    B = pd.read_pickle(W.WORK + "/base.pkl")
    X = pd.read_parquet(W.WORK + "/retrain_means.parquet")
    per, rows, L = Z.period(B), [], {}
    judged = (B.year >= 2017).to_numpy()
    for info in "nf":
        am, at = (B[f"{info}_mu_m"] - B.mu_m).to_numpy(), (B[f"{info}_mu_t"] - B.mu_t).to_numpy()
        cm, ct = X.R_m.to_numpy() + am, X.R_t.to_numpy() + at
        for a in ("S", "R", "D1", "D2", "D3"):
            pm, pt = W.pmfs(B, X[a + "_m"].to_numpy() + am, X[a + "_t"].to_numpy() + at)
            p, km, kt = Z.at_lines(pm, pt, cm, ct)
            y = Z.outcomes(B, km, kt)
            L[info, a] = Z.ll(p, y)
        log("priced", info)
    comp = B.comp.to_numpy()

    def row(test, info, a, b, where, k, level=95.0, fam="ALL"):
        c = np.ones(11, bool) if fam == "ALL" else Z.FAM == fam
        e, lo, hi = Z.boot((L[info, a] - L[info, b])[np.ix_(k, c)], level=level)
        rows.append(dict(test=test, info=info, new=a, old=b, where=where, family=fam, games=int(k.sum()), old_loss=round(float(np.nanmean(L[info, b][np.ix_(k, c)])), 5), diff=round(e, 5), lo=round(lo, 5), hi=round(hi, 5), level=level))
        return e, lo, hi
    ok = []
    for info in "nf":
        for w in ("all games", "NFL", "NCAA FBS", "NCAA FCS"):
            k = judged & (np.ones(len(B), bool) if w == "all games" else comp == w)
            if info == "f" and w not in ("all games", "NFL"):
                continue
            e, lo, hi = row("R v S" + (" (decides)" if info == "n" else " (listed)"), info, "R", "S", w, k)
            if info == "n":
                ok.append(bool(lo <= 0 and e <= 0.0005))
            for f in ("HANDICAP", "TOTAL", "WINNER"):
                row("R v S", info, "R", "S", w, k, fam=f)
    print("PLAIN RETRAIN:", "serve" if all(ok) else "keep the served model", ok)
    take = []
    for g in GROUPS:
        for w in ("NFL", "NCAA FBS", "NCAA FCS"):
            a = row("derived v R, 2017-22 (decides)", "n", g, "R", w, (per == "2017-2022") & (comp == w), 99.4)
            b = row("derived v R, 2023-15 Dec 2026 (decides)", "n", g, "R", w, (per == "2023-15 Dec 2026") & (comp == w))
            if a[2] < 0 and b[0] <= 0:
                take.append((g, w))
    print("DERIVED GROUPS TAKEN:", take)
    T = pd.DataFrame(rows)
    T.to_csv(Z.RES + "/retrain.csv", index=False)
    print(T.to_string())


def _edge_functions():
    """`design` and `_ridge` of edge/edge.py, read from its source: importing the file would open price tables."""
    import ast
    src = open(W.SPORT + "/edge/edge.py", encoding="utf8").read()
    ns = {"np": np}
    for n in ast.parse(src).body:
        if isinstance(n, ast.FunctionDef) and n.name in ("design", "_ridge"):
            exec(compile(ast.Module([n], []), "edge.py", "exec"), ns)
    return ns["design"], ns["_ridge"]


def _spread_2027(d, mu_m, mu_t):
    """Stage 3 of final.py for the key 2027. Its random draws run on from year to year, so the earlier draws are repeated."""
    import final as FI
    yr, grp = d.date.str[:4].astype(int).to_numpy(), d.comp.map(E.SCALE_GROUP).to_numpy()
    m, t = (d.hs - d.as_).to_numpy(float), (d.hs + d.as_).to_numpy(float)
    have, rng, out = np.isfinite(mu_m) & np.isfinite(mu_t), np.random.default_rng(0), {}
    for year in range(2016, 2028):
        for g in ("NFL", "PRE", "NCAA", "CFL"):
            tr = np.where(have & (grp == g) & (yr < year) & (yr >= 2013))[0]
            if len(tr) > 20000:
                tr = np.sort(rng.choice(tr, 20000, replace=False))
            if year == 2027:
                (thm, wm), (tht, wt) = E.fit_dist(m[tr], mu_m[tr], "margin", FI.NU_M), E.fit_dist(t[tr], mu_t[tr], "total", FI.NU_T)
                out[g] = dict(thm=[float(x) for x in thm], wm=[round(float(x), 5) for x in wm], tht=[float(x) for x in tht], wt=[round(float(x), 5) for x in wt], nu_m=FI.NU_M, nu_t=FI.NU_T, n=int(len(tr)))
    return out


def _nfl_state(d, F, g, last_day):
    """Quarterback values and each side's recent starters, the recursion of edge.py run to the end of d."""
    pos = dict(zip(d.source_ref.astype(str), d.index))
    g = g[g.game_id.isin(pos)].sort_values(["gameday", "gametime", "game_id"])
    rm, rt, q, hist = F.r_margin.to_numpy(), F.r_total.to_numpy(), {}, {}
    for r in g.itertuples():
        i, dd = pos[r.game_id], pd.Timestamp(r.gameday).toordinal()
        for k, nm, t, e in ((r.home_qb_id, r.home_qb_name, r.h, r.home_score - (rt[i] + rm[i]) / 2), (r.away_qb_id, r.away_qb_name, r.a, r.away_score - (rt[i] - rm[i]) / 2)):
            hist.setdefault(t, []).append(k if isinstance(k, str) else None)
            if isinstance(k, str):
                x = q.setdefault(k, dict(s=0.0, n=0.0, starts=0, last=dd))
                f = 0.5 ** ((dd - x["last"]) / 730.0)
                x.update(s=x["s"] * f + float(e), n=x["n"] * f + 1.0, starts=x["starts"] + 1, last=dd, name=nm)
    qbs = {k: dict(name=x["name"], value=x["s"] / (x["n"] + 8.0), n=x["n"], starts=x["starts"], last=x["last"]) for k, x in q.items() if last_day - x["last"] < 4 * 365}
    return qbs, {t: dict(recent=h[-6:], last=h[-1]) for t, h in hist.items()}


def fit_all(d, F, R, X, s2, g, last_day, miss=None):
    """Everything the model fits for forecasts after d: ridge, trees, spreads, NFL weights, NFL starters, ratings. miss: rows of d without the release's NFL inputs (read from the blocks instead)."""
    import final as FI
    design, ridge = _edge_functions()
    keep = M.export_hgb                                         # split points at full precision: rounded to 9 decimals, one game of the new table fell on the wrong side of one
    M.export_hgb = lambda g, decimals: keep(g, 17)
    try:
        out = dict(stage2=FI.ridge_fit(d, F, 2027), hgb=FI.hgb_fit(d, F, 2027))
    finally:
        M.export_hgb = keep
    log("ridge and trees")
    n0 = len(s2)
    mu = {}
    XL, _ = E.design_lin(F, M.COMPS)
    for k, b in (("m", F.r_margin.to_numpy()), ("t", F.r_total.to_numpy())):          # out-of-time means: the walk-forward folds, then the fits of 1 January 2026
        c = V1._load()["stage2"]["2026"][k]
        j = np.arange(n0, len(d))
        a = b[j] + 0.5 * (((XL[j] - np.array(c["mean"])) / np.array(c["sd"])) @ np.array(c["coef"]) + c["intercept"] + W.hgb(V1._load()["hgb"]["2026"][k], F[E.TREE].to_numpy(float)[j]))
        mu[k] = np.concatenate([((s2[f"ridge_{k}"] + s2[f"hgb_{k}"]) / 2).to_numpy(float), a])
    out["stage3"] = _spread_2027(d, mu["m"], mu["t"])
    log("spreads")
    N, yr = d.comp.eq("NFL").to_numpy(), d.date.str[:4].astype(int).to_numpy()
    blocks = W.nfl_blocks(d, F, g).reindex(range(len(d)))
    dry = ~(g.set_index("game_id").wind.notna() & g.set_index("game_id").temp.notna())
    out["stage4"] = {}
    for kind, alpha in (("m", 3000.0), ("t", 100.0)):
        A, names = design(X, d.iloc[:n0], "NFL", kind, "close")
        B = np.column_stack([blocks[c if c in blocks else "f_" + c].to_numpy(float) for c in names])
        for c in ("wind", "cold"):
            if c in names:                                                               # the training rows hold 0 where no weather is on file, not the average
                B[d.source_ref.map(dry).fillna(True).to_numpy(bool), names.index(c)] = 0.0
        k26 = np.where(N[:n0] & (yr[:n0] == 2026))[0]
        print("  NFL inputs of the two readers, share equal in 2026:", {c: round(float(np.isclose(A[k26, i], B[k26, i], atol=1e-6).mean()), 3) for i, c in enumerate(names)})
        A = np.vstack([A, B[n0:]])
        if miss is not None:
            A[miss] = B[miss]
        r = ((d.hs - d.as_) if kind == "m" else (d.hs + d.as_)).to_numpy(float) - mu[kind]
        tr = np.where(N & (yr >= 2013) & np.isfinite(r))[0]
        out["stage4"][kind] = dict(zip(names, ridge(A[tr], r[tr], 0.5 ** ((2026 - yr[tr]) / 4.0), alpha).tolist()))
    out["nfl_qbs"], out["nfl_teams"] = _nfl_state(d, F, g, last_day)
    out["ratings"] = {p: {} for p in ("NFL", "NFLPRE", "NCAA", "CFL")}
    for (p, k), t in R.teams.items():
        out["ratings"][p][k] = {f: getattr(t, f) for f in ("O", "D", "P", "pO", "pD", "prevS", "n", "games", "season", "last")}
    out["pools"] = {p: dict(mu=float(v)) for p, v in R.mu.items()}
    return out


def gap(a, b):
    """Largest difference of two nested tables over the keys of b; inf when one is missing."""
    if isinstance(b, dict):
        return max((gap(a[k], v) if k in a else np.inf for k, v in b.items()), default=0.0)
    if isinstance(b, (list, tuple)):
        return np.inf if len(a) != len(b) else max((gap(x, y) for x, y in zip(a, b)), default=0.0)
    if isinstance(b, (int, float)) and isinstance(a, (int, float)):
        return abs(a - b)
    return 0.0 if a == b else np.inf


def _inputs():
    """Table of the cutoff, out-of-time means and NFL inputs of the release's walk-forward, NFL games without prices: from final_training if its copies are there."""
    t = lambda name, old: FT + "/" + name if os.path.exists(FT + "/" + name) else OLD + old  # noqa: E731
    g = pd.read_csv(FT + "/nfl_games.csv.gz", low_memory=False) if os.path.exists(FT + "/nfl_games.csv.gz") else W.nflverse()
    return pd.read_parquet(t("out_of_time_means.parquet", "/folds/stage2.parquet")), pd.read_parquet(t("nfl_inputs.parquet", "/edge/features_edge.parquet")), g[g.home_score.notna()].reset_index(drop=True)


def _fit(path, last, s2, X, g):
    d, F = E.features(M.load(path))
    assert d.date.max() <= last
    _, R = M.rate(d, E.stage1_params(), return_state=True)
    out = fit_all(d, F, R, X.reindex(range(len(s2))), s2, g[g.gameday <= last], pd.Timestamp(last).toordinal())
    log("fitted on", path, len(d), "games")
    return out


def _shipped(n, g):
    """The parameter file made from a fit: weights, spreads, and the ratings of every side that played after the release's state."""
    C, st = V1._load(), V2._load()["st"]
    teams = {p: {k: {f: (round(v, 6) if isinstance(v, float) else v) for f, v in t.items()} for k, t in x.items() if k in C["teams"].get(p, {}) and t["last"] != C["teams"][p][k]["last"]} for p, x in n["ratings"].items()}
    clim = {k: dict(v) for k, v in st["climate"].items()}
    new = g[(g.gameday > "2026-12-15") & (g.gameday <= LAST_DAY) & g.wind.notna() & g.temp.notna()]
    for r_ in new.itertuples():
        k = f"{r_.stadium_id}|{int(r_.gameday[5:7])}"
        c = clim.setdefault(k, dict(n=0, wind=0.0, cold=0.0, rain=0.0))
        for f, v in (("wind", min(max(r_.wind - 8.0, 0.0), 20.0)), ("cold", max(45.0 - r_.temp, 0.0) / 10.0)):
            c[f] = (c[f] * c["n"] + v) / (c["n"] + 1)
        c["n"] += 1
    t = pd.read_csv(FT + "/games.csv.gz", low_memory=False, usecols=["comp", "date"])
    after = t[t.date > "2026-12-15"]
    return dict(note="Full refit of 23 Dec 2026 on every game that had finished by the training cutoff. No price was read. Rebuilt by free/swarm_20261223/retrain.py final.",
                cutoff=dict(aedt="22 December 2026, 12:00 AM AEDT", utc="2026-12-21T13:00Z"), state_date=LAST_DAY, games=len(t), games_after_15_dec=after.comp.value_counts().to_dict(),
                stage2=n["stage2"], hgb=n["hgb"], stage3=n["stage3"], stage4=n["stage4"], teams=teams, pools=n["pools"], nfl=dict(qbs=n["nfl_qbs"], teams=n["nfl_teams"], climate={k: v for k, v in clim.items() if v != st["climate"].get(k)}))


SHIPPED = W.FREE + "/params/retrain_20261223.json"


def proof():
    """The same code on the release's own table must give the release's own files back."""
    s2, X, g = _inputs()
    r, C, st = _fit(OLD + "/tables/games.csv", "2026-12-15", s2, X, g), V1._load(), V2._load()["st"]
    old = {p: {k: {f: t[f] for f in ("O", "D", "P", "pO", "pD", "prevS", "n", "games")} for k, t in x.items()} for p, x in C["teams"].items()}
    x = dict(ridge=gap(r["stage2"], C["stage2"]["2027"]), trees=gap(r["hgb"], C["hgb"]["2027"]), spreads=gap(r["stage3"], C["stage3"]["2027"]), nfl_weights=gap(r["stage4"], V2._load()["s4"]["coefs"]["2027"]), ratings=gap(r["ratings"], old),
             levels=gap(r["pools"], C["pools"]), quarterbacks=gap(r["nfl_qbs"], st["qbs"]), starters=gap({t: v["recent"] for t, v in r["nfl_teams"].items()}, {t: v["recent"] for t, v in st["teams"].items() if t not in ("STL", "SD", "OAK")}))      # old codes of moved clubs, never read
    print("refit on the release's table against the release's files, largest difference:", {k: float(f"{v:.2g}") for k, v in x.items()})
    json.dump({k: float(v) for k, v in x.items()}, open(FT + "/proof_release_refit.json", "w"), indent=1)


def final():
    s2, X, g = _inputs()
    out = _shipped(_fit(FT + "/games.csv.gz", LAST_DAY, s2, X, g), g)
    with open(SHIPPED, "w", encoding="utf8", newline="\n") as h:
        json.dump(out, h, separators=(",", ":"))
    print(SHIPPED, os.path.getsize(SHIPPED), "bytes; sides with a new rating", {p: len(x) for p, x in out["teams"].items()}, "| weather averages updated", len(out["nfl"]["climate"]))


def handover():
    """Copies of the other inputs of the final fit, without prices, into final_training."""
    s2, X, g = _inputs()
    bad = [c for c in [*s2.columns, *X.columns, *g.columns] if any(w in c.lower() for w in ("price", "odds", "moneyline", "spread", "total_line", "over_", "under_", "close"))]
    assert not bad, bad
    s2.to_parquet(FT + "/out_of_time_means.parquet", index=False)
    X.to_parquet(FT + "/nfl_inputs.parquet", index=False)
    g[g.gameday <= LAST_DAY].to_csv(FT + "/nfl_games.csv.gz", index=False)
    json.dump(E.stage1_params(), open(FT + "/rating_settings.json", "w"), indent=1)


def verify():
    """Refit from final_training alone and compare with the shipped file."""
    s2, X, g = _inputs()
    a, b = json.loads(json.dumps(_shipped(_fit(FT + "/games.csv.gz", LAST_DAY, s2, X, g), g))), json.load(open(SHIPPED, encoding="utf8"))
    print("refit from final_training against the shipped file, largest difference:", {k: float(f"{gap(a[k], b[k]):.2g}") for k in b if k != "note"})


if __name__ == "__main__":
    for step in sys.argv[1:]:
        globals()[step]()
