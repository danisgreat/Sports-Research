"""Walk-forward validation, model search, calibration, Monte Carlo and the book-line test for tennis.

Run order (private outputs in ~/sports_private_data/model_boost_2026_12_17/tennis/):
  python3 -I data.py                 # training table
  python3 -I validate.py features    # stage-1 online features (strictly chronological)
  python3 -I validate.py folds full,full_ix     # yearly stage-2 fits 2016-2026, test-year predictions per variant
  python3 -I validate.py calfolds full_ix       # stage-3 number-of-sets recalibration on top (variant full_ixcal)
  python3 -I validate.py baseline    # the repository's current approach on a sample of the same games
  python3 -I validate.py metrics     # results/*.csv and results/winner.json (selection rule in metrics())
  python3 -I validate.py paired      # paired game-level bootstrap, winner vs current approach
  python3 -I validate.py final       # final fit + committed params/state (params.json, state_*.csv.gz)
  python3 -I validate.py booklines   # book-line test + bootstrap (needs BOOK_LINES.csv)
  python3 -I validate.py simulate 250  # Monte Carlo draws -> results/simulation.json
"""
from __future__ import annotations

import gzip
import hashlib
import json
import math
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model as M  # noqa: E402
import stage2 as S2  # noqa: E402

PRIVATE = Path.home() / "sports_private_data/model_boost_2026_12_17/tennis"
RESULTS = HERE / "results"
TEST_YEARS = list(range(2016, 2027))
MGRID = [k + 0.5 for k in range(-7, 7)]  # P(games A - games B > k)
TGRID = {3: [k + 0.5 for k in range(17, 27)], 5: [k + 0.5 for k in range(31, 45)]}
TUNED = json.loads((HERE / "elo_params.json").read_text()) if (HERE / "elo_params.json").exists() else {}
GROUP_NAME = {0: "ITF/UTR", 1: "Challenger/125", 2: "Tour", 3: "Slam main"}

VARIANTS = {
    "elo_only": dict(use_diff=["elo_diff"], use_sum=["gps_sum"], sigma=True),
    "elo_gelo": dict(use_diff=["elo_diff", "gelo_diff"], use_sum=["gps_sum", "tbr_sum"], sigma=True),
    "full": dict(use_diff=["elo_diff", "gelo_diff", "sr_diff", "elo_all_diff"],
                 use_sum=["sr_sum", "gps_sum", "tbr_sum"], sigma=True),
    "full_nosigma": dict(use_diff=["elo_diff", "gelo_diff", "sr_diff", "elo_all_diff"],
                         use_sum=["sr_sum", "gps_sum", "tbr_sum"], sigma=False),
    # tour and level interactions: the rating-gap -> serve-point mapping may differ for women, ITF and Slams
    "full_ix": dict(use_diff=["elo_diff", "gelo_diff", "sr_diff", "elo_all_diff", "elo_diff_W", "gelo_diff_W",
                              "elo_diff_lg0", "gelo_diff_lg0", "elo_diff_lg3"],
                    use_sum=["sr_sum", "gps_sum", "tbr_sum", "gps_sum_W", "tbr_sum_W"], sigma=True),
}
add_interactions = S2.add_interactions


MTB_LEVEL_EXEMPT = ["G", "GQ", "D", "O"]  # advantage deciding sets exist there, so a 10-8 decider is a real set


def mtb_flags(t):
    """Rows whose deciding 'set' is a 10-point match tiebreak, and every row of an event that used that format.

    From 2019 to 2024 many women's ITF events (and a few others) played a match tiebreak instead of a third set. Those
    deciders fail the completed-set check, so keeping the event's two-set matches would bias the fit towards
    straight sets; the whole event is left out of stage-2/3 fits and of the evaluation (ratings still use its
    completed two-set results)."""
    def last_max(s):
        p = str(s).split()
        if len(p) < 3:
            return 0
        try:
            return max(map(int, p[-1].split("-")))
        except ValueError:
            return 0
    lm = t.sets_str.map(last_max)
    mtb = t.status.eq("MTB") | ((lm >= 10) & ~t.level.isin(MTB_LEVEL_EXEMPT) & t.best_of.eq(3))
    event = mtb.groupby(t.mtid).transform("any")
    # Women's ITF 2019-2022: the match-tiebreak format was in wide use (135k rows in flagged events) and the
    # remaining events still show 17-21% deciding sets against 27-28% in every other year, so the format of the
    # whole circuit-year is uncertain: left out by rule (tour, level, year), not by outcome.
    year = pd.to_datetime(t.tdate).dt.year
    event = event | (t.tour.eq("W") & t.level.eq("ITF") & year.between(2019, 2022))
    return mtb, event


def load_table():
    t = pd.read_parquet(PRIVATE / "table.parquet")
    stale_rounds = t["round"].eq("QF") & t.level.isin(["GQ", "TQ", "CHQ", "W125Q"])
    if stale_rounds.any() or (pd.to_datetime(t.known) > LIVE_DATE).any():
        raise ValueError("Legacy tennis table: rebuild data and features before fitting.")
    t["mtb"], t["mtb_event"] = mtb_flags(t)
    return M.prepare(t)


def usable_rows(t):
    return (t.complete.to_numpy() & ~t.winner_conflict.fillna(False).to_numpy().astype(bool)
            & ~t.mtb_event.to_numpy().astype(bool))


def features(t=None):
    t = load_table() if t is None else t
    t0 = time.time()
    X, _ = M.run_online(t, TUNED)
    np.save(PRIVATE / "features.npy", X)
    t[["row_id"]].to_parquet(PRIVATE / "features_rows.parquet")
    print("features", X.shape, round(time.time() - t0, 1), "s")


def meta_of(t, X):
    F = {k: X[:, i] for i, k in enumerate(M.FEATURES)}
    tour = (t.tour.to_numpy() == "W").astype(int)
    surf = t.surface.map(M.SURF).fillna(4).astype(int).to_numpy()
    lg = t.level.map(M.LEVEL_GROUP).fillna(1).astype(int).to_numpy()
    nmin = np.minimum(np.expm1(F["ln_n_a"]), np.expm1(F["ln_n_b"]))
    meta = {"tour": tour, "surf": surf, "lg": lg, "nmin": nmin}
    add_interactions(F, meta)
    fmt = list(zip(t.best_of.to_numpy(), t.tb_at.to_numpy()))
    return F, meta, np.array([S2.FORMATS.index((b, tb)) if (b, tb) in S2.FORMATS else 0 for b, tb in fmt])


def sub(F, meta, ix):
    return {k: v[ix] for k, v in F.items()}, {k: v[ix] for k, v in meta.items()}


