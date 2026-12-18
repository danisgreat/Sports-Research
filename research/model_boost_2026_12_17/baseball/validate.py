"""Walk-forward validation: current approach (ridge replica) vs the new models, on the same held-out games.

python validate.py            -> results/*.csv, results/simulation.json (repository) + fold predictions (private)
Seasons 2011-2015 are validation (used to choose hyper-parameters in tune.py); 2016-2026 are the test years.
Every game is predicted with results known before its date (ratings update after each game day; distribution
parameters, the baseline ridge and the stage-2 model are refitted each 1 January on earlier seasons only).
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import data  # noqa: E402
import model  # noqa: E402

RES = HERE / "results"
WORK = data.PRIVATE / "work"
CHUNK = 4000
RNG = np.random.default_rng(20261217)


def load():
    d = pd.read_parquet(data.PRIVATE / "games.parquet")
    st = pd.read_parquet(data.PRIVATE / "starters.parquet")
    d = d.sort_values(["date", "comp", "gid"]).reset_index(drop=True)
    d["day"] = model.day_index(d.date)
    d["reg_ok"] = d.reg_h.notna() & d.reg_a.notna()
    d["yh"] = np.where(d.reg_ok, d.reg_h, d.hs)
    d["ya"] = np.where(d.reg_ok, d.reg_a, d.as_)
    sched = d.sched_inn.to_numpy(float)
    d["exp_h"] = np.where(d.h_bat.notna(), np.clip(d.h_bat / sched, 0.3, 1.0),
                          np.where(d.hs > d.as_, model.NO_LINE_HOME_WIN_EXPOSURE, 1.0))
    d["exp_a"] = np.where(d.a_bat.notna(), np.clip(d.a_bat / sched, 0.3, 1.0), 1.0)
    d["margin"] = d.hs - d.as_
    d["total"] = d.hs + d.as_
    return d, st


def params():
    p = WORK / "tune.json"
    return {**model.DEFAULT, **(json.loads(p.read_text())["params"] if p.exists() else {})}


# ------------------------------------------------------------------------------------- distribution parameters

def extras_table(sub):
    """Empirical pmf of (winner extra runs, loser extra runs) from regulation-tied games with line scores."""
    x = sub.loc[sub.reg_ok & sub.reg_h.eq(sub.reg_a) & sub.hs.ne(sub.as_)]
    if len(x) < 40:
        return None, len(x)
    w = (x[["hs", "as_"]].max(axis=1) - x.reg_h).clip(0, 9).astype(int)
    l = (x[["hs", "as_"]].min(axis=1) - x.reg_h).clip(0, 9).astype(int)
    E = np.zeros((10, 10))
    np.add.at(E, (w.to_numpy(), l.to_numpy()), 1.0)
    return E / E.sum(), len(x)


def dist_params(d, F, year, comps, calibrate=True):
    """Per competition: NB size and shared-gamma variance from the previous three seasons' honest predictions."""
    out = {}
    prior = d.season.between(year - 3, year - 1) & d.stage.eq("REG")
    prior &= ~(d.comp.eq("NPB") & d.season.isin([2020, 2021]))  # special no-extras / 10-inning rules
    pooled_E, _ = extras_table(d.loc[prior & d.comp.eq("MLB")] if year >= 2009 else d.loc[prior])
    for c in comps:
        sub = d.loc[prior & d.comp.eq(c)]
        if len(sub) < 300:  # small or new competitions borrow a pooled fit
            sub = d.loc[prior & ~d.comp.isin(["MLB"])]
        ix = sub.index.to_numpy()
        lh, la = np.exp(F.eta_h.to_numpy()[ix]), np.exp(F.eta_a.to_numpy()[ix])
        size, s2 = model.fit_dist(lh * sub.exp_h.to_numpy(), la * sub.exp_a.to_numpy(), sub.yh.to_numpy(), sub.ya.to_numpy())
        E, n_e = extras_table(d.loc[prior & d.comp.eq(c)])
        dp = model.DistParams(size=size, s2=s2, extras=E if E is not None else pooled_E)
        xs = sub.loc[sub.reg_ok & sub.reg_h.eq(sub.reg_a) & sub.hs.ne(sub.as_)]
        if len(xs) >= 100:
            dp.x_home = float(np.clip((xs.hs > xs.as_).mean(), 0.45, 0.6))
        if c in model.TIE_LEAGUES:
            Jr = np.zeros(len(lh))
            nodes = model.gamma_nodes(s2)
            for g in nodes:
                Jr += (model.nb_pmf(lh * g, size) * model.nb_pmf(la * g, size)).sum(axis=1)
            Jr /= len(nodes)
            dp.tie_keep = float(np.clip(sub.hs.eq(sub.as_).sum() / max(Jr.sum(), 1e-9), 0.0, 1.0))
        if calibrate:
            cs_ = d.loc[prior & d.comp.eq(c)]
            if len(cs_) < 600:
                cs_ = d.loc[prior & d.comp.eq("MLB")] if c not in model.TIE_LEAGUES else cs_
            if len(cs_) >= 300:
                cs_ = cs_.sample(min(len(cs_), 4000), random_state=year)
                cix = cs_.index.to_numpy()
                Jc = model.joint_final(np.exp(F.eta_h.to_numpy()[cix]), np.exp(F.eta_a.to_numpy()[cix]), dp,
                                       cs_.sched_inn.to_numpy())
                dp.w_margin, dp.w_total = model.fit_calibration(Jc, cs_.margin.to_numpy(), cs_.total.to_numpy())
        out[c] = dp
    return out


