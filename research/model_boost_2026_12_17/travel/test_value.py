"""Does travel load improve each sport's saved walk-forward forecast? Rules: plan.md (fixed before any result).

    python -m research.model_boost_2026_12_17.travel.test_value [COMPETITION ...]   # then: test_value report
"""
import csv
import json
import os
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from ml.boost import travel as T

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT.parents[1]
P = Path(os.path.expanduser("~/sports_private_data/model_boost_2026_12_17"))
LAST = "2026-12-15"
GROUPS = {"distance": T.NAMES[:5], "clock": T.NAMES[5:8], "altitude": T.NAMES[8:], "all": T.NAMES}
ALPHAS = (100.0, 300.0, 1000.0, 3000.0, 10000.0, 30000.0)


def frame(d, site, home, away):
    d = d.reset_index(drop=True)
    d["date"] = pd.to_datetime(d.date).dt.strftime("%Y-%m-%d")
    d["site"], d["bh"], d["ba"] = site, home, away
    return d[d.date <= LAST].sort_values("date", kind="stable").reset_index(drop=True)


def basketball(comp):
    d = pd.read_parquet(P / "basketball/tables/oot_ctx.parquet", columns=["date", "competition", "home", "away", "hs", "as_", "neutral", "gbm_m", "gbm_t", "game_id"])
    d = d[(d.competition == "Basketball/" + comp) & (d.date.astype(str) >= "2009")].reset_index(drop=True)
    d = d.assign(m=d.gbm_m, t=d.gbm_t, margin=d.hs - d.as_, total=d.hs + d.as_)
    if comp.startswith("NCAA"):
        n = pd.read_parquet(P / "basketball/improve_data/tables/ncaa_rest_travel.parquet", columns=["game_id", "site_lat", "site_lon", "site_tz", "site_alt"]).drop_duplicates("game_id")
        d = d.merge(n, on="game_id", how="left")
        base = {}
        for r in csv.DictReader(open(ROOT / "basketball/improve_data/params/ncaa_venues.csv", encoding="utf8")):
            base[r["team"]] = T.Place(float(r["lat"]), float(r["lon"]), float(r["alt"]), f"Etc/GMT{-int(float(r['tz'])):+d}")
        site = [None if np.isnan(a) or np.isnan(z) else T.Place(a, b, h, f"Etc/GMT{-int(z):+d}") for a, b, z, h in zip(d.site_lat, d.site_lon, d.site_tz, d.site_alt)]
        return frame(d, site, d.home.map(base).where(d.home.isin(base), None), d.away.map(base).where(d.away.isin(base), None))
    h = [T.find("Basketball", "team", x) for x in d.home]
    return frame(d, [None if n else p for n, p in zip(d.neutral, h)], h, [T.find("Basketball", "team", x) for x in d.away])


def hockey(comps):
    import pickle
    d = pd.read_csv(P / "ice_hockey/tables/games.csv", usecols=["comp", "stage", "ts", "date", "home", "away", "hg", "ag", "neutral"], low_memory=False)
    w = pickle.load(open(P / "ice_hockey/improve_model/walk_v4.pkl", "rb"))
    assert len(d) == len(w["PMF"]) and d.ts.is_monotonic_increasing
    g = w["PMF"].shape[1] // 2
    d["m"], d["t"] = w["PMF"] @ np.arange(-g, g + 1), w["PTF"] @ np.arange(w["PTF"].shape[1])
    d = d[d.comp.isin(comps)].reset_index(drop=True)
    d["margin"], d["total"] = d.hg - d.ag, d.hg + d.ag
    at = lambda team, day: T.find("Ice Hockey", "team", team, day)
    h = [at(a, b) for a, b in zip(d.home, d.date)]
    return frame(d, [None if n else p for n, p in zip(d.neutral, h)], h, [at(a, b) for a, b in zip(d.away, d.date)])


def baseball():
    d = pd.read_parquet(P / "baseball/games.parquet", columns=["comp", "season", "date", "home", "away", "hs", "as_", "park", "gid", "neutral"])
    f = pd.read_parquet(P / "baseball/work/folds_final.parquet", columns=["gid", "comp", "mean_margin", "mean_total"]).drop_duplicates("gid")
    d = d[(d.comp == "MLB") & (d.season >= 2010)].merge(f[f.comp == "MLB"].drop(columns="comp"), on="gid", how="left").reset_index(drop=True)
    d = d.assign(m=d.mean_margin, t=d.mean_total, margin=d.hs - d.as_, total=d.hs + d.as_)
    site = [T.find("Baseball", "venue", str(x).split(":")[-1]) for x in d.park]
    main = d[d.park.notna()].groupby(["home", "season"]).park.agg(lambda s: s.value_counts().index[0]).to_dict()
    base = lambda t, y: T.find("Baseball", "venue", str(main.get((t, y))).split(":")[-1])
    return frame(d, site, [base(a, y) for a, y in zip(d.home, d.season)], [base(a, y) for a, y in zip(d.away, d.season)])


