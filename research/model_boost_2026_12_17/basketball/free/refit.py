"""Refit the no-odds basketball model from its training table (plan_20261223.md, "Round two").

    python refit.py features DATA_FOLDER     # every rating, game by game, from earlier days only -> DATA_FOLDER/work/features.npz (about 20 minutes)
    python refit.py walk DATA_FOLDER         # one fit a year, 2013 to 2026, each on earlier games -> DATA_FOLDER/work/walk.parquet
    python refit.py export DATA_FOLDER OUT   # a full set of model files, written to OUT
    python refit.py compare OUT PARAMS       # two such sets, number by number

Served since 25 December 2026: the refit on the completed table. It beat the release on the same 10,283 games of 2026 and was no worse in any main group (report: reports/basketball.md; plan: r3/plan_add.md).
serve_test.py and serve_set.py in the data folder decide which new competitions may be priced and write that into settings.json between `walk` and `export`.

DATA_FOLDER holds training_table.csv.gz, bounded_rows.csv.gz (results without a day), team_box.csv.gz, nba_availability.csv.gz, ncaa_travel.csv.gz and settings.json. No price is read. A forecast for a day uses only games of earlier days; a model for year Y uses only
games before 1 January Y. Cutoff of the table: finished by 2026-12-21T13:00Z (22 December 2026, 12:00 AM AEDT).
The rating settings (gains, half-lives, penalties, carry-over) are those of params/basketball_free.json.gz; they were tuned on games before 2016 and are not tuned again here."""
from __future__ import annotations

import gzip, importlib.util, json, sys, time
from datetime import date
from pathlib import Path
import numpy as np, pandas as pd

HERE = Path(__file__).resolve().parent
_s = importlib.util.spec_from_file_location("bkb_validate", HERE.parent / "validate.py"); sys.path[:0] = [str(HERE.parent), str(HERE)]; V = importlib.util.module_from_spec(_s); _s.loader.exec_module(V)
M = V.M
import pools
M.pool_of = pools.pool_of                                                                                   # which competitions share ratings
MAIN = M.CTX + V.EXTRA
RIDGE = ["bm", "bt", "lm", "lt", "tempo"]
BOX, TRAVEL = ["dmin", "smin", "dgs", "sgs", "dpts", "spts"], ["diff_travel_km", "diff_tz_abs", "alt_edge", "diff_km_home"]
D1 = ["last5m_h", "last5m_a", "last5t_h", "last5t_a", "sos_h", "sos_a"]
D2 = ["league_home", "gap_h", "gap_a"]
D3 = ["g4_h", "g4_a", "g14_h", "g14_a", "ot_h", "ot_a", "swing_m_h", "swing_m_a", "swing_t_h", "swing_t_a", "pacetrend_h", "pacetrend_a"]
GROUPS = {"D1": D1, "D2": D2, "D3": D3}
COLS = MAIN + RIDGE + BOX + TRAVEL + D1 + D2 + D3
SEED = V.SEED
SECOND = dict(max_iter=150, learning_rate=.05, max_leaf_nodes=15, min_samples_leaf=200, l2_regularization=1.0)     # chosen before scoring: the size of the saved second-stage trees
FIRST, SPAN = 2013, 12
SNAP = "2025-07-01"
FOLDER = Path(".")


def load():
    d = pd.read_csv(FOLDER / "training_table.csv.gz", low_memory=False, dtype={"home_id": str, "away_id": str, "game_id": str, "stage": str})
    start = pd.to_datetime(d.start_utc, utc=True, errors="coerce", format="mixed"); late = np.where(start.notna(), start + pd.Timedelta(minutes=135) > pd.Timestamp("2026-12-21T13:00Z"), d.date > "2026-12-20")
    if late.any():
        raise SystemExit(f"{int(late.sum())} games had not finished by the training cutoff, 2026-12-21T13:00Z (22 December 2026, 12:00 AM AEDT)")
    d["day"] = pd.to_datetime(d.date).map(pd.Timestamp.toordinal).astype(int); d["kl"] = d.competition.map(M.klass); d["stage"] = d.stage.fillna("REG")
    return d.sort_values(["day", "competition", "game_id"], kind="stable").reset_index(drop=True)


def undated(d):
    """The table plus results known only by a last possible day (bounded_rows.csv.gz): they join the ratings on that day, so only later games see them. Leagues: settings "undated_in_ratings"."""
    b = pd.read_csv(FOLDER / "bounded_rows.csv.gz", low_memory=False, dtype={"game_id": str, "stage": str}); b = b[b.competition.isin(settings()["undated_in_ratings"])]
    b = b.assign(date=b.date_to, day=pd.to_datetime(b.date_to).map(pd.Timestamp.toordinal).astype(int), kl=b.competition.map(M.klass), undated=1, home_id="", away_id="", periods=np.nan, reg_periods=np.nan)
    return pd.concat([d.assign(undated=0), b], ignore_index=True).sort_values(["day", "undated", "competition", "game_id"], kind="stable").reset_index(drop=True)


