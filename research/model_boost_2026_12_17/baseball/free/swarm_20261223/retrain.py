"""Full retrain of the no-odds baseball model, 23 Dec 2026 ("Round two" of plan_20261223.md). Table from build_table.py; no price is read.
    python retrain.py tune      # the 12 rating settings, seasons 2011-15            (about 5 minutes)
    python retrain.py walk      # ratings, MLB factor, winter ridge, derived stats   (about 3 minutes)
    python retrain.py price     # score tables of both arms, 4 processes             (about 15 minutes)
    python retrain.py score     # results/retrain.csv
    python retrain.py proof     # the same export code on the release's table: must give the release's files back
    python retrain.py final     # free/state and free/params of the retrained model      (about 10 minutes)
    python retrain.py verify    # refits from the folder in BB_TABLE and prints the largest difference from the shipped files
    python retrain.py check     # the shipped files against the walk-forward: results/retrain_check.csv
    python retrain.py handover  # data/baseball/final_training_before_gap_fill: the table, starters, names and settings, and a check that they give the training table back
Several steps can follow each other in one call.
Work files: data/baseball/retrain. Set BB_TABLE to use another folder: one with games.parquet, starters.parquet and tune.json, or final_training. SPORTS_WORK is the folder with data/
and training/ (default: sports_swarm_20261223 in the home folder), SPORTS_PRIVATE the one with the private tables (default: its training/)."""
import gzip
import importlib.util as iu
import json
import os
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor

for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(k, "1")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import winter as W  # noqa: E402

R, V, model, FD = W.R, W.R.V, W.R.model, W.R.FD
T = W.data.PRIVATE
OUT = W.Path(os.environ.get("BB_TABLE", W.SW / "data/baseball/retrain"))
T0, LAST, CUT = time.time(), "2026-12-15", "2026-12-21"     # last day of the comparison; games dated before CUT were over by the owner's cutoff, 2026-12-21T13:00Z
TAGS = ("2023-12-31", "2024-12-31", "2025-12-31", LAST)
NEWEST = "2026-12-20"                                       # last day on file since the gap fill (winter leagues)
GR = ("MLB", "summer", "winter")


def log(*a):
    print(round(time.time() - T0), *a, flush=True)


def derive(d):
    """The derived columns of validate.load."""
    d = d.sort_values(["date", "comp", "gid"]).reset_index(drop=True)
    d["day"] = model.day_index(d.date)
    d["reg_ok"] = d.reg_h.notna() & d.reg_a.notna()
    d["yh"], d["ya"] = np.where(d.reg_ok, d.reg_h, d.hs), np.where(d.reg_ok, d.reg_a, d.as_)
    s = d.sched_inn.to_numpy(float)
    d["exp_h"] = np.where(d.h_bat.notna(), np.clip(d.h_bat / s, 0.3, 1.0), np.where(d.hs > d.as_, model.NO_LINE_HOME_WIN_EXPOSURE, 1.0))
    d["exp_a"] = np.where(d.a_bat.notna(), np.clip(d.a_bat / s, 0.3, 1.0), 1.0)
    d["margin"], d["total"] = d.hs - d.as_, d.hs + d.as_
    return d


WITHHELD = ("npb_official", "flashscore")                    # older rows of the private table that were used, but whose sources forbid passing them on


def table(folder=OUT):
    """(games, starters). From final_training, the rows left out there are read from the private table by their ids and counted."""
    if (folder / "games.parquet").exists():
        return derive(pd.read_parquet(folder / "games.parquet")), pd.read_parquet(folder / "starters.parquet")
    text = {"home_sp": str, "away_sp": str, "park": str}
    g, st = pd.read_csv(folder / "games.csv.gz", dtype=text, low_memory=False), pd.read_csv(folder / "starters.csv.gz", dtype={"sp": str})
    if "pool" in g:                                          # leagues with their own pool are fitted by new_leagues.py
        g = g[g.pool.eq("main")].drop(columns=["pool", "proof", "source_url"])
    ids = pd.read_csv(folder / "rows_left_out.csv.gz").gid
    p, q = pd.read_parquet(T / "games.parquet"), pd.read_parquet(T / "starters.parquet")
    p, q = p.loc[p.gid.isin(ids)], q.loc[q.gid.isin(ids)]
    assert len(p) == len(ids), f"{len(ids) - len(p)} of the rows left out are not in the private table {T}"
    p = p.assign(date=p.date.astype(str).str[:10])
    g = pd.concat([g, p], ignore_index=True)
    g[["home_sp", "away_sp", "stage"]] = g[["home_sp", "away_sp", "stage"]].fillna("")
    log(f"{len(ids)} rows added from the private table")
    return derive(g), pd.concat([st, q], ignore_index=True)


