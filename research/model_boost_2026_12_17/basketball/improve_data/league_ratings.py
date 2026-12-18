"""Margin/total ratings for the leagues that were missing from the boost table (Japan B.LEAGUE, Korea KBL), built from
the improvement round's results tables (DATA agent, 18 Dec 2026).

    python league_ratings.py value     # out-of-time check: dev years pick K, test 2023-2026 touched once
    python league_ratings.py export    # params/league_ratings.json: state after every game to date (committed)

Model (per league, one pass in date order, every prediction uses only earlier games):
    E[margin] = hca + r_home - r_away            (hca = 0 at a neutral site)
    E[total]  = mu_t + t_home + t_away
  after the game: r_home += k_m * resid_m, r_away -= k_m * resid_m; t_home, t_away += k_t * resid_t;
  hca and mu_t move with a slow rate (0.01); at each new season every rating is multiplied by `carry`.
  A team never seen starts at 0 (a promoted B2 team: 0, no B2 history used here).
Baseline it is compared with = what predict.py gives a competition it does not know ('generic other-league prior'),
improved to a fair version: the league's own running home edge and mean total (the same pass with k_m = k_t = 0).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball/improve_data"
LEAGUES = {
    "Basketball/Japan B.LEAGUE": ("bleague_results", lambda d: d.loc[d.tier.eq("B1")]),
    "Basketball/KBL": ("kbl_results", lambda d: d.loc[d.stage.isin(["REG", "PO", "FINAL"])]),
}
DEV_END, TEST_START = "2022-08-01", "2023-01-01"
GRID_KM = (0.0, 0.03, 0.05, 0.07, 0.09, 0.12)
GRID_KT = (0.0, 0.02, 0.04, 0.06, 0.08)
GRID_CARRY = (0.5, 0.7, 0.85)


def season_key(date):
    y, m = int(date[:4]), int(date[5:7])
    return y if m >= 8 else y - 1


def run(d, k_m, k_t, carry, init=None):
    """one pass; returns per-game predictions (mu_m, mu_t before the game) and the final state"""
    st = init or {"r": {}, "t": {}, "hca": 2.5, "mu_t": 160.0, "season": None, "n": {}, "date": None}
    pm, pt = np.empty(len(d)), np.empty(len(d))
    for i, g in enumerate(d.itertuples(index=False)):
        s = season_key(g.date)
        if st["season"] is not None and s != st["season"]:
            st["r"] = {k: v * carry for k, v in st["r"].items()}
            st["t"] = {k: v * carry for k, v in st["t"].items()}
        st["season"] = s
        rh, ra = st["r"].get(g.home, 0.0), st["r"].get(g.away, 0.0)
        th, ta = st["t"].get(g.home, 0.0), st["t"].get(g.away, 0.0)
        h = 0.0 if g.neutral else st["hca"]
        pm[i] = h + rh - ra
        pt[i] = st["mu_t"] + th + ta
        em = (g.home_score - g.away_score) - pm[i]
        et = (g.home_score + g.away_score) - pt[i]
        st["r"][g.home], st["r"][g.away] = rh + k_m * em, ra - k_m * em
        st["t"][g.home], st["t"][g.away] = th + k_t * et, ta + k_t * et
        if not g.neutral:
            st["hca"] += 0.01 * em
        st["mu_t"] += 0.01 * et
        for tm in (g.home, g.away):
            st["n"][tm] = st["n"].get(tm, 0) + 1
        st["date"] = g.date
    return pm, pt, st


def load(name):
    tab, flt = LEAGUES[name]
    d = flt(pd.read_parquet(PRIV / f"tables/{tab}.parquet"))
    return d.sort_values(["date", "game_id"]).reset_index(drop=True)


def _ll_win(mu, sd, y):
    p = 0.5 * (1 + np.vectorize(math.erf)(mu / (sd * math.sqrt(2))))
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def boot(x, n=2000, seed=1):
    r = np.random.default_rng(seed)
    idx = r.integers(0, len(x), size=(n, len(x)))
    m = x[idx].mean(1)
    return float(x.mean()), float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))


def value():
    rows, chosen = [], {}
    for name in LEAGUES:
        d = load(name)
        y_m = (d.home_score - d.away_score).to_numpy(float)
        y_t = (d.home_score + d.away_score).to_numpy(float)
        dev = (d.date < DEV_END).to_numpy() & (d.date >= d.date.min()[:4] + "-12-31")   # skip the first months
        test = (d.date >= TEST_START).to_numpy()
        best = None
        for km in GRID_KM:
            for kt in GRID_KT:
                for c in GRID_CARRY:
                    pm, pt, _ = run(d, km, kt, c)
                    sc = np.mean(np.abs(y_m - pm)[dev]) + 0.5 * np.mean(np.abs(y_t - pt)[dev])
                    if best is None or sc < best[0]:
                        best = (sc, km, kt, c)
        _, km, kt, c = best
        pm, pt, _ = run(d, km, kt, c)
        bm, bt, _ = run(d, 0.0, 0.0, 1.0)
        sd_m = float(np.std((y_m - pm)[dev]))
        sd_b = float(np.std((y_m - bm)[dev]))
        chosen[name] = {"k_m": km, "k_t": kt, "carry": c, "sd_margin": sd_m, "sd_total": float(np.std((y_t - pt)[dev])),
                        "dev_games": int(dev.sum()), "test_games": int(test.sum())}
        ok = test & (y_m != 0)
        win = (y_m > 0).astype(float)
        for fam, base, mod in (("margin MAE", np.abs(y_m - bm), np.abs(y_m - pm)),
                               ("total MAE", np.abs(y_t - bt), np.abs(y_t - pt)),
                               ("winner log loss", _ll_win(bm, sd_b, win), _ll_win(pm, sd_m, win))):
            msk = ok if fam == "winner log loss" else test
            diff = (mod - base)[msk]
            m, lo, hi = boot(diff)
            rows.append({"league": name, "family": fam, "period": "test 2023-01-01..2026-12-17", "games": int(msk.sum()),
                         "baseline_league_prior": round(float(base[msk].mean()), 5),
                         "rating": round(float(mod[msk].mean()), 5), "diff": round(m, 5), "lo": round(lo, 5),
                         "hi": round(hi, 5)})
    out = pd.DataFrame(rows)
    out.to_csv(HERE / "results/league_ratings_value.csv", index=False)
    (HERE / "params").mkdir(exist_ok=True)
    (HERE / "params/league_ratings_choice.json").write_text(json.dumps(chosen, indent=1))
    print(out.to_string(), flush=True)
    print(json.dumps(chosen, indent=1))
    return out


def export():
    ch = json.loads((HERE / "params/league_ratings_choice.json").read_text())
    out = {"built": pd.Timestamp.now("UTC").strftime("%Y-%m-%dT%H:%MZ"), "leagues": {}}
    for name, c in ch.items():
        d = load(name)
        _, _, st = run(d, c["k_m"], c["k_t"], c["carry"])
        out["leagues"][name] = {**c, "state_date": st["date"], "season": st["season"], "hca": round(st["hca"], 3),
                                "mu_t": round(st["mu_t"], 3),
                                "r": {k: round(v, 3) for k, v in st["r"].items()},
                                "t": {k: round(v, 3) for k, v in st["t"].items()}, "n": st["n"]}
    (HERE / "params/league_ratings.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print({k: (v["state_date"], len(v["r"])) for k, v in out["leagues"].items()})


if __name__ == "__main__":
    {"value": value, "export": export}[sys.argv[1]]()