def settings():
    return json.loads((FOLDER / "settings.json").read_text(encoding="utf8"))


# ------------------------------------------------------------------------------------------------ box scores: possessions, pace, points per 100 with part of the shooting luck taken out
def boxes(d):
    b = pd.read_csv(FOLDER / "team_box.csv.gz", dtype={"game_id": str, "team_id": str}).drop_duplicates(["game_id", "team_id"])
    b["poss"] = b.fga - b.oreb + b.tov + .44 * b.fta
    base = d.game_id.str.split("|").str[0]; side = {}
    for s in ("home", "away"):
        m = pd.DataFrame(dict(game_id=base, team_id=d[f"{s}_id"])).merge(b, on=["game_id", "team_id"], how="left"); side[s] = m
    ctx = {}
    for s in ("home", "away"):
        m = side[s]; ok = (m.poss > 40) & (m.poss < 140)
        three = (m.tpa / m.fga.where(m.fga > 0)).to_numpy(float); q = ok.to_numpy(); ctx |= {(g, t): (float(p), float(x)) for g, t, p, x in zip(d.game_id.to_numpy()[q], d[s].to_numpy()[q], m.poss.to_numpy()[q], three[q])}
    h, a = side["home"], side["away"]; pav = ((h.poss + a.poss) / 2).values; pav = np.where((h.poss > 40) & (h.poss < 140) & (a.poss > 40) & (a.poss < 140), pav, np.nan)
    ot = (d.periods - d.reg_periods).clip(lower=0).fillna(0).values; reg = np.where(d.kl == "nba", 48.0, 40.0); pace = pav * reg / (reg + 5 * ot)
    R, out = settings()["ratings"], np.full((len(d), 3), np.nan); out[:, 0] = pace
    for kl in ("nba", "ncaa", "wnba"):
        q = (d.kl == kl).values; r = R[f"{kl}|luck"]; f = pd.concat([x[q].assign(season=d.season.values[q]) for x in (h, a)]); g = f.groupby("season")[["tpm", "tpa", "ftm", "fta"]].sum()
        p3, pft = (g.tpm / g.tpa).to_dict(), (g.ftm / g.fta).to_dict(); s1 = d.season.values[q] - 1                         # last season's league averages: known before the season
        P3, PF = np.array([p3.get(s, np.nan) for s in s1]), np.array([pft.get(s, np.nan) for s in s1])
        for c, (m, pts) in enumerate(((h, d.hs), (a, d.as_)), 1):
            m = m[q]; out[q, c] = 100 / pav[q] * (pts.values[q] - r["a3"] * 3 * (m.tpm.values - P3 * m.tpa.values) - r["af"] * (m.ftm.values - PF * m.fta.values))
    return ctx, out


# ------------------------------------------------------------------------------------------------ whole-season ridge ratings
START = {"nba": (100.0, 3.0), "ncaa": (70.0, 3.5), "wnba": (75.0, 2.5), "other": (80.0, 3.5)}                                # level and home edge before a league's first season on file


def ridge(x, y, what, r, start, predict=True):
    """Walk one pool. x: columns day, season, home, away, neutral, w (sorted by day); y: (n, 2) or (n, 1) array. Returns forecasts and the numbers each season starts from."""
    two = what != "tempo"; c, k = (2, 2) if two else (1, 1); out = np.full((len(x), 2 if two else 1), np.nan)
    ends, base, known, priors, first = {}, list(start[:c]), False, {}, []
    S, D, H, A, N, W = (x[z].to_numpy() for z in ("season", "day", "home", "away", "neutral", "w")); have = ~np.isnan(y).any(axis=1)
    newc = np.zeros(k)
    for s in sorted(set(S)):
        i = np.flatnonzero(S == s); names = sorted(set(H[i]) | set(A[i])); ix = {t: j for j, t in enumerate(names)}; n = c + k * len(names)
        priors[int(s)] = dict(prior={t: v.tolist() if two else float(v[0]) for t, v in ends.items()}, base=[float(v) for v in base] if two else float(base[0]), newc=newc.tolist(), known=known)
        reg = np.full(n, float(r["lam"])); reg[:c] = (20.0, 200.0)[:c]; pr = np.zeros(n); pr[:c] = base
        for t, j in ix.items(): pr[c + k * j: c + k * j + k] = r["carry"] * ends[t] if t in ends else (newc if two and known else 0.0)
        G, g, last = np.zeros((n, n)), np.zeros(n), None; b0 = reg * pr
        for day in np.unique(D[i]):
            j = i[D[i] == day]
            if last is not None: f = .5 ** ((day - last) / r["hl"]); G *= f; g *= f
            last = day
            if predict:
                q = G.copy(); q[np.diag_indices(n)] += reg; z = np.linalg.solve(q, g + b0)
                h, a = c + k * np.array([ix[t] for t in H[j]]), c + k * np.array([ix[t] for t in A[j]])
                if two: e = np.where(N[j], 0.0, .5) * z[1]; out[j, 0], out[j, 1] = z[0] + e + z[h] - z[a + 1], z[0] - e + z[a] - z[h + 1]
                else: out[j, 0] = z[0] + z[h] + z[a]
            for m in j[have[j]]:
                h, a, e, w = c + k * ix[H[m]], c + k * ix[A[m]], 0.0 if N[m] else .5, W[m]
                obs = (((0, 1, h, a + 1), (1.0, e, 1.0, -1.0), y[m, 0]), ((0, 1, a, h + 1), (1.0, -e, 1.0, -1.0), y[m, 1])) if two else (((0, h, a), (1.0, 1.0, 1.0), y[m, 0]),)
                for p, v, t in obs: v = np.array(v); G[np.ix_(p, p)] += w * np.outer(v, v); g[list(p)] += w * v * t
        f = .5 ** (1 / r["hl"]); q = G * f; q[np.diag_indices(n)] += reg; z = np.linalg.solve(q, g * f + b0); base = z[:c].tolist()
        end = {t: r["carry"] * v for t, v in ends.items()}
        for t, j in ix.items():
            v = z[c + k * j: c + k * j + k]
            if known and t not in ends: first.append(v)
            end[t] = v
        ends, known = end, True
        if first: newc = np.mean(first, axis=0)
    priors["next"] = dict(prior={t: v.tolist() if two else float(v[0]) for t, v in ends.items()}, base=[float(v) for v in base] if two else float(base[0]), newc=newc.tolist(), known=known)
    return out, priors


