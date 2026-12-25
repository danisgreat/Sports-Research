"""Walk-forward tests of extra.py (rules: plan_20261223.md).   python extra_eval.py pooled|walk|serve|older DATA_FOLDER [TRAINING_TABLE]
pooled : average-league numbers from games before July 2024 -> DATA_FOLDER/pooled.json
walk   : every game forecast from earlier days only, four variants -> DATA_FOLDER/walk.csv
serve  : which leagues pass the serving rule -> results/extra_by_league.csv and calibration tables
older  : these ratings against the released model on the same games -> results/extra_older_leagues.csv"""
import importlib.util, json, sys
from datetime import date
from pathlib import Path
import numpy as np, pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[3] / "harness")]
import extra, score as s                                                          # noqa: E402
MAIN = importlib.util.spec_from_file_location("bkb_model_x", HERE.parent / "model.py")
M = importlib.util.module_from_spec(MAIN); sys.modules["bkb_model_x"] = M; MAIN.loader.exec_module(M)
D = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(".")
SERVED = {f"Basketball/{x}" for x in ("Japan B.LEAGUE", "KBL", "Liga ACB", "LBA Serie A", "Greek Basket League", "Germany Bundesliga", "Lithuania LKL", "ABA League", "Israel Super League",
                                     "EuroLeague Women", "WNBL")}
GUESS = dict(level=80.0, home=3.0, level_games=4.0, home_games=80.0, sd_margin=12.5, sd_total=17.5, spread_games=60)
START = "2022-07-01"                                                              # results used for the served ratings and for these tests
od = lambda t: date.fromisoformat(t).toordinal()
PERIOD = lambda d: np.select([d <= "2025-06-30", d <= "2026-06-30", d <= "2026-12-15"], ["earlier", "choose", "later"], "inspected or unseen")


def rows(g):
    return [(int(r.day), r.home, r.away, bool(r.neutral), float(r.hs), float(r.as_), "", "", bool(getattr(r, "undated", 0))) for r in g.itertuples()]


def games():
    g = pd.read_csv(D / "all_games.csv", low_memory=False, usecols=lambda c: c in ("competition", "date", "start_utc", "day", "home", "away", "hs", "as_", "neutral", "undated"))
    g["undated"] = g.undated.fillna(0).astype(int) if "undated" in g else 0      # no day known: "date" is the last day it can have been played
    return g.sort_values(["competition", "day", "home"], kind="stable")


def walk_league(key, g, pooled, first, variants=("LEVEL", "RIDGE", "RAW", "ONLINE")):
    """One row per game from `first` on (errors are collected from the start). Forecasts for a day use earlier days only."""
    L, R = extra.League(rows(g), pooled), extra.League(rows(g), pooled, pull=False)
    B = {k: extra.League(rows(g), pooled) for k in ("LEVEL", "ONLINE")}            # separate error records
    for x in (L, R, *B.values()):
        x.err[:] = np.nan
    P = {"other": M.Params(**json.loads((HERE.parent / "params/rating_params.json").read_text())["other"])}
    on, out = M.ScoreRater(P), []
    day, hs, as_ = L.day, L.hs, L.as_
    for d in np.unique(day):
        i = np.flatnonzero((day == d) & ~L.undated)                                # a game without a day is never forecast
        f = {}
        for j in i:
            h, a, neu = L.names[L.h[j]], L.names[L.a[j]], L.neutral[j]
            r = dict(LEVEL=B["LEVEL"].rate(d, h, a, neu, ratings=False), RIDGE=L.rate(d, h, a, neu), RAW=R.rate(d, h, a, neu))
            ph, pa, *_ = on.expect(key, key, h, a, neu, int(L.season[j]))
            r["ONLINE"] = dict(margin=ph - pa, total=ph + pa, sd=B["ONLINE"].spread(d))
            f[j] = r
            if d >= first and r["RIDGE"] is not None:
                n = L.counts(d, h, a)
                row = dict(competition=key, day=int(d), home=h, away=a, m=hs[j] - as_[j], t=hs[j] + as_[j], before=int(np.sum((day < d) & ~L.undated)), recent=n[0], season=n[1], team=min(n[2]))
                for v in variants:
                    row |= {f"{v}_m": r[v]["margin"], f"{v}_t": r[v]["total"], f"{v}_sm": r[v]["sd"][0], f"{v}_st": r[v]["sd"][1]}
                out.append(row)
        for j in i:
            for v, X in (("LEVEL", B["LEVEL"]), ("RIDGE", L), ("RAW", R), ("ONLINE", B["ONLINE"])):
                if f[j][v] is not None:
                    X.err[j] = hs[j] - as_[j] - f[j][v]["margin"], hs[j] + as_[j] - f[j][v]["total"]
            on.update(key, key, L.names[L.h[j]], L.names[L.a[j]], L.neutral[j], int(L.season[j]), int(d), hs[j], as_[j])
    return out, L


