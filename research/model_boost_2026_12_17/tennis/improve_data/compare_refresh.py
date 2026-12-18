"""What the refreshed results are worth: the best model's pipeline on matches it has never seen, with stale vs fresh data.

Test set: every completed match added by this round (new_row, Flashscore) from the day after the committed data end
of its circuit (men's ITF 2026-06-09, women's ITF 2026-05-04; for other levels the committed last day + 1), usable
under the committed format rule (no match-tiebreak events). These matches are out of time for every fitted parameter:
the stage-2/3 fold is the 2026 one (fitted on data known by 1 Jan 2026) and the v2 layer is frozen (2016-2022).

Scenarios, same matches, same thresholds:
  stale   ratings never see the added rows; v2 schedule/form features neutral (2016-2022 means), as predict_best does
          when the results data end more than 3 days before the playing day
  ratings ratings updated online with the added rows (known the day after the match); schedule features still neutral
  fresh   ratings updated and v2 schedule/form features computed from the refreshed match log (the full v2 model)
  weekly  like ratings, but each added row becomes known 7 days after its match (a weekly refresh of the results)
Scored like validate_best: log loss / Brier of P(margin > k) and P(total > k) at thresholds whose stale base p is in
(0.1, 0.9); 95% intervals by match bootstrap (2,000 resamples).
Outputs: results/improve_compare.csv (committed); private per-row predictions in improve_data/compare_rows.parquet.
Usage: OMP_NUM_THREADS=1 python3 -I compare_refresh.py
"""
from __future__ import annotations

import json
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
import validate as V  # noqa: E402
import stage2 as S2  # noqa: E402
import stage3 as S3  # noqa: E402
import edge as E  # noqa: E402
import features as FT  # noqa: E402

IMP = FT.IMP
RES = HERE / "results"
CUT = {("M", "ITF"): "2026-06-09", ("W", "ITF"): "2026-05-04"}


def stage_preds(t, X, ix, year=2026):
    mdl, s3 = V.stage_models_year("full_ixcal", year)
    F, meta, fmt = V.meta_of(t, X)
    G = S2.grids()
    MARG = {k: S2.marginals(v) for k, v in G.items()}
    del G
    PG = S3.PartGrids()
    pm = np.zeros((len(ix), len(V.MGRID)))
    pt = np.full((len(ix), 14), np.nan)
    for it in V.cal_inputs(mdl, F, meta, fmt, ix, PG, MARG):
        bo = S2.FORMATS[it["f"]][0]
        lam = s3.lam(bo, it["pc"], it["group"])
        m_ = S3.reweight(it["pm_full"], it["pm_parts"], it["pc"], lam)
        t_ = S3.reweight(it["pt_full"], it["pt_parts"], it["pc"], lam)
        vm = np.arange(m_.shape[1]) - it["off"]
        vt = np.arange(t_.shape[1])
        pm[it["sel"]] = np.stack([m_[:, vm > k].sum(axis=1) for k in V.MGRID], axis=1)
        pt[it["sel"], :len(V.TGRID[bo])] = np.stack([t_[:, vt > k].sum(axis=1) for k in V.TGRID[bo]], axis=1)
    return pm, pt


def frame(t, ix, pm, pt, sched, surf):
    fr = t.iloc[ix][["row_id", "tour", "level", "best_of", "ga", "gb", "day_ord"]].reset_index(drop=True)
    for j, k in enumerate(V.MGRID):
        fr[f"{E.WV}_pm_{k}"] = pm[:, j]
    for j in range(14):
        fr[f"{E.WV}_pt_{j}"] = pt[:, j]
    fr = pd.concat([fr, sched.reset_index(drop=True), surf.reset_index(drop=True)], axis=1)
    fr["lg"] = fr.level.map(V.M.LEVEL_GROUP).fillna(1).astype(int)
    return fr


def neutral(n, means):
    cols = {}
    for s in ("a", "b"):
        for c in E.SCHED[:12]:
            cols[f"{s}_{c}"] = np.full(n, means[c])
    return pd.DataFrame(cols)


