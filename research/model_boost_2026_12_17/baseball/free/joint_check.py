"""Does the score grid link margin and total as real games do? MLB and other competitions, 2023 - 15 Dec 2026 ("exposed"): log loss of
the four-way outcome (home covers -1.5 or not) x (total over the middle line or not) from the joint grid and from independence with
the same two chances. Research only; writes results/joint_check.csv."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import free_dist as FD  # noqa: E402
import run_free as R  # noqa: E402


def main():
    d = pd.read_parquet(R.OUT / "bb_games.parquet")
    d = d.loc[d.date.astype(str).str[:10] <= R.LAST].reset_index(drop=True)
    G = np.array([R.group(c) for c in d.comp])
    f = d.mh.notna().to_numpy() & (G == "MLB")
    lh, la = np.where(f, d.lam_h * d.mh.fillna(1), d.lam_h), np.where(f, d.lam_a * d.ma.fillna(1), d.lam_a)
    rows = []
    rng = np.random.default_rng(3)
    for g, comps in (("MLB", ["MLB"]), ("summer leagues", ["NPB", "KBO", "Triple-A International League"]),
                     ("winter leagues", ["Liga Mexicana del Pacifico", "Liga Venezuela Beisbol Profesional", "Liga de Beisbol Dominicano"])):
        dep, ind, out = [], [], []
        for c in comps:
            for Y in range(2023, 2027):
                ix = np.where(d.comp.eq(c) & d.season.eq(Y) & d.sched_inn.eq(9) & np.isfinite(lh) & np.isfinite(la))[0]
                if len(ix) < 30:
                    continue
                ix = rng.choice(ix, min(len(ix), 600), replace=False)
                dp, cs = R.fit_year(d, lh, la, Y, c)
                J = np.concatenate([FD.joint_final(lh[p], la[p], dp) for p in np.array_split(ix, max(1, len(ix) // 200))])
                k = np.arange(FD.GRID)
                m, t = (k[:, None] - k[None, :]) >= 2, k[:, None] + k[None, :]
                T = np.stack([J[:, t == v].sum(1) for v in range(81)], 1)
                line = np.abs(1 - np.cumsum(T, 1) - 0.5).argmin(1)
                hot = t[None] > line[:, None, None]
                a, b = (J * m).sum((1, 2)), (J * hot).sum((1, 2))
                ab = (J * m * hot).sum((1, 2))
                dep.append(np.column_stack([ab, a - ab, b - ab, 1 - a - b + ab]))
                ind.append(np.column_stack([a * b, a * (1 - b), (1 - a) * b, (1 - a) * (1 - b)]))
                out.append(2 * (d.margin.to_numpy()[ix] < 2) + (d.total.to_numpy()[ix] <= line))
        dep, ind, out = np.concatenate(dep), np.concatenate(ind), np.concatenate(out)
        q = np.arange(len(out))
        l1, l0 = -np.log(np.clip(dep[q, out], 1e-6, 1)), -np.log(np.clip(ind[q, out], 1e-6, 1))
        x = l1 - l0
        bs = rng.choice(x, (2000, len(x))).mean(1)
        rows.append(dict(group=g, games=len(x), cover_and_over_seen=round(float((out == 0).mean()), 3), model=round(float(dep[:, 0].mean()), 3),
                         if_independent=round(float(ind[:, 0].mean()), 3), logloss_model=round(l1.mean(), 4), logloss_independent=round(l0.mean(), 4),
                         diff=round(x.mean(), 4), lo=round(np.quantile(bs, .025), 4), hi=round(np.quantile(bs, .975), 4)))
        print(rows[-1], flush=True)
    (HERE / "results").mkdir(exist_ok=True)
    pd.DataFrame(rows).to_csv(HERE / "results/joint_check.csv", index=False)


if __name__ == "__main__":
    main()
