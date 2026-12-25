"""What do old ratings cost? Every NFL and FBS game of 2021 to 15 Dec 2026 forecast by the served rating code from results known 0-6, 7-13, 14-20 and 28-34 days before it.
    python stale.py  -> results/staleness.csv   (diagnostic of plan_20261223.md, no choice is made from it)"""
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lines as Z  # noqa: E402
import walk as W  # noqa: E402

V1, M = W.V1, W.M
AGES = (0, 7, 14, 28)


def states(d, cuts):
    """Team states before each cut day from ONE pass over the history (the ratings only ever use earlier games)."""
    prm = {k: v for k, v in V1._load()["stage1"].items() if isinstance(v, dict)}
    for c in cuts:
        _, R = M.rate(d[d.day < c].reset_index(drop=True), prm, return_state=True)
        teams = {}
        for (pool, key), t in R.teams.items():
            teams.setdefault(pool, {})[key] = dict(O=t.O, D=t.D, P=t.P, pO=t.pO, pD=t.pD, prevS=t.prevS, n=t.n, games=t.games, season=t.season, last=t.last, div=t._div, conf="", names=[key], key=key)
        yield c, teams, {p: dict(mu=v) for p, v in R.mu.items()}


def main():
    d = M.load()
    d = d[d.day < 20803].reset_index(drop=True)
    B = pd.read_pickle(W.WORK + "/base.pkl")
    B = B[(B.season >= 2021) & B.comp.isin(["NFL", "NCAA FBS"])].reset_index(drop=True)
    cf = d.set_index("source_ref").conf_game.to_dict()
    cuts = sorted({int(x) for y in range(2021, 2027) for x in range((pd.Timestamp(f"{y}-08-03") - M.EPOCH).days, min((pd.Timestamp(f"{y + 1}-02-14") - M.EPOCH).days, 20803), 7)})
    mu, t0 = {a: np.full((len(B), 2), np.nan) for a in AGES}, time.time()
    done = W.WORK + "/stale.npz"
    if os.path.exists(done):                                   # the replay takes ten minutes; delete the file to run it again
        z = np.load(done)
        mu, cuts = {a: z[str(a)] for a in AGES}, []
    for n, (c, teams, pools) in enumerate(states(d, cuts)):
        for a in AGES:
            for i in np.where((B.day >= c + a) & (B.day < c + a + 7))[0]:
                r = B.iloc[i]
                pool = "NFL" if r.comp == "NFL" else "NCAA"
                if r.home not in teams.get(pool, {}) or r.away not in teams[pool]:
                    continue
                # the true rest days stay known (a request can give them): only the ratings are old
                tm = {**teams[pool], r.home: dict(teams[pool][r.home], last=float(r.day - r.rest_h)), r.away: dict(teams[pool][r.away], last=float(r.day - r.rest_a))}
                _, _, x = V1.game_distribution("NFL" if pool == "NFL" else "NCAA", r.home, r.away, int(r.day), bool(r.neutral), conf_game=int(cf[r.source_ref]), teams={**teams, pool: tm}, pools=pools, year_key=str(r.year))
                mu[a][i] = x["mu_m"], x["mu_t"]
        if n % 20 == 0:
            print(n, "of", len(cuts), round(time.time() - t0), flush=True)
    np.savez_compressed(done, **{str(a): v for a, v in mu.items()})
    ok = np.all([np.isfinite(v[:, 0]) for v in mu.values()], 0)
    B, mu = B[ok].reset_index(drop=True), {a: v[ok] for a, v in mu.items()}
    p = {}
    for a, v in mu.items():
        pm, pt = W.pmfs(B, v[:, 0], v[:, 1])
        p[a], km, kt = Z.at_lines(pm, pt, mu[0][:, 0], mu[0][:, 1])
    y = Z.outcomes(B, km, kt)
    rows = []
    for c in ("NFL", "NCAA FBS"):
        for late in (False, True):
            j = np.where((B.comp == c) & ((not late) | pd.to_datetime(B.date).dt.month.isin([12, 1, 2])))[0]
            for a in AGES[1:]:
                e, lo, hi = Z.boot(Z.ll(p[a][j], y[j]) - Z.ll(p[0][j], y[j]))
                m, t = (B.hs - B.as_).to_numpy(float)[j], (B.hs + B.as_).to_numpy(float)[j]
                rows.append(dict(comp=c, months="Dec-Feb" if late else "all", days_old=f"{a}-{a + 6}", games=len(j), extra_logloss=round(e, 5), lo=round(lo, 5), hi=round(hi, 5),
                                 mae_margin_fresh=round(np.abs(m - mu[0][j, 0]).mean(), 2), mae_margin_old=round(np.abs(m - mu[a][j, 0]).mean(), 2),
                                 mae_total_fresh=round(np.abs(t - mu[0][j, 1]).mean(), 2), mae_total_old=round(np.abs(t - mu[a][j, 1]).mean(), 2)))
    T = pd.DataFrame(rows)
    T.to_csv(Z.RES + "/staleness.csv", index=False)
    print(T.to_string())


if __name__ == "__main__":
    main()
