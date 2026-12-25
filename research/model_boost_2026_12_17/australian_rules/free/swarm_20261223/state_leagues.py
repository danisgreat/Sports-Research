"""State leagues of Australian rules (VFL, SANFL, WAFL): own ratings per league, nothing shared with the AFL. Last section of plan_20261223.md. No price is read.
    python state_leagues.py table    # data/australian_rules/final_training/games.csv.gz: the earlier table plus gap_fill/new_rows.csv.gz
    python state_leagues.py walk     # walk-forward test against the simple baseline, results/state_leagues.csv      (about 1 minute)
    python state_leagues.py final    # free/params/state_leagues_20261222.json, fitted on every game that had finished by 2026-12-21T13:00Z"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import carryover as C  # noqa: E402
import retrain as T  # noqa: E402

V, M = C.V, C.M
import fitting as F  # noqa: E402

SPORT = C.SW + "/data/australian_rules"
OLD = SPORT + "/final_training_before_gap_fill"
OUT = C.SPORT + "/free/params/state_leagues_20261222.json"
MIN = 300
SAME = {("VFL", "Brisbane Lions"): "Brisbane", ("NTFLW", "Nightcliff Tigers"): "Nightcliff"}
STATE = {"SANFL": "SA", "SANFLW": "SA", "WAFL": "WA", "WAFLW": "WA", "TSL": "TAS", "QAFLW": "QLD", "NTFLW": "NT"}


def table():
    old = pd.read_csv(OLD + "/games.csv.gz", low_memory=False)
    n = pd.read_csv(SPORT + "/gap_fill/new_rows.csv.gz", low_memory=False)
    for s in ("home", "away"):
        n[s] = [SAME.get(k, k[1]) for k in zip(n.comp, n[s])]
        n[s + "_state"] = np.where(n[s].eq("Tasmania"), "TAS", n[s + "_state"].fillna(n.comp.map(STATE)))
    assert not set(n.comp) & set(old.comp) and n.date.max() < T.AS_OF and n.source.notna().all()
    assert not n.duplicated(["comp", "date", "home", "away"]).any()
    n["note"] = np.where(n.proof.notna(), n.proof, n.terms_note)
    both = pd.concat([old, n.drop(columns=["read_at_utc", "terms_note", "round2", "proof"])], ignore_index=True)
    both.to_csv(T.FT + "/games.csv.gz", index=False)
    print(both.groupby(["comp", "source"]).size().to_string(), len(both))


def games(comps=None):
    """Rows of the state leagues, ready for the rating. Inside the model only: unknown goals and behinds are taken as the usual share of the score, an unknown ground state as that of the club that plays there."""
    g = pd.read_csv(T.FT + "/games.csv.gz", low_memory=False)
    g = g[g.comp.isin(comps) if comps else ~g.comp.isin(["AFL", "AFLW"])].copy()
    for s in ("h", "a"):
        p = g[{"h": "hs", "a": "as_"}[s]] / 3.6
        k = g[s + "g"].isna() | g[s + "b"].isna()
        g.loc[k, s + "g"], g.loc[k, s + "b"] = 0.53 * p[k], 0.47 * p[k]
    host = g.groupby("venue").home_state.agg(lambda x: x.value_counts().index[0])
    g["venue_state"] = g.venue_state.fillna(g.venue.map(host)).fillna(g.home_state)
    g["venue"] = g.venue.fillna("unknown")
    return g


def walk_means(d, p):
    r, X = V.features(d, None, p)
    first = pd.Series(r["L"] / d.lenf.to_numpy()).groupby([d.comp, d.day]).transform("first").to_numpy() * d.lenf.to_numpy()      # the league level moves after every game: take it as it was before the day's first game
    X["t_rate"], X["L"] = X.t_rate + 2 * (first - r["L"]), first
    Xc, y = X[F.CORE].to_numpy(float), d[["margin", "total"]].to_numpy(float)
    mu, base = np.full((len(d), 2), np.nan), np.full((len(d), 4), np.nan)
    day, yr = d.day.to_numpy(), d.year.to_numpy()
    for c in sorted(set(d.comp)):
        cm = (d.comp == c).to_numpy()
        for Y in sorted(set(yr[cm]))[1:]:
            tr, te = cm & (yr < Y), cm & (yr == Y)
            if tr.sum() < 60:
                continue
            w = 0.5 ** ((pd.Timestamp(Y, 1, 1).toordinal() - day[tr]) / (365.25 * F.HALF_LIFE))
            for j in range(2):
                q = F.ridge(Xc[tr], y[tr, j] - Xc[tr, j], w, F.ALPHA * 4)
                mu[te, j] = Xc[te, j] + F.ridge_pred(q, Xc[te]) / 2                    # mean of the rating and the ridge
                base[te, j], base[te, 2 + j] = y[tr, j].mean(), y[tr, j].std()
    return r, X, mu, base


def walk():
    from scipy.special import ndtr
    g = games()
    n = g.comp.value_counts()
    d = M.prep(g[g.comp.isin(n[n >= MIN].index)])
    _, _, mu, base = walk_means(d, V.params())
    m, t, yr = d.margin.to_numpy(float), d.total.to_numpy(float), d.year.to_numpy()
    lines = np.column_stack([np.floor(base[:, :1]) + C.OFF, np.floor(base[:, 1:2]) + C.OFF])
    y = np.column_stack([m[:, None] > lines[:, :5], t[:, None] > lines[:, 5:], m > 0]).astype(float)
    y[m == 0, 10] = np.nan
    P, B = np.full((len(d), 11), np.nan), np.full((len(d), 11), np.nan)
    ok = np.isfinite(mu).all(1)
    for c in sorted(set(d.comp)):
        cm = (d.comp == c).to_numpy()
        for Y in sorted(set(yr[cm])):
            k, te = cm & ok & (yr < Y), np.where(cm & ok & (yr == Y))[0]
            if k.sum() < 60 or not len(te):
                continue
            rm = M.ResidualModel(mu[k, 0], mu[k, 1], m[k], t[k])
            for i in te:
                a, b = rm.cdf_probs(mu[i:i + 1, 0], mu[i:i + 1, 1], [*lines[i, :5], 0.5, -0.5], lines[i, 5:])
                P[i] = [*a[0, :5], *b[0], a[0, 5] / (a[0, 5] + 1 - a[0, 6])]
            h = [np.append(lines[te, :5], np.zeros((len(te), 1)), 1), lines[te, 5:]]
            q = [1 - ndtr((h[j] - base[te, j][:, None]) / base[te, 2 + j][:, None]) for j in range(2)]
            B[te] = np.column_stack([q[0][:, :5], q[1], q[0][:, 5]])
    P, B = np.clip(P, 1e-5, 1 - 1e-5), np.clip(B, 1e-5, 1 - 1e-5)
    L, L0 = C.ll(P, y), C.ll(B, y)
    rows = []

    def slope(p, z):
        x, b = np.log(p / (1 - p)), np.zeros(2)
        A = np.column_stack([np.ones(len(x)), x])
        for _ in range(30):
            q = 1 / (1 + np.exp(-A @ b))
            b = b + np.linalg.solve(A.T @ (A * (q * (1 - q))[:, None]), A.T @ (z - q))
        return b[1]
    for c in sorted(set(d.comp)):
        k = (d.comp == c).to_numpy() & np.isfinite(P[:, 0])
        for f in ("ALL", "MARGIN", "TOTAL", "WINNER"):
            j = np.ones(11, bool) if f == "ALL" else C.FAM == f
            e, lo, hi = C.boot((L - L0)[np.ix_(k, j)], 95)
            z, p = y[np.ix_(k, j)].ravel(), P[np.ix_(k, j)].ravel()
            u = np.isfinite(z)
            rows.append(dict(comp=c, family=f, games=int(k.sum()), years=f"{yr[k].min()}-{yr[k].max()}", baseline=round(np.nanmean(L0[np.ix_(k, j)]), 4), diff=round(e, 4), lo=round(lo, 4), hi=round(hi, 4),
                             slope=round(slope(p[u], z[u]), 2), mean_p=round(p[u].mean(), 3), rate=round(z[u].mean(), 3)))
    R = pd.DataFrame(rows)
    R.to_csv(C.RES + "/state_leagues.csv", index=False)
    print(R.to_string())
    x = R.set_index(["comp", "family"])
    served = [c for c in sorted(set(d.comp)) if x.loc[(c, "ALL"), "games"] >= MIN and x.loc[(c, "ALL"), "hi"] < 0 and all(0.8 <= x.loc[(c, f), "slope"] <= 1.25 for f in ("MARGIN", "TOTAL"))]
    print("PASS:", served)
    return served


def fit(served):
    """Ratings of every served league at the cutoff, its ridge, and its spread from out-of-time errors."""
    p, d = V.params(), M.prep(games(served))
    r, X, mu, _ = walk_means(d, p)
    ok = np.isfinite(mu).all(1)
    q = pd.DataFrame(dict(comp=d.comp, mu_m=mu[:, 0], mu_t=mu[:, 1], margin=d.margin, total=d.total, year=d.year))[ok]
    x = F.fit_all(games(served), p, T.AS_OF, resid=q, with_gbm=False)
    cut = pd.Timestamp(T.AS_OF).toordinal()
    for c in served:
        k = (d.comp == c).to_numpy()
        w = 0.5 ** ((cut - d.day.to_numpy()[k]) / (365.25 * F.HALF_LIFE))
        Xc = X.loc[k, F.CORE].to_numpy(float)
        x["comps"][c]["ridge"] = [F.ridge(Xc, d.loc[k, v].to_numpy(float) - Xc[:, j], w, F.ALPHA * 4) for j, v in enumerate(("margin", "total"))]
        x["comps"][c]["team_state"] = {t: s for a in ("home", "away") for t, s in zip(d.loc[k, a], d.loc[k, a + "_state"])}
        x["comps"][c]["venue_state"] = dict(zip(d.loc[k, "venue"], d.loc[k, "venue_state"]))
    x["built"] = dict(rows=int(len(d)), last_game={c: str(v) for c, v in d.groupby("comp").date.max().items()}, cutoff=T.CUTOFF, model="mean(rating, ridge) + ResidualModel, one per league", source="data/australian_rules/final_training/games.csv.gz")
    return json.loads(json.dumps(x, default=float))


def final():
    served = walk()
    if served:
        with open(OUT, "w", encoding="utf8", newline="\n") as h:
            json.dump(fit(served), h, separators=(",", ":"))
        print(OUT, Path(OUT).stat().st_size, "bytes")


def verify():
    b = json.load(open(OUT, encoding="utf8"))
    a = fit(sorted(b["comps"]))
    print("state leagues refitted from final_training against the shipped file, largest difference:", {k: T.gap(a[k], b[k]) for k in ("as_of", "params", "comps", "residual")})


if __name__ == "__main__":
    for step in sys.argv[1:]:
        globals()[step]()
