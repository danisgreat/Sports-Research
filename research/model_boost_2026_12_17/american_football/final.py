"""Fit and write the committed parameters (params/) from the private table.

    python final.py
Writes params/stage1.json, params/state.csv, params/pools.json, params/stage2.json (ridge corrections refitted each
1 January 2016-2026 and on everything through 15 Dec 2026 as "2027"), params/stage3.json (distribution fits per year).
"""
from __future__ import annotations

import csv
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import experiments as E  # noqa: E402
import model as M  # noqa: E402

PAR = os.path.join(HERE, "params")
STATE_DATE = "2026-12-15"
HALF_LIFE = 4.0
NU_M, NU_T = 8.0, 12.0


def team_names(d):
    names = {}
    for r in d.itertuples():
        for key, nm in ((r.home, r.home_name), (r.away, r.away_name)):
            if isinstance(nm, str) and nm:
                names.setdefault(key, set()).add(nm)
    e = E.M  # noqa
    import data as D
    rows = D.espn_rows("espnday_collegefootball_*.json")
    for r in rows.itertuples():
        for side in ("home", "away"):
            tid = getattr(r, side + "_id")
            if tid is None or (isinstance(tid, float) and np.isnan(tid)):
                continue
            key = "e" + str(int(tid))
            for f in ("_name", "_location", "_abbr"):
                v = getattr(r, side + f)
                if isinstance(v, str) and v:
                    names.setdefault(key, set()).add(v)
    return names


HGB = dict(max_iter=150, learning_rate=0.06, max_leaf_nodes=15, min_samples_leaf=100, l2_regularization=1.0)


def hgb_fit(d, F, year):
    jan = (pd.Timestamp(f"{year}-01-01") - M.EPOCH).days
    start = np.array([E.TRAIN_FROM.get(p, 2012) for p in d.rpool])
    tr = (d.day.to_numpy() < jan) & (d.season.to_numpy() >= start)
    w = E.weights(d[tr], year, HALF_LIFE)
    XT = F[E.TREE].to_numpy()
    out = {"names": E.TREE}
    m = (d.hs - d.as_).to_numpy(float)
    t = (d.hs + d.as_).to_numpy(float)
    for tgt, y, base in (("m", m, F.r_margin.to_numpy()), ("t", t, F.r_total.to_numpy())):
        g = HistGradientBoostingRegressor(loss="squared_error", random_state=0, **HGB)
        g.fit(XT[tr], y[tr] - base[tr], sample_weight=w)
        out[tgt] = M.export_hgb(g, decimals=9)
        chk = np.array([M.hgb_eval(out[tgt], list(r)) for r in XT[-50:]])
        assert np.abs(chk - g.predict(XT[-50:])).max() < 1e-3
    return out


def ridge_fit(d, F, year):
    X, names = E.design_lin(F, M.COMPS)
    jan = (pd.Timestamp(f"{year}-01-01") - M.EPOCH).days
    start = np.array([E.TRAIN_FROM.get(p, 2012) for p in d.rpool])
    tr = (d.day.to_numpy() < jan) & (d.season.to_numpy() >= start)
    w = E.weights(d[tr], year, HALF_LIFE)
    mu_x, sd_x = X[tr].mean(0), X[tr].std(0) + 1e-9
    Z = (X - mu_x) / sd_x
    out = {}
    m = (d.hs - d.as_).to_numpy(float)
    t = (d.hs + d.as_).to_numpy(float)
    for tgt, y, base in (("m", m, F.r_margin.to_numpy()), ("t", t, F.r_total.to_numpy())):
        r = Ridge(alpha=3.0).fit(Z[tr], y[tr] - base[tr], sample_weight=w)
        out[tgt] = dict(names=names, mean=mu_x.tolist(), sd=sd_x.tolist(), coef=r.coef_.tolist(),
                        intercept=float(r.intercept_))
    return out


