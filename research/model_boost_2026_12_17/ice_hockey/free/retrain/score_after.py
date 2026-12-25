"""Scores the shipped files once on games they were not fitted on.   python score_after.py TABLE_DIR RELEASE_FREE_DIR

after the cutoff   rows of after_cutoff.csv.gz, live state; those that started after 2026-12-22T04:06Z had never been looked at
exam week          16 to 21 December 2026 (inspected before), each game replayed as of its day; the release's own file for the 17 first leagues (its ratings stop on 15 December)
Yardstick for every league: how often each contract came in over that league's last two years in the training table."""
import importlib.util, sys
from pathlib import Path
import numpy as np, pandas as pd
import engine as E, compare as C
sys.path.insert(0, str(E.FREE))
import predict_free as F, predict_leagues as N       # noqa: E402


def dist(mod, r):
    ts = f"{pd.Timestamp(r.ts, unit='s', tz='UTC').isoformat()}" if r.ts == r.ts else f"{r.date}T18:00:00+00:00"
    j = mod.joint(dict(sport="Ice Hockey", competition=r.comp, home=r.home, away=r.away, scheduled_start=ts, stage={"PLAYOFF": "play-off"}.get(r.stage, ""), neutral=bool(r.neutral)))
    if j is None:
        return None
    m, t = (j["home"] - j["away"]).astype(int), (j["home"] + j["away"]).astype(int)
    return np.bincount(np.clip(m, -12, 12) + 12, j["w"], 2 * E.G - 1), np.bincount(np.clip(t, 0, 25), j["w"], 2 * E.G)


def main(folder, release):
    folder = Path(folder)
    d, late = E.load(folder / "training_table.csv.gz"), E.load(folder / "after_cutoff.csv.gz")
    spec = importlib.util.spec_from_file_location("release_free", Path(release) / "predict_free.py"); R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
    past = d[d.day >= E.END - 731]
    week = d[(d.day >= E.dayno("2026-12-16")) & ~(d.source == "flashscore_results")]
    served = set(F.params()["mix"]) | set(N._params()["mix"])
    unseen = ((late.ts > 1797912360) | (late.ts.isna() & (late.date >= "2026-12-22"))).to_numpy()
    for title, x in (("after the cutoff, not looked at before", late[unseen]), ("after the cutoff, inspected", late[~unseen]), ("exam week, up to the cutoff", week)):
        x = x[x.comp.isin(served)].reset_index(drop=True)
        new, rel = [dist(N, r) for r in x.itertuples()], [dist(R, r) if r.comp in E.ORIGINAL else None for r in x.itertuples()]
        keep = np.array([v is not None for v in new], bool)
        lev = past.groupby("comp")[["reg_h", "reg_a"]].mean()
        aux = dict(lev_h=x.comp.map(lev.reg_h).to_numpy(), lev_a=x.comp.map(lev.reg_a).to_numpy())
        nan = (np.full(2 * E.G - 1, np.nan), np.full(2 * E.G, np.nan))
        V = {k: [np.array([(v or nan)[i] for v in w]) for i in (0, 1)] for k, w in (("NEW", new), ("RELEASE", rel))}
        p, y = C.contracts(x, aux, V)
        base = np.full_like(y, np.nan)
        for c in x.comp.unique():
            q = past[past.comp == c].reset_index(drop=True); a = dict(lev_h=np.full(len(q), lev.reg_h[c]), lev_a=np.full(len(q), lev.reg_a[c]))
            base[(x.comp == c).to_numpy()] = np.nanmean(C.contracts(q, a, {})[1], 0)
        L = {k: C.game_loss(v, y) for k, v in {**p, "BASE": base}.items()}
        first = x.comp.isin(E.ORIGINAL).to_numpy()
        print(f"\n{title}: {len(x)} games of served leagues, {keep.sum()} priced")
        for name, z in (("all", keep), ("first leagues", keep & first), ("added leagues", keep & ~first)):
            if z.sum() > 1: print(f"  {name:14s} against the league's own frequencies {C.line((L['NEW'] - L['BASE'])[z])}")
        z = keep & first & np.isfinite(V["RELEASE"][0][:, 0])
        if z.sum() > 1: print(f"  first leagues against the release {C.line((L['NEW'] - L['RELEASE'])[z])}")
        print("  games by league", x[keep].comp.value_counts().to_dict())


if __name__ == "__main__":
    main(*sys.argv[1:3])
