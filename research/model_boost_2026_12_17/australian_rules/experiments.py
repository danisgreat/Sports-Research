#!/usr/bin/env python3
"""Selection experiments on saved walk-forward predictions (selection years 2016-2019 only drive choices;
other years printed for information). Usage: python3 experiments.py"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import validate as V

def score(d, mu, years, comp=None, resid_years=None, jitter=None):
    if resid_years: V.RESID_YEARS = resid_years
    pr, models = V.boost_probs(d, mu)
    m = d.year.isin(years).to_numpy() & np.isfinite(mu).all(axis=1)
    if comp: m &= (d.comp == comp).to_numpy()
    idx = [i for i in np.where(m)[0] if i in pr]
    ll, br, n, _ = V.prob_metrics(d, idx, pr)
    return round(ll, 5), len(idx)

if __name__ == "__main__":
    d, _ = V.load()
    f = pd.read_csv(os.path.join(V.FOLDS, "walk_predictions.csv.gz"))
    assert (f.date.values == d.date.values).all()
    get = lambda v: f[[v + "_m", v + "_t"]].to_numpy()
    cands = {v: get(v) for v in ["rating", "ridge_core", "ridge_full", "gbm", "boost"]}
    rows = []
    cands["ens3"] = np.nanmean(np.stack([get("rating"), get("ridge_core"), get("gbm")]), axis=0)
    cands["rating_gbm"] = np.nanmean(np.stack([get("rating"), get("gbm")]), axis=0)
    cands["rating_m_ridge_t"] = np.column_stack([get("rating")[:, 0], get("ridge_core")[:, 1]])
    for k, mu in cands.items():
        bad = ~np.isfinite(mu).all(axis=1); mu = mu.copy(); mu[bad] = get("rating")[bad]
        r = dict(variant=k, sel_2016_2019=score(d, mu, V.SELECT_YEARS)[0], later_2020_2026=score(d, mu, range(2020, 2027))[0])
        rows.append(r)
        print(r)
    pd.DataFrame(rows).to_csv(os.path.join(HERE, "results/selection.csv"), index=False)
    for ry in (4, 6, 8, 12):
        print("resid_years", ry, score(d, get("boost"), V.SELECT_YEARS, resid_years=ry))
