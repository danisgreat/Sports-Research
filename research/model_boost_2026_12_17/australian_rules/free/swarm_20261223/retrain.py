"""Full retrain of the no-odds Australian rules model, 23 Dec 2026 ("Round two" of plan_20261223.md). No price is read.
    python retrain.py walk score     # the yearly refits of 2008-2026 with and without derived stats, results/retrain.csv     (about 15 minutes)
    python retrain.py final          # free/params/model_cutoff_20261222.json and data/australian_rules/final_training       (about 1 minute)
    python retrain.py verify         # refits from final_training alone and prints the largest difference from the shipped file
Training cutoff set by the owner: 22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00Z."""
import inspect
import json
import math
import os
import shutil
import sys
from datetime import date

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carryover as C  # noqa: E402

V, M = C.V, C.M
V.FOLDS = V.PRIV + "/folds"
FT = C.SW + "/data/australian_rules/final_training"
AS_OF = "2026-12-22"                                    # games dated before it: over by 2026-12-21T13:00Z
CUTOFF = dict(aedt="22 December 2026, 12:00 AM AEDT", utc="2026-12-21T13:00Z")
GROUPS = {"D1": ["form_m", "form_t", "sos"], "D2": ["edge", "split"], "D3": ["short", "bye", "load", "luck"]}


def derived(d, r):
    """D1-D3 per game (home minus away, or a sum for totals), read before the day's games are entered."""
    n = len(d)
    em, et = d.margin.to_numpy(float) - (r["eh"] - r["ea"]), d.total.to_numpy(float) - (r["eh"] + r["ea"])
    X = pd.DataFrame(0.0, index=d.index, columns=sum(GROUPS.values(), []))
    H, edge, pend, cur, out = {}, {}, [], None, {c: np.zeros(n) for c in X}
    rows = list(zip(d.comp, d.home, d.away, d.day, d.margin, r["rdiff"]))
    neutral = (d.home_state != d.venue_state).to_numpy()

    def read(k, day):
        h = H.get(k)
        if h is None:
            return [0.0] * 8
        w = 0.5 ** ((day - h["last"]) / 730)
        gap = day - h["last"]
        return [h["fm"] / (h["fw"] + 1), h["ft"] / (h["fw"] + 1), float(np.mean(h["opp"])), h["hs"] * w / (h["hn"] * w + 8) - h["as"] * w / (h["an"] * w + 8), float(gap <= 6), float(12 <= gap <= 40),
                float(sum(day - q <= 21 for q in h["days"])), sum(h["luck"])]
    strength = {}
    for i in range(n + 1):
        if i == n or rows[i][3] != cur:
            for j in pend:
                c, h, a, dy, m, rd = rows[j]
                if not neutral[j]:
                    f, e = 0.5 ** (1 / 200), edge.get(c, (0.0, 0.0))
                    edge[c] = (e[0] * f + em[j], e[1] * f + 1)
                sd = 36.0 if c == "AFL" else 24.0
                for k, s, o in (((c, h), 1, (c, a)), ((c, a), -1, (c, h))):
                    x = H.setdefault(k, dict(fm=0.0, ft=0.0, fw=0.0, opp=[], hs=0.0, hn=0.0, an=0.0, last=dy, days=[], luck=[], **{"as": 0.0}))
                    w, z = 0.5 ** ((dy - x["last"]) / 730), 0.5 ** (1 / 3)
                    for q in ("hs", "hn", "as", "an"):
                        x[q] *= w
                    x["fm"], x["ft"], x["fw"] = x["fm"] * z + s * em[j], x["ft"] * z + et[j], x["fw"] * z + 1
                    x["hs" if s == 1 else "as"] += s * em[j]
                    x["hn" if s == 1 else "an"] += 1
                    x["opp"] = (x["opp"] + [strength[j][1 if s == 1 else 0]])[-10:]
                    x["luck"] = (x["luck"] + [(np.sign(s * m) + 1) / 2 - 0.5 * (1 + math.erf(s * m / sd / 2 ** 0.5))])[-10:]
                    x["days"], x["last"] = (x["days"] + [dy])[-6:], dy
            pend = []
            if i == n:
                break
            cur = rows[i][3]
        c, h, a, dy, m, rd = rows[i]
        u, v = read((c, h), dy), read((c, a), dy)
        strength[i] = (r["str_h"][i], r["str_a"][i])
        e = edge.get(c, (0.0, 0.0))
        for name, val in zip(out, (u[0] - v[0], u[1] + v[1], u[2] - v[2], 0.0 if neutral[i] else e[0] / (e[1] + 50), 0.0 if neutral[i] else u[3] + v[3], u[4] - v[4], u[5] - v[5], u[6] - v[6], u[7] - v[7])):
            out[name][i] = val
        pend.append(i)
    return pd.DataFrame(out, index=d.index)


