"""Winter-league walk-forward of the served free model, diagnostics, and variants W1 (season level) and W2 (shrunk totals) of plan_20261223.md.
    python winter.py prep | diag | variants
Reads the Drive training table (read only); writes work files to data/baseball/work and tables to results/."""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
FREE, SPORT, REPO = HERE.parent, HERE.parents[1], HERE.parents[4]
SW = Path(os.environ.get("SPORTS_WORK", (Path.home() / "sports_swarm_20261223").as_posix()))      # holds data/ and training/
WORK = SW / "data/baseball/work"
for p in (SPORT, REPO / "harness", FREE):
    sys.path.insert(0, str(p))
import data  # noqa: E402

data.PRIVATE = Path(os.environ.get("SPORTS_PRIVATE", SW / "training")) / "model_boost_2026_12_17/baseball"      # the original private table, unpacked by the coordinator
import run_free as R  # noqa: E402

R.OUT = WORK
WORK.mkdir(parents=True, exist_ok=True)
RES = HERE / "results"
LEAGUES = {"Liga Mexicana del Pacifico": "LMP", "Liga Venezuela Beisbol Profesional": "LVBP", "Liga de Beisbol Dominicano": "LIDOM", "Liga de Beisbol Profesional Roberto Clemente": "LBPRC",
           "Australian Baseball League": "ABL"}


def base():
    """Games, base run means (step B4), base probabilities at the judged lines."""
    f = WORK / "winter_base.npz"
    d = pd.read_parquet(WORK / "bb_games.parquet")
    d = d.loc[d.date.astype(str).str[:10] <= R.LAST].reset_index(drop=True)
    G = np.array([R.group(c) for c in d.comp])
    rows = (d.season.between(2014, 2026) & d.comp.isin(LEAGUES)).to_numpy()
    if not f.exists():
        lh, la = d.lam_h.to_numpy(float), d.lam_a.to_numpy(float)
        Z, r, _ = R.resid_states(d, lh, la)
        x, y, _ = R.stage2(d, lh, la, Z, r, scope=("winter",))
        T0, D0 = R.price(d, lh, la, rows, tag="W_raw")
        T, D = R.price(d, x, y, rows, tag="W_b4")
        Lt = R.lines_of(T, D, rows)
        po, pm, ph = R.probs(T, D, Lt)
        qo, qm, qh = R.probs(T0, D0, Lt)
        np.savez_compressed(f, lh=x, la=y, Lt=Lt, po=po, pm=pm, ph=ph, qo=qo, qm=qm, qh=qh)
    z = np.load(f)
    return d, G, rows, z


def flat(d, P, B, Lt, k):
    """(probability, outcome) matrices (n, 10): 5 totals, 4 run lines (nan where the base is outside 15-85%), winner."""
    tot, mar = d.total.to_numpy(float)[k], d.margin.to_numpy(float)[k]
    y = np.column_stack([tot[:, None] > Lt[k] + 0.5, mar[:, None] > np.array([2.5, 1.5, -1.5, -2.5]), mar > 0]).astype(float)
    b = np.column_stack([B[0][k], B[1][k], B[2][k]])
    y[:, 5:9][(b[:, 5:9] <= 0.15) | (b[:, 5:9] >= 0.85)] = np.nan
    y[mar == 0, 9] = np.nan
    return np.clip(np.column_stack([P[0][k], P[1][k], P[2][k]]), 1e-4, 1 - 1e-4), y


def ll(p, y):
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def slope(p, y):
    k = np.isfinite(y)
    x, o, b = np.log(p[k] / (1 - p[k])), y[k], np.array([0.0, 1.0])
    A = np.column_stack([np.ones(len(x)), x])
    for _ in range(25):
        q = 1 / (1 + np.exp(-A @ b))
        s = np.linalg.solve(A.T @ (A * (q * (1 - q))[:, None]) + 1e-9 * np.eye(2), A.T @ (o - q))
        b += s
    return b[1]


def slope_ci(p, y, n=300):
    r = np.random.default_rng(0)
    v = [slope(p[i], y[i]) for i in (r.integers(0, len(p), len(p)) for _ in range(n))]
    return np.percentile(v, [2.5, 97.5])


def boot(diff, level, n=4000):
    s, c = np.nansum(diff, 1), np.isfinite(diff).sum(1)
    r, v = np.random.default_rng(0), np.empty(n)
    for a in range(0, n, 200):
        i = r.integers(0, len(s), (200, len(s)))
        v[a:a + 200] = s[i].sum(1) / c[i].sum(1)
    q = (100 - level) / 2
    return s.sum() / c.sum(), *np.percentile(v, [q, 100 - q])


