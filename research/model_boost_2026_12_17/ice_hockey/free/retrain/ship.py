"""Write the files predict_free.py and predict_leagues.py read, from a fitted run of engine.py (python engine.py final TABLE OUT).

Two blocks: "live" (everything fitted on every row of the table) prices games after the cutoff; "replay" (everything fitted before 1 January 2026) prices
earlier games of 2026, so a replayed game never sees its own year's later results. Part A of the plan keeps the file's old name "v4", part B "tuned"."""
import csv, gzip, io, json, pickle
from pathlib import Path
import numpy as np, pandas as pd
import engine as E

SNAP = E.dayno("2025-12-31")
CUT = "22 December 2026, 12:00 AM AEDT (2026-12-21T13:00Z)"
YEARS = {"2026": E.dayno("2026-01-01"), "2027": E.END}


def r6(x):
    return None if x is None else round(float(x), 6)


def raters(settings):
    base = {**E.FIXED, "w_win": 0.0, **settings[next(iter(settings))]}
    return {**base, "per_pool": settings}


def fit(d, tuned, W, name):
    """{block: raters, states, calibration, mix} for all leagues together."""
    pools, out = list(d.pool.unique()), {}
    A = {p: E.served_settings(p) for p in pools}
    for key, t in YEARS.items():
        B = {p: E.new_settings(tuned, p, t) for p in pools}
        blk = dict(raters={}, state={}, cal={}, mix={c: W[t, E.group(c)] for c in d.comp.unique()}, typical={})
        for part, q in (("v4", A), ("tuned", B)):
            F0, states = {}, {}
            old = (d.day <= SNAP).to_numpy() if key == "2026" else np.ones(len(d), bool)
            for p, x in d.groupby("pool", sort=False):
                f = E.ratings(x, q[p], extras=bool(E.EXTRA[name]))
                for k, v in f.items():
                    F0.setdefault(k, np.full(len(d), np.nan))[x.index.to_numpy()] = v
                y = x[old[x.index.to_numpy()]]
                if len(y):
                    states[p] = E.ratings(y, q[p], keep=True)[1]
            X = E.features(F0, d.stage.to_numpy(), E.EXTRA[name])
            cal = E.calibrate(d, F0, X, t)
            blk["cal"][part] = {c: {k: ([round(float(v), 6) for v in z] if k != "draw" else round(z, 6)) for k, z in v.items() if k != "n"} for c, v in cal.items()}
            blk["raters"][part] = raters(q)
            blk["state"][part] = dict(teams={p: {k: [r6(v) for v in s[:3]] + [int(s[3]), int(s[4])] + [r6(v) for v in s[5:]] for k, s in st["teams"].items()} for p, st in states.items()},
                                      pools={p: [r6(v) for v in st["pool"]] for p, st in states.items()})
            for tm in blk["state"][part]["teams"].values():
                for s in tm.values():
                    s[2] = None if s[2] is None else int(s[2])
            if part == "v4":
                for c in d.comp.unique():
                    w = (d.comp == c).to_numpy() & (d.day < t).to_numpy() & ~d.bounded.to_numpy()
                    r = np.concatenate([F0["rest_h"][w], F0["rest_a"][w]])
                    blk["typical"][c] = int(np.median(r[r < 15])) if (r < 15).any() else 2
        out[key] = blk
    return out


def pack(fitted, comps, d, state_day, full_day, version):
    pools = {E.POOL.get(c, c) for c in comps}
    cut = lambda s: dict(teams={p: v for p, v in s["teams"].items() if p in pools}, pools={p: v for p, v in s["pools"].items() if p in pools})
    rt = lambda b: {k: {**v, "per_pool": {p: q for p, q in v["per_pool"].items() if p in pools}} for k, v in b["raters"].items()}
    L, R = fitted["2027"], fitted["2026"]
    x = d[d.comp.isin(comps)]
    return dict(version=version, training_cutoff=CUT, state_date=str(pd.Timestamp(state_day, unit="D").date()), state_day=state_day, full_day=full_day, snapshot_day=SNAP,
                raters=rt(L), raters_replay=rt(R), final={k: cut(L["state"][k]) for k in L["state"]}, snapshot={k: cut(R["state"][k]) for k in R["state"]},
                cal={k: {y: {c: v for c, v in fitted[y]["cal"][k].items() if c in comps or c == "_pooled"} for y in YEARS} for k in ("v4", "tuned")},
                mix={**{c: L["mix"][c] for c in comps}, "_other": 0}, mix_replay={**{c: R["mix"].get(c, 0) for c in comps}, "_other": 0},
                typical_rest={c: L["typical"][c] for c in comps}, generic_rate=E.P["generic_rate"], generic_home=E.P["generic_home"],
                games={c: int((x.comp == c).sum()) for c in comps},
                through={c: int(y.day.max()) for c, y in x[~x.bounded].groupby("comp") if y.source.iloc[-1].startswith(("hockeyarchives", "wikipedia")) or y.day.max() < full_day - 14})      # pages that can lag behind, and leagues whose results stop


def recent(d, comps, timed):
    b = io.StringIO(); w = csv.writer(b, lineterminator="\n")
    w.writerow(("day comp stage home away neutral rh ra" + (" ts lo" if timed else " xh xa sh sa ts")).split())
    num = lambda v: "" if v != v else f"{v:g}"
    pools = {E.POOL.get(c, c) for c in comps}                 # a competition that shares its ratings brings the other one's games along
    for r in d[d.pool.isin(pools) & (d.day > SNAP)].itertuples():
        row = [r.day, r.comp, r.stage, r.home, r.away, r.neutral, int(r.reg_h), int(r.reg_a)]
        ts = "" if r.ts != r.ts else int(r.ts)
        w.writerow(row + ([ts, r.lo if r.bounded else ""] if timed else [num(r.xg_h), num(r.xg_a), num(r.sa_h), num(r.sa_a), ts]))
    return gzip.compress(b.getvalue().encode("utf8"), mtime=0)


def write(d, tuned, out, name="PLAIN"):
    """out must hold weights.json (compare.py) and served.json: the added leagues that passed."""
    out = Path(out)
    W = {(int(k.split("|")[0]), k.split("|")[1]): v for k, v in json.load(open(out / "weights.json")).items()}
    added = json.load(open(out / "served.json"))
    F0 = fit(d, tuned, W, name)
    P = out / "params"; P.mkdir(exist_ok=True)
    first = [c for c in E.P["mix"] if c != "_other" and (d.comp == c).any()]
    js = lambda x: gzip.compress(json.dumps(x, ensure_ascii=False).encode("utf8"), mtime=0)
    (P / "hockey_free.json.gz").write_bytes(js(pack(F0, first, d, E.dayno("2026-12-21"), E.dayno("2026-12-20"), "ice hockey free, full retrain, training cutoff " + CUT)))
    (P / "hockey_recent.csv.gz").write_bytes(recent(d, first, False))
    (P / "hockey_leagues.json.gz").write_bytes(js(pack(F0, added, d, E.dayno("2026-12-20"), E.dayno("2026-12-20"), "ice hockey leagues, full retrain, training cutoff " + CUT)))
    (P / "hockey_leagues_recent.csv.gz").write_bytes(recent(d, added, True))
    print("written", sorted(x.name for x in P.iterdir()), len(first), "+", len(added), "leagues")
