"""Out-of-time comparison of predict_improved (improve.py's score model + refitted market layers) with
best/predict_best.py on the SAME held-out MLB games, family by family, at the lines each family serves.

    OMP_NUM_THREADS=1 python3 validate_improved.py dev    # choices on development years 2016-2022 only
    OMP_NUM_THREADS=1 python3 validate_improved.py test   # test years 2023 .. 15 Dec 2026, run once with frozen choices

Families (what predict_best serves; side A = home / over):
  no price : WINNER (score model), HANDICAP run line (score model), TOTAL (score model recalibrated at the request's
             line, logit p = a + b logit p_model, fitted on development years)
  price    : TOTAL at the close (blend), TOTAL at the opener (resid_x, open-time inputs), WINNER at the opener
             (blend), WINNER and HANDICAP at the close (the market price itself: identical for both models)
predict_best uses its frozen development fits (params/recal.json, market/params_market.json dev_2014_2022) on its own
score model ("final" / "final_open"). predict_improved refits the SAME layer specifications on 2014-2022 on its own
score model (walk-forward GLM, improve.py). The bet rule (F3, WATCH only) is predict_best's frozen rule, unchanged;
its re-run with the improved open-time inputs is reported for information only.
Intervals: game-level bootstrap (one row per game per family), 20,000 resamples (validate_best.boot_ci).
Private outputs: ~/sports_private_data/model_boost_2026_12_17/baseball/improve_model/.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BB = HERE.parent
for _p in (HERE, BB, BB / "edge", BB / "market", BB / "best"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import improve as I  # noqa: E402
import validate_best as VB  # noqa: E402

PRIV = I.PRIV
RES = HERE / "results"
DEV = (2016, 2022)
TEST = (2023, 2026)
TEST_END = "2026-12-15"
CELLS = [("WINNER", "o"), ("WINNER", "c"), ("TOTAL", "o"), ("TOTAL", "c"), ("HANDICAP", "c")]
SIZES = ["", "_size-0.5", "_size-1.0", "_size-1.5", "_size-2.0"]
CHOICE_FILE = HERE / "params/choices.json"
TRIED = {"score_feature_configs": 0, "dispersion_variants": len(SIZES), "layer_specs": 1}


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


logit, sig, ll = VB.logit, VB.sig, VB.ll


def frames():
    import market as M
    D = M.load()
    D = D.loc[D.season.ge(2014) & D.date.le(TEST_END)].reset_index(drop=True)
    iv = pd.read_parquet(PRIV / "imp_variants.parquet")
    iv = iv[["gid"] + [c for c in iv.columns if "|" in c]]
    Vt = pd.read_parquet(PRIV.parent / "best/variants.parquet")
    Vt = Vt[["gid"] + [c for c in Vt.columns if "|" in c and c.split("|")[0] in
                       ("final", "final_open", "open_time", "final_no_starters")]]
    out = {}
    for fam, when in CELLS:
        R = M.family_frame(D, fam, when).merge(iv, on="gid", how="left").merge(Vt, on="gid", how="left")
        R = R.loc[R.y_a.notna()].reset_index(drop=True)
        tags = sorted({c.split("|")[0] for c in R.columns if "|" in c and c.split("|")[0].startswith(("imp", "final",
                                                                                                       "open_time"))})
        for v in tags:
            if fam == "TOTAL" and f"{v}|po_{when}" in R:
                R[f"pm|{v}"] = R[f"{v}|po_{when}"]
                R[f"mt|{v}"] = R[f"{v}|mt"]
            elif fam == "WINNER" and f"{v}|p_home" in R:
                R[f"pm|{v}"] = R[f"{v}|p_home"]
            elif fam == "HANDICAP" and f"{v}|prl" in R:
                R[f"pm|{v}"] = R[f"{v}|prl"]
        out[(fam, when)] = R
    return out


# ------------------------------------------------------------------------------------------------ layers
def design(R, spec, v):
    """spec: 'recal' (no price: [1, logit pm]), 'blend' ([1, logit mkt, logit pm - logit mkt]),
    'resid_x' (TOTAL at the opener: offset logit mkt; [1, gap, line-8.5, mean-line, temp, night, april]).
    v = 'a+b' stacks two score models (best's and the improved one): each model's gap gets its own coefficient."""
    vs = v.split("+")
    lm = logit(R.p_mkt.to_numpy())
    one = np.ones(len(R))
    if spec == "recal":
        cols = [one] + [logit(R[f"pm|{x}"].to_numpy()) for x in vs]
        return np.column_stack(cols), np.zeros(len(R)), np.zeros(len(cols))
    if spec == "blend":
        cols = [one, lm] + [logit(R[f"pm|{x}"].to_numpy()) - lm for x in vs]
        return np.column_stack(cols), np.zeros(len(R)), np.array([0.0, 0.0] + [1.0] * len(vs))
    if spec == "resid_x":
        temp = np.where(np.isfinite(R.temp), R.temp, 0.0)
        temp = np.where(R.dome.to_numpy() == 1.0, 0.0, temp)
        cols = [one] + [logit(R[f"pm|{x}"].to_numpy()) - lm for x in vs] + [R.line - 8.5] + \
            [R[f"mt|{x}"] - R.line for x in vs] + [temp, R.night, R.april.astype(float)]
        pen = [0.0] + [1.0] * len(vs) + [10.0] * (1 + len(vs) + 3)
        return np.column_stack(cols), lm, np.array(pen)
    raise KeyError(spec)


def fit_layer(R, spec, v, tr):
    import market as M
    X, off, pen = design(R, spec, v)
    ok = tr & np.all(np.isfinite(X), 1) & np.isfinite(off)
    b, se = M.fit_logit(X[ok], R.y_a.to_numpy()[ok], off[ok], pen)
    return b, se


def apply_layer(R, spec, v, b):
    X, off, _ = design(R, spec, v)
    return sig(X @ b + off)


SPEC_OF = {("TOTAL", "c"): "blend", ("TOTAL", "o"): "resid_x", ("WINNER", "o"): "blend"}


def walk_dev(R, spec, v, first):
    p = np.full(len(R), np.nan)
    for Y in range(max(first + 1, DEV[0]), DEV[1] + 1):
        tr = R.season.between(first, Y - 1).to_numpy()
        for x in v.split("+"):
            tr = tr & np.isfinite(R[f"pm|{x}"]).to_numpy()
        te = (R.season.to_numpy() == Y)
        b, _ = fit_layer(R, spec, v, tr)
        p[te] = apply_layer(R.loc[te], spec, v, b)
    return p


# ------------------------------------------------------------------------------------------------ dev
def dev():
    FR = frames()
    rows = []
    # 1. score layer, raw (both walk-forward out of time)
    for (fam, when), R in FR.items():
        s = R.season.between(*DEV).to_numpy() & np.isfinite(R["pm|final"]).to_numpy()
        ref_v = "final_open" if when == "o" else "final"
        Z = R.loc[s & np.isfinite(R[f"pm|{ref_v}"]).to_numpy()]
        y = Z.y_a.to_numpy()
        ref = ll(y, Z[f"pm|{ref_v}"].to_numpy())
        for v in [ref_v] + [("imp_open" if when == "o" else "imp") + sz for sz in SIZES] + ["imp_nosp"]:
            if f"pm|{v}" not in Z:
                continue
            l_ = ll(y, Z[f"pm|{v}"].to_numpy())
            rows.append({"part": "raw score model", "family": fam, "price": when, "variant": v, "reference": ref_v,
                         "n": len(Z), "logloss": l_.mean(), "minus_ref": (l_ - ref).mean(),
                         "se": (l_ - ref).std() / np.sqrt(len(Z))})
    # 2. layers, walk-forward on development years, training from 2016 for both (best's score model starts 2016)
    for (fam, when), spec in list(SPEC_OF.items()) + [(("TOTAL", "c"), "recal"), (("WINNER", "c"), "recal")]:
        R = FR[(fam, when)]
        ref_v = "final_open" if when == "o" else "final"
        cand = [ref_v] + ([("imp_open" if when == "o" else "imp") + sz for sz in SIZES] if fam == "TOTAL"
                          else ["imp_open" if when == "o" else "imp"])
        stack = [f"{ref_v}+{c}" for c in cand[1:]]
        P = {v: walk_dev(R, spec, v, 2016) for v in cand + stack if all(f"pm|{x}" in R for x in v.split("+"))}
        ok = R.season.between(2017, DEV[1]).to_numpy().copy()
        for v in P:
            ok &= np.isfinite(P[v])
        y = R.y_a.to_numpy()[ok]
        ref = ll(y, P[ref_v][ok])
        for v, p in P.items():
            l_ = ll(y, p[ok])
            rows.append({"part": f"layer {spec} (walk-forward 2016..Y-1, Y=2017-2022)", "family": fam, "price": when,
                         "variant": v, "reference": ref_v, "n": int(ok.sum()), "logloss": l_.mean(),
                         "minus_ref": (l_ - ref).mean(), "se": (l_ - ref).std() / np.sqrt(ok.sum())})
        # improved model only, the full development window (training from 2014)
        if fam == "TOTAL":
            P2 = {v: walk_dev(R, spec, v, 2014) for v in cand if v.startswith("imp")}
            ok2 = R.season.between(*DEV).to_numpy().copy()
            for v in P2:
                ok2 &= np.isfinite(P2[v])
            y2 = R.y_a.to_numpy()[ok2]
            base = ll(y2, P2[cand[1]][ok2])
            for v, p in P2.items():
                l_ = ll(y2, p[ok2])
                rows.append({"part": f"layer {spec} (walk-forward 2014..Y-1, Y=2016-2022), dispersion choice",
                             "family": fam, "price": when, "variant": v, "reference": cand[1], "n": int(ok2.sum()),
                             "logloss": l_.mean(), "minus_ref": (l_ - base).mean(),
                             "se": (l_ - base).std() / np.sqrt(ok2.sum())})
        log("dev layer", fam, when, spec)
    S = pd.DataFrame(rows)
    S.to_csv(RES / "improve_dev_layers.csv", index=False)
    print(S.to_string())
    # dispersion choice: the size slope with the lowest mean development log loss over the three totals layers
    disp = S.loc[S.part.str.contains("dispersion choice")].copy()
    disp["size"] = disp.variant.str.replace("imp_open", "").str.replace("imp", "")
    score = disp.groupby("size").logloss.mean().sort_values()
    print(score)
    sz = score.index[0]
    # per served cell: the improved score model is used only if its development log loss is lower than best's
    # (same walk-forward window); otherwise the cell is computed exactly as predict_best does
    def pick(part, fam, when, v, ref):
        Z = S.loc[S.part.str.startswith(part) & ~S.part.str.contains("dispersion") & S.family.eq(fam) & S.price.eq(when)]
        a, b = Z.loc[Z.variant.eq(v), "logloss"], Z.loc[Z.variant.eq(ref), "logloss"]
        return {"use": "improved" if float(a.iloc[0]) < float(b.iloc[0]) else "best", "variant": v,
                "dev_logloss_improved": float(a.iloc[0]), "dev_logloss_best": float(b.iloc[0])}
    cells = {"WINNER|no price": pick("raw score model", "WINNER", "c", "imp", "final"),
             "HANDICAP|no price": pick("raw score model", "HANDICAP", "c", "imp", "final"),
             "TOTAL|no price": pick("layer recal", "TOTAL", "c", "imp" + sz, "final"),
             "TOTAL|c|price": pick("layer blend", "TOTAL", "c", "imp" + sz, "final"),
             "TOTAL|o|price": pick("layer resid_x", "TOTAL", "o", "imp_open" + sz, "final_open"),
             "WINNER|o|price": pick("layer blend", "WINNER", "o", "imp_open", "final_open"),
             "WINNER|c|price": {"use": "market"}, "HANDICAP|c|price": {"use": "market"}}
    ch = {"totals_size": sz, "dev_score_by_size": score.to_dict(), "cells": cells,
          "rule": ("dispersion: lowest mean development log loss over the TOTAL recal, blend and resid_x layers "
                   "(walk-forward 2014..Y-1); cells: improved score model only where its development log loss "
                   "(walk-forward 2016..Y-1, Y=2017-2022, raw for no-price WINNER/HANDICAP) is below best's, else "
                   "predict_best's own computation")}
    CHOICE_FILE.parent.mkdir(exist_ok=True)
    CHOICE_FILE.write_text(json.dumps(ch, indent=1))
    print(ch)


# ------------------------------------------------------------------------------------------------ test
def best_probs(Z, fam, when, recal):
    """predict_best's probabilities (as validate_best scores them) for each served cell."""
    out = {}
    if fam == "WINNER" and when == "c":
        out["no price"] = Z["pm|final"].to_numpy()
        out["price"] = Z.p_mkt.to_numpy()
    elif fam == "HANDICAP":
        out["no price"] = Z["pm|final"].to_numpy()
        out["price"] = Z.p_mkt.to_numpy()
    elif fam == "TOTAL" and when == "c":
        rc = recal["TOTAL"]
        out["no price"] = sig(rc["a"] + rc["b"] * logit(Z["pm|final"]))
        out["price"] = VB.market_layer(Z, fam, when, "final", fmeans=FMEANS[(fam, when)])
    elif fam == "TOTAL" and when == "o":
        out["price"] = VB.market_layer(Z, fam, when, "final_open", feat_missing=("dome", "ump"),
                                       fmeans=FMEANS[(fam, when)])
    elif fam == "WINNER" and when == "o":
        out["price"] = VB.market_layer(Z, fam, when, "final_open", feat_missing=("dome", "ump"),
                                       fmeans=FMEANS[(fam, when)])
    return out


FMEANS = {}


def test():
    ch = json.loads(CHOICE_FILE.read_text())
    sz = ch["totals_size"]
    recal_best = json.loads((BB / "best/params/recal.json").read_text())
    FR = frames()
    rows, fits = [], {}
    for (fam, when), R in FR.items():
        FMEANS[(fam, when)] = VB.dev_feature_means(R.loc[R.season.ge(2016)])  # as validate_best (rows 2016-2022)
        vt = ("imp_open" if when == "o" else "imp") + (sz if fam == "TOTAL" else "")
        tr = R.season.between(2014, 2022).to_numpy() & np.isfinite(R[f"pm|{vt}"]).to_numpy()
        imp = {}
        if fam == "WINNER" and when == "c":
            imp["no price"] = R["pm|imp"].to_numpy()
            imp["price"] = R.p_mkt.to_numpy()
        elif fam == "HANDICAP":
            imp["no price"] = R["pm|imp"].to_numpy()
            imp["price"] = R.p_mkt.to_numpy()
        elif fam == "TOTAL" and when == "c":
            b, se = fit_layer(R, "recal", vt, tr)
            fits["TOTAL|recal"] = {"variant": vt, "coef": b.tolist(), "se": se.tolist(), "names": ["const", "logit_pm"]}
            imp["no price"] = apply_layer(R, "recal", vt, b)
            b, se = fit_layer(R, "blend", vt, tr)
            fits["TOTAL|c|blend"] = {"variant": vt, "coef": b.tolist(), "se": se.tolist(),
                                     "names": ["const", "logit_mkt", "model_minus_mkt"]}
            imp["price"] = apply_layer(R, "blend", vt, b)
        elif fam == "TOTAL" and when == "o":
            b, se = fit_layer(R, "resid_x", vt, tr)
            fits["TOTAL|o|resid_x"] = {"variant": vt, "coef": b.tolist(), "se": se.tolist(),
                                       "names": ["const", "model_minus_mkt", "line_minus_8.5", "model_mean_minus_line",
                                                 "temp", "night", "april"], "offset": "logit_mkt"}
            imp["price"] = apply_layer(R, "resid_x", vt, b)
        elif fam == "WINNER" and when == "o":
            b, se = fit_layer(R, "blend", vt, tr)
            fits["WINNER|o|blend"] = {"variant": vt, "coef": b.tolist(), "se": se.tolist(),
                                      "names": ["const", "logit_mkt", "model_minus_mkt"]}
            imp["price"] = apply_layer(R, "blend", vt, b)
        # frozen per-cell choice (development years): cells where best stays are computed as predict_best does
        imp_all = dict(imp)
        keymap = {("WINNER", "c"): {"no price": "WINNER|no price"}, ("HANDICAP", "c"): {"no price": "HANDICAP|no price"},
                  ("TOTAL", "c"): {"no price": "TOTAL|no price", "price": "TOTAL|c|price"},
                  ("TOTAL", "o"): {"price": "TOTAL|o|price"}, ("WINNER", "o"): {"price": "WINNER|o|price"}}
        okb = np.isfinite(R["pm|final"]).to_numpy() & (np.isfinite(R["pm|final_open"]).to_numpy() if when == "o" else True)
        best_full = {k: np.full(len(R), np.nan) for k in imp}
        bp_all = best_probs(R.loc[okb].reset_index(drop=True), fam, when, recal_best)
        for k in bp_all:
            best_full[k][okb] = bp_all[k]
        for k, cell in keymap.get((fam, when), {}).items():
            if ch["cells"][cell]["use"] == "best":
                imp[k] = best_full[k]
        te = R.season.between(*TEST).to_numpy() & R.date.le(TEST_END).to_numpy() & \
            np.isfinite(R["pm|final"]).to_numpy() & np.isfinite(R[f"pm|{vt}"]).to_numpy()
        if when == "o":
            te &= np.isfinite(R["pm|final_open"]).to_numpy()
        Z = R.loc[te].reset_index(drop=True)
        bp = best_probs(Z, fam, when, recal_best)
        y = Z.y_a.to_numpy()
        for k in bp:
            pb, pi = np.asarray(bp[k], float), np.asarray(imp[k], float)[te]
            lb, li = ll(y, pb), ll(y, pi)
            lo, hi = VB.boot_ci(li - lb)
            bl, bh = VB.boot_ci((pi - y) ** 2 - (pb - y) ** 2)
            pa = np.asarray(imp_all[k], float)[te]
            la = ll(y, pa)
            alo, ahi = VB.boot_ci(la - lb)
            rows.append({"family": fam, "price_time": "open" if when == "o" else "close", "with_price": k,
                         "source_deployed": ("market" if np.allclose(pb, pi) and k == "price" and (fam, when) in
                                             (("WINNER", "c"), ("HANDICAP", "c")) else
                                             ("best (kept by the development rule)" if np.allclose(pb, pi) else
                                              "improved")),
                         "info_all_improved_diff": (la - lb).mean(), "info_all_improved_lo": alo,
                         "info_all_improved_hi": ahi,
                         "period": "test 2023-2026", "n_games": len(Z), "best_logloss": lb.mean(),
                         "improved_logloss": li.mean(), "diff_logloss": (li - lb).mean(), "diff_lo": lo, "diff_hi": hi,
                         "best_brier": ((pb - y) ** 2).mean(), "improved_brier": ((pi - y) ** 2).mean(),
                         "diff_brier": ((pi - y) ** 2 - (pb - y) ** 2).mean(), "brier_lo": bl, "brier_hi": bh,
                         "market_logloss": ll(y, Z.p_mkt.to_numpy()).mean(),
                         "identical": bool(np.allclose(pb, pi))})
            log(rows[-1]["family"], when, k, round(rows[-1]["diff_logloss"], 5), round(lo, 5), round(hi, 5))
        # near-the-line calibration of the improved model (test): deciles of p
        for k in imp:
            pi = np.asarray(imp[k], float)[te]
            q = pd.qcut(pi, 10, labels=False, duplicates="drop")
            for b_ in np.unique(q):
                m = q == b_
                CAL.append({"family": fam, "price_time": "open" if when == "o" else "close", "with_price": k,
                            "decile": int(b_), "n": int(m.sum()), "mean_p_improved": pi[m].mean(),
                            "mean_p_best": np.asarray(bp[k], float)[m].mean(), "observed": y[m].mean()})
    T = pd.DataFrame(rows)
    # the served families in one table (verdict inputs)
    T["verdict_cell"] = np.where(T.identical, np.where(T.source_deployed.eq("market"), "same (market price)",
                                                       "same (predict_best's computation kept)"), np.where(T.diff_hi < 0, "BETTER",
                                 np.where(T.diff_lo > 0, "WORSE", "no difference (interval includes 0)")))
    T.to_csv(RES / "improve_compare.csv", index=False)
    pd.DataFrame(CAL).to_csv(RES / "improve_calibration_test.csv", index=False)
    print(T.to_string())
    (HERE / "params").mkdir(exist_ok=True)
    json.dump({"fit": "development 2014-2022 (test 2023-2026 untouched by the fit)", "choices": ch, "layers": fits},
              open(PRIV / "layer_fits_dev.json", "w"), indent=1)
    deploy_layers(FR, ch)
    score_runs()
    f3_info(FR)
    json.dump({"bootstrap": VB.DRAWS, "n_boot_per_interval": VB.N_BOOT, "tried": TRIED},
              open(RES / "improve_simulation.json", "w"), indent=1)


CAL = []


def deploy_layers(FR, ch):
    """Layer fits for predict_improved: dev fit (2014-2022) for as_of before the test end, deploy fit (2014-2026)."""
    sz = ch["totals_size"]
    out = {"choices": ch}
    for tag, hi in (("dev_2014_2022", 2022), ("deploy_2014_2026", 2026)):
        for (fam, when), spec in list(SPEC_OF.items()) + [(("TOTAL", "c"), "recal")]:
            R = FR[(fam, when)]
            vt = ("imp_open" if when == "o" else "imp") + (sz if fam == "TOTAL" else "")
            tr = R.season.between(2014, hi).to_numpy() & R.date.le(TEST_END).to_numpy() & \
                np.isfinite(R[f"pm|{vt}"]).to_numpy()
            b, se = fit_layer(R, spec, vt, tr)
            key = f"{fam}|{when}|{spec}" if spec != "recal" else "TOTAL|recal"
            out.setdefault(key, {})[tag] = {"coef": b.tolist(), "se": se.tolist(), "n": int(tr.sum())}
    (HERE / "params/layers.json").write_text(json.dumps(out, indent=1))


def score_runs():
    """Runs deviance per team-game, improved vs best's deployed score model, dev and test (information)."""
    import edge as E
    iv = pd.read_parquet(PRIV / "imp_variants.parquet", columns=["gid", "imp|mh", "imp|ma", "imp_open|mh",
                                                                  "imp_open|ma"])
    Vt = pd.read_parquet(PRIV.parent / "best/variants.parquet",
                         columns=["gid", "season", "date", "yh", "ya", "lam_h", "lam_a", "exp_h", "exp_a",
                                  "final|mh", "final|ma", "final_open|mh", "final_open|ma"])
    Z = Vt.merge(iv, on="gid", how="inner")
    rows = []
    for per, (a, b) in (("dev 2016-2022", DEV), ("test 2023-2026", TEST)):
        s = Z.season.between(a, b).to_numpy() & Z.date.le(TEST_END).to_numpy()
        W = Z.loc[s]
        for v, ref in (("imp", "final"), ("imp_open", "final_open")):
            def dv(t):
                return (E.pdev(W.yh.to_numpy(float), (W.lam_h * W.exp_h * W[f"{t}|mh"]).to_numpy()) +
                        E.pdev(W.ya.to_numpy(float), (W.lam_a * W.exp_a * W[f"{t}|ma"]).to_numpy())) / 2
            d_ = dv(v) - dv(ref)
            lo, hi = VB.boot_ci(d_)
            rows.append({"metric": "runs_poisson_deviance_per_team_game", "period": per, "improved": v,
                         "best": ref, "n_games": len(W), "best_value": dv(ref).mean(), "improved_value": dv(v).mean(),
                         "diff": d_.mean(), "diff_lo": lo, "diff_hi": hi})
    S = pd.DataFrame(rows)
    S.to_csv(RES / "improve_runs_deviance.csv", index=False)
    print(S.to_string())


def f3_info(FR):
    """F3 (frozen market-round rule) re-run with the improved open-time inputs: INFORMATION ONLY. The deployed bet
    field keeps predict_best's frozen F3 (WATCH only, never BET)."""
    import market as M
    PMP = json.loads((BB / "market/params_market.json").read_text())
    om = PMP["fits"]["TOTAL|o|opener_move|dev_2014_2022"]
    R = FR[("TOTAL", "o")]
    fm = VB.dev_feature_means(R.loc[R.season.ge(2016)])  # as validate_best
    rows = []
    for v, push_col in (("open_time", "open_time|pp_o"), ("imp_open", "imp_open|pp_o")):
        te = R.season.between(*TEST).to_numpy() & R.date.le(TEST_END).to_numpy() & np.isfinite(R[f"pm|{v}"]).to_numpy()
        Z = R.loc[te].reset_index(drop=True)
        lm = logit(Z.p_mkt_o)
        xf = VB.market_features(Z, v, "o", (), fm)
        xv = [np.ones(len(Z)), logit(Z[f"pm|{v}"]) - lm, lm, xf["temp"], xf["dome"], xf["night"], xf["umpire"],
              xf["bullpen_fatigue"], xf["line_minus_8.5"], xf["april"]]
        pc = sig(lm + sum(b * x for b, x in zip(om["coef"], xv)))
        B = M.bet_rows(Z, pc, 0.02, push=Z[push_col].to_numpy())
        n = len(B)
        dec = B.win.notna()
        lo, hi = VB.boot_ci(B.ret.to_numpy()) if n else (np.nan, np.nan)
        wl, wh = M.wilson(int((B.win == 1).sum()), int(dec.sum()))
        rows.append({"rule": "F3 (frozen opener model, EV>=2%)", "inputs": v, "period": "test 2023-2026", "bets": n,
                     "hit_rate": float((B.win[dec] == 1).mean()) if n else np.nan, "hit_lo": wl, "hit_hi": wh,
                     "return": float(B.ret.mean()) if n else np.nan, "ret_lo": lo, "ret_hi": hi,
                     "return_2026": float(B.ret[B.season.eq(2026)].mean()) if n else np.nan,
                     "bets_2026": int(B.season.eq(2026).sum()),
                     "status": "information only; deployed bet field = predict_best's frozen F3, WATCH only"})
        # announced (not actual) starters: the DATA agent's pre-game probables (improve_data/features.py), where the
        # probable differed from the actual starter the bet was priced with the wrong pitcher's information
        try:
            sys.path.insert(0, str(BB / "improve_data"))
            import features as DF
            PR = DF.load_probables()
        except Exception:  # noqa: BLE001
            PR = pd.DataFrame()
        if len(PR) and v == "open_time":
            Bm = B.merge(Z[["gid"]].reset_index().rename(columns={"index": "row"}), how="left", left_index=True,
                         right_on="row") if "gid" not in B else B
            Bm = Bm.merge(PR[["gid", "home_sp_changed", "away_sp_changed", "pre_sp_source"]], on="gid", how="left")
            ch = (Bm.home_sp_changed.fillna(False).astype(bool) | Bm.away_sp_changed.fillna(False).astype(bool))
            keep = ~ch.to_numpy()
            lo2, hi2 = VB.boot_ci(Bm.ret.to_numpy()[keep]) if keep.sum() else (np.nan, np.nan)
            rows.append({"rule": "F3, games where the announced probable = the actual starter",
                         "inputs": "open_time (probables: DATA agent, statsapi schedule / first feed)",
                         "period": "test 2023-2026", "bets": int(keep.sum()),
                         "return": float(Bm.ret.to_numpy()[keep].mean()), "ret_lo": lo2, "ret_hi": hi2,
                         "bets_starter_changed": int(ch.sum()),
                         "return_starter_changed": float(Bm.ret.to_numpy()[~keep].mean()) if (~keep).any() else np.nan,
                         "probables_coverage": float(Bm.pre_sp_source.notna().mean()),
                         "status": "information only (probables partly back-filled: no timestamp before 2026)"})
    S = pd.DataFrame(rows)
    S.to_csv(RES / "improve_f3_info.csv", index=False)
    print(S.to_string())


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "f3":
        f3_info(frames())
        sys.exit()
    {"dev": dev, "test": test, "runs": score_runs}[sys.argv[1] if len(sys.argv) > 1 else "dev"]()
