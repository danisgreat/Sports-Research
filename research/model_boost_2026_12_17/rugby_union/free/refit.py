"""Refit of the bookmaker-free rugby union model from the stored results.

    python refit.py                         rebuild the saved states with the settings in params/settings.json and compare them with the shipped files (about 35 seconds)
    python refit.py --tune                  the full retrain: engine settings, ridge strengths, altitude term, ridge, spreads, league factors, key numbers, states (about 11 minutes)
    python refit.py [--tune] --out DIR      the same, and write the new parameter files to DIR
    python refit.py --add rows.csv --out DIR    with new results (columns of params/extra_history.csv.gz)

NEW RESULTS: no source that may be read by a program is known for this sport. Flashscore, ESPN, World Rugby and lnr.fr forbid it or refuse it, so this script never opens
a web page, and it stops when a row of rows.csv names one of them. Rows have to come from you, from a source whose terms allow it, named in source_ref.
Not refitted: the line-up term and the score weights of joint(). Sevens and the leagues of small_leagues.py keep the settings of before 23 December 2026 ("before_23_december");
their ratings and spreads are fitted on the completed table (params/results.csv.gz, table.py). Men's fifteens do not use that table: the refit on it failed its test on 25 December 2026.
Every result must have finished before the cutoff in predict_free.py (22 December 2026, 12:00 AM AEDT = 21 December 2026, 13:00 UTC). No bookmaker number is read."""
import argparse
import datetime as dt
import gzip
import json
import os
import re
import sys
import time

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ.setdefault(_k, "2")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import predict_free as F  # noqa: E402
import small_leagues as Q  # noqa: E402

M, YEAR = F.M, 2026
CLOSED = r"flashscore|fs_event|livesport|espn|world\.rugby|lnr\.fr|suntory"
TUNED = ("R", "q", "q_break", "shrink_break", "P0", "new_att", "new_def", "k_mu", "k_home", "k_th", "th_shrink")


def table(old=False):
    """The results the ratings learn from, as model.py wants them."""
    h = F._results(F.STATE_DAY + 1, old).sort_values(["day", "source_ref"], kind="stable")
    for c in ("tries_home", "tries_away", "pens_home", "pens_away", "home_score", "away_score", "neutral"):
        h[c] = pd.to_numeric(h[c], errors="coerce")
    h["margin"], h["total"] = h.home_score - h.away_score, h.home_score + h.away_score
    return h.reset_index(drop=True)


def tune(d, which, p0, tries=260):
    """Engine settings with the smallest squared error of the ratings-only forecast on fifteen-a-side games since 2009; the search starts at `p0`."""
    from scipy.optimize import minimize
    y, k = d.date.str[:4].astype(int), None
    k = ((y >= 2009) & (d.lane == "15s")).to_numpy()
    want = d.margin.to_numpy(float) if which == "margin" else d.total.to_numpy(float)
    unit = ("shrink_break", "th_shrink")
    sign = lambda n: -1 if n == "new_att" else 1  # noqa: E731

    def to(p):
        c = {n: min(max(p[n], 0.02), 0.995) for n in unit}
        return np.array([np.log(c[n] / (1 - c[n])) if n in unit else np.log(max(sign(n) * p[n], 0.05 if n == "q_break" else 1e-4)) for n in TUNED])

    def back(v):
        return {**p0, **{n: float(1 / (1 + np.exp(-a))) if n in unit else float(sign(n) * np.exp(np.clip(a, -12, 8))) for n, a in zip(TUNED, v)}}

    def loss(p):
        o = M.run_ratings(d, M.Params(**p))
        s = float(((want - (o[:, 0] - o[:, 1] if which == "margin" else o[:, 0] + o[:, 1]))[k] ** 2).mean())
        return s if np.isfinite(s) else 1e9

    x0, first = to(p0), loss(p0)
    simplex = np.vstack([x0] + [x0 + np.eye(len(TUNED))[i] * (0.25 if i % 2 else -0.25) for i in range(len(TUNED))])
    z = minimize(lambda v: loss(back(v)), x0, method="Nelder-Mead", options=dict(maxfev=tries, initial_simplex=simplex, adaptive=True, xatol=1e-3, fatol=1e-4))
    print(f"{which}: squared error {first:.3f} -> {z.fun:.3f}", flush=True)
    return back(z.x) if z.fun < first else p0