def total_lines(d, year):
    prior = d.loc[d.season.between(year - 3, year - 1)]
    med = prior.groupby("comp").total.median()
    return {c: [np.floor(m) - 0.5, np.floor(m) + 0.5, np.floor(m) + 1.5] for c, m in med.items()}


# ------------------------------------------------------------------------------------- metrics helpers

def ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def events_for(J, d_sub, lines):
    """Binary events (name, p, y, mask) for a chunk; tie games excluded from the winner event."""
    s = model.summarize(J, margins=(-1.5, 1.5), totals=sorted({t for c in d_sub.comp.unique() for t in lines.get(c, [7.5, 8.5, 9.5])}))
    m = d_sub.margin.to_numpy()
    tot = d_sub.total.to_numpy()
    ev = []
    dec = m != 0
    ev.append(("home_win", s["p_home"] / np.maximum(1 - s["p_tie"], 1e-9), (m > 0).astype(float), dec))
    ev.append(("home_-1.5", s["m>1.5"], (m > 1.5).astype(float), np.ones(len(m), bool)))
    ev.append(("home_+1.5", s["m>-1.5"], (m > -1.5).astype(float), np.ones(len(m), bool)))
    comp = d_sub.comp.to_numpy()
    for j, name in enumerate(("total_lo", "total_mid", "total_hi")):
        line = np.array([lines.get(c, [7.5, 8.5, 9.5])[j] for c in comp])
        p = np.zeros(len(m))
        for t in np.unique(line):
            sel = line == t
            p[sel] = s[f"t>{t}"][sel]
        ev.append((name, p, (tot > line).astype(float), np.ones(len(m), bool)))
    return s, ev


def base_events(w, arch_m, arch_t, d_sub, lines):
    m = d_sub.margin.to_numpy()
    tot = d_sub.total.to_numpy()
    comp = d_sub.comp.to_numpy()
    win = (w * (arch_m > 0)).sum(1) / np.maximum((w * (arch_m != 0)).sum(1), 1e-9)
    ev = [("home_win", win, (m > 0).astype(float), m != 0),
          ("home_-1.5", (w * (arch_m > 1.5)).sum(1), (m > 1.5).astype(float), np.ones(len(m), bool)),
          ("home_+1.5", (w * (arch_m > -1.5)).sum(1), (m > -1.5).astype(float), np.ones(len(m), bool))]
    for j, name in enumerate(("total_lo", "total_mid", "total_hi")):
        line = np.array([lines.get(c, [7.5, 8.5, 9.5])[j] for c in comp])
        ev.append((name, (w * (arch_t[None, :] > line[:, None])).sum(1), (tot > line).astype(float),
                   np.ones(len(m), bool)))
    return (w * arch_m).sum(1), (w * arch_t).sum(1), ev


# ------------------------------------------------------------------------------------- main walk-forward