def fit_data(model, F, meta, fmt, t, ix, G):
    data = {}
    for f in np.unique(fmt[ix]):
        jx = ix[fmt[ix] == f]
        Fj, mj = sub(F, meta, jx)
        Xd, Xs, inexp = model.design(Fj, mj)
        ga = t.ga.to_numpy()[jx].astype(np.int64)
        gb = t.gb.to_numpy()[jx].astype(np.int64)
        g = G[S2.FORMATS[f]]
        okk = np.flatnonzero((ga < g.shape[0]) & (gb < g.shape[0]))
        okk = okk[np.lexsort((gb[okk], ga[okk]))]  # rows with one score read one grid slab (cache-friendly)
        data[f] = (Xd[okk], Xs[okk], inexp[okk], ga[okk], gb[okk], g)
    return data


def predict_rows(model, F, meta, fmt, ix, MARG):
    """Return margin cdf-exceedance P(margin>k) for MGRID, total exceedance for TGRID, means."""
    out = {"pm": np.zeros((len(ix), len(MGRID))), "pt": np.full((len(ix), max(len(v) for v in TGRID.values())), np.nan),
           "mu_m": np.zeros(len(ix)), "mu_t": np.zeros(len(ix)), "pwin": np.zeros(len(ix))}
    for f in np.unique(fmt[ix]):
        sel = np.flatnonzero(fmt[ix] == f)
        jx = ix[sel]
        Fj, mj = sub(F, meta, jx)
        Xd, Xs, inexp = model.design(Fj, mj)
        pa, pb, W = model.node_probs(Xd, Xs, inexp)
        off, Mp, Tp = MARG[S2.FORMATS[f]]
        pmf_m = S2.interp_pmf(pa, pb, W, Mp)
        pmf_t = S2.interp_pmf(pa, pb, W, Tp)
        vals_m = np.arange(pmf_m.shape[1]) - off
        vals_t = np.arange(pmf_t.shape[1])
        out["mu_m"][sel] = pmf_m @ vals_m
        out["mu_t"][sel] = pmf_t @ vals_t
        out["pm"][sel] = np.stack([pmf_m[:, vals_m > k].sum(axis=1) for k in MGRID], axis=1)
        bo = S2.FORMATS[f][0]
        out["pt"][sel, :len(TGRID[bo])] = np.stack([pmf_t[:, vals_t > k].sum(axis=1) for k in TGRID[bo]], axis=1)
    return out


def folds():
    t = load_table()
    X = np.load(PRIVATE / "features.npy")
    F, meta, fmt = meta_of(t, X)
    G = S2.grids()
    MARG = {k: S2.marginals(v) for k, v in G.items()}
    usable = usable_rows(t)
    day, known = t.day_ord.to_numpy(), t.known_ord.to_numpy()
    tdate = pd.to_datetime(t.tdate)
    in_window = (tdate >= "2011-12-16").to_numpy() & (pd.to_datetime(t.day) <= "2026-12-15").to_numpy()
    rng = np.random.default_rng(20261217)
    rows, params = [], []
    only = sys.argv[2].split(",") if len(sys.argv) > 2 else list(VARIANTS)
    for year in TEST_YEARS:
        start = date(year, 1, 1).toordinal()
        end = date(year + 1, 1, 1).toordinal()
        tr = np.flatnonzero(usable & (known <= start) & (day >= date(year - 3, 1, 1).toordinal()))
        if len(tr) > 60000:  # ~22 parameters: 60k matches from the last three years is plenty
            tr = np.sort(rng.choice(tr, 60000, replace=False))
        te = np.flatnonzero(usable & in_window & (day >= start) & (day < end))
        res = {"row_id": t.row_id.to_numpy()[te], "year": year}
        for name in only:
            mdl = S2.Stage2(**VARIANTS[name])
            t0 = time.time()
            mdl.fit(fit_data(mdl, F, meta, fmt, t, tr, G))
            pr = predict_rows(mdl, F, meta, fmt, te, MARG)
            params.append({"year": year, "variant": name, **mdl.fit_info, "n_train": len(tr),
                           **dict(zip(mdl.names(), np.round(mdl.theta, 5)))})
            for j, k in enumerate(MGRID):
                res[f"{name}_pm_{k}"] = pr["pm"][:, j]
            for j in range(pr["pt"].shape[1]):
                res[f"{name}_pt_{j}"] = pr["pt"][:, j]
            res[f"{name}_mu_m"], res[f"{name}_mu_t"] = pr["mu_m"], pr["mu_t"]
            print(year, name, len(tr), len(te), mdl.fit_info, round(time.time() - t0, 1), "s", flush=True)
        rows.append(pd.DataFrame(res))
    out = pd.concat(rows, ignore_index=True)
    tag = "_".join(only) if len(only) < len(VARIANTS) else "all"
    out.to_parquet(PRIVATE / f"fold_pred_{tag}.parquet")
    pd.DataFrame(params).to_csv(RESULTS / f"fold_params_{tag}.csv", index=False)


def baseline():
    import baseline as B
    t = load_table()
    rng = np.random.default_rng(7)
    fp = pd.read_parquet(sorted(PRIVATE.glob("fold_pred_*.parquet"))[0], columns=["row_id", "year"])
    ids = []
    for y, g in fp.groupby("year"):
        ids.append(rng.choice(g.row_id.to_numpy(), min(1000, len(g)), replace=False))
    ids = np.concatenate(ids)
    out, allpred = B.run(t, ids, TEST_YEARS, MGRID, TGRID)
    out.to_parquet(PRIVATE / "baseline_pred.parquet")
    allpred.to_parquet(PRIVATE / "baseline_ridge_all.parquet")


# ---------------------------------------------------------------- metrics
def _ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)


def score_block(df, prefix, ym, yt, bo, point_m=None, point_t=None):
    """Margin/total MAE/RMSE, and log loss / Brier averaged over the threshold grids."""
    mu_m = df[f"{prefix}_mu_m"].to_numpy() if point_m is None else point_m
    mu_t = df[f"{prefix}_mu_t"].to_numpy() if point_t is None else point_t
    out = {"n": len(df), "margin_mae": np.mean(np.abs(mu_m - ym)), "margin_rmse": np.sqrt(np.mean((mu_m - ym) ** 2)),
           "total_mae": np.mean(np.abs(mu_t - yt)), "total_rmse": np.sqrt(np.mean((mu_t - yt) ** 2))}
    lm, bm = [], []
    for k in MGRID:
        p = df[f"{prefix}_pm_{k}"].to_numpy()
        y = (ym > k).astype(float)
        lm.append(_ll(p, y))
        bm.append((p - y) ** 2)
    out["margin_logloss"] = float(np.mean(lm))
    out["margin_brier"] = float(np.mean(bm))
    lt, bt = [], []
    for b, grid in TGRID.items():
        sel = bo == b
        if not sel.any():
            continue
        for j, k in enumerate(grid):
            p = df[f"{prefix}_pt_{j}"].to_numpy()[sel]
            y = (yt[sel] > k).astype(float)
            lt.append(_ll(p, y))
            bt.append((p - y) ** 2)
    out["total_logloss"] = float(np.mean(np.concatenate(lt)))
    out["total_brier"] = float(np.mean(np.concatenate(bt)))
    return out


