"""Three walk-forward versions on the same games and the same contracts: the release, the retrain before the gap fill, the refit on the completed table.
python compare_three.py OUT_REFIT OUT_BEFORE SERVED_DIR      (after engine.py walk; both folders hold games.pkl and walk.pkl)

Rule (../plan_20261223.md, "Final refit"): served if no interval lies wholly above zero, against the release or against the retrain before, and no estimate against the release is above +0.0005."""
import pickle, sys
from pathlib import Path
import numpy as np, pandas as pd
import engine as E, compare as C


def version(folder):
    """Games, blended PLAIN forecasts and earlier-game counts of one run."""
    d = pd.read_pickle(folder / "games.pkl"); K = pickle.load(open(folder / "walk.pkl", "rb")); aux = K["aux"]
    if "bounded" not in d:
        d["bounded"] = False
    ok = (aux["nh"] >= 5) & (aux["na"] >= 5) & (aux["lev_n"] >= 100) & (d.day >= E.REFITS[0]).to_numpy() & ~d.bounded.to_numpy()
    res = {k: v for k, v in K["res"].items() if k[1] == "PLAIN"}
    del K
    return d, C.blended(d, res, "PLAIN", aux, ok, d.comp.map(E.group).to_numpy())[0], aux, ok


def main(refit, before, folder):
    d, new, aux, ok = version(Path(refit))
    b, old, _, okb = version(Path(before))
    at = {k: i for i, k in enumerate(C.keys(b)) if okb[i]}
    # a corrected date moves the game: the old forecast was made for the wrong day, so such games have no old number and are not compared
    ix = np.array([at.get(k, -1) for k in C.keys(d)])
    V = {"NEW": new, "BEFORE": [np.where((ix >= 0)[:, None], x[ix], np.nan) for x in old], "RELEASE": C.served(d, folder)}
    p, y = C.contracts(d, aux, V)
    L = {v: C.game_loss(p[v], y) for v in V}
    day, grp = d.day.to_numpy(), d.comp.map(E.group).to_numpy()
    early = ~((d.ts >= C.SEEN).to_numpy() & (day < C.WIN["LATER"][1]))
    z0 = ok & early & (day >= C.WIN["CHOOSE"][0]) & (day < C.WIN["LATER"][1]) & np.isfinite(V["BEFORE"][0][:, 0])
    now = day >= C.WIN["LATER"][0]
    rel = np.isfinite(V["RELEASE"][0][:, 0])
    good = True
    print("log loss per game over 9 contracts, 1 July 2024 to 15 December 2026, same games; below zero = the refit is better")
    for title, base, z, groups, lim in (("REFIT against the RELEASE, first 17 leagues", "RELEASE", z0 & rel, ["ALL", "NHL", "AHL", "KHL", "OTHER FIRST LEAGUES"], .0005),
                                        ("REFIT against the RETRAIN before the gap fill", "BEFORE", z0, ["ALL", "NHL", "AHL", "KHL", "OTHER FIRST LEAGUES", "ADDED"], np.inf)):
        print("\n" + title)
        for g in groups:
            w = z & ((grp == g) | (g == "ALL")); x = L["NEW"] - L[base]
            m, lo, hi, n = C.interval(x[w]); bad = lo > 0 or m > lim; good &= not bad
            print(f"  {g:20s} {m:+.5f} [{lo:+.5f}, {hi:+.5f}] ({n:,} games) {'FAILS' if bad else 'ok'} | this season {C.line(x[w & now])}")
    print("\nRETRAIN before the gap fill against the RELEASE, same games"); print("  ALL", C.line((L["BEFORE"] - L["RELEASE"])[z0 & rel]))
    print("\nby league: refit against the retrain before")
    for c in sorted(d.comp[z0].unique()):
        w = z0 & (d.comp == c).to_numpy(); print(f"  {c:28s} {C.line((L['NEW'] - L['BEFORE'])[w])}")
    print("\nVERDICT", "serve the full refit" if good else "do not serve: repair")
    return good


if __name__ == "__main__":
    main(*sys.argv[1:4])