def baseline_walk(d, X, valid, years):
    """Ridge replica refitted each 1 January (2-year half-life weights as in refresh/fit.py)."""
    pred = np.full((len(d), 2), np.nan)
    y = d[["margin", "total"]].to_numpy(float)
    known = d.day.to_numpy() + 1
    for Y in years:
        cut = pd.Timestamp(f"{Y}-01-01").toordinal()
        tr = valid & (known <= cut)
        te = valid & d.season.eq(Y).to_numpy() & (d.day.to_numpy() >= cut)
        if tr.sum() < 500 or not te.any():
            continue
        w = np.exp2((known[tr] - cut) / (2 * 365.25))
        m = model.ridge_fit(X[tr], y[tr], w / w.mean())
        pred[te] = model.ridge_predict(m, X[te])
    return pred


MC = {"draws": 0, "max_abs_diff_home_win": 0.0, "max_abs_diff_total_mid": 0.0}


def mc_check(J, s, lines_mid, n_mc):
    """Monte Carlo draws from each game's joint final-score pmf; compares MC and exact event probabilities."""
    n = J.shape[0]
    flat = J.reshape(n, -1)
    flat = flat / flat.sum(axis=1, keepdims=True)
    counts = RNG.multinomial(n_mc, flat)
    k = np.arange(model.GRID)
    marg = (k[:, None] - k[None, :]).ravel()
    tot = (k[:, None] + k[None, :]).ravel()
    p_home = (counts * (marg > 0)).sum(1) / n_mc
    p_tot = (counts * (tot[None, :] > lines_mid[:, None])).sum(1) / n_mc
    exact_tot = (flat * (tot[None, :] > lines_mid[:, None])).sum(1)
    MC["draws"] += int(n * n_mc)
    MC["max_abs_diff_home_win"] = max(MC["max_abs_diff_home_win"], float(np.abs(p_home - s["p_home"]).max()))
    MC["max_abs_diff_total_mid"] = max(MC["max_abs_diff_total_mid"], float(np.abs(p_tot - exact_tot).max()))
    return p_home, p_tot


def run(years=range(2011, 2027), tag="main", prm=None, extra_lam=None, n_mc=0):
    d, st = load()
    prm = prm or params()
    t0 = time.time()
    F, _ = model.run_ratings(d, st, prm)
    print("ratings", round(time.time() - t0, 1), flush=True)
    if extra_lam is not None:  # stage-2 or ensemble means replace the rating means
        F = F.copy()
        F["eta_h"], F["eta_a"] = np.log(extra_lam[:, 0]), np.log(extra_lam[:, 1])
    X, valid = model.baseline_features(d)
    bpred = baseline_walk(d, X, valid, range(2009, 2027))
    print("baseline", round(time.time() - t0, 1), flush=True)
    rows, evrows, games = [], [], []
    for Y in years:
        te_mask = d.season.eq(Y) & valid & np.isfinite(bpred[:, 0])
        if not te_mask.any():
            continue
        comps = sorted(d.loc[te_mask, "comp"].unique())
        print("year", Y, round(time.time() - t0, 1), flush=True)
        dps = dist_params(d, F, Y, comps)
        lines = total_lines(d, Y)
        for c in comps:
            ix = d.index[te_mask & d.comp.eq(c)].to_numpy()
            arch_ix = d.index[d.comp.eq(c) & d.season.lt(Y) & np.isfinite(bpred[:, 0])].to_numpy()[-5000:]
            if len(arch_ix) < 80 or len(ix) < 20:
                continue
            for k0 in range(0, len(ix), CHUNK):
                sl = ix[k0:k0 + CHUNK]
                sub = d.loc[sl]
                lh = np.exp(F.eta_h.to_numpy()[sl])
                la = np.exp(F.eta_a.to_numpy()[sl])
                J = model.joint_final(lh, la, dps[c], sub.sched_inn.to_numpy())
                s, ev = events_for(J, sub, lines)
                if n_mc:
                    mid = np.array([lines.get(c, [7.5, 8.5, 9.5])[1]] * len(sl))
                    mc_home, mc_tot = mc_check(J, s, mid, n_mc)
                w = model.archive_weights(bpred[arch_ix], bpred[sl], d.loc[arch_ix, ["margin", "total"]].to_numpy(float))
                bm, bt, bev = base_events(w, d.margin.to_numpy()[arch_ix], d.total.to_numpy()[arch_ix], sub, lines)
                g = pd.DataFrame({"gid": sub.gid.to_numpy(), "comp": c, "season": Y, "date": sub.date.to_numpy(),
                                  "lam_h": lh, "lam_a": la, "mean_margin": s["mean_margin"], "mean_total": s["mean_total"],
                                  "p_home": s["p_home"], "p_tie": s["p_tie"], "b_margin": bm, "b_total": bt,
                                  "margin": sub.margin.to_numpy(), "total": sub.total.to_numpy()})
                if n_mc:
                    g["mc_p_home"], g["mc_p_total_mid"] = mc_home, mc_tot
                for (name, p, yv, mk), (_, bp, _, _) in zip(ev, bev):
                    g["p_" + name], g["bp_" + name], g["y_" + name], g["m_" + name] = p, bp, yv, mk
                games.append(g)
    G = pd.concat(games, ignore_index=True)
    G.to_parquet(WORK / f"folds_{tag}.parquet", index=False)
    return G