def nfl():
    sys.path.insert(0, str(ROOT / "american_football"))
    import model as M
    d = M.load()
    r = pd.read_parquet(P / "american_football/folds/stage2.parquet")
    assert len(d) == len(r)
    d["m"], d["t"] = (r.ridge_m + r.hgb_m) / 2, (r.ridge_t + r.hgb_t) / 2
    d = d[(d.comp == "NFL") & (d.season >= 2010)].reset_index(drop=True)
    d["margin"], d["total"] = d.hs - d.as_, d.hs + d.as_
    day = pd.to_datetime(d.date).dt.strftime("%Y-%m-%d")
    h = [T.find("American Football", "team", a, b) for a, b in zip(d.home, day)]
    sys.path.pop(0), sys.modules.pop("model")
    return frame(d, [None if n else p for n, p in zip(d.neutral, h)], h, [T.find("American Football", "team", a, b) for a, b in zip(d.away, day)])


def afl():
    g = pd.read_csv(P / "australian_rules/tables/games.csv", low_memory=False)
    f = pd.read_csv(P / "australian_rules/folds/walk_predictions.csv.gz", usecols=["comp", "date", "home", "away", "boost_m", "boost_t"]).drop_duplicates(["comp", "date", "home", "away"])
    d = g[(g.comp == "AFL") & (g.date >= "2000")].merge(f, on=["comp", "date", "home", "away"], how="left").reset_index(drop=True)
    d = d.assign(m=d.boost_m, t=d.boost_t, margin=d.hs - d.as_, total=d.hs + d.as_)
    s = "Australian Rules"
    return frame(d, [T.find(s, "venue", v) for v in d.venue], [T.find(s, "team", x) for x in d.home], [T.find(s, "team", x) for x in d.away])


def union():
    d = pd.read_csv(P / "rugby_union/games.csv", low_memory=False)
    f = pd.read_parquet(P / "rugby_union/improve_data/tables/rerun_preds.parquet", columns=["source_ref", "pm_base", "pt_base"]).drop_duplicates("source_ref")
    d = d[d.competition.isin(["Super Rugby", "United Rugby Championship"])].merge(f, on="source_ref", how="left").reset_index(drop=True)
    d = d.assign(m=d.pm_base, t=d.pt_base, margin=d.home_score - d.away_score, total=d.home_score + d.away_score)
    h = [T.find("Rugby Union", "team", x) for x in d.home]
    return frame(d, [None if n == 1 else p for n, p in zip(d.neutral.fillna(0).astype(float), h)], h, [T.find("Rugby Union", "team", x) for x in d.away])


def league(pool):
    d = pd.read_pickle(WORK / "agents/football/rl/d.pkl")
    d = d[d.pool == pool].copy().reset_index(drop=True)
    d["m"], d["t"] = d.m1, d.t1
    v = {int(r["venue_id"]): T.find("Rugby League", "venue", r["venue_id"]) for r in csv.DictReader(open(ROOT / "rugby_league/improve_data/venues.csv", encoding="utf8"))}
    vid = d.venue_id.fillna(-1).astype(int)
    main = d.assign(v=vid)[vid.isin(v)].groupby(["home", "yr"]).v.agg(lambda s: s.value_counts().index[0]).to_dict()
    return frame(d, [v.get(x) for x in vid], [v.get(main.get(k)) for k in zip(d.home, d.yr)], [v.get(main.get(k)) for k in zip(d.away, d.yr)])


SOCCER = {}


def soccer(comp, kind):
    if not SOCCER:
        g = pd.read_parquet(P / "soccer/tables/games.parquet", columns=["comp", "date", "home", "away", "ft_h", "ft_a", "neutral"])
        m = pd.read_parquet(WORK / "agents/soccer/priv/folds/model.parquet", columns=["comp", "date", "m2_ft", "y_ft"])
        x = pd.read_parquet(WORK / "agents/soccer/priv/folds/features.parquet", columns=["llh", "lla", "gid"])
        assert len(g) == len(m) == len(x)
        SOCCER["d"] = (g, m, x)
    g, m, x = SOCCER["d"]
    if not (m.y_ft.fillna(-1).to_numpy() == (g.ft_h + g.ft_a).fillna(-1).to_numpy()).mean() > 0.999:
        raise ValueError("soccer rows are not aligned")
    d = g.assign(m=np.exp(x.llh.to_numpy()) - np.exp(x.lla.to_numpy()), t=m.m2_ft.to_numpy(), margin=g.ft_h - g.ft_a, total=g.ft_h + g.ft_a)
    d = d[d.comp == comp].reset_index(drop=True)
    h = [T.find("Soccer", "team:" + kind, a) for a in d.home]
    return frame(d, [None if n else p for n, p in zip(d.neutral.fillna(0), h)], h, [T.find("Soccer", "team:" + kind, a) for a in d.away])


