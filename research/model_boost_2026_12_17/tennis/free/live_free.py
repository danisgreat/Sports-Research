"""Fit the chosen chain on the last seasons and write the small serving files.   python live_free.py D1 exact [state] [--params FOLDER]
("state" keeps the fitted parameters and only rewrites the rating state.) Output (free/params): free_params.json, free_state_*.csv.gz, free_events.csv.gz, free_people.csv.gz"""
from __future__ import annotations

import csv
import gzip
import io
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

import folds_free as FF
import free_core as C
import stage2 as S2
from predict_free import words
from train_free import HERE, OUT, elo, last_day, load, match_tuples, online

SNAPS = ("2026-07-01", "2026-10-01", str(last_day().date() + pd.Timedelta(days=1)))
FIT_DAY = last_day().date() + pd.Timedelta(days=1)  # results known by the owner's cut-off
CUTOFF = {"utc": "2026-12-21T13:00:00Z", "text": "the training cut-off, 22 December 2026, 12:00 AM AEDT (2026-12-21 13:00 UTC)"}
PARAMS = Path(sys.argv[sys.argv.index("--params") + 1]) if "--params" in sys.argv else HERE / "params"
# groups whose results have holes since that day: no permitted source lists every match (data/tennis, count of missing first rounds)
PARTLY = {"M0": "2026-06-08", "W0": "2026-06-08"}


