"""Coordinate search of the online residual settings and GLM layer terms, on development years 2016-2022 ONLY.

    OMP_NUM_THREADS=1 python tune_glm.py         # -> results/improve_tuning_log.csv (every setting tried is counted)

Each setting: online offsets recomputed (walk-forward), GLM layer refit for each development year Y on Y-6..Y-1,
scored on the base model's held-out games of Y. Test years 2023-2026 are never scored here.
"""
from __future__ import annotations

import itertools
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import improve as I  # noqa: E402

DEV = list(range(2016, 2023))


def prep():
    cols = ["gid", "date", "comp", "kh", "ka", "ngh", "nga", "cngh", "cnga", "x_ldiff"] + \
        [f"{a}_{f}" for a in ("y", "m1", "m2", "mbase") for f in ("ft", "fh", "corners")]
    F = pd.read_parquet(I.PRIV / "frame.parquet", columns=cols)
    day = F.date.values.astype("datetime64[D]").astype(np.int64)
    teams = pd.Index(sorted(set(F.kh) | set(F.ka)))
    comps = pd.Index(sorted(F.comp.unique()))
    ctry = pd.Index(sorted({c.split("|")[0] for c in teams}))
    F["th"], F["ta"], F["cc"] = teams.get_indexer(F.kh), teams.get_indexer(F.ka), comps.get_indexer(F.comp)
    F["pool"] = ctry.get_indexer(F.kh.str.split("|").str[0])
    return F, day, len(teams), len(comps), len(ctry)


def offsets(F, day, nt, nc, npool, f, s):
    y, m = F["y_" + f].to_numpy(float), F["mbase_" + f].to_numpy(float)
    g = I.GBAR[f]
    (oc,), (ncn,), _ = I.online([F.cc.to_numpy()], day, y, m, nc, s["tau_c"], s["k_c"], g)
    (oh, oa), (nh, na), _ = I.online([F.th.to_numpy(), F.ta.to_numpy()], day, y, m, nt, s["tau_t"], s["k_t"], g)
    out = dict(co=oc, toh=oh, toa=oa, cn=ncn, tnh=nh, tna=na)
    if s.get("disp"):
        # online observed / NB-expected variance per competition (log ratio, shrunk to 0)
        r0 = {"ft": 60.0, "fh": 1e9, "corners": 100.0}[f]
        ok = np.isfinite(y) & np.isfinite(m)
        (dv,), _, _ = I.online([F.cc.to_numpy()], day, np.where(ok, (y - m) ** 2, np.nan),
                               np.where(ok, m + m ** 2 / r0, np.nan), nc, s["tau_c"], 100.0, g)
        out["disp"] = dv   # log((sum e + K)/(sum m^2 + K)): a monotone transform of the excess dispersion
    return out


def run_setting(F, day, nt, nc, npool, s, base, fams=("ft", "fh", "corners")):
    res = {}
    for f in fams:
        O = offsets(F, day, nt, nc, npool, f, s)
        Xall = {"lm1": np.log(F["m1_" + f].to_numpy(float)), "lm2": np.log(F["m2_" + f].to_numpy(float)),
                "co": O["co"]}
        if s["team"] == "sum":
            Xall["to"] = O["toh"] + O["toa"]
        elif s["team"] == "sep":
            Xall["toh"], Xall["toa"] = O["toh"], O["toa"]
        if s.get("nint"):   # offsets weighted by evidence: the GLM can trust well-measured offsets more
            Xall["co_n"] = O["co"] * np.log1p(O["cn"]) / 6
            if "to" in Xall:
                Xall["to_n"] = Xall["to"] * np.log1p(np.minimum(O["tnh"], O["tna"])) / 4
        if s.get("disp"):
            Xall["disp"] = O["disp"]
        if s.get("cross"):   # the other families' means (stage 2 where it exists, else stage 1)
            for g2 in ("ft", "fh", "corners"):
                if g2 != f:
                    a2, b2 = F["m2_" + g2].to_numpy(float), F["m1_" + g2].to_numpy(float)
                    Xall["x" + g2] = np.log(np.where(np.isfinite(a2), a2, b2))
        Xall = pd.DataFrame(Xall)
        yr = F.date.dt.year.to_numpy()
        y = F["y_" + f].to_numpy(float)
        okr = np.isfinite(y) & np.isfinite(Xall.lm1) & np.isfinite(Xall.lm2) & (F.ngh >= 3) & (F.nga >= 3)
        if f == "corners":
            okr &= (F.cngh >= 3) & (F.cnga >= 3)
        okr = okr.to_numpy()
        gid2row = pd.Series(np.arange(len(F)), index=F.gid.to_numpy())
        tot, n = 0.0, 0
        per = []
        for Y in DEV:
            tr = okr & (yr >= Y - I.WIN) & (yr < Y)
            b = I.poisson_glm(Xall[tr], y[tr])
            mu_tr = I.glm_predict(b, Xall[tr])
            r, platt = I.calib(mu_tr, y[tr], f)
            B = base[f][base[f].year == Y]
            rows = gid2row.loc[B.gid.to_numpy()].to_numpy()
            mu = I.glm_predict(b, Xall.iloc[rows])
            ps = I.apply_cal(mu, r, platt, f)
            L = np.mean([I.ll(ps[k], (B.y.to_numpy() > k).astype(float)).mean() for k in I.LINES[f]])
            Lb = np.mean([I.ll(B[f"{I.BASE_MODEL[f]}_p{k}"], (B.y.to_numpy() > k).astype(float)).mean()
                          for k in I.LINES[f]])
            per.append((Y, len(B), L - Lb))
            tot += (L - Lb) * len(B); n += len(B)
        res[f] = tot / n
    return res