def summarize_folds(G, tag="main"):
    ev_names = [c[2:] for c in G.columns if c.startswith("p_") and c not in ("p_home", "p_tie")]
    out = []
    for (c, Y), g in list(G.groupby(["comp", "season"])) + [(("ALL", Y), g) for Y, g in G.groupby("season")]:
        r = {"comp": c, "season": Y, "games": len(g),
             "mae_margin": np.abs(g.mean_margin - g.margin).mean(), "base_mae_margin": np.abs(g.b_margin - g.margin).mean(),
             "mae_total": np.abs(g.mean_total - g.total).mean(), "base_mae_total": np.abs(g.b_total - g.total).mean(),
             "rmse_margin": np.sqrt(((g.mean_margin - g.margin) ** 2).mean()),
             "base_rmse_margin": np.sqrt(((g.b_margin - g.margin) ** 2).mean()),
             "rmse_total": np.sqrt(((g.mean_total - g.total) ** 2).mean()),
             "base_rmse_total": np.sqrt(((g.b_total - g.total) ** 2).mean())}
        for e in ev_names:
            mk = g["m_" + e].astype(bool)
            p, bp, y = g.loc[mk, "p_" + e], g.loc[mk, "bp_" + e], g.loc[mk, "y_" + e]
            r[f"ll_{e}"], r[f"base_ll_{e}"] = ll(p, y).mean(), ll(bp, y).mean()
            r[f"brier_{e}"], r[f"base_brier_{e}"] = ((p - y) ** 2).mean(), ((bp - y) ** 2).mean()
        out.append(r)
    return pd.DataFrame(out)


def stage2_lam(d, F, years, window=6):
    """Stage-2 GBM means, refitted each 1 January on the previous `window` seasons (regulation runs target)."""
    codes = {c: i for i, c in enumerate(sorted(d.comp.unique()))}
    X = model.side_rows(d, F, codes)
    n = len(d)
    y = np.concatenate([d.yh.to_numpy(float), d.ya.to_numpy(float)])
    season = np.concatenate([d.season.to_numpy()] * 2)
    lam = np.full((n, 2), np.nan)
    for Y in years:
        tr = (season >= Y - window) & (season <= Y - 1)
        te = d.season.eq(Y).to_numpy()
        if tr.sum() < 5000 or not te.any():
            continue
        m = model.gbm_fit(X[tr], y[tr], seed=Y)
        te2 = np.concatenate([te, te])
        p = m.predict(X[te2])
        k = te.sum()
        lam[te, 0], lam[te, 1] = p[:k], p[k:]
        print("stage2", Y, int(tr.sum()), flush=True)
    return lam, codes


def poisson_dev(lam, y):
    return np.where(y > 0, y * np.log(np.maximum(y, 1e-9) / lam), 0) - (y - lam)


