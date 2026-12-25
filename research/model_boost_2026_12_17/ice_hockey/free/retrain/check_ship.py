"""Do the shipped files give the forecasts that were tested?   python check_ship.py OUT [PARAMS_DIR [AFTER_CUTOFF_CSV]]      (OUT: the folder of engine.py walk and compare.py)

1. Replays of 1 January to 30 June 2026 through predict_free.py / predict_leagues.py against the walk-forward forecasts of the same games (settings, weights and calibration fitted before 1 January 2026).
2. A game never sees its own day: wiping the result of that day and of every later one from the replay file changes nothing.
3. The live state against engine.py for the games after the training cutoff."""
import json, pickle, sys
from pathlib import Path
import numpy as np, pandas as pd
import engine as E
sys.path.insert(0, str(E.FREE))
import predict_free as F, predict_leagues as N       # noqa: E402

ASK = [dict(family="WINNER", side="HOME", line="")] + [dict(family="HANDICAP", side="HOME", line=str(k)) for k in (-2.5, -1.5, 1.5, 2.5)] + [dict(family="TOTAL", side="OVER", line=str(k)) for k in (3.5, 4.5, 5.5, 6.5)]
AX, AT = np.arange(-(E.G - 1), E.G), np.arange(2 * E.G)


def tested(pm, pt):
    return np.array([pm[AX > 0].sum()] + [pm[AX + k > 0].sum() for k in (-2.5, -1.5, 1.5, 2.5)] + [pt[AT > k].sum() for k in (3.5, 4.5, 5.5, 6.5)])


def ask(r, at=None, **more):
    """NHL and AHL games are asked at 00:30 UTC (the evening before in America): for an afternoon game the product does not know the evening before and uses the usual rest."""
    at = at or f"{F.EPOCH + F.dt.timedelta(days=int(r.day))}T{'00:30' if r.comp in F.NORTH_AMERICA else '12:00'}:00+00:00"
    g = dict(sport="Ice Hockey", competition=r.comp, home=r.home, away=r.away, scheduled_start=at, stage={"PLAYOFF": "play-off"}.get(r.stage, ""), neutral=bool(r.neutral), **more)
    x = (F if r.comp in E.ORIGINAL else N).predict(g, ASK)
    return None if x[0]["p"] is None else np.array([v["p"] for v in x]), x[0]["basis"]


def live(d, late, tuned, W, have):
    """Games after the cutoff: the engine with every row of the table, none of these games, against the shipped live state.
    Games of the state's own last day (21 December UTC for the first leagues) are priced as replays, which check 1 covers."""
    late = late[late.comp.isin(have) & (late.day > np.where(late.comp.isin(E.ORIGINAL), F.params()["state_day"], N._params()["state_day"]))]
    x = pd.concat([d, late], ignore_index=True).sort_values(["day", "comp", "home", "away"], kind="stable")
    new = x.index.to_numpy() >= len(d); x = x.reset_index(drop=True); i = np.where(new)[0]; pools = list(x.pool.unique()); P = {}
    for part, q in (("A", {p: E.served_settings(p) for p in pools}), ("B", {p: E.new_settings(tuned, p, E.END) for p in pools})):
        f = E.rate_all(x, q, new); X = E.features(f, x.stage.to_numpy())
        cal = E.calibrate(x[~new], {k: v[~new] for k, v in f.items()}, X[~new], E.END)
        P[part] = E.dists(cal, x.comp.to_numpy()[i], x.stage.to_numpy()[i], f["lh"][i], f["la"][i], X[i], f["mu"][i])
    worst, n, none = {}, 0, []
    for j, r in enumerate(x.iloc[i].itertuples()):
        w = W[f"{E.END}|{E.group(r.comp)}"]
        t = pd.Timestamp(r.ts, unit="s", tz="UTC") if r.ts == r.ts else pd.Timestamp(f"{r.date}T18:00Z"); last = str((t - pd.Timedelta(days=3)).date())        # two or three days of rest on both sides: no rest effect, as for the engine's hidden games
        p, basis = ask(r, t.isoformat(), home_last_played=last, away_last_played=last)
        if p is None: none.append((r.comp, r.home, r.away, basis[:160])); continue
        n += 1; worst[r.comp] = max(worst.get(r.comp, 0), np.abs(p - tested(*((1 - w) * P["A"][k][j] + w * P["B"][k][j] for k in (0, 1)))).max())
    print("after the cutoff: priced", n, "refused", len(none), none, "\nlargest difference by league", {k: float(f"{v:.1e}") for k, v in worst.items()})


def main(out, params=None, after=None):
    if params:
        F.HERE = N.new.HERE = N.old.HERE = N.HERE = Path(params).resolve().parent
    out = Path(out)
    d = pd.read_pickle(out / "games.pkl"); K = pickle.load(open(out / "walk.pkl", "rb")); W = json.load(open(out / "weights.json"))
    a, b = E.dayno("2026-01-01"), E.dayno("2026-07-01")
    have = set(F.params()["mix"]) | set(N._params()["mix"])
    z = d[(d.day >= a) & (d.day < b) & d.comp.isin(have) & ~d.bounded]
    z = z[(K["aux"]["nh"][z.index] >= 5) & (K["aux"]["na"][z.index] >= 5)]
    z = pd.concat([x.sample(min(len(x), 25), random_state=1) for _, x in z.groupby("comp")])
    worst, n, none = {}, 0, []
    for i, r in zip(z.index, z.itertuples()):
        w = W[f"{a}|{E.group(r.comp)}"]
        pm, pt = ((1 - w) * K["res"]["A", "PLAIN"][k][i] + w * K["res"]["B", "PLAIN"][k][i] for k in (0, 1))
        p, basis = ask(r)
        if p is None: none.append((r.comp, r.home, r.away, basis[:120])); continue
        n += 1; e = np.abs(p - tested(pm.astype(float), pt.astype(float))).max(); worst[r.comp] = max(worst.get(r.comp, 0), e)
    print("replayed", n, "refused", len(none), none[:3], "\nlargest difference by league", {k: float(f"{v:.1e}") for k, v in sorted(worst.items(), key=lambda v: -v[1])})
    # 2
    z2 = z.sample(min(len(z), 30), random_state=2); bad = 0
    keepF, keepN = F._recent, N.new._recent
    for r in z2.itertuples():
        p = ask(r)[0]
        for m, f in ((F, keepF), (N.new, keepN), (N.old, keepF)):
            m._recent = lambda f=f: [g if g["day"] < r.day else {**g, "rh": 9.0, "ra": 0.0} for g in f()]
        for m in (F, N.new, N.old): m._state.cache_clear()
        q = ask(r)[0]; bad += not np.allclose(p, q, atol=0)
        F._recent, N.new._recent, N.old._recent = keepF, keepN, keepF
        for m in (F, N.new, N.old): m._state.cache_clear()
    print("own day or later results changed a forecast in", bad, "of", len(z2), "games")
    if after:
        live(d, E.load(after), pickle.load(open(out / "tune.pkl", "rb")), W, have)


if __name__ == "__main__":
    main(*sys.argv[1:4])