def settings():
    f = OUT / "tune.json"
    return {**model.DEFAULT, **json.loads(f.read_text())["params"]}


def tune():
    """tune.py's search, one round, starting from the settings now served."""
    import tune as TU
    d, st = table()
    d = d.loc[d.season <= 2015].reset_index(drop=True)
    prm = V.params()
    best, _ = TU.objective(d, st, prm)
    rows = [dict(step=0, obj=best, **prm)]
    log("start", best)
    grid = {"k_off": [0.5, 0.7, 1.4, 2.0], "k_def": [0.5, 0.7, 1.4, 2.0], "k_sp": [0.5, 0.7, 1.4, 2.0], "k_park": [0.5, 1.5, 2.0], "rho": [-0.1, 0.1], "rho_sp": [-0.1, 0.1], "w_sp": [0.8, 1.25],
            "sp_a": [-0.2, 0.2], "sp_b": [-0.2, 0.2], "k_mu": [0.5, 1.5, 2.0], "k_hfa": [0.5, 2.0], "prior_hfa": [0.5, 1.5]}
    for k, mults in grid.items():
        for m in mults:
            t = dict(prm)
            if k in ("rho", "rho_sp", "sp_a", "sp_b"):
                t[k] = float(np.clip(prm[k] + m, 0.0, 1.0))
                if t["sp_a"] + t["sp_b"] > 1 + 1e-9:
                    continue
            else:
                t[k] = prm[k] * m
            v, _ = TU.objective(d, st, t)
            rows.append(dict(step=len(rows), obj=v, **t))
            if v < best - 1e-6:
                best, prm = v, t
                log("better", k, t[k], round(v, 6))
    (OUT / "tune.json").write_text(json.dumps({"best": best, "params": prm}, indent=1))
    pd.DataFrame(rows).to_csv(OUT / "tune_log.csv", index=False)
    log("settings", prm)


def improve():
    """improve_model/improve.py as a module that reads the original private files (read only) and writes nowhere by itself."""
    sys.path[:0] = [str(W.SPORT / x) for x in ("edge", "market", "best")]
    sp = iu.spec_from_file_location("imp_retrain", W.SPORT / "improve_model/improve.py")
    I = iu.module_from_spec(sp)
    sp.loader.exec_module(I)
    I.PRIV0, I.PRIV, I.RAWRS = T, T / "improve_model", T / "raw/retrosheet"
    return I


def mlb_inputs(I, d, F):
    """Hand improve.py the MLB table and rating components of these ratings."""
    m = d.comp.eq("MLB").to_numpy()
    x = pd.DataFrame({"gid": d.gid, "lam_h": np.exp(F.eta_h), "lam_a": np.exp(F.eta_a)}).loc[m]
    f = OUT / "mlb_inputs.parquet"
    g = pd.read_parquet(f if f.exists() else T / "improve_model/table.parquet")
    g = g.drop(columns=[c for c in ("lam_h", "lam_a") if c in g]).merge(x, on="gid", how="left")
    C = pd.DataFrame({"gid": d.gid, "sp_h": F.sp_h, "sp_a": F.sp_a, "esp_h": F.esp_h, "esp_a": F.esp_a, "v1pen_h": F.pen_h, "v1pen_a": F.pen_a, "spn_h": F.spn_h, "spn_a": F.spn_a, "v1park": F.park}).loc[m]
    I.table, I.v1_components = (lambda: g.copy()), (lambda: C)


def factor(d, F):
    I = improve()
    mlb_inputs(I, d, F)
    g = I.prepared(I.CHOSEN["park_k"], I.CHOSEN["season_w"])
    mh, ma, _ = I.multipliers(g, I.SETS[I.CHOSEN["set"]], I.CHOSEN["l2"], ())
    x = d[["gid"]].merge(pd.DataFrame({"gid": g.gid, "mh": mh, "ma": ma}), on="gid", how="left")
    return x.mh.to_numpy(float), x.ma.to_numpy(float)