def consensus(df, prefixes, ym, yt, bo):
    """Probability at one half-integer line per match (nearest to the average of the models' expected values),
    the closest analogue of a book line; identical lines for every model."""
    km = np.round(np.mean([df[f"{p}_mu_m"] for p in prefixes], axis=0) - 0.5) + 0.5
    kt = np.round(np.mean([df[f"{p}_mu_t"] for p in prefixes], axis=0) - 0.5) + 0.5
    res = {}
    for p in prefixes:
        pm = np.array([np.interp(k, MGRID, row) for k, row in zip(km, df[[f"{p}_pm_{x}" for x in MGRID]].to_numpy())])
        pt = np.empty(len(df))
        for b, grid in TGRID.items():
            sel = np.flatnonzero(bo == b)
            cols = df[[f"{p}_pt_{j}" for j in range(len(grid))]].to_numpy()[sel]
            pt[sel] = [np.interp(k, grid, row) for k, row in zip(kt[sel], cols)]
        ymk, ytk = (ym > km).astype(float), (yt > kt).astype(float)
        res[p] = {"line_margin_logloss": float(np.mean(_ll(pm, ymk))), "line_margin_brier": float(np.mean((pm - ymk) ** 2)),
                  "line_total_logloss": float(np.mean(_ll(pt, ytk))), "line_total_brier": float(np.mean((pt - ytk) ** 2)),
                  "line_margin_hit": float(np.mean((pm > 0.5) == (ymk == 1))),
                  "line_total_hit": float(np.mean((pt > 0.5) == (ytk == 1)))}
    return res


def metrics():
    t = load_table()
    preds = [pd.read_parquet(p) for p in sorted(PRIVATE.glob("fold_pred_*.parquet"))]
    fp = preds[0]
    for p in preds[1:]:
        fp = fp.merge(p.drop(columns=["year"]), on="row_id")
    variants = sorted({c.rsplit("_mu_m", 1)[0] for c in fp.columns if c.endswith("_mu_m")})
    keep = set(t.row_id[usable_rows(t)])
    fp = fp[fp.row_id.isin(keep)].reset_index(drop=True)
    info = t.set_index("row_id").loc[fp.row_id, ["ga", "gb", "best_of", "level", "tour"]].reset_index()
    fp = fp.merge(info, on="row_id")
    ym, yt, bo = (fp.ga - fp.gb).to_numpy(float), (fp.ga + fp.gb).to_numpy(float), fp.best_of.to_numpy()
    fp["lgname"] = fp.level.map(M.LEVEL_GROUP).map(GROUP_NAME)
    rows = []
    for v in variants:
        rows.append({"variant": v, "slice": "all", **score_block(fp, v, ym, yt, bo)})
        for y, ix in fp.groupby("year").indices.items():
            rows.append({"variant": v, "slice": f"year {y}", **score_block(fp.iloc[ix], v, ym[ix], yt[ix], bo[ix])})
        for (tr, lg), ix in fp.groupby(["tour", "lgname"]).indices.items():
            rows.append({"variant": v, "slice": f"{tr} {lg}", **score_block(fp.iloc[ix], v, ym[ix], yt[ix], bo[ix])})
    allm = pd.DataFrame(rows)
    allm.to_csv(RESULTS / "walkforward_all_games.csv", index=False)
    # winner rule (fixed before the book-line test): lowest mean of margin and total log loss over all held-out games
    a = allm[allm.slice == "all"].assign(score=lambda x: (x.margin_logloss + x.total_logloss) / 2)
    w = a.sort_values("score").iloc[0]
    (RESULTS / "winner.json").write_text(json.dumps(
        {"variant": w.variant, "rule": "lowest mean of margin and total log loss (threshold grids), all held-out "
         "games 2016-2026", "score": float(w.score), "table": a[["variant", "score"]].round(5).values.tolist()},
        indent=1))
    # same games as the current approach (baseline sample)
    bp = PRIVATE / "baseline_pred.parquet"
    if bp.exists():
        b = pd.read_parquet(bp)
        s = fp.merge(b, on="row_id")
        s = s.rename(columns={f"b_pm_{k}": f"base_pm_{k}" for k in MGRID})
        s = s.rename(columns={f"b_pt_{j}": f"base_pt_{j}" for j in range(20)})
        s["base_mu_m"], s["base_mu_t"] = s.b_pred_u, s.b_pred_v
        yms, yts, bos = (s.ga - s.gb).to_numpy(float), (s.ga + s.gb).to_numpy(float), s.best_of.to_numpy()
        rows = []
        for v in variants + ["base"]:
            rows.append({"variant": v, "slice": "all", **score_block(s, v, yms, yts, bos)})
            for y, ix in s.groupby("year").indices.items():
                rows.append({"variant": v, "slice": f"year {y}", **score_block(s.iloc[ix], v, yms[ix], yts[ix], bos[ix])})
        same = pd.DataFrame(rows)
        cons = consensus(s, variants + ["base"], yms, yts, bos)
        for v, d in cons.items():
            for k, val in d.items():
                same.loc[(same.variant == v) & (same.slice == "all"), k] = val
        same.to_csv(RESULTS / "walkforward_vs_current.csv", index=False)
        s.to_parquet(PRIVATE / "same_games.parquet")
    # calibration of the winner on all games: deciles of p pooled over the grids
    best = json.loads((RESULTS / "winner.json").read_text())["variant"] if (RESULTS / "winner.json").exists() else variants[0]
    cal = []
    for fam in ("margin", "total"):
        ps, ys = [], []
        if fam == "margin":
            for k in MGRID:
                ps.append(fp[f"{best}_pm_{k}"].to_numpy())
                ys.append((ym > k).astype(float))
        else:
            for b2, grid in TGRID.items():
                sel = bo == b2
                for j, k in enumerate(grid):
                    ps.append(fp[f"{best}_pt_{j}"].to_numpy()[sel])
                    ys.append((yt[sel] > k).astype(float))
        p, y = np.concatenate(ps), np.concatenate(ys)
        # only thresholds near the middle matter for book lines: keep 0.2 < p < 0.8 as a second table
        for name, mask in (("all", np.ones(len(p), bool)), ("0.2-0.8", (p > 0.2) & (p < 0.8))):
            pp, yy = p[mask], y[mask]
            edges = np.quantile(pp, np.linspace(0, 1, 11))
            idx = np.clip(np.searchsorted(edges, pp, side="right") - 1, 0, 9)
            for d in range(10):
                m = idx == d
                cal.append({"variant": best, "family": fam, "range": name, "decile": d + 1, "n": int(m.sum()),
                            "mean_p": float(pp[m].mean()), "observed": float(yy[m].mean())})
    pd.DataFrame(cal).to_csv(RESULTS / "calibration.csv", index=False)
    print(allm[allm.slice == "all"].to_string())
    if bp.exists():
        print(same[same.slice == "all"].to_string())