def ratings(d, p):
    """The served ratings and design matrix, plus each side's own strength before the game (rate() returns only the difference, so its source gets one more line that records both)."""
    r, X = V.features(d, None, p)
    src, mark = inspect.getsource(M.rate), "        rdiff[i] = "
    assert src.count(mark) == 1
    space = dict(vars(M), KEEP=[])
    exec(src.replace(mark, "        KEEP.append((A[ths] + D[ths], A[tas] + D[tas]))\n" + mark), space)  # noqa: S102
    q = space["rate"](d, p)
    s = np.array(space["KEEP"])
    assert np.array_equal(q["eh"], r["eh"]) and np.allclose((s[:, 0] - s[:, 1]) * r["L"] / 90, r["rdiff"])
    return dict(r, str_h=s[:, 0], str_a=s[:, 1]), X


def walk():
    d, _ = V.load()
    p = V.params()
    assert int(d.known.max()) <= date.fromisoformat(AS_OF).toordinal()
    r, X = ratings(d, p)
    L = pd.Series(r["L"] / d.lenf.to_numpy())
    same = L.groupby([d.comp, d.day]).agg(lambda s: s.max() - s.min())
    print("league level moves inside one day of games (points a side): largest %.3f, mean %.4f" % (same.max(), same.mean()))
    D = derived(d, r)
    imp = json.load(open(C.SPORT + "/improve_model/params/improve_params.json", encoding="utf8"))["score"]
    n = M.rate(d, dict(p, **imp["aflw_params"]))
    swap = np.where(d.comp.eq("AFLW"), imp["aflw_swap_weight"] * ((n["eh"] - n["ea"]) - (r["eh"] - r["ea"])), 0.0)       # the AFLW-tuned rating, as served
    fold = pd.read_csv(V.FOLDS + "/walk_predictions.csv.gz")
    out = {}
    core = list(V.CORE)
    for a, cols in {"R": [], **GROUPS}.items():
        V.CORE = core + cols
        mu = V.combine(V.walk_boost(d, X.join(D[cols]) if cols else X, variants=("rating", "ridge_core", "gbm"), log=lambda s: None))
        if a == "R":
            k = fold.merge(pd.DataFrame(dict(comp=d.comp, date=d.date.astype(str), home=d.home, away=d.away, m=mu[:, 0], t=mu[:, 1])), on=["comp", "date", "home", "away"])
            k = k[np.isfinite(k.boost_m)]
            print("walk refitted from the table against the walk stored with the release, largest gap in points: margin %.2g, total %.2g over %d games of %d" % ((k.boost_m - k.m).abs().max(), (k.boost_t - k.t).abs().max(), len(k), np.isfinite(fold.boost_m).sum()))
            s = d[["comp", "home", "away"]].assign(date=d.date.astype(str)).merge(fold[["comp", "date", "home", "away", "boost_m", "boost_t"]], on=["comp", "date", "home", "away"], how="left")
            out["S_m"], out["S_t"] = s.boost_m.to_numpy(float) + swap, s.boost_t.to_numpy(float)
        out[a + "_m"], out[a + "_t"] = mu[:, 0] + swap, mu[:, 1]
        print("walk", a, flush=True)
    V.CORE = core
    pd.DataFrame(out).to_parquet(C.WORK + "/retrain_means.parquet", index=False)
    D.groupby(d.comp).describe().T.to_csv(C.WORK + "/derived_describe.csv")