def write(name, rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    with open(PARAMS / name, "wb") as fp, gzip.GzipFile(filename="", mode="wb", fileobj=fp, mtime=0, compresslevel=9) as z:
        z.write(buf.getvalue().encode("utf8"))
    print(name, len(rows), round((PARAMS / name).stat().st_size / 1e6, 2), "MB")


def trees(f):
    """Final trees on the last seven seasons -> free_trees.npz, checked against LightGBM's own prediction."""
    import free_trees as FT
    import gbm_free as GB
    rng = np.random.default_rng(4)
    m, t = GB.train(f, GB.rows_before(f, FIT_DAY.toordinal(), rng), rng)
    P = {"m": FT.pack(m), "t": FT.pack(t)}
    np.savez_compressed(PARAMS / "free_trees.npz", **{f"{k}_{a}": v for k, q in P.items() for a, v in q.items()})
    X = FT.columns(f.sample(300, random_state=2))
    gap = max(np.abs(FT.evaluate(P["m"], X) - m.predict(X)).max(), np.abs(FT.evaluate(P["t"], X) - t.predict(X)).max())
    print("trees", round((PARAMS / "free_trees.npz").stat().st_size / 1e6, 2), "MB; largest gap to LightGBM", gap)
    assert gap < 1e-4


def fit(name, tag):
    spec = FF.SPECS[name]
    f = pd.read_parquet(OUT / f"feats{tag}.parquet")
    if "gbm" in spec:
        trees(f)
        z = np.load(OUT / f"gbm{tag}.npz")  # out-of-sample tree predictions, year by year
        f["gbm_m"], f["gbm_t"] = z["m"], z["t"]
    f = FF.with_derived(f, spec)
    F = FF.arrays(f)
    G = {k: np.ascontiguousarray(np.transpose(np.asarray(S2.build_grid(*k)), (2, 3, 0, 1))) for k in S2.FORMATS}
    last = json.loads((OUT / f"fits_{name}{tag}.json").read_text())
    names, th0 = last["names"], np.asarray(last["years"]["2026"]["theta"])
    day, known = f.day_ord.to_numpy(), f.known_ord.to_numpy()
    tr = np.flatnonzero(f.usable.to_numpy() & (known <= FIT_DAY.toordinal())
                        & (day >= FIT_DAY.replace(year=FIT_DAY.year - FF.LOOKBACK).toordinal()))
    if len(tr) > FF.NMAX:
        tr = np.sort(np.random.default_rng(20261222).choice(tr, FF.NMAX, replace=False))
    th, info = FF.fit_chain(f, F, names, spec, tr, G, th0)
    s3 = FF.fit_sets(f, F, names, spec, th, tr, FF.Grids())
    typ = {}
    m = f[(f.date_kind == "MATCH") & f.usable & (f.day_ord >= date(2023, 1, 1).toordinal())]
    for (w, g), q in m.groupby(["W", "lg"]):
        rest = np.round(np.expm1(np.r_[q.a_lnrest, q.b_lnrest]))
        typ[f"{w}{g}"] = {"rest": int(np.median(rest)), "n7": float(np.median(np.r_[q.a_n7, q.b_n7])),
                          "streak": float(np.median(np.r_[q.a_streak, q.b_streak])), "matches": len(q)}
    for w in (0, 1):  # a level without match-dated rows (men's Challenger) takes the other tour's value for that level
        for g in range(4):
            if typ.get(f"{w}{g}", {"matches": 0})["matches"] < 200:
                typ[f"{w}{g}"] = dict(typ[f"{1 - w}{g}"], borrowed=True)
    print(info, typ)
    return {"name": name, "spec": sorted(spec), "names": names, "theta": [float(f"{x:.8g}") for x in th],
            "sets": {str(k): np.round(v, 8).tolist() for k, v in s3.items()}, "fit": info, "fit_day": str(FIT_DAY),
            "typical_load": typ, "elo": elo(), "cutoff": CUTOFF}


def places(t):
    """Event-name words -> surface counts, separately for tour, Challenger/125 and ITF events (last four seasons)."""
    u = t[(t.day >= "2023-01-01") & t.surface.isin(list(C.SURF)) & (t.level != "D")]
    u = u.assign(cls=np.where(u.level.isin(["CH", "CHQ", "W125", "W125Q"]), "C", np.where(u.level.isin(["ITF", "UTR"]), "I", "T")))
    g = u.groupby(["tour", "cls", "tourney_name", "surface"]).agg(n=("day", "size"), last=("day", "max")).reset_index()
    acc = {}
    for r in g.itertuples():
        for w in set(words(r.tourney_name)):
            a = acc.setdefault((r.tour, r.cls, w, r.surface), [0, 0])
            a[0] += r.n
            a[1] = max(a[1], r.last.year)
    write("free_places.csv.gz", [dict(tour=a, cls=b, word=w, surface=s, n=n, last=y) for (a, b, w, s), (n, y) in sorted(acc.items())])


def main(name, exact=False):
    PARAMS.mkdir(exist_ok=True, parents=True)
    P = fit(name, "_exact" if exact else "") if "state" not in sys.argv else json.loads((PARAMS / "free_params.json").read_text())
    t = load(exact)
    snaps = {date.fromisoformat(s).toordinal(): s for s in SNAPS}
    P["snapshots"] = []

    td, saved = t.day_ord.to_numpy(), {}

    def take(d, O):
        s = (td <= d) & (td > d - 60)  # debutants whose first result is not known yet keep their starting rating
        new = set(t.tour[s] + "|" + t.pa[s]) | set(t.tour[s] + "|" + t.pb[s])
        saved[d] = {k: O.save_row(k, d, d - min(snaps) + 365) for k, p in O.R.players.items()
                    if (p.n == 0 and k in new) or (p.n and d - p.last <= 3000)}
        P["snapshots"].append({"date": snaps[d], "ord": d, "file": f"free_state_{snaps[d]}.csv.gz", "ctx": O.context(), "players": len(saved[d])})

    places(t)
    online(t, checkpoints=list(snaps), take=take)
    # players without a new result between the saved dates are stored once
    a, *rest = saved.values()
    same = sorted(k for k in a if all(k in b and b[k] == a[k] for b in rest))
    write("free_state_quiet.csv.gz", [a[k] for k in same])
    for s in P["snapshots"]:
        write(s["file"], [saved[s["ord"]][k] for k in sorted(set(saved[s["ord"]]) - set(same))])
    first = min(snaps)
    sel = np.flatnonzero((t.known_ord.to_numpy() > first) | (t.day_ord.to_numpy() >= first - 91))
    rows, T = [], match_tuples(t.iloc[sel])
    for known, r in zip(t.known_ord.to_numpy()[sel], zip(*T)):
        ka, kb, _, surf, level, day, aw, ga, gb, ns, ntb, sa, sb, ok, wo, giva, givb, dec = r
        sa, sb = sa or ("", ""), sb or ("", "")
        i = lambda x: "" if x == "" else int(x)  # noqa: E731
        rows.append({"known": int(known), "day": int(day), "a": ka, "b": kb, "surface": surf, "level": level, "aw": int(aw),
                     "ga": int(ga), "gb": int(gb), "ns": int(ns), "tb": int(ntb), "wa": i(sa[0]), "na": i(sa[1]),
                     "wb": i(sb[0]), "nb": i(sb[1]), "f": "".join(str(int(x)) for x in (ok, wo, giva, givb, dec))})
    write("free_events.csv.gz", rows)
    b = pd.read_parquet(OUT / "births.parquet").birth
    u = t[t.source.isin(["tml", "sackmann"]) & (t.day_ord >= first - 60)]
    td = pd.to_datetime(u.tdate).map(pd.Timestamp.toordinal)
    R = pd.concat([pd.DataFrame({"k": u.tour + "|" + u[c], "td": td, "r": u[r].where(u[r] > 0, -1).fillna(-1).astype(int)})
                   for c, r in (("pa", "a_rank"), ("pb", "b_rank"))])
    R = R.groupby(["k", "td"]).r.last().reset_index()
    rk = {k: ";".join(f"{a}:{c}" for a, c in zip(q.td, q.r)) for k, q in R.groupby("k")}
    act = set(rk).union(*saved.values())
    write("free_people.csv.gz", [{"key": k, "birth": f"{b[k]:.2f}" if k in b.index else "", "ranks": rk.get(k, "")}
                                 for k in sorted(act)])
    (PARAMS / "free_params.json").write_text(json.dumps(P))
    if "place" in P["spec"]:
        import derived
        import place_free
        f = pd.read_parquet(OUT / f"feats{'_exact' if exact else ''}.parquet", columns=["row_id", "gelo_diff", "ctx_gps", "ctx_tbr", "ctx_sv", "gps_sum", "tbr_sum", "sr_sum"])
        assert (f.row_id.to_numpy() == t.row_id.to_numpy()).all()
        for n, q in zip(("free_place", "free_place_events", "free_home"), place_free.export(t, f, derived.nations(pd.read_csv(OUT / "alias.csv")), first, act)):
            write(n + ".csv.gz", q)
    if (OUT / "alias.csv").exists():
        names_and_log(t)


def names_and_log(t):
    """Spellings, and how far the results go (../refresh/refresh_free.py keeps both up to date)."""
    al = pd.read_csv(OUT / "alias.csv").fillna("")
    write("free_alias.csv.gz", al.sort_values(["tour", "alias"]).to_dict("records"))
    end = str(last_day().date())
    log = {"end": end, "known": CUTOFF["text"], "cutoff_utc": CUTOFF["utc"], "complete": {f"{w}{g}": end for w in "MW" for g in range(4)},
           "partly": PARTLY, "runs": []}
    n = int(t.private_only.sum()) if "private_only" in t else 0
    log["private_rows"] = n  # more than 0: these files hold results of a site that allows private use only; never put them in a shared copy
    if n:
        (PARAMS / "PRIVATE_DO_NOT_SHARE.txt").write_text(
            f"These model files were made with {n} results of umpiry.com, whose terms allow personal, non-commercial use only.\n"
            "Do not put this folder on GitHub, Drive or in any shared package.  The same model without them: refit.py --no-private.\n")
    (PARAMS / "free_refresh.json").write_bytes(json.dumps(log, indent=0, sort_keys=True).encode())
    assert t.day.max() <= last_day()


if __name__ == "__main__":
    main(sys.argv[1], "exact" in sys.argv)