def derived(d, F, lh, la):
    """Side-row inputs [n, 2 (home bats, away bats), k] of D1-D3; every value is read before the day's games are entered."""
    n = len(d)
    lam = np.column_stack([lh, la])
    r = np.clip((d[["yh", "ya"]].to_numpy(float) - lam * d[["exp_h", "exp_a"]].to_numpy()) / lam, -1.0, 2.5)
    r = np.where(np.isfinite(r), r, 0.0)
    comp, H, A = d.comp.to_numpy(), d.home.to_numpy(), d.away.to_numpy()
    day, sea, neu = d.day.to_numpy(), d.season.to_numpy(), d.neutral.to_numpy().astype(bool)
    offh, defh, offa, defa = (F[c].to_numpy() for c in ("off_h", "def_h", "off_a", "def_a"))
    edge, split, hist, road, opp, played = {}, {}, {}, {}, {}, {}
    D1, D2, D3 = np.zeros((n, 2, 2)), np.zeros((n, 2, 9)), np.zeros((n, 2, 6))
    get = lambda s, k, kk: s[k][0] / (s[k][1] + kk) if k in s else 0.0
    order, i = np.argsort(day, kind="stable"), 0

    def load(k, q):
        h = hist.get(k, [])
        gap = day[q] - h[-1] if h else 30
        return [float(gap == 2), float(3 <= gap <= 29), float(min(sum(day[q] - x <= 7 for x in h), 8)), float(min(road.get(k, 0), 9))]
    while i < n:
        j = i
        while j < n and day[order[j]] == day[order[i]]:
            j += 1
        idx, today = order[i:j], {}
        for q in idx:
            c, h, a = comp[q], (comp[q], H[q]), (comp[q], A[q])
            e = 0.0 if neu[q] else get(edge, c, 200.0)
            D1[q] = [[e, 0.0 if neu[q] else get(split, h, 60.0)], [-e, 0.0 if neu[q] else -get(split, a, 60.0)]]
            second = float(today.get(h, 0) > 0)
            today[h] = today.get(h, 0) + 1
            x, y = load(h, q), load(a, q)
            D2[q] = [x + y + [second], y + x + [second]]
            for s, (b, f) in enumerate(((h, a), (a, h))):
                nb, nf = played.get((b, sea[q]), 0), played.get((f, sea[q]), 0)
                D3[q, s, :4] = [np.mean([v[1] for v in opp[b]]) if opp.get(b) else 0.0, np.mean([v[0] for v in opp[f]]) if opp.get(f) else 0.0, float(nb < 15), float(nf < 15)]
        for q in idx:
            c, h, a = comp[q], (comp[q], H[q]), (comp[q], A[q])
            if not neu[q]:
                o = edge.get(c, [0.0, 0.0])
                edge[c] = [o[0] * (1 - 1 / 600) + (r[q, 0] - r[q, 1]) / 2, o[1] * (1 - 1 / 600) + 1]
                for k, g in ((h, 1.0), (a, -1.0)):      # better at home than away, attack
                    o = split.get(k, [0.0, 0.0])
                    split[k] = [o[0] * (1 - 1 / 120) + g * r[q, 0 if g > 0 else 1], o[1] * (1 - 1 / 120) + 1]
            for k, home, ob, od in ((h, True, offa[q], defa[q]), (a, False, offh[q], defh[q])):
                hist[k] = (hist.get(k, []) + [day[q]])[-14:]
                road[k] = 0 if home else road.get(k, 0) + 1
                opp[k] = (opp.get(k, []) + [(ob, od)])[-10:]
                played[(k, sea[q])] = played.get((k, sea[q]), 0) + 1
        i = j
    for s, o in ((0, "a"), (1, "h")):                   # the fielding side's starter
        x = F[f"sprest_{o}"].to_numpy()
        D3[:, s, 4], D3[:, s, 5] = (x >= 1) & (x <= 4), (x >= 8) & (x < 30)
    return D1, D2, D3, r


def means(d, st, prm, factors=None):
    """Expected runs of the model as served (rule by rule) from ratings with settings prm; everything refitted each 1 January."""
    F, _ = model.run_ratings(d, st, prm)
    lh0, la0 = np.exp(F.eta_h.to_numpy()), np.exp(F.eta_a.to_numpy())
    mh, ma = factors if factors is not None else factor(d, F)
    mlb = d.comp.eq("MLB").to_numpy() & np.isfinite(mh)
    lh, la = np.where(mlb, lh0 * np.where(mlb, mh, 1), lh0), np.where(mlb, la0 * np.where(mlb, ma, 1), la0)
    Z, r, _ = R.resid_states(d, lh, la)
    x, y, _ = R.stage2(d, lh, la, Z, r, scope=("winter",))
    return F, lh, la, Z, r, x, y