def experiments():
    d, st = load()
    prm = params()
    F, _ = model.run_ratings(d, st, prm)
    lam2, _ = stage2_lam(d, F, range(2011, 2027))
    np.save(WORK / "lam_stage2.npy", lam2)
    eta = np.column_stack([F.eta_h, F.eta_a])
    y = d[["yh", "ya"]].to_numpy(float)
    val = d.season.between(2011, 2015).to_numpy() & np.isfinite(lam2[:, 0])
    best = None
    for a in np.linspace(0, 1, 11):
        le = a * eta + (1 - a) * np.log(np.where(np.isfinite(lam2), lam2, np.exp(eta)))
        dev = poisson_dev(np.exp(le[val]), y[val]).mean()
        print("blend", round(a, 1), round(dev, 5), flush=True)
        if best is None or dev < best[1]:
            best = (a, dev)
    a = best[0]
    ens = np.exp(a * eta + (1 - a) * np.log(np.where(np.isfinite(lam2), lam2, np.exp(eta))))
    (WORK / "blend.json").write_text(json.dumps({"a_rating": a, "val_dev": best[1]}))
    out = {}
    for tag, lam in (("prs", None), ("ens", ens)):
        G = run(tag=tag, extra_lam=lam)
        S = summarize_folds(G, tag)
        S.to_csv(WORK / f"summary_{tag}.csv", index=False)
        out[tag] = S
        print(tag, S.loc[S.comp.eq("ALL")].drop(columns=["comp"]).mean().round(4).to_dict(), flush=True)
    return out




def calibration(G, prefix="p_"):
    rows = []
    names = [c[2:] for c in G.columns if c.startswith("p_") and c not in ("p_home", "p_tie")]
    P, Y = [], []
    for e in names:
        mk = G["m_" + e].astype(bool)
        P.append(G.loc[mk, prefix + e].to_numpy())
        Y.append(G.loc[mk, "y_" + e].to_numpy())
    P, Y = np.concatenate(P), np.concatenate(Y)
    q = np.minimum((P * 10).astype(int), 9)
    for b in range(10):
        m = q == b
        if m.any():
            rows.append({"bin": f"{b / 10:.1f}-{(b + 1) / 10:.1f}", "n": int(m.sum()), "mean_p": P[m].mean(), "observed": Y[m].mean()})
    return pd.DataFrame(rows)


def final():
    RES.mkdir(exist_ok=True)
    d, st = load()
    prm = params()
    G = run(tag="final", n_mc=1100)
    S = summarize_folds(G, "final")
    S.to_csv(RES / "metrics_by_comp_season.csv", index=False, float_format="%.5f")
    T = G.loc[G.season.between(2016, 2026)]
    agg = summarize_folds(T.assign(season=0), "test")
    agg = agg.drop(columns=["season"]).rename(columns={"games": "test_games_2016_2026"})
    agg.to_csv(RES / "metrics_test_2016_2026.csv", index=False, float_format="%.5f")
    cal = calibration(T).merge(calibration(T, "bp_"), on="bin", suffixes=("", "_baseline"))
    cal.to_csv(RES / "calibration.csv", index=False, float_format="%.5f")
    F, _ = model.run_ratings(d, st, prm)

    def no_starter(dd, FF):
        w = prm["w_sp"]
        eh = FF.eta_h - w * (FF.sp_a - FF.esp_a)
        ea = FF.eta_a - w * (FF.sp_h - FF.esp_h)
        return np.exp(np.column_stack([eh, ea]))

    out = {}
    nb = 0
    for tag, fn in (("with_starters", None), ("rotation_average", no_starter)):
        R = book_test(d, st, F, prm, mean_fn=fn, tag=tag)
        o, by, n = book_summary(R)
        nb += n
        out[tag] = o
        by.to_csv(RES / f"book_lines_by_group_{tag}.csv", index=False, float_format="%.5f")
        R[["card_id", "date", "comp", "home", "away", "family", "side", "line", "result", "p", "p_push", "p_dec",
           "synthetic_side", "basis"]].to_csv(RES / f"book_lines_rows_{tag}.csv", index=False, float_format="%.5f")
    (RES / "book_lines_summary.json").write_text(json.dumps(out, indent=1, default=float))
    sim = {"draws": int(MC["draws"] + nb), "score_draws": MC["draws"], "bootstrap_permutation_draws": int(nb),
           "max_abs_diff_mc_vs_exact_home_win": MC["max_abs_diff_home_win"],
           "max_abs_diff_mc_vs_exact_total_mid": MC["max_abs_diff_total_mid"]}
    (RES / "simulation.json").write_text(json.dumps(sim, indent=1))
    src = pd.read_csv(data.PRIVATE / "sources.csv")
    src.to_csv(RES / "data_rows_by_comp_season.csv", index=False)
    export_all()
    print(json.dumps(sim), flush=True)


# ------------------------------------------------------------------------------------- committed state export

