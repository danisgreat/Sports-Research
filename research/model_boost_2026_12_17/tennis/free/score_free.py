"""Paired comparison of two walk-forward prediction files with the shared scorer.
python score_free.py REF NEW [dev|exposed|YYYY[-YYYY]] [slices]   (rows: half-point thresholds with REF_ROWS p in 0.2-0.8)"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[3] / "harness")]
import score as H  # noqa: E402
from train_free import MG, OUT, TG  # noqa: E402

TIER = {0: "ITF/UTR", 1: "Challenger/125", 2: "Tour", 3: "Slam main"}
_f = None


def facts(exact=False):
    global _f
    if _f is None:
        _f = pd.read_parquet(OUT / "feats.parquet", columns=["row_id", "ga", "gb", "a_won", "best_of", "lg", "W", "day_ord",
                                                             "new_row", "date_kind", "a_ln_eff", "b_ln_eff", "ln_n_a", "ln_n_b"]).set_index("row_id")
    return _f


def pred(tag):
    z = np.load(OUT / f"pred_{tag}.npz")
    return {k: z[k] for k in z.files}


def years(s):
    if s == "dev":
        return 2018, 2022
    if s == "exposed":
        return 2023, 2026
    a, _, b = s.partition("-")
    return int(a), int(b or a)


def rows(Z, ref, fam, yr, band=(0.2, 0.8), keep=None):
    """(match index, y, [p per model], threshold) on the rows whose reference p is in the band. Z: dict tag -> arrays."""
    tags = list(Z)
    base = Z[ref]
    f = facts()
    ids = base["row_id"]
    s = (base["year"] >= yr[0]) & (base["year"] <= yr[1])
    pos = {t: pd.Series(np.arange(len(Z[t]["row_id"])), index=Z[t]["row_id"]) for t in tags if t != ref}
    for t in pos:
        s &= np.isin(ids, Z[t]["row_id"])
    ids = ids[s]
    if keep is not None:
        k = keep(f.loc[ids])
        s[np.flatnonzero(s)[~np.asarray(k)]] = False
        ids = base["row_id"][s]
    g = f.loc[ids]
    ix = {t: (np.flatnonzero(s) if t == ref else pos[t].loc[ids].to_numpy()) for t in tags}
    if fam == "WINNER":
        y = g.a_won.to_numpy(float)
        return np.arange(len(ids)), y, {t: Z[t]["w"][ix[t]].astype(float) for t in tags}, np.zeros(len(ids)), g
    if fam == "HANDICAP":
        v, key, K = (g.ga - g.gb).to_numpy(float), "m", np.tile(MG, (len(ids), 1))
    else:
        v, key = (g.ga + g.gb).to_numpy(float), "t"
        K = np.full((len(ids), len(TG[5])), np.nan)
        b5 = g.best_of.to_numpy() == 5
        K[np.ix_(~b5, np.arange(len(TG[3])))] = TG[3]
        K[b5] = TG[5]
    p0 = base[key][s]
    ok = np.isfinite(p0) & np.isfinite(K) & (p0 > band[0]) & (p0 < band[1])
    mi, kj = np.nonzero(ok)
    return mi, (v[mi] > K[mi, kj]).astype(float), {t: Z[t][key][ix[t]][mi, kj].astype(float) for t in tags}, K[mi, kj], g


def compare(ref_rows, old, new, yr, slices=False, Z=None, reps=1000, band=(0.2, 0.8)):
    Z = Z or {t: pred(t) for t in {ref_rows, old, new}}
    out = []
    for fam in ("HANDICAP", "TOTAL", "WINNER"):
        mi, y, P, k, g = rows(Z, ref_rows, fam, yr, band)
        sl = [("all", np.ones(len(mi), bool))]
        if slices:
            lg, bo, wm = g.lg.to_numpy()[mi], g.best_of.to_numpy()[mi], g.W.to_numpy()[mi]
            nm = np.expm1(np.minimum(g.ln_n_a, g.ln_n_b)).to_numpy()[mi]
            o = np.lexsort((np.abs(P[ref_rows] - .5), mi))
            line = np.zeros(len(mi), bool)
            line[o[np.r_[True, mi[o][1:] != mi[o][:-1]]]] = True
            sl += [("one line per match nearest 50%", line)] if fam != "WINNER" else []
            sl += [("ATP/WTA (tour+Slam)", lg >= 2), ("Challenger/125", lg == 1), ("ITF", lg == 0), ("men", wm == 0),
                   ("women", wm == 1), ("best of 5", bo == 5), ("under 20 known matches", nm < 20),
                   ("20-99 known matches", (nm >= 20) & (nm < 100)), ("100+ known matches", nm >= 100)]
            yy = Z[ref_rows]["year"]
        for nme, s in sl:
            if s.sum() < 200:
                continue
            po, pn = P[old][s], P[new][s]
            a = H.paired(pn, po, y[s], mi[s], reps=reps)
            b = H.paired(pn, po, y[s], mi[s], loss=H.brier, reps=reps)
            out.append({"family": fam, "slice": nme, "old": old, "new": new, "years": f"{yr[0]}-{yr[1]}", "games": a["games"],
                        "rows": a["rows"], "ll_old": a["old"], "ll_new": a["new"], "d_ll": a["diff"], "lo": a["lo"], "hi": a["hi"],
                        "brier_old": b["old"], "brier_new": b["new"], "d_brier": b["diff"], "blo": b["lo"], "bhi": b["hi"],
                        "slope_old": H.slope(po, y[s])[0], "slope_new": H.slope(pn, y[s])[0]})
    return pd.DataFrame(out)


if __name__ == "__main__":
    a = sys.argv
    pd.set_option("display.width", 250, "display.max_columns", 40)
    print(compare("B0" if (OUT / "pred_B0.npz").exists() else a[1], a[1], a[2], years(a[3] if len(a) > 3 else "dev"), len(a) > 4)
          .drop(columns=["old", "new", "blo", "bhi"]).round(5).to_string())