def walk():
    d0 = pd.read_parquet(R.OUT / "bb_games.parquet").reset_index(drop=True)
    # S: means exactly as in the walk-forward of the served model (cached ratings, factor and ridge)
    G0 = np.array([R.group(c) for c in d0.comp])
    m = d0.mh.notna().to_numpy() & (G0 == "MLB")
    lh = np.where(m, d0.lam_h * d0.mh.fillna(1), d0.lam_h)
    la = np.where(m, d0.lam_a * d0.ma.fillna(1), d0.lam_a)
    Z, r, _ = R.resid_states(d0, lh, la)
    x, y, _ = R.stage2(d0, lh, la, Z, r, scope=("winter",))
    d0.assign(x=x, y=y).to_parquet(OUT / "arm_S.parquet", index=False)
    log("S")
    d, st = table()
    prm = settings()
    # the refit code must give the served factor back when nothing changed
    d1, s1 = V.load()
    F1, _ = model.run_ratings(d1, s1, V.params())
    a, b = factor(d1, F1)
    q = d1[["gid"]].assign(a=a, b=b).merge(d0[["gid", "mh", "ma"]], on="gid")
    log("MLB factor rebuilt from the old table, largest difference", float(np.nanmax(np.abs(q[["a", "b"]].to_numpy() - q[["mh", "ma"]].to_numpy()))), "games", int(q.mh.notna().sum()))
    F, lh, la, Z, r, x, y = means(d, st, prm)
    log("R")
    out = d.assign(lam_h=np.exp(F.eta_h), lam_a=np.exp(F.eta_a), pre_h=lh, pre_a=la, x=x, y=y)
    D1, D2, D3, _ = derived(d, F, lh, la)
    for k, E in (("D1", np.concatenate([Z[:, :, :6], D1], 2)), ("D2", D2), ("D3", D3)):
        u, v, _ = R.stage2(d, lh, la, E, r, scope=("MLB", "summer"))
        E2 = np.concatenate([Z, D1 if k == "D1" else E], 2)
        u2, v2, _ = R.stage2(d, lh, la, E2, r, scope=("winter",))
        w = np.array([R.group(c) == "winter" for c in d.comp])
        out[f"x_{k}"], out[f"y_{k}"] = np.where(w, u2, u), np.where(w, v2, v)
        log(k)
    out.to_parquet(OUT / "arm_R.parquet", index=False)
    # CPBL with the 21 games of the closed seasons put back
    old = pd.read_parquet(T / "games.parquet")
    old["date"] = old.date.astype(str).str[:10]
    old = old.loc[old.comp.eq("CPBL") & old.season.isin([2012, 2013, 2014, 2020])]
    e = derive(pd.concat([d.loc[d.comp.eq("CPBL"), old.columns], old], ignore_index=True))
    F, _ = model.run_ratings(e, st, prm)
    e.assign(x=np.exp(F.eta_h), y=np.exp(F.eta_a)).to_parquet(OUT / "arm_C.parquet", index=False)
    log("C", len(old), "games put back")


def _price(job):
    arm, c = job
    d = pd.read_parquet(OUT / f"arm_{arm}.parquet")
    R.OUT = OUT / "cache"
    R.price(d, d.x.to_numpy(float), d.y.to_numpy(float), (d.comp.eq(c) & d.season.between(2016, 2026)).to_numpy(), tag=arm)
    return arm, c


def price(arms=("S", "R", "C")):
    (OUT / "cache").mkdir(exist_ok=True)
    jobs = [(a, c) for a in arms for c in pd.read_parquet(OUT / f"arm_{a}.parquet", columns=["comp"]).comp.value_counts().index]
    with ProcessPoolExecutor(int(os.environ.get("BB_JOBS", 4))) as ex:
        for j in ex.map(_price, jobs):
            log(*j)


KEY = ["comp", "date", "home", "away", "hs", "as_"]


def keyed(d):
    k = d[KEY].astype(str).agg("|".join, axis=1)
    return k + "#" + k.groupby(k).cumcount().astype(str)


def pmf(d, lh, la, arm):
    R.OUT = OUT / "cache"
    return R.price(d, lh, la, d.season.between(2016, 2026).to_numpy(), tag=arm)


def compare():
    """Common games, the served lines, and the clipped probabilities and outcomes of every arm."""
    s, r = (pd.read_parquet(OUT / f"arm_{a}.parquet") for a in "SR")
    s, r = s.loc[s.season.between(2016, 2026)].reset_index(drop=True), r.loc[r.season.between(2016, 2026)].reset_index(drop=True)
    ks, kr = keyed(s), keyed(r)
    pos = pd.Series(np.arange(len(r)), index=kr)
    i = np.where(ks.isin(kr))[0]
    j = pos[ks[i]].to_numpy()
    print("served games", len(s), "common", len(i), "| not common:", s.loc[~ks.isin(kr)].groupby(["comp", "season"]).size().to_dict())
    TS, DS = pmf(s, s.x.to_numpy(float), s.y.to_numpy(float), "S")
    Lt = R.lines_of(TS, DS, None)[i]
    PS = R.probs(TS[i], DS[i], Lt)
    d = s.loc[i].reset_index(drop=True)
    k = np.arange(len(d))
    P = {"S": W.flat(d, PS, PS, Lt, k)[0]}
    y = W.flat(d, PS, PS, Lt, k)[1]
    for a, u, v in [("R", "x", "y")] + [(f"R+{q}", f"x_{q}", f"y_{q}") for q in ("D1", "D2", "D3")]:
        t, m = pmf(r, r[u].to_numpy(float), r[v].to_numpy(float), "R")
        P[a] = W.flat(d, R.probs(t[j], m[j], Lt), PS, Lt, k)[0]
    return d, P, y


