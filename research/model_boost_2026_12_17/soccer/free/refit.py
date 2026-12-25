"""Fit everything the free soccer model fits again, from one games table (23 December 2026).
Training cutoff: 22 December 2026, 12:00 AM AEDT (2026-12-21T13:00Z); a table with a later game is refused.

    python refit.py --table games.parquet --teams teams.csv --work FOLDER [--out FOLDER] [--rates] [--check FOLDER]

--table   one row per game to the last day that may be learned from (columns: REPORT_FREE.md); no price is read
--teams   display names and spellings per club key (key, name, names)
--work    scratch folder, about 1 GB
--out     where the parameter files go (default: params/ beside this file); base/stage1_params.json must be there unless --rates is given
--rates   search the stage-1 learning rates again on 2009-2015 (about 10 minutes more), starting from the rates in --out/base
--check   compare the new files with those in FOLDER, number by number

Order: rates, walk-forward ratings and yearly trees, online offsets, layer weights + spreads + line calibration (2021 on), dependence between
the halves, then the state files. Design settings (tree size, windows, decay, which pieces are served) are read, not fitted:
../improve_model/results/improve_frozen.json, results/choice.json, results/joint_keep.json. Club names and refusals (params/identity.json)
come from identity_scan.py, spellings.py and unknown_lab.py."""
import argparse
import csv
import gzip
import hashlib
import json
import os
import shutil
import sys
import time
from dataclasses import asdict, replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
RATES = {"ft": ("k_team", "k_new", "n_half", "k_mu", "k_home", "k_pool", "tau_break", "new_att"),
         "fh": ("k_fh", "k_fht"), "corners": ("k_ct", "k_cm")}


def tune(g, E, M, start, log=print):
    """Coordinate search on the 2009-2015 likelihood; a step stays only if it raises the likelihood of its own family."""
    g = g[g.date < "2016-01-01"].reset_index(drop=True)
    e, *_ = M.encode(g)
    best = start
    cur = E.objective(M.run(e, best)[0], g)
    for mults in ((.7, 1.4), (.85, 1.18)):
        for fam, names in RATES.items():
            for n in names:
                v0 = getattr(best, n)
                for m in mults:
                    p = replace(best, **{n: v0 * m})
                    r = E.objective(M.run(e, p)[0], g)
                    if r[fam] > cur[fam] + 1e-6:
                        best, cur = p, r
                        log("rate", n, round(v0 * m, 5), {k: round(r[k], 6) for k in ("ft", "fh", "corners")}, flush=True)
    return best


def halves_and_corners(L, LB, served, X):
    """(theta, phi) for the live model: lab.joint_test's formulas on the walk-forward means of the last six years."""
    import numpy as np
    F, last = L.F, int(L.yr.max())
    mu, al = ({f: np.full(len(F), np.nan) for f in LB.FAMS} for _ in range(2))
    for f in LB.FAMS:
        for Y in range(last - LB.WIN + 1, last + 1):
            ix = np.flatnonzero(L.ok[f] & (L.yr == Y))
            _, mu[f][ix], al[f][ix] = L.apply(f, L.fit(f, served[f], Y, X[f]), ix, X[f])
    y = {f: F["y_" + f].to_numpy(float) for f in LB.FAMS}
    q = np.isfinite(mu["ft"]) & np.isfinite(mu["fh"])
    ms = mu["ft"] - mu["fh"]
    theta = float((((y["fh"] - mu["fh"]) * (y["ft"] - y["fh"] - ms))[q]).sum() / (mu["fh"] * ms)[q].sum())
    z = {f: (y[f] - mu[f]) / np.sqrt(mu[f] + al[f] * mu[f] ** 2) for f in ("ft", "corners")}
    c = q & np.isfinite(z["corners"])
    return theta, float((z["ft"] * z["corners"])[c].mean()), int(q.sum()), int(c.sum())


def numbers(path):
    """Every value of a parameter file, in order."""
    if path.suffix == ".json":
        out = []

        def go(v):
            if isinstance(v, dict):
                for k in sorted(v):
                    out.append(k); go(v[k])
            elif isinstance(v, list):
                for x in v:
                    go(x)
            else:
                out.append(v)
        go(json.loads(path.read_text(encoding="utf-8")))
        return out
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt", encoding="utf-8", newline="") as fh:
        return [x for r in csv.reader(fh) for x in r]


