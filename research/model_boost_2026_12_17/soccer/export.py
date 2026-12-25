"""Fit the final model on every game through 15 Dec 2026 and write the committed parameter files.

  params/stage1_params.json   stage-1 rates (from experiments.tune, 2009-2015 only)
  params/state_teams.csv.gz   team ratings and form as of 15 Dec 2026 (teams active since 2016)
  params/state_comps.csv      competition parameters (+ a __global__ row)
  params/state_pools.csv      country-pool strength offsets
  params/stage2_<family>.json gradient-boosted mean trees (when the walk-forward chose them)
  params/calibration.json     per family: mean source, NB size r, per-line Platt (fitted on 2021-2025 out-of-sample)
  params/meta.json            state date, feature names, data hash
"""
from __future__ import annotations

import csv
import gzip
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model as M  # noqa: E402

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/soccer"
PARAMS = HERE / "params"
EPOCH = date(1970, 1, 1)


def state_tables(g: pd.DataFrame, P: M.Params, active_since="2016-01-01"):
    e, teams, comps, pools = M.encode(g)
    _, st = M.run(e, P, record=False)
    names = pd.read_csv(PRIV / "tables/teams.csv").set_index("key") if (PRIV / "tables/teams.csv").exists() else None
    last_day = int(g.date.max().to_datetime64().astype("datetime64[D]").astype(np.int64)) if len(g) else 0
    recent = g[g.date >= g.date.max() - pd.Timedelta(days=3 * 365)]
    tc = pd.concat([recent[["kh", "comp", "date"]].rename(columns={"kh": "k"}),
                    recent[["ka", "comp", "date"]].rename(columns={"ka": "k"})])
    comps_of = tc.groupby("k").comp.agg(lambda x: ";".join(pd.unique(x)))
    last_comp = tc.sort_values("date").groupby("k").comp.last()
    lim = (pd.Timestamp(active_since) - pd.Timestamp(EPOCH)).days
    trows = []
    for i, k in enumerate(teams):
        if st["last"][i] < lim:
            continue
        nm = names.loc[k, "name"] if names is not None and k in names.index else k.split("|", 1)[1]
        alln = names.loc[k, "names"] if names is not None and k in names.index else nm
        r = dict(key=k, name=nm, names=alln, pool=k.split("|", 1)[0], att=round(st["att"][i], 5),
                 dfn=round(st["dfn"][i], 5), fht=round(st["fht"][i], 5), catt=round(st["catt"][i], 5),
                 cdef=round(st["cdef"][i], 5), ng=st["ng"][i], cng=st["cng"][i], last=int(st["last"][i]), last_by=int(st["und"][i]),
                 last_comp=last_comp.get(k, ""), comps=comps_of.get(k, ""))
        for q, f in enumerate(M.FORM):
            v = st["form"][i][q]
            r["f_" + f] = "" if np.isnan(v) else round(v, 4)
        trows.append(r)
    flags = g.groupby("comp").agg(intl=("intl_club", "max"), cup=("cup", "max"))
    crows = []
    for j, c in enumerate(comps):
        crows.append(dict(comp=c, mu=round(st["mu"][j], 5), home=round(st["home"][j], 5), fh=round(st["fh"][j], 5),
                          cm=round(st["cm"][j], 5), chome=round(st["chome"][j], 5), cn=st["cn"][j], ccn=st["ccn"][j],
                          fhn=st["fhn"][j], intl=int(flags.loc[c, "intl"]), cup=int(flags.loc[c, "cup"])))
    cdf = pd.DataFrame(crows)
    w = cdf.cn.clip(lower=1)
    glob = dict(comp="__global__", mu=round(float(np.average(cdf.mu, weights=w)), 5),
                home=round(float(np.average(cdf.home, weights=w)), 5),
                fh=round(float(np.average(cdf.fh, weights=cdf.fhn.clip(lower=1))), 5),
                cm=round(float(np.average(cdf.cm, weights=cdf.ccn.clip(lower=1))), 5),
                chome=round(float(np.average(cdf.chome, weights=cdf.ccn.clip(lower=1))), 5), cn=0, ccn=0, fhn=0,
                intl=0, cup=0)
    crows.append(glob)
    prow = {p: round(st["S"][j], 5) for j, p in enumerate(pools)}
    return trows, crows, prow, str(g.date.max().date()) if len(g) else ""


def export_trees(reg, path):
    trees = []
    for it in reg._predictors:
        nd = it[0].nodes
        trees.append([nd["feature_idx"].astype(int).tolist(), [round(float(v), 6) for v in nd["num_threshold"]],
                      nd["missing_go_to_left"].astype(int).tolist(), nd["left"].astype(int).tolist(),
                      nd["right"].astype(int).tolist(), nd["is_leaf"].astype(int).tolist(),
                      [round(float(v), 7) for v in nd["value"]]])
    path.write_text(json.dumps({"baseline": float(np.ravel(reg._baseline_prediction)[0]), "trees": trees},
                               separators=(",", ":")))


def write_csv(rows, path, gz=False):
    op = gzip.open if gz else open
    with op(path, "wt", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main(choice_path=None, only=None):
    """only: comma list of families whose trees to (re)fit, skipping the state tables (resume after an interruption)."""
    import experiments as X
    from sklearn.ensemble import HistGradientBoostingRegressor
    PARAMS.mkdir(exist_ok=True)
    g = X.load()
    P = M.Params(**json.loads((PARAMS / "stage1_params.json").read_text()))
    if only:
        trows = None
        last = str(g.date.max().date())
    else:
        trows, crows, prow, last = state_tables(g, P)
        write_csv(trows, PARAMS / "state_teams.csv.gz", gz=True)
        write_csv(crows, PARAMS / "state_comps.csv")
        write_csv([dict(pool=k, S=v) for k, v in prow.items()], PARAMS / "state_pools.csv")
    choice = json.loads(Path(choice_path or (HERE / "results/choice.json")).read_text())
    # stage-2 trees on all games (only families whose walk-forward winner uses them)
    e, *_ = M.encode(g)
    o, _ = M.run(e, P)
    Xf = M.features(o, g)
    Y = X.targets(g)
    ready = (o["ngh"] >= 3) & (o["nga"] >= 3) & (g.date.dt.year.to_numpy() >= 2007)
    for f in M.FAMILIES:
        if only and f not in only.split(","):
            continue
        if choice[f]["mean"] not in ("m2", "mb"):
            (PARAMS / f"stage2_{f}.json").unlink(missing_ok=True)
            continue
        ok = ready & np.isfinite(Y[f])
        if f == "corners":
            ok &= (o["cngh"] >= 3) & (o["cnga"] >= 3)
        idx = np.flatnonzero(ok)[-160_000:]
        reg = HistGradientBoostingRegressor(**X.HGB, random_state=2027).fit(Xf.iloc[idx], Y[f][idx])
        export_trees(reg, PARAMS / f"stage2_{f}.json")
    (PARAMS / "calibration.json").write_text(json.dumps(choice, indent=1))
    man = json.loads((HERE / "results/data_manifest.json").read_text())
    meta = dict(state_date=last, feature_names=list(Xf.columns), data_sha256=man["sha256"], data_rows=man["rows"],
                built="2026-12-17", note="no bookmaker prices or lines are used anywhere in fitting")
    (PARAMS / "meta.json").write_text(json.dumps(meta, indent=1))
    print("exported", last, "teams" if trows is None else len(trows), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