def exp_total(d, lh, la):
    """Expected runs with the innings actually batted taken out: regulation mean times scheduled innings, plus the usual extra-innings share."""
    return (lh + la) * d.sched_inn.to_numpy(float) / 9


def season_day(d):
    first = d.groupby(["comp", "season"]).day.transform("min")
    return (d.day - first).to_numpy()


def diag():
    d, G, rows, z = base()
    B = (z["po"], z["pm"], z["ph"])
    sd, po, out = season_day(d), d.stage.ne("REG").to_numpy(), []
    y9 = d[["yh", "ya"]].sum(axis=1).to_numpy(float) - (z["lh"] * d.exp_h.to_numpy() + z["la"] * d.exp_a.to_numpy())      # level miss in regulation runs, for the innings batted
    seg = [("all winter five", np.ones(len(d), bool))] + [(v, d.comp.eq(k).to_numpy()) for k, v in LEAGUES.items()]
    seg += [("first 3 weeks", (sd < 21) & ~po), ("later regular season", (sd >= 21) & ~po), ("play-offs", po)]
    for name, s in seg:
        for per, k0 in (("2016-2022", d.season.between(2016, 2022)), ("2023-2025", d.season.between(2023, 2025)), ("this season to 15 Dec 2026", d.season.eq(2026))):
            k = np.where(rows & s & k0.to_numpy() & np.isfinite(B[2]))[0]
            if len(k) < 20:
                continue
            p, y = flat(d, B, B, z["Lt"], k)
            a, b = p[:, :5], y[:, :5]
            lo, hi = slope_ci(a, b)
            e = y9[k]
            out.append(dict(segment=name, period=per, games=len(k), total_logloss=round(np.nanmean(ll(a, b)), 4), total_slope=round(slope(a, b), 2), lo=round(lo, 2), hi=round(hi, 2),
                            runs_miss=round(e.mean(), 2), runs_miss_se=round(e.std() / np.sqrt(len(k)), 2), over_expected=round(a.mean(), 3), over_actual=round(b.mean(), 3),
                            runline_slope=round(slope(p[:, 5:9], y[:, 5:9]), 2), winner_slope=round(slope(p[:, 9:], y[:, 9:]), 2)))
    T = pd.DataFrame(out)
    T.to_csv(RES / "winter_diagnostics.csv", index=False)
    print(T.to_string())
    # chance of a slope of 0.78 or less on 99 games when the truth is 1: games drawn from the later seasons, outcomes as they fell are not used
    k = np.where(rows & d.season.ge(2023).to_numpy() & np.isfinite(B[2]))[0]
    p, _ = flat(d, B, B, z["Lt"], k)
    r, v = np.random.default_rng(1), []
    for _ in range(4000):
        q = p[r.integers(0, len(p), 99), :5]
        v.append(slope(q, (r.random((99, 1)) < q).astype(float)))          # one draw per game: its five totals move together
    print("99 games, true slope 1: 95% range of the measured slope", np.percentile(v, [2.5, 97.5]).round(2), "| share at or below 0.78:", round(float(np.mean(np.array(v) <= 0.78)), 3))


def season_level(d, lh, la, k):
    """This season's mean relative miss of each league before the game day, shrunk by k games."""
    ex = d[["exp_h", "exp_a"]].to_numpy()
    r = ((d.yh.to_numpy(float) + d.ya.to_numpy(float)) / (lh * ex[:, 0] + la * ex[:, 1]) - 1)
    out = np.zeros(len(d))
    for _, g in d.groupby(["comp", "season"]).groups.items():
        i = np.asarray(g)
        i = i[np.argsort(d.day.to_numpy()[i], kind="stable")]
        dy, x = d.day.to_numpy()[i], np.where(np.isfinite(r[i]), np.clip(r[i], -1, 2), 0)
        c, first = np.r_[0, np.cumsum(x)], np.searchsorted(dy, dy, "left")
        out[i] = c[first] / (first + k)
    return out, r


