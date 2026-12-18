#!/usr/bin/env python3
"""Do lagged afltables team statistics (inside-50, clearance, contested-possession, tackle shares) help?
Walk-forward with and without them; selection years decide. Also reruns the current approach with its inside-50 and
clearance fields filled. Writes results/stats_experiment.csv."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import validate as V

d, stats = V.load(with_stats=True)
assert stats is not None
p = V.params()
rows = []
for label, st in (("no_stats", None), ("with_stats", stats)):
    r, X = V.features(d, st, p)
    out = V.walk_boost(d, X, log=lambda s: None)
    out["boost"] = V.combine(out)
    out["baseline_current"] = V.walk_baseline(d, st)
    for v in ("ridge_full", "gbm", "boost", "baseline_current"):
        mu = out[v]
        pr = V.baseline_probs(d, mu) if v == "baseline_current" else V.boost_probs(d, mu)[0]
        for yl, ys in (("SEL_2016_2019", range(2016, 2020)), ("2020_2026", range(2020, 2027))):
            k = (d.comp == "AFL").to_numpy() & d.year.isin(list(ys)).to_numpy()
            idx = [i for i in np.where(k)[0] if i in pr]
            ll, br, n, _ = V.prob_metrics(d, idx, pr)
            rows.append(dict(stats=label, model=v, years=yl, games=len(idx), logloss=ll,
                             margin_mae=np.abs(d.margin.to_numpy()[idx] - mu[idx, 0]).mean(),
                             total_mae=np.abs(d.total.to_numpy()[idx] - mu[idx, 1]).mean()))
res = pd.DataFrame(rows)
res.to_csv(os.path.join(HERE, "results/stats_experiment.csv"), index=False)
print(res.round(4).to_string())
