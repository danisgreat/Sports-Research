"""What predict_free.py serves against main's score-only layer, by competition (results/by_competition.csv). Research only."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_free as R  # noqa: E402


def main():
    d = pd.read_parquet(R.OUT / "bb_games.parquet")
    d = d.loc[d.date.astype(str).str[:10] <= R.LAST].reset_index(drop=True)
    z = np.load(R.OUT / "bb_best.npz")
    new, old, Lt = (z["po"], z["pm"], z["ph"]), (z["opo"], z["opm"], z["oph"]), z["Lt"]
    comp = d.comp.to_numpy()
    out = []
    for per, lab in ((R.DEV, "dev 2016-22"), (R.EXP, "exposed 2023-26")):
        for c in sorted(set(comp)):
            q = (comp == c) & d.season.between(*per).to_numpy() & np.isfinite(new[2]) & np.isfinite(old[2])
            if q.sum() < 100:
                continue
            for fam in ("TOTAL", "HANDICAP", "WINNER"):
                r = R.ev(d, new, old, Lt, q, fam)
                out.append(dict(competition=c, period=lab, family=fam, games=r["games"], **{k: round(float(r[k]), 5) for k in
                           ("new", "old", "diff", "lo", "hi", "brier", "brier_old", "slope", "slope_old")}))
    r = pd.DataFrame(out)
    r.to_csv(HERE / "results/by_competition.csv", index=False)
    pd.set_option("display.width", 250)
    print(r[r.period.str.startswith("exp")].to_string())


if __name__ == "__main__":
    main()