def walk(d, P, X, years):
    """Forecasts of every game from the 1 January refits; X: feature_blocks."""
    y, known, lane = d.date.str[:4].astype(int).to_numpy(), d.day.to_numpy() + 1, d.lane.eq("15s").to_numpy()
    m, t = d.margin.to_numpy(float), d.total.to_numpy(float)
    pm, pt = X[2].copy(), X[3].copy()
    for yr in years:
        tr, te = lane & (known <= dt.date(yr, 1, 1).toordinal()) & (y >= P["train_from"]), lane & (y == yr)
        if tr.sum() >= 1000 and te.any():
            pm[te] = M.ridge_apply(M.ridge_fit(X[0][tr], m[tr], P["alpha_m"]), X[0][te])
            pt[te] = M.ridge_apply(M.ridge_fit(X[1][tr], t[tr], P["alpha_t"]), X[1][te])
    return pm, pt


def altitude(d, pt):
    """{year: points of total per 1,000 m and the level of three competitions}, from the walk-forward errors of earlier years."""
    from ml.boost import travel
    ac, site = F._par()["altitude_competitions"], {}
    alt = np.zeros(len(d))
    for i in np.flatnonzero(d.competition.isin(ac).to_numpy() & (d.neutral.to_numpy() == 0)):
        h = d.home.iat[i]
        s = site.setdefault(h, travel.find("Rugby Union", "team", h))
        alt[i] = s.alt / 1000 if s is not None else 0.0
    A = np.column_stack([alt] + [(d.competition == c).to_numpy(float) for c in ac])
    y, k, r = d.date.str[:4].astype(int).to_numpy(), d.competition.isin(ac).to_numpy(), d.total.to_numpy(float) - pt
    out = {}
    for yr in range(2012, YEAR + 2):
        z = k & (y >= 2010) & (y < yr)
        out[str(yr)] = [round(float(v), 4) for v in np.linalg.solve(A[z].T @ A[z] + np.diag([0.5, 20, 20, 20]), A[z].T @ r[z])]
    return out


def fit(d, start, retune):
    """(settings, altitude by year, P, S) of the fifteen-a-side model."""
    from ml.sport_models import engine
    import baseline
    P = json.loads(json.dumps(start))
    if retune:
        P["engines"] = {e: tune(d, e, F.settings(True)["engines"][e]) for e in ("margin", "total")}
    x, _, _ = engine.design("rugby_union", baseline.frame(d), baseline.FIELDS)
    X = M.feature_blocks(d, *(M.run_ratings(d, M.Params(**P["engines"][e])) for e in ("margin", "total")), x, P["comps"])
    y, lane = d.date.str[:4].astype(int).to_numpy(), d.lane.eq("15s").to_numpy()
    k = lane & (y >= 2010)
    if retune:
        for name, i, tries, want in (("alpha_m", 0, (20, 50, 100, 200, 400, 800), d.margin), ("alpha_t", 1, (50, 200, 400, 800, 1600, 3200), d.total)):
            err = [float(((want.to_numpy(float) - walk(d, dict(P, **{name: a}), X, range(2010, YEAR + 1))[i])[k] ** 2).mean()) for a in tries]
            P[name] = float(tries[int(np.argmin(err))])
            print(name, P[name], dict(zip(tries, np.round(err, 3).tolist())), flush=True)
    pm, pt = walk(d, P, X, range(2010, YEAR + 1))
    alt = altitude(d, pt)
    before = sys.path[:]
    P1, S = F._refit(d, P, dt.date.fromordinal(F.STATE_DAY).isoformat(), pm_wf=pm, pt_wf=pt)
    sys.path[:] = before
    return P, alt, P1, S


def sevens():
    """(P, S) of men's and women's sevens after every stored game."""
    return F._sevens(F.STATE_DAY + 1)


def small():
    """Ratings and spread of the leagues in small_leagues.py after their last stored game."""
    p, h = Q.params(), Q.history()
    main = F._part("base", F.STATE_DAY + 1)
    return Q.fit(h[h.day <= F.STATE_DAY].reset_index(drop=True), main, M, F.settings(True), p["starts"], p["variant"])


def plain(o):
    return o.item() if isinstance(o, np.generic) else o.tolist() if isinstance(o, np.ndarray) else F.B._jsonable(o)


