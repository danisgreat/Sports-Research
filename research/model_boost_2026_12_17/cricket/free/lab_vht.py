"""May Vijay Hazare Trophy (VHT) innings totals be served? The rule is in plan_20261223.md. Research only; one candidate, nothing is tuned.

    python lab_vht.py table      ratings replayed with the VHT rows; features of every VHT innings, frozen at the season start and daily
    python lab_vht.py score      results/vht_serve_20261223.csv and the verdict"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

import lab_run as X
import lab_tables as T

M, L = T.M, T.L
CSV = [T.DATA / "vht_wikipedia_20261223.csv"]                        # Wikipedia only: Flashscore's terms forbid using its rows
SAME = {"Jammu and Kashmir": "Jammu & Kashmir", "Hyderabad": "Hyderabad (India)"}      # the names the SMAT ratings use
CHOOSE = ("2016-17", "2017-18", "2018-19", "2019-20", "2020-21")
LATER = ("2021-22", "2022-23", "2023-24", "2024-25", "2025-26")
EXAM = "2026-27"
KEY = "ODI_total"


def matches(exam=False):
    """One row per usable match: score agrees with its own stated result, full length, no rain rule. exam: this season, already inspected."""
    d = pd.concat([pd.read_csv(p, encoding="utf8") for p in CSV], ignore_index=True)
    d = d[d.status.eq("complete") & d.season.eq(EXAM).eq(exam)].assign(date=lambda x: pd.to_datetime(x.date))
    assert not d.duplicated(["date", "batted_first"]).any() and not d.duplicated(["date", "batted_second"]).any()
    return d.sort_values(["date", "batted_first"], kind="stable").reset_index(drop=True)


def rows(w, inn):
    """Innings rows as lab_tables.smat_rows makes them: totals, wickets, balls; no over-by-over runs and no players."""
    import data as DA
    balls = lambda o: int(o) * 6 + round((o % 1) * 10)
    base = {c: None for c in inn.columns} | dict(fmt="ODI", gender="male", team_type="club", comp="VHT", event="Vijay Hazare Trophy", bpo=6, sched_overs=50)
    base |= {k: v for k, v in inn[(inn.fmt == "ODI") & (inn.team_type == "club") & (inn.gender == "male")].iloc[-1].to_dict().items() if base.get(k) is None}
    out = []
    for n, r in enumerate(w.itertuples()):
        a, b = (SAME.get(x, x) for x in (r.batted_first, r.batted_second))
        for k, (bat, bowl, tot, wk, ov) in enumerate(((a, b, r.runs_first, r.wkts_first, r.overs_first), (b, a, r.runs_second, r.wkts_second, r.overs_second)), 1):
            out.append(dict(base, match_id=f"vht_{r.season}_{n:04d}", date=r.date, season=r.season, venue="" if pd.isna(r.venue) else str(r.venue), city="", inns=k, bat=bat, bowl=bowl,
                            toss_winner="", toss_decision="", total=int(tot), wkts=int(wk), legal_balls=balls(ov), last_over=int(np.ceil(ov)), target_runs=np.nan if k == 1 else int(r.runs_first) + 1,
                            target_overs=np.nan if k == 1 else 50, winner="", result="", method="", n_players=11, cum_runs=[], cum_wkts=[], xi_bat=[], xi_bowl=[]))
    d = DA.settle(pd.DataFrame(out))
    for c in [c for c in d.columns if c.startswith("valid_o")]:
        d[c] = False
    return d[inn.columns]


def replay(inn, pl, freeze, comp="VHT"):
    """Online ratings over everything; features of the rows of comp (a) as of the first day of their season and (b) as of their own day. Returns both and the final state."""
    state = M.blank_state()
    inn = inn.sort_values(["date", "match_id", "inns"]).reset_index(drop=True)
    meta = inn[["match_id", "comp", "fmt"]].drop_duplicates("match_id").set_index("match_id")
    pl = pl[pl.match_id.isin(meta.index)].copy()
    pl["comp"], pl["fmt"] = meta.comp.reindex(pl.match_id).to_numpy(), meta.fmt.reindex(pl.match_id).to_numpy()
    by_day = {d: g.to_dict("records") for d, g in pl.groupby(pl.date.map(lambda t: t.toordinal()))}
    odi, hun = inn.fmt.eq("ODI"), inn.fmt.eq("HUN")
    yp = np.select([odi, hun], [inn.y_o10, inn.y_o5], inn.y_o6)
    vp = np.select([odi, hun], [inn.valid_o10, inn.valid_o5], inn.valid_o6).astype(bool)
    recs = inn.assign(day=inn.date.map(lambda t: t.toordinal()), y_p=yp, valid_p=vp, intl=inn.team_type.eq("international")).to_dict("records")
    mine = [i for i, r in enumerate(recs) if r["comp"] == comp]
    season, F, D = {}, {}, {}
    for i in mine:
        season.setdefault(recs[i]["season"], []).append(i)
    start = {recs[v[0]]["day"]: v for v in season.values()}
    i = 0
    while i < len(recs):
        j, day = i, recs[i]["day"]
        while j < len(recs) and recs[j]["day"] == day:
            j += 1
        if freeze and day in start:
            for q in start[day]:
                F[q] = M.features(state, recs[q])
        for q in range(i, j):
            if recs[q]["comp"] == comp:
                D[q] = M.features(state, recs[q])
        M.update(state, recs[i:j], by_day.get(day))
        i = j
    base = inn.iloc[mine].drop(columns=["cum_runs", "cum_wkts", "xi_bat", "xi_bowl"]).reset_index(drop=True)
    return [pd.concat([base, pd.DataFrame([H[q] for q in mine], columns=M.FEATURES)], axis=1) for H in ((F, D) if freeze else (D,))], state


def table():
    inn, pl = pd.read_parquet(L.PRIV / "innings.parquet"), pd.read_parquet(L.PRIV / "players.parquet")
    inn["match_id"], pl["match_id"] = inn.match_id.astype(str), pl.match_id.astype(str)
    add = rows(pd.concat([matches(), matches(True)], ignore_index=True), inn)
    clash = set(add.bat) & set(inn[(inn.fmt == "ODI") & (inn.gender == "male")].bat)
    print("VHT rows", len(add), "| names already used by other men's one-day sides:", clash, flush=True)
    assert not clash
    (F, D), _ = replay(pd.concat([inn, add], ignore_index=True), pl, True)
    seen = {}
    for s in sorted(F.season.unique()):                          # the usual gap, known before the season
        r = np.concatenate([D.loc[D.season < s, c].to_numpy(float) for c in ("rest_bat", "rest_bowl")])
        r = r[r < 30]
        seen[s] = float(np.median(r)) if len(r) >= 20 else 2.0
        q = F.season.eq(s)
        for c in ("rest_bat", "rest_bowl"):
            F.loc[q & F[c].lt(60), c] = seen[s]
    print("usual gap", seen, flush=True)
    F.to_parquet(X.OUT / "vht_frozen.parquet"), D.to_parquet(X.OUT / "vht_daily.parquet")


def parts():
    """Year-Y spread and chase settings of the served one-day total (fitted on Cricsheet only, before Y)."""
    K = X.K2(X.table("A"), KEY)
    f, c, _ = K.means("", 300.0)
    out, start = {}, (0.0, 0.2, 1.0)
    for Y in range(2016, 2027):
        D = K.dist(f, c, Y, False)
        start = K.fit_chase(D, f, c, Y, X.SPEC[KEY]["chase"], start)
        out[Y] = (D["*"], tuple(start))
    return out, K.ov


def probs(d, par, ov, u, t, LL):
    """Order unknown: half batting first, half chasing. u: own mean, t: the other side's mean."""
    tab = d.setdefault("tab", L.dist_table(d))
    a = L.p_first(tab, u, L.sd_of(d, u), LL)
    v = u + par[0]
    return 0.5 * (a + L.p_chase(tab, t, L.sd_of(d, t), v, L.sd_of(d, v) * par[2], par[1], ov, LL))