EXTRA_ALIASES = {
    "Athletics": ["Oakland Athletics", "A's", "Oakland", "Sacramento Athletics"],
    "Cleveland Guardians": ["Cleveland Indians"], "SSG Landers": ["SK Wyverns"], "Kiwoom Heroes": ["Nexen Heroes"],
    "Rakuten Monkeys": ["Lamigo Monkeys"], "Uni-President Lions": ["Uni Lions", "7-Eleven Lions", "Uni-Lions"],
    "Wei Chuan Dragons": ["Weichuan Dragons"], "Fubon Guardians": ["EDA Rhinos"],
    "Yokohama DeNA BayStars": ["DeNA BayStars", "BayStars"], "Hokkaido Nippon-Ham Fighters": ["Nippon Ham Fighters"],
}


def aliases_for(teams):
    from collections import Counter
    words = Counter()
    for t in teams:
        for w in set(t.replace("-", " ").split()):
            words[w.lower()] += 1
    out = {}
    for t in teams:
        parts = t.replace("-", " ").split()
        al = {t, " ".join(parts[-2:])} if len(parts) >= 2 else {t}
        al |= {w for w in parts if (len(w) >= 3 or w.isupper()) and words[w.lower()] == 1}
        al |= set(EXTRA_ALIASES.get(t, []))
        out[t] = sorted(al)
    return out


def export_state(cutoff: str, d=None, st=None, prm=None, names=None):
    d, st = (d, st) if d is not None else load()
    prm = prm or params()
    pre = d.loc[d.date < cutoff].reset_index(drop=True)
    F, states = model.run_ratings(pre, st, prm)
    names = names if names is not None else pd.read_parquet(data.PRIVATE / "pitcher_names.parquet").set_index("sp").name
    year = int(cutoff[:4]) + (1 if cutoff[5:] >= "11-01" else 0)
    cut_day = pd.Timestamp(cutoff).toordinal()
    comps = {}
    dps = dist_params(pre, F, year, sorted(pre.comp.unique()))
    for c, cs in states.items():
        recent = pre.loc[pre.comp.eq(c) & (pre.day >= cut_day - 730)]
        if recent.empty:
            continue
        teams = sorted(set(recent.home) | set(recent.away))
        park_of = recent.loc[~recent.neutral].groupby("home").park.agg(lambda s: s.value_counts().index[0])
        T = {}
        for t in teams:
            T[t] = {"off": round(cs.off.get(t, 0.0), 5), "def": round(cs.dfn.get(t, 0.0), 5),
                    "park": round(cs.park.get(park_of.get(t, ""), 0.0), 5), "esp": round(model.expected_sp(cs, t), 5),
                    "last_day": int(cs.last_day.get(t, 0)), "rotation": list(cs.rotation.get(t, []))}
        sps = set(recent.home_sp) | set(recent.away_sp)
        sps.discard("")
        SP = {p: round(cs.sp.get(p, 0.0), 5) for p in sorted(sps)}
        dp = dps[c]
        comps[c] = {
            "mu": round(cs.mu, 5), "hfa": round(cs.hfa, 5), "teams": T, "sp": SP,
            "sp_names": {p: str(names.get(p, "")) for p in SP if p in names.index},
            "aliases": aliases_for(teams),
            "dist": {"size": None if not np.isfinite(dp.size) else dp.size, "s2": dp.s2, "tie_keep": dp.tie_keep,
                     "x_home": dp.x_home, "x_beta": dp.x_beta,
                     "extras": np.round(dp.extras if dp.extras is not None else model.default_extras(), 5).tolist(),
                     "w_margin": None if dp.w_margin is None else np.round(dp.w_margin, 4).tolist(),
                     "w_total": None if dp.w_total is None else np.round(dp.w_total, 4).tolist()},
            "games_last_2y": int(len(recent)),
        }
    big = [c for c in comps if comps[c]["games_last_2y"] > 500]
    pooled = {"mu": float(np.mean([comps[c]["mu"] for c in big])), "hfa": float(np.mean([comps[c]["hfa"] for c in big])),
              "teams": {}, "sp": {}, "sp_names": {}, "aliases": {}, "dist": comps["MLB"]["dist"]}
    return {"through": cutoff, "rule": "games dated before 'through' only", "comps": comps, "pooled": pooled,
            "params": prm}