def loads(d):
    """Travel inputs and rest for both sides, from earlier dates only."""
    trail, out, rest = {}, np.full((len(d), 2, len(T.NAMES)), np.nan), np.full((len(d), 2), 30.0)
    day = [date.fromisoformat(x).toordinal() for x in d.date]
    i = 0
    while i < len(d):
        j = i
        while j < len(d) and day[j] == day[i]:
            j += 1
        for k in range(i, j):
            for s, (team, base) in enumerate(((d.home[k], d.bh[k]), (d.away[k], d.ba[k]))):
                past = trail.get(team, [])
                if past:
                    rest[k, s] = min(day[k] - past[-1][0], 30)
                if d.site[k] is not None and base is not None:
                    known = [(a, p) for a, p in past if p is not None]
                    out[k, s] = list(T.load(known[-6:], d.site[k], day[k], base).values())
        for k in range(i, j):
            for team in (d.home[k], d.away[k]):
                if not trail.get(team) or trail[team][-1][0] < day[k]:
                    trail.setdefault(team, []).append((day[k], d.site[k]))
        i = j
    return out, rest


def ridge(X, y, a):
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = (X - mu) / sd
    b = np.linalg.solve(Z.T @ Z + a * np.eye(Z.shape[1]), Z.T @ (y - y.mean()))
    return lambda Q: y.mean() + ((Q - mu) / sd) @ b, b / sd


def fitted(X, y, yr, test):
    """Prediction for one season from earlier seasons; penalty picked on the last two training seasons."""
    tr = yr < test
    late = tr & (yr >= test - 2)
    early = tr & ~late
    if early.sum() < 300:
        a = 3000.0
    else:
        a = min(ALPHAS, key=lambda q: np.mean((y[late] - ridge(X[early], y[early], q)[0](X[late])) ** 2))
    f, b = ridge(X[tr], y[tr], a)
    return f(X[yr == test]), a, b


def boot(diff, days, n=4000, seed=22):
    u, k = np.unique(days, return_inverse=True)
    s, c = np.bincount(k, diff), np.bincount(k)
    rng = np.random.default_rng(seed)
    ix = rng.integers(0, len(u), (n, len(u)))
    b = s[ix].sum(1) / c[ix].sum(1)
    return diff.mean(), *np.percentile(b, [2.5, 97.5]), float((b >= 0).mean())