# ---------------------------------------------------------------- final fit, snapshots, committed files
SNAP_DATES = ["2026-01-01", "2026-07-01", "2026-09-01", "2026-10-01", "2026-11-01", "2026-12-01"]
LIVE_DATE = "2026-12-15"


def write_state(df, path):
    df = df.copy()
    for c in ["elo", "gelo", "e0", "e1", "e2", "e3", "g0", "g1", "g2", "g3"]:
        df[c] = df[c].astype(float).round(1)
    for c in ["sv", "rt", "gps", "tbr"]:
        df[c] = df[c].round(4)
    buf = df.to_csv(index=False).encode()
    with gzip.GzipFile(filename="", mode="wb", fileobj=open(path, "wb"), mtime=0) as fp:
        fp.write(buf)


def winner_variant():
    w = RESULTS / "winner.json"
    return json.loads(w.read_text())["variant"] if w.exists() else "full"


def final():
    t = load_table()
    import model as MM
    snaps_meta = []
    ords = [date.fromisoformat(d).toordinal() for d in SNAP_DATES]
    _, _, snaps = MM.run_online(t, TUNED, checkpoints=ords)
    for d, o in zip(SNAP_DATES, ords):
        df, ctx = snaps[o]
        f = f"state_{d}.csv.gz"
        write_state(df, HERE / f)
        snaps_meta.append({"date": d, "file": f, "live": False, "ctx": ctx, "players": len(df),
                           "rule": "results known on or before the date (tournament-dated rows +21 days)"})
    live_o = date.fromisoformat(LIVE_DATE).toordinal()
    t2 = t[(t.day_ord <= live_o) & (t.known_ord <= live_o)].copy()
    _, _, snaps2 = MM.run_online(t2, TUNED, checkpoints=[live_o])
    df, ctx = snaps2[live_o]
    write_state(df, HERE / f"state_{LIVE_DATE}_live.csv.gz")
    snaps_meta.append({"date": LIVE_DATE, "file": f"state_{LIVE_DATE}_live.csv.gz", "live": True, "ctx": ctx,
                       "players": len(df), "rule": "results known on or before the date (tournament-dated rows +21 days)", "strict_known": True})
    # surfaces: tournament-name tokens -> surface of the latest tournament using that token
    # surfaces and levels: tournament-name tokens -> surface and main-draw level of the latest tournament using it
    s = t[t.surface.ne("")].assign(base=t.level.str.replace("Q", "", regex=False))
    s = s[["tour", "tourney_name", "surface", "year", "base"]].drop_duplicates()
    import resolve as RS
    rows = {}
    for tr, nm, sf, yr, lv in s.sort_values("year").itertuples(index=False):
        for w in RS.tokens(nm):
            if w in RS.GENERIC or w.isdigit() or len(w) <= 2:
                continue
            rows[(tr, w)] = (sf, int(yr), lv)
    pd.DataFrame([(k[0], k[1], v[0], v[1], v[2]) for k, v in rows.items()],
                 columns=["tour", "token", "surface", "last_year", "level"]).to_csv(HERE / "surfaces.csv", index=False)
    # stage 2 on the last three years of strictly known rows
    X = np.load(PRIVATE / "features.npy")
    F, meta, fmt = meta_of(t, X)
    G = S2.grids()
    usable = usable_rows(t)
    tr_ = np.flatnonzero(usable & (t.known_ord.to_numpy() <= live_o)
                         & (t.day_ord.to_numpy() >= date(2023, 12, 15).toordinal()))
    rng = np.random.default_rng(20261215)
    if len(tr_) > 60000:
        tr_ = np.sort(rng.choice(tr_, 60000, replace=False))
    wv = winner_variant()
    name = wv.replace("cal", "") if wv.endswith("cal") else wv
    mdl = S2.Stage2(**VARIANTS[name]).fit(fit_data(S2.Stage2(**VARIANTS[name]), F, meta, fmt, t, tr_, G))
    s3 = None
    if wv.endswith("cal"):
        import stage3 as S3
        s3 = fit_stage3(mdl, F, meta, fmt, t, tr_, S3.PartGrids())
    P = {"sport": "tennis", "built": "2026-12-17", "data_through": LIVE_DATE, "variant_name": name,
         "variant": VARIANTS[name], "names": mdl.names(), "theta": [float(x) for x in mdl.theta],
         "fit_info": mdl.fit_info, "n_train": int(len(tr_)), "elo": TUNED, "snapshots": snaps_meta,
         "stage3": s3.to_json() if s3 is not None else None, "winner": wv,
         "endpoint": "completed match games (tiebreak = one game); retirements and walkovers excluded",
         "sources": "Jeff Sackmann / Tennis Abstract (CC BY-NC-SA 4.0), TennisMyLife, ESPN scoreboards, Wikipedia "
                    "draws (CC BY-SA 4.0); only derived ratings are committed"}
    (HERE / "params.json").write_text(json.dumps(P, indent=1))
    print("final", name, mdl.fit_info, [(m["file"], m["players"]) for m in snaps_meta])


# ---------------------------------------------------------------- book-line test
BOOK = Path("/tmp/claude-0/s/040641852826/scratchpad/book_lines/BOOK_LINES.csv")
BOOK_COLS = ["card_id", "date", "sport", "competition", "home", "away", "family", "side", "line", "result",
             "side_team", "date_basis", "synthetic_side", "game_key"]
UPPER_BOUND_DAYS = 16  # REPORTING_DATE_UPPER_BOUND rows: the match was on `date` or up to 16 days earlier (tennis)


def stage_models(wv):
    """(stage-2 model, stage-3 calibrator or None) as fitted for test year 2026 (data known by 1 Jan 2026)."""
    return stage_models_year(wv, 2026)


