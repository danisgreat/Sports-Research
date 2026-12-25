"""Corrected tennis table: the Drive copy of table_improved.parquet with main's round/level/day rules applied.
python checks/table_free.py  -> ~/sports_private_data/model_boost_2026_12_17/tennis/free/table.parquet (and checks vs main's rebuild)
python checks/table_free.py onekey [END] [RESULTS.csv] [TIES] [olddays] [list=CSV]...  the same, then ../identity.py (one key per
player, each match once: alias.csv next to the table) and ../extend.py (listed results, saved team-cup pages) and ../days.py (wrong
match days; olddays skips it).  list=CSV: a later copy of a list the table has, whose events after the last one held go in first.
END: the last playing day used, default 2026-12-20.  The owner's cut-off is 22 December 2026, 12:00 AM AEDT (2026-12-21T13:00Z): a match
dated 20 December anywhere on earth was over by then; no match dated 21 December has a time that proves it, so none is used"""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd
A = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(A.parent))
import data as D
PR = Path.home() / "sports_private_data/model_boost_2026_12_17/tennis"
OUT = PR / "free"; OUT.mkdir(exist_ok=True)
END = "2026-12-20"
MAIN = {v: k for k, v in D.QUALIFYING_LEVELS.items()}


def corrected(end=END):
    t = pd.read_parquet(PR / "improve_data/table_improved.parquet")
    t["round"] = t["round"].map(D.canonical_round)
    q = t["round"].isin(D.QUALIFYING_ROUNDS)
    bad = t.level.isin(MAIN) & ~q
    rep = {"qf_relabelled": int((bad & t["round"].eq("QF")).sum()), "other_relabelled": int((bad & ~t["round"].eq("QF")).sum()),
           "other_rounds": t.loc[bad & ~t["round"].eq("QF"), "round"].value_counts().to_dict()}
    # only quarter-finals were mislabelled (rounds starting with Q)
    fix = bad & t["round"].eq("QF")
    t.loc[fix, "level"] = t.loc[fix, "level"].map(MAIN)
    # estimated playing day of tournament-dated rows with main's offsets (a Slam QF moves from day 4 to day 9)
    off = np.array([D.SLAM_OFFSET.get(r, D.ROUND_OFFSET.get(r, 2)) if l == "G" else D.ROUND_OFFSET.get(r, 2)
                    for r, l in zip(t["round"], t.level)])
    tour = t.date_kind.eq("TOURNEY")
    new = t.tdate + pd.to_timedelta(off, unit="D")
    rep["days_changed"] = int((new[tour] != t.day[tour]).sum())
    rep["days_changed_not_qf"] = int(((new != t.day) & tour & ~fix).sum())
    t.loc[tour, "day"] = new[tour]
    t.loc[tour, "known"] = t.tdate[tour] + pd.Timedelta(days=21)
    m = t.date_kind.eq("MATCH")
    rep["match_known_not_next_day"] = int((t.known[m] != t.day[m] + pd.Timedelta(days=1)).sum())
    late = t.day > pd.Timestamp(end)
    rep["dropped_after_end"] = int(late.sum())
    t = t[~late].reset_index(drop=True)
    return t, rep


