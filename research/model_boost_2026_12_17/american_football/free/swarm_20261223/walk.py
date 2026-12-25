"""Walk-forward forecasts of the served price-free model for every NFL, FBS and FCS game since 2016 (23 Dec 2026 round).

    python walk.py            -> data/american_football/work/base.pkl   (one row per game: features, means, pmf inputs)

Nothing is refitted: each year uses the committed ridge, tree, spread and NFL block fitted on games before 1 January of that year. Ratings are replayed day by day,
so a game only sees results of earlier days. The odds columns of nflverse's games.csv are dropped at read."""
from pathlib import Path
import importlib.util
import json
import math
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
FREE = os.path.dirname(HERE)
SPORT = os.path.dirname(FREE)
SW = os.environ.get("SPORTS_WORK", (Path.home() / "sports_swarm_20261223").as_posix())      # holds data/ and training/
WORK = SW + "/data/american_football/work"
RAW = SW + "/data/american_football/raw"
sys.path[:0] = [SPORT, FREE]
import model as M  # noqa: E402
import experiments as E  # noqa: E402  (feature and design functions only)

_s = importlib.util.spec_from_file_location("pf", os.path.join(FREE, "predict_free.py"))
PF = importlib.util.module_from_spec(_s)
_s.loader.exec_module(PF)
V1, V2, L = PF.V1, PF.V2, PF.L
MR, TR = PF.MR, PF.TR
ODDS = {"away_moneyline", "home_moneyline", "spread_line", "away_spread_odds", "home_spread_odds", "total_line", "under_odds", "over_odds"}


def nflverse(path=RAW + "/nfldata_games.csv"):
    g = pd.read_csv(path, low_memory=False, usecols=lambda c: c not in ODDS)
    fr = {"STL": "LA", "SD": "LAC", "OAK": "LV", "LAR": "LA"}
    g["h"], g["a"] = g.home_team.replace(fr), g.away_team.replace(fr)
    return g


def hgb(model, X):
    """All rows at once through the exported trees."""
    out = np.full(len(X), model["base"])
    for t in model["trees"]:
        f, th, ml, lf, rt, leaf, v, cat = (np.asarray(t[k]) for k in ("f", "t", "ml", "l", "r", "leaf", "v", "cat"))
        assert not cat.any()
        i = np.zeros(len(X), int)
        while True:
            go = leaf[i] == 0
            if not go.any():
                break
            x = X[np.arange(len(X)), f[i]]
            left = np.where(np.isnan(x), ml[i] == 1, x <= th[i])
            i = np.where(go, np.where(left, lf[i], rt[i]), i)
        out += v[i]
    return out


def nfl_blocks(d, F, g):
    """Quarterback, travel and weather inputs of edge/predict_v2.py per NFL game, for a bare request ("n_") and for one with the starters and weather ("f_")."""
    st = V2._load()["st"]
    S, T, clim = st["stadium"], st["teams"], st["climate"]
    pos = dict(zip(d.source_ref.astype(str), d.index))
    g = g[g.game_id.isin(pos)].copy()
    g["row"] = g.game_id.map(pos)
    g = g.sort_values(["gameday", "gametime", "game_id"])
    rm, rt = F.r_margin.to_numpy(), F.r_total.to_numpy()
    qs, qn, ql, starts, hist, out, pend, cur = {}, {}, {}, {}, {}, {}, [], None
    val = lambda q: qs.get(q, 0.0) / (qn.get(q, 0.0) + 8.0) if isinstance(q, str) else 0.0  # noqa: E731
    for r in g.itertuples():
        dy = pd.Timestamp(r.gameday).toordinal()
        if dy != cur:
            for q, e in pend:
                if isinstance(q, str):
                    dec = 0.5 ** ((cur - ql.get(q, cur)) / 730.0)
                    qs[q], qn[q], ql[q], starts[q] = qs.get(q, 0.0) * dec + e, qn.get(q, 0.0) * dec + 1.0, cur, starts.get(q, 0) + 1
            pend, cur = [], dy
        i, x = r.row, {}
        q2 = {}
        for s, t, q in (("h", r.h, r.home_qb_id), ("a", r.a, r.away_qb_id)):
            h = hist.get(t, [])
            base = float(np.mean([val(k) for k in h[-6:]])) if h else 0.0
            last = h[-1] if h else None
            q2["n_" + s] = (0.0, float(starts.get(last, 0) < 3), val(last) - base)
            q2["f_" + s] = (float(last is not None and isinstance(q, str) and q != last), float(isinstance(q, str) and starts.get(q, 0) < 3), val(q) - base if isinstance(q, str) else 0.0)
        th, ta = T[r.h], T[r.a]
        lat, lon = S[th["stadium"]]
        hh = int(str(r.gametime).split(":")[0]) if ":" in str(r.gametime) else 13
        x.update(trv_a=V2._hav(ta["lat"], ta["lon"], lat, lon) / 1000, tz_a=abs((lon - ta["lon"]) / 15), w2e=float(ta["lon"] < -110 and lon > -95 and hh <= 13), intl=0.0)
        ind = float(str(r.roof) in ("dome", "closed"))
        ind0 = float(str(th["roof"]).lower() in ("dome", "closed"))
        c = clim.get(f"{th['stadium']}|{pd.Timestamp(r.gameday).month}") or dict(wind=0.0, cold=0.0)
        have = ind == 0 and r.wind == r.wind and r.temp == r.temp
        wx = {"n_": (0.0 if ind0 else c["wind"], 0.0 if ind0 else c["cold"], ind0),
              "f_": (min(max(r.wind - 8, 0), 20), max(45 - r.temp, 0) / 10, 0.0) if have else (0.0 if ind else c["wind"], 0.0 if ind else c["cold"], ind)}
        for k in ("n_", "f_"):
            H, A = q2[k + "h"], q2[k + "a"]
            x.update({k + "qd": H[2] - A[2], k + "qn": H[1] - A[1], k + "qch": H[0], k + "qca": A[0], k + "qs": H[2] + A[2], k + "qns": H[1] + A[1],
                      k + "wind": wx[k][0], k + "cold": wx[k][1], k + "indoor": wx[k][2], k + "outdoor": 1 - wx[k][2]})
        x.update(week=r.week, game_type=r.game_type)
        out[i] = x
        pend += [(r.home_qb_id, r.home_score - (rt[i] + rm[i]) / 2), (r.away_qb_id, r.away_score - (rt[i] - rm[i]) / 2)]
        hist.setdefault(r.h, []).append(r.home_qb_id)
        hist.setdefault(r.a, []).append(r.away_qb_id)
    return pd.DataFrame.from_dict(out, orient="index")


