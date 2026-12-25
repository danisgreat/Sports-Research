"""Evidence tables: schedule load (rest, back-to-backs, congestion, travel). Research only."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import free_fit as FF  # noqa: E402
import free_lab as L  # noqa: E402
import run_free as R  # noqa: E402

RES = HERE / "results"
SN = ["b2b_bat", "short_bat", "g7_bat", "travel_bat", "long_bat", "b2b_bowl", "short_bowl", "g7_bowl", "travel_bowl", "long_bowl"]


def sched(t):
    """Per innings row: schedule of the batting and bowling side in the same format and gender, from earlier days only."""
    order = np.lexsort((t.match_id.astype(str).to_numpy(), t.day.to_numpy()))
    seen, S = {}, np.zeros((len(t), 10))
    rest = np.full((len(t), 2), 60.0)
    city = np.array([L.M.city_key(c if isinstance(c, str) else "", v if isinstance(v, str) else "") for c, v in zip(t.city, t.venue)])
    day = t.day.to_numpy()
    k = [[L.M.team_key(a, f, g) for a, f, g in zip(t[c], t.fmt, t.gender)] for c in ("bat", "bowl")]
    i = 0
    while i < len(order):
        j = i
        while j < len(order) and day[order[j]] == day[order[i]]:
            j += 1
        for q in order[i:j]:
            for s in (0, 1):
                h = seen.get(k[s][q])
                if not h:
                    continue
                gap = day[q] - h[-1][0]
                rest[q, s] = min(gap, 60)
                S[q, 5 * s:5 * s + 5] = [gap <= 1, gap <= 3, sum(day[q] - x[0] <= 7 for x in h), gap <= 10 and h[-1][1] != city[q], 10 <= gap < 45]
        for q in order[i:j]:
            for s in (0, 1):
                h = seen.setdefault(k[s][q], [])
                if not h or h[-1][0] != day[q]:
                    h.append((day[q], city[q]))
                    del h[:-8]
        i = j
    return S, rest


def neutral_means(t):
    """Walk-forward means with both sides' rest set to the competition's typical value (earlier years' median)."""
    chosen = L.committed()["chosen"]
    year, comp = t.year.to_numpy(), t.comp.astype(str).to_numpy()
    odi = t.fmt.eq("ODI").to_numpy()
    out = {}
    typ = np.full(len(t), np.nan)
    r = np.where(t.rest_bat < 60, t.rest_bat, np.nan)
    for Y in range(2013, 2027):
        tr = (year < Y) & (year >= Y - 6) & np.isfinite(r)
        te = year == Y
        m = pd.Series(r[tr]).groupby(comp[tr]).median()
        typ[te] = pd.Series(comp[te]).map(m).fillna(np.nanmedian(r[tr])).to_numpy()
    for key in L.KEYS:
        a = np.full((2, len(t)), np.nan)
        for Y in range(2013, 2027):
            q = (odi if key.startswith("ODI") else ~odi) & (year == Y)
            f = L.PRIV / "wf_models" / f"{key}_{Y}.json"
            if not q.any() or not f.exists():
                continue
            m = json.loads(f.read_text())[chosen[key]]
            X = np.array(t.loc[q, m["cols"]].to_numpy(float), copy=True)
            for c in ("rest_bat", "rest_bowl"):
                X[:, m["cols"].index(c)] = typ[q]
            for i in (0, 1):
                if "inns2" in m["cols"]:
                    X[:, m["cols"].index("inns2")] = i
                a[i, q] = L.M.predict_mean(m, X)
        out[key] = (a[0], a[1])
    return out, typ


def main():
    t = L.load()
    means, (neu, typ) = L.wf_means(t), neutral_means(t)
    ids, ph = FF.ids_of(t), np.load(R.OUT / "phase_J.npy")
    S, rest = sched(t)
    print("share", dict(zip(SN, S[t.year >= 2016].mean(0).round(3))))
    rows, eff = [], []
    for key in L.KEYS:
        K = R.Key(t, means, key, ids, ph)
        base, _ = K.run()
        # 1. value of real rest against a neutral typical rest (same coefficients)
        K2 = R.Key(t, neu, key, ids, ph)
        K2.dist = lambda f, c, Y, fam, K=K: K.dist(K.mf, K.mc, Y, fam)
        n, _ = K2.run()
        R.show(K, "real rest vs neutral", base, n, rows)
        # 2. new schedule features (back-to-back, short, 7-day load, travel, long) as a correction
        K.Z, K.cache = S, {}
        s, _ = K.run(feats="Z", alpha=300.0)
        R.show(K, "schedule features", s, base, rows)
        f, c, fits = K.means("Z", 300.0)
        m = fits[2027]
        r = K.have & (K.year >= 2016)
        level = float(np.nanmean(K.mf[r]))
        x = dict(zip(SN + ["inns2"], m["coef"] / m["sd"][:len(m["coef"])]))
        d = K.mf[r] - neu[key][0][r]
        sr = rest[r, 0] <= 2
        eff.append(dict(key=key, mean_runs=round(level, 1), built_in_rest_effect_runs_if_batting_rest_le2=round(float(d[sr].mean()), 2),
                        built_in_abs_mean=round(float(np.abs(d).mean()), 2),
                        **{k_ + "_runs": round(v * level, 2) for k_, v in x.items() if k_ != "inns2"}))
        pd.DataFrame(rows).to_csv(RES / "schedule_load.csv", index=False)
        pd.DataFrame(eff).to_csv(RES / "schedule_effect_runs.csv", index=False)
    print(pd.DataFrame(eff).to_string())


if __name__ == "__main__":
    main()
