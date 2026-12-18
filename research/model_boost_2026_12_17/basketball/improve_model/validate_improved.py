"""Out-of-time comparison of the improved basketball model against best/predict_best.py on the same held-out games, the
one-time test of the improved opening-total rule, and the deployable parameters.  MODEL agent, 18 December 2026.

    python validate_improved.py      # results/improve_compare.csv, results/improve_rule_test.json,
                                     # results/improve_by_year.csv, params/improved_params.json

Protocol (choices frozen in params/improved_dev.json by develop_improved.py from development years only):
  * test years as in validate_best.py: NBA 1 Jan 2023 - 15 Dec 2026, NCAA 2024-25/2025-26 (ESPN DraftKings), WNBA 2026;
  * the improved residual is refitted each 1 January on every earlier game with that line (development years plus
    earlier test years; NBA fits use the lagged availability shift), then predicts that calendar year's games;
  * predict_best's p is computed exactly as validate_best.py does (market blend with the market agent's frozen weights
    where it is used, else the market), for the same availability information;
  * scenarios: "Price, no Out" (lagged availability), "Price + Out" (official game-day report from 19 Oct 2021, as
    validate_best.py), "Price + Out (eve report)" (evening-before report: what is known when openers are posted),
    "no Price" (market 0.5 at the line);
  * difference = log loss (or Brier) of improved minus predict_best, per game, x1000; 95% interval from 2,000 game
    bootstrap resamples (seed fixed).  Negative = improved is better.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import frames as FR  # noqa: E402
import improve_lib as IL  # noqa: E402

sys.path.insert(0, str(HERE.parent / "market"))
import market_models as MM  # noqa: E402

RES = HERE / "results"
PAR = HERE / "params"
SEED = 20261218
DEC110 = 1 + 100 / 110
SCEN = {"NBA": {"Price, no Out": "lag", "Price + Out": "rep_day", "Price + Out (eve report)": "rep_eve",
                "no Price": "lag", "Price, player state stale (no availability)": "base"},
        "NCAA": {"Price, no Out": "base", "no Price": "base"}, "WNBA": {"Price, no Out": "base", "no Price": "base"}}


def X(f, cols):
    return np.column_stack([f["F_" + c].to_numpy(float) for c in cols])


def rolling(lab, fam, when, cell, train_lab=None):
    """{variant: p array} for every row of frames(lab, fam, when): each calendar year predicted by a fit on all
    earlier years of train_lab's frame (default lab) with the cell's features and penalty."""
    train_lab = train_lab or lab
    tv = "lag" if train_lab == "NBA" else "base"
    ft = FR.frames(train_lab, fam, when)[tv]
    fr = FR.frames(lab, fam, when)
    cols, lam = cell["cols"], cell["lam"]
    out = {v: np.full(len(f), np.nan) for v, f in fr.items()}
    fits = {}
    yt = ft.y.to_numpy()
    for yr in sorted(fr[next(iter(fr))].year.unique()):
        tr = (ft.year < yr).to_numpy()
        if tr.sum() < 500:
            continue
        w = None if not cell.get("half_life_years") else 0.5 ** ((yr - 1 - ft.year.to_numpy()[tr]) / cell["half_life_years"])
        m = IL.OffsetLogit(cols, lam).fit(X(ft.loc[tr], cols), IL.logit(ft.pmk.to_numpy()[tr]), yt[tr], w)
        fits[int(yr)] = m.export()
        for v, f in fr.items():
            te = (f.year == yr).to_numpy()
            out[v][te] = IL.sig(IL.logit(f.pmk.to_numpy()[te]) + m.f(X(f.loc[te], cols)))
    return out, fits


def p_no_price(f, cell_or_none, fit_by_year, best_weights):
    """p with the market at 0.5: improved (rolling fits) and predict_best (blend at 0.5 where used, else 0.5)"""
    half = np.full(len(f), 0.5)
    imp = half.copy()
    if cell_or_none is not None:
        for yr, m in fit_by_year.items():
            te = (f.year == yr).to_numpy()
            feats = {c: f["F_" + c].to_numpy()[te] for c in m["cols"]}
            imp[te] = IL.apply_export(m, feats, half[te])
    return imp


def main():
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    dev = json.loads((PAR / "improved_dev.json").read_text())
    rows, by_year, deploy, calib = [], [], {}, []
    rule_out = {}
    for lab in ("NBA", "NCAA", "WNBA"):
        for fam in ("S", "T"):
            for when in ("close", "open"):
                key = f"{lab}|{fam}|{when}"
                fr = FR.frames(lab, fam, when)
                ids = [tuple(f.game_id) for f in fr.values()]
                assert all(i == ids[0] for i in ids), "variant frames not aligned"
                if lab == "WNBA":
                    tr = dev["wnba_transfer"][f"{fam}|{when}"]
                    cell = dev["cells"][f"NBA|{fam}|{when}"] if tr["wnba_borrows"] else None
                    train_lab = "NBA"
                else:
                    cell = dev["cells"][key] if dev["cells"][key]["use"] else None
                    train_lab = lab
                if cell is not None:
                    pimp, fits = rolling(lab, fam, when, cell, train_lab)
                    # deployable weights: fit on every game through the last date (train_lab's frame)
                    tv = "lag" if train_lab == "NBA" else "base"
                    ft = FR.frames(train_lab, fam, when)[tv]
                    hl = cell.get("half_life_years")
                    w = None if not hl else 0.5 ** ((ft.year.max() - ft.year.to_numpy()) / hl)
                    m = IL.OffsetLogit(cell["cols"], cell["lam"]).fit(X(ft, cell["cols"]), IL.logit(ft.pmk.to_numpy()),
                                                                     ft.y.to_numpy(), w)
                    deploy[key] = {**m.export(), "features": cell["features"], "half_life_years": hl, "trained_on": train_lab,
                                   "rows": int(len(ft)), "last_date": str(ft.date.max())[:10],
                                   "fits_by_year": fits}
                else:
                    pimp, fits = {v: f.pmk.to_numpy().copy() for v, f in fr.items()}, {}
                for scen, v in SCEN[lab].items():
                    f = fr[v]
                    test = f.period.eq("test").to_numpy()
                    y = f.y.to_numpy()
                    if scen == "no Price":
                        pb = f.p_best.to_numpy()
                        # predict_best without Price: the blend at market 0.5 where used, else 0.5
                        import validate_best as VB
                        bl, use = VB.blend_vec(f.assign(pmk=0.5), lab, fam, when, FR.COMP[lab])
                        pb = bl if (bl is not None and use) else np.full(len(f), 0.5)
                        pi = p_no_price(f, cell, fits, None)
                        mk = np.full(len(f), 0.5)
                    else:
                        pb, pi, mk = f.p_best.to_numpy(), pimp[v], f.pmk.to_numpy()
                    if scen == "Price + Out (eve report)" and when == "close":
                        continue
                    gap = np.abs(f.L_close.to_numpy() - f.L_open.to_numpy())
                    for sub, msk in (("all", test), ("real prices", test & f.price_real.to_numpy()),
                                     ("since injury reports", test & (f.date.astype(str) >= FR.REP_START).to_numpy()),
                                     ("data check: open-close gap <= 4", test & (gap <= 4)),
                                     ("data check: open-close gap <= 6", test & (gap <= 6))):
                        if sub == "since injury reports" and lab != "NBA":
                            continue
                        if sub.startswith("data check") and when != "open":
                            continue
                        ok = msk & np.isfinite(pi)
                        if ok.sum() < 50:
                            continue
                        li, lb, lm = IL.ll(pi[ok], y[ok]), IL.ll(pb[ok], y[ok]), IL.ll(mk[ok], y[ok])
                        bi, bb = (pi[ok] - y[ok]) ** 2, (pb[ok] - y[ok]) ** 2
                        d = li - lb
                        lo, hi = IL.boot_ci(d, rng)
                        blo, bhi = IL.boot_ci(bi - bb, rng)
                        mlo, mhi = IL.boot_ci(li - lm, rng)
                        rows.append({"comp": lab, "family": "HANDICAP" if fam == "S" else "TOTAL", "line": when,
                                     "scenario": scen, "subset": sub, "n": int(ok.sum()),
                                     "improved_used": cell is not None,
                                     "improved_features": cell["features"] if cell else "market",
                                     "best_blend_used": bool(f.best_blend_used.iloc[0]),
                                     "logloss_improved": float(li.mean()), "logloss_best": float(lb.mean()),
                                     "logloss_market": float(lm.mean()),
                                     "d_logloss_improved_minus_best_x1000": 1000 * float(d.mean()),
                                     "d_lo_x1000": 1000 * lo, "d_hi_x1000": 1000 * hi,
                                     "brier_improved": float(bi.mean()), "brier_best": float(bb.mean()),
                                     "d_brier_x1000": 1000 * float((bi - bb).mean()), "d_brier_lo_x1000": 1000 * blo,
                                     "d_brier_hi_x1000": 1000 * bhi,
                                     "d_logloss_improved_minus_market_x1000": 1000 * float((li - lm).mean()),
                                     "dm_lo_x1000": 1000 * mlo, "dm_hi_x1000": 1000 * mhi,
                                     "d_logloss_best_minus_market_x1000": 1000 * float((lb - lm).mean())})
                        if sub == "all" and scen == "Price, no Out" and cell is not None:
                            q = np.clip((pi[ok] * 10).astype(int), 0, 9)
                            for k in np.unique(q):
                                calib.append({"comp": lab, "family": fam, "line": when, "p_bin": f"{k / 10:.1f}-{(k + 1) / 10:.1f}",
                                              "n": int((q == k).sum()), "p_improved_mean": float(pi[ok][q == k].mean()),
                                              "p_best_mean": float(pb[ok][q == k].mean()),
                                              "market_mean": float(mk[ok][q == k].mean()), "y_mean": float(y[ok][q == k].mean())})
                        if sub == "all":
                            for yr in sorted(f.year[ok].unique()):
                                yy = ok & (f.year == yr).to_numpy()
                                by_year.append({"comp": lab, "family": fam, "line": when, "scenario": scen,
                                                "year": int(yr), "n": int(yy.sum()),
                                                "d_improved_minus_best_x1000": 1000 * float(
                                                    (IL.ll(pi[yy], y[yy]) - IL.ll(pb[yy], y[yy])).mean()),
                                                "d_improved_minus_market_x1000": 1000 * float(
                                                    (IL.ll(pi[yy], y[yy]) - IL.ll(mk[yy], y[yy])).mean())})
                # the improved opening-total rule: frozen tau, tested once (Price, no Out = deployable without Out)
                if key == "NBA|T|open" and cell is not None and "rule" in cell:
                    f = fr["lag"]
                    te = f.period.eq("test").to_numpy() & np.isfinite(pimp["lag"])
                    fo = f.loc[te].reset_index(drop=True)
                    p = pimp["lag"][te]
                    tau = cell["rule"]["tau"]
                    ev_h, ev_a = p * fo.d1.to_numpy() - 1, (1 - p) * fo.d2.to_numpy() - 1
                    side = np.where(ev_h >= ev_a, 1, 0)
                    take = np.maximum(ev_h, ev_a) >= tau * DEC110 - 1
                    yv = fo.y.to_numpy()
                    win = np.where(side == 1, yv, 1 - yv)
                    dec = np.where(side == 1, fo.d1, fo.d2)
                    ret = np.where(win == 1, dec - 1, -1.0)
                    b = pd.DataFrame({"game_id": fo.game_id, "win": win, "ret": ret, "dec": dec,
                                      "q_side": np.where(side == 1, fo.pmk, 1 - fo.pmk),
                                      "price_real": fo.price_real})[take]
                    s = MM.summ(b, "improved_open_total_rule", tau=tau)
                    s["n_test_games"] = int(len(fo))
                    s["real_price_share"] = float(b.price_real.mean())
                    s["status_by_interval"] = ("BET" if s.get("ret_lo", -1) > 0 else
                                               ("WATCH" if s.get("ret", -1) > 0 else "NO BET"))
                    # data audit (after the one test; uses the closing line, so descriptive only, never a rule):
                    # how much of the result comes from openers that sit far from the close
                    gapb = np.abs(fo.L_close.to_numpy() - fo.L.to_numpy())[take]
                    tow = np.where(side == 1, fo.L_close - fo.L, fo.L - fo.L_close)[take]
                    s["audit"] = {"bets_gap_ge_6_share": float(np.mean(gapb >= 6)),
                                  "test_games_gap_ge_6_share": float(np.mean(np.abs(fo.L_close - fo.L) >= 6)),
                                  "dev_games_gap_ge_6_share": float(np.mean(np.abs(f.L_close - f.L)[f.period.eq("dev")] >= 6)),
                                  "close_moved_toward_bet_share": float(np.mean(tow > 0)),
                                  "mean_move_toward_bet_pts": float(np.mean(tow))}
                    for lim in (2, 4, 6):
                        bb = b.loc[gapb <= lim]
                        ss = MM.summ(bb, f"gap<={lim}", B=200_000)
                        s["audit"][f"bets_gap_le_{lim}"] = {k: ss.get(k) for k in ("bets", "hit", "ret", "ret_lo", "ret_hi")}
                    s["status"] = "WATCH" if s["status_by_interval"] == "BET" else s["status_by_interval"]
                    s["status_reason"] = ("the frozen interval is above 0, but the audit shows the return rests on "
                                          "openers far from the close (data quality of ESPN core 'open' lines "
                                          "unverified); held at WATCH until openers are verified or recorded live")
                    rule_out = {"rule": cell["rule"], "test": s,
                                "n_models_and_rules_tried_dev": dev["n_models_and_rules_tried_dev"],
                                "tested_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
                print(key, "done", round(time.time() - t0), "s", flush=True)
    # WNBA: the pre-registered NBA->WNBA transfer is deployed only if its first out-of-sample check did not make the
    # log loss worse than the market's (a rule written after seeing it; it can only revert WNBA to predict_best's p)
    for key, d in deploy.items():
        d["deployed"] = True
        if key.startswith("WNBA"):
            rr = [r for r in rows if r["comp"] == "WNBA" and r["line"] == key.split("|")[2]
                  and r["family"] == ("HANDICAP" if key.split("|")[1] == "S" else "TOTAL")
                  and r["scenario"] == "Price, no Out" and r["subset"] == "all"]
            worse = rr and rr[0]["d_logloss_improved_minus_market_x1000"] > 0
            d["deployed"] = not worse
            if worse:
                d["not_deployed_reason"] = (f"NBA->WNBA transfer: log loss {rr[0]['d_logloss_improved_minus_market_x1000']:+.1f} "
                                            f"per 1,000 against the market on {rr[0]['n']} WNBA 2026 games (interval "
                                            f"{rr[0]['dm_lo_x1000']:+.1f} to {rr[0]['dm_hi_x1000']:+.1f}); p stays the market's")
    for r in rows:
        k = f"{r['comp']}|{'S' if r['family'] == 'HANDICAP' else 'T'}|{r['line']}"
        r["deployed"] = bool(deploy.get(k, {}).get("deployed", False))
    pd.DataFrame(calib).to_csv(RES / "improve_calibration.csv", index=False)
    R = pd.DataFrame(rows)
    R.to_csv(RES / "improve_compare.csv", index=False)
    pd.DataFrame(by_year).to_csv(RES / "improve_by_year.csv", index=False)
    (RES / "improve_rule_test.json").write_text(json.dumps(rule_out, indent=1, default=float))
    out = {"created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "pace_mu": dev["pace_mu"], "cells": deploy,
           "rule": {**rule_out.get("rule", {}), "status": rule_out.get("test", {}).get("status"),
                    "test": {k: rule_out.get("test", {}).get(k) for k in ("bets", "hit", "ret", "ret_lo", "ret_hi")}},
           "dev_selection": {k: {kk: c[kk] for kk in ("features", "lam", "use", "dev_gain_vs_market_x1000",
                                                     "dev_gain_of_predict_best_form_x1000")}
                             for k, c in dev["cells"].items()},
           "wnba_transfer": dev["wnba_transfer"]}
    (PAR / "improved_params.json").write_text(json.dumps(out, indent=1, default=float))
    print(R.loc[R.subset.eq("all"), ["comp", "family", "line", "scenario", "n", "improved_features",
                                     "d_logloss_improved_minus_best_x1000", "d_lo_x1000", "d_hi_x1000",
                                     "d_logloss_improved_minus_market_x1000", "d_logloss_best_minus_market_x1000"]]
          .round(3).to_string())
    print(json.dumps(rule_out.get("test", {}), indent=1, default=float))
    print("done", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
