"""The refit against the release on the games that finished after the training cutoff (2026-12-21T13:00Z). Neither has seen them; nothing is chosen from them.
    python score_new.py   -> results/new_games.csv
Five of the six were already looked at in the first round of 23 December (label "inspected"); one is unseen. Bare requests plus the dates of each side's last game."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lines as Z  # noqa: E402
import walk as W  # noqa: E402

M, FT = W.PF, W.SW + "/data/american_football/final_training"


def main():
    R = pd.read_csv(FT + "/after_cutoff.csv.gz")
    B = pd.read_csv(FT + "/games.csv.gz", usecols=["date", "home", "away", "season"], dtype=str)
    last = {}
    for r in B[B.season == "2026"].itertuples():
        last[r.home] = last[r.away] = r.date[:10]
    mu, ps = {}, {}
    for arm, on in (("release", False), ("refit", True)):
        M.use_retrain(on)
        for i, r in enumerate(R.itertuples()):
            pool = W.V1._load()["teams"][r.pool]
            h, a = (max((n for n in pool[k]["names"] if n != k), key=len) for k in (r.home, r.away))         # the longest stored name of the side
            g = dict(sport="American football", competition=r.comp, home=h, away=a, scheduled_start=str(r.start_utc).replace("Z", "+00:00"), neutral=bool(r.neutral))
            g.update({k: last[t] for k, t in (("home_last_played", r.home), ("away_last_played", r.away)) if t in last})
            x = M._dist(g, None)
            mu.setdefault(arm, []).append(x["mu"])
            c = mu["release"][i]
            p, km, kt = Z.at_lines(x["pm"][None], x["pt"][None], np.array([c[0]]), np.array([c[1]]))
            ps.setdefault(arm, []).append(p[0])
            if on:
                R.loc[i, ["home_name", "away_name"]] = h, a
            R.loc[i, "k"] = i
            ps.setdefault("y", {})[i] = Z.outcomes(pd.DataFrame(dict(hs=[r.hs], as_=[r.as_])), km, kt)[0]
    y = np.array([ps["y"][i] for i in range(len(R))])
    po, pn = np.array(ps["release"]), np.array(ps["refit"])
    T = pd.DataFrame(dict(comp=R.comp, start_utc=R.start_utc, home=R.home_name, away=R.away_name, score=R.hs.astype(str) + "-" + R.as_.astype(str), label=np.where(R.home_name.str.startswith("Washington"), "unseen", "inspected")))
    for j, k in enumerate(("margin", "total")):
        T[k + "_release"], T[k + "_refit"] = np.round([m[j] for m in mu["release"]], 1), np.round([m[j] for m in mu["refit"]], 1)
    T["logloss_release"], T["logloss_refit"] = np.nanmean(Z.ll(po, y), 1).round(4), np.nanmean(Z.ll(pn, y), 1).round(4)
    print(T.to_string())
    print(T.groupby("label")[["logloss_release", "logloss_refit"]].agg(["mean", "size"]).round(4).to_string())
    T.to_csv(Z.RES + "/new_games.csv", index=False)


if __name__ == "__main__":
    main()
