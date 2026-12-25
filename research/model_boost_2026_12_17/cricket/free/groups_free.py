"""What predict_free.py serves against main, by target and competition group (results/by_group.csv, results/variants.csv). Research only.

C8 (what is served): the kept piece of every target, except that the refitted T20 chase (C2) is used for internationals only. On
2016-2022 it gained nothing in the leagues taken on their own, so the keep rule leaves main's chase there."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import free_lab as L  # noqa: E402
import run_free as R  # noqa: E402

RES = HERE / "results"
INTL = ("T20I men", "T20I women")


class Lite:
    """The parts of run_free.Key that scoring needs."""

    def __init__(self, key, n):
        z = np.load(R.OUT / f"frame_{key}.npz")
        keep = (z["ow"] < n) & (z["op"] < n)
        self.fr = {k: z[k][keep] for k in z.files}
        self.ev = np.isin(self.fr["year"], list(R.YE)) & np.isfinite(self.fr["L"]).all(1)
        self.best = np.load(R.OUT / f"var_{key}.npz")["best"][:, keep]


def main():
    n = len(L.load())
    out, chase = [], []
    for key in L.KEYS:
        K = Lite(key, n)
        fr, g = K.fr, K.fr["group"].astype(str)
        main_, assume = np.array([fr["main_f"], fr["main_c"]]), np.array([fr["main_f"], fr["main_f"]])
        intl = np.isin(g, INTL)
        served = K.best.copy()
        if key == "T20_total":
            served[:, ~intl] = main_[:, ~intl]
        hit = (fr["y"][:, None] > fr["L"]).astype(float)
        sets = {"all": np.ones(len(g), bool), **{x: g == x for x in sorted(set(g))}}
        if key.startswith("T20"):
            sets.update({"BBL + WBBL": np.isin(g, ("BBL", "WBBL")), "all T20 leagues": ~intl, "all T20 internationals": intl})
        for per, lab in ((R.DEV, "dev 2016-22"), (R.EXP, "exposed 2023-26")):
            for name, q0 in sets.items():
                q = R.period(K, per) & np.isfinite(K.best[0]).all(1) & q0
                if q.sum() < 60:
                    continue
                if key == "T20_total":
                    d = R.compare(K, K.best, main_, q)
                    chase.append(dict(period=lab, group=name, matches=d["games"], diff=round(d["diff"], 5), lo=round(d["lo"], 5), hi=round(d["hi"], 5)))
                for nm, old, how in (("main p (assumes batting first)", assume, "pre"), ("main p_pre_toss", main_, "pre"), ("main, order known", main_, "known")):
                    d = R.compare(K, served, old, q, how) if how == "known" else R.compare(K, served, old, q)
                    r = dict(target=key, period=lab, group=name, against=nm, matches=d["games"], new=d["new"], old=d["old"], diff=d["diff"], lo=d["lo"],
                             hi=d["hi"], slope_new=d["slope"], slope_old=d["slope_old"])
                    if how == "pre":
                        a, b = np.clip(R.pre(served)[q], 1e-4, 1 - 1e-4), np.clip(R.pre(old)[q], 1e-4, 1 - 1e-4)
                        r.update(brier_new=((a - hit[q]) ** 2).mean(), brier_old=((b - hit[q]) ** 2).mean(), said_over=a.mean(), was_over=hit[q].mean())
                    out.append({k: round(float(v), 5) if isinstance(v, (float, np.floating)) else v for k, v in r.items()})
    r = pd.DataFrame(out)
    r.to_csv(RES / "by_group.csv", index=False)
    c = pd.DataFrame(chase)
    c.to_csv(RES / "t20_chase_by_group.csv", index=False)
    v = pd.concat([pd.read_csv(R.OUT / f"steps_{k}.csv") for k in L.KEYS], ignore_index=True)
    v.to_csv(RES / "variants.csv", index=False)
    pd.set_option("display.width", 250)
    print(c.to_string())
    print(r[r.group.isin(["all", "BBL", "WBBL", "BBL + WBBL", "all T20 leagues", "all T20 internationals"])].to_string())
    print(v.columns.tolist())
    # is the over-6 / total level drifting? by year, T20 leagues, batting order unknown
    for key in ("T20_p", "T20_total"):
        K = Lite(key, n)
        fr = K.fr
        q0 = K.ev & ~np.isin(fr["group"].astype(str), INTL) & np.isfinite(K.best[0]).all(1)
        hit = (fr["y"][:, None] > fr["L"]).astype(float)
        p = R.pre(np.array([fr["main_f"], fr["main_c"]]))
        print(key, {int(y): (round(float(p[q0 & (fr["year"] == y)].mean()), 3), round(float(hit[q0 & (fr["year"] == y)].mean()), 3)) for y in range(2016, 2027)})


if __name__ == "__main__":
    main()