def check(new, old):
    """Largest difference per file; raises if a file, a name or a number of more than 1e-6 differs."""
    bad = []
    for p in sorted(old.rglob("*.*")):
        r = p.relative_to(old).as_posix()
        if r in ("identity.json", "base/meta.json", "base/calibration.json"):
            continue
        a, b, gap, words = numbers(new / r), numbers(p), 0.0, 0
        if len(a) == len(b):
            for x, y in zip(a, b):
                if x != y:
                    try:
                        gap = max(gap, abs(float(x) - float(y)))
                    except (TypeError, ValueError):
                        words += 1
        print(f"check {r}: {len(b)} values, largest difference {gap:.2g}, other text {words}" + ("" if len(a) == len(b) else f"; LENGTH {len(a)}"), flush=True)
        if len(a) != len(b) or gap > 1e-6 or words:
            bad.append(r)
    if bad:
        raise SystemExit(f"different: {bad}")
    print("CHECK OK: the refit gives the shipped files")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", required=True); ap.add_argument("--teams", required=True); ap.add_argument("--work", required=True)
    ap.add_argument("--out", default=str(HERE / "params")); ap.add_argument("--rates", action="store_true"); ap.add_argument("--check")
    a = ap.parse_args()
    W, OUT, t0 = Path(a.work).resolve(), Path(a.out).resolve(), time.time()
    os.environ["SOCCER_FREE_PRIV"] = str(W)
    for d in ("tables", "folds", "improve_model", "free"):
        (W / d).mkdir(parents=True, exist_ok=True)
    (W / "folds/model_probs.parquet").unlink(missing_ok=True)
    shutil.copyfile(a.table, W / "tables/games.parquet"); shutil.copyfile(a.teams, W / "tables/teams.csv")
    (OUT / "base").mkdir(parents=True, exist_ok=True)
    sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[3])]
    import pandas as pd
    import lab as LB
    import experiments as E
    import export as X
    import export_free as XF
    M, IM = LB.M, LB.IM
    LB.BASEP = OUT / "base"; E.PRIV = X.PRIV = W; IM.PRIV0, IM.PRIV = W, W / "improve_model"; X.PARAMS = OUT / "base"; XF.OUT = OUT
    rates = OUT / "base/stage1_params.json"
    if not rates.exists():
        shutil.copyfile(HERE / "params/base/stage1_params.json", rates)
    g = pd.read_parquet(W / "tables/games.parquet")
    say = lambda s: print(f"STEP {s} {time.time() - t0:.0f} s", flush=True)
    if a.rates:
        P = tune(g, E, M, M.Params(**json.loads(rates.read_text()))); rates.write_text(json.dumps(asdict(P), indent=1)); say("rates")
    P, one = M.Params(**json.loads(rates.read_text())), E.stage1
    E.stage1 = lambda g_, P_=None: one(g_, P_ or P)
    n, last = len(g), str(g.date.max().date())
    if g.date.max() > pd.Timestamp("2026-12-21") or ("kick_utc" in g and (pd.to_datetime(g.kick_utc, utc=True) + pd.Timedelta(hours=2) > pd.Timestamp(XF.CUTOFF)).any()):
        raise SystemExit("the games table goes past the training cutoff, 22 December 2026, 12:00 AM AEDT (2026-12-21T13:00Z)")
    del g
    E.folds(); say("ratings and yearly trees"); IM.frame(); LB.extra(); say("offsets")
    choice = json.loads((LB.RES / "choice.json").read_text()); L = LB.Lab(); served = {f: tuple(choice[f]["served"]) for f in LB.FAMS}
    cols = {f: L.columns(f, served[f]) for f in LB.FAMS}
    for f in LB.FAMS:
        (LB.OUT / f"fits_{f}.json").write_text(json.dumps({str(Y): L.fit(f, served[f], Y, cols[f]) for Y in range(2016, 2028)}))
    say("layer, spreads, calibration")
    theta, phi, ng, nc = halves_and_corners(L, LB, served, cols); print("halves", theta, "goals and corners", phi, "games", ng, nc); say("joint")
    del L, cols
    X.main(); m = json.loads((OUT / "base/meta.json").read_text())
    m.update(data_rows=n, data_sha256=hashlib.sha256(Path(a.table).read_bytes()).hexdigest(), built="refit.py", cutoff_utc=XF.CUTOFF, note="results known by 22 December 2026, 12:00 AM AEDT (2026-12-21T13:00Z); free model only; no bookmaker prices or lines are used anywhere in fitting")
    (OUT / "base/meta.json").write_text(json.dumps(m, indent=1)); say("state and trees")
    XF.main((theta, phi)); say("state files"); print("rows", n, "to", last)
    if a.check:
        check(OUT, Path(a.check).resolve())


if __name__ == "__main__":
    main()
