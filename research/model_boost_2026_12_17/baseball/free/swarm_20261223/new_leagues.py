"""Baseball leagues with their own rating pool (Colombia, NCAA Division I), last section of plan_20261223.md. Nothing is shared with the leagues of retrain.py. No price is read.
    python new_leagues.py walk      # walk-forward test against the simple baseline: results/new_leagues.csv
Neither is served: their winner probabilities are far too close to even (slope above 3), see the plan. So there is no fitted file.
Reads final_training (BB_TABLE, or the default work folder)."""
import os
import sys

import numpy as np
import pandas as pd

import retrain as Q

R, V, W, model = Q.R, Q.V, Q.W, Q.model
FT = W.Path(os.environ.get("BB_TABLE", W.SW / "data/baseball/final_training"))
TEST = {"Liga Profesional de Beisbol Colombiano": "colombia", "NCAA Division I baseball": "ncaa"}
MIN = 300


def load(c):
    text = {"home_sp": str, "away_sp": str, "park": str}
    g = pd.read_csv(FT / "games.csv.gz", dtype=text, low_memory=False)
    g = g[g.pool.eq(c)].copy()
    g[["home_sp", "away_sp", "stage"]] = g[["home_sp", "away_sp", "stage"]].fillna("")
    g["neutral"] = g.neutral.astype(str).eq("True")
    return Q.derive(g)


def settings():
    import json
    return {**model.DEFAULT, **json.loads((FT / "tune.json").read_text())["params"]}


def rate(d):
    """The served ratings, the scoring level started from the first season's average runs (that season is never scored)."""
    y = d[d.season.eq(d.season.min())]
    s = {d.comp.iat[0]: model.CompState(hfa=settings()["prior_hfa"], mu=float(np.log((y.yh + y.ya).mean() / 2)))}
    return model.run_ratings(d, None, settings(), states=s)


def walk():
    rows = []
    for c, short in TEST.items():
        d = load(c)
        F, _ = rate(d)
        lh, la = np.exp(F.eta_h.to_numpy()), np.exp(F.eta_a.to_numpy())
        sea = d.season.to_numpy()
        use = sea >= sorted(set(sea))[2]
        R.OUT = W.SW / "data/baseball/retrain/cache"
        for f in R.OUT.glob(f"bbdp_own_{short}_*"):
            f.unlink()
        T, D = R.price(d, lh, la, use, tag=f"own_{short}")
        L = np.zeros((len(d), 5), int)
        L[use] = R.lines_of(T[use], D[use], None)
        k = np.where(use)[0]
        P = R.probs(T, D, L)
        p, y = W.flat(d, P, P, L, k)
        tot, mar, b = d.total.to_numpy(), d.margin.to_numpy(), np.empty_like(p)
        for Y in sorted(set(sea[k])):                                                    # baseline: how often the line was passed in the league's earlier seasons
            j, q = np.where(sea[k] == Y)[0], sea < Y
            t, m = np.sort(tot[q]), mar[q]
            b[j, :5] = 1 - np.searchsorted(t, L[k][j] + 0.5) / len(t)
            b[j, 5:] = [*((m > v).mean() for v in (2.5, 1.5, -1.5, -2.5)), (m > 0).sum() / (m != 0).sum()]
        b = np.clip(b, 1e-3, 1 - 1e-3)
        z = W.ll(p, y) - W.ll(b, y)
        res = {}
        for fam, s in (("ALL", slice(None)), ("TOTAL", slice(0, 5)), ("RUN LINE", slice(5, 9)), ("WINNER", slice(9, 10))):
            v = z[:, s][np.isfinite(z[:, s]).any(1)]
            e, lo, hi = Q.boot(v)
            sl = W.slope(p[:, s].ravel(), y[:, s].ravel())
            res[fam] = (hi, sl)
            a, z2 = W.slope_ci(p[:, s], y[:, s], 200)
            rows.append(dict(league=c, family=fam, games=len(v), seasons=f"{sea[k].min()}-{sea[k].max()}", baseline=round(float(np.nanmean(W.ll(b, y)[:, s])), 4), diff=round(e, 4), lo=round(lo, 4), hi=round(hi, 4), slope=round(sl, 2), slope_lo=round(a, 2), slope_hi=round(z2, 2)))
        ok = len(k) >= MIN and res["ALL"][0] < 0 and all(0.8 <= res[f][1] <= 1.25 for f in ("TOTAL", "RUN LINE", "WINNER"))
        print(c, "passes" if ok else "fails", flush=True)
    x = pd.DataFrame(rows)
    x.to_csv(W.RES / "new_leagues.csv", index=False)
    print(x.to_string())


if __name__ == "__main__":
    for step in sys.argv[1:]:
        globals()[step]()