def boot(x, level=95.0, n=2000, seed=1):
    g = np.nanmean(x, 1)
    rng = np.random.default_rng(seed)
    b = np.array([g[rng.integers(0, len(g), len(g))].mean() for _ in range(n)])
    return g.mean(), *np.percentile(b, [(100 - level) / 2, (100 + level) / 2])


def score():
    d, P, y = compare()
    G = np.array([R.group(c) for c in d.comp])
    sea = d.season.to_numpy()
    L = {a: W.ll(p, y) for a, p in P.items()}
    out = []

    def row(what, a, b, where, m, level=95.0, fam="ALL"):
        c = {"ALL": slice(None), "TOTAL": slice(0, 5), "RUN LINE": slice(5, 9), "WINNER": slice(9, 10)}[fam]
        z = (L[a] - L[b])[m][:, c]
        z = z[np.isfinite(z).any(1)]
        e, lo, hi = boot(z, level, 5000 if level > 99 else 2000)
        out.append(dict(test=what, new=a, old=b, games=int(len(z)), where=where, family=fam, old_loss=round(float(np.nanmean(L[b][m][:, c])), 5), diff=round(e, 5), lo=round(lo, 5), hi=round(hi, 5), level=level,
                        slope_old=round(W.slope(P[b][m][:, c].ravel()[:, None], y[m][:, c].ravel()[:, None]), 3), slope_new=round(W.slope(P[a][m][:, c].ravel()[:, None], y[m][:, c].ravel()[:, None]), 3)))
        return e, lo, hi
    al = np.ones(len(d), bool)
    ok = []
    for w, m in [("all games", al)] + [(g, G == g) for g in GR]:
        e, lo, hi = row("R v S, all years (decides)", "R", "S", w, m)
        ok.append(lo <= 0 and e <= 0.0005)
        for f in ("TOTAL", "RUN LINE", "WINNER"):
            row("R v S, all years", "R", "S", w, m, fam=f)
        row("R v S, 2016-22", "R", "S", w, m & (sea <= 2022))
        row("R v S, 2023 on", "R", "S", w, m & (sea >= 2023))
    print("PLAIN RETRAIN:", "serve" if all(ok) else "keep the served model", ok)
    for c in sorted(d.comp.unique()):
        row("R v S, single league (listed)", "R", "S", c, d.comp.eq(c).to_numpy())
    take = []
    for q in ("D1", "D2", "D3"):
        for g in GR:
            e, lo, hi = row("derived v R, 2016-22 (decides)", f"R+{q}", "R", g, (G == g) & (sea <= 2022), 99.4)
            e2, *_ = row("derived v R, 2023 on (decides)", f"R+{q}", "R", g, (G == g) & (sea >= 2023))
            if hi < 0 and e2 <= 0:
                take.append((q, g))
    print("DERIVED GROUPS TAKEN:", take)
    # what leaving the closed CPBL seasons out does: R with their 21 games put back against R, same games
    r, e = (pd.read_parquet(OUT / f"arm_{a}.parquet") for a in "RC")
    r, e = (v.loc[v.comp.eq("CPBL") & v.season.between(2016, 2026)].reset_index(drop=True) for v in (r, e))
    e = e.loc[~e.season.eq(2020)].reset_index(drop=True)
    assert (keyed(r) == keyed(e)).all()
    (t, m), (t2, m2) = pmf(r, r.x.to_numpy(float), r.y.to_numpy(float), "R"), pmf(e, e.x.to_numpy(float), e.y.to_numpy(float), "C")
    Lt = R.lines_of(t, m, None)
    p0, p1 = R.probs(t, m, Lt), R.probs(t2, m2, Lt)
    k = np.arange(len(r))
    y1 = W.flat(r, p0, p0, Lt, k)[1]
    z = W.ll(W.flat(r, p1, p0, Lt, k)[0], y1) - W.ll(W.flat(r, p0, p0, Lt, k)[0], y1)
    q = boot(z)
    out.append(dict(test="closed CPBL seasons put back v R (listed)", new="C", old="R", games=len(r), where="CPBL", family="ALL", diff=round(q[0], 5), lo=round(q[1], 5), hi=round(q[2], 5), level=95.0))
    x = pd.DataFrame(out)
    x.to_csv(W.RES / "retrain.csv", index=False)
    print(x.to_string())