def one_key(end=END, results=None, team=None, out=OUT, repair_days=True, newer=()):
    sys.path[:0] = [str(A), str(A.parent / "improve_data")]
    import identity as I, extend as E, days as Y
    t, rep = corrected(end)
    for f in newer:
        t, rep["list " + Path(f).name] = E.newer_list(f, t)
    late = t.day > pd.Timestamp(end)
    rep["list_rows_after_end"], t = int(late.sum()), t[~late].reset_index(drop=True)
    t, al, r, _ = I.one_key(t, I.people(I.list_files()), I.checked_names())
    rep.update(r)
    m = I.mapping(al)
    keys = lambda x: {(a, i): (m.get(f"{a}|{i[5:]}", f"{a}|{i[5:]}")[2:],) for c in ("w_id", "l_id") for a, i in zip(x.tour, x[c])}  # noqa: E731
    if results:
        x, rep["listed_left_out"] = E.listed(results)
        rep["listed_after_end"] = int((x.day > end).sum())
        x = x[x.day <= end]
        # a match that a public list gives by tournament only takes the playing day from its listed copy (drop_repeats)
        front = t.date_kind.eq("TOURNEY") & t.exact_day.isna() & (pd.to_datetime(t.tdate) >= x.day.min() - pd.Timedelta(days=I.GAP))
        fk = keys(x)
        x, rep["listed_second_spellings"] = E.unspelt(t[front], x, fk)
        u, rep["listed"], over = E.add(t[~front], x, fk)
        t, r1 = I.drop_repeats(pd.concat([t[front], u], ignore_index=True))
        rep["listed"].update(r1, read=len(x))
        over.to_csv(out / "overlap.csv", index=False)
    if team:
        w = t.tour.eq("W")
        x, rep["ties_left_out"] = E.ties(team, set(t.pa[w]) | set(t.pb[w]) | set(al.alias[al.tour.eq("W")]))
        x = x[x.day <= end]
        t, rep["ties"], _ = E.add(t, x, keys(x))
        rep["ties"]["read"] = len(x)
    if repair_days:
        t, ch, rep["days"] = Y.repair(t)
        ch.to_csv(out / "days_changes.csv", index=False)
    al.to_csv(out / "alias.csv", index=False)
    ref = np.where(t.date_kind.eq("MATCH"), t.day, t.tdate)
    assert (pd.to_datetime(ref) <= pd.Timestamp(end)).all() and (pd.to_datetime(t.exact_day).fillna(pd.Timestamp(end)) <= pd.Timestamp(end)).all()
    return t.sort_values("row_id", kind="stable").reset_index(drop=True), rep


if __name__ == "__main__" and "onekey" in sys.argv:
    a = sys.argv[sys.argv.index("onekey") + 1:]
    newer = [x[5:] for x in a if x.startswith("list=")]
    a = [x for x in a if not x.startswith("list=")]
    t, rep = one_key(*[x for x in a if x != "olddays"], repair_days="olddays" not in a, newer=newer)
    t.to_parquet(OUT / "table.parquet", index=False)
    (OUT / "end.txt").write_text(a[0] if a else END)
    print(json.dumps(dict(rep, rows=len(t)), indent=1, default=str))
    (OUT / "table_onekey.json").write_text(json.dumps(dict(rep, rows=len(t)), indent=1, default=str))
elif __name__ == "__main__":
    t, rep = corrected("2026-12-15")
    f = PR / "table.parquet"
    if f.exists():
        m = pd.read_parquet(f)
        k = ["tour", "pa", "pb", "tdate", "round", "sets_str", "source"]
        x = t[~t.new_row].copy()
        x["dup"] = x.groupby(k).cumcount(); m["dup"] = m.groupby(k).cumcount()
        j = m.merge(x, on=k + ["dup"], how="outer", suffixes=("_m", "_x"), indicator=True)
        rep["rebuild_rows"] = len(m)
        rep["join"] = j._merge.value_counts().to_dict()
        b = j[j._merge.eq("both")]
        rep["disagree"] = {c: int((b[c + "_m"].astype(str) != b[c + "_x"].astype(str)).sum())
                           for c in ["level", "surface", "day", "known", "ga", "gb", "a_won", "complete", "best_of", "tb_at", "status", "date_kind", "winner_conflict"]}
        ro = j[j._merge.eq("right_only")]
        rep["only_in_corrected_known_after_cutoff"] = int((ro.known_x > pd.Timestamp("2026-12-15")).sum())
    t.to_parquet(OUT / "table.parquet", index=False)
    print(json.dumps(rep, indent=1, default=str))
    (A / "results/table_check.json").write_text(json.dumps(rep, indent=1, default=str))
