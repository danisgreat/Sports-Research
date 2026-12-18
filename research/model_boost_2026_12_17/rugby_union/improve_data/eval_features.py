"""What the new data is worth, out of time (dev <= 2022-12-31 fits; test 2023-01-01..2026-12-15 touched once).

Every coefficient is fitted on development games only and frozen before the test pass; lineup coefficients are the
best model's own frozen C4 values. Differences are "with the new data" minus "without", so negative = better, with a
95% game-bootstrap interval (B=2000). Writes results/improve_compare.csv and params/coefs.json.

Cells (fixed before the test pass; the count of cells tried is reported):
  N1  score-model margin + b1*(neutral_fix - neutral_old) + b2*away_is_host            margin MAE, winner log loss
  N2  WINNER market 2-way + same terms (logit)                                          log loss
  N3  HANDICAP market at the consensus line + same terms (logit)                        log loss
  R1  score-model total + c*ref_res_t                                                   total MAE
  R2  score-model margin + c*ref_res_m                                                  margin MAE
  R3  TOTAL market at the consensus line + c*ref_res_t (logit)                          log loss
  R4  HANDICAP market at the consensus line + c*ref_res_m (logit)                       log loss
  L1  score-model margin + C4(dsel) on the refreshed lineups vs Kaggle-only lineups    margin MAE, winner log loss
  L2  WINNER market blend + C3(dsel) on the refreshed lineups vs Kaggle-only lineups   log loss
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm as N

HERE = Path(__file__).resolve().parent
UP = HERE.parent
for p in (HERE, UP / "market", UP):
    sys.path.insert(0, str(p))
import model as M  # noqa: E402
import market as MK  # noqa: E402
import features as F  # noqa: E402
import build_lineups as BL  # noqa: E402

ROOT = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_union"
PRIV = ROOT / "improve_data"
SEED = 20261218
B = 2000
TEST_LO, TEST_HI = "2023-01-01", "2026-12-15"
BEST = json.loads((UP / "best/params/best_params.json").read_text())


def ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def lg(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def devig(a, b):
    a, b = 1 / np.asarray(a, float), 1 / np.asarray(b, float)
    return a / (a + b)


def boot(diff, rng):
    diff = np.asarray(diff, float)
    n = len(diff)
    if n == 0:
        return np.nan, np.nan, np.nan
    idx = rng.integers(0, n, size=(B, n))
    m = diff[idx].mean(axis=1)
    return float(diff.mean()), float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))


def fit_logit(off, X, y):
    X = np.atleast_2d(np.asarray(X, float).T).T
    def nll(th):
        return ll(1 / (1 + np.exp(-(off + X @ th))), y).mean()
    return minimize(nll, np.zeros(X.shape[1]), method="Nelder-Mead", options=dict(xatol=1e-7, fatol=1e-10)).x


def frame():
    d = M.load_games()
    fp = np.load(ROOT / "fold_predictions.npz")
    d["pm"], d["pt"] = fp["pm"], fp["pt"]
    G = F.load_game_features()
    X = F.align(G, d)
    for c in F.FEATURES:
        d[c] = X[c].to_numpy()
    d["dn"] = (d.neutral_fix.astype(float) - d.neutral_old).fillna(0)
    d["host"] = d.away_is_host.astype(float).fillna(0)
    # Kaggle-only selection index (what the best model's table gives) for the lineup comparison
    L = pd.read_parquet(PRIV / "tables/lineups.parquet")
    Wk = BL.selection(L[L.src.eq(1)], d)
    d = d.merge(Wk.rename(columns={"sel_h": "selk_h", "sel_a": "selk_a"}), on="source_ref", how="left")
    d["dsel_k"] = d.selk_h - d.selk_a
    # stale regulars: history frozen at 18 Oct 2026 (the best model's committed table), lineups of later games scored
    from datetime import date as _date
    Ws = BL.selection(L, d, hist_until=_date(2026, 10, 18).toordinal())
    d = d.merge(Ws.rename(columns={"sel_h": "sels_h", "sel_a": "sels_a"}), on="source_ref", how="left")
    d["dsel_s"] = d.sels_h - d.sels_a
    d["per"] = np.where(d.date <= "2022-12-31", "dev", np.where((d.date >= TEST_LO) & (d.date <= TEST_HI), "test", ""))
    ok = d.lane.eq("15s") & np.isfinite(d.pm) & np.isfinite(d.pt) & d.extra_time.fillna(0).eq(0) & (d.year >= 2010)
    return d[ok].copy()


def market_frame(d):
    G = pd.read_pickle(ROOT / "market/games_market.pkl")
    O = MK.orient(G)
    O = O[O.matched & O.ix.notna()].copy()
    full = M.load_games()
    O["source_ref"] = full.source_ref.to_numpy()[O.ix.astype(int).to_numpy()]
    cols = ["source_ref", "dn", "host", "ref_res_m", "ref_res_t", "ref_n", "dsel", "dsel_k", "dsel_s", "pm", "per"]
    O = O.drop(columns=[c for c in ("per",) if c in O]).merge(d[cols], on="source_ref", how="inner")
    return O


def main():
    rng = np.random.default_rng(SEED)
    d = frame()
    dev, te = d[d.per.eq("dev")], d[d.per.eq("test")]
    rows, coefs, cells = [], {}, 0

    def add(cell, family, metric, n, base, new, diff, coef, note=""):
        m, lo, hi = boot(diff, rng)
        rows.append(dict(cell=cell, family=family, metric=metric, period="test 2023-01-01..2026-12-15", n=int(n),
                         without=float(np.mean(base)) if n else np.nan, with_=float(np.mean(new)) if n else np.nan,
                         diff=m, lo=lo, hi=hi, coef=json.dumps(coef), note=note))

    sig = float(np.std((dev.margin - dev.pm).to_numpy()))
    # ---------------- N1 neutral, score model
    cells += 1
    A = dev[["dn", "host"]].to_numpy(float)
    r = (dev.margin - dev.pm).to_numpy(float)
    b = np.linalg.lstsq(A, r, rcond=None)[0] if np.abs(A).sum() > 0 else np.zeros(2)
    coefs["N1_margin"] = dict(dn=float(b[0]), host=float(b[1]), dev_games_changed=int((np.abs(A).sum(1) > 0).sum()))
    adj = te[["dn", "host"]].to_numpy(float) @ b
    aff = np.abs(te[["dn", "host"]].to_numpy(float)).sum(1) > 0
    e0, e1 = np.abs(te.margin - te.pm).to_numpy(), np.abs(te.margin - te.pm - adj).to_numpy()
    add("N1", "score model", "margin MAE (all test games)", len(te), e0, e1, e1 - e0, coefs["N1_margin"])
    add("N1", "score model", "margin MAE (games whose flag changed)", aff.sum(), e0[aff], e1[aff], (e1 - e0)[aff], coefs["N1_margin"])
    k = te.margin.ne(0).to_numpy()
    y = (te.margin > 0).to_numpy(float)
    p0, p1 = N.cdf(te.pm / sig), N.cdf((te.pm + adj) / sig)
    l0, l1 = ll(p0, y), ll(p1, y)
    add("N1", "score model", "winner log loss (normal approx., games whose flag changed)", (aff & k).sum(), l0[aff & k],
        l1[aff & k], (l1 - l0)[aff & k], coefs["N1_margin"])
    # ---------------- R1/R2 referee, score model
    for cell, tgt, pcol, feat in (("R1", "total", "pt", "ref_res_t"), ("R2", "margin", "pm", "ref_res_m")):
        cells += 1
        dv = dev[dev[feat].notna()]
        x, rr = dv[feat].to_numpy(float), (dv[tgt] - dv[pcol]).to_numpy(float)
        c = float((x @ rr) / (x @ x)) if len(dv) and (x @ x) > 0 else 0.0
        coefs[f"{cell}_{tgt}"] = dict(c=c, dev_games=int(len(dv)))
        tt = te[te[feat].notna()]
        e0 = np.abs(tt[tgt] - tt[pcol]).to_numpy()
        e1 = np.abs(tt[tgt] - tt[pcol] - c * tt[feat].to_numpy(float)).to_numpy()
        add(cell, "score model", f"{tgt} MAE (test games with a World Rugby referee)", len(tt), e0, e1, e1 - e0, coefs[f"{cell}_{tgt}"])
    # ---------------- L1 lineups, score model (best's frozen C4)
    cells += 1
    c4 = BEST["lineup_cells"]["C4"]
    a0, g0 = float(c4["c"]), float(c4["b"])
    tt = te[te.dsel.notna() | te.dsel_k.notna()]
    adj_new = np.where(tt.dsel.notna(), a0 + g0 * tt.dsel.fillna(0), 0.0)
    adj_old = np.where(tt.dsel_k.notna(), a0 + g0 * tt.dsel_k.fillna(0), 0.0)
    e0 = np.abs(tt.margin - tt.pm - adj_old).to_numpy()
    e1 = np.abs(tt.margin - tt.pm - adj_new).to_numpy()
    add("L1", "score model", "margin MAE, C4 on refreshed vs Kaggle-only lineups (test games with either)", len(tt), e0,
        e1, e1 - e0, dict(c=a0, g=g0))
    nw = (tt.dsel.notna() & tt.dsel_k.isna()).to_numpy()
    add("L1", "score model", "margin MAE, games with a selection index only after the refresh", nw.sum(), e0[nw], e1[nw],
        (e1 - e0)[nw], dict(c=a0, g=g0))
    k2 = tt.margin.ne(0).to_numpy()
    y2 = (tt.margin > 0).to_numpy(float)
    q0, q1 = ll(N.cdf((tt.pm + adj_old) / sig), y2), ll(N.cdf((tt.pm + adj_new) / sig), y2)
    add("L1", "score model", "winner log loss (normal approx.), games with an index only after the refresh",
        (nw & k2).sum(), q0[nw & k2], q1[nw & k2], (q1 - q0)[nw & k2], dict(c=a0, g=g0))
    late = (tt.date > "2026-10-18").to_numpy() & tt.dsel_s.notna().to_numpy() & tt.dsel.notna().to_numpy()
    adj_st = np.where(tt.dsel_s.notna(), a0 + g0 * tt.dsel_s.fillna(0), 0.0)
    e2 = np.abs(tt.margin - tt.pm - adj_st).to_numpy()
    add("L1", "score model", "margin MAE, games after 18 Oct 2026: regulars refreshed vs frozen at 18 Oct (live use)",
        late.sum(), e2[late], e1[late], (e1 - e2)[late], dict(c=a0, g=g0))
    # ---------------- market cells
    O = market_frame(d)
    Od, Ot = O[O.per.eq("dev")], O[O.per.eq("test")]
    def mcell(cell, fam, sub_dev, sub_te, off_f, y_f, feats, note=""):
        nonlocal cells
        cells += 1
        Xd = sub_dev[feats].fillna(0).to_numpy(float)
        th = fit_logit(off_f(sub_dev), Xd, y_f(sub_dev)) if len(sub_dev) else np.zeros(len(feats))
        coefs[f"{cell}"] = dict(zip(feats, map(float, th)), dev_games=int(len(sub_dev)))
        off = off_f(sub_te)
        yy = y_f(sub_te)
        p0 = 1 / (1 + np.exp(-off))
        p1 = 1 / (1 + np.exp(-(off + sub_te[feats].fillna(0).to_numpy(float) @ th)))
        l0, l1 = ll(p0, yy), ll(p1, yy)
        add(cell, fam, "log loss at the consensus closing line" + note, len(sub_te), l0, l1, l1 - l0, coefs[cell])
    hsel = lambda t: t[t.L.notna() & t.sp_avg_h.notna() & np.isfinite(MK.settle(t.margin + t.L))]
    tsel = lambda t: t[t.to_line.notna() & t.to_avg_a.notna() & np.isfinite(MK.settle(t.total - t.to_line))]
    wsel = lambda t: t[t.h2h_ph.notna() & t.margin.ne(0) & t.margin.notna()]
    offh = lambda t: lg(devig(t.sp_avg_h, t.sp_avg_aw))
    yh = lambda t: MK.settle(t.margin + t.L)
    offt = lambda t: lg(devig(t.to_avg_a, t.to_avg_b))
    yt = lambda t: MK.settle(t.total - t.to_line)
    offw = lambda t: lg((t.h2h_ph / (t.h2h_ph + t.h2h_pa)).to_numpy(float))
    yw = lambda t: (t.margin > 0).to_numpy(float)
    mcell("N2", "WINNER", wsel(Od), wsel(Ot), offw, yw, ["dn", "host"])
    # L2: WINNER 2-way market + best's frozen C3 term on refreshed vs Kaggle-only selection index
    cells += 1
    c3 = BEST["lineup_cells"]["C3"]
    w = wsel(Ot)
    w = w[w.dsel.notna() | w.dsel_k.notna()]
    o = offw(w)
    z1 = o + np.where(w.dsel.notna(), c3["c"] + c3["b"] * w.dsel.fillna(0), 0.0)
    z0 = o + np.where(w.dsel_k.notna(), c3["c"] + c3["b"] * w.dsel_k.fillna(0), 0.0)
    l0, l1 = ll(1 / (1 + np.exp(-z0)), yw(w)), ll(1 / (1 + np.exp(-z1)), yw(w))
    add("L2", "WINNER", "log loss, market 2-way + C3 on refreshed vs Kaggle-only lineups", len(w), l0, l1, l1 - l0,
        dict(c=c3["c"], b=c3["b"]))
    mcell("N3", "HANDICAP", hsel(Od), hsel(Ot), offh, yh, ["dn", "host"])
    f = lambda t: t[t.ref_res_t.notna()]
    mcell("R3", "TOTAL", f(tsel(Od)), f(tsel(Ot)), offt, yt, ["ref_res_t"], " (games with a referee)")
    f = lambda t: t[t.ref_res_m.notna()]
    mcell("R4", "HANDICAP", f(hsel(Od)), f(hsel(Ot)), offh, yh, ["ref_res_m"], " (games with a referee)")
    R = pd.DataFrame(rows).rename(columns={"with_": "with"})
    R["cells_tried"] = cells
    (HERE / "results").mkdir(exist_ok=True)
    R.to_csv(HERE / "results/improve_compare.csv", index=False)
    (HERE / "params").mkdir(exist_ok=True)
    coefs["sigma_margin_dev"] = sig
    coefs["C4"] = dict(c=float(BEST["lineup_cells"]["C4"]["c"]), b=float(BEST["lineup_cells"]["C4"]["b"]),
                       note="best model's frozen C4 (margin points per unit dsel), unchanged")
    coefs["C3"] = dict(c=float(BEST["lineup_cells"]["C3"]["c"]), b=float(BEST["lineup_cells"]["C3"]["b"]),
                       note="best model's frozen C3 (WINNER logit per unit dsel), unchanged")
    coefs["K_REF"] = F.K_REF
    # deployment rule fixed in advance: a term is recommended only if its test interval is below 0 on its own family
    best = {r["cell"]: r for r in rows if r["hi"] == r["hi"]}
    coefs["recommended"] = {c: bool(R[R.cell.eq(c)].hi.max() < 0) for c in sorted(R.cell.unique())}
    (HERE / "params/coefs.json").write_text(json.dumps(coefs, indent=1))
    pd.set_option("display.width", 250)
    print(R[["cell", "family", "metric", "n", "without", "with", "diff", "lo", "hi"]].to_string())
    print(json.dumps(coefs, indent=1))


if __name__ == "__main__":
    main()