def gap(a, b):
    """Largest difference of two nested tables; inf when a key is on one side only."""
    if isinstance(a, dict):
        return np.inf if set(a) != set(b) else max((gap(a[k], b[k]) for k in a), default=0.0)
    if isinstance(a, (list, tuple)):
        return np.inf if len(a) != len(b) else max((gap(x, y) for x, y in zip(a, b)), default=0.0)
    return abs(a - b) if isinstance(a, (int, float)) and isinstance(b, (int, float)) else 0.0 if a == b else np.inf


def _write(f, x):
    with gzip.open(f, "wt", encoding="utf8", compresslevel=9) as fp:
        json.dump(x, fp, ensure_ascii=False, separators=(",", ":"))


def _read(f):
    with (gzip.open if f.name.endswith(".gz") else open)(f, "rt", encoding="utf8") as fp:
        return json.load(fp)


def build(d, st, prm, names, out, cut, text=None, ridge_year=2027, tags=TAGS):
    """Every file the served model reads, from table d: validate.export_state, improve.export and build_free.py, one after the other. The last state holds games dated before `cut`
    (the release left out the 14 games of its last day there, but not in its winter ridge)."""
    for x in ("state", "params", "imp"):
        (out / x).mkdir(parents=True, exist_ok=True)
    last = tags[-1]
    for t in tags:
        S = V.export_state(cut if t == last else "2026-12-16" if t == LAST else t, d, st, prm, names)
        S["through"] = t
        if t == last and text:
            S.update(text)
        _write(out / f"state/state_{t}.json.gz", S)
    log("states")
    F, _ = model.run_ratings(d, st, prm)
    I = improve()
    mlb_inputs(I, d, F)
    I.HERE, I.TAGS, keep = out / "imp", tags, V.load
    V.load = lambda: (d, st)
    try:
        I.export()
    finally:
        V.load = keep
    shutil.copy(out / "imp/params/imp_glm.json", out / "params/mlb_glm.json")
    for t in tags:
        shutil.copy(out / f"imp/params/imp_state_{t}.json.gz", out / f"params/mlb_state_{t}.json.gz")
    log("MLB files")
    mh, ma = factor(d, F)
    G = np.array([R.group(c) for c in d.comp])
    lh, la = np.exp(F.eta_h.to_numpy()), np.exp(F.eta_a.to_numpy())
    m = (G == "MLB") & np.isfinite(mh)
    lh, la = np.where(m, lh * np.where(m, mh, 1), lh), np.where(m, la * np.where(m, ma, 1), la)
    par = {"cutoff": last, "kept": {"MLB": ["B1"], "summer": [], "winter": ["B4"]}, "dist": {"MLB": {}}, "size_slope": {}}
    for t in tags:
        dp, cs = R.fit_year(d, lh, la, int(t[:4]) + 1, "MLB")
        dp = R.calibrate_dp(dp, cs, lh, la, 0.0)
        par["dist"]["MLB"][t] = {"size": float(dp.size), "s2": float(dp.s2), "tie_keep": 0.0, "x_home": round(float(dp.x_home), 5), "x_beta": 0.9, "extras": np.round(dp.extras, 6).tolist(),
                                 "w_margin": np.round(dp.w_margin, 5).tolist(), "w_total": np.round(dp.w_total, 5).tolist()}
    if text:
        par.update(text)
    (out / "params/free_params.json").write_text(json.dumps(par, separators=(",", ":")), encoding="utf8")
    Z, r, rs = R.resid_states(d, lh, la)
    _, _, fits = R.stage2(d, lh, la, Z, r, scope=("winter",))
    w = {"ridge": {k: np.round(np.asarray(v, float), 7).tolist() for k, v in fits[("winter", ridge_year)].items()}, "spec": {k: list(v) for k, v in R.STATES.items()}, "states": {k: {} for k in R.STATES}}
    parks = d.loc[(d.season == d.season.max()) & (G == "winter")].groupby(["comp", "home"]).park.agg(lambda s: s.value_counts().index[0])
    for key, v in rs.items():
        if R.group(key[1]) != "winter":
            continue
        v = [round(float(x), 5) for x in v]
        if key[0] == "pk":
            w["states"]["pk"].update({f"{c}|{h}": v for (c, h), p in parks.items() if c == key[1] and str(p) == key[2]})
        else:
            w["states"][key[0]]["|".join(key[1:])] = v
    _write(out / "params/winter_state.json.gz", w)
    log("winter ridge and MLB score tables")


def names_of():
    n = pd.read_parquet(T / "pitcher_names.parquet").set_index("sp").name
    if (OUT / "pitcher_names.csv.gz").exists():
        return n, pd.read_csv(OUT / "pitcher_names.csv.gz", dtype=str).set_index("sp").name
    g = pd.read_csv(W.SW / "data/baseball/gap_fill_starters.csv.gz", usecols=["sp", "name"]).dropna().drop_duplicates("sp", keep="last").set_index("sp").name
    return n, pd.concat([n, g[~g.index.isin(n.index)]])


