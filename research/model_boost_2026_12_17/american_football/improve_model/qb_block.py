"""College starting-QB block for the WINNER family without a line (improvement round, MODEL agent, 18 Dec 2026).

    python qb_block.py dev     -> results/improve_qb_dev.csv, params/frozen_choices_qb.json (development 2017-2022)
    python qb_block.py test    -> results/improve_qb_test.csv, appended to results/improve_compare.csv (runs ONCE)
    python qb_block.py export  -> params/cfb_qb_state.json (live QB table and coefficients, games up to 15 Dec 2026)

The DATA agent's block (../improve_data/features.py college_qb, ../improve_data/value.py cfb_qb): a walk-forward ridge
on the 17 Dec model's out-of-time margin residuals with the home-minus-away starting-QB change, new-starter, value and
value-gap inputs (NCAA FBS games; alpha 1000 chosen by the DATA agent on development years by MAE). Its stored
walk-forward adjustments (value_cfb_qb_adj.npz) shift the score model's margin mean; the stage-3 distributions are
unchanged. Here the question is only whether P(home wins) from the shifted distribution beats best's p_model for
WINNER requests without a spread line or a moneyline Price.

Candidate (1): R3 = p_model with the college-QB margin shift. Selection (same rule v2 as validate_improved.py): adopt
only if the development (2017-2022) bootstrap interval of the log-loss difference against best is entirely below 0.
The DATA agent already scored its block on 2023-2026 (margin log loss, winner Brier); this is the MODEL round's single
scoring of the WINNER log loss on those years, a second test run of this round (the first, validate_improved.py test,
did not include this candidate).
"""
from __future__ import annotations

import json
import os
import sys
import time

os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PARENT = os.path.dirname(HERE)
sys.path.insert(0, PARENT)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(PARENT, "edge"))
sys.path.insert(0, os.path.join(PARENT, "improve_data"))
import model as M  # noqa: E402
import experiments as Xp  # noqa: E402,F401
import validate_improved as V  # noqa: E402

PRIV = V.PRIV
RES, PAR = V.RES, V.PAR
DATA_PRIV = os.path.join(M.PRIV, "improve_data")
COLS = ["chg_diff", "new_diff", "delta_diff", "val_diff"]
ALPHA = 1000.0


def _edge():
    return V._load("af_edge_for_qb", os.path.join(PARENT, "edge", "edge.py"))


def values():
    d = M.load()
    s2 = pd.read_parquet(os.path.join(M.PRIV, "folds/stage2.parquet"))
    v1 = dict(np.load(os.path.join(M.PRIV, "folds/new.npz")))
    adj = np.load(os.path.join(DATA_PRIV, "value_cfb_qb_adj.npz"))["adj_m"]
    fbs = d.comp.eq("NCAA FBS").to_numpy()
    rows = np.flatnonzero(fbs & np.isfinite(v1["mu_m"]))
    E = _edge()
    mu_t = s2.ens_t.to_numpy(float)
    pm0, _ = E.pmfs(d, s2.ens_m.to_numpy(float), mu_t, rows)
    pm1, _ = E.pmfs(d, s2.ens_m.to_numpy(float) + adj, mu_t, rows)
    rep = float(np.nanmax(np.abs(pm0[rows] - v1["pm"][rows])))
    print("reproduction of v1 pmfs (max abs):", rep, flush=True)

    def pw(pm):
        w, l_ = pm[:, M.MR > 0].sum(1), pm[:, M.MR < 0].sum(1)
        return w / np.maximum(w + l_, 1e-12)
    T = pd.DataFrame(dict(row=rows, date=d.date.to_numpy()[rows], m=(d.hs - d.as_).to_numpy(float)[rows],
                          p_best=pw(v1["pm"][rows].astype(float)), p_qb=pw(pm1[rows].astype(float)),
                          adj=adj[rows]))
    T["yr"] = T.date.str[:4].astype(int)
    return T[T.m != 0].reset_index(drop=True), rep