def booklines():
    """Final exam on the owner's logged lines. Nothing here is fitted or selected: the winner was fixed beforehand by
    walk-forward metrics; stage-2/3 parameters are the 2026 fold (fitted on data known by 1 Jan 2026) and ratings are
    updated online with results known before the match day."""
    import resolve as RS
    import stage3 as S3
    b = pd.read_csv(BOOK)
    missing = [c for c in BOOK_COLS if c not in b.columns]
    if missing:
        raise ValueError(f"BOOK_LINES.csv lacks {missing}")
    b = b[b.sport.eq("Tennis")].copy()
    t = load_table()
    cards = b.drop_duplicates("card_id")[["card_id", "date", "competition", "home", "away", "date_basis",
                                          "game_key"]].reset_index(drop=True)
    keys = np.concatenate([(t.tour + "|" + t.pa).to_numpy(), (t.tour + "|" + t.pb).to_numpy()])
    days = np.concatenate([t.day_ord.to_numpy(), t.day_ord.to_numpy()])
    order = np.lexsort((days, keys))
    ks, ds = keys[order], days[order]
    cut = np.flatnonzero(np.r_[True, ks[1:] != ks[:-1], True])
    dmap = {ks[a]: ds[a:b] for a, b in zip(cut[:-1], cut[1:])}
    by_tok = {}
    for k in dmap:
        for w in k.split("|")[1].split():
            by_tok.setdefault(w, []).append(k)

    class Before:  # identity index: players seen in rows played before the card date (identity only)
        def __init__(self, d0):
            self.d0 = d0

        def __contains__(self, k):
            return k in dmap and dmap[k][0] < self.d0

        def __getitem__(self, k):
            dd = dmap[k]
            return (k, int(dd[np.searchsorted(dd, self.d0) - 1]))

    virt, info = [], []
    for c in cards.itertuples(index=False):
        d0 = date.fromisoformat(c.date).toordinal()
        upper = c.date_basis == "REPORTING_DATE_UPPER_BOUND"
        idx = Before(d0 - (UPPER_BOUND_DAYS if upper else 0))
        comp = RS.competition(c.competition)
        tours = [comp["tour"]] if comp["tour"] else ["M", "W"]
        best = None
        for tr in tours:
            kk = [RS.resolve_player(n, idx, by_tok, tr) for n in (c.home, c.away)]
            nf = sum(k is not None for k, _ in kk)
            if best is None or nf > best[0]:
                best = (nf, tr, kk)
        _, tour, kk = best
        level, surface = comp["level"], comp["surface"]
        bo = RS.best_of(tour, level)
        ka = kk[0][0].split("|")[1] if kk[0][0] else None
        kb = kk[1][0].split("|")[1] if kk[1][0] else None
        how = comp["surface_basis"]
        # the game itself in the results table (same pairing, inside the date window) gives its true day,
        # surface and format; its own result is never used (known after the evaluation day)
        lo = d0 - (UPPER_BOUND_DAYS if upper else 4)
        day_eval, day_basis = (d0 - UPPER_BOUND_DAYS, "upper-bound date minus 16 days") if upper else \
            (d0 - 1, "card date minus 1 day")
        matched = ""
        if ka and kb:
            m = t[(t.tour == tour) & (((t.pa == ka) & (t.pb == kb)) | ((t.pa == kb) & (t.pb == ka)))
                  & (t.day_ord >= lo - 7) & (t.day_ord <= d0 + 1)]
            if len(m):
                r = m.iloc[-1]
                surface = r.surface or surface
                how = "results table (same pairing)"
                bo = int(r.best_of)
                level = r.level if r.level else level
                if r.date_kind == "MATCH":
                    day_eval, day_basis = int(r.day_ord), "true match date (results table)"
                else:
                    day_eval = min(int(pd.Timestamp(r.tdate).toordinal()), day_eval)
                    day_basis = "tournament start of the matched result (results table)"
                matched = f"{r.source} {r.tourney_name} {r['round']} {r.sets_str}"
        info.append({"card_id": c.card_id, "tour": tour, "level": level, "surface": surface, "surface_basis": how,
                     "best_of": bo, "key_home": kk[0][0], "basis_home": kk[0][1], "key_away": kk[1][0],
                     "basis_away": kk[1][1], "eval_day": date.fromordinal(day_eval).isoformat(),
                     "eval_day_basis": day_basis, "matched_result": matched})
        virt.append({"tour": tour, "level": level, "surface": surface or "", "pa": ka or f"__unknown_{c.card_id}_h",
                     "pb": kb or f"__unknown_{c.card_id}_a", "day": pd.Timestamp(date.fromordinal(day_eval)),
                     "known": pd.Timestamp(c.date) + pd.Timedelta(days=36500), "complete": False,
                     "winner_conflict": False, "a_won": 0, "ga": 0, "gb": 0, "nsets": 0, "n_tb": 0,
                     "row_id": 10_000_000 + len(virt), "tdate": pd.Timestamp(c.date)})
    info = pd.DataFrame(info)
    tv = pd.concat([pd.read_parquet(PRIVATE / "table.parquet"), pd.DataFrame(virt)], ignore_index=True)
    tv = M.prepare(tv)
    X, _ = M.run_online(tv, TUNED)
    vx = tv.row_id.to_numpy() >= 10_000_000
    Fv = pd.DataFrame(X[vx], columns=M.FEATURES)
    Fv["row_id"] = tv.row_id.to_numpy()[vx]
    Fv = Fv.sort_values("row_id").reset_index(drop=True)
    out = []
    wv = winner_variant()
    for name in dict.fromkeys([wv, wv[:-3] if wv.endswith("cal") else wv]):
        mdl, s3 = stage_models(name)
        for i, c in enumerate(cards.itertuples(index=False)):
            inf = info.iloc[i]
            F = {k: np.array([Fv.at[i, k]]) for k in M.FEATURES}
            meta = {"tour": np.array([1 if inf.tour == "W" else 0]), "surf": np.array([M.SURF.get(inf.surface, 4)]),
                    "lg": np.array([M.LEVEL_GROUP.get(inf.level, 1)]),
                    "nmin": np.array([min(np.expm1(Fv.at[i, "ln_n_a"]), np.expm1(Fv.at[i, "ln_n_b"]))])}
            S2.add_interactions(F, meta)
            Xd, Xs, inexp = mdl.design(F, meta)
            pa, pb, W = mdl.node_probs(Xd, Xs, inexp)
            J, JA = S3.calibrated_joint(pa[0], pb[0], W, int(inf.best_of), 6, s3, S3.group_of(meta)[0])
            g = np.arange(J.shape[0])
            mar, tot = g[:, None] - g[None, :], g[:, None] + g[None, :]
            for r in b[b.card_id == c.card_id].itertuples(index=False):
                line = float(r.line) if pd.notna(r.line) else None
                side = r.side
                if r.family in ("HANDICAP", "WINNER") and isinstance(r.side_team, str):
                    side = "HOME" if r.side_team == c.home else ("AWAY" if r.side_team == c.away else r.side)
                if r.family == "HANDICAP":
                    m = mar if side == "HOME" else -mar
                    pw, pp = J[m + line > 0].sum(), J[m + line == 0].sum()
                elif r.family == "TOTAL":
                    pw = J[tot > line].sum() if side == "OVER" else J[tot < line].sum()
                    pp = J[tot == line].sum()
                elif r.family == "WINNER":
                    pw = JA.sum() if side == "HOME" else 1 - JA.sum()
                    pp = 0.0
                else:
                    continue
                out.append({"variant": name, "card_id": r.card_id, "game_key": r.game_key, "date": r.date,
                            "competition": r.competition, "home": r.home, "away": r.away, "family": r.family,
                            "side": r.side, "line": r.line, "synthetic_side": int(r.synthetic_side),
                            "date_basis": r.date_basis, "result": r.result, "p": float(pw), "p_push": float(pp),
                            "p_decided": float(pw / max(1 - pp, 1e-12)),
                            "e_serve_a": float(pa[0] @ W), "e_serve_b": float(pb[0] @ W),
                            **{k: inf[k] for k in ["tour", "level", "surface", "surface_basis", "best_of",
                                                   "key_home", "basis_home", "key_away", "basis_away", "eval_day",
                                                   "eval_day_basis", "matched_result"]}})
    res = pd.DataFrame(out)
    res.to_csv(RESULTS / "booklines_rows.csv", index=False)
    info.to_csv(RESULTS / "booklines_cards.csv", index=False)
    summ = []
    rng = np.random.default_rng(99)
    boot_draws = 0
    B = 20000
    for name, g in res.groupby("variant", sort=False):
        for rows_kind in ("logged", "all"):
            gg = g if rows_kind == "all" else g[g.synthetic_side == 0]
            for fam in ["ALL", "HANDICAP", "TOTAL", "WINNER", "HANDICAP+TOTAL"]:
                d = gg if fam == "ALL" else (gg[gg.family.isin(["HANDICAP", "TOTAL"])] if fam == "HANDICAP+TOTAL"
                                             else gg[gg.family == fam])
                d = d[d.result.isin(["WIN", "LOSS"])]
                if d.empty:
                    continue
                y = (d.result == "WIN").to_numpy(float)
                p = d.p_decided.to_numpy()
                row = {"variant": name, "rows": rows_kind, "family": fam, "n_rows": len(d),
                       "games": d.game_key.nunique(), "brier": float(np.mean((p - y) ** 2)), "brier_coinflip": 0.25,
                       "logloss": float(np.mean(_ll(p, y))), "logloss_coinflip": math.log(2)}
                for thr in (0.0, 0.03, 0.05, 0.08):
                    sel = p > 0.5 + thr if thr == 0 else p >= 0.5 + thr
                    k, n = int(y[sel].sum()), int(sel.sum())
                    lo, hi = wilson(k, n)
                    tag = f"{0.5 + thr:.2f}"
                    row.update({f"n_p>={tag}": n, f"hit_p>={tag}": (k / n if n else float("nan")),
                                f"wilson_lo_{tag}": lo, f"wilson_hi_{tag}": hi})
                # game-level bootstrap of the p>0.5 hit rate, and a sign-flip permutation null
                sel = p > 0.5
                gk = d.game_key.to_numpy()[sel]
                hits = y[sel]
                if len(hits):
                    ug = np.unique(gk)
                    gi = np.searchsorted(ug, gk)
                    hc = np.bincount(gi, weights=hits, minlength=len(ug))
                    nc = np.bincount(gi, minlength=len(ug))
                    draw = rng.integers(0, len(ug), (B, len(ug)))
                    rate = hc[draw].sum(1) / np.maximum(nc[draw].sum(1), 1)
                    perm = rng.random((B, len(hits))) < 0.5
                    null = np.where(perm, hits, 1 - hits).mean(1)
                    boot_draws += B * len(ug) + B * len(hits)
                    row.update({"boot_lo": float(np.quantile(rate, 0.025)), "boot_hi": float(np.quantile(rate, 0.975)),
                                "p_boot_above_breakeven": float(np.mean(rate > 0.5238)),
                                "perm_p_value": float(np.mean(null >= hits.mean()))})
                row["breakeven"] = 0.5238
                summ.append(row)
    sm = pd.DataFrame(summ)
    sm.to_csv(RESULTS / "booklines_summary.csv", index=False)
    (PRIVATE / "boot_draws.json").write_text(json.dumps({"booklines_bootstrap_draws": int(boot_draws)}))
    pd.set_option("display.width", 250)
    print(sm[["variant", "rows", "family", "n_rows", "games", "brier", "n_p>=0.50", "hit_p>=0.50", "wilson_lo_0.50",
              "wilson_hi_0.50", "boot_lo", "boot_hi", "n_p>=0.55", "hit_p>=0.55"]].round(3).to_string())
    print(info[["card_id", "tour", "level", "surface", "best_of", "basis_home", "basis_away", "eval_day_basis"]]
          .to_string())


