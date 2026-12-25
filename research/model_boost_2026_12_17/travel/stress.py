"""Attempts to break the winners of test_value.py. Added AFTER its results were seen, so these can only remove a winner, never add one.

1. Which inputs carry the gain. 2. Competition-by-competition with its own intercept (rugby union pools two competitions).
3. Soccer: a team-specific home edge learned from past results as the rival explanation. 4. Soccer: change in win/draw/loss log loss.
"""
import sys

import numpy as np
import pandas as pd

from ml.boost import travel as T
from research.model_boost_2026_12_17.travel import test_value as V


def parts():
    import glob, json
    r = pd.DataFrame([x for p in glob.glob(str(V.HERE / "results/parts/*.json")) for x in json.load(open(p))["rows"]])
    k = r[r.competition.isin(r[(r.inputs == "all") & r.keep].competition) | r.competition.isin(["Colombia soccer"])]
    print(k[["competition", "family", "inputs", "games", "mse_change", "lo", "hi", "mse_change_pct", "through_2022", "from_2023", "keep"]].round(4).to_string())


def union():
    d = V.union()
    L, rest = V.loads(d)
    yr, r = d.date.str[:4].astype(int).to_numpy(), np.clip(rest, 0, 10)
    for comp in ("Super Rugby", "United Rugby Championship", "both, own level each"):
        y = d.total.to_numpy(float) - d.t.to_numpy(float)
        ok = np.isfinite(y) & np.isfinite(L).all((1, 2)) & ((d.competition == comp).to_numpy() | (comp[:4] == "both"))
        C = np.c_[r.sum(1), (r <= 1).sum(1)][ok]
        if comp[:4] == "both":
            C = np.c_[C, 30.0 * (d.competition == "Super Rugby")[ok]]
        X, Y, YR, D = L[ok].sum(1), y[ok], yr[ok], d.date.to_numpy()[ok]
        ys = [q for q in np.unique(YR) if (YR < q).sum() >= 300]
        o = np.concatenate([np.flatnonzero(YR == q) for q in ys])
        a = np.concatenate([V.fitted(C, Y, YR, q)[0] for q in ys]); b = np.concatenate([V.fitted(np.c_[C, X], Y, YR, q)[0] for q in ys])
        f = (Y[o] - b) ** 2 - (Y[o] - a) ** 2
        print(f"rugby total | {comp:28s} n={len(o)} mse {'%+.3f (%+.3f, %+.3f) p=%.4f' % V.boot(f, D[o])}  halves {f[YR[o] <= 2022].mean():+.3f}/{f[YR[o] >= 2023].mean():+.3f}  mean residual {Y[o].mean():+.2f}")


def union_rival():
    """Is it altitude, or just games in South Africa? Residual points by ground, then altitude on top of a South Africa indicator."""
    d = V.union()
    city = pd.Series([p.city if p else None for p in d.site])
    y = d.total.astype(float) - d.t.astype(float)
    for c in ("Pretoria", "Johannesburg", "Bloemfontein", "Cape Town", "Durban"):
        z = y[(city == c) & y.notna()]
        l = y[(city == c) & y.notna() & (d.date >= "2023")]
        print(f"   {c:13s} n={len(z):4d} points above forecast {z.mean():+.2f} (s.e. {z.std() / len(z) ** .5:.2f}); 2023 on: {l.mean():+.2f} on {len(l)}")
    z = y[~city.isin(["Pretoria", "Johannesburg", "Bloemfontein", "Cape Town", "Durban"]) & y.notna()]
    print(f"   elsewhere     n={len(z):4d} points above forecast {z.mean():+.2f}")
    sa = city.isin(["Pretoria", "Johannesburg", "Bloemfontein", "Cape Town", "Durban"]).to_numpy(float)
    high = np.array([p.alt / 1000 if p else np.nan for p in d.site])
    yr, dd, Y = d.date.str[:4].astype(int).to_numpy(), d.date.to_numpy(), y.to_numpy()
    sr = (d.competition == "Super Rugby").to_numpy(float)
    ok = np.isfinite(Y) & np.isfinite(high)
    for label, a, b in (("ground altitude vs competition level", [sr], [sr, high]), ("South Africa vs competition level", [sr], [sr, sa]), ("ground altitude ON TOP of South Africa", [sr, sa], [sr, sa, high])):
        A, B = np.column_stack(a)[ok], np.column_stack(b)[ok]
        ys = [q for q in np.unique(yr[ok]) if (yr[ok] < q).sum() >= 300]
        o = np.concatenate([np.flatnonzero(yr[ok] == q) for q in ys])
        p, q2 = (np.concatenate([V.fitted(Z, Y[ok], yr[ok], q)[0] for q in ys]) for Z in (A, B))
        f = (Y[ok][o] - q2) ** 2 - (Y[ok][o] - p) ** 2
        h = yr[ok][o]
        print(f"   {label:40s} {'%+.3f (%+.3f, %+.3f) p=%.4f' % V.boot(f, dd[ok][o])} halves {f[h <= 2022].mean():+.2f}/{f[h >= 2023].mean():+.2f}")


