"""What do old ratings cost in the winter leagues? Games of the 2021-22 season to 15 Dec 2026, forecast from results known 0-6, 7-13, 14-20 and 28-34 days before them.
    python stale_winter.py  -> results/staleness.csv   (diagnostic, no choice is made from it; ratings without the recent-miss ridge, usual starters)"""
import copy
import sys

import numpy as np
import pandas as pd

import winter as W

R, model = W.R, W.R.model
AGES = (0, 7, 14, 28)


def main():
    d, G, rows, z = W.base()
    st = pd.read_parquet(W.data.PRIVATE / "starters.parquet", columns=["gid", "side", "r", "outs", "bf", "k", "bb", "hr"])
    use = d.comp.isin(W.LEAGUES).to_numpy()
    ix = np.where(use)[0]
    e = d.iloc[ix].reset_index(drop=True)
    st = st[st.gid.isin(e.gid)]
    prm = R.V.params()
    day = e.day.to_numpy()
    lam = {a: np.full((len(e), 2), np.nan) for a in AGES}
    states, done = {}, -1
    first = int(e[e.season >= 2021].day.min())
    for c in range(first, int(day.max()) + 1, 7):
        new = np.where((day > done) & (day < c))[0]
        if len(new):
            _, states = model.run_ratings(e.iloc[new].reset_index(drop=True), st, prm, collect=False, states=states)
            done = c - 1
        for a in AGES:
            k = np.where((day >= c + a) & (day < c + a + 7))[0]
            if len(k):
                g = e.iloc[k].reset_index(drop=True)
                g["date"] = str(g.date.astype(str).min())[:10]           # one batch: no result of the window is used inside it
                F, _ = model.run_ratings(g, st, prm, states=copy.deepcopy(states))
                lam[a][k] = np.exp(F[["eta_h", "eta_a"]].to_numpy())
    ok = np.all([np.isfinite(v[:, 0]) for v in lam.values()], 0)
    print("games", int(ok.sum()))
    full = {}
    for a, v in lam.items():
        lh, la = d.lam_h.to_numpy(float).copy(), d.lam_a.to_numpy(float).copy()
        lh[ix], la[ix] = v[:, 0], v[:, 1]
        r = np.zeros(len(d), bool)
        r[ix[ok]] = True
        T, D = R.price(d, lh, la, r, tag="W_raw")
        full[a] = (T, D, r)
    Lt = R.lines_of(full[0][0], full[0][1], None)
    P = {a: R.probs(t, q, Lt) for a, (t, q, r) in full.items()}
    out = []
    for name, s in [("all five", use)] + [(v, d.comp.eq(k).to_numpy()) for k, v in W.LEAGUES.items()] + [("this season", d.season.eq(2026).to_numpy())]:
        k = np.where(full[0][2] & s)[0]
        b, y = W.flat(d, P[0], P[0], Lt, k)
        for a in AGES[1:]:
            p, _ = W.flat(d, P[a], P[0], Lt, k)
            m, lo, hi = W.boot(W.ll(p, y) - W.ll(b, y), 95)
            out.append(dict(league=name, days_old=f"{a}-{a + 6}", games=len(k), base=round(np.nanmean(W.ll(b, y)), 4), extra_logloss=round(m, 5), lo=round(lo, 5), hi=round(hi, 5)))
    T = pd.DataFrame(out)
    T.to_csv(W.RES / "staleness.csv", index=False)
    print(T.to_string())


if __name__ == "__main__":
    main()