# ---------------------------------------------------------------- Monte Carlo
def simulate(draws_per_match=None):
    """Game-by-game Monte Carlo of every walk-forward test match under the winning model (independent check of the
    exact chain): node of the rating-uncertainty mixture drawn per simulated match, stage-3 number-of-sets weights
    applied as importance weights. Reports MC vs exact P(margin > k), and PIT coverage of the simulated
    distributions against the real results."""
    import stage3 as S3
    from simulate import simulate as sim
    draws_per_match = draws_per_match or int(sys.argv[2]) if len(sys.argv) > 2 else (draws_per_match or 250)
    t = load_table()
    X = np.load(PRIVATE / "features.npy")
    F, meta, fmt = meta_of(t, X)
    name = winner_variant()
    PG = S3.PartGrids()
    import pyarrow.parquet as pq
    src = [p for p in sorted(PRIVATE.glob("fold_pred_*.parquet")) if f"{name}_mu_m" in pq.read_schema(p).names][0]
    fp = pd.read_parquet(src, columns=["row_id", "year"] + [f"{name}_pm_{k}" for k in MGRID])
    pos = pd.Series(np.arange(len(t)), index=t.row_id.to_numpy())
    rng = np.random.default_rng(1217)
    total_draws, rows = 0, []
    t0 = time.time()
    ym_all = (t.ga - t.gb).to_numpy()
    yt_all = (t.ga + t.gb).to_numpy()
    for year, g in fp.groupby("year"):
        mdl, s3 = stage_models_year(name, year)
        ix = pos.loc[g.row_id.to_numpy()].to_numpy()
        exact_pm = g[[f"{name}_pm_{k}" for k in MGRID]].to_numpy()
        for it in cal_inputs(mdl, F, meta, fmt, ix, PG):
            bo, tb = S2.FORMATS[it["f"]]
            classes = S3.part_classes(bo)
            lam = s3.lam(bo, it["pc"], it["group"]) if s3 is not None else np.zeros_like(it["pc"])
            Z = 1 + ((np.exp(lam) - 1) * it["pc"]).sum(axis=1)
            cw = np.cumsum(it["W"])
            for s in range(0, len(it["sel"]), 4000):
                loc = np.arange(s, min(s + 4000, len(it["sel"])))
                rep = np.repeat(loc, draws_per_match)
                node = np.minimum(np.searchsorted(cw, rng.random(len(rep)) * cw[-1]), len(cw) - 1)
                ga, gb, aw, ns = sim(it["pa"][rep, node], it["pb"][rep, node], int(bo), int(tb), rng)
                total_draws += len(rep)
                w = np.ones(len(rep))
                for j, c in enumerate(classes):
                    w = np.where(ns == c, np.exp(lam[rep, j]), w)
                w = (w / Z[rep]).reshape(len(loc), draws_per_match)
                w = w / w.sum(1, keepdims=True)
                mar = (ga - gb).reshape(len(loc), draws_per_match)
                tot = (ga + gb).reshape(len(loc), draws_per_match)
                rr = ix[it["sel"][loc]]
                ym, yt = ym_all[rr], yt_all[rr]
                mc_pm = np.stack([(w * (mar > k)).sum(1) for k in MGRID], 1)
                pit_t = (w * (tot < yt[:, None])).sum(1) + 0.5 * (w * (tot == yt[:, None])).sum(1)
                pit_m = (w * (mar < ym[:, None])).sum(1) + 0.5 * (w * (mar == ym[:, None])).sum(1)
                rows.append(pd.DataFrame({
                    "year": year, "abs_diff_pm": np.abs(mc_pm - exact_pm[it["sel"][loc]]).mean(1),
                    "pit_total": pit_t, "pit_margin": pit_m,
                    "mc_mean_total": (w * tot).sum(1), "mc_mean_margin": (w * mar).sum(1)}))
        print("simulate", year, total_draws, round(time.time() - t0), "s", flush=True)
    r = pd.concat(rows)
    boot = json.loads((PRIVATE / "boot_draws.json").read_text())["booklines_bootstrap_draws"] \
        if (PRIVATE / "boot_draws.json").exists() else 0
    cov = lambda x: float(np.mean((x >= 0.1) & (x <= 0.9)))  # noqa: E731
    out = {"draws": int(total_draws + boot), "match_simulations": int(total_draws), "bootstrap_draws": int(boot),
           "draws_per_match": draws_per_match, "matches": int(len(r)), "variant": name,
           "mean_abs_diff_mc_vs_exact_P(margin>k)": float(r.abs_diff_pm.mean()),
           "pit_central80_total": cov(r.pit_total), "pit_central80_margin": cov(r.pit_margin),
           "pit_deciles_total": np.histogram(r.pit_total, bins=10, range=(0, 1))[0].tolist(),
           "pit_deciles_margin": np.histogram(r.pit_margin, bins=10, range=(0, 1))[0].tolist(),
           "seconds": round(time.time() - t0),
           "note": "game-level simulation with exact hold and tiebreak probabilities; node of the rating-uncertainty "
                   "mixture drawn per simulated match; stage-3 weights by sets played. PIT of a discrete count uses "
                   "the mid-point rule, so central-80% coverage near 0.80 means calibrated spread"}
    (RESULTS / "simulation.json").write_text(json.dumps(out, indent=1))
    r.groupby("year")[["abs_diff_pm", "pit_total", "pit_margin"]].agg(["mean"]).to_csv(RESULTS / "simulation_by_year.csv")
    print(out)


