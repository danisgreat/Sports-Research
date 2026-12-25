"""Tables of the round two plan (../plan_20261223.md) from the walk-forward forecasts.  python compare.py OUT SERVED_DIR
SERVED_DIR holds the release's stored forecasts (improve_model/walk_v4.pkl, walk_tuned_hier.pkl) and tables/games.csv; read only."""
import json, pickle, sys
from pathlib import Path
import numpy as np, pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[4] / "harness")]
import engine as E          # noqa: E402
import score as S           # noqa: E402  (repo/harness/score.py)

G = E.G
WIN = {"CHOOSE": (E.dayno("2024-07-01"), E.dayno("2026-07-01")), "LATER": (E.dayno("2026-07-01"), E.dayno("2026-12-16")), "INSPECTED": (E.dayno("2026-12-16"), E.dayno("2026-12-22"))}
SEEN = 1797379200           # 2026-12-16T00:00Z
STALE = ("Slovakia Tipsport liga", "Czech Maxa liga", "Erste Liga", "PWHL Women")     # no results this season on file: stale.py
CONTRACTS = [("WINNER", 0.0)] + [("HANDICAP", x) for x in (-2.5, -1.5, 1.5, 2.5)] + [("TOTAL", x) for x in (0, 1, 2, 3)]


def contracts(d, aux, dist):
    """{version: (margin, total) arrays} -> p[version] and y, both games x 9 contracts. A drawn game has no winner contract (stake back)."""
    m, t = (d.final_h - d.final_a).to_numpy(), (d.final_h + d.final_a).to_numpy()
    base = np.floor(aux["lev_h"] + aux["lev_a"] + 0.22) - 1.5
    ax, at = np.arange(-(G - 1), G), np.arange(2 * G)
    y, p = np.full((len(d), 9), np.nan), {v: np.full((len(d), 9), np.nan) for v in dist}
    for j, (fam, off) in enumerate(CONTRACTS):
        if fam == "TOTAL":
            line = base + off
            y[:, j] = t > line
            for v, (pm, pt) in dist.items():
                p[v][:, j] = (pt * (at[None] > line[:, None])).sum(1)
        else:
            y[:, j] = np.where((fam == "WINNER") & (m == 0), np.nan, m + off > 0)
            for v, (pm, pt) in dist.items():
                q = pm[:, ax + off > 0].sum(1)
                p[v][:, j] = q / np.maximum(1 - pm[:, G - 1], 1e-9) if fam == "WINNER" else q
    return p, y


def game_loss(p, y):
    """Mean log loss over a game's contracts."""
    q = np.clip(p, 1e-6, 1 - 1e-6)
    return np.nanmean(np.where(np.isnan(y), np.nan, -np.where(y > 0, np.log(q), np.log(1 - q))), 1)


