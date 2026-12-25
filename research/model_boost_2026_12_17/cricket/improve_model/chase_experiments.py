"""Chase-target dynamics: walk-forward re-estimation of the chase simulation (cricket, research only, 18 Dec 2026).

    OMP_NUM_THREADS=1 python research/model_boost_2026_12_17/cricket/improve_model/chase_experiments.py

Why: when the named side bats second, predict_best prices its team total with ../simulate.py's chase simulation
(defending total T and the chaser's unconstrained innings U = batting-first mean + shift, correlation rho; the chase
stops at the target). shift and rho were chosen once, on 2012-2017, with the final (2020+) residual distribution.
Out of time the chaser's P(over) runs high in every year (crm check, 18 Dec: mean p 0.346 vs observed 0.301 at the
T20 typical score, 2018-2026), so the chase is re-estimated each year from earlier years only.

Protocol (fixed before running; same rule as experiments.py):
  * For year Y, the chase parameters are chosen by log loss on the chase innings of Y-6..Y-1 (their walk-forward
    means, the year-Y residual distribution, which is built from years before Y), on a fixed grid, with common
    random numbers; the year-Y chasers are then priced with them.
  * Candidates: grid_shift_rho (additive shift x rho), grid_shift (additive shift, base rho), grid_rel (shift as a
    fraction of the chaser's mean x rho). Development years 2016-2017 choose one candidate per format (lowest
    development log loss, kept only if it beats the base there); test years 2018-2026 are scored once.
  * Lines and settlement as ../best/validate_best.py toss(): the first-innings side's 5 lines, chases settled at
    the full allocation, all out or target reached.
Writes private improve_model/chase_*.npz, results/improve_chase_candidates.csv and params/chase_choice.json.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SPORT = HERE.parent
sys.path.insert(0, str(SPORT))
sys.path.insert(0, str(SPORT / "best"))
sys.path.insert(0, str(HERE))
import experiments as E  # noqa: E402
import simulate as S  # noqa: E402
import validate_best as VB  # noqa: E402

RES = HERE / "results"
PAR = HERE / "params"
SEED = 20261218 + 59
TRAIN_DRAWS = 300
TEST_DRAWS = 4000
GRID_SHIFT = (-20.0, -15.0, -10.0, -5.0, 0.0, 5.0, 10.0)
GRID_RHO = (0.0, 0.15, 0.3, 0.45)
GRID_REL = (-0.12, -0.09, -0.06, -0.03, 0.0, 0.03, 0.06)


def chase_rows(t, wf, key):
    """Pairs (first innings A, chase B) of settled full-allocation chases with both walk-forward means."""
    probs = np.load(VB.PRIV / "oos_probs.npz")
    year = t.year.to_numpy()
    by = {(m, i): k for k, (m, i) in enumerate(zip(t.match_id, t.inns))}
    pairs = np.array([(by[(m, 1)], by[(m, 2)]) for (m, i) in by if i == 1 and (m, 2) in by])
    a, b = pairs[:, 0], pairs[:, 1]
    alloc = 50 if key.startswith("ODI") else 20
    grp = (t.fmt.ne("ODI") if key.startswith("T20") else t.fmt.eq("ODI")).to_numpy()
    y1, v1 = t.y_total.to_numpy(float), t.valid_total.to_numpy(bool)
    tot, tr = t.total.to_numpy(float), t.target_runs.to_numpy(float)
    v2 = (t.target_overs.to_numpy()[b] == alloc) & (t.sched_overs.to_numpy()[a] >= alloc) & (
        (tot[b] >= tr[b]) | t.allout.to_numpy()[b] | t.full_alloc.to_numpy()[b])
    ok = grp[a] & v1[a] & v2 & (year[a] >= 2012) & np.isfinite(y1[a]) & np.isfinite(tot[b])
    a, b = a[ok], b[ok]
    A = np.zeros(len(t), bool)
    B = np.zeros(len(t), bool)
    A[a] = True
    B[b] = True
    muA = wf.mu(t, key, A)[a]
    muB = wf.mu(t, key, B)[b]
    keep = np.isfinite(muA) & np.isfinite(muB)
    a, b, muA, muB = a[keep], b[keep], muA[keep], muB[keep]
    # lines: the stored grid for 2016+; rebuilt identically (validate.lines_for) for the training years before 2016
    L = probs[key + "_L"][a]
    if not np.isfinite(L).all():
        y, okk, *_ = E.V.target_arrays(t, key)
        tt = t.copy()
        tt["day"] = tt.date.map(lambda d: d.toordinal())
        Lall = E.V.lines_for(tt, y, okk, key, np.isfinite(y) & t.inns.eq(1).to_numpy())
        L = np.where(np.isfinite(L), L, Lall[a])
    return dict(a=a, b=b, muA=muA, muB=muB, L=L, y=tot[b], year=year[a], mid=t.match_id.to_numpy()[a])


def p_chase(muA, muB, L, d, shift, rho, ov, n, seed, rel=False):
    """P(chaser's total > line) by the chase simulation; rel: the shift is a fraction of the chaser's mean."""
    rng = np.random.default_rng(seed)
    out = np.empty(L.shape)
    for s in range(0, len(muA), 2000):
        q = slice(s, s + 2000)
        mu_u, sh = (muB[q] * (1 + shift), 0.0) if rel else (muB[q], shift)
        sims = S.chase_draws(muA[q], mu_u, d, sh, rho, ov, n, rng)
        out[q] = (sims[:, :, None] > L[q][:, None, :]).mean(1)
    return out


def ll(P, hit):
    p = np.clip(P, 1e-4, 1 - 1e-4)
    return (-(hit * np.log(p) + (1 - hit) * np.log(1 - p))).mean(1)


def choose_params(c, d, Y, cand, base, ov):
    """(shift, rho) chosen on the chase innings of Y-6..Y-1 with the year-Y distribution."""
    tr = (c["year"] >= max(2012, Y - 6)) & (c["year"] < Y)
    hit = (c["y"][tr][:, None] > c["L"][tr]).astype(float)
    grid = []
    if cand == "grid_shift_rho":
        grid = [(s, r, False) for s in GRID_SHIFT for r in GRID_RHO]
    elif cand == "grid_shift":
        grid = [(s, base["rho"], False) for s in GRID_SHIFT]
    elif cand == "grid_rel":
        grid = [(s, r, True) for s in GRID_REL for r in GRID_RHO]
    best = None
    for s, r, rel in grid:
        P = p_chase(c["muA"][tr], c["muB"][tr], c["L"][tr], d, s, r, ov, TRAIN_DRAWS, SEED + Y, rel)
        v = float(ll(P, hit).mean())
        if best is None or v < best[0]:
            best = (v, s, r, rel)
    return {"shift": best[1], "rho": best[2], "rel": best[3], "train_logloss": round(best[0], 5),
            "train_innings": int(tr.sum())}


def main():
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    t, _ = VB.load()
    wf = VB.WF()
    rows, chosen_par, draws = [], {}, 0
    for key in ("T20_total", "ODI_total"):
        grp = "ODI" if key.startswith("ODI") else "T20"
        base = wf.chase[grp]
        ov = np.asarray(base["overshoot"])
        c = chase_rows(t, wf, key)
        hit = (c["y"][:, None] > c["L"]).astype(float)
        cands = ["base", "grid_shift_rho", "grid_shift", "grid_rel"]
        P = {k: np.full(c["L"].shape, np.nan) for k in cands}
        per_year = {k: {} for k in cands}
        for Y in range(2016, 2028):
            d = wf.dists[key][str(min(Y, 2026))] if Y <= 2026 else None
            if Y == 2027:
                # final parameters for prediction after the data: distribution of the final fit
                d = json.loads((SPORT / "params" / "model_params.json").read_text())["targets"][key]["dist"]
            r = c["year"] == Y
            for k in cands:
                par = {"shift": base["shift"], "rho": base["rho"], "rel": False} if k == "base" else \
                    choose_params(c, d, Y, k, base, ov)
                per_year[k][Y] = par
                if r.any():
                    P[k][r] = p_chase(c["muA"][r], c["muB"][r], c["L"][r], d, par["shift"], par["rho"], ov,
                                      TEST_DRAWS, SEED + 1000 + Y, par["rel"])
                    draws += int(r.sum()) * TEST_DRAWS
            print(key, Y, {k: (per_year[k][Y]["shift"], per_year[k][Y]["rho"]) for k in cands},
                  round(time.time() - t0), flush=True)
        ref = ll(P["base"], hit)
        for per, a_, b_ in (("dev 2016-2017", 2016, 2017), ("test 2018-2026", 2018, 2026)):
            m = (c["year"] >= a_) & (c["year"] <= b_)
            for k in cands:
                lk = ll(P[k][m], hit[m])
                bk = ((np.clip(P[k][m], 0, 1) - hit[m]) ** 2).mean(1)
                bb = ((P["base"][m] - hit[m]) ** 2).mean(1)
                d_, lo, hi = E.boot_diff(lk, ref[m], c["mid"][m], rng)
                db, dblo, dbhi = E.boot_diff(bk, bb, c["mid"][m], rng)
                rows.append(dict(target=key, period=per, candidate=k, chases=int(m.sum()),
                                 logloss=round(float(lk.mean()), 5), logloss_best=round(float(ref[m].mean()), 5),
                                 d_logloss=round(d_, 5), d_lo=round(lo, 5), d_hi=round(hi, 5),
                                 d_brier=round(db, 5), d_brier_lo=round(dblo, 5), d_brier_hi=round(dbhi, 5),
                                 mean_p_middle=round(float(P[k][m][:, 2].mean()), 4),
                                 observed_middle=round(float(hit[m][:, 2].mean()), 4)))
        dev = [x for x in rows if x["target"] == key and x["period"].startswith("dev")]
        top = min(dev, key=lambda x: x["logloss"])
        pick = top["candidate"] if top["candidate"] != "base" and top["d_logloss"] < 0 else "base"
        chosen_par[key] = {"candidate": pick, "years": {str(Y): v for Y, v in per_year[pick].items()},
                           "overshoot": ov.tolist()}
        np.savez_compressed(E.OUT / f"chase_{key}.npz", **{f"P__{k}": v for k, v in P.items()}, L=c["L"], y=c["y"],
                            year=c["year"], a=c["a"], b=c["b"])
        pd.DataFrame(rows).to_csv(RES / "improve_chase_candidates.csv", index=False)
    out = {"rule": "per format, lowest 2016-2017 chase log loss among the candidates; base kept unless it beats the "
                   "base there (chase_experiments.py)", "candidates_tried_per_format": 3, "draws_test": draws,
           "targets": chosen_par}
    (PAR / "chase_choice.json").write_text(json.dumps(out, indent=1))
    print(pd.DataFrame(rows).to_string())
    print(json.dumps({k: v["candidate"] for k, v in chosen_par.items()}))
    print("seconds", round(time.time() - t0))


if __name__ == "__main__":
    main()