def stage_models_year(wv, year):
    import stage3 as S3
    name = wv[:-3] if wv.endswith("cal") else wv
    fpar = pd.concat([pd.read_csv(p) for p in RESULTS.glob("fold_params_*.csv")])
    mdl = S2.Stage2(**VARIANTS[name])
    mdl.theta = fpar[(fpar.variant == name) & (fpar.year == year)][mdl.names()].to_numpy(float)[0]
    s3 = None
    if wv.endswith("cal"):
        js = json.loads((RESULTS / f"stage3_params_{wv}.json").read_text())
        row = [r for r in js if r["year"] == year][0]
        s3 = S3.Stage3.from_json({k[2:]: v for k, v in row.items() if k.startswith("bo")})
    return mdl, s3


# ---------------------------------------------------------------- stage 3 (number-of-sets recalibration)
def cal_inputs(mdl, F, meta, fmt, ix, PG, MARG=None):
    """Per row: format, node probabilities, P_model(class) and (optionally) full/part margin and total PMFs."""
    import stage3 as S3
    res = []
    for f in np.unique(fmt[ix]):
        sel = np.flatnonzero(fmt[ix] == f)
        jx = ix[sel]
        Fj, mj = sub(F, meta, jx)
        Xd, Xs, inexp = mdl.design(Fj, mj)
        pa, pb, W = mdl.node_probs(Xd, Xs, inexp)
        fm = S2.FORMATS[f]
        classes = S3.part_classes(fm[0])
        pc = np.column_stack([S3.interp_scalar(pa, pb, W, PG.pc[fm][c]) for c in classes])
        item = {"f": f, "sel": sel, "jx": jx, "pa": pa, "pb": pb, "W": W, "pc": pc, "group": S3.group_of(mj)}
        if MARG is not None:
            off, Mp, Tp = MARG[fm]
            item["off"] = off
            item["pm_full"] = S2.interp_pmf(pa, pb, W, Mp)
            item["pt_full"] = S2.interp_pmf(pa, pb, W, Tp)
            item["pm_parts"] = [S2.interp_pmf(pa, pb, W, PG.marg[fm][c][1]) for c in classes]
            item["pt_parts"] = [S2.interp_pmf(pa, pb, W, PG.marg[fm][c][2]) for c in classes]
        res.append(item)
    return res


