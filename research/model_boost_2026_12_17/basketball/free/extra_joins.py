"""Renamed teams (Part E of plan_20261223.md).   python extra_joins.py list|test|save|check DATA_FOLDER MAIN_TABLE
list: names proven to be one club, by the source's own club id -> DATA_FOLDER/joined_names.csv
test: the game-by-game rating with those names joined against the rating by name -> results/extra_joins.csv
save: for clubs with a name first seen since the committed start of 1 July 2025, their joined ratings day by day -> ../params/joined_teams.json.gz (ratings only; read by ../predict.py)"""
import gzip, json, sys
from datetime import date
from pathlib import Path
import numpy as np, pandas as pd
import extra_eval as E

HERE, D = Path(__file__).resolve().parent, Path(sys.argv[2]); E.D = D; M = E.M
# Read by eye before the test: the college feed used one number for two different schools (New York v Utica, Pennsylvania v Missouri, Phoenix v Texas).
NOT = {"Polytechnic University Polytech", "SUNY Poly Wildcats", "Baptist Bible College (PA) Defenders", "Mission Patriots", "Nelson Lions"}


def sides(t):
    c = ["date", "competition", "source", "team", "id", "opp", "hs", "as_"]
    x = pd.concat([t[["date", "competition", "source", a, f"{a}_id", b, "hs", "as_"]].set_axis(c, axis=1) for a, b in (("home", "away"), ("away", "home"))])
    x["pool"] = x.competition.map(M.pool_of); x["id"] = x.id.astype(str).replace({"nan": "", "None": ""}); return x


def clean(x, names):
    """The names never meet, never play on the same day, and are of one kind."""
    y = x[x.team.isin(names)]
    if y.opp.isin(names).any() or y.groupby("date").team.nunique().max() > 1: return False
    from importlib import util
    if not hasattr(clean, "kind"):
        s = util.spec_from_file_location("bkb_free_k", HERE / "predict_free.py"); m = util.module_from_spec(s); s.loader.exec_module(m); clean.kind = m._kind
    return len({clean.kind(n) for n in names}) == 1


def proven(t):
    x, out, bad = sides(t), [], []
    a = x[~x.id.isin(["", "0", "-1", "-2"])].copy(); a["src"] = a.source.str.split(":").str[0]
    for (pool, src, i), g in a.groupby(["pool", "src", "id"]):
        n = [q for q in g.team.unique() if q not in NOT]
        if len(n) > 1: (out if clean(x[x.pool == pool], set(n)) else bad).append((pool, "club id", f"{src} {i}", sorted(n)))
    span = x.groupby(["pool", "team"]).date.agg(["min", "max", "size"]); rows = []
    for pool, how, ref, names in out:
        last = max(names, key=lambda n: (span.loc[(pool, n), "max"], span.loc[(pool, n), "min"]))
        rows += [dict(pool=pool, club=last, name=n, first=span.loc[(pool, n), "min"], last=span.loc[(pool, n), "max"], games=int(span.loc[(pool, n), "size"]), proof=how, reference=ref) for n in names]
    r = pd.DataFrame(rows).drop_duplicates(["pool", "name"]); return r, bad


def table_(path):
    t = pd.read_parquet(path); t["day"] = t.date.map(E.od); t["neutral"] = pd.to_numeric(t.neutral, errors="coerce").fillna(0).astype(int); t["stage"] = t.stage.fillna("REG")
    return t.sort_values("day", kind="stable").reset_index(drop=True)