def score():
    d, _ = V.load()
    x = pd.read_parquet(C.WORK + "/retrain_means.parquet")
    use = (d.year >= 2016).to_numpy() & np.isfinite(x.S_m) & np.isfinite(x.R_m)
    b = x[["R_m", "R_t"]].to_numpy()
    lines = np.column_stack([np.floor(b[:, :1]) + C.OFF, np.floor(b[:, 1:]) + C.OFF])
    m, t = d.margin.to_numpy(float), d.total.to_numpy(float)
    y = np.column_stack([m[:, None] > lines[:, :5], t[:, None] > lines[:, 5:], m > 0]).astype(float)
    y[m == 0, 10] = np.nan
    LL = {a: C.ll(C.probs(d, x[[a + "_m", a + "_t"]].to_numpy(), lines), y) for a in ("S", "R", *GROUPS)}
    use &= np.isfinite(LL["R"][:, 0])
    comp, dev = d.comp.to_numpy(), d.year.between(2016, 2022).to_numpy()
    rows, ok, take = [], [], []

    def row(test, a, o, where, k, level=95.0, fam="ALL"):
        c = np.ones(11, bool) if fam == "ALL" else C.FAM == fam
        e, lo, hi = C.boot((LL[a] - LL[o])[np.ix_(k, c)], level)
        rows.append(dict(test=test, new=a, old=o, where=where, family=fam, games=int(k.sum()), old_loss=round(float(np.nanmean(LL[o][np.ix_(k, c)])), 5), diff=round(e, 5), lo=round(lo, 5), hi=round(hi, 5), level=level))
        return e, lo, hi
    for w in ("all games", "AFL", "AFLW"):
        e, lo, hi = row("R v S, all years (decides)", "R", "S", w, use & ((comp == w) | (w == "all games")))
        ok.append(bool(lo <= 0 and e <= 0.0005))
    print("PLAIN RETRAIN:", "serve" if all(ok) else "keep the served model", ok)
    for g in GROUPS:
        for w in ("AFL", "AFLW"):
            k = use & (comp == w)
            a, z = row("derived v R, 2016-22 (decides)", g, "R", w, k & dev, 99.2), row("derived v R, 2023-26 (decides)", g, "R", w, k & ~dev)
            for f in ("MARGIN", "TOTAL", "WINNER"):
                row("derived v R, all years", g, "R", w, k, fam=f)
            if a[2] < 0 and z[0] <= 0:
                take.append((g, w))
    print("DERIVED GROUPS TAKEN:", take)
    T = pd.DataFrame(rows)
    T.to_csv(C.RES + "/retrain.csv", index=False)
    print(T.to_string())


def gap(a, b):
    if isinstance(b, dict):
        return np.inf if set(a) != set(b) else max((gap(a[k], v) for k, v in b.items()), default=0.0)
    if isinstance(b, (list, tuple)):
        return np.inf if len(a) != len(b) else max((gap(x, y) for x, y in zip(a, b)), default=0.0)
    return abs(a - b) if isinstance(b, (int, float)) and isinstance(a, (int, float)) else 0.0 if a == b else np.inf


def _refit(as_of):
    """The export of validate.py, fitted from the hand-over files alone."""
    import fitting as F
    g = pd.read_csv(FT + "/games.csv.gz")
    g = g[(g.comp == "AFLW") | (g.comp.eq("AFL") & (g.season >= 1985))]            # state leagues have their own fit (state_leagues.py)
    q, p = pd.read_csv(FT + "/out_of_time_forecasts.csv.gz"), json.load(open(FT + "/rating_settings.json"))["best"]
    return g, json.loads(json.dumps(F.fit_all(g, p, as_of, resid=q), default=float))