def main():
    t0 = time.time()
    js = json.loads((TENNIS / "edge/results/edge_frozen.json").read_text())
    pv = json.loads((TENNIS / "edge/params_v2.json").read_text())
    t = FT.load_table(improved=True)
    base = pd.read_parquet(FT.PRIVATE / "table.parquet", columns=["tour", "level", "day"])
    last = base.groupby(["tour", "level"]).day.max()
    cut = {k: pd.Timestamp(v) for k, v in CUT.items()}
    day = pd.to_datetime(t.day)
    lim = np.array([cut.get((a, b), last.get((a, b), pd.Timestamp("2100-01-01")) + pd.Timedelta(days=1))
                    for a, b in zip(t.tour, t.level)], dtype="datetime64[ns]")
    usable = V.usable_rows(t)
    test = usable & t.new_row.to_numpy(bool) & (day.to_numpy() >= lim)
    ix = np.flatnonzero(test)
    print("test matches", len(ix), pd.Series(t.level.to_numpy()[ix]).value_counts().to_dict(), flush=True)
    # stage 1: fresh and stale ratings
    t["known_stale"] = np.where(t.new_row.to_numpy(bool), 10 ** 7, t.known_ord.to_numpy())
    Xf, _ = V.M.run_online(t, V.TUNED)
    print("fresh ratings", round(time.time() - t0), "s", flush=True)
    Xs, _ = V.M.run_online(t, V.TUNED, known_col="known_stale")
    print("stale ratings", round(time.time() - t0), "s", flush=True)
    # weekly refresh: added rows become known 7 days after the match (instead of the next day)
    t["known_lag7"] = np.where(t.new_row.to_numpy(bool), t.day_ord.to_numpy() + 7, t.known_ord.to_numpy())
    Xw, _ = V.M.run_online(t, V.TUNED, known_col="known_lag7")
    pm_w, pt_w = stage_preds(t, Xw, ix)
    pm_f, pt_f = stage_preds(t, Xf, ix)
    pm_s, pt_s = stage_preds(t, Xs, ix)
    print("stage 2/3", round(time.time() - t0), "s", flush=True)
    sched_f = E.schedule_features(t, Xf).iloc[ix]
    surf = E.surface_sr(t).iloc[ix]
    neu = neutral(len(ix), pv["neutral_means_2016_2022"])
    scen = {"stale": frame(t, ix, pm_s, pt_s, neu, surf), "ratings": frame(t, ix, pm_f, pt_f, neu, surf),
            "fresh": frame(t, ix, pm_f, pt_f, sched_f, surf), "weekly": frame(t, ix, pm_w, pt_w, neu, surf)}
    rows, keep = [], {}
    rng = np.random.default_rng(20261218)
    for market in ("m", "t"):
        mi, p_stale_base, y, k = E.stack(scen["stale"], market)
        out = {}
        for name, fr in scen.items():
            P = (np.column_stack([fr[f"{E.WV}_pm_{kk}"].to_numpy() for kk in V.MGRID]) if market == "m" else
                 np.column_stack([fr[f"{E.WV}_pt_{j}"].to_numpy() for j in range(14)]))
            # same (match, threshold) cells as the stale scenario
            if market == "m":
                kj = np.array([V.MGRID.index(x) for x in k])
            else:
                bo = fr.best_of.to_numpy()[mi]
                kj = np.array([V.TGRID[b].index(x) for b, x in zip(bo, k)])
            pb = P[mi, kj]
            q = E.apply_frozen(fr, market, js, mi, pb)
            out[name] = q
            out[name + "_base"] = pb
        keep[market] = (mi, y, out)
        lg = scen["stale"].lg.to_numpy()[mi]
        tour = scen["stale"].tour.to_numpy()[mi]
        slices = {"all": np.ones(len(mi), bool), "men ITF": (lg == 0) & (tour == "M"),
                  "women ITF": (lg == 0) & (tour == "W"), "other levels": lg > 0}
        for sname, s in slices.items():
            if s.sum() == 0:
                continue
            um = np.unique(mi[s])
            pos = {m: i for i, m in enumerate(um)}
            g = np.array([pos[m] for m in mi[s]])
            ll = {n: E.scores(out[n][s], y[s])[0] for n in scen}
            br = {n: E.scores(out[n][s], y[s])[1] for n in scen}
            per = {n: (np.bincount(g, ll[n], len(um)), np.bincount(g, br[n], len(um))) for n in ll}
            cnt = np.bincount(g, minlength=len(um)).astype(float)
            for a_, b_ in (("ratings", "stale"), ("fresh", "stale"), ("fresh", "ratings"), ("weekly", "stale")):
                d_ll = per[a_][0] - per[b_][0]
                d_br = per[a_][1] - per[b_][1]
                bs_ll, bs_br = [], []
                for _ in range(2000):
                    w = rng.integers(0, len(um), len(um))
                    c = cnt[w].sum()
                    bs_ll.append(d_ll[w].sum() / c)
                    bs_br.append(d_br[w].sum() / c)
                rows.append({"market": {"m": "handicap", "t": "total"}[market], "slice": sname, "matches": len(um),
                             "cells": int(s.sum()), "model_a": a_, "model_b": b_,
                             "logloss_a": ll[a_].mean(), "logloss_b": ll[b_].mean(),
                             "d_logloss": d_ll.sum() / cnt.sum(), "d_ll_lo": np.percentile(bs_ll, 2.5),
                             "d_ll_hi": np.percentile(bs_ll, 97.5), "brier_a": br[a_].mean(), "brier_b": br[b_].mean(),
                             "d_brier": d_br.sum() / cnt.sum(), "d_br_lo": np.percentile(bs_br, 2.5),
                             "d_br_hi": np.percentile(bs_br, 97.5)})
    res = pd.DataFrame(rows)
    RES.mkdir(exist_ok=True)
    res.to_csv(RES / "improve_compare.csv", index=False)
    pr = []
    for market, (mi, y, out) in keep.items():
        d = pd.DataFrame({"row_id": scen["stale"].row_id.to_numpy()[mi], "market": market, "y": y,
                          **{k: v for k, v in out.items()}})
        pr.append(d)
    pd.concat(pr).to_parquet(IMP / "compare_rows.parquet")
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(res.round(5).to_string())
    print("done", round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    main()
