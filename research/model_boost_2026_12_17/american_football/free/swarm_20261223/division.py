"""NFL division games: the ridge and tree were fitted with conf_game = 1 for them, the served path always sends 0 (predict.py, game_distribution). What does that cost?
    python division.py  -> results/division_flag.csv"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lines as Z  # noqa: E402
import walk as W  # noqa: E402

d, F = W.E.features(W.M.load())
nfl = d.comp.eq("NFL")
print("stored NFL games flagged as division games by season:", d[nfl].groupby("season").conf_game.mean().round(3).to_dict())
G = F.copy()
G.loc[nfl, "conf_game"] = 0.0
print("feature columns that read the flag:", [c for c in F.columns if not np.allclose(F[c].to_numpy(float), G[c].to_numpy(float), equal_nan=True)])
m1, t1 = W.base_means(d, F)
m0, t0 = W.base_means(d, G)
i = np.where(np.isfinite(m1))[0]
B = pd.read_pickle(W.WORK + "/base.pkl")
assert (d.source_ref.to_numpy()[i] == B.source_ref.to_numpy()).all()
dm, dt = (m0 - m1)[i], (t0 - t1)[i]
k = B.comp.eq("NFL").to_numpy() & (d.conf_game.to_numpy()[i] == 1) & (B.game_type != "REG").to_numpy() | (B.comp.eq("NFL").to_numpy() & (d.conf_game.to_numpy()[i] == 1))
print("games changed:", int(((dm != 0) | (dt != 0)).sum()), "mean absolute change, margin and total:", np.abs(dm[k]).mean().round(2), np.abs(dt[k]).mean().round(2), "signed", dm[k].mean().round(2), dt[k].mean().round(2))
rows = []
for info in ("n", "f"):
    _, p, y, mm, mt = Z.base(info)
    j = np.where(k)[0]
    S = B.iloc[j]
    pm, pt = W.pmfs(S, (mm + dm)[j], (mt + dt)[j])
    q = Z.at_lines(pm, pt, mm[j], mt[j])[0]                      # as served now (flag 0), at the same lines
    diff = Z.ll(p[j], y[j]) - Z.ll(q, y[j])                      # repaired minus served
    per = Z.period(S)
    for a in ("2017-2022", "2023-15 Dec 2026"):
        for f in ("ALL", "HANDICAP", "TOTAL", "WINNER"):
            c = np.ones(11, bool) if f == "ALL" else Z.FAM == f
            r = per == a
            e, lo, hi = Z.boot(diff[np.ix_(r, c)])
            rows.append(dict(info=info, period=a, family=f, division_games=int(r.sum()), served=round(np.nanmean(Z.ll(q[np.ix_(r, c)], y[j][np.ix_(r, c)])), 5), repaired_minus_served=round(e, 5), lo=round(lo, 5), hi=round(hi, 5)))
T = pd.DataFrame(rows)
T.to_csv(Z.RES + "/division_flag.csv", index=False)
print(T.to_string())