def lines(d, par, ov, u, t):
    lo, hi = np.zeros((len(u), 5)), np.full((len(u), 5), 600.0)
    for _ in range(13):
        m = (lo + hi) / 2
        up = probs(d, par, ov, u, t, m) > np.array(L.QL)[None, :]
        lo, hi = np.where(up, m, lo), np.where(up, hi, m)
    return np.floor((lo + hi) / 2) + 0.5


def forecast(F, P, ov, level):
    """Every innings of table F: outcome, forecast mean, and the probabilities of the forecast, the average level (b) and VHT's own average (c) on two line sets."""
    chosen, out = L.committed()["chosen"][KEY], []
    settled = F[F.inns.eq(1)].set_index("match_id").valid_total
    order = {m: i for i, m in enumerate(F[F.inns.eq(1)].match_id)}
    first = F[F.inns.eq(1)]
    for s, g in F.groupby("season", sort=True):
        g = g.sort_values(["match_id", "inns"]).reset_index(drop=True)
        d0 = g.date.min()
        Y = d0.year
        if Y < 2016:
            continue
        m = json.loads((L.PRIV / "wf_models" / f"{KEY}_{Y}.json").read_text())[chosen]
        cols = g.assign(inns2=0.0)[m["cols"]].to_numpy(float)
        u = L.M.predict_mean(m, cols)
        t = u.reshape(-1, 2)[:, ::-1].ravel()                    # the other innings of the same match
        d, par = P[Y]
        b = np.full(len(g), level(d0))
        own = first[(first.season < s)]
        c = np.full(len(g), own[own.season.isin(sorted(own.season.unique())[-2:])].total.mean())
        for ls, (x, y) in {"own": (u, t), "average": (b, b)}.items():
            LL = lines(d, par, ov, x, y)
            q = {k: probs(d, par, ov, *v, LL) for k, v in {"p": (u, t), "b": (b, b), "c": (c, c)}.items()}
            for i in range(5):
                out.append(pd.DataFrame(dict(season=s, mid=g.match_id, inns=g.inns, y=g.total, mean=u, level=b, own=c, lineset=ls, k=i, line=LL[:, i], p=q["p"][:, i], b=q["b"][:, i], c=q["c"][:, i],
                                             old_enough=[order[z] >= 25 for z in g.match_id], ok=[bool(settled[z]) for z in g.match_id])))
    o = pd.concat(out, ignore_index=True)
    return o[o.ok & o.old_enough].assign(hit=lambda x: (x.y > x.line).astype(float))


