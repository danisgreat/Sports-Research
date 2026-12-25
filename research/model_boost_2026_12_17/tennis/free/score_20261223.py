"""Scores the variants of plan_20261223.md with the shared scorer (score_free.py's rows, whole-match bootstrap).

    python score_20261223.py REF_DIR REF_TAG NEW_DIR NEW_TAG [--same]     DIR = the folder with table.parquet, feats and pred files
Rows: matches in both files.  A match is left out when the reference already knew its result through a second copy under another
spelling (only when the two tables differ).  Prints every family for 2018-2022, 2023-2026 and slices; --out writes a csv."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[3] / "harness")]
import score as H  # noqa: E402
import score_free as SF  # noqa: E402

LAST_DAY = 739965  # 15 December 2026: later matches were already inspected or are unseen, and must never enter a comparison
FACTS = ["row_id", "ga", "gb", "a_won", "best_of", "lg", "W", "day_ord", "known_ord", "surf", "ln_n_a", "ln_n_b", "date_kind"]


def in_period(f, from_day=0):
    """The row ids that may be scored: from from_day up to LAST_DAY."""
    return set(f.index[(f.day_ord >= from_day) & (f.day_ord <= LAST_DAY)])


def no_late(f, ids):
    """Stops the run when a match after LAST_DAY is about to be scored."""
    d = f.day_ord.reindex(list(ids))
    if d.isna().any() or (len(d) and d.max() > LAST_DAY):
        raise ValueError(f"{int((~(d <= LAST_DAY)).sum())} matches after 15 December 2026 (or without a day) in the scored rows")


NEW_IDS = 15_000_000  # from here up a row_id is given out again at every build of the table (extend.py)


def same_rows(ref, new, fr, fn):
    """{row_id in `new`: (row_id in `ref`, sides swapped)} for the same match: the same id, or for re-numbered rows the same winner, loser
    and set scores (names after the new alias list) at most 16 days apart.  Matches that only one table has are not in it."""
    al = pd.read_csv(Path(new) / "alias.csv")
    m = {f"{a}|{b}": f"{a}|{c}" for a, b, c in zip(al.tour, al.alias, al.key)}
    q = []
    for d, f in ((ref, fr), (new, fn)):
        t = pd.read_parquet(Path(d) / "table.parquet", columns=["row_id", "tour", "pa", "pb", "a_won", "sets_str"]).set_index("row_id")
        for c in ("pa", "pb"):
            t[c] = (t.tour + "|" + t[c]).map(lambda x: m.get(x, x))
        t["w"], t["l"] = np.where(t.a_won == 1, t.pa, t.pb), np.where(t.a_won == 1, t.pb, t.pa)
        q.append(t.join(f[["day_ord"]], how="inner"))
    a, b = q
    out = {i: (i, False) for i in b.index[(b.index < NEW_IDS) & b.index.isin(a.index)]}
    ix = {}
    for r in a[~a.index.isin(list(out))].itertuples():
        ix.setdefault((r.w, r.l, r.sets_str), []).append((r.day_ord, r.Index, r.pa))
    for r in b[b.index >= NEW_IDS].itertuples():
        c = [x for x in ix.get((r.w, r.l, r.sets_str), []) if abs(x[0] - r.day_ord) <= 16]
        if c:
            best = min(c, key=lambda x: abs(x[0] - r.day_ord))
            ix[r.w, r.l, r.sets_str].remove(best)
            out[r.Index] = (best[1], best[2] != r.pa)
    return out


def carry(z, same):
    """Predictions of `new` under the row ids and the sides of `ref`; rows without a counterpart are dropped."""
    k = np.array([i in same for i in z["row_id"]], bool)
    z = {a: v[k] for a, v in z.items()}
    sw = np.array([same[i][1] for i in z["row_id"]], bool)
    z["row_id"] = np.array([same[i][0] for i in z["row_id"]], np.int64)
    z["m"], z["w"] = z["m"].copy(), z["w"].copy()
    z["m"][sw], z["w"][sw] = 1 - z["m"][sw][:, ::-1], 1 - z["w"][sw]  # P(B - A > k) = 1 - P(A - B > -k) on half points
    return z


def table(d):
    c = ["row_id", "tour", "pa", "pb", "a_won"]
    return pd.read_parquet(Path(d) / "table.parquet", columns=c).set_index("row_id")


def seen_before(ref, new, fr, fn):
    """Rows of `new` whose dropped copy in `ref` was known on or before the match day used by the reference."""
    al = pd.read_csv(Path(new) / "alias.csv")
    m = {f"{a}|{b}": f"{a}|{c}" for a, b, c in zip(al.tour, al.alias, al.key)}
    t = table(ref)
    k = lambda c: (t.tour + "|" + t[c]).map(lambda x: m.get(x, x))  # noqa: E731
    a, b = k("pa"), k("pb")
    t["w"], t["l"] = np.where(t.a_won == 1, a, b), np.where(t.a_won == 1, b, a)
    t = t.join(fr[["day_ord", "known_ord"]], how="inner")
    gone = t[~t.index.isin(fn.index)].reset_index()[["w", "l", "day_ord", "known_ord"]]
    j = t[t.index.isin(fn.index)].reset_index().merge(gone, on=["w", "l"], suffixes=("", "_g"))
    j = j[((j.day_ord - j.day_ord_g).abs() <= 21) & (j.known_ord_g <= j.day_ord)]
    return set(j.row_id), set(m) | set(m.values()), len(gone)


def run(Z, names, f, keep, yr, label, reps=2000):
    SF._f = f
    no_late(f, keep)
    out = []
    for fam in ("HANDICAP", "TOTAL", "WINNER"):
        mi, y, P, _, g = SF.rows(Z, names[0], fam, yr, keep=lambda q: q.index.isin(keep))
        no_late(f, g.index)
        if len(mi) < 200:
            continue
        for nm in names[1:]:
            a = H.paired(P[nm], P[names[0]], y, mi, reps=reps)
            d = H.logloss(P[nm], y) - H.logloss(P[names[0]], y)
            q = np.bincount(mi, d) / np.maximum(np.bincount(mi), 1)
            q = q[np.bincount(mi) > 0]
            rng = np.random.default_rng(2)
            bs = np.array([q[rng.integers(0, len(q), len(q))].mean() for _ in range(reps)])
            out.append(dict(family=fam, rows_of=label, years=f"{yr[0]}-{yr[1]}", games=a["games"], rows=a["rows"], old=names[0], new=nm, ll_old=a["old"],
                            ll_new=a["new"], diff=a["diff"], lo=a["lo"], hi=a["hi"], lo98=np.quantile(bs, .00833), hi98=np.quantile(bs, .99167),
                            slope_old=H.slope(P[names[0]], y)[0], slope_new=H.slope(P[nm], y)[0]))
    return out


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    for x in ("ref", "ref_tag", "new", "new_tag"):
        a.add_argument(x)
    a.add_argument("--out")
    a.add_argument("--from-day", type=int, default=0)
    a.add_argument("--apart", help="csv with row_id: matches left out of every line and shown in one of their own")
    a.add_argument("--years", nargs="*", default=["2018-2022", "2023-2026"])
    v = a.parse_args()
    feats = {d: pd.read_parquet(Path(d) / "feats_exact.parquet", columns=FACTS).set_index("row_id") for d in {v.ref, v.new}}
    f = feats[v.ref]
    Z = {}
    for nm, d, tag in (("old", v.ref, v.ref_tag), ("new", v.new, v.new_tag)):
        q = np.load(Path(d) / f"pred_{tag}.npz")
        Z[nm] = {k: q[k] for k in q.files}
    keep, merged = in_period(f, v.from_day), None
    if v.ref != v.new:
        seen, merged, gone = seen_before(v.ref, v.new, f, feats[v.new])
        same = same_rows(v.ref, v.new, f, feats[v.new])
        Z["new"] = carry(Z["new"], same)
        print(f"matches in both tables {len(same)}, of which found by their content {sum(k >= NEW_IDS for k in same)}, sides swapped {sum(x[1] for x in same.values())}")
        both = set(Z["old"]["row_id"]) & set(Z["new"]["row_id"])
        print(f"second copies removed {gone}; matches left out because the reference had seen them: {len(seen & both)}")
        keep -= seen
    apart = set(pd.read_csv(v.apart).row_id) if v.apart else set()
    whole, keep = keep, keep - apart
    res = []
    for y in v.years:
        yr = SF.years(y)
        res += run(Z, ["old", "new"], f, keep, yr, "all")
        if merged:
            t = table(v.new)
            m = set(t.index[(t.tour + "|" + t.pa).isin(merged) | (t.tour + "|" + t.pb).isin(merged)])
            res += run(Z, ["old", "new"], f, keep & m, yr, "a merged player")
        nk = np.expm1(np.minimum(f.ln_n_a, f.ln_n_b))
        for nme, s in (("ITF", f.lg == 0), ("Challenger/125", f.lg == 1), ("ATP/WTA", f.lg >= 2), ("men", f.W == 0), ("women", f.W == 1),
                       ("men's Challenger", (f.lg == 1) & (f.W == 0)), ("ITF men", (f.lg == 0) & (f.W == 0)), ("ITF women", (f.lg == 0) & (f.W == 1)), ("best of 5", f.best_of == 5), ("under 20 known matches", nk < 20)):
            res += run(Z, ["old", "new"], f, keep & set(f.index[s]), yr, nme, reps=500)
    if apart:
        for y in v.years:
            res += run(Z, ["old", "new"], f, whole & apart, SF.years(y), "left out: new date", reps=500)
    r = pd.DataFrame(res)
    pd.set_option("display.width", 260, "display.max_columns", 40)
    print(r.drop(columns=["old", "new"]).round(5).to_string())
    if v.out:
        r.to_csv(v.out, index=False)
