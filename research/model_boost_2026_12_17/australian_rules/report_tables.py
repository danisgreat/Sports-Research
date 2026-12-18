#!/usr/bin/env python3
"""Extra report tables from the saved walk-forward folds: log loss by family (margin vs total events) for the
current approach and the boost on the same games, all test years and excluding 2020-2021 (shortened-quarter season
and its aftermath, where the length factor gives the boost an easy win). Writes results/by_family.csv."""
import json, os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import validate as V

d, _ = V.load()
probs = json.load(open(os.path.join(V.FOLDS, "walk_probs.json")))
rows = []
for comp in ("AFL", "AFLW"):
    for label, ys in (("2016-2026", range(2016, 2027)), ("2016-2026 excl 2020-2021", [y for y in range(2016, 2027) if y not in (2020, 2021)])):
        idx = [i for i in np.where((d.comp == comp).to_numpy() & d.year.isin(list(ys)).to_numpy())[0]
               if str(i) in probs["baseline_current"] and str(i) in probs["boost"]]
        for fam, j, K in (("margin", 0, V.KM[comp]), ("total", 1, V.KT[comp])):
            col = "margin" if fam == "margin" else "total"
            Y = np.array([d[col].iat[i] > np.array(K) for i in idx], float)
            r = dict(comp=comp, years=label, family=fam, games=len(idx))
            for name in ("baseline_current", "boost"):
                Pm = np.clip(np.array([probs[name][str(i)][j] for i in idx]), 1e-4, 1 - 1e-4)
                r[name + "_logloss"] = float(-(Y * np.log(Pm) + (1 - Y) * np.log(1 - Pm)).mean())
                r[name + "_brier"] = float(((Pm - Y) ** 2).mean())
            rows.append(r)
out = pd.DataFrame(rows)
out.to_csv(os.path.join(HERE, "results/by_family.csv"), index=False)
print(out.round(4).to_string())