def ridges(d, box, only=None, log=True):
    R, F, P, t0 = settings()["ratings"], np.full((len(d), 5), np.nan), {}, time.time(); pools = d.competition.map(M.pool_of)
    for pool, i in d.groupby(pools).groups.items():
        if only and pool not in only: continue
        i = np.asarray(i); kl = M.klass(pool); x = d.loc[i, ["day", "season", "home", "away", "neutral"]].assign(w=np.where(d.competition[i] == M.PRESEASON, .25, 1.0)); P[pool] = {}
        for what, y in (("batch", d.loc[i, ["hs", "as_"]].to_numpy(float)), ("tempo", box[i, :1]), ("luck", box[i, 1:])):
            if what != "batch" and kl == "other": continue
            st = START[kl] if what == "batch" else ((95.0 if kl == "nba" else 70.0),) if what == "tempo" else (103.0, 3.0)
            o, P[pool][what] = ridge(x, y, what, R[f"{kl}|{what}"], st)
            if what == "batch": F[i, 0], F[i, 1] = o[:, 0] - o[:, 1], o[:, 0] + o[:, 1]
            elif what == "tempo": F[i, 4] = o[:, 0]
            else: F[i, 2], F[i, 3] = (o[:, 0] - o[:, 1]) * F[i, 4] / 100, (o[:, 0] + o[:, 1]) * F[i, 4] / 100
        if kl == "other": F[i, 2], F[i, 3] = F[i, 0], F[i, 1]
        if log: print(pool, len(i), round(time.time() - t0), "s", flush=True)
    return F, P


# ------------------------------------------------------------------------------------------------ derived stats, all from earlier days
def derived(d, X, box):
    n, out = len(d), np.full((len(d), len(D1 + D2 + D3)), np.nan); T, LG = {}, {}; day = d.day.to_numpy(); pool = d.competition.map(M.pool_of).to_numpy(); H, A = d.home.to_numpy(), d.away.to_numpy()
    em, et = (d.hs - d.as_).to_numpy(float) - X[:, 0], (d.hs + d.as_).to_numpy(float) - X[:, 1]; neu = d.neutral.to_numpy().astype(bool); S = d.season.to_numpy(); per = (d.periods - d.reg_periods).to_numpy(float)
    comp = d.competition.to_numpy(); mean = lambda v: float(np.mean(v)) if len(v) else np.nan; i = 0; new = lambda: dict(m=[], t=[], opp=[], days=[], ot=np.nan, hs=[0, 0.0], as_=[0, 0.0], pace=[], season=None)
    while i < n:
        j = i
        while j < n and day[j] == day[i]: j += 1
        for q in range(i, j):
            h, a = T.get((pool[q], H[q])), T.get((pool[q], A[q])); v = []
            for key, k in (("m", 5), ("t", 5), ("opp", 10)): v += [mean(z[key][-k:]) if z else np.nan for z in (h, a)]
            lg = LG.get(comp[q]); v.append(lg["now"][1] / (lg["now"][0] + 20) if lg and lg["season"] == S[q] else 0.0)
            for z in (h, a):
                if z: k = min(z["hs"][0], z["as_"][0]); v.append((z["hs"][1] / max(z["hs"][0], 1) - z["as_"][1] / max(z["as_"][0], 1)) * k / (k + 20))
                else: v.append(np.nan)
            for w in (4, 14): v += [float(sum(day[q] - u <= w for u in z["days"])) if z else np.nan for z in (h, a)]
            v += [z["ot"] if z else np.nan for z in (h, a)]
            for key in ("m", "t"): v += [mean(np.abs(z[key][-15:])) if z and len(z[key]) >= 5 else np.nan for z in (h, a)]
            v += [mean(z["pace"][-5:]) - mean(z["pace"]) if z and z["season"] == S[q] and len(z["pace"]) >= 6 else np.nan for z in (h, a)]; out[q] = v
        for q in range(i, j):
            lg = LG.setdefault(comp[q], dict(season=None, now=[0, 0.0]))
            if lg["season"] != S[q]: lg.update(season=S[q], now=[0, 0.0])
            if not neu[q]: lg["now"][0] += 1; lg["now"][1] += float(np.clip(em[q], -30, 30))
            net = {H[q]: X[q, MAIN.index("rm_slow")]}                                                         # strength of the opponent as seen by the slow rating before the game
            for t, o, sg, key in ((H[q], A[q], 1, "hs"), (A[q], H[q], -1, "as_")):
                z = T.setdefault((pool[q], t), new())
                if z["season"] != S[q]: z.update(season=S[q], pace=[])
                z["m"] = z["m"][-14:] + [sg * em[q]]; z["t"] = z["t"][-14:] + [et[q]]; z["days"] = [u for u in z["days"] if day[q] - u < 14] + [day[q]]; z["ot"] = per[q] if per[q] == per[q] else np.nan
                z["opp"] = z["opp"][-9:] + [-sg * net[H[q]]]
                if not neu[q]: z[key][0] += 1; z[key][1] += float(np.clip(sg * em[q], -30, 30))
                if box[q, 0] == box[q, 0]: z["pace"].append(float(box[q, 0]))
        i = j
    return out