def variants():
    d, G, rows, z = base()
    B, Lt = (z["po"], z["pm"], z["ph"]), z["Lt"]
    lh, la, sea = z["lh"], z["la"], d.season.to_numpy()
    use = d.comp.isin(LEAGUES).to_numpy() & np.isfinite(lh)
    new, fits = {}, []
    # W1
    f = np.ones(len(d))
    S = {k: season_level(d, lh, la, k) for k in (50, 150, 400)}
    r = S[50][1]
    fitb = lambda x, t: float((x[t] * r[t]).sum() / ((x[t] ** 2).sum() + 1e-9))  # noqa: E731
    for Y in range(2014, 2027):
        tr = use & (sea < Y) & (sea >= Y - 8) & np.isfinite(r)
        err = {k: ((r[tr] - fitb(S[k][0], tr) * S[k][0][tr]) ** 2).mean() for k in S}
        k = min(err, key=err.get)
        b = float(np.clip(fitb(S[k][0], tr), 0, 1.5))
        te = use & (sea == Y)
        f[te] = 1 + np.clip(b * S[k][0][te], -0.25, 0.25)
        fits.append(dict(variant="W1", season=Y, k=k, value=round(b, 3)))
    new["W1 level"] = (lh * f, la * f)
    # W2: pull the total towards the league's running average of the base means (last 200 games), margin kept
    tot = lh + la
    avg = np.full(len(d), np.nan)
    for _, g in d[use].groupby("comp").groups.items():
        i = np.asarray(g)
        i = i[np.argsort(d.day.to_numpy()[i], kind="stable")]
        dy = d.day.to_numpy()[i]
        c = np.r_[0, np.cumsum(tot[i])]
        e = np.searchsorted(dy, dy, "left")
        s = np.maximum(e - 200, 0)
        with np.errstate(invalid="ignore", divide="ignore"):
            avg[i] = np.where(e - s >= 30, (c[e] - c[s]) / (e - s), tot[i])
    act = (d.yh.to_numpy(float) + d.ya.to_numpy(float)) / (lh * d.exp_h.to_numpy() + la * d.exp_a.to_numpy()) * tot      # runs scaled to nine full innings
    t2 = tot.copy()
    for Y in range(2014, 2027):
        tr = use & (sea < Y) & (sea >= Y - 8) & np.isfinite(avg) & np.isfinite(act)
        x, y = (tot - avg)[tr], (act - avg)[tr]
        s = float(np.clip(np.polyfit(x, y, 1)[0], 0, 1.5))
        te = use & (sea == Y) & np.isfinite(avg)
        t2[te] = avg[te] + s * (tot - avg)[te]
        fits.append(dict(variant="W2", season=Y, k=200, value=round(s, 3)))
    g = np.clip(t2 / tot, 0.7, 1.4)
    m = lh - la
    nh, na = (tot * g + m) / 2, (tot * g - m) / 2
    new["W2 shrink"] = (np.maximum(nh, 0.8), np.maximum(na, 0.8))
    out = []
    for name, (h, a) in new.items():
        # the score table of the season is the base's own (tag W_b4), looked up at the new means
        T, D = R.price(d, h, a, rows, tag="W_b4")
        P = R.probs(T, D, Lt)
        for per, k0 in (("2016-2022", d.season.between(2016, 2022)), ("2023-15 Dec 2026", d.season.between(2023, 2026))):
            for lg, s in [("all five", np.ones(len(d), bool))] + [(v, d.comp.eq(k).to_numpy()) for k, v in LEAGUES.items()]:
                k = np.where(rows & k0.to_numpy() & s & np.isfinite(B[2]))[0]
                p, y = flat(d, P, B, Lt, k)
                b, _ = flat(d, B, B, Lt, k)
                df = ll(p, y) - ll(b, y)
                for fam, c in (("ALL", slice(0, 10)), ("TOTAL", slice(0, 5)), ("RUN LINE", slice(5, 9)), ("WINNER", slice(9, 10))):
                    if lg != "all five" and fam not in ("ALL", "TOTAL"):
                        continue
                    lv = 97.5 if fam == "ALL" else 95
                    e, lo, hi = boot(df[:, c], lv)
                    out.append(dict(variant=name, period=per, league=lg, family=fam, games=len(k), base=round(np.nanmean(ll(b, y)[:, c]), 5), diff=round(e, 5), lo=round(lo, 5), hi=round(hi, 5), level=lv,
                                    slope_base=round(slope(b[:, c], y[:, c]), 2), slope_new=round(slope(p[:, c], y[:, c]), 2)))
    T = pd.DataFrame(out)
    T.to_csv(RES / "winter_variants.csv", index=False)
    pd.DataFrame(fits).to_csv(RES / "winter_variant_fits.csv", index=False)
    print(T.to_string())
    print(pd.DataFrame(fits).pivot_table(index="season", columns="variant", values="value").to_string())


if __name__ == "__main__":
    os.makedirs(RES, exist_ok=True)
    for w in sys.argv[1:]:
        {"prep": R.prep, "diag": diag, "variants": variants}[w]()