def main():
    os.makedirs(PAR, exist_ok=True)
    d = M.load()
    d = d[d.date <= STATE_DATE].reset_index(drop=True)
    prm = E.stage1_params()
    _, R = M.rate(d, prm, return_state=True)
    F = E.features(d)[1]
    state_day = int((pd.Timestamp(STATE_DATE) - M.EPOCH).days)
    s1 = {k: v for k, v in prm.items()}
    s1["state_day"] = state_day
    json.dump(s1, open(os.path.join(PAR, "stage1.json"), "w"), indent=1)
    json.dump({p: {"mu": v} for p, v in R.mu.items()}, open(os.path.join(PAR, "pools.json"), "w"), indent=1)
    names = team_names(d)
    with open(os.path.join(PAR, "state.csv"), "w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        conf = {}
        for r in d.itertuples():
            conf[r.home], conf[r.away] = r.conf_home if isinstance(r.conf_home, str) else "", \
                r.conf_away if isinstance(r.conf_away, str) else ""
        w.writerow(["pool", "team", "names", "div", "conf", "O", "D", "P", "pO", "pD", "prevS", "n", "games", "season", "last"])
        for (pool, key), t in sorted(R.teams.items()):
            if t.last is not None and state_day - t.last > 3 * 365 and pool == "NCAA" and t._div in ("ii", "iii", "na"):
                continue  # long-gone lower-division sides
            nm = sorted(names.get(key, set()) | ({key} if pool != "NCAA" else set()))
            w.writerow([pool, key, "|".join(n.replace("|", "/") for n in nm), t._div,
                        conf.get(key, "") if pool == "NCAA" else "", round(t.O, 4), round(t.D, 4),
                        round(t.P, 4), round(t.pO, 4), round(t.pD, 4), round(t.prevS, 4), t.n, t.games, t.season,
                        t.last])
    s2 = {str(y): ridge_fit(d, F, y) for y in range(2016, 2028)}
    json.dump(s2, open(os.path.join(PAR, "stage2.json"), "w"), separators=(",", ":"))
    hg = {}
    for y in range(2016, 2028):
        hg[str(y)] = hgb_fit(d, F, y)
        print("hgb", y, flush=True)
    json.dump(hg, open(os.path.join(PAR, "stage2_hgb.json"), "w"), separators=(",", ":"))
    # stage 3: out-of-time residuals of earlier years (folds/stage2.parquet ensemble means)
    res = pd.read_parquet(os.path.join(M.PRIV, "folds/stage2.parquet"))
    res["ens_m"], res["ens_t"] = (res.ridge_m + res.hgb_m) / 2, (res.ridge_t + res.hgb_t) / 2
    full = M.load()
    full = full[full.date <= STATE_DATE].reset_index(drop=True)
    assert len(res) == len(M.load()), "stage2.parquet must come from the current table"
    mu_m, mu_t = res.ens_m.to_numpy(float)[:len(full)], res.ens_t.to_numpy(float)[:len(full)]
    yr = full.date.str[:4].astype(int).to_numpy()
    grp = full.comp.map(E.SCALE_GROUP).to_numpy()
    m = (full.hs - full.as_).to_numpy(float)
    t = (full.hs + full.as_).to_numpy(float)
    have = np.isfinite(mu_m) & np.isfinite(mu_t)
    rng = np.random.default_rng(0)
    s3 = {}
    for year in range(2016, 2028):
        s3[str(year)] = {}
        for g in ("NFL", "PRE", "NCAA", "CFL"):
            tr = np.where(have & (grp == g) & (yr < year) & (yr >= 2013))[0]
            if len(tr) > 20000:
                tr = np.sort(rng.choice(tr, 20000, replace=False))
            thm, wm = E.fit_dist(m[tr], mu_m[tr], "margin", NU_M)
            tht, wt = E.fit_dist(t[tr], mu_t[tr], "total", NU_T)
            s3[str(year)][g] = dict(thm=[float(x) for x in thm], wm=[round(float(x), 5) for x in wm],
                                    tht=[float(x) for x in tht], wt=[round(float(x), 5) for x in wt],
                                    nu_m=NU_M, nu_t=NU_T, n=int(len(tr)))
        print("stage3", year, flush=True)
    json.dump(s3, open(os.path.join(PAR, "stage3.json"), "w"), separators=(",", ":"))
    for f in os.listdir(PAR):
        print(f, os.path.getsize(os.path.join(PAR, f)))


if __name__ == "__main__":
    main()