def features(with_derived=""):
    t0 = time.time(); (FOLDER / "work").mkdir(exist_ok=True); d = undated(load()); ctx, box = boxes(d); print("games", len(d), "with box", int(np.isfinite(box[:, 0]).sum()), round(time.time() - t0), "s", flush=True)
    p = V.params(); _, _, X, _ = M.run(d, p, box=ctx); print("main ratings", round(time.time() - t0), "s", flush=True); ext = []
    for f in V.VARIANTS.values(): a, b, *_ = M.run(d, V.scaled(p, f), collect=False); ext += [a - b, a + b]
    X = np.column_stack([X, *ext]); print("three ratings", round(time.time() - t0), "s", flush=True); E = derived(d, X, box) if with_derived else np.full((len(d), len(D1 + D2 + D3)), np.nan); print("derived", round(time.time() - t0), "s", flush=True)
    F, P = ridges(d, box); v = pd.read_csv(FOLDER / "nba_availability.csv.gz", dtype={"game_id": str}).drop_duplicates("game_id").set_index("game_id").reindex(d.game_id); Z = v[BOX].to_numpy(float)
    Z[(d.kl == "nba").values & np.isnan(Z[:, 0])] = 0.0; t = pd.read_csv(FOLDER / "ncaa_travel.csv.gz", dtype={"game_id": str}).drop_duplicates("game_id").set_index("game_id").reindex(d.game_id)[TRAVEL].to_numpy(float)
    k = (d.undated == 0).to_numpy(); assert (d.game_id[k].to_numpy() == load().game_id.to_numpy()).all()
    np.savez_compressed(FOLDER / "work/features.npz", X=np.column_stack([X, F, Z, t, E]).astype(np.float64)[k], box=box[k]); (FOLDER / "work/priors.json.gz").write_bytes(gzip.compress(json.dumps(P, separators=(",", ":")).encode(), mtime=0)); print("done", round(time.time() - t0), "s")


# ------------------------------------------------------------------------------------------------ stack and trees
def design(kl, fam, x, extra=()):
    """The columns of predict_free._design for many games, plus the derived stats of a variant (sides as a difference for margins, a sum for totals)."""
    c = {n: np.nan_to_num(x[:, COLS.index(n)]) for n in MAIN + RIDGE + BOX + TRAVEL + list(extra)}; s = (lambda a, b: a - b) if fam == "m" else (lambda a, b: a + b); r = lambda k: s((c["rest_h"] == k) * 1.0, (c["rest_a"] == k) * 1.0)
    out = [c[n] for n in (("rm", "rm_fast", "rm_slow", "bm", "lm") if fam == "m" else ("rt", "rt_fast", "rt_slow", "bt", "lt"))] + [r(1), r(2), r(3), s(c["g7_h"], c["g7_a"]), s(c["road_h"], c["road_a"])]
    if kl == "nba": out += [c[n] / 10 for n in BOX[0 if fam == "m" else 1::2]]
    if kl == "ncaa" and fam == "m": out += [c["diff_travel_km"] / 1000, c["diff_tz_abs"], c["alt_edge"] / 1000, c["diff_km_home"] / 1000]
    out.append(c["rm"] * (np.minimum(c["n_h"], c["n_a"]) < 8) if fam == "m" else c["playoff"])
    for n in extra:
        if n.endswith("_h"): out.append(s(c[n], c[n[:-2] + "_a"]))
        elif n == "league_home": out.append(c[n] * (c["neutral"] == 0) if fam == "m" else 0 * c[n])
    return np.column_stack(out)