def score(name, d, rows, coefs):
    L, rest = loads(d)
    yr = d.date.str[:4].astype(int).to_numpy()
    r = np.clip(rest, 0, 10)
    base = {"margin": np.c_[r[:, 1] - r[:, 0], (r[:, 1] <= 1).astype(float) - (r[:, 0] <= 1)], "total": np.c_[r.sum(1), (r <= 1).sum(1)]}
    for fam, hat in (("margin", "m"), ("total", "t")):
        y = d[fam].to_numpy(float) - d[hat].to_numpy(float)
        ok = np.isfinite(y) & np.isfinite(L).all((1, 2))
        Y, YR, DAY, C = y[ok], yr[ok], d.date.to_numpy()[ok], base[fam][ok]
        V = L[ok, 1] - L[ok, 0] if fam == "margin" else L[ok].sum(1)
        years = [q for q in np.unique(YR) if (YR < q).sum() >= 300]
        if not years:
            print(name, fam, "too few games", ok.sum()); continue
        keep = np.isin(YR, years)
        ctl = np.concatenate([fitted(C, Y, YR, q)[0] for q in years])
        o = np.concatenate([np.flatnonzero(YR == q) for q in years])
        yy, dd, zz = Y[o], DAY[o], YR[o]
        for g, cols in GROUPS.items():
            ix = [T.NAMES.index(c) for c in cols]
            use = [i for i in ix if V[:, i].std() > 1e-6]
            fits = [fitted(np.c_[C, V[:, use]], Y, YR, q) for q in years]
            new = np.concatenate([f[0] for f in fits])
            diff = (yy - new) ** 2 - (yy - ctl) ** 2
            m, lo, hi, p = boot(diff, dd)
            a, b = zz <= 2022, zz >= 2023
            ha, hb = (diff[a].mean() if a.any() else np.nan), (diff[b].mean() if b.any() else np.nan)
            rows.append(dict(competition=name, family=fam, inputs=g, games=len(yy), first=int(zz.min()), last=int(zz.max()), rmse_control=round(float(np.sqrt(np.mean((yy - ctl) ** 2))), 4),
                             mse_change=m, lo=lo, hi=hi, mse_change_pct=100 * m / np.mean((yy - ctl) ** 2), mae_change=float(np.mean(np.abs(yy - new) - np.abs(yy - ctl))), p_no_gain=p,
                             through_2022=ha, from_2023=hb, typical_move=float(np.mean(np.abs(new - ctl))), biggest_move=float(np.max(np.abs(new - ctl))), alpha_last=fits[-1][1],
                             keep=bool(hi < 0 and (np.isnan(ha) or ha < 0) and (np.isnan(hb) or hb < 0))))
            if g == "all":
                coefs[f"{name}|{fam}"] = dict(zip(["rest", "back_to_back"] + [T.NAMES[i] for i in use], map(float, fits[-1][2])))
                q = rows[-1]
                print(f"{name:22s} {fam:6s} n={q['games']:6d} mse {m:+.4f} ({lo:+.4f}, {hi:+.4f}) = {q['mse_change_pct']:+.3f}%  mae {q['mae_change']:+.4f}  halves {ha:+.4f}/{hb:+.4f}  move {q['typical_move']:.2f}  {'KEEP' if q['keep'] else 'off'}", flush=True)


def main(*only):
    jobs = [("NBA", lambda: basketball("NBA")), ("WNBA", lambda: basketball("WNBA")), ("NBL Australia", lambda: basketball("NBL")), ("NCAA men", lambda: basketball("NCAA Division I Men")),
            ("NHL", lambda: hockey(["NHL"])), ("AHL", lambda: hockey(["AHL"])), ("KHL", lambda: hockey(["KHL"])), ("MLB", baseball), ("NFL", nfl), ("AFL", afl), ("Super Rugby + URC", union),
            ("NRL", lambda: league("NRL")), ("UK rugby league", lambda: league("UK")),
            ("Bolivia soccer", lambda: soccer("Soccer/Bolivia Division Profesional", "BO")), ("Ecuador soccer", lambda: soccer("Soccer/Ecuador top tier", "EC")),
            ("Colombia soccer", lambda: soccer("Soccer/Colombia Primera A", "CO")), ("Peru soccer", lambda: soccer("Soccer/Peru top tier", "PE")),
            ("Mexico soccer", lambda: soccer("Soccer/Liga MX", "MX")), ("MLS", lambda: soccer("Soccer/MLS", "MLS"))]
    out = HERE / "results/parts"
    out.mkdir(parents=True, exist_ok=True)
    for name, f in jobs:
        if only and name not in only:
            continue
        rows, coefs, cover = [], {}, []
        try:
            d = f()
            placed = sum(a is not None and b is not None and c is not None for a, b, c in zip(d.site, d.bh, d.ba))
            cover.append(dict(competition=name, games=len(d), placed=placed, note=""))
            score(name, d, rows, coefs)
        except Exception as e:  # noqa: BLE001 - one sport's data problem must not hide the others; it is written to the table
            print(name, "FAILED", type(e).__name__, e, flush=True)
            cover.append(dict(competition=name, games=0, placed=0, note=f"{type(e).__name__}: {e}"[:160]))
        json.dump(dict(rows=rows, coefs=coefs, cover=cover), open(out / (name.replace(" ", "_") + ".json"), "w"), default=float)


def report():
    parts = [json.load(open(p)) for p in sorted((HERE / "results/parts").glob("*.json"))]
    rows, cover = [r for p in parts for r in p["rows"]], [c for p in parts for c in p["cover"]]
    pd.DataFrame(rows).round(5).to_csv(HERE / "results/travel_value.csv", index=False)
    pd.DataFrame(cover).to_csv(HERE / "results/coverage.csv", index=False)
    json.dump({k: v for p in parts for k, v in p["coefs"].items()}, open(HERE / "results/last_coefs.json", "w"), indent=1)
    n = sum(r["inputs"] == "all" for r in rows)
    print("decision tests:", n, "| Bonferroni one-sided p:", round(0.025 / n, 5))
    print(pd.DataFrame(cover).to_string())


if __name__ == "__main__":
    report() if sys.argv[1] == "report" else main(*sys.argv[1:])
