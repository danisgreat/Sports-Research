"""Out-of-time validation of the tennis best model (predict_best.py) and its information keys (18 December 2026).

Run order (private outputs in ~/sports_private_data/model_boost_2026_12_17/tennis/best/; at most 2 processes,
OMP_NUM_THREADS=1):
  python3 -I validate_best.py qf        # round-label fix ('QF' is not qualifying) + walk-forward refit of full_ix and
                                        #   stage 3 for test years 2016-2026 (same rows, seeds and code as ../validate.py)
  python3 -I validate_best.py shadow    # stage-1 features as a request WITHOUT a surface would see them (2016+ rows)
  python3 -I validate_best.py final     # live stage-2/3 fit with the fixed labels -> params_best.json
  python3 -I validate_best.py ablate    # every component and every info-key ablation on the held-out years
  python3 -I validate_best.py report    # results/best_*.csv

What is compared (all out of time; parameters of each test year fitted on data known by 1 January of that year):
  base      ../ full_ixcal, the boosted model as committed (QF rows labelled qualifying)
  base_qf   the same model refitted with the round-label fix
  v2        base + the frozen edge correction (../edge/params_v2.json, fitted on 2016-2022)
  best      base_qf + the same frozen edge correction (the correction is not refitted)
Edge-layer comparisons use the edge round's untouched test years (2023-01-01 to 2026-12-15); base comparisons use
2016-2026. Scores: log loss / Brier of P(margin > k) and P(total > k) on every threshold whose base p is in (0.1, 0.9)
(where books hang lines), plus the one-line-per-match proxy (threshold with base p nearest 0.5). Intervals are
game-level (match) bootstraps.
"""
from __future__ import annotations

