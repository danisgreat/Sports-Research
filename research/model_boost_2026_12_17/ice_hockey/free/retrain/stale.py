"""Leagues without permitted results this season, tested as they would be served: ratings, level and calibration stop at the end of the season before; rest days unknown.
python stale.py OUT       (after engine.py tune and walk, and compare.py)"""
import json, pickle, sys
from pathlib import Path
import numpy as np, pandas as pd
import engine as E, compare as C


def season(d, tuned, y, w_b):
    """Forecasts of season y/y+1 for the leagues of compare.STALE from games before 1 July y."""
    a, b = E.dayno(f"{y}-07-01"), E.dayno(f"{y + 1}-07-01")
    x = d[(d.day < a) | ((d.day < b) & d.comp.isin(C.STALE))].reset_index(drop=True)
    hide = (x.day >= a).to_numpy()
    out, pools = None, list(x.pool.unique())
    for part, w in (("A", 1 - w_b), ("B", w_b)):
        f = E.rate_all(x, {p: E.served_settings(p) if part == "A" else E.new_settings(tuned, p, a) for p in pools}, hide)
        X = E.features(f, x.stage.to_numpy())
        cal = E.calibrate(x[~hide], {k: v[~hide] for k, v in f.items()}, X[~hide], a)
        i = np.where(hide)[0]
        r = E.dists(cal, x.comp.to_numpy()[i], x.stage.to_numpy()[i], f["lh"][i], f["la"][i], X[i], f["mu"][i])[:2]
        out = [w * v for v in r] if out is None else [u + w * v for u, v in zip(out, r)]
        if part == "A":
            h, v = f["lev_h"][i], f["lev_a"][i]
            level = E.dists(cal, x.comp.to_numpy()[i], x.stage.to_numpy()[i], h, v, np.zeros((len(i), X.shape[1])), .5 * np.log(h * v))[:2]
            aux = {k: f[k][i] for k in ("nh", "na", "lev_h", "lev_a", "lev_n")}
    return x.iloc[i].reset_index(drop=True), out, level, aux


def main(out):
    out = Path(out)
    d = pd.read_pickle(out / "games.pkl"); tuned = pickle.load(open(out / "tune.pkl", "rb")); W = json.load(open(out / "weights.json"))
    R = [season(d, tuned, y, W[f"{E.dayno(f'{y}-07-01')}|ADDED"]) for y in (2024, 2025)]
    g = pd.concat([r[0] for r in R], ignore_index=True)
    V = {"PLAIN": [np.concatenate([r[1][i] for r in R]) for i in (0, 1)], "LEVEL": [np.concatenate([r[2][i] for r in R]) for i in (0, 1)]}
    aux = {k: np.concatenate([r[3][k] for r in R]) for k in R[0][3]}
    p, y = C.contracts(g, aux, V)
    L = {v: C.game_loss(p[v], y) for v in V}
    ok = (aux["nh"] >= 5) & (aux["na"] >= 5) & (aux["lev_n"] >= 100) & ~g.bounded.to_numpy()
    print("ratings of the season before, against the league's own level (seasons 2024-25 and 2025-26)")
    return {c: C.rules(c, g, ok & (g.comp == c).to_numpy(), p, y, L, V, int((d.comp == c).sum())) for c in C.STALE}


if __name__ == "__main__":
    print(main(sys.argv[1]))
