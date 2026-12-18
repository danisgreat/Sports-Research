"""Monte Carlo for the cricket model (research only): joint early-overs/full-innings draws, and the chase model.

Chase model (named side bats second). The defending total T is drawn from the batting-first model of the other
side; the chaser's unconstrained innings U from the batting-first model applied to the chaser (plus a chase shift),
with correlation rho between the two standardised residuals (same pitch and conditions). If U > T the chase ends at
T + 1 + overshoot (the empirical number of runs past the target on the winning ball); otherwise the innings ends at U.
shift and rho are chosen on 2012-2017 innings only.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd

import model as M

PRIV = Path(os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/cricket"))
SEED = 20261217


def zdraw(dist, u):
    """Inverse smoothed-empirical CDF draws from uniforms u (quantile table plus kernel noise)."""
    zq = np.asarray(dist["zq"])
    idx = np.clip((u * len(zq)).astype(int), 0, len(zq) - 1)
    return zq[idx]


def gauss_pair(n, rho, rng):
    a = rng.standard_normal(n)
    b = rho * a + math.sqrt(max(1 - rho ** 2, 0)) * rng.standard_normal(n)
    from scipy.special import ndtr
    return ndtr(a), ndtr(b)


def chase_draws(mu_t, mu_u, dist_tot, shift, rho, overshoot, n, rng):
    """(len(mu), n) array of simulated second-innings totals."""
    m = len(mu_t)
    ua, ub = gauss_pair(m * n, rho, rng)
    zt = zdraw(dist_tot, ua).reshape(m, n)
    zu = zdraw(dist_tot, ub).reshape(m, n)
    T = np.rint(mu_t[:, None] + M.sd_of(dist_tot, mu_t)[:, None] * zt).clip(0)
    muu = mu_u + shift
    U = np.rint(muu[:, None] + M.sd_of(dist_tot, muu)[:, None] * zu).clip(0)
    ov = rng.choice(len(overshoot), size=(m, n), p=overshoot)
    return np.where(U > T, T + 1 + ov, U)


def _oos_for_rows(t, key, kind, rows):
    """Walk-forward total-model predictions for arbitrary rows (e.g. innings-2 rows read as 'batting first')."""
    out = np.full(len(t), np.nan)
    year = t.year.to_numpy()
    for Y in range(2012, 2027):
        r = rows & (year == Y)
        f = PRIV / "wf_models" / f"{key}_{Y}.json"
        if not r.any() or not f.exists():
            continue
        m = json.loads(f.read_text())[kind]
        out[r] = M.predict_mean(m, t.loc[r, m["cols"]].to_numpy(float))
    return out


def fit_chase(t, oos, chosen, dist_final, draws_per=2000):
    rng = np.random.default_rng(SEED)
    year = t.year.to_numpy()
    res, total_draws, params = [], 0, {}
    for grp, key in (("T20", "T20_total"), ("ODI", "ODI_total")):
        gm = t.fmt.ne("ODI") if grp == "T20" else t.fmt.eq("ODI")
        alloc = 50 if grp == "ODI" else 20
        i2 = (t.inns.eq(2) & gm & t.sched_overs.ge(alloc) & t.target_overs.eq(alloc)).to_numpy()
        # settled: chase completed, all out, or the full allocation batted
        settled = i2 & (t.total.ge(t.target_runs) | t.allout | t.full_alloc).to_numpy()
        first = t[t.inns.eq(1)].set_index("match_id")
        mu_first = pd.Series(oos[key][chosen[key]], index=t.index)[t.inns.eq(1)]
        mu_first.index = t.match_id[t.inns.eq(1)]
        mu_t = t.match_id.map(mu_first).to_numpy(float)
        mu_u = _oos_for_rows(t, key, chosen[key], settled)
        okr = settled & np.isfinite(mu_t) & np.isfinite(mu_u)
        won = t.total.to_numpy() - t.target_runs.to_numpy()
        wm = okr & (won >= 0) & (year < 2018)
        ov = np.bincount(np.clip(won[wm].astype(int), 0, 6), minlength=7).astype(float)
        ov = (ov / ov.sum()).tolist()
        y = t.total.to_numpy(float)
        lvl = t.lvl_tot.to_numpy(float)
        sd = 32.0 if grp == "T20" else 62.0
        L = np.floor(lvl[:, None] + np.array([-1, -0.5, 0, 0.5, 1])[None, :] * sd) + 0.5
        hit = (y[:, None] > L).astype(float)
        dist = dist_final[key]

        def brier(rows, shift, rho, n):
            idx = np.where(rows)[0]
            sims = chase_draws(mu_t[idx], mu_u[idx], dist, shift, rho, np.asarray(ov), n, rng)
            p = (sims[:, :, None] > L[idx][:, None, :]).mean(axis=1)
            return float(((p - hit[idx]) ** 2).mean()), p, len(idx) * n

        dev = okr & (year >= 2012) & (year <= 2017)
        best = None
        for shift in (-10, -5, 0, 5, 10, 15):
            for rho in (0.0, 0.15, 0.3, 0.45, 0.6):
                b, _, nd = brier(dev, shift, rho, 400)
                total_draws += nd
                res.append(dict(group=grp, shift=shift, rho=rho, dev_brier=round(b, 5), dev_n=int(dev.sum())))
                if best is None or b < best[0]:
                    best = (b, shift, rho)
        _, shift, rho = best
        for per, (a, bnd) in (("2016-2026", (2016, 2026)), ("2018-2026", (2018, 2026))):
            test = okr & (year >= a) & (year <= bnd)
            b, p, nd = brier(test, shift, rho, draws_per)
            total_draws += nd
            # reference: ignore batting order (the batting-first probability for the chaser)
            idx = np.where(test)[0]
            pf = 1 - M.cdf(dist, ((L[idx] - mu_u[idx][:, None]) / M.sd_of(dist, mu_u[idx])[:, None]).ravel()
                           ).reshape(len(idx), -1)
            bf = float(((pf - hit[idx]) ** 2).mean())
            res.append(dict(group=grp, shift=shift, rho=rho, period=per, test_n=int(test.sum()),
                            chase_brier=round(b, 5), as_if_first_brier=round(bf, 5)))
        params[grp] = {"shift": shift, "rho": rho, "overshoot": ov}
    pd.DataFrame(res).to_csv(Path(__file__).resolve().parent / "results" / "chase.csv", index=False)
    params["draws"] = int(total_draws)
    return params


def monte_carlo(t, oos, chosen, res_dir, n=8000):
    """Joint (early overs, full innings) draws for every 2016-2026 first innings; returns draws used."""
    from validate import make_dist, target_arrays
    rng = np.random.default_rng(SEED + 1)
    year = t.year.to_numpy()
    i1 = t.inns.eq(1).to_numpy()
    rows_out, total = [], 0
    for kt, kp in (("T20_total", "T20_p"), ("ODI_total", "ODI_o10")):
        yt, okt, *_ = target_arrays(t, kt)
        yp, okp, *_ = target_arrays(t, kp)
        mt, mp = oos[kt][chosen[kt]], oos[kp][chosen[kp]]
        both = okt & okp & i1 & np.isfinite(mt) & np.isfinite(mp)
        sdt = 32.0 if kt.startswith("T20") else 62.0
        sdp = 11.0 if kt.startswith("T20") else 10.0
        acc = dict(n=0, br_mc=0.0, br_an=0.0, br4=0.0, br4_ind=0.0, maxdiff=0.0)
        for Y in range(2016, 2027):
            pool = both & (year < Y) & (year >= Y - 6)
            dt = make_dist(yt[pool] - mt[pool], mt[pool])
            dp = make_dist(yp[pool] - mp[pool], mp[pool])
            zt = (yt[pool] - mt[pool]) / M.sd_of(dt, mt[pool])
            zp = (yp[pool] - mp[pool]) / M.sd_of(dp, mp[pool])
            rows = np.where(both & (year == Y))[0]
            if not len(rows):
                continue
            Lt = np.floor(t.lvl_tot.to_numpy()[rows]) + 0.5
            Lp = np.floor(t.lvl_p.to_numpy()[rows]) + 0.5
            for s in range(0, len(rows), 400):
                r = rows[s:s + 400]
                k = rng.integers(0, len(zt), size=(len(r), n))
                jit = rng.normal(0, 0.12, size=(2, len(r), n))
                St = mt[r, None] + M.sd_of(dt, mt[r])[:, None] * (zt[k] + jit[0])
                Sp = mp[r, None] + M.sd_of(dp, mp[r])[:, None] * (zp[k] + jit[1])
                total += 2 * len(r) * n
                lt, lp = Lt[s:s + 400], Lp[s:s + 400]
                ot, op = (St > lt[:, None]), (Sp > lp[:, None])
                p_t, p_p = ot.mean(1), op.mean(1)
                an_t = 1 - M.cdf(dt, (lt - mt[r]) / M.sd_of(dt, mt[r]))
                ht, hp = yt[r] > lt, yp[r] > lp
                acc["br_mc"] += float(((p_t - ht) ** 2).sum())
                acc["br_an"] += float(((an_t - ht) ** 2).sum())
                acc["maxdiff"] = max(acc["maxdiff"], float(np.abs(p_t - an_t).max()))
                # four-way joint outcome (over/under early x over/under full)
                j = np.stack([(op & ot).mean(1), (op & ~ot).mean(1), (~op & ot).mean(1), (~op & ~ot).mean(1)], 1)
                ind = np.stack([p_p * p_t, p_p * (1 - p_t), (1 - p_p) * p_t, (1 - p_p) * (1 - p_t)], 1)
                obs = np.stack([hp & ht, hp & ~ht, ~hp & ht, ~hp & ~ht], 1).astype(float)
                acc["br4"] += float(((j - obs) ** 2).sum(1).sum())
                acc["br4_ind"] += float(((ind - obs) ** 2).sum(1).sum())
                acc["n"] += len(r)
        rows_out.append(dict(pair=f"{kp}+{kt}", innings=acc["n"], draws_per_innings=n,
                             brier_total_mc=round(acc["br_mc"] / acc["n"], 5),
                             brier_total_analytic=round(acc["br_an"] / acc["n"], 5),
                             max_abs_mc_minus_analytic=round(acc["maxdiff"], 4),
                             fourway_brier_joint=round(acc["br4"] / acc["n"], 5),
                             fourway_brier_independent=round(acc["br4_ind"] / acc["n"], 5)))
    pd.DataFrame(rows_out).to_csv(Path(res_dir) / "monte_carlo.csv", index=False)
    (Path(res_dir) / "simulation.json").write_text(json.dumps({"draws": int(total), "seed": SEED}, indent=1))
    return int(total)