def pooled():
    """Mean, and how much leagues differ, of level, home edge and spread, on July 2021 to June 2024 only."""
    lo, hi = "2021-07-01", "2024-06-30"
    g = games(); g = g[(g.date >= lo) & (g.date <= hi)]
    m = pd.read_csv(sys.argv[3], low_memory=False); m = m[~m.competition.isin(set(m.competition[m.source.str.contains("lashscore")]))]      # no league with a Flashscore row
    m = m[(m.date >= lo) & (m.date <= hi) & ~m.competition.isin(set(g.competition)) & m.competition.map(M.klass).eq("other")]
    m = m[~m.competition.str.contains("friendly|World|Asian|African|Olympic|Qualif|Cup|cup|EuroBasket|Americas", regex=True)]
    m["day"] = m.date.map(od)
    g = pd.concat([g, m], ignore_index=True).sort_values(["competition", "day", "home"])
    rec = []
    for key, x in g.groupby("competition"):
        if len(x) < 150:
            continue
        out, L = walk_league(key, x, GUESS, 0)
        o = pd.DataFrame(out); o = o[o.before >= 60]; y = x[~x.neutral.astype(bool)]
        rec.append(dict(competition=key, n=len(x), level=(x.hs + x.as_).mean() / 2, home=(y.hs - y.as_).mean(), se_home=(y.hs - y.as_).std() / len(y) ** .5,
                        sd_m=((o.m - o.RIDGE_m) ** 2).mean() ** .5, sd_t=((o.t - o.RIDGE_t) ** 2).mean() ** .5, k=len(o)))
    r = pd.DataFrame(rec); print(r.round(2).to_string())
    side = 11.5 ** 2                                                            # variance of one side's points around its forecast
    side = float((r.sd_m ** 2 + r.sd_t ** 2).mean() / 4)
    v_level, v_home = r.level.var(), max(r.home.var() - (r.se_home ** 2).mean(), .25)
    rel = lambda c: max(np.log(r[c]).var() - (1 / (2 * r.k)).mean(), 1e-4)       # spread of the true log spreads between leagues
    P = dict(level=float(r.level.mean()), home=float(r.home.mean()), level_games=float(side / v_level), home_games=float(side / v_home), sd_margin=float(np.exp(np.log(r.sd_m).mean())),
             sd_total=float(np.exp(np.log(r.sd_t).mean())), spread_games=float(1 / (2 * (rel("sd_m") + rel("sd_t")) / 2)), leagues=len(r), games=int(r.n.sum()), window=[lo, hi])
    (D / "pooled.json").write_text(json.dumps(P, indent=1)); print(P)


def walk():
    P = json.loads((D / "pooled.json").read_text()); out = []
    for key, x in games().groupby("competition"):
        x = x[x.date >= START]
        if len(x) < 60:
            print(key, "only", len(x), "games", flush=True); continue
        o, _ = walk_league(key, x, P, od("2024-07-01")); out += o
    w = pd.DataFrame(out); w["date"] = w.day.map(lambda d: date.fromordinal(d).isoformat()); w["period"] = PERIOD(w.date.values.astype(str)); w.to_csv(D / "walk.csv", index=False)
    print(w.groupby("period").size().to_dict(), "games in", w.competition.nunique(), "leagues")


_free = None


