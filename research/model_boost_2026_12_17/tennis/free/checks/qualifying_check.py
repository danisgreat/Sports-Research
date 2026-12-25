"""Winner forecasts in ITF qualifying, where a tie-break to ten can replace the third set.   python checks/qualifying_check.py [TAG] [--out CSV]

Walk-forward: every match is priced with the fit of 1 January of its year (fits_TAG.json).  An event counts as "tie-break" when any of its
qualifying matches ended in one, else as "set".  Compared with a line of games Elo alone, refitted each year on earlier ITF matches."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[3] / "harness")]
import folds_free as FF  # noqa: E402
import free_core as C  # noqa: E402
import predict_free as P  # noqa: E402
import score as H  # noqa: E402
import stage2 as S2  # noqa: E402
import stage3 as S3  # noqa: E402

LAST_DAY = 739965  # 15 December 2026, as in score_20261223.py


def winner(f, F, names, spec, th, s3, ix, GR, short):
    """P(A wins) of the rows ix; short: the third set is a tie-break to ten."""
    out = np.zeros(len(ix))
    fmt = FF.fmt_index(f.iloc[ix])
    for k in np.unique(fmt):
        sel = np.flatnonzero(fmt == k)
        sub = {a: v[ix[sel]] for a, v in F.items()}
        mud, mus, sd = FF.chain_moments(sub, names, spec, th)
        pa, pb = C.serve_probs(mud, mus, sd)
        g = GR.fm[S2.FORMATS[k]]
        cls = S3.part_classes(S2.FORMATS[k][0])
        pc = FF.interp(pa, pb, g["pc"])
        e = np.exp(FF.s3_lam(s3, S2.FORMATS[k][0], mud, mus, sub, pc, spec)) - 1
        Z = 1 + (e * pc).sum(1)
        w = FF.interp(pa, pb, g["w"])
        p = w[:, 0] + (e * w[:, 1:]).sum(1)
        j = cls.index(3)
        other = np.zeros(len(sel))
        for n in range(pa.shape[1]):  # node by node: the tie-break depends on the serve chances of that node
            q = S2.interp_pmf(pa[:, [n]], pb[:, [n]], np.ones(1), g["pc"], 6000)[:, j]
            other += C.WEIGHTS[n] * q * P.tiebreak10(pa[:, n], pb[:, n])
        p = np.where(short[sel], p + (1 + e[:, j]) * (other - w[:, 1 + j]), p)
        out[sel] = p / Z
    return np.clip(out, 1e-6, 1 - 1e-6)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("tag", nargs="?", default="D1_exact")
    a.add_argument("--out")
    v = a.parse_args()
    J = json.loads((FF.OUT / f"fits_{v.tag}.json").read_text())
    spec, names = set(J["spec"]), J["names"]
    f = pd.read_parquet(FF.OUT / "feats_exact.parquet")
    z = np.load(FF.OUT / "gbm_exact.npz")
    f["gbm_m"], f["gbm_t"] = z["m"], z["t"]
    f = FF.with_derived(f, spec)
    t = pd.read_parquet(FF.OUT / "table.parquet", columns=["row_id", "level", "mtid", "round", "status", "bounded", "private_only", "source"]).set_index("row_id").loc[f.row_id]
    qual = t["round"].isin(["Q1", "Q2", "Q3", "Q4"]).to_numpy()
    itf = t.level.eq("ITF").to_numpy()
    mtb = t.status.eq("MTB").to_numpy()
    shorts = set(t.mtid[qual & itf & mtb])
    f["short"] = t.mtid.isin(shorts).to_numpy()
    d = f.day_ord.to_numpy()
    q = np.flatnonzero(qual & itf & t.status.isin(["OK", "MTB"]).to_numpy() & ~t.bounded.to_numpy(bool) & t.source.ne("flashscore").to_numpy()
                       & (d <= LAST_DAY) & (d >= date(2018, 1, 1).toordinal()))
    F, GR = FF.arrays(f), FF.Grids()
    y = f.a_won.to_numpy(float)
    f["p"], f["base"], f["full"] = np.nan, np.nan, np.nan
    x = f[["gelo_diff"]].to_numpy() / 100
    for yr in range(2018, 2027):
        ix = q[(d[q] >= date(yr, 1, 1).toordinal()) & (d[q] < date(yr + 1, 1, 1).toordinal())]
        if not len(ix):
            continue
        fit = J["years"][str(yr)]
        s3 = {int(k): np.array(b) for k, b in fit["s3"].items()}
        s = f.short.to_numpy()[ix]
        f.iloc[ix, f.columns.get_loc("p")] = winner(f, F, names, spec, np.array(fit["theta"]), s3, ix, GR, s)
        f.iloc[ix, f.columns.get_loc("full")] = winner(f, F, names, spec, np.array(fit["theta"]), s3, ix, GR, np.zeros(len(ix), bool))
        start = date(yr, 1, 1).toordinal()
        tr = np.flatnonzero(f.usable.to_numpy() & itf & (f.known_ord.to_numpy() <= start) & (d >= start - 3 * 365))
        X, W = x[tr, 0], f.W.to_numpy()[tr]
        if min((W == g).sum() for g in np.unique(f.W.to_numpy()[ix])) < 1000:
            continue  # no earlier matches to fit the line on
        b = [0.5 if not (W == g).any() else minimize(lambda b: np.logaddexp(0, -np.where(y[tr][W == g] == 1, 1, -1) * b[0] * X[W == g]).mean(), [0.5]).x[0] for g in (0, 1)]
        f.iloc[ix, f.columns.get_loc("base")] = 1 / (1 + np.exp(-np.array(b)[f.W.to_numpy()[ix].astype(int)] * x[ix, 0]))
    r = f.iloc[q].assign(private=t.private_only.to_numpy()[q], n=np.expm1(np.minimum(f.ln_n_a, f.ln_n_b)).to_numpy()[q])
    r["base"] = r.base.clip(1e-6, 1 - 1e-6)
    rows = []
    era = {"2018-2022": r.day_ord < date(2023, 1, 1).toordinal(), "2023-2025": r.day_ord.between(date(2023, 1, 1).toordinal(), date(2025, 12, 31).toordinal()),
           "2026": r.day_ord >= date(2026, 1, 1).toordinal(), "2018-2026": r.day_ord > 0}
    for en, e in era.items():
        k1 = r.n >= .5  # both players have a result on file: the matches that are served; anybody else is refused
        for gn, g in {"all": k1, "men": k1 & (r.W == 0), "women": k1 & (r.W == 1), "tie-break": k1 & r.short, "set": k1 & ~r.short,
                      "both 10+ known matches": r.n >= 10, "a player without a match (refused)": ~k1}.items():
            u = r[e & g & r.base.notna()]
            if len(u) < 200:
                continue
            yy, mi = u.a_won.to_numpy(float), np.arange(len(u))
            for name, ref in (("model v games Elo line", u.base), ("tie-break v full third set", u.full)):
                k = H.paired(u.p.to_numpy(), ref.to_numpy(), yy, mi, reps=1000)
                rows.append(dict(years=en, rows_of=gn, what=name, games=len(u), diff=k["diff"], lo=k["lo"], hi=k["hi"], slope=H.slope(u.p.to_numpy(), yy)[0]))
    out = pd.DataFrame(rows)
    pd.set_option("display.width", 200)
    print(out.round(5).to_string())
    if v.out:
        out.to_csv(v.out, index=False)


if __name__ == "__main__":
    main()