def test():
    t = table_(sys.argv[3]); J = pd.read_csv(D / "joined_names.csv"); to = {(r.pool, r.name): r.club for r in J.itertuples(index=False)}
    first = {(r.pool, r.name): r.first for r in J.itertuples(index=False)}; start = J.groupby(["pool", "club"])["first"].transform("min"); new = {(r.pool, r.name) for r, s in zip(J.itertuples(index=False), start) if r.first > s}
    P = {k: M.Params(**v) for k, v in json.loads((HERE.parent / "params/rating_params.json").read_text()).items()}; P = P if "nba" in P else P["final"]
    S, G, out = M.ScoreRater(P), M.ScoreRater(P), []; sg = E_sigma()
    for d, q in t.groupby("day", sort=True):
        q = list(q[["competition", "home", "away", "neutral", "season", "hs", "as_", "date"]].itertuples(index=False))
        for g in q:
            if g.date < "2022-07-01": break
            pool = M.pool_of(g.competition); f = [(pool, s) in new and 0 <= d - E.od(first[(pool, s)]) < 365 for s in (g.home, g.away)]
            if not any(f): continue
            ph, pa, rh, ra, cs = S.expect(g.competition, pool, g.home, g.away, bool(g.neutral), g.season); h = 0.0 if g.neutral else cs[1] / 2
            jh, ja = (G.team(pool, to[(pool, s)], g.season) if (pool, s) in to else r for s, r in zip((g.home, g.away), (rh, ra)))
            nh, na = cs[0] + h + jh[0] - ja[1], cs[0] - h + ja[0] - jh[1]; sd = sg(g.competition)
            out.append(dict(competition=g.competition, day=d, date=g.date, home=g.home, away=g.away, renamed="|".join(s for s, z in zip((g.home, g.away), f) if z), m=g.hs - g.as_, t=g.hs + g.as_, OLD_m=ph - pa, OLD_t=ph + pa,
                            NEW_m=nh - na, NEW_t=nh + na, OLD_sm=sd[0], NEW_sm=sd[0], OLD_st=sd[1], NEW_st=sd[1]))
        for g in q:
            pool = M.pool_of(g.competition); S.update(g.competition, pool, g.home, g.away, bool(g.neutral), g.season, d, g.hs, g.as_)
            G.update(g.competition, pool, to.get((pool, g.home), g.home), to.get((pool, g.away), g.away), bool(g.neutral), g.season, d, g.hs, g.as_)
    w = pd.DataFrame(out); w["period"] = np.where(w.date <= "2026-06-30", "choose", np.where(w.date <= "2026-12-15", "later", "after")); w.to_csv(D / "joins_walk.csv", index=False)
    w = w[w.period != "after"]; L = pd.concat([E.compare(q, "NEW", "OLD", k) for k, q in w.groupby(w.competition.map(M.klass))]); T = E.table(L, "E renamed teams: joined v split")
    T.round(5).to_csv(HERE / "results/extra_joins.csv", index=False, lineterminator="\n"); print(T.round(5).to_string()); w["klass"] = w.competition.str[11:]
    for v in ("OLD", "NEW"): w[f"{v}_err"] = (w.m - w[f"{v}_m"]).abs()
    print(w.groupby(["period", "klass"]).agg(games=("m", "size"), names=("renamed", "nunique"), err_split=("OLD_err", "mean"), err_joined=("NEW_err", "mean")).round(2).to_string())