def gaps(u, v, path=""):
    """Absolute difference of every pair of numbers, and what only one side has."""
    if isinstance(u, dict) and isinstance(v, dict):
        return [(float("inf"), f"{path}/{k} on one side only") for k in sorted(set(u) ^ set(v), key=str)] + [x for k in set(u) & set(v) for x in gaps(u[k], v[k], f"{path}/{k}")]
    if isinstance(u, list) and isinstance(v, list) and len(u) == len(v):
        return [x for i, (r, s) in enumerate(zip(u, v)) for x in gaps(r, s, f"{path}[{i}]")]
    if isinstance(u, (int, float)) and isinstance(v, (int, float)):
        return [(abs(u - v), path)]
    return [] if u == v else [(float("inf"), f"{path}: {str(u)[:40]} / {str(v)[:40]}")]


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--tune", action="store_true")
    a.add_argument("--add")
    a.add_argument("--out")
    a = a.parse_args()
    t0 = time.time()
    print("No source of new rugby union results that may be read by a program is known; nothing is fetched. Rows with --add have to come from you.", flush=True)
    out = {}
    if a.add:
        f = os.path.join(F.HERE, "params", "extra_history.csv.gz")
        old = pd.read_csv(f, dtype=str, keep_default_na=False)
        new = pd.read_csv(a.add, dtype=str, keep_default_na=False)[list(old.columns)]
        bad = new[new.source_ref.str.contains(CLOSED, flags=re.I) | (new.source_ref.str.strip() == "")]
        if len(bad):
            sys.exit(f"stopped: {len(bad)} rows name no source or one whose terms forbid this use, for example {bad.source_ref.iloc[0]!r}")
        if (new.date > dt.date.fromordinal(F.STATE_DAY).isoformat()).any():
            sys.exit("stopped: rows after the training cutoff; move the cutoff in predict_free.py first")
        h = F._results()
        have = set(zip(h.date, h.home, h.away))
        new = new[[k not in have for k in zip(new.date, new.home, new.away)]]
        print(len(new), "rows added", new.date.min(), new.date.max())
        x = pd.concat([old, new], ignore_index=True)
        out["extra_history.csv.gz"] = x.to_csv(index=False, lineterminator="\n").encode("utf8")
        os.makedirs(a.out, exist_ok=True)
        with gzip.GzipFile(os.path.join(a.out, "extra_history.csv.gz"), "wb", mtime=0) as g:
            g.write(out["extra_history.csv.gz"])
        x = pd.read_csv(os.path.join(a.out, "extra_history.csv.gz"), dtype={"home_key": str, "away_key": str}, keep_default_na=False, na_values=[""])
        for c in ("home_key", "away_key"):
            x[c] = x[c].str.replace(r"\.0$", "", regex=True)
        F._C["results", False] = F._corrected(pd.concat([F.B._history(), x], ignore_index=True))
    sys.path[:0] = [F.SPORT, F.ROOT]
    d = table()
    print(len(d), "results,", d.date.min(), "to", d.date.max(), flush=True)
    start, alt, P, S = fit(d, F.settings(), a.tune)
    dump = lambda o: json.dumps(o, separators=(",", ":"), default=plain)  # noqa: E731
    now = {"state.json.gz": dump(dict(P=P, S=S)), "state_sevens.json.gz": dump(dict(zip("PS", sevens()))), "small_state.json.gz": dump(small())}
    par = dict(F._par(), altitude=alt)
    sets = dict(json.load(open(os.path.join(F.HERE, "params", "settings.json"), encoding="utf8")), fifteens=start)
    for name, text in now.items():
        try:
            with gzip.open(os.path.join(F.HERE, "params", name), "rt", encoding="utf8") as f:
                g = sorted(gaps(json.load(f), json.loads(text)), reverse=True)
            print(f"{name}: {sum(x > 1e-9 for x, _ in g)} of {len(g)} numbers differ from the shipped file by more than 1e-9; largest", *(f"{x:.3g} {k}" for x, k in g[:3]), flush=True)
        except FileNotFoundError:
            print(name, "is not in params/ yet")
    print("altitude, largest difference:", max(x for x, _ in gaps(F._par()["altitude"], alt)))
    if a.out:
        os.makedirs(a.out, exist_ok=True)
        for name, text in now.items():
            with gzip.GzipFile(os.path.join(a.out, name), "wb", mtime=0) as f:
                f.write(text.encode("utf8"))
        for name, o in (("free_params.json", par), ("settings.json", sets)):
            with open(os.path.join(a.out, name), "w", encoding="utf8", newline="\n") as f:
                json.dump(o, f, indent=1, ensure_ascii=False)
    print(round(time.time() - t0), "seconds")


if __name__ == "__main__":
    main()