def export_all(tags=("2023-12-31", "2024-12-31", "2025-12-31", "2026-12-15")):
    import gzip
    d, st = load()
    prm = params()
    names = pd.read_parquet(data.PRIVATE / "pitcher_names.parquet").set_index("sp").name
    (HERE / "state").mkdir(exist_ok=True)
    for tag in tags:
        S = export_state(tag, d, st, prm, names)
        with gzip.open(HERE / f"state/state_{tag}.json.gz", "wt", encoding="utf8", compresslevel=9) as fp:
            json.dump(S, fp, ensure_ascii=False, separators=(",", ":"))
        print("state", tag, flush=True)
    (HERE / "params").mkdir(exist_ok=True)
    (HERE / "params/params.json").write_text(json.dumps({"rating": prm, "model": "PRS online ratings + NB/gamma",
                                                         "states": list(tags)}, indent=1), encoding="utf8")


# ------------------------------------------------------------------------------------- book-line test (final exam)

BOOK = Path("/tmp/claude-0/s/040641852826/scratchpad/book_lines/BOOK_LINES.csv")


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)


def contract_p(J, fam, side, line, subject_is_home=None):
    k = np.arange(model.GRID)
    marg = k[:, None] - k[None, :]
    tot = k[:, None] + k[None, :]
    if fam == "WINNER":
        s = marg if side == "HOME" else -marg
    elif fam == "HANDICAP":
        s = (marg if side == "HOME" else -marg) + line
    elif fam == "TOTAL":
        s = (tot - line) if side == "OVER" else (line - tot)
    elif fam == "TEAM_TOTAL":
        runs = np.broadcast_to(k[:, None] if subject_is_home else k[None, :], J.shape)
        s = (runs - line) if side == "OVER" else (line - runs)
    else:
        return np.nan, np.nan
    return float((J * (s > 0)).sum()), float((J * (s == 0)).sum())


def book_test(d=None, st=None, F=None, prm=None, mean_fn=None, tag="prs"):
    """For each baseball row: p(side wins | decided) from data strictly before the game date."""
    import predict as P
    b = pd.read_csv(BOOK, low_memory=False)
    b = b.loc[b.sport.eq("Baseball")].copy()
    d, st = (d, st) if d is not None else load()
    prm = prm or params()
    if F is None:
        F, _ = model.run_ratings(d, st, prm)
    lam = mean_fn(d, F) if mean_fn is not None else np.exp(np.column_stack([F.eta_h, F.eta_a]))
    rows = []
    dps_cache, comp_cache = {}, {}
    for r in b.itertuples(index=False):
        comp = P.resolve_comp(str(r.competition)) or str(r.competition)
        if comp not in comp_cache:
            cand = d.loc[d.comp.eq(comp)]
            recent = cand.loc[cand.season >= 2024]
            comp_cache[comp] = (cand, {"aliases": aliases_for(sorted(set(recent.home) | set(recent.away)))})
        cand, cs = comp_cache[comp]
        h, a = P.resolve_team(cs, str(r.home)), P.resolve_team(cs, str(r.away))
        day = pd.Timestamp(r.date).toordinal()
        m = cand.loc[cand.day.between(day - 1, day + 1)]
        hit = m.loc[(m.home.eq(h) & m.away.eq(a)) | (m.home.eq(a) & m.away.eq(h))] if h and a else m.iloc[:0]
        if len(hit) > 1:  # doubleheader or adjacent days: closest date, first game
            hit = hit.iloc[np.argsort(np.abs(hit.day.to_numpy() - day), kind="stable")[:1]]
        line = float(r.line) if pd.notna(r.line) and str(r.line) != "" else 0.0
        fam, side = r.family, r.side
        out = {"card_id": r.card_id, "date": r.date, "comp": comp, "home": r.home, "away": r.away, "family": fam,
               "side": side, "line": line, "result": r.result, "synthetic_side": r.synthetic_side,
               "standard": r.standard, "game_key": r.game_key}
        if len(hit) == 1:
            gi = hit.index[0]
            flip = d.at[gi, "home"] != h  # book home/away order differs from the record
            Y = int(d.at[gi, "season"])
            key = (comp, Y)
            if key not in dps_cache:
                dps_cache[key] = dist_params(d, F, Y, [comp])[comp]
            J = model.joint_final(lam[gi:gi + 1, 0], lam[gi:gi + 1, 1], dps_cache[key], d.sched_inn.to_numpy()[gi:gi + 1])[0]
            if flip:
                J = J.T
            subj_home = None
            if fam == "TEAM_TOTAL":
                subj = P.resolve_team(cs, str(r.subject))
                subj_home = subj == h
            p, push = contract_p(J, fam, side, line, subj_home)
            out.update(p=p, p_push=push, matched=d.at[gi, "gid"], basis="walk-forward game state")
        else:
            out.update(p=np.nan, p_push=np.nan, matched="", basis="no matching game in the training table")
        rows.append(out)
    R = pd.DataFrame(rows)
    R["p_dec"] = R.p / (1 - R.p_push).clip(lower=1e-9)
    R.to_csv(WORK / f"book_rows_{tag}.csv", index=False)
    return R