def atoms(mum, mut, sdm, sdt, which="y2026", kl="other"):
    global _free
    if _free is None:
        spec = importlib.util.spec_from_file_location("bkb_free_x", HERE / "predict_free.py"); _free = importlib.util.module_from_spec(spec); spec.loader.exec_module(_free)
    h, a = _free._atoms.__wrapped__(kl, which, *(round(float(v), 4) for v in (mum, mut, sdm, sdt)))
    return h - a, h + a


FAM = {"WINNER": [0], "HANDICAP": (0, -3, 3, -6, 6), "TOTAL": (0, -4, 4, -9, 9)}


def compare(w, new, old, kl="other"):
    """Long table of both forecasts' probabilities at the same half-point lines around the midpoint of the two."""
    out = []
    for r in w.to_dict("records"):
        A = [atoms(r[f"{v}_m"], r[f"{v}_t"], r[f"{v}_sm"], r[f"{v}_st"], kl=kl) for v in (new, old)]
        for fam, ks in FAM.items():
            i = int(fam == "TOTAL"); c = "t" if i else "m"; mid = (r[f"{new}_{c}"] + r[f"{old}_{c}"]) / 2
            for k in ks:
                line = 0.0 if fam == "WINNER" else np.floor(mid + k) + .5
                out.append((r["competition"], r["day"], r["home"], r["period"], fam, *(float((x[i] > line).mean()) for x in A), float(r[c] > line)))
    return pd.DataFrame(out, columns=["competition", "day", "home", "period", "family", "p_new", "p_old", "y"])


def table(L, name, reps=4000, level=.95):
    """Paired result by period and family, whole games resampled; `level` widens the interval when several variants are compared."""
    out = []
    for (per, fam), x in [((p, f), x) for p, q in L.groupby("period") for f, x in [("ALL", q), *q.groupby("family")]]:
        d = pd.Series(s.logloss(x.p_new, x.y) - s.logloss(x.p_old, x.y), index=x.index); m = d.groupby([x.competition, x.day, x.home]).mean().values
        b = np.random.default_rng(1).choice(m, (reps, len(m))).mean(1); lo, hi = np.quantile(b, [(1 - level) / 2, (1 + level) / 2])
        out.append(dict(compare=name, period=per, family=fam, games=len(m), new=s.logloss(x.p_new, x.y).mean(), old=s.logloss(x.p_old, x.y).mean(), diff=m.mean(), lo=lo, hi=hi, interval=level,
                        slope_new=s.slope(x.p_new, x.y)[0], slope_old=s.slope(x.p_old, x.y)[0]))
    return pd.DataFrame(out)


REPLACE = [f"Basketball/{k}" for k in ("Liga ACB", "LBA Serie A", "Greek Basket League", "Germany Bundesliga", "Lithuania LKL", "ABA League", "Israel Super League", "WNBL", "KBL")]