def save():
    """The committed start of 1 July 2025 and the committed games since then, replayed with joined names. A row dated D holds games before D."""
    spec = __import__("importlib.util").util.spec_from_file_location("bkb_main_j", HERE.parent / "predict.py"); P = __import__("importlib.util").util.module_from_spec(spec); spec.loader.exec_module(P); m = P.M
    J = pd.read_csv(D / "joined_names.csv"); J = J[J.groupby(["pool", "club"])["first"].transform("max") >= P.SNAP_DATE].sort_values(["last", "first"], ascending=False)
    A = pd.read_csv(D / "joined_names.csv").sort_values("last"); A = A[~A.club.isin(set(J.club))]; newest = A.groupby(["pool", "club"]).name.last(); old_names = {}
    for r in A.itertuples():
        if r.name != newest[r.pool, r.club]: old_names.setdefault(r.pool, {})[r.name] = newest[r.pool, r.club]
    names = {p: {c: list(q["name"]) for c, q in x.groupby("club", sort=True)} for p, x in J.groupby("pool")}; to = {(p, n): c for p, v in names.items() for c, N in v.items() for n in N}
    blob, par = P._load(False), P._params(P._models(), "rating_params"); R = {k: P._rater_from(blob, k, P._scaled(par, f)) for k, f in (("main", 1), ("fast", 2.5), ("slow", .4))}; ctx = P._ctx_from(blob)
    for p, v in names.items():
        for c, N in v.items():
            have = [n for n in N if n in R["main"].teams.get(p, {})]
            if not have: continue
            old = max(have, key=lambda n: R["main"].teams[p][n][4])                 # the entry that played last before 1 July 2025
            for r in R.values():
                e = r.teams[p][old]; [r.teams[p].pop(n, None) for n in N]; r.teams[p][c] = e
            x = ctx.get((p, old)); [ctx.pop((p, n), None) for n in N]
            if x is not None: ctx[(p, c)] = x
    g = P._recent_games("9999"); box = {}
    for q in g:
        p = m.pool_of(q["competition"]); q["home"], q["away"] = (to.get((p, q[s]), q[s]) for s in ("home", "away"))
        for s in ("home", "away"):
            if q[s + "_poss"]: box[(q["game_id"], q[s])] = (float(q[s + "_poss"]), float(q[s + "_three"]))
    d = pd.DataFrame(g); d["day"] = d.date.map(E.od); d["season"] = d.season.astype(int); d["hs"] = d.hs.astype(float); d["as_"] = d.as_.astype(float); d["neutral"] = d.neutral.astype(int); out = {p: {c: [] for c in v} for p, v in names.items()}

    def row(p, c, day):
        if c not in R["main"].teams.get(p, {}): return
        x = ctx.get((p, c)); num = lambda v: None if v != v else round(v, 5)
        out[p][c].append([day, *([round(v, 5) for v in R[k].teams[p][c]] for k in ("main", "fast", "slow")), None if x is None else [x["last"], x["recent"], x["road"], round(x["form"], 5), num(x["pace"]), num(x["three"])]])
    for p, v in names.items():
        for c in v: row(p, c, E.od(P.SNAP_DATE))
    for day, q in d.groupby("day", sort=True):
        m.run(q, None, box=box, rater=R["main"], ctx=ctx); [m.run(q, None, collect=False, rater=R[k]) for k in ("fast", "slow")]
        for p, t in {(m.pool_of(a), b) for a, b in [*zip(q.competition, q.home), *zip(q.competition, q.away)]}:
            if t in names.get(p, {}): row(p, t, int(day) + 1)
    with open(HERE.parent / "params/joined_teams.json.gz", "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as z:
        z.write(json.dumps(dict(names=names, rows=out, old=old_names), ensure_ascii=False, separators=(",", ":"), default=lambda v: v.item()).encode("utf8"))
    print({p: len(v) for p, v in names.items()}, "clubs;", sum(len(r) for v in out.values() for r in v.values()), "rows;", (HERE.parent / "params/joined_teams.json.gz").stat().st_size, "bytes")


def check():
    """The full free model with and without the joins, replayed from 2 January 2026 on games with a side in its first 12 months under a new name -> results/extra_joins_check.csv"""
    spec = __import__("importlib.util").util.spec_from_file_location("bkb_free_j", HERE / "predict_free.py"); F = __import__("importlib.util").util.module_from_spec(spec); spec.loader.exec_module(F); P = F._main
    J = pd.read_csv(D / "joined_names.csv"); J = J[J["first"] > J.groupby(["pool", "club"])["first"].transform("min")]; new = {(r[0], r[2]): r[3] for r in J.itertuples(index=False)}; on, out, why = P._joins, [], {}
    for g in sorted(P._recent_games("2026-12-16"), key=lambda g: g["date"]):
        pool = M.pool_of(g["competition"]); d = E.od(g["date"])
        if g["date"] < "2026-01-02" or not any((pool, g[s]) in new and 0 <= d - E.od(new[(pool, g[s])]) < 365 for s in ("home", "away")): continue
        x = dict(sport="Basketball", competition=g["competition"].split("/", 1)[1], home=g["home"], away=g["away"], scheduled_start=g["date"], neutral=g["neutral"] == "1"); r = dict(competition=g["competition"], day=d, date=g["date"], home=g["home"], away=g["away"], m=float(g["hs"]) - float(g["as_"]), t=float(g["hs"]) + float(g["as_"]))
        try:
            for v, f in (("NEW", on), ("OLD", lambda: ({}, {}))):
                P._joins = f; S = F._means(x, g["date"]); r |= {f"{v}_m": S["mu"][0], f"{v}_t": S["mu"][1], f"{v}_sm": S["sd"][0], f"{v}_st": S["sd"][1]}
            if S["label"] not in F._extra.info()["leagues"]: out.append(r)
        except F.Refuse as e: why[str(e)[:40]] = why.get(str(e)[:40], 0) + 1
    P._joins = on; w = pd.DataFrame(out); w["period"] = np.where(w.date <= "2026-06-30", "choose", "later"); w.to_csv(D / "joins_check.csv", index=False)
    T = E.table(pd.concat([E.compare(q, "NEW", "OLD", k) for k, q in w.groupby(w.competition.map(M.klass))]), "E check: free model with v without joins"); T.round(5).to_csv(HERE / "results/extra_joins_check.csv", index=False, lineterminator="\n")
    print(T.round(5).to_string()); print(w.groupby(["period", "competition"]).size().to_string()); print("refused", why)


def E_sigma():
    s = json.loads(gzip.decompress((HERE.parent / "params/models.json.gz").read_bytes()))["sigma"]["final"]; return lambda c: s["comp"].get(c, s["class"][M.klass(c)])


if __name__ == "__main__":
    if sys.argv[1] == "list":
        r, bad = proven(pd.read_parquet(sys.argv[3])); r.to_csv(D / "joined_names.csv", index=False)
        print(len(r), "names,", r.groupby(["pool", "club"]).ngroups, "clubs"); print(r.groupby(["pool", "proof"]).agg(names=("name", "size"), clubs=("club", "nunique")).to_string()); print("left split, the names meet, share a day or differ in kind:", *bad, sep="\n  ")
    else: {"test": test, "save": save, "check": check}[sys.argv[1]]()