def book_summary(R, n_boot=20000, seed=1):
    rng = np.random.default_rng(seed)
    cov = R.loc[R.p.notna() & R.result.isin(["WIN", "LOSS"])].copy()
    cov["y"] = cov.result.eq("WIN").astype(float)
    out = {"rows_total": int(len(R)), "rows_covered": int(len(cov)),
           "brier_model": float(((cov.p_dec - cov.y) ** 2).mean()), "brier_half": 0.25}
    pick = cov.loc[cov.p_dec > 0.5]
    for thr in (0.0, 0.03, 0.05, 0.08):
        s = pick.loc[(pick.p_dec - 0.5) >= thr]
        k, n = int(s.y.sum()), int(len(s))
        lo, hi = wilson(k, n)
        boot = []
        if n:
            g = s.game_key.astype(str).to_numpy()
            ug = np.unique(g)
            idx = {u: np.flatnonzero(g == u) for u in ug}
            y = s.y.to_numpy()
            for _ in range(2000 if n_boot else 0):
                sel = np.concatenate([idx[u] for u in rng.choice(ug, len(ug))])
                boot.append(y[sel].mean())
        out[f"edge>={thr}"] = {"n": n, "wins": k, "hit": k / n if n else None, "wilson95": [lo, hi],
                               "boot95_by_game": [float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))] if boot else None,
                               "beats_52.38_with_interval": bool(n and lo > 0.5238)}
    # permutation: random side choice per contract pair gives the null distribution of the hit rate
    yv = pick.y.to_numpy()
    if len(yv):
        null = rng.binomial(len(yv), 0.5, size=n_boot) / len(yv)
        out["perm_p_value_vs_coin"] = float((null >= yv.mean()).mean())
    by = []
    for (fam,), g in cov.groupby(["family"]):
        pk = g.loc[g.p_dec > 0.5]
        by.append({"family": fam, "rows": len(g), "picks": len(pk), "hit": pk.y.mean() if len(pk) else np.nan,
                   "brier": ((g.p_dec - g.y) ** 2).mean()})
    for (c,), g in cov.groupby(["comp"]):
        pk = g.loc[g.p_dec > 0.5]
        by.append({"comp": c, "rows": len(g), "picks": len(pk), "hit": pk.y.mean() if len(pk) else np.nan,
                   "brier": ((g.p_dec - g.y) ** 2).mean()})
    naive = {}
    hc = cov.loc[cov.family.eq("HANDICAP")]
    naive["handicap_always_plus_side"] = float(hc.loc[hc.line > 0, "y"].mean()) if len(hc) else None
    wn = cov.loc[cov.family.eq("WINNER")]
    naive["winner_always_home"] = float(wn.loc[wn.side.eq("HOME"), "y"].mean()) if len(wn) else None
    tt = cov.loc[cov.family.eq("TOTAL")]
    naive["total_always_under"] = float(tt.loc[tt.side.eq("UNDER"), "y"].mean()) if len(tt) else None
    tp = tt.loc[tt.p_dec > 0.5]
    lo, hi = wilson(int(tp.y.sum()), len(tp))
    naive["total_model_picks"] = {"n": int(len(tp)), "hit": float(tp.y.mean()) if len(tp) else None, "wilson95": [lo, hi]}
    out["naive_and_even_money"] = naive
    return out, pd.DataFrame(by), 2000 * len(pick) + n_boot * max(len(yv), 1)


if __name__ == "__main__":
    {"experiments": experiments, "final": final}[sys.argv[1] if len(sys.argv) > 1 else "final"]()