def linear(z, y, alpha=10.0):
    """Ridge on standardised columns, returned as plain coefficients with the constant first."""
    mu, sd = z.mean(0), z.std(0); sd[sd < 1e-9] = 1.0; q = (z - mu) / sd; w = np.linalg.solve(q.T @ q + alpha * np.eye(q.shape[1]), q.T @ (y - y.mean())) / sd
    return np.r_[y.mean() - w @ mu, w]


def tree_columns(fam, extra=()):
    return [COLS.index(n) for n in MAIN + RIDGE + BOX + (TRAVEL if fam == "m" else []) + list(extra)]


def usable(d, X):
    return (X[:, 13] >= 1) & (X[:, 14] >= 1) & (X[:, 23] >= 50)


def fit(d, X, tr, extra=(), main=None):
    """Everything fitted on the rows `tr`: main trees, stack, second trees."""
    from sklearn.ensemble import HistGradientBoostingRegressor as G
    y = dict(m=(d.hs - d.as_).to_numpy(float), t=(d.hs + d.as_).to_numpy(float)); kl = d.kl.to_numpy(); out = dict(main=main or {}, stack={}, second={}, extra=extra)
    for f, r in (("m", 0), ("t", 1)):
        if not main: out["main"][f] = G(**V.GBM, random_state=SEED).fit(X[tr][:, :len(MAIN)], y[f][tr] - X[tr, r])
        lin = np.full(len(d), np.nan)
        for k in ("nba", "ncaa", "wnba", "other"):
            q = tr & (kl == k); w = out["stack"][f"{k}|{f}"] = linear(design(k, f, X[q], extra), y[f][q]); lin[q] = w[0] + design(k, f, X[q], extra) @ w[1:]
        out["second"][f] = G(**SECOND, random_state=SEED).fit(np.column_stack([X[tr][:, tree_columns(f, extra)], lin[tr]]), y[f][tr] - lin[tr])
    return out


def forecast(m, d, X, q, mix):
    """Mixed mean for the rows q."""
    kl, x, out = d.kl.to_numpy()[q], X[q], np.full((int(q.sum()), 2), np.nan)
    for i, f in enumerate("mt"):
        lin = np.full(len(x), np.nan)
        for k in ("nba", "ncaa", "wnba", "other"):
            z = kl == k
            if z.any(): w = m["stack"][f"{k}|{f}"]; lin[z] = w[0] + design(k, f, x[z], m["extra"]) @ w[1:]
        a, b = x[:, i] + m["main"][f].predict(x[:, :len(MAIN)]), lin + m["second"][f].predict(np.column_stack([x[:, tree_columns(f, m["extra"])], lin]))
        for k, w in mix.items(): z = kl == k; out[z, i] = w["main"] * a[z] + w["lin"] * lin[z] + w["g2"] * b[z]
    return out


def walk(derived=""):
    """A forecast of every game from 2013 on, from a model fitted on earlier years: plain, and with each derived group when `derived` is given (tested on 23 December 2026: none helped)."""
    groups = GROUPS if derived else {}
    t0 = time.time(); d = load(); X = np.load(FOLDER / "work/features.npz")["X"]; mix = settings()["mix"]; ok = usable(d, X); year = d.date.str[:4].astype(int).to_numpy(); o = d[["game_id", "date", "competition", "kl", "home", "away", "hs", "as_", "neutral"]].copy(); o["ok"] = ok
    for v in ("plain", *groups): o[f"{v}_m"] = np.nan; o[f"{v}_t"] = np.nan
    for y in range(FIRST, 2027):
        cut = date(y, 1, 1).toordinal(); tr = (d.day.to_numpy() < cut) & ok & (year >= y - SPAN); q = year == y; m = fit(d, X, tr); o.loc[q, ["plain_m", "plain_t"]] = forecast(m, d, X, q, mix)
        for v, e in groups.items(): o.loc[q, [f"{v}_m", f"{v}_t"]] = forecast(fit(d, X, tr, tuple(e), m["main"]), d, X, q, mix)
        print(y, "trained on", int(tr.sum()), "games, forecast", int(q.sum()), round(time.time() - t0), "s", flush=True); o.to_parquet(FOLDER / "work/walk.parquet", index=False)


# ------------------------------------------------------------------------------------------------ spread and shape
def spread_columns(d, X, mm, mt):
    c = lambda n: X[:, COLS.index(n)]; m, tp = np.abs(mm) / 10, np.nan_to_num(c("tempo"))
    return np.column_stack([m, np.maximum(m - 1.5, 0), (mt - 2 * c("comp_mu")) / 20, np.where(tp > 0, 3 * (tp / 70 - 1), 0.0), np.nan_to_num(c("playoff")), ((c("rest_h") == 1) | (c("rest_a") == 1)) * 1.0])