import json
import math
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
TENNIS = HERE.parent
for p in (str(TENNIS), str(TENNIS / "edge"), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
import model as M  # noqa: E402
import stage2 as S2  # noqa: E402
import validate as V  # noqa: E402

ORIG = Path.home() / "sports_private_data/model_boost_2026_12_17/tennis"
PRIV = ORIG / "best"
RES = HERE / "results"
TEST_START = date(2023, 1, 1).toordinal()
TEST_END = date(2026, 12, 15).toordinal()
QUAL_ROUNDS = ("Q1", "Q2", "Q3", "Q4")


# ------------------------------------------------------------------------------------------------ the label fix
def is_qualifying_round(rnd) -> bool:
    """The fixed rule: a qualifying round is Q1..Q4 (or a bare 'Q'), not 'QF' (quarter-final)."""
    r = str(rnd).strip().upper()
    return r in QUAL_ROUNDS or r == "Q" or (len(r) == 2 and r[0] == "Q" and r[1].isdigit())


def fix_levels(t: pd.DataFrame) -> pd.DataFrame:
    """data.py labelled every round starting with 'Q' as qualifying, so quarter-finals got TQ/GQ/CHQ/W125Q. Undo it
    for rows whose round is not a qualifying round. Only Slam quarter-finals change level group (2 -> 3); the
    stage-1 entry ratings are the same for both labels, so stage-1 features do not change."""
    t = t.copy()
    bad = t.level.isin(["TQ", "GQ", "CHQ", "W125Q"]) & ~t["round"].map(is_qualifying_round)
    t["level_orig"] = t.level
    t.loc[bad, "level"] = t.loc[bad, "level"].str.replace("Q", "", regex=False)
    t["qf_fixed"] = bad
    return t


def load_table_fixed():
    t = pd.read_parquet(ORIG / "table.parquet")
    t = fix_levels(t)
    t["mtb"], t["mtb_event"] = V.mtb_flags(t)
    return M.prepare(t)


def _patch_validate():
    """Point ../validate.py at the fixed table and at this folder's private outputs (never at the originals)."""
    PRIV.mkdir(parents=True, exist_ok=True)
    feat = PRIV / "features.npy"
    if not feat.exists():
        feat.symlink_to(ORIG / "features.npy")
    V.PRIVATE = PRIV
    V.RESULTS = PRIV          # fold_params_*.csv / stage3_params_*.json stay private here
    V.load_table = load_table_fixed


def qf():
    _patch_validate()
    t = load_table_fixed()
    n = int(t.qf_fixed.sum())
    by = t[t.qf_fixed].groupby(["level_orig", "level"]).size().reset_index(name="rows")
    print("relabelled rows", n)
    print(by.to_string())
    by.to_csv(PRIV / "qf_relabelled.csv", index=False)
    sys.argv = [sys.argv[0], "folds", "full_ix"]
    V.folds()
    V.calfolds("full_ix", "full_ixcal")


# ------------------------------------------------------------------------------------------------ shadow features
def shadow():
    """Stage-1 features computed exactly as run_online does, but read with surface '' (what predict.py sees when a
    request gives no surface and the competition text does not resolve one). Ratings are updated as normal."""
    import heapq
    t = load_table_fixed()
    R = M.Ratings(V.TUNED)
    day = t["day_ord"].to_numpy()
    known = t["known_ord"].to_numpy()
    comp = t["complete"].to_numpy() & ~t["winner_conflict"].fillna(False).to_numpy().astype(bool)
    tour, surf, lvl = t["tour"].to_numpy(), t["surface"].to_numpy(), t["level"].to_numpy()
    ka = (t["tour"] + "|" + t["pa"]).to_numpy()
    kb = (t["tour"] + "|" + t["pb"]).to_numpy()
    a_won = t["a_won"].to_numpy()
    ga, gb = t["ga"].to_numpy(), t["gb"].to_numpy()
    ns, ntb = t["nsets"].to_numpy(), t["n_tb"].to_numpy()
    asv = (t["a_1stWon"] + t["a_2ndWon"]).to_numpy()
    asp = t["a_svpt"].to_numpy()
    bsv = (t["b_1stWon"] + t["b_2ndWon"]).to_numpy()
    bsp = t["b_svpt"].to_numpy()
    statok = np.isfinite(asv) & np.isfinite(bsv) & (asp >= 20) & (bsp >= 20) & (asv <= asp) & (bsv <= bsp)
    start = date(2016, 1, 1).toordinal()
    rows = np.flatnonzero(day >= start)
    out = np.zeros((len(rows), len(M.FEATURES)))
    chk = np.zeros((len(rows), len(M.FEATURES)))
    pos = {r: i for i, r in enumerate(rows)}
    pending: list = []
    t0 = time.time()
    for i in range(len(t)):
        d = day[i]
        while pending and pending[0][0] <= d:
            _, j = heapq.heappop(pending)
            R.update(ka[j], kb[j], tour[j], surf[j], lvl[j], day[j], a_won[j], ga[j], gb[j], ns[j], ntb[j],
                     (asv[j], asp[j]) if statok[j] else None, (bsv[j], bsp[j]) if statok[j] else None)
        f_true = R.features(ka[i], kb[i], tour[i], surf[i], lvl[i], d)  # always: it creates new players as
        if d >= start:                                                   # run_online does (entry rating by level)
            k = pos[i]
            chk[k] = f_true
            out[k] = R.features(ka[i], kb[i], tour[i], "", lvl[i], d)
        if comp[i]:
            heapq.heappush(pending, (known[i], i))
        if i % 200000 == 0:
            print("shadow", i, round(time.time() - t0), "s", flush=True)
    X = np.load(ORIG / "features.npy")
    diff = float(np.nanmax(np.abs(chk - X[rows])))
    print("check against stored features, max abs diff", diff, flush=True)
    np.save(PRIV / "features_nosurf.npy", out)
    np.save(PRIV / "features_nosurf_rows.npy", rows)
    (PRIV / "shadow_check.json").write_text(json.dumps({"rows": int(len(rows)), "max_abs_diff_vs_stored": diff}))


# ------------------------------------------------------------------------------------------------ scenarios
def _models_year(year, fixed=True):
    """(stage-2 model, stage-3) of one test year: fixed labels (this folder) or the committed boosted model."""
    import stage3 as S3
    src = PRIV if fixed else TENNIS / "results"
    fpar = pd.read_csv(src / "fold_params_full_ix.csv")
    mdl = S2.Stage2(**V.VARIANTS["full_ix"])
    mdl.theta = fpar[(fpar.variant == "full_ix") & (fpar.year == year)][mdl.names()].to_numpy(float)[0]
    js = json.loads((src / "stage3_params_full_ixcal.json").read_text())
    row = [r for r in js if r["year"] == year][0]
    return mdl, S3.Stage3.from_json({k[2:]: v for k, v in row.items() if k.startswith("bo")})


def _cal_pred(mdl, s3, F, meta, fmt, ix, PG, MARG):
    """P(margin > k) on MGRID and P(total > k) on BOTH best-of grids (so a wrong-format scenario is scored on the
    true format's thresholds), for rows ix."""
    import stage3 as S3
    n = len(ix)
    pm = np.zeros((n, len(V.MGRID)))
    pt = {3: np.zeros((n, len(V.TGRID[3]))), 5: np.zeros((n, len(V.TGRID[5])))}
    for s in range(0, n, 40000):
        ch = ix[s:s + 40000]
        for it in V.cal_inputs(mdl, F, meta, fmt, ch, PG, MARG):
            bo = S2.FORMATS[it["f"]][0]
            lam = s3.lam(bo, it["pc"], it["group"])
            m = S3.reweight(it["pm_full"], it["pm_parts"], it["pc"], lam)
            tt = S3.reweight(it["pt_full"], it["pt_parts"], it["pc"], lam)
            vm = np.arange(m.shape[1]) - it["off"]
            vt = np.arange(tt.shape[1])
            sel = s + it["sel"]
            pm[sel] = np.stack([m[:, vm > k].sum(axis=1) for k in V.MGRID], axis=1)
            for b_, grid in V.TGRID.items():
                pt[b_][sel] = np.stack([tt[:, vt > k].sum(axis=1) for k in grid], axis=1)
    return pm, pt


def _default_best_of(tour, level):
    import resolve
    return resolve.best_of(tour, level)


def ablate():
    """Base-model predictions on every walk-forward test row (2016-2026) under each information scenario, with the
    fixed-label fold parameters. Saved privately; scored by report()."""
    import stage3 as S3
    t = load_table_fixed()
    X = np.load(ORIG / "features.npy")
    usable = V.usable_rows(t)
    day = t.day_ord.to_numpy()
    tdate = pd.to_datetime(t.tdate)
    in_window = (tdate >= "2011-12-16").to_numpy() & (pd.to_datetime(t.day) <= "2026-12-15").to_numpy()
    G = S2.grids()
    MARG = {k: S2.marginals(v) for k, v in G.items()}
    del G
    PG = S3.PartGrids()
    qual = t["round"].map(is_qualifying_round).to_numpy()
    main_level = t.level.where(~qual, t.level.str.replace("Q", "", regex=False))
    # scenario tables: what the model would see when the request lacks a key
    t_sf = t.assign(surface="")
    Xns = X.copy()
    rows_ns = np.load(PRIV / "features_nosurf_rows.npy")
    Xns[rows_ns] = np.load(PRIV / "features_nosurf.npy")
    bo_def_main = np.array([_default_best_of(a, b) for a, b in zip(t.tour, main_level)])
    t_rd = t.assign(level=main_level, best_of=bo_def_main,
                    tb_at=[V_final_rule(n, y, l) for n, y, l in zip(t.tourney_name.astype(str), t.year, main_level)])
    bo_def = np.array([_default_best_of(a, b) for a, b in zip(t.tour, t.level)])
    t_bo = t.assign(best_of=bo_def)
    t_min = t_rd.assign(surface="")
    scen = {"true": (t, X), "no_surface": (t_sf, Xns), "no_round": (t_rd, X), "no_best_of": (t_bo, X),
            "minimal": (t_min, Xns)}
    affected = {"true": np.ones(len(t), bool), "no_surface": t.surface.ne("").to_numpy(), "no_round": qual,
                "no_best_of": bo_def != t.best_of.to_numpy(),
                "minimal": t.surface.ne("").to_numpy() | qual}
    out = {}
    for name, (tt, XX) in scen.items():
        F, meta, fmt = V.meta_of(tt, XX)
        res = []
        t0 = time.time()
        for year in V.TEST_YEARS:
            start, end = date(year, 1, 1).toordinal(), date(year + 1, 1, 1).toordinal()
            te = np.flatnonzero(usable & in_window & (day >= start) & (day < end) & affected[name])
            if not len(te):
                continue
            mdl, s3 = _models_year(year, fixed=True)
            pm, pt = _cal_pred(mdl, s3, F, meta, fmt, te, PG, MARG)
            d = {"row_id": t.row_id.to_numpy()[te], "year": year}
            for j, k in enumerate(V.MGRID):
                d[f"pm_{k}"] = pm[:, j]
            for b_, grid in V.TGRID.items():
                for j in range(len(grid)):
                    d[f"pt{b_}_{j}"] = pt[b_][:, j]
            res.append(pd.DataFrame(d))
        out[name] = pd.concat(res, ignore_index=True)
        out[name].to_parquet(PRIV / f"scen_{name}.parquet")
        print("scenario", name, len(out[name]), round(time.time() - t0, 1), "s", flush=True)
    info = pd.DataFrame({"row_id": t.row_id, "qual": qual, "level_fixed": t.level, "level_main": main_level,
                         "qf_fixed": t.qf_fixed, "bo_default": bo_def, "bo_default_main": bo_def_main,
                         "best_of": t.best_of, "surface": t.surface, "tour": t.tour, "round": t["round"].astype(str),
                         "ga": t.ga, "gb": t.gb, "year": pd.to_datetime(t.day).dt.year, "day_ord": t.day_ord})
    info.to_parquet(PRIV / "scen_info.parquet")


def V_final_rule(name, year, level):
    import data as D
    return D.final_rule(name, year, level)


# ------------------------------------------------------------------------------------------------ scoring
def _ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def _boot(d, c, mi, B=1000, seed=7):
    """Match-level bootstrap of sum(d)/sum(c) where d, c are per-entry and mi is the match index of each entry."""
    u, inv = np.unique(mi, return_inverse=True)
    ds = np.bincount(inv, weights=d, minlength=len(u))
    cs = np.bincount(inv, weights=c, minlength=len(u))
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    for b in range(B):
        w = np.bincount(rng.integers(0, len(u), len(u)), minlength=len(u))
        out[b] = (w @ ds) / (w @ cs)
    return float(np.quantile(out, 0.025)), float(np.quantile(out, 0.975)), B * len(u)


class Stack:
    """(match, threshold) entries for margin ('m') or total ('t'), chosen by a reference probability matrix."""

    def __init__(self, Pref, yval, K, band=(0.1, 0.9)):
        ok = np.isfinite(Pref) & (Pref > band[0]) & (Pref < band[1]) if band else np.isfinite(Pref)
        self.mi, self.kj = np.nonzero(ok)
        self.y = (yval[self.mi] > K[self.mi, self.kj]).astype(float)
        dist = np.abs(Pref[self.mi, self.kj] - 0.5)
        o = np.lexsort((dist, self.mi))
        first = np.r_[True, self.mi[o][1:] != self.mi[o][:-1]]
        self.line = o[first]  # one entry per match: the threshold whose reference p is nearest 0.5

    def take(self, P):
        return P[self.mi, self.kj]


def _score(st, p, ref=None, B=1000, sel=None):
    """Mean log loss / Brier of p on the stack entries (optionally a subset), the line-proxy hit rate, and the paired
    difference to ref with a match bootstrap."""
    idx = np.arange(len(st.y)) if sel is None else np.flatnonzero(sel)
    y = st.y[idx]
    ll = _ll(p[idx], y)
    r = {"entries": len(idx), "matches": len(np.unique(st.mi[idx])), "logloss": float(ll.mean()),
         "brier": float(((p[idx] - y) ** 2).mean())}
    li = np.intersect1d(st.line, idx)
    r["line_logloss"] = float(_ll(p[li], st.y[li]).mean()) if len(li) else np.nan
    r["line_hit"] = float(((p[li] > 0.5) == (st.y[li] == 1)).mean()) if len(li) else np.nan
    if ref is not None:
        d = ll - _ll(ref[idx], y)
        r["d_logloss"] = float(d.mean())
        lo, hi, _ = _boot(d, np.ones_like(d), st.mi[idx], B=B) if len(idx) else (np.nan, np.nan, 0)
        r["d_lo"], r["d_hi"] = lo, hi
        dl = _ll(p[li], st.y[li]) - _ll(ref[li], st.y[li])
        r["d_line_logloss"] = float(dl.mean()) if len(li) else np.nan
    return r


def _mats(df, prefix, bo):
    """(P margin n x 14, P total n x 14 on the true best-of grid) from a fold-prediction frame."""
    Pm = df[[f"{prefix}pm_{k}" for k in V.MGRID]].to_numpy(float)
    if f"{prefix}pt_0" in df:
        Pt = df[[f"{prefix}pt_{j}" for j in range(14)]].to_numpy(float)
    else:
        Pt = np.full((len(df), 14), np.nan)
        for b_, grid in V.TGRID.items():
            r = bo == b_
            Pt[np.ix_(r, np.arange(len(grid)))] = df.loc[r, [f"pt{b_}_{j}" for j in range(len(grid))]].to_numpy(float)
    return Pm, Pt


def _K(bo):
    Km = np.tile(np.array(V.MGRID), (len(bo), 1))
    Kt = np.full((len(bo), 14), np.nan)
    for b_, grid in V.TGRID.items():
        r = bo == b_
        Kt[np.ix_(r, np.arange(len(grid)))] = grid
    return Km, Kt


def report():
    import edge as E
    info = pd.read_parquet(PRIV / "scen_info.parquet").set_index("row_id")
    orig = pd.read_parquet(ORIG / "fold_pred_full_ixcal.parquet")
    fixed = pd.read_parquet(PRIV / "fold_pred_full_ixcal.parquet")
    rid = orig.row_id.to_numpy()
    assert (fixed.row_id.to_numpy() == rid).all()
    inf = info.loc[rid]
    bo = inf.best_of.to_numpy()
    ym = (inf.ga - inf.gb).to_numpy(float)
    yt = (inf.ga + inf.gb).to_numpy(float)
    Km, Kt = _K(bo)
    O = _mats(orig, "full_ixcal_", bo)
    Fx = _mats(fixed, "full_ixcal_", bo)
    scen = {}
    for name in ("true", "no_surface", "no_round", "no_best_of", "minimal"):
        sc = pd.read_parquet(PRIV / f"scen_{name}.parquet").set_index("row_id")
        have = np.isin(rid, sc.index.to_numpy())
        Pm, Pt = Fx[0].copy(), Fx[1].copy()
        sub = sc.loc[rid[have]]
        a, b = _mats(sub.reset_index(), "", bo[have])
        Pm[have], Pt[have] = a, b
        scen[name] = (Pm, Pt, have)
    chk = float(np.nanmax(np.abs(scen["true"][0] - Fx[0])))
    rows, draws = [], 0
    stacks = {"m": Stack(O[0], ym, Km), "t": Stack(O[1], yt, Kt)}
    full = {"m": Stack(O[0], ym, Km, band=None), "t": Stack(O[1], yt, Kt, band=None)}
    year = orig.year.to_numpy()
    slam_qf = (inf.qf_fixed & inf.level_fixed.eq("G")).to_numpy()
    # A. base vs base_qf, 2016-2026
    for mk, j in (("m", 0), ("t", 1)):
        for band, st in (("near line (base p 0.1-0.9)", stacks[mk]), ("all thresholds", full[mk])):
            for sl, mask in (("all 2016-2026", None), ("Slam quarter-finals (relabelled)", slam_qf),
                             ("relabelled rows (all QF)", inf.qf_fixed.to_numpy())):
                sel = None if mask is None else mask[st.mi]
                r0 = _score(st, st.take(O[j]), sel=sel)
                r1 = _score(st, st.take(Fx[j]), ref=st.take(O[j]), sel=sel)
                rows.append({"part": "A base vs base_qf", "market": mk, "band": band, "slice": sl,
                             "model": "base (committed full_ixcal)", **r0})
                rows.append({"part": "A base vs base_qf", "market": mk, "band": band, "slice": sl,
                             "model": "base_qf (round-label fix)", **r1})
    # B. info ablations on base_qf, 2016-2026, affected rows only
    for name in ("no_surface", "no_round", "no_best_of", "minimal"):
        Pm, Pt, have = scen[name]
        for mk, P, Pt_ in (("m", Pm, Fx[0]), ("t", Pt, Fx[1])):
            st = stacks[mk]
            sel = have[st.mi]
            r = _score(st, st.take(P), ref=st.take(Pt_), sel=sel)
            rows.append({"part": "B info ablation on base_qf (2016-2026)", "market": mk, "band": "near line",
                         "slice": f"rows the key changes ({name})", "model": f"base_qf {name}", **r})
            if name == "no_round":  # men's Slam qualifying: best of 5 assumed without the round
                sm = (have & (inf.level_main.eq("G") & inf.tour.eq("M")).to_numpy())[st.mi]
                r = _score(st, st.take(P), ref=st.take(Pt_), sel=sm)
                rows.append({"part": "B info ablation on base_qf (2016-2026)", "market": mk, "band": "near line",
                             "slice": "men's Slam qualifying", "model": "base_qf no_round", **r})
    # C. edge layer, untouched test years 2023-01-01 .. 2026-12-15
    js = json.loads((TENNIS / "edge/params_v2.json").read_text())
    fr = pd.read_parquet(ORIG / "edge/frame.parquet").set_index("row_id").loc[rid].reset_index()
    te = (year >= 2023) & (fr.day_ord.to_numpy() <= TEST_END)
    lg_fixed = inf.level_fixed.map(M.LEVEL_GROUP).fillna(1).astype(int).to_numpy()
    lg_main = inf.level_main.map(M.LEVEL_GROUP).fillna(1).astype(int).to_numpy()
    neutral = js["neutral_means_2016_2022"]

    def frame(lg=None, stale=False, keep=(), nosurf=False):
        f = fr.copy()
        if lg is not None:
            f["lg"] = lg
        if stale:
            for c, v in neutral.items():
                if c in keep:
                    continue
                f[f"a_{c}"], f[f"b_{c}"] = v, v
        if nosurf:
            for c in ("sv_dev", "rt_dev"):
                f[f"a_{c}"], f[f"b_{c}"] = 0.0, 0.0
        return f

    fr_orig = frame()
    fr_fix = frame(lg=lg_fixed)
    pipes = {
        "base (committed full_ixcal)": (O, None),
        "base_qf": (Fx, None),
        "v2 (base + frozen edge)": (O, fr_orig),
        "best (base_qf + frozen edge)": (Fx, fr_fix),
        "best, schedule data stale (no fresh results)": (Fx, frame(lg=lg_fixed, stale=True)),
        "best, stale + Rest given (days since last match)": (Fx, frame(lg=lg_fixed, stale=True, keep=("lnrest", "layoff"))),
        "best, no Surface": (scen["no_surface"][:2], frame(lg=lg_fixed, nosurf=True)),
        "best, no Round": (scen["no_round"][:2], frame(lg=np.where(inf.qual.to_numpy(), lg_main, lg_fixed))),
        "best, no Best of": (scen["no_best_of"][:2], fr_fix),
        "best, minimal (no Surface, no Round, stale)": (
            scen["minimal"][:2], frame(lg=np.where(inf.qual.to_numpy(), lg_main, lg_fixed), stale=True, nosurf=True)),
    }
    for mk, j in (("m", 0), ("t", 1)):
        st = stacks[mk]
        tsel = te[st.mi]
        P = {}
        for name, (mats, f) in pipes.items():
            pb = st.take(mats[j])
            P[name] = E.apply_frozen(f, mk, js, st.mi, pb) if f is not None else pb
        ref_best = P["best (base_qf + frozen edge)"]
        for name in pipes:
            ref = P["base (committed full_ixcal)"] if name in ("base_qf", "v2 (base + frozen edge)",
                                                             "best (base_qf + frozen edge)") else ref_best
            if name == "base (committed full_ixcal)":
                ref = None
            r = _score(st, P[name], ref=ref, sel=tsel)
            rows.append({"part": "C edge layer, test years 2023-2026", "market": mk, "band": "near line",
                         "slice": "all", "model": name,
                         "reference": "" if ref is None else ("base" if ref is not ref_best else "best"), **r})
        # paired: best vs v2, and best vs each component
        r = _score(st, P["best (base_qf + frozen edge)"], ref=P["v2 (base + frozen edge)"], sel=tsel)
        rows.append({"part": "C edge layer, test years 2023-2026", "market": mk, "band": "near line",
                     "slice": "all", "model": "best vs v2", "reference": "v2", **r})
        r = _score(st, P["best (base_qf + frozen edge)"], ref=P["base_qf"], sel=tsel)
        rows.append({"part": "C edge layer, test years 2023-2026", "market": mk, "band": "near line",
                     "slice": "all", "model": "best vs base_qf", "reference": "base_qf", **r})
        r = _score(st, P["best, stale + Rest given (days since last match)"],
                   ref=P["best, schedule data stale (no fresh results)"], sel=tsel)
        rows.append({"part": "C edge layer, test years 2023-2026", "market": mk, "band": "near line",
                     "slice": "all", "model": "Rest given vs not, when results are stale", "reference": "stale", **r})
        for g, gname in enumerate(E.GROUPS):
            gs = tsel & (lg_fixed[st.mi] == g)
            r = _score(st, P["best (base_qf + frozen edge)"], ref=P["base (committed full_ixcal)"], sel=gs, B=300)
            rows.append({"part": "C edge layer, test years 2023-2026", "market": mk, "band": "near line",
                         "slice": gname, "model": "best", "reference": "base", **r})
        for yv in (2023, 2024, 2025, 2026):
            ys = tsel & (year[st.mi] == yv)
            r = _score(st, P["best (base_qf + frozen edge)"], ref=P["base (committed full_ixcal)"], sel=ys, B=300)
            rows.append({"part": "C edge layer, test years 2023-2026", "market": mk, "band": "near line",
                         "slice": str(yv), "model": "best", "reference": "base", **r})
    df = pd.DataFrame(rows)
    RES.mkdir(exist_ok=True)
    df[df.part.str.startswith("A")].to_csv(RES / "best_qf_fix.csv", index=False)
    df[~df.part.str.startswith("A")].to_csv(RES / "best_ablation.csv", index=False)
    summ = {"scenario_true_vs_stored_max_abs_diff": chk,
            "relabelled_rows": pd.read_csv(PRIV / "qf_relabelled.csv").to_dict("records"),
            "test_rows_2016_2026": int(len(rid)), "edge_test_rows": int(te.sum())}
    (RES / "best_summary.json").write_text(json.dumps(summ, indent=1))
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(df.drop(columns=["band"]).round(5).to_string())
    print(json.dumps(summ))


# ------------------------------------------------------------------------------------------------ live fit
def final():
    """Live stage-2/3 fit with the fixed round labels: same rows, seed and code as ../validate.py final(). The rating
    snapshots and surfaces.csv are NOT rebuilt: stage-1 does not depend on the label (checked by shadow())."""
    import stage3 as S3
    t = load_table_fixed()
    X = np.load(ORIG / "features.npy")
    F, meta, fmt = V.meta_of(t, X)
    G = S2.grids()
    usable = V.usable_rows(t)
    live_o = date.fromisoformat(V.LIVE_DATE).toordinal()
    tr_ = np.flatnonzero(usable & (t.known_ord.to_numpy() <= live_o)
                         & (t.day_ord.to_numpy() >= date(2023, 12, 15).toordinal()))
    rng = np.random.default_rng(20261215)
    if len(tr_) > 60000:
        tr_ = np.sort(rng.choice(tr_, 60000, replace=False))
    name = "full_ix"
    mdl = S2.Stage2(**V.VARIANTS[name]).fit(V.fit_data(S2.Stage2(**V.VARIANTS[name]), F, meta, fmt, t, tr_, G))
    s3 = V.fit_stage3(mdl, F, meta, fmt, t, tr_, S3.PartGrids())
    old = json.loads((TENNIS / "params.json").read_text())
    P = {"sport": "tennis", "built": "2026-12-18", "model": "best = full_ixcal with the round-label fix + frozen v2",
         "data_through": V.LIVE_DATE, "variant_name": name, "names": mdl.names(),
         "theta": [float(x) for x in mdl.theta], "fit_info": mdl.fit_info, "n_train": int(len(tr_)),
         "stage3": s3.to_json(), "label_fix": "round 'QF' is a quarter-final, not qualifying (data.py level_label)",
         "theta_max_abs_change_vs_committed": float(np.max(np.abs(np.array(old["theta"]) - mdl.theta))),
         "snapshots_and_surfaces": "../params.json, ../state_*.csv.gz and ../surfaces.csv (unchanged by the fix)"}
    (HERE / "params_best.json").write_text(json.dumps(P, indent=1))
    print("final", mdl.fit_info, P["theta_max_abs_change_vs_committed"])


# ------------------------------------------------------------------------------------------------ consistency
def consistency(n=400, seed=3):
    """predict_best's own per-request code (exact chain + stage 3, then predict_v2.corrected) against the vectorised
    walk-forward pipeline scored above, on random 2023-2026 test matches with each year's fold parameters."""
    import edge as E
    import predict_best as PB
    import predict_v2 as P2
    t = load_table_fixed().set_index("row_id")
    X = np.load(ORIG / "features.npy")
    pos = pd.Series(np.arange(len(t)), index=t.index)
    fixed = pd.read_parquet(PRIV / "fold_pred_full_ixcal.parquet")
    fr = pd.read_parquet(ORIG / "edge/frame.parquet").set_index("row_id")
    js = json.loads((TENNIS / "edge/params_v2.json").read_text())
    rng = np.random.default_rng(seed)
    cand = fixed[(fixed.year >= 2023)].row_id.to_numpy()
    pick = rng.choice(cand, n, replace=False)
    rows = []
    for rid in pick:
        r = t.loc[rid]
        year = int(fixed.loc[fixed.row_id == rid, "year"].iloc[0])
        fpar = pd.read_csv(PRIV / "fold_params_full_ix.csv")
        mdl = S2.Stage2(**V.VARIANTS["full_ix"])
        theta = fpar[(fpar.variant == "full_ix") & (fpar.year == year)][mdl.names()].to_numpy(float)[0]
        s3j = [x for x in json.loads((PRIV / "stage3_params_full_ixcal.json").read_text()) if x["year"] == year][0]
        s3j = {k[2:]: v for k, v in s3j.items() if k.startswith("bo")}
        feats = dict(zip(M.FEATURES, X[pos[rid]]))
        info = {"tour": r.tour, "level": r.level, "surface": r.surface, "best_of": int(r.best_of), "tb_at": int(r.tb_at)}
        joint, _, _ = PB.joint_from_features(feats, info, theta, s3j)
        g = np.arange(joint.shape[0])
        mg = g[:, None] - g[None, :]
        fx = fixed[fixed.row_id == rid].iloc[0]
        f1 = fr.loc[[rid]].assign(lg=M.LEVEL_GROUP.get(r.level, 1)).reset_index()
        fa = {c: float(f1[f"a_{c}"].iloc[0]) for c in js["sched"]}
        fb = {c: float(f1[f"b_{c}"].iloc[0]) for c in js["sched"]}
        for k in (-2.5, 0.5, 2.5):
            p_exact = float(joint[mg > k].sum())
            p_grid = float(fx[f"full_ixcal_pm_{k}"])
            q_req = P2.corrected(p_exact, "m", fa, fb, M.LEVEL_GROUP.get(r.level, 1), js)
            q_vec = float(E.apply_frozen(f1, "m", js, np.array([0]), np.array([p_exact]))[0])
            rows.append({"row_id": rid, "k": k, "p_exact": p_exact, "p_grid": p_grid, "v2_request_code": q_req,
                         "v2_validated_code": q_vec})
    d = pd.DataFrame(rows)
    out = {"matches": int(n), "entries": len(d),
           "base_mean_abs_diff_exact_vs_grid": float((d.p_exact - d.p_grid).abs().mean()),
           "base_max_abs_diff_exact_vs_grid": float((d.p_exact - d.p_grid).abs().max()),
           "v2_max_abs_diff_request_vs_validated": float((d.v2_request_code - d.v2_validated_code).abs().max())}
    js_out = json.loads((RES / "best_summary.json").read_text()) if (RES / "best_summary.json").exists() else {}
    js_out["consistency_predict_best_vs_validated_pipeline"] = out
    (RES / "best_summary.json").write_text(json.dumps(js_out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    {"qf": qf, "shadow": shadow, "ablate": ablate, "report": report, "final": final, "consistency": consistency}.get(cmd, lambda: print(__doc__))()