def serve():
    """Part B: which leagues get a number. Held-out games only (choose and later periods), and only games the serving rule would price."""
    w = pd.read_csv(D / "walk.csv"); g = games(); g = g[g.undated == 0]; now = g[g.date >= "2026-07-01"].groupby("competition").size(); two = g[g.date >= "2025-07-01"].groupby("competition").size(); out = []
    w = w[w.period.isin(["choose", "later"])]; w["ok"] = (w.recent >= extra.MIN_LAST_18_MONTHS) & (w.team >= extra.MIN_TEAM) & ((w.season >= extra.MIN_SEASON) | w.competition.isin(REPLACE))
    for key, x in w[~w.competition.isin(SERVED) | w.competition.isin(REPLACE)].groupby("competition"):
        x = x[x.ok]; r = dict(competition=key, games_since_jul25=int(two.get(key, 0)), this_season=int(now.get(key, 0)), tested=len(x))
        good = r["games_since_jul25"] >= 120 and r["this_season"] >= 30 and len(x) >= 30
        for c, n in (("m", "margin"), ("t", "total")):
            e = x[c] - x[f"RIDGE_{c}"]; se = e.std() / max(len(x), 1) ** .5
            r |= {f"{n}_bias": e.mean(), f"{n}_se": se, f"{n}_spread_ratio": (e ** 2).mean() ** .5 / (x[f"RIDGE_s{c}"] ** 2).mean() ** .5 if len(x) else np.nan}
            good &= bool(.8 <= r[f"{n}_spread_ratio"] <= 1.25)
        good &= bool(abs(r["total_bias"]) <= max(3, 3 * r["total_se"]))
        if key not in REPLACE and len(x) >= 30:                                   # plan_20261225_leagues.md, point 4: new leagues must beat their own average
            T = table(compare(x.assign(period="2025-26"), "RIDGE", "LEVEL"), key).set_index("family"); a, b = T.loc["ALL"], T.loc["TOTAL"]
            r |= dict(diff=a["diff"], lo=a.lo, hi=a.hi, side_diff=(T.loc["WINNER", "diff"] + 5 * T.loc["HANDICAP", "diff"]) / 6, total_diff=b["diff"], total_lo=b.lo, total_hi=b.hi)
            good &= bool(a.hi < 0); r["total"] = "proven" if b.hi < 0 else "not proven" if b["diff"] < 0 else "refused"
        elif key not in REPLACE: good = False
        r["passes"] = r["served"] = good; out.append(r)
    r = pd.DataFrame(out); print(r.round(2).to_string()); r.round(3).to_csv(HERE / "results/extra_by_league.csv", index=False, lineterminator="\n")
    s_ = r[r.served].competition.tolist(); x = w[w.ok & w.competition.isin(s_)]; L = compare(x.assign(OWN_m=x.RIDGE_m, OWN_t=x.RIDGE_t, OWN_sm=x.RIDGE_sm, OWN_st=x.RIDGE_st), "RIDGE", "OWN")
    T = pd.DataFrame([dict(period=p, family=f, games=q[["competition", "day", "home"]].drop_duplicates().shape[0], logloss=s.logloss(q.p_new, q.y).mean(), slope=s.slope(q.p_new, q.y)[0], said=q.p_new.mean(), happened=q.y.mean()) for (p, f), q in L.groupby(["period", "family"])])
    print(len(s_), "leagues served"); print(T.round(4).to_string()); T.round(5).to_csv(HERE / "results/extra_calibration.csv", index=False, lineterminator="\n")
    b = pd.DataFrame([dict(period=p, family=f, said=lo, rows=n, mean_said=a, happened=h) for (p, f), q in L.groupby(["period", "family"]) for lo, n, a, h in s.calibration(q.p_new, q.y)]); b.round(4).to_csv(HERE / "results/extra_calibration_bins.csv", index=False, lineterminator="\n")
    new = {k: "added: no results on file before" for k in s_ if k not in REPLACE} | {k: "already served, now from up-to-date results" for k in s_ if k in REPLACE}
    (D / "served.json").write_text(json.dumps(new, indent=1), encoding="utf8")


def older():
    """Part (b) of round two: RIDGE on the official sites' results against the released model replayed on the same games."""
    w, v = pd.read_csv(D / "walk.csv"), pd.read_csv(D / "served_replay.csv"); v = v[v.SERVED_m.notna()].drop_duplicates(["competition", "day", "m", "t"])
    x = w.merge(v[["competition", "day", "m", "t"] + [c for c in v if c.startswith("SERVED_")]], on=["competition", "day", "m", "t"]); x = x[x.date >= "2026-01-02"]
    n = v[v.date <= "2026-12-15"].groupby("competition").size(); print("replayed games matched:", {k.split("/")[1]: (int((x[x.date <= "2026-12-15"].competition == k).sum()), int(c)) for k, c in n.items()})
    T, L = [], compare(x[x.period != "inspected or unseen"], "RIDGE", "SERVED")
    for name, q in (("ALL", L), *L.groupby("competition")): T.append(table(q.assign(period="2026"), name)); T.append(table(q, name))
    T = pd.concat(T); T.round(5).to_csv(HERE / "results/extra_older_leagues.csv", index=False, lineterminator="\n"); print(T[T.family.isin(["ALL"])].round(4).to_string())


if __name__ == "__main__":
    {"pooled": pooled, "walk": walk, "older": older, "serve": serve}[sys.argv[1]]()