WIDE = {("nba", "m"), ("ncaa", "m"), ("ncaa", "t")}                                                          # where the size of the error follows the match-up


def spreads(d, X, mm, mt, before, span=6):
    """Error sizes and shapes from the six years before `before`; the forecasts must be out of sample."""
    from scipy.optimize import minimize
    o = d.assign(plain_m=mm, plain_t=mt, ok=usable(d, X), x_n_h=X[:, 11], x_n_a=X[:, 12]); tab, _ = V.sigma_tables(o, "plain_m", "plain_t", before, span); yr = d.date.str[:4].astype(int).to_numpy(); q = o.ok.to_numpy() & (yr >= before - span) & (yr < before) & ~np.isnan(mm)
    out = {f: dict(comp={c: round(v[i], 4) for c, v in tab["comp"].items()}, **{"class": {k: round(v[i], 4) for k, v in tab["class"].items()}}, mult={k: {str(e): round(v[e][i], 4) for e in range(5)} for k, v in tab["mult"].items()}, spread={}) for i, f in enumerate("mt")}
    sd = np.column_stack(V.game_sigma(tab, o[q])); e = np.column_stack([(d.hs - d.as_)[q] - mm[q], (d.hs + d.as_)[q] - mt[q]]); z = e / sd; kl = d.kl.to_numpy()[q]; f_ = spread_columns(d[q], X[q], mm[q], mt[q]); bank = {}
    for k in ("nba", "ncaa", "wnba", "other"):
        for i, f in enumerate("mt"):
            if (k, f) not in WIDE: continue
            r = kl == k; mu = f_[r].mean(0); g, y2 = np.column_stack([np.ones(r.sum()), f_[r] - mu]), z[r, i] ** 2; pen = np.r_[0.0, np.full(6, 50.0)]
            w = minimize(lambda w: (np.sum(g @ w + y2 * np.exp(-2 * (g @ w)) / 2) + .5 * np.sum(pen * w * w)) / len(g), np.zeros(7), jac=lambda w: (g.T @ (1 - y2 * np.exp(-2 * (g @ w))) + pen * w) / len(g), method="L-BFGS-B").x
            out[f]["spread"][k] = dict(w=[round(float(v), 5) for v in w], mean=[round(float(v), 5) for v in mu]); z[r, i] /= np.exp(np.clip(g @ w, -.6, .6))
    rng = np.random.default_rng(SEED)
    for k in ("nba", "ncaa", "wnba", "other"):                                                              # 8,000 joint errors: exact margin and total quantiles, their ranks tied together as in past games
        r = np.flatnonzero(kl == k); pick = r[rng.permutation(len(r))]; pick = np.resize(pick, 8000) if len(pick) < 8000 else pick[:8000]
        for i, f in enumerate("mt"): rank = np.argsort(np.argsort(z[pick, i] + 1e-9 * rng.random(8000))); bank[f"{k}_{f}"] = np.quantile(z[r, i], (rank + .5) / 8000)
    return out, bank


def size(tab, d, X, mm, mt):
    """Spread of each game, as predict_free computes it."""
    n = np.minimum(np.nan_to_num(X[:, 11]), np.nan_to_num(X[:, 12])); b = np.searchsorted(V.EDGES, n, side="right") - 1; kl = d.kl.to_numpy(); f_ = spread_columns(d, X, mm, mt); out = np.empty((len(d), 2))
    for i, f in enumerate("mt"):
        t = tab[f]; out[:, i] = [t["comp"].get(c, t["class"][k]) * t["mult"][k][str(e)] for c, k, e in zip(d.competition, kl, b)]
        for k, w in t["spread"].items(): q = kl == k; out[q, i] *= np.exp(np.clip(w["w"][0] + (f_[q] - np.array(w["mean"])) @ np.array(w["w"][1:]), -.6, .6))
    return out


# ------------------------------------------------------------------------------------------------ served files
def typical(d, X):
    """Median rest, games in seven days and road run of the last three seasons, per league."""
    q = d.date.ge("2023-07-01").to_numpy(); g = pd.DataFrame(X[q][:, 3:11], columns=M.CTX[3:11]).assign(competition=d.competition[q].values); med = lambda x: dict(rest=[float(x.rest_h.median()), float(x.rest_a.median())], g7=[float(x.g7_h.median()), float(x.g7_a.median())], road=[float(x.road_h.median()), float(x.road_a.median())])
    out = {c: med(x) for c, x in g.groupby("competition") if len(x) >= 50 and x.rest_h.notna().any()}; out["_other"] = med(g[g.competition.map(M.klass) == "other"]); return out