def wide(o, col):
    return o.sort_values(["mid", "inns", "k"])[col].to_numpy().reshape(-1, 5)


def gap(o, reps=4000):
    """95% interval of (share over minus forecast), whole matches resampled."""
    m = (o.hit - o.p).groupby(o.mid).mean().to_numpy()
    r = np.random.default_rng(3)
    return m.mean(), *np.quantile([m[r.integers(0, len(m), len(m))].mean() for _ in range(reps)], [.025, .975])


def score(name="vht_serve_20261223.csv", n=None, tag="vht", gender="male"):
    inn = pd.read_parquet(L.PRIV / "innings.parquet", columns=["date", "fmt", "gender", "inns", "valid_total", "total"])
    inn = inn[inn.fmt.eq(KEY.split("_")[0]) & inn.gender.eq(gender) & inn.inns.eq(1) & inn.valid_total]
    level = lambda d0: float(inn[(inn.date < d0) & (inn.date >= d0 - pd.DateOffset(years=3))].total.mean())
    P, ov = parts()
    out, res = [], {}
    for how in ("frozen", "daily"):
        o = forecast(pd.read_parquet(X.OUT / f"{tag}_{how}.parquet"), P, ov, level)
        o.to_parquet(X.OUT / f"{tag}_scored_{how}.parquet")
        sets = {"choosing 2016-17 to 2020-21": o.season.isin(CHOOSE), "later 2021-22 to 2025-26": o.season.isin(LATER), "all held out": ~o.season.eq(EXAM)}
        sets |= {s: o.season.eq(s) for s in sorted(o.season.unique())}
        for nm, r in sets.items():
            for ls in ("own", "average"):
                q = o[r & o.lineset.eq(ls)]
                p, h, g = np.clip(wide(q, "p"), 1e-4, 1 - 1e-4), wide(q, "hit"), wide(q, "mid")[:, 0]
                rec = dict(ratings=how, period=nm + (" (already inspected)" if nm == EXAM else ""), lines=ls, matches=len(np.unique(g)), runs=q.y.mean(), mean=q["mean"].mean(), avg_level=q.level.mean(), logloss=X.SC.logloss(p, h).mean())
                for k, z in (("a", np.full_like(p, 0.5)), ("b", np.clip(wide(q, "b"), 1e-4, 1 - 1e-4)), ("c", np.clip(wide(q, "c"), 1e-4, 1 - 1e-4))):
                    e = X.paired(p, z, h, g)
                    rec |= {f"vs_{k}": e["diff"], f"{k}_lo": e["lo95"], f"{k}_hi": e["hi95"]}
                rec["gap"], rec["gap_lo"], rec["gap_hi"] = gap(q)
                rec["slope"] = X.SC.slope(p.ravel(), h.ravel())[0]
                out.append(rec)
                res[how, nm, ls] = rec
    d = pd.DataFrame(out).round(4)
    d.to_csv(X.HERE / "results" / name, index=False)
    print(d.to_string())
    A, B = ([res["frozen", n, s] for s in ("own", "average")] for n in ("choosing 2016-17 to 2020-21", "later 2021-22 to 2025-26"))
    C, Z = res["frozen", "all held out", "own"], res.get(("frozen", "2025-26", "own"))              # no such season: condition 5 cannot be met
    n = len(matches()) if n is None else n
    rule = {"1 settled first innings >= 60": n >= 60, "2 choosing seasons better than (a) and (b)": all(x["a_hi"] < 0 and x["b_hi"] < 0 for x in A),
            "3 later seasons not worse": all(x["vs_a"] < 0 and x["vs_b"] < 0 for x in B),
            "4 calibration, all held out": C["gap_lo"] <= 0 <= C["gap_hi"] and C["slope"] >= 0.6 and C["logloss"] < 0.693, "5 calibration 2025-26": Z is not None and Z["gap_lo"] <= 0 <= Z["gap_hi"]}
    print(n, "settled matches on file"), [print(k, "PASS" if v else "FAIL") for k, v in rule.items()]
    print("ALL FIVE MET" if all(rule.values()) else "NOT MET")
    return rule


if __name__ == "__main__":
    {"table": table, "score": score}[sys.argv[1]]()
