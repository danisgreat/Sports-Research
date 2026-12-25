"""May a competition that is refused today be served? The rule of plan_20261223.md, on walk-forward forecasts (order unknown). Research only."""
from __future__ import annotations

import numpy as np
import pandas as pd

import lab_run as X

WANT = {"T20 Cricket Ireland Inter-Provincial Twenty20 Trophy": "T20", "ODM Cricket Ireland Inter-Provincial Limited Over Cup": "ODI", "T20 Major Clubs T20 Tournament": "T20",
        "ODM Major Clubs Limited Over Tournament": "ODI", "T20 European T20 Premier League": "T20", "ODM ECB Women's One-Day Cup": "ODI", "RHF Trophy": "ODI", "Aus One-Day Cup": "ODI",
        "Eng One-Day Cup": "ODI", "WPL": "T20", "NPL": "T20", "Blast Women": "T20", "MLC": "T20", "SA20": "T20", "SMAT": "T20"}


def main():
    t, A, out = X.table("A"), np.load(X.OUT / f"arm{X.FILL}_A_inc.npz"), []
    comp = t.comp.astype(str).to_numpy()
    n_file = t[t.inns.eq(1) & t.valid_total].groupby("comp").size()
    order = {m: i for c in WANT for i, m in enumerate(t.match_id[(t.comp == c) & t.inns.eq(1) & t.valid_total])}
    for c, f in WANT.items():
        for key in ([f"{f}_total"] + ([] if X.FILL else ["T20_p", "T20_o10"] if f == "T20" else ["ODI_o5", "ODI_o10"])):
            fr = np.load(X.OUT / f"frame{X.FILL}_{key}.npz")
            P = A[key].mean(0)
            r = (comp[fr["ow"]] == c) & np.isfinite(P).all(1) & np.array([order.get(m, 10 ** 6) >= 25 for m in fr["mid"]])
            r &= np.array([m in order for m in fr["mid"]]) if key.endswith("total") else True
            mid = fr["mid"][r]
            if len(np.unique(mid)) < 5:
                out.append(dict(comp=c, contract=key, on_file=int(n_file.get(c, 0)), held_out=len(np.unique(mid))))
                continue
            p, hit = np.clip(P[r], 1e-4, 1 - 1e-4), (fr["y"][r][:, None] > fr["L"][r]).astype(float)
            _, g = np.unique(mid, return_inverse=True)
            cnt = np.bincount(g)
            gap = np.bincount(g, (hit - p).mean(1)) / cnt
            rng = np.random.default_rng(3)
            lo, hi = np.quantile([gap[rng.integers(0, len(gap), len(gap))].mean() for _ in range(4000)], [.025, .975])
            sl, ll = X.SC.slope(p.ravel(), hit.ravel())[0], X.SC.logloss(p, hit).mean()
            nf = int(n_file.get(c, 0))
            ok = nf >= 60 and len(cnt) >= 40 and lo <= 0 <= hi and sl >= 0.6 and ll < 0.693
            out.append(dict(comp=c, contract=key, on_file=nf, held_out=len(cnt), said=p.mean(), was=hit.mean(), gap_lo=lo, gap_hi=hi, slope=sl, logloss=ll, passes=ok))
    d = pd.DataFrame(out).round(4)
    d.to_csv(X.HERE / "results" / f"serve_check{X.FILL}_20261223.csv", index=False)
    print(d.to_string())


if __name__ == "__main__":
    main()