def main():
    F, day, nt, nc, npool = prep()
    base = {f: I.base_probs(f) for f in ("ft", "fh", "corners")}
    s0 = dict(tau_c=730.0, k_c=60.0, tau_t=365.0, k_t=25.0, team="sum", nint=False, disp=False)
    log = []

    def ev(s, tag):
        t = time.time()
        r = run_setting(F, day, nt, nc, npool, s, base)
        log.append(dict(tag=tag, **s, **{f"d_{k}": v for k, v in r.items()}))
        pd.DataFrame(log).to_csv(I.RES / "improve_tuning_log.csv", index=False)
        print(tag, s, {k: round(v, 6) for k, v in r.items()}, round(time.time() - t), "s", flush=True)
        return r
    best = {f: dict(s0) for f in ("ft", "fh", "corners")}
    cur = ev(s0, "start")
    bestv = dict(cur)
    grid = [("tau_c", (365.0, 1460.0)), ("k_c", (20.0, 150.0)), ("tau_t", (180.0, 730.0)), ("k_t", (10.0, 60.0)),
            ("team", ("sep", "none")), ("nint", (True,)), ("disp", (True,))]
    for name, vals in grid:
        for v in vals:
            # one setting for all families is evaluated; each family keeps its own best
            trial = {f: dict(best[f], **{name: v}) for f in best}
            # evaluate the shared trial if the families agree on all other settings, else family by family
            keyset = {json.dumps(trial[f], sort_keys=True) for f in trial}
            if len(keyset) == 1:
                r = ev(next(iter(trial.values())), f"{name}={v}")
            else:
                r = {}
                for f in trial:
                    r.update({f: run_setting(F, day, nt, nc, npool, trial[f], base, fams=(f,))[f]})
                log.append(dict(tag=f"{name}={v} (per family)", **{f"d_{k}": vv for k, vv in r.items()}))
                pd.DataFrame(log).to_csv(I.RES / "improve_tuning_log.csv", index=False)
                print(name, v, r, flush=True)
            for f in best:
                if r[f] < bestv[f] - 2e-6:
                    best[f], bestv[f] = trial[f], r[f]
    (I.PRIV / "tuned_settings.json").write_text(json.dumps(dict(best=best, dev_gain=bestv), indent=1))
    print("best", best, bestv, flush=True)


def one(spec):
    """Evaluate single settings given as JSON (extra experiments after the coordinate search)."""
    F, day, nt, nc, npool = prep()
    base = {f: I.base_probs(f) for f in ("ft", "fh", "corners")}
    for s in json.loads(spec):
        t = time.time()
        fams = tuple(s.pop("fams", ("ft", "fh", "corners")))
        r = run_setting(F, day, nt, nc, npool, s, base, fams=fams)
        with open(I.RES / "improve_tuning_extra.csv", "a") as fh:
            fh.write(json.dumps(dict(setting=s, dev_gain=r)) + "\n")
        print(s, {k: round(v, 6) for k, v in r.items()}, round(time.time() - t), "s", flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        one(sys.argv[1])
    else:
        main()