def aliases(d):
    """{pool: {every other name of a club: [the name its ratings are kept under, last day it played under that name]}}"""
    c = json.loads((FOLDER / "club_names.json").read_text(encoding="utf8")); pool = d.competition.map(M.pool_of)
    g = pd.concat([pd.DataFrame(dict(pool=pool, name=d[f"{a}_as_published"], club=d[a], day=d.day)) for a in ("home", "away")]).groupby(["pool", "name", "club"]).day.max(); out = {}
    for p in (pools.MEN, pools.WOMEN):
        on = set(d.home[pool == p]) | set(d.away[pool == p]); last = int(d.day.max()); out[p] = {n: [k, last] for n, k in pools.COUNTRY_NAMES.items() if k in on}
    for (p, n, k), day in g.items():
        if n != k: assert c.get(p, {}).get(n, k) == k, (p, n, k); out.setdefault(p, {})[n] = [k, int(day)]
    for names in out.values():                                                                                 # a name of a name: go to the last one
        for v in names.values():
            while v[0] in names: v[0] = names[v[0]][0]
    return out


def neutral_ground(d, out_):
    """Competitions played mostly on neutral courts since July 2023: {competition: home edge kept for a host}. A request that does not name a host is priced as neutral there."""
    q = d[d.date >= "2023-07-01"]; n = q.groupby("competition").neutral.mean(); return sorted(c for c, v in n.items() if v > .5 and c not in out_)


def dump(path, obj):
    path.write_bytes(gzip.compress(json.dumps(obj, ensure_ascii=False, separators=(",", ":"), default=lambda v: v.item()).encode("utf8"), mtime=0))


def export(out):
    """Two versions of every fit: 'y2026' (games before 1 January 2026, for replays of 2026) and 'final' (every row of the table)."""
    t0 = time.time(); out = Path(out); (out / "state").mkdir(parents=True, exist_ok=True); d = load(); z = np.load(FOLDER / "work/features.npz"); X, box = z["X"], z["box"]; s = settings(); P = json.loads(gzip.decompress((FOLDER / "work/priors.json.gz").read_bytes()))
    w = pd.read_parquet(FOLDER / "work/walk.parquet"); assert (w.game_id.values == d.game_id.values).all(); mm, mt = w.plain_m.to_numpy(), w.plain_t.to_numpy(); year = d.date.str[:4].astype(int).to_numpy(); ok = usable(d, X); trees, stack, gbm, sigma, bank = {}, {}, {}, {}, {}
    for which, cut, before in (("y2026", date(2026, 1, 1).toordinal(), 2026), ("final", 10 ** 9, 2027)):
        tr = (d.day.to_numpy() < cut) & ok & (year >= 2026 - SPAN); m = fit(d, X, tr); stack[which] = {k: [round(float(v), 7) for v in c] for k, c in m["stack"].items()}
        gbm[which] = {n: V.tree_json(m["main"][f], X[tr][-200:, :len(MAIN)]) for f, n in (("m", "margin"), ("t", "total"))}; trees[which] = {}
        for f in "mt":
            lin = np.array([np.nan] * 200); x = X[tr][-200:]; kl = d.kl.to_numpy()[tr][-200:]
            for k in set(kl): q = kl == k; c = m["stack"][f"{k}|{f}"]; lin[q] = c[0] + design(k, f, x[q]) @ c[1:]
            trees[which][f] = V.tree_json(m["second"][f], np.column_stack([x[:, tree_columns(f)], lin]))
        sigma[which], b = spreads(d, X, mm, mt, before); bank |= {f"{which}_{k}": v.astype(np.float16) for k, v in b.items()}; print(which, "fitted on", int(tr.sum()), "games", round(time.time() - t0), "s", flush=True)
    ot = (d.hs - d.as_).abs()[(d.kl == "nba") & (d.periods > d.reg_periods)].clip(upper=25).to_numpy(); bank["ot"] = np.quantile(ot, (np.arange(97) + .5) / 97, method="nearest").astype(np.float16)
    np.savez_compressed(out / "basketball_shapes.npz", **bank); state = s["state_date"]; old = json.loads(gzip.decompress((HERE.parents[0] / "free/params/basketball_free.json.gz").read_bytes())) if not (FOLDER / "kept_tables.json.gz").exists() else json.loads(gzip.decompress((FOLDER / "kept_tables.json.gz").read_bytes()))
    out_ = set(s["not_priced_by_main_route"]); served = ~d.competition.isin(out_)                             # in the table and in the shared trees, never priced by this route
    for x in sigma.values():
        for f in x.values(): f["comp"] = {c: v for c, v in f["comp"].items() if c not in out_}
    # ratings are shared inside a pool, so every result of a pool with a served competition is needed; a competition that is not served is still never priced
    live = {M.pool_of(c) for c in set(d.competition) - out_}; P = {p: v for p, v in P.items() if p in live}; D = undated(d); inn = D.competition.map(M.pool_of).isin(live)
    keep = D[(D.date <= state) & inn]; names = sorted(P); pn = {p: i for i, p in enumerate(names)}; q = (D.season >= 2025) & (D.date <= state) & inn; lines = []; _, box = boxes(D)
    for i in np.flatnonzero(q.values):
        r = D.loc[i]; f = lambda v, k: "" if v != v else f"{v:.{k}f}"; lines.append([pn[M.pool_of(r.competition)], r.season, r.day, r.home, r.away, int(r.neutral), .25 if r.competition == M.PRESEASON else 1, f"{r.hs:g}", f"{r.as_:g}", f(box[i, 0], 4), f(box[i, 1], 4), f(box[i, 2], 4)])
    import csv, io
    b = io.StringIO(); csv.writer(b, lineterminator="\n").writerows(lines); (out / "basketball_recent.csv.gz").write_bytes(gzip.compress(b.getvalue().encode("utf8"), mtime=0)); rnd = lambda v: [round(x, 5) for x in v] if isinstance(v, list) else round(v, 5)
    slim = {p: {k: {y: {**x, "prior": {t: rnd(v) for t, v in x["prior"].items() if max(np.abs(np.atleast_1d(v))) > .05}} for y, x in v.items() if y == "next" or int(y) >= 2025} for k, v in w.items()} for p, w in P.items()}
    dump(out / "basketball_free.json.gz", dict(version="refit 2026-12-25", complete_to=s["complete_to"], line_ups_to=s["line_ups_to"], travel_to=s["travel_to"], training_cutoff=s["cutoff"], state_date=state, pools=names, competitions=sorted(set(d.competition) - out_), neutral_ground=neutral_ground(d, out_), held_not_served=sorted(out_), priors=slim, ratings=s["ratings"], stack=stack, mix=s["mix"], trees=trees, sigma=sigma, edges=V.EDGES, typical={c: v for c, v in typical(d, X).items() if c not in out_}, availability=old["availability"], cities=old["cities"],
                                                features_main=MAIN, features_tree=MAIN + RIDGE, last_result=d.date.max(), aliases={p: v for p, v in aliases(d).items() if p in live}))
    dump(out / "state/models.json.gz", dict(rating_params={k: v.as_dict() for k, v in V.params().items()}, features=MAIN, gbm=gbm, sigma={k: {"comp": v["m"]["comp"]} for k, v in sigma.items()}, generic_comp=V.GENERIC_COMP, variants=V.VARIANTS))
    ctx, _ = boxes(D); p = V.params(); keep = keep.reset_index(drop=True); fin = V.full_state(keep, ctx, p); dump(out / "state/state_final.json.gz", fin); dump(out / "state/state_snapshot.json.gz", V.full_state(keep[keep.date < SNAP].reset_index(drop=True), ctx, p))
    rec = keep.loc[keep.date >= SNAP, ["date", "competition", "home", "away", "hs", "as_", "neutral", "stage", "season", "game_id", "undated"]].copy()
    for a in ("home", "away"): v = [ctx.get((g, t)) for g, t in zip(rec.game_id, rec[a])]; rec[a + "_poss"] = [round(x[0], 3) if x else "" for x in v]; rec[a + "_three"] = [round(x[1], 4) if x else "" for x in v]
    rec.to_csv(out / "state/recent_games.csv.gz", index=False, compression={"method": "gzip", "mtime": 0}, lineterminator="\n"); print("written to", out, round(time.time() - t0), "s")