def fit_stage3(mdl, F, meta, fmt, t, tr, PG):
    import stage3 as S3
    s3 = S3.Stage3()
    items = cal_inputs(mdl, F, meta, fmt, tr, PG)
    ns = t.nsets.to_numpy()
    for bo in (3, 5):
        its = [it for it in items if S2.FORMATS[it["f"]][0] == bo]
        if not its:
            continue
        pc = np.concatenate([it["pc"] for it in its])
        grp = np.concatenate([it["group"] for it in its])
        cls = np.concatenate([ns[it["jx"]] for it in its])
        s3.fit_bo(bo, pc, grp, cls)
    return s3


def calfolds(base=None, tag=None):
    import stage3 as S3
    base = base or (sys.argv[2] if len(sys.argv) > 2 else "full")
    tag = tag or base + "cal"
    t = load_table()
    X = np.load(PRIVATE / "features.npy")
    F, meta, fmt = meta_of(t, X)
    G = S2.grids()
    MARG = {k: S2.marginals(v) for k, v in G.items()}
    del G
    PG = S3.PartGrids()
    usable = usable_rows(t)
    day, known = t.day_ord.to_numpy(), t.known_ord.to_numpy()
    tdate = pd.to_datetime(t.tdate)
    in_window = (tdate >= "2011-12-16").to_numpy() & (pd.to_datetime(t.day) <= "2026-12-15").to_numpy()
    rng = np.random.default_rng(20261217)  # same draws as folds(): identical stage-2 training rows
    fpar = pd.concat([pd.read_csv(p) for p in RESULTS.glob("fold_params_*.csv")])
    rows, s3rows = [], []
    for year in TEST_YEARS:
        start = date(year, 1, 1).toordinal()
        end = date(year + 1, 1, 1).toordinal()
        tr = np.flatnonzero(usable & (known <= start) & (day >= date(year - 3, 1, 1).toordinal()))
        if len(tr) > 60000:
            tr = np.sort(rng.choice(tr, 60000, replace=False))
        te = np.flatnonzero(usable & in_window & (day >= start) & (day < end))
        mdl = S2.Stage2(**VARIANTS[base])
        mdl.theta = fpar[(fpar.variant == base) & (fpar.year == year)][mdl.names()].to_numpy(float)[0]
        t0 = time.time()
        s3 = fit_stage3(mdl, F, meta, fmt, t, tr, PG)
        s3rows.append({"year": year, **{f"bo{k}": v for k, v in s3.to_json().items()}})
        out = {"pm": np.zeros((len(te), len(MGRID))), "pt": np.full((len(te), 14), np.nan),
               "mu_m": np.zeros(len(te)), "mu_t": np.zeros(len(te))}
        for s in range(0, len(te), 40000):
            ch = te[s:s + 40000]
            for it in cal_inputs(mdl, F, meta, fmt, ch, PG, MARG):
                bo = S2.FORMATS[it["f"]][0]
                lam = s3.lam(bo, it["pc"], it["group"])
                pm = S3.reweight(it["pm_full"], it["pm_parts"], it["pc"], lam)
                pt = S3.reweight(it["pt_full"], it["pt_parts"], it["pc"], lam)
                vm = np.arange(pm.shape[1]) - it["off"]
                vt = np.arange(pt.shape[1])
                sel = s + it["sel"]
                out["mu_m"][sel] = pm @ vm
                out["mu_t"][sel] = pt @ vt
                out["pm"][sel] = np.stack([pm[:, vm > k].sum(axis=1) for k in MGRID], axis=1)
                out["pt"][sel, :len(TGRID[bo])] = np.stack([pt[:, vt > k].sum(axis=1) for k in TGRID[bo]], axis=1)
        res = {"row_id": t.row_id.to_numpy()[te], "year": year}
        for j, k in enumerate(MGRID):
            res[f"{tag}_pm_{k}"] = out["pm"][:, j]
        for j in range(14):
            res[f"{tag}_pt_{j}"] = out["pt"][:, j]
        res[f"{tag}_mu_m"], res[f"{tag}_mu_t"] = out["mu_m"], out["mu_t"]
        rows.append(pd.DataFrame(res))
        print(year, tag, len(tr), len(te), json.dumps(s3.to_json())[:300], round(time.time() - t0, 1), "s", flush=True)
    pd.concat(rows, ignore_index=True).to_parquet(PRIVATE / f"fold_pred_{tag}.parquet")
    (RESULTS / f"stage3_params_{tag}.json").write_text(json.dumps(s3rows, indent=1))


def paired():
    """Game-level paired bootstrap of the winner minus the current approach on the same held-out games."""
    s = pd.read_parquet(PRIVATE / "same_games.parquet")
    win = json.loads((RESULTS / "winner.json").read_text())["variant"]
    ym, yt, bo = (s.ga - s.gb).to_numpy(float), (s.ga + s.gb).to_numpy(float), s.best_of.to_numpy()

    def per_game(prefix):
        lm = np.mean([_ll(s[f"{prefix}_pm_{k}"].to_numpy(), (ym > k).astype(float)) for k in MGRID], axis=0)
        lt = np.full(len(s), np.nan)
        for b2, grid in TGRID.items():
            sel = bo == b2
            lt[sel] = np.mean([_ll(s[f"{prefix}_pt_{j}"].to_numpy()[sel], (yt[sel] > k).astype(float))
                               for j, k in enumerate(grid)], axis=0)
        mu_m = s[f"{prefix}_mu_m"].to_numpy()
        mu_t = s[f"{prefix}_mu_t"].to_numpy()
        return {"margin_logloss": lm, "total_logloss": lt, "margin_abs_err": np.abs(mu_m - ym),
                "total_abs_err": np.abs(mu_t - yt)}

    a, b = per_game(win), per_game("base")
    rng = np.random.default_rng(5)
    idx = rng.integers(0, len(s), (4000, len(s)))
    rows = []
    for k in a:
        d = a[k] - b[k]
        bs = d[idx].mean(1)
        rows.append({"metric": k, "winner": win, "n_games": len(s), "winner_mean": float(a[k].mean()),
                     "current_mean": float(b[k].mean()), "diff": float(d.mean()),
                     "ci_lo": float(np.quantile(bs, 0.025)), "ci_hi": float(np.quantile(bs, 0.975)),
                     "share_boot_winner_better": float(np.mean(bs < 0))})
    out = pd.DataFrame(rows)
    out.to_csv(RESULTS / "paired_vs_current.csv", index=False)
    print(out.round(4).to_string())


if __name__ == "__main__":
    {"features": features, "folds": folds, "baseline": baseline, "metrics": metrics, "final": final, "booklines": booklines, "simulate": simulate, "calfolds": calfolds, "paired": paired}[sys.argv[1]]()
