"""Development-years selection for the improved basketball residual model (MODEL agent, 18 December 2026).

    python develop_improved.py        # writes params/improved_dev.json and results/improve_dev_selection.csv

Only development years are read for any choice (NBA games to 31 Dec 2022, NCAA to the 2020-21 season):
  1. for every competition x family (spread S / total T) x line (close / open), every feature set in
     improve_lib.FEATURES and every penalty in improve_lib.PENALTIES is scored by an inner walk-forward: each
     development year from 2016 is predicted by a fit on all earlier development years (offset logistic on the market's
     logit; NBA rows use the lagged 'played the last game' availability shift, the only one known on all years);
  2. the lowest inner log loss wins; the cell uses the residual only if that gain over the market is above 0 (as in
     predict_best); otherwise p = market there;
  3. the betting rule (NBA opening totals only, the WATCH lead): the threshold tau with the best inner return with at
     least 150 bets, -110 assumed (development prices).  Frozen here, tested once in validate_improved.py;
  4. transfer check for the WNBA (no development lines exist): NBA-fitted weights applied to NCAA development years
     must beat the market there for the WNBA to borrow the NBA cell's weights; otherwise WNBA p = market.
The count of models and rules tried is recorded.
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
import frames as FR  # noqa: E402
import improve_lib as IL  # noqa: E402

INNER = {"NBA": range(2016, 2023), "NCAA": range(2016, 2022)}
TAUS = [0.5238, 0.53, 0.54, 0.55, 0.56]
DEC110 = 1 + 100 / 110
RES = HERE / "results"
PAR = HERE / "params"


def dev_frame(lab, fam, when):
    v = "lag" if lab == "NBA" else "base"
    f = FR.frames(lab, fam, when)[v]
    return f.loc[f.period.eq("dev")].reset_index(drop=True)


def Xof(f, cols):
    return np.column_stack([f["F_" + c].to_numpy(float) for c in cols])


def inner_oot(f, cols, lam, years, hl=None):
    p = np.full(len(f), np.nan)
    off = IL.logit(f.pmk.to_numpy())
    y = f.y.to_numpy()
    for yr in years:
        tr = (f.year < yr).to_numpy()
        te = (f.year == yr).to_numpy()
        if tr.sum() < 500 or te.sum() == 0:
            continue
        w = None if hl is None else 0.5 ** ((yr - 1 - f.year.to_numpy()[tr]) / hl)
        m = IL.OffsetLogit(cols, lam).fit(Xof(f.loc[tr], cols), off[tr], y[tr], w)
        p[te] = IL.sig(off[te] + m.f(Xof(f.loc[te], cols)))
    return p


def bets(p, f, tau):
    d1, d2, y = f.d1.to_numpy(), f.d2.to_numpy(), f.y.to_numpy()
    ev_h, ev_a = p * d1 - 1, (1 - p) * d2 - 1
    side = np.where(ev_h >= ev_a, 1, 0)
    take = np.maximum(ev_h, ev_a) >= tau * DEC110 - 1
    win = np.where(side == 1, y, 1 - y)
    dec = np.where(side == 1, d1, d2)
    ret = np.where(win == 1, dec - 1, -1.0)
    return take, side, win, ret


def main():
    t0 = time.time()
    RES.mkdir(exist_ok=True)
    PAR.mkdir(exist_ok=True)
    rows, cells, n_tried = [], {}, 0
    for lab in ("NBA", "NCAA"):
        for fam in ("S", "T"):
            for when in ("close", "open"):
                f = dev_frame(lab, fam, when)
                ev = f.year.isin(INNER[lab]).to_numpy()
                y = f.y.to_numpy()
                l_mk = IL.ll(f.pmk.to_numpy()[ev], y[ev]).mean()
                best = None
                for name, cols in IL.FEATURES.items():
                    if lab != "NBA" and "av" in cols and name in ("lp_av", "z_av"):
                        pass
                    for lam in IL.PENALTIES:
                        n_tried += 1
                        p = inner_oot(f, cols, lam, INNER[lab])
                        ok = ev & np.isfinite(p)
                        l = IL.ll(p[ok], y[ok]).mean()
                        rows.append({"comp": lab, "family": fam, "line": when, "features": name, "lam": lam,
                                     "n": int(ok.sum()), "logloss": l, "logloss_market": l_mk,
                                     "gain_vs_market_x1000": 1000 * (l_mk - l),
                                     "brier": float(np.mean((p[ok] - y[ok]) ** 2))})
                        if best is None or l < best[2]:
                            best = (name, lam, l, p)
                name, lam, l, p = best
                # recency: half-life weights (years) on the chosen form; kept only if better on development years
                hl_best = None
                for hl in (2.0, 4.0):
                    n_tried += 1
                    ph = inner_oot(f, IL.FEATURES[name], lam, INNER[lab], hl)
                    ok = ev & np.isfinite(ph)
                    lh = IL.ll(ph[ok], y[ok]).mean()
                    rows.append({"comp": lab, "family": fam, "line": when, "features": name, "lam": lam,
                                 "half_life_years": hl, "n": int(ok.sum()), "logloss": lh, "logloss_market": l_mk,
                                 "gain_vs_market_x1000": 1000 * (l_mk - lh)})
                    if lh < l:
                        l, p, hl_best = lh, ph, hl
                # the deployed predict_best residual (same fitter, inner walk-forward) for reference
                cur = {"NBA|S|close": "lp", "NBA|S|open": "line", "NBA|T|close": "lp", "NBA|T|open": "lp",
                       "NCAA|S|close": "lp", "NCAA|S|open": "line", "NCAA|T|close": "line", "NCAA|T|open": "line"}
                cur_rows = [r for r in rows if r["comp"] == lab and r["family"] == fam and r["line"] == when
                            and r["features"] == cur[f"{lab}|{fam}|{when}"]]
                cur_best = min(cur_rows, key=lambda r: r["logloss"])
                cell = {"features": name, "cols": IL.FEATURES[name], "lam": lam, "half_life_years": hl_best, "dev_inner_n": int(np.isfinite(p).sum()),
                        "dev_gain_vs_market_x1000": 1000 * (l_mk - l),
                        "dev_gain_of_predict_best_form_x1000": cur_best["gain_vs_market_x1000"],
                        "use": bool(l_mk - l > 0)}
                # final development fit (reference; the deployed weights are refitted each year, validate_improved.py)
                m = IL.OffsetLogit(IL.FEATURES[name], lam).fit(Xof(f, IL.FEATURES[name]), IL.logit(f.pmk.to_numpy()), y)
                cell["dev_fit"] = m.export()
                if lab == "NBA" and fam == "T" and when == "open":
                    ok = ev & np.isfinite(p)
                    fo = f.loc[ok].reset_index(drop=True)
                    cand = []
                    for tau in TAUS:
                        n_tried += 1
                        take, side, win, ret = bets(p[ok], fo, tau)
                        rows.append({"comp": lab, "family": fam, "line": when, "features": f"RULE tau={tau}",
                                     "n": int(take.sum()), "ret": float(ret[take].mean()) if take.any() else np.nan,
                                     "hit": float(win[take].mean()) if take.any() else np.nan})
                        if take.sum() >= 150:
                            cand.append((float(ret[take].mean()), tau, int(take.sum()), float(win[take].mean())))
                    cand.sort(reverse=True)
                    cell["rule"] = {"name": "NBA opening total, improved residual EV rule", "tau": cand[0][1],
                                    "dev_inner_ret": cand[0][0], "dev_inner_bets": cand[0][2],
                                    "dev_inner_hit": cand[0][3], "prices_dev": "-110 assumed (SBR openers)"}
                cells[f"{lab}|{fam}|{when}"] = cell
                print(lab, fam, when, name, lam, "hl", hl_best, "gain", round(1000 * (l_mk - l), 3), "cur", round(cur_best["gain_vs_market_x1000"], 3),
                      round(time.time() - t0), "s", flush=True)
    # transfer check: NBA development weights on NCAA development years
    transfer = {}
    for fam in ("S", "T"):
        for when in ("close", "open"):
            c = cells[f"NBA|{fam}|{when}"]
            fn = dev_frame("NCAA", fam, when)
            p = IL.apply_export(c["dev_fit"], {k[2:]: fn[k].to_numpy() for k in fn.columns if k.startswith("F_")},
                                fn.pmk.to_numpy())
            y = fn.y.to_numpy()
            g = 1000 * (IL.ll(fn.pmk.to_numpy(), y).mean() - IL.ll(p, y).mean())
            transfer[f"{fam}|{when}"] = {"nba_weights_on_ncaa_dev_gain_x1000": float(g), "nba_cell_used": c["use"],
                                         "wnba_borrows": bool(c["use"] and g > 0)}
            n_tried += 1
    out = {"created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "inner_years": {k: list(v) for k, v in INNER.items()},
           "cells": cells, "wnba_transfer": transfer, "n_models_and_rules_tried_dev": n_tried,
           "pace_mu": FR.pace_mu(), "selection": "lowest inner walk-forward log loss on development years; used only if "
                                                   "it beats the market there"}
    (PAR / "improved_dev.json").write_text(json.dumps(out, indent=1))
    pd.DataFrame(rows).to_csv(RES / "improve_dev_selection.csv", index=False)
    print(json.dumps(transfer, indent=1), "tried", n_tried, round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