TEXT = {"training_cutoff": "22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00Z", "rule": "every game on file at the training cutoff; the last one is of 20 December 2026"}


def proof():
    """The same code on the release's table and settings must give the release's files back."""
    d, st = V.load()
    n, _ = names_of()
    out = OUT / "proof"
    build(d, st, V.params(), n, out, LAST)
    g = {}
    for t in TAGS:
        a, b = _read(out / f"state/state_{t}.json.gz"), _read(W.SPORT / f"state/state_{t}.json.gz")
        g[f"state {t}"] = gap({k: a[k] for k in ("comps", "pooled", "params")}, {k: b[k] for k in ("comps", "pooled", "params")})
        g[f"MLB state {t}"] = gap(_read(out / f"params/mlb_state_{t}.json.gz"), RELEASE(f"mlb_state_{t}.json.gz"))
    a, b = _read(out / "params/mlb_glm.json"), RELEASE("mlb_glm.json")
    g["MLB weights"] = gap(a["fits"], b["fits"])
    a, b = _read(out / "params/free_params.json"), RELEASE()
    g["MLB score tables"] = gap(a["dist"], b["dist"])
    g["winter ridge"] = gap(_read(out / "params/winter_state.json.gz"), RELEASE("winter_state.json.gz"))
    print("refit on the release's table against the release's files, largest difference:", {k: float(f"{v:.2g}") for k, v in g.items()})
    (OUT / "proof.json").write_text(json.dumps(g, indent=1))


def RELEASE(name="free_params.json"):
    return _read(W.SW / "check/base/research/model_boost_2026_12_17/baseball/free/params" / name)


def final():
    """The retrained model: free/state and free/params. The release's files in state/ stay for the older studies."""
    d, st = table()
    assert d.date.max() == NEWEST < CUT
    _, n = names_of()
    out = W.SW / "data/baseball/retrain/final"
    build(d, st, settings(), n, out, CUT, TEXT, tags=(*TAGS, NEWEST))
    free = W.SPORT / "free"
    (free / "state").mkdir(exist_ok=True)
    for x in ("state", "params"):
        for f in sorted((out / x).glob("*.json*")):
            shutil.copy(f, free / x / f.name)
            print(x, f.name, f.stat().st_size)


def verify():
    """Refit from the folder in BB_TABLE and compare with the shipped files."""
    d, st = table()
    _, n = names_of()
    out = W.SW / "data/baseball/retrain/verify"
    build(d, st, settings(), n, out, CUT, TEXT, tags=(*TAGS, NEWEST))
    print("refit against the shipped files, largest difference:", {f"{x}/{f.name}": float(f"{gap(_read(f), _read(W.SPORT / 'free' / x / f.name)):.2g}") for x in ("state", "params") for f in sorted((out / x).glob("*.json*"))})