SHIPPED = C.SPORT + "/free/params/model_cutoff_20261222.json"


def verify():
    a, b = _refit(AS_OF)[1], json.load(open(SHIPPED, encoding="utf8"))
    print("refit from final_training against the shipped file, largest difference:", {k: gap(a[k], b[k]) for k in ("as_of", "params", "comps", "gbm", "residual")})


def final():
    os.makedirs(FT, exist_ok=True)
    src = V.PRIV + "/tables/games.csv"
    t = pd.read_csv(src)
    t["date"] = t.date.astype(str).str[:10]
    assert t.date.max() < AS_OF and not [c for c in t.columns if any(w in c.lower() for w in ("price", "odds", "line", "spread"))], list(t.columns)
    t["source"] = np.where(t.comp.eq("AFL"), "afltables.com", "AFL API (aflapi.afl.com.au)")
    if os.path.exists(FT + "/games.csv.gz"):                                        # the completed table (state_leagues.py table) stays; its AFL and AFLW rows must be these
        b = pd.read_csv(FT + "/games.csv.gz", low_memory=False)
        b = b[b.comp.isin(["AFL", "AFLW"])].reset_index(drop=True)
        assert len(b) == len(t) and all((b[c].fillna("").astype(str) == t[c].fillna("").astype(str)).all() for c in ("comp", "date", "home", "away", "source")) and (b.hs == t.hs).all() and (b.as_ == t.as_).all()
    else:
        t.to_csv(FT + "/games.csv.gz", index=False)
    t.iloc[:0].to_csv(FT + "/after_cutoff.csv.gz", index=False)
    f = pd.read_csv(V.FOLDS + "/walk_predictions.csv.gz")
    q = pd.DataFrame(dict(comp=f.comp, mu_m=f.boost_m, mu_t=f.boost_t, margin=f.margin, total=f.total, year=f.year))
    q = q[np.isfinite(q.mu_m) & np.isfinite(q.mu_t) & (q.year >= 2018)]
    q.to_csv(FT + "/out_of_time_forecasts.csv.gz", index=False)
    shutil.copy(C.SPORT + "/params/rating.json", FT + "/rating_settings.json")
    old = json.load(open(C.SPORT + "/params/model_2026_12_15.json", encoding="utf8"))
    again = _refit("2026-12-16")[1]
    e = {k: gap(again[k], old[k]) for k in ("params", "comps", "residual")}
    # a few of the 500 trees split a tie at another value than on the computer of the release, so the trees are compared by what they add to the expected points of the games since 2024
    import fitting as F
    d, _ = V.load()
    k = (d.year >= 2024).to_numpy()
    Z, L = F.gbm_matrix(V.features(d, None, V.params())[1][k].reset_index(drop=True), old["gbm"]["cols"])
    for j, n in enumerate(("margin", "total")):
        e[f"trees, points of {n}"] = float((np.abs(F.hgb_predict(old["gbm"]["models"][j], Z) - F.hgb_predict(again["gbm"]["models"][j], Z)) * L / 3).max())
    print("refit as of the release's date against the release's file, largest difference:", e)
    json.dump(e, open(FT + "/proof_release_refit.json", "w"), indent=1)
    g, x = _refit(AS_OF)
    x["built"] = dict(rows=int(len(g)), last_game={c: str(v) for c, v in g.groupby("comp").date.max().items()}, cutoff=CUTOFF, model="mean(rating, ridge_core, gbm) + ResidualModel", source="data/australian_rules/final_training/games.csv.gz")
    with open(SHIPPED, "w", encoding="utf8", newline="\n") as h:
        json.dump(x, h, separators=(",", ":"))
    print(SHIPPED, os.path.getsize(SHIPPED), "bytes;", len(t), "rows in the table")


if __name__ == "__main__":
    for step in sys.argv[1:]:
        globals()[step]()