def _score(T, mask, rng, B):
    y = (T.m.to_numpy() > 0).astype(float)
    l0, b0 = V.ll2(T.p_best.to_numpy(), y)
    l1, b1 = V.ll2(T.p_qb.to_numpy(), y)
    g = T.row.to_numpy()
    dl = V.boot_diff(l1[mask], l0[mask], g[mask], rng, B)
    db = V.boot_diff(b1[mask], b0[mask], g[mask], rng, B)
    return dict(n=int(mask.sum()), logloss_best=float(l0[mask].mean()), logloss_qb=float(l1[mask].mean()),
                d_logloss=dl[0], d_logloss_lo=dl[1], d_logloss_hi=dl[2], brier_best=float(b0[mask].mean()),
                brier_qb=float(b1[mask].mean()), d_brier=db[0], d_brier_lo=db[1], d_brier_hi=db[2]), (l0, l1, b0, b1)


def dev():
    rng = np.random.default_rng(V.SEED + 10)
    T, rep = values()
    m = T.yr.isin(V.DEV_YEARS).to_numpy()
    r, _ = _score(T, m, rng, 10_000)
    r.update(segment="NCAA FBS WINNER, no line and no Price", candidate="R3 college-QB margin shift", period="dev 2017-2022",
             v1_reproduction=rep)
    pd.DataFrame([r]).to_csv(os.path.join(RES, "improve_qb_dev.csv"), index=False)
    adopt = r["d_logloss_hi"] < 0
    json.dump(dict(segment="NCAA FBS WINNER, no line and no Price",
                   candidate="R3 college-QB margin shift" if adopt else "R0 best", dev=r,
                   rule="v2: dev interval of the difference vs best entirely below 0",
                   written=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())),
              open(os.path.join(PAR, "frozen_choices_qb.json"), "w"), indent=1)
    print(r, "adopt:", adopt)
    json.dump(dict(dev_draws=V.DRAWS["n"]), open(os.path.join(PRIV, "qb_dev_draws.json"), "w"))


def test():
    marker = os.path.join(PRIV, "TEST_TOUCHED_QB")
    if os.path.exists(marker):
        raise SystemExit("already run once: " + open(marker).read())
    open(marker, "w").write(time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()))
    FZ = json.load(open(os.path.join(PAR, "frozen_choices_qb.json")))
    rng = np.random.default_rng(V.SEED + 11)
    T, _ = values()
    m = ((T.date >= V.TEST_START) & (T.date <= V.TEST_END)).to_numpy()
    r, (l0, l1, b0, b1) = _score(T, m, rng, 20_000)
    r.update(segment=FZ["segment"], candidate="R3 college-QB margin shift", period="test 2023-2026",
             chosen=FZ["candidate"])
    pd.DataFrame([r]).to_csv(os.path.join(RES, "improve_qb_test.csv"), index=False)
    print(r)
    C = pd.read_csv(os.path.join(RES, "improve_compare.csv"))
    if FZ["candidate"].startswith("R3"):
        i = C.index[(C.level == "segment") & (C.segment == FZ["segment"])][0]
        for k_c, k_r in (("logloss_improved", "logloss_qb"), ("d_logloss", "d_logloss"), ("d_logloss_lo", "d_logloss_lo"),
                         ("d_logloss_hi", "d_logloss_hi"), ("brier_improved", "brier_qb"), ("d_brier", "d_brier"),
                         ("d_brier_lo", "d_brier_lo"), ("d_brier_hi", "d_brier_hi")):
            C.loc[i, k_c] = r[k_r]
        C.loc[i, "improved"] = "R3 college-QB margin shift (test run 2)"
        # family "WINNER (no line)": the other segments are unchanged (difference 0), so the pooled difference is the
        # FBS difference weighted by its share; recompute with a bootstrap over the pooled per-game differences
        W = V.all_games_winner()
        pw_ = ((W.date >= V.TEST_START) & (W.date <= V.TEST_END) & (W.m != 0) & np.isfinite(W.pwin_best)).to_numpy()
        y = (W.m.to_numpy() > 0).astype(float)
        lb, bb = V.ll2(W.pwin_best.to_numpy(float), y)
        li, bi = lb.copy(), bb.copy()
        pos = {rw: j for j, rw in enumerate(W.row.to_numpy())}
        tm = T[m]
        jj = np.array([pos[rw] for rw in tm.row.to_numpy()])
        yy = (tm.m.to_numpy() > 0).astype(float)
        li[jj], bi[jj] = V.ll2(tm.p_qb.to_numpy(), yy)
        g = W.row.to_numpy()
        dl = V.boot_diff(li[pw_], lb[pw_], g[pw_], rng, 20_000)
        db = V.boot_diff(bi[pw_], bb[pw_], g[pw_], rng, 20_000)
        i = C.index[(C.level == "family") & (C.family == "WINNER (no line)")][0]
        C.loc[i, ["n", "logloss_best", "logloss_improved", "d_logloss", "d_logloss_lo", "d_logloss_hi", "brier_best",
                  "brier_improved", "d_brier", "d_brier_lo", "d_brier_hi"]] = \
            [int(pw_.sum()), float(lb[pw_].mean()), float(li[pw_].mean()), dl[0], dl[1], dl[2], float(bb[pw_].mean()),
             float(bi[pw_].mean()), db[0], db[1], db[2]]
        C.loc[i, "improved"] = "frozen choices (incl. test run 2)"
        C["better"] = C.d_logloss_hi < 0
        C["worse"] = C.d_logloss_lo > 0
        C.to_csv(os.path.join(RES, "improve_compare.csv"), index=False)
    sim = json.load(open(os.path.join(RES, "improve_simulation.json")))
    dd = json.load(open(os.path.join(PRIV, "qb_dev_draws.json")))["dev_draws"]
    sim["qb_block_draws"] = V.DRAWS["n"] + dd
    sim["draws"] = sim["draws"] + V.DRAWS["n"] + dd
    json.dump(sim, open(os.path.join(RES, "improve_simulation.json"), "w"), indent=1)