def check():
    """The shipped files against the tested walk-forward (arm R): expected runs of the first games after each saved state, and of the winter games of 15 December 2026 from a state cut the day before."""
    import predict_free as P
    x = pd.read_parquet(OUT / "arm_R.parquet")
    names = names_of()[1]
    seen, keep, rows = [], P.FD.joint_final, []

    def capture(lh, la, *rest):
        seen.append((lh[0], la[0]))
        return keep(lh, la, *rest)
    P.FD.joint_final = capture
    w = pd.read_parquet(T / "improve_model/table.parquet", columns=["gid", "temp_used", "wind_out", "wind_in"]).set_index("gid")

    def run(what, games):
        for c, q in games.groupby("comp"):
            e, new, no = [], [], 0
            for g in q.itertuples():
                game = dict(competition=c, home=g.home, away=g.away, scheduled_start=g.date, scheduled_innings=9, neutral=bool(g.neutral), home_starter=names.get(g.home_sp), away_starter=names.get(g.away_sp))
                if c == "MLB" and g.gid in w.index:
                    u = w.loc[g.gid]
                    game.update(home_starter_last_start=f"{int(g.date[:4]) - 1}-09-20", away_starter_last_start=f"{int(g.date[:4]) - 1}-09-20",
                                **{k: float(v) for k, v in (("temp_f", u.temp_used), ("wind_out_mph", u.wind_out), ("wind_in_mph", u.wind_in)) if np.isfinite(v)})
                seen.clear()
                P.joint(game)
                S = P.load_state(P.snapshot_for(g.date))["comps"][c]
                same = [not i or P.pitcher(S, names.get(i)) == i for i in (g.home_sp, g.away_sp)]
                f = g.sched_inn / 9                                                  # the walk-forward means are for the innings scheduled, the request was for nine
                if not seen or not np.isfinite([g.x, g.y]).all():
                    no += 1
                    continue
                (e if all(same) else new).append(max(abs(seen[0][0] * f / g.x - 1), abs(seen[0][1] * f / g.y - 1)))
            q = lambda v, h: round(100 * float(h(v)), 4) if v else None  # noqa: E731
            rows.append(dict(state=what, comp=c, games=len(e), median_gap_pct=q(e, np.median), largest_gap_pct=q(e, np.max), games_with_a_starter_not_rated_or_not_told_apart=len(new), median_gap_pct_there=q(new, np.median), no_forecast=no))
    for t in TAGS[:3]:
        y = x.loc[(x.season == int(t[:4]) + 1) & (x.date > t) & ~x.comp.map(R.group).eq("winter")]
        h = pd.concat([y[["comp", "home", "date"]].set_axis(["comp", "t", "date"], axis=1), y[["comp", "away", "date"]].set_axis(["comp", "t", "date"], axis=1)]).groupby(["comp", "t"]).date.min()
        first = y.date.eq(h.reindex(pd.MultiIndex.from_frame(y[["comp", "home"]])).to_numpy()) & y.date.eq(h.reindex(pd.MultiIndex.from_frame(y[["comp", "away"]])).to_numpy())
        run(t, y.loc[first])                                                         # both clubs' first game of the season, so the saved state is the newest one
    d, st = table()
    d = d.loc[d.date < LAST].reset_index(drop=True)
    tmp = OUT / "check"
    if not (tmp / "params/winter_state.json.gz").exists():                          # delete data/baseball/retrain/check to build it again
        build(d, st.loc[st.gid.isin(d.gid)], settings(), names, tmp, LAST, TEXT, ridge_year=2026)
    P.HERE = tmp
    P.load_state.cache_clear(), P.winter_state.cache_clear(), P.params.cache_clear()
    P.snapshot_for = lambda ref: LAST                                           # the state cut before 15 December, for the games of that day
    run("cut before 2026-12-15", x.loc[x.date.eq(LAST)])
    P.FD.joint_final = keep
    q = pd.DataFrame(rows)
    q.to_csv(W.RES / "retrain_check.csv", index=False)
    print(q.to_string())


def handover():
    """Copies for a later refit. Rows of npb.jp and Flashscore stay in the private table only; rows_left_out.csv.gz names them."""
    H = W.SW / "data/baseball/final_training_before_gap_fill"       # since 25 December the table of the final fit is written by completed.py table
    H.mkdir(parents=True, exist_ok=True)
    g, st = pd.read_parquet(OUT / "games.parquet"), pd.read_parquet(OUT / "starters.parquet")
    assert not [c for c in [*g.columns, *st.columns] if any(w in c.lower() for w in ("price", "odds", "line", "close", "open"))]
    hide = g.source.str.contains("|".join(WITHHELD))
    g.loc[hide, ["gid", "comp", "season", "source"]].to_csv(H / "rows_left_out.csv.gz", index=False)
    g.loc[~hide].to_csv(H / "games.csv.gz", index=False)
    st.loc[~st.gid.isin(g.gid[hide])].to_csv(H / "starters.csv.gz", index=False)
    g.iloc[:0].to_csv(H / "after_cutoff.csv.gz", index=False)
    names_of()[1].rename("name").rename_axis("sp").reset_index().to_csv(H / "pitcher_names.csv.gz", index=False)
    shutil.copy(OUT / "tune.json", H / "tune.json")
    shutil.copy(OUT / "proof.json", H / "proof_release_refit.json")
    x = pd.read_parquet(T / "improve_model/table.parquet")
    assert not [c for c in x.columns if any(w in c.lower() for w in ("price", "odds", "close", "open", "market"))], list(x.columns)
    x.to_parquet(H / "mlb_inputs.parquet", index=False)
    a, b = table(OUT), table(H)
    for x, y, key in ((a[0], b[0], ["gid"]), (a[1], b[1], ["gid", "side"])):
        x, y = (z.sort_values(key).reset_index(drop=True)[list(a[0].columns if key == ["gid"] else a[1].columns)] for z in (x, y))
        pd.testing.assert_frame_equal(x, y, check_dtype=False, rtol=0, atol=1e-9)
    print("handover: table read back from the folder equals the training table;", len(g), "rows,", int(hide.sum()), "of them only in the private table:", g[hide].source.value_counts().to_dict())
    for f in sorted(H.iterdir()):
        print(" ", f.name, f.stat().st_size)


if __name__ == "__main__":
    for step in sys.argv[1:]:
        globals()[step]()