def base_means(d, F, first=2016):
    """Mean margin and total of main's predict.py (rating + mean of ridge and tree corrections), committed fits only."""
    C = V1._load()
    yr = d.date.str[:4].astype(int).to_numpy()
    X, names = E.design_lin(F, M.COMPS)
    XT = F[E.TREE].to_numpy(float)
    mu = {"m": np.full(len(d), np.nan), "t": np.full(len(d), np.nan)}
    for y in range(first, 2027):
        te = np.where((yr == y) & d.comp.isin(["NFL", "NCAA FBS", "NCAA FCS"]).to_numpy())[0]
        for k, b in (("m", F.r_margin), ("t", F.r_total)):
            s = C["stage2"][str(y)][k]
            assert s["names"] == names and C["hgb"][str(y)]["names"] == E.TREE
            rid = ((X[te] - np.array(s["mean"])) / np.array(s["sd"])) @ np.array(s["coef"]) + s["intercept"]
            mu[k][te] = b.to_numpy()[te] + 0.5 * (rid + hgb(C["hgb"][str(y)][k], XT[te]))
    return mu["m"], mu["t"]


def add_blocks(d, F, B):
    s4 = V2._load()["s4"]["coefs"]
    for k in ("n_", "f_"):
        am, at = np.zeros(len(B)), np.zeros(len(B))
        for y in B.year.unique():
            j = np.where((B.year == y) & (B.comp == "NFL"))[0]
            cf = s4[str(y)]
            get = lambda n, j=j, k=k: B[n if n in B else k + n].to_numpy(float)[j]  # noqa: E731
            am[j] = sum(v * get(n) for n, v in cf["m"].items())
            at[j] = sum(v * get(n) for n, v in cf["t"].items())
        B[k + "mu_m"], B[k + "mu_t"] = B.mu_m + am, B.mu_t + at
    return B


def pmfs(B, mu_m, mu_t):
    """Margin and total distributions exactly as predict_free._dist serves them."""
    pm, pt = np.zeros((len(B), len(MR)), np.float32), np.zeros((len(B), len(TR)), np.float32)
    for i, (c, y, P, e, post) in enumerate(zip(B.comp, B.year, B.Psum, B.early, B.post)):
        a, b = PF._spread(c, mu_m[i], mu_t[i], P, e, str(y) if y >= 2017 or not c.startswith("NCAA") else "2017")
        if post or c.startswith("NCAA"):
            a = np.where(MR == 0, 0, a)
            a = a / a.sum()
        pm[i], pt[i] = a, b
    return pm, pt


def build():
    os.makedirs(WORK, exist_ok=True)
    d, F = E.features(M.load())
    mm, mt = base_means(d, F)
    k = np.isfinite(mm)
    n = nfl_blocks(d, F, nflverse())
    B = pd.concat([d[["comp", "season", "date", "day", "home", "away", "hs", "as_", "neutral", "stage", "div_home", "div_away", "conf_game", "source_ref"]],
                   F[["r_margin", "r_total", "nh", "na", "gh", "ga", "rest_h", "rest_a", "Psum", "early"]], n], axis=1)[k].copy()
    B["mu_m"], B["mu_t"], B["year"] = mm[k], mt[k], B.date.str[:4].astype(int)
    B["post"] = [float(V1._stage_of("NFL" if c == "NFL" else "NCAA", x) == "POST") for c, x in zip(B.comp, B.day)]
    B = add_blocks(d, F, B.reset_index(drop=True))
    B.to_pickle(WORK + "/base.pkl")
    print(B.groupby(["comp", "year"]).size().unstack(0))
    for k in ("mu_m", "n_mu_m", "f_mu_m"):
        print(k, (B.hs - B.as_ - B[k]).abs().groupby(B.comp).mean().round(3).to_dict())
    for k in ("mu_t", "n_mu_t", "f_mu_t"):
        print(k, (B.hs + B.as_ - B[k]).abs().groupby(B.comp).mean().round(3).to_dict())


if __name__ == "__main__":
    build()