def interval(x, level=95, reps=4000, seed=1):
    g, n = np.random.default_rng(seed), len(x)
    s = np.concatenate([x[g.integers(0, n, (100, n))].mean(1) for _ in range(reps // 100)])
    a = (100 - level) / 200
    return x.mean(), *np.quantile(s, [a, 1 - a]), n


def line(x, level=95):
    m, a, b, n = interval(x, level)
    return f"{m:+.5f} [{a:+.5f}, {b:+.5f}] ({n:,} games)"


def weights(loss_by_w, d, ok, grp):
    """Weight of part B per league group at each refit date: the best of E.WEIGHTS on the two years before it."""
    day, W = d.day.to_numpy(), {}
    for t in E.REFITS + [E.END]:
        for g in np.unique(grp):
            w = ok & (grp == g) & (day < t) & (day >= max(t - 730, E.REFITS[0]))
            W[t, g] = E.WEIGHTS[int(np.argmin([loss_by_w[x][w].mean() for x in E.WEIGHTS]))] if w.sum() >= 150 else 0.5
    return W


def blended(d, res, name, aux, ok, grp):
    a, b = res["A", name], res["B", name]
    p, y = contracts(d, aux, {x: [(1 - x) * a[i] + x * b[i] for i in (0, 1)] for x in E.WEIGHTS})
    W = weights({x: game_loss(p[x], y) for x in E.WEIGHTS}, d, ok, grp)
    day, w = d.day.to_numpy(), np.zeros(len(d))
    for t in E.REFITS:
        for g in np.unique(grp):
            w[(day >= t) & (grp == g)] = W[t, g]
    w = w[:, None].astype(np.float32)
    return [(1 - w) * a[i] + w * b[i] for i in (0, 1)], W


def keys(d):
    """One key per game: league, UTC day, clubs, and the order by start time when the same clubs meet twice on one UTC day (an evening game and the next evening's early one)."""
    x = pd.DataFrame(dict(c=d.comp.to_numpy(), day=d.day.to_numpy(), h=d.home.to_numpy(), a=d.away.to_numpy(), ts=d.ts.to_numpy())).sort_values("ts", kind="stable")
    x["n"] = x.groupby(["c", "day", "h", "a"]).cumcount()
    x = x.sort_index()
    return list(zip(x.c, x.day.astype(int), x.h, x.a, x.n))


def served(d, folder):
    """The release's own stored forecasts, joined by league, UTC day and clubs (a permitted source may print another start minute)."""
    g = pd.read_csv(Path(folder) / "tables/games.csv", low_memory=False).sort_values(["ts", "comp", "home"]).reset_index(drop=True)
    V, T = (pickle.load(open(Path(folder) / f"improve_model/walk_{n}.pkl", "rb")) for n in ("v4", "tuned_hier"))
    mix = np.array([E.P["mix"].get(c, 0) for c in g.comp], np.float32)[:, None]
    pm, pt = ((1 - mix) * V[k] + mix * T[k] for k in ("PMF", "PTF"))
    at = {k: i for i, k in enumerate(keys(g.assign(day=g.ts // 86400)))}
    ix = np.array([at.get(k, -1) for k in keys(d)])
    out = [np.where((ix >= 0)[:, None], x[ix], np.nan) for x in (pm, pt)]
    return out


def main(out, folder):
    out = Path(out)
    d = pd.read_pickle(out / "games.pkl"); K = pickle.load(open(out / "walk.pkl", "rb")); res, level, aux = K["res"], K["level"], K["aux"]
    day, grp = d.day.to_numpy(), d.comp.map(E.group).to_numpy()
    ok = (aux["nh"] >= 5) & (aux["na"] >= 5) & (aux["lev_n"] >= 100) & (day >= E.REFITS[0]) & ~d.bounded.to_numpy()
    print("games per version and window are identical; every number is log loss per game over 9 contracts, negative = better")
    V, Wt = {"SERVED": served(d, folder), "LEVEL": level}, {}
    names = sorted({n for _, n in res}, key=list(E.EXTRA).index)
    for n in names:
        V[n], Wt[n] = blended(d, res, n, aux, ok, grp)
    V["A"], V["B"] = res["A", "PLAIN"], res["B", "PLAIN"]
    p, y = contracts(d, aux, V)
    L = {v: game_loss(p[v], y) for v in V}
    has = ok & np.isfinite(V["SERVED"][0][:, 0]); early = ~((d.ts >= SEEN).to_numpy() & (day < WIN["LATER"][1]))
    win = {w: early & (day >= a) & (day < b) for w, (a, b) in WIN.items()}
    win["CHOOSE+LATER"] = win["CHOOSE"] | win["LATER"]
    print("weights of part B in the final fit", {g: Wt["PLAIN"][E.END, g] for g in np.unique(grp)})
    print("\nRETRAIN against SERVED (first 17 leagues)")
    for w in ("CHOOSE+LATER", "CHOOSE", "LATER"):
        for g in ["ALL", "NHL", "AHL", "KHL", "OTHER FIRST LEAGUES"]:
            z = has & win[w] & ((grp == g) | (g == "ALL"))
            print(f"  {w:13s} {g:20s} {line((L['PLAIN'] - L['SERVED'])[z])}   A {(L['A'] - L['SERVED'])[z].mean():+.5f}  B {(L['B'] - L['SERVED'])[z].mean():+.5f}")
    print("  families, CHOOSE+LATER:", {f: line(game_loss(p["PLAIN"][:, i], y[:, i])[z] - game_loss(p["SERVED"][:, i], y[:, i])[z]) for f, i in (("winner", [0]), ("margin", [1, 2, 3, 4]), ("total", [5, 6, 7, 8])) for z in [has & win["CHOOSE+LATER"]]})
    if len(names) > 1: print("\nDerived groups against RETRAIN")
    for n in names[1:]:
        for w, lv in (("CHOOSE", 98.3), ("LATER", 95)):
            z = ok & win[w] & ((grp == "NHL") if n == "D3" else True)
            print(f"  {n} {w:7s} {lv}% {line((L[n] - L['PLAIN'])[z], lv)}  first leagues {(L[n] - L['PLAIN'])[z & (grp != 'ADDED')].mean():+.5f}" + ("" if n == "D3" else f"  added {(L[n] - L['PLAIN'])[z & (grp == 'ADDED')].mean():+.5f}"))
    print("\nLeagues with new history against their own level, CHOOSE+LATER (rules for new leagues)")
    for c in sorted(set(d.comp[grp == "ADDED"]) - set(STALE)):
        rules(c, d, ok & win["CHOOSE+LATER"] & (d.comp == c).to_numpy(), p, y, L, V, int((d.comp == c).sum()))
    z = ok & win["CHOOSE+LATER"] & (grp == "ADDED")
    print("  all added", line((L["PLAIN"] - L["LEVEL"])[z]), "| CHOOSE", line((L["PLAIN"] - L["LEVEL"])[z & win["CHOOSE"]], 99), "| LATER", line((L["PLAIN"] - L["LEVEL"])[z & win["LATER"]], 99), f"| A alone {(L['A'] - L['LEVEL'])[z].mean():+.5f}")
    json.dump({f"{t}|{g}": w for (t, g), w in Wt["PLAIN"].items()}, open(out / "weights.json", "w"), indent=0)
    return d, p, y, L, V, ok, win, grp, Wt


def rules(c, d, z, p, y, L, V, n_file, name="PLAIN"):
    """The four serving rules of the first plan for one league; prints and returns the verdict."""
    if z.sum() < 2:
        print(f"  {c:24s} on file {n_file:5d}, held out {int(z.sum())}: REFUSED"); return False
    pz, yz = p[name][z], y[z]
    keep = ~np.isnan(yz)
    P1, Y1, game = pz[keep], yz[keep], np.repeat(np.arange(len(pz)), 9).reshape(-1, 9)[keep]
    slope = S.slope(P1, Y1)[0]
    g, order = np.random.default_rng(2), np.argsort(game, kind="stable")
    at = np.split(order, np.cumsum(np.bincount(game[order]))[:-1]); bs = []
    for _ in range(200):
        ix = np.concatenate([at[i] for i in g.integers(0, len(at), len(at))]); bs.append(S.slope(P1[ix], Y1[ix])[0])
    lo, hi = np.quantile(bs, [.025, .975])
    tot = (V[name][1][z] * np.arange(2 * G)).sum(1); r = (d.final_h + d.final_a).to_numpy()[z] - tot; se = r.std() / len(r) ** .5
    x = (L[name] - L["LEVEL"])[z]
    good = n_file >= 300 and z.sum() >= 100 and x.mean() <= 0 and (0.7 <= slope <= 1.4 or lo <= 1 <= hi) and (abs(r.mean()) <= .3 or abs(r.mean()) <= 2.5 * se)
    print(f"  {c:24s} on file {n_file:5d} | {line(x)} | slope {slope:.2f} [{lo:.2f}, {hi:.2f}] | goals {r.mean():+.2f} (se {se:.2f}) | {'passes' if good else 'REFUSED'}")
    return good


if __name__ == "__main__":
    main(*sys.argv[1:3])