def compare(out, served):
    """Largest difference between two exports, number by number (a refit on the same table should print differences near zero)."""
    out, served, worst = Path(out), Path(served), 0.0
    def numbers(o):
        if isinstance(o, dict):
            return [v for k in sorted(o) for v in numbers(o[k])]
        return [v for x in o for v in numbers(x)] if isinstance(o, list) else [float(o)] if isinstance(o, (int, float)) and o is not None else [float(len(str(o)))]
    for f in ("basketball_free.json.gz", "basketball_shapes.npz", "basketball_recent.csv.gz", "state/models.json.gz", "state/state_final.json.gz", "state/state_snapshot.json.gz", "state/recent_games.csv.gz"):
        a, b = (out / f).read_bytes(), (served / f).read_bytes()
        if f.endswith(".npz"):
            A, B = np.load(out / f), np.load(served / f); d = max(float(np.abs(A[k].astype(float) - B[k].astype(float)).max()) for k in B.files) if sorted(A.files) == sorted(B.files) else np.inf
        elif ".json" in f:
            A, B = (np.array(numbers(json.loads(gzip.decompress(x)))) for x in (a, b)); d = float(np.nanmax(np.abs(A - B))) if len(A) == len(B) else np.inf
        else: d = 0.0 if gzip.decompress(a) == gzip.decompress(b) else np.inf
        worst = max(worst, d); print(f"{f:32s} {'same bytes' if a == b else 'largest difference ' + format(d, '.3g')}")
    print("SAME MODEL" if worst < 1e-3 else "DIFFERENT")


if __name__ == "__main__":
    if sys.argv[1] == "compare": compare(*sys.argv[2:]); sys.exit()
    FOLDER = Path(sys.argv[2]); {"features": features, "walk": walk, "export": export}[sys.argv[1]](*sys.argv[3:])