def poisson_1x2(lh, la, g=12):
    from scipy.stats import poisson
    k = np.arange(g + 1)
    a, b = poisson.pmf(k[None], np.clip(lh, .1, 8)[:, None]), poisson.pmf(k[None], np.clip(la, .1, 8)[:, None])
    j = a[:, :, None] * b[:, None, :]
    i = k[:, None] - k[None]
    return np.c_[(j * (i > 0)).sum((1, 2)), (j * (i == 0)).sum((1, 2)), (j * (i < 0)).sum((1, 2))]


def soccer():
    for name, comp, cc in (("Bolivia", "Soccer/Bolivia Division Profesional", "BO"), ("Ecuador", "Soccer/Ecuador top tier", "EC"), ("Peru", "Soccer/Peru top tier", "PE"), ("Colombia", "Soccer/Colombia Primera A", "CO")):
        d = V.soccer(comp, cc)
        g, m, x = V.SOCCER["d"]
        L, rest = V.loads(d)
        yr, r = d.date.str[:4].astype(int).to_numpy(), np.clip(rest, 0, 10)
        y = d.margin.to_numpy(float) - d.m.to_numpy(float)
        # rival: each home team's own average residual at home and each away team's own away, learned from earlier dates only, shrunk by 20 games
        own, s, n = np.zeros((len(d), 2)), {}, {}
        for i in range(len(d)):
            for q, t in enumerate((("H", d.home[i]), ("A", d.away[i]))):
                own[i, q] = s.get(t, 0.0) / (n.get(t, 0) + 20)
            if np.isfinite(y[i]):
                for t in (("H", d.home[i]), ("A", d.away[i])):
                    s[t], n[t] = s.get(t, 0.0) + y[i], n.get(t, 0) + 1
        ok = np.isfinite(y) & np.isfinite(L).all((1, 2))
        C = np.c_[r[:, 1] - r[:, 0], (r[:, 1] <= 1).astype(float) - (r[:, 0] <= 1)][ok]
        alt = [T.NAMES.index(c) for c in ("climb", "climb_recent", "drop")]
        A, O = (L[ok, 1] - L[ok, 0])[:, alt], own[ok]
        Y, YR, D = y[ok], yr[ok], d.date.to_numpy()[ok]
        ys = [q for q in np.unique(YR) if (YR < q).sum() >= 300]
        o = np.concatenate([np.flatnonzero(YR == q) for q in ys])
        run = lambda Z: np.concatenate([V.fitted(Z, Y, YR, q)[0] for q in ys])
        ctl, a, w, both = run(C), run(np.c_[C, A]), run(np.c_[C, O]), run(np.c_[C, O, A])
        e = lambda z: (Y[o] - z) ** 2
        print(f"\n{name}: n={len(o)}  altitude only vs control {'%+.4f (%+.4f, %+.4f) p=%.4f' % V.boot(e(a) - e(ctl), D[o])}")
        print(f"   team's own home record vs control {'%+.4f (%+.4f, %+.4f) p=%.4f' % V.boot(e(w) - e(ctl), D[o])}")
        print(f"   altitude ON TOP of team's own record {'%+.4f (%+.4f, %+.4f) p=%.4f' % V.boot(e(both) - e(w), D[o])}  halves {(e(both) - e(w))[YR[o] <= 2022].mean():+.4f}/{(e(both) - e(w))[YR[o] >= 2023].mean():+.4f}")
        tot, mar = d.t.to_numpy(float)[ok][o], d.m.to_numpy(float)[ok][o]
        fin = np.isfinite(tot)
        res = np.where(d.margin.to_numpy()[ok][o] > 0, 0, np.where(d.margin.to_numpy()[ok][o] == 0, 1, 2))
        ll = lambda z: -np.log(np.clip(poisson_1x2((tot + mar + z)[fin] / 2, (tot - mar - z)[fin] / 2), 1e-6, 1)[np.arange(fin.sum()), res[fin]])
        l0, l1, l2 = ll(ctl), ll(a), ll(both)
        print(f"   win/draw/loss log loss: control {l0.mean():.4f}, altitude {l1.mean():.4f}: {'%+.4f (%+.4f, %+.4f) p=%.4f' % V.boot(l1 - l0, D[o][fin])}; with own record too {l2.mean():.4f}")
        up = A[o][:, 0] > 1000
        k = fin & (A[o][:, 0] > 1500)
        if k.sum() > 50:
            p0, p1 = poisson_1x2((tot + mar + ctl)[k] / 2, (tot - mar - ctl)[k] / 2)[:, 0], poisson_1x2((tot + mar + a)[k] / 2, (tot - mar - a)[k] / 2)[:, 0]
            print(f"   away side climbing over 1,500 m: {k.sum()} games, home won {np.mean(res[k] == 0):.1%}; control said {p0.mean():.1%}, with altitude {p1.mean():.1%}; goals {np.mean((a - ctl)[k]):+.2f}")


if __name__ == "__main__":
    {"parts": parts, "union": union, "union_rival": union_rival, "soccer": soccer}[sys.argv[1]]()