def export():
    """Live table (as of 15 Dec 2026) and the ridge fitted on every FBS game up to then (2014 on, 4-year half-life)."""
    import features as F
    d = M.load()
    s2 = pd.read_parquet(os.path.join(M.PRIV, "folds/stage2.parquet"))
    X = F.college_qb(d)
    A = np.c_[X.cqb_change_h - X.cqb_change_a, X.cqb_new_h - X.cqb_new_a, X.cqb_delta_h - X.cqb_delta_a,
              X.cqb_val_h - X.cqb_val_a]
    yr = d.date.str[:4].astype(int).to_numpy()
    r = (d.hs - d.as_).to_numpy(float) - s2.ens_m.to_numpy(float)
    gm = d.comp.eq("NCAA FBS").to_numpy()
    tr = np.where(gm & (yr >= 2014) & (d.date <= V.TEST_END).to_numpy() & np.isfinite(r) & np.isfinite(A).all(1))[0]
    w = 0.5 ** ((2026 - yr[tr]) / 4.0)
    E = _edge()
    b = E._ridge(A[tr], r[tr], w, ALPHA)
    sel = json.load(open(os.path.join(PARENT, "improve_data", "results", "value_cfb_qb_selected.json")))
    h = F.qb_history(F.load_table("cfb_qb_starts"))
    h = h[h.dt <= pd.Timestamp(V.TEST_END + "T23:59:59", tz="UTC")]
    lm = float(h.lmean.iloc[-1])
    qbs = {}
    for qid, q in h.groupby("starter_id"):
        qbs[str(int(qid))] = dict(name=str(q.starter_name.iloc[-1]), n=int(len(q)), ay=float(q.ay.sum()),
                                  db=float(q.starter_db.sum()))
    teams = {}
    for tid, t in h.groupby("team_id"):
        teams["e" + str(int(tid))] = dict(last=str(int(t.starter_id.iloc[-1])), recent=float(t.val.tail(6).mean()),
                                          season=int(t.season.iloc[-1]))
    out = dict(note="college starting-QB table as of 2026-12-15 (DATA agent's cfb_qb_starts, first QB dropback per "
                    "team-game) and the margin ridge fitted on NCAA FBS games 2014..2026-12-15; used by "
                    "predict_improved for WINNER requests without a spread line or a moneyline Price",
               as_of=V.TEST_END, league_mean=lm, k_prior=float(F.K_PRIOR), coef=[float(v) for v in b], names=COLS,
               alpha=ALPHA, walk_forward_coefs_by_year=sel["NCAA FBS|m"]["coefs"], teams=teams, qbs=qbs)
    json.dump(out, open(os.path.join(PAR, "cfb_qb_state.json"), "w"))
    print("export", len(teams), "teams", len(qbs), "QBs", os.path.getsize(os.path.join(PAR, "cfb_qb_state.json")), "bytes",
          "coef", out["coef"])


if __name__ == "__main__":
    {"dev": dev, "test": test, "export": export}[sys.argv[1]]()
