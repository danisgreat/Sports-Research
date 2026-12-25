#!/usr/bin/env python3
"""Improvement round (18 December 2026), MODEL agent, Australian rules: the market-anchored residual, re-chosen.

    OMP_NUM_THREADS=1 python3 market_improve.py dev     # development choice only (writes results/improve_dev_choice.csv/json)
    OMP_NUM_THREADS=1 python3 market_improve.py test    # the frozen choice, run ONCE on the test years -> improve_compare.csv

Test bed = the one best/validate_best.py used (Betfair Exchange closing ladders, AFL + AFLW 2021-2026, private tables of
../market/market.py). Development = games to 31 Aug 2024, test = 1 Sep 2024 - Dec 2026 (the market round's split).
For each game x market: P(up) = sig(a + b (x - s)), where (a, b) is the market's own ladder at the snapshot and s is a
residual shift in points, s = w . z, fitted by penalised maximum likelihood on development rows.

Candidates (all counted, chosen per market family on development only by leave-one-season-out log loss):
  HANDICAP  H1 gap2 pooled          s = w * (improved projection - market median), one slope for AFL and AFLW
            H2 gap2 partial pooling H1 + an AFLW slope deviation (ridge = hierarchical shrinkage towards the pooled slope)
            H3 gap2 + selection     H1 + team-selection change (player values of the played 22 vs the last 5 games, AFL)
            H4 gap2 + venue/travel  H1 + interstate, km and ground-familiarity differences
            H5 gap  pooled          H1 with the old boost projection (isolates the projection change)
            H6 gap2 + intercepts    H1 + home intercept per competition. CONTAMINATED for AFLW: the best round already
                                    looked at the AFLW home-cover rate on the test years, so H6 is reported for
                                    transparency and is NOT eligible for the switch.
  TOTAL     T1 gap2 pooled; T2 weather (rain, rain before the bounce, wind, cold) vs the close; T3 T1 + T2
  BOTH      K1 calibration near the line: slope multiplier c on the ladder, P = sig(c (a + b x)) (with the chosen shift)
Baseline = best/predict_best.py's formula (validate_best.component_probs "best": R1p for AFL handicap, the market elsewhere).
Switch rule (frozen before the test): a family uses the candidate with the lowest LOSO development log loss if that is
below best's own development log loss (in-sample for best: favours staying with best); else best's choice is kept.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
sys.path[:0] = [SPORT, os.path.join(SPORT, "market"), os.path.join(SPORT, "best"), HERE]
import validate_best as VB  # noqa: E402

PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/australian_rules")
OUT = os.path.join(PRIV, "improve_model")
RES = os.path.join(HERE, "results")
LAMS = (0.0, 0.3, 3.0, 30.0)

CANDS = {
    "HANDICAP": {
        "H1_gap2_pooled": ["gap2"],
        "H2_gap2_partial_pool": ["gap2", "gap2_w"],
        "H3_gap2_selection": ["gap2", "pv_dev"],
        "H4_gap2_venue": ["gap2", "inter_diff", "km_diff", "fam_diff"],
        "H5_gap_pooled": ["gap"],
        "H6_gap2_intercepts_CONTAMINATED": ["gap2", "one_afl", "one_aflw"],
    },
    "TOTAL": {
        "T1_gap2_pooled": ["gap2"],
        "T2_weather": ["wx_rain", "wx_rpre", "wx_wind", "wx_cold"],
        "T3_gap2_weather": ["gap2", "wx_rain", "wx_rpre", "wx_wind", "wx_cold"],
    },
}
NOT_ELIGIBLE = {"H6_gap2_intercepts_CONTAMINATED"}


def _sig(z):
    return 1 / (1 + np.exp(-z))


def _ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def build_rows() -> pd.DataFrame:
    r = VB.market_rows()
    t = pd.read_csv(os.path.join(PRIV, "market", "table.csv")).set_index("gi")
    p = pd.read_csv(os.path.join(OUT, "proj2.csv.gz"))
    p["key"] = p.comp + "|" + p.date + "|" + p.home + "|" + p.away
    p = p.set_index("key")
    key = r.gi.map(t.comp + "|" + t.date + "|" + t.home + "|" + t.away)
    hc = (r.fam == "HANDICAP").to_numpy()
    r["proj2"] = np.where(hc, key.map(p.proj2_m), key.map(p.proj2_t))
    assert np.allclose(np.where(hc, key.map(p.boost_m), key.map(p.boost_t)), r.proj)
    med = -r.a / r.b
    r["med"] = med
    r["gap"] = r.proj - med
    r["gap2"] = r.proj2 - med
    r["aflw_"] = (r.comp == "AFLW").astype(float)
    r["gap2_w"] = r.gap2 * r.aflw_
    r["one_afl"] = 1 - r.aflw_
    r["one_aflw"] = r.aflw_
    for c in ("pv_dev", "wx_rain", "wx_wind"):
        r[c] = key.map(p[c]).fillna(0.0).to_numpy()
    r["pv_dev"] = r.pv_dev * 100 / 50.0                     # per 50 value units
    # weather columns of proj2 are scaled by the boost total / 100; rebuild raw-ish versions for the close residual
    tt = r.gi.map(t.model_t).to_numpy(float) / 100.0
    r["wx_rain"] = r.wx_rain / tt
    r["wx_wind"] = r.wx_wind / tt
    wx = pd.read_csv(os.path.join(PRIV, "best", "tables", "weather_games.csv"))
    wx["key"] = wx.comp + "|" + wx.date.astype(str) + "|" + wx.home + "|" + wx.away
    wx = wx.drop_duplicates("key").set_index("key")
    roof = key.map(wx.roofed).fillna(0).to_numpy() > 0
    r["wx_rpre"] = np.where(roof, 0.0, np.log1p(key.map(wx.obs_rain_pre).fillna(0).to_numpy(float)))
    r["wx_cold"] = np.where(roof, 0.0, np.clip(12.0 - key.map(wx.obs_temp).fillna(15).to_numpy(float), 0, None)) / 10.0
    for c in ("inter_diff", "km_diff", "fam_diff"):
        r[c] = r.gi.map(t[c]).fillna(0.0).to_numpy(float)
    r["season"] = np.where(r.date < "2024-09-01", r.year, 2099)
    return r


def fit_shift(R: pd.DataFrame, cols: list[str], lam: float, temp: bool = False):
    """Penalised ML of s = w.z (points) with P = sig(c*(a + b (x - s))); c = 1 unless temp."""
    Z = R[cols].to_numpy(float) if cols else np.zeros((len(R), 0))
    a, b, x, y = (R[c].to_numpy(float) for c in ("a", "b", "x", "up"))
    sd = Z.std(axis=0) + 1e-9 if cols else np.ones(0)
    k = Z.shape[1]

    def f(th):
        w = th[:k] / sd if k else th[:0]
        c = np.exp(th[k]) if temp else 1.0
        s = Z @ w if k else 0.0
        z = c * (a + b * (x - s))
        p = _sig(z)
        return _ll(p, y).mean() + lam / 1000.0 * float(np.sum(th[:k] ** 2))

    th0 = np.zeros(k + (1 if temp else 0))
    res = minimize(f, th0, method="L-BFGS-B")
    w = res.x[:k] / sd if k else np.zeros(0)
    c = float(np.exp(res.x[k])) if temp else 1.0
    return dict(cols=cols, w=w.tolist(), c=c, lam=lam)


def apply_shift(R: pd.DataFrame, m: dict) -> np.ndarray:
    a, b, x = (R[c].to_numpy(float) for c in ("a", "b", "x"))
    s = R[m["cols"]].to_numpy(float) @ np.array(m["w"]) if m["cols"] else 0.0
    return _sig(m.get("c", 1.0) * (a + b * (x - s)))


def best_probs(R: pd.DataFrame, sd_dev: dict) -> np.ndarray:
    choice = json.load(open(os.path.join(SPORT, "best", "results", "best_choice.json")))["choice"]
    probs, _ = VB.component_probs(R.reset_index(drop=True), choice, sd_dev)
    return probs["best"], probs


def loso(R: pd.DataFrame, cols, lam, temp=False) -> float:
    ll = []
    for s in sorted(R.season.unique()):
        tr, te = R[R.season != s], R[R.season == s]
        m = fit_shift(tr, cols, lam, temp)
        ll.append(_ll(apply_shift(te, m), te.up.to_numpy(float)))
    return float(np.concatenate(ll).mean())


def cmd_dev():
    r = build_rows()
    r.to_csv(os.path.join(OUT, "rows_improve.csv.gz"), index=False)
    close = r[r.snap == "close"].reset_index(drop=True)
    dev = close[close.dev].reset_index(drop=True)
    sd_dev = json.load(open(os.path.join(SPORT, "best", "results", "best_choice.json")))["sd_dev"]
    pb, _ = best_probs(dev, sd_dev)
    rows, choice = [], {}
    for fam, cands in CANDS.items():
        D = dev[dev.fam == fam].reset_index(drop=True)
        mfam = (dev.fam == fam).to_numpy()
        best_ll = float(_ll(pb[mfam], dev.up.to_numpy(float)[mfam]).mean())
        rows.append(dict(market=fam, candidate="BEST (current best/predict_best.py)", lam=None, dev_rows=len(D),
                         dev_logloss_loso=best_ll, note="in-sample development log loss (its R1p was fitted on these rows)"))
        rows.append(dict(market=fam, candidate="MARKET alone", lam=None, dev_rows=len(D),
                         dev_logloss_loso=float(_ll(D.mkt_p.to_numpy(float), D.up.to_numpy(float)).mean())))
        tried = []
        for name, cols in cands.items():
            for lam in LAMS:
                ll = loso(D, cols, lam)
                rows.append(dict(market=fam, candidate=name, lam=lam, dev_rows=len(D), dev_logloss_loso=ll))
                if name not in NOT_ELIGIBLE:
                    tried.append((ll, name, lam))
                print(fam, name, lam, round(ll, 5), flush=True)
        ll, name, lam = min(tried)
        # calibration near the line on top of the chosen shift
        llk = loso(D, cands[name], lam, temp=True)
        rows.append(dict(market=fam, candidate=f"K1_calibration+{name}", lam=lam, dev_rows=len(D), dev_logloss_loso=llk))
        temp = llk < ll
        if temp:
            ll = llk
        use = ll < best_ll
        m = fit_shift(D, cands[name], lam, temp) if use else None
        choice[fam] = dict(use_improved=use, candidate=(("K1+" if temp else "") + name) if use else "best", lam=lam,
                           dev_logloss=ll, dev_logloss_best=best_ll, model=m)
        print("CHOICE", fam, choice[fam], flush=True)
    pd.DataFrame(rows).to_csv(os.path.join(RES, "improve_dev_candidates.csv"), index=False)
    json.dump(dict(frozen="2026-12-18, before the test run", rule=__doc__.split("Switch rule")[1].strip(), choice=choice,
                   n_candidates=int(sum(len(c) for c in CANDS.values()) * len(LAMS) + 2)),
              open(os.path.join(RES, "improve_frozen.json"), "w"), indent=1)


def boot(lb, lc, gid, B=4000, seed=17):
    """Game bootstrap of mean(lb - lc)."""
    g = pd.factorize(gid)[0]
    G = g.max() + 1
    rng = np.random.default_rng(seed)
    dsum = np.bincount(g, weights=lb - lc, minlength=G)
    cnt = np.bincount(g, minlength=G)
    idx = rng.integers(0, G, (B, G))
    est = dsum[idx].sum(axis=1) / cnt[idx].sum(axis=1)
    return float((lb - lc).mean()), float(np.quantile(est, 0.025)), float(np.quantile(est, 0.975))


def improved_probs(R: pd.DataFrame, fr: dict, pbest: np.ndarray, no_price=False) -> np.ndarray:
    p = pbest.copy()
    for fam, ch in fr["choice"].items():
        if not ch["use_improved"]:
            continue
        m = (R.fam == fam).to_numpy()
        Rf = R[m].copy()
        if no_price:      # the request line read as the market's 50% point: a = -b x, median = x
            Rf["a"] = -Rf.b * Rf.x
            for c in ("gap", "gap2"):
                Rf[c] = (Rf.proj if c == "gap" else Rf.proj2) - Rf.x
            Rf["gap2_w"] = Rf.gap2 * Rf.aflw_
        p[m] = apply_shift(Rf, ch["model"])
    return p


def cmd_test():
    fr = json.load(open(os.path.join(RES, "improve_frozen.json")))
    r = pd.read_csv(os.path.join(OUT, "rows_improve.csv.gz"))
    sd_dev = json.load(open(os.path.join(SPORT, "best", "results", "best_choice.json")))["sd_dev"]
    out = []
    for snap, bed in (("close", "Betfair close line, price known"), ("close_noprice", "Betfair close line, no price (line = 50% point)"),
                      ("early", "60-minute line, its own price")):
        R = r[r.snap == ("early" if snap == "early" else "close")].reset_index(drop=True)
        pb_all, probs = best_probs(R, sd_dev)
        pb = probs["best_no_price"] if snap == "close_noprice" else pb_all
        pi = improved_probs(R, fr, pb_all, no_price=(snap == "close_noprice"))
        if snap == "close_noprice":
            pi = np.where(np.isin(R.fam, [f for f, c in fr["choice"].items() if c["use_improved"]]), pi, pb)
        y = R.up.to_numpy(float)
        for per, pm in (("dev 2021-Aug 2024", R.dev.to_numpy(bool)), ("test Sep 2024-2026", ~R.dev.to_numpy(bool))):
            for comp in ("AFL", "AFLW", "ALL"):
                for fam in ("HANDICAP", "TOTAL", "BOTH"):
                    m = pm & ((R.comp == comp).to_numpy() if comp != "ALL" else True) & \
                        ((R.fam == fam).to_numpy() if fam != "BOTH" else True)
                    if m.sum() < 20:
                        continue
                    lb, li = _ll(pb[m], y[m]), _ll(pi[m], y[m])
                    dlt, lo, hi = boot(li, lb, R.gi.to_numpy()[m])
                    out.append(dict(test_bed=bed, period=per, comp=comp, market=fam, rows=int(m.sum()),
                                    games=int(R.gi[m].nunique()), logloss_best=float(lb.mean()), logloss_improved=float(li.mean()),
                                    improved_minus_best=dlt, ci_lo=lo, ci_hi=hi,
                                    brier_best=float(((pb[m] - y[m]) ** 2).mean()), brier_improved=float(((pi[m] - y[m]) ** 2).mean()),
                                    logloss_market=float(_ll(R.mkt_p.to_numpy(float)[m], y[m]).mean()) if snap != "close_noprice" else 0.6931471805599453))
    df = pd.DataFrame(out)
    df.to_csv(os.path.join(RES, "improve_compare_market.csv"), index=False)
    print(df.to_string())


if __name__ == "__main__":
    {"dev": cmd_dev, "test": cmd_test}[sys.argv[1]]()
