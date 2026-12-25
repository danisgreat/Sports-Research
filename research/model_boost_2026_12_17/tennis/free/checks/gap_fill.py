"""The final table = the table before the gap fill + the files of gap_fill/.
    python checks/gap_fill.py BEFORE_DIR GAP_DIR OUT_DIR [POSTS_CSV] [--no-private]
-> OUT_DIR/table.parquet, alias.csv, end.txt, gap_fill.json, sources.csv, players_without_history.csv

Added: new_rows.csv.gz (day known), bounded_rows.csv.gz (only a span of days known: used from the day after it, never scored) and
umpiry_rows.csv.gz (private use only, column private_only = 1).  --no-private leaves out those rows and every name join whose only proof
is that site: nothing else has to be changed.  Corrected: corrections.csv (PROVEN lines), event_dates.csv, more_copies.csv, name_joins.csv.
No file named unproven is read.  Lines that are not PROVEN (possible wrong player, other score with the same winner) change nothing.
rated = False marks rows that stay in the file and are not used by the model (a cup match with a player seen in cups only)."""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

CLOSED = ("flashscore", "espn")
END = pd.Timestamp("2026-12-20")
FILES = {"new": "new_rows.csv.gz", "bounded": "bounded_rows.csv.gz", "private": "umpiry_rows.csv.gz"}


def wl(t):
    w = t.a_won.to_numpy() == 1
    return np.where(w, t.pa, t.pb), np.where(w, t.pb, t.pa)


def joins(c, j, private):
    """Proven pairs (tour or "", spelling, spelling, proof) of corrections.csv and name_joins.csv."""
    s = c[c.kind.eq("one player under two names") & c.certainty.eq("PROVEN")]
    q = [("", r.name_now, r.name_right, r.proof) for r in s.itertuples()]
    j = j[j.decision.eq("JOIN") & (private | j.private_only.ne("1"))]
    have = {frozenset(x[1:3]) for x in q}
    q += [(r.tour, r.name_1, r.name_2, r.proof) for r in j.itertuples() if frozenset((r.name_1, r.name_2)) not in have]
    c = pd.read_csv(Path(__file__).resolve().parents[1] / "names_checked.csv")  # names that are not two spellings of one: the evidence is written there
    c = {frozenset((r.a, r.b)): f"checked: {r.proof}" for r in c.itertuples() if r.same == 1}
    return [(tour, a, b, c.get(frozenset((a, b)), proof)) for tour, a, b, proof in q]


def merge_names(t, al, pairs):
    """Proven second spellings: the key kept is the spelling with the most results since 2024, then overall."""
    add, rep = [], []
    done = {(r.tour, r.alias): r.key for r in al.itertuples()}
    for tour, a, b, proof in pairs:
        if tour and done.get((tour, a), a) == done.get((tour, b), b):
            continue
        a, b = (done.get((tour, x), x) for x in (a, b))
        n = {(tr, k): (int(((t.tour == tr) & ((t.pa == k) | (t.pb == k)) & (t.tdate >= "2024-01-01")).sum()),
                       int(((t.tour == tr) & ((t.pa == k) | (t.pb == k))).sum())) for tr in "MW" for k in (a, b)}
        tr = tour or max("MW", key=lambda x: (min(n[x, a][1], n[x, b][1]), max(n[x, a][1], n[x, b][1])))  # a spelling left with no row still helps a request
        if not max(n[tr, a][1], n[tr, b][1]):
            rep.append((a, b, "neither spelling is in the table"))
            continue
        q = t[(t.tour == tr) & (t.pa.isin([a, b])) & (t.pb.isin([a, b]))]
        if len(q):
            rep.append((a, b, "they met: not one player"))
            continue
        keep, drop = sorted((a, b), key=lambda k: n[tr, k], reverse=True)
        done[tr, drop] = keep
        add.append(dict(tour=tr, alias=drop, key=keep, votes=1, sim=np.nan, how="LiveTennis.it" if "LiveTennis" in proof else "same matches", proof=proof))
        rep.append((drop, keep, n[tr, drop], n[tr, keep]))
    al = pd.concat([al, pd.DataFrame(add)], ignore_index=True)
    m = {(r.tour, r.alias): r.key for r in al.itertuples()}

    def root(tr, k):
        seen = set()
        while (tr, k) in m and k not in seen:
            seen.add(k)
            k = m[tr, k]
        return k
    al["key"] = [root(a, b) for a, b in zip(al.tour, al.key)]
    assert not al.duplicated(["tour", "alias"]).any() and (al.alias != al.key).all()
    return al, rep


def rename(t, al):
    m = {f"{r.tour}|{r.alias}": r.key for r in al.itertuples()}
    for c in ("pa", "pb"):
        k = t.tour + "|" + t[c]
        t[c] = k.map(m).fillna(t[c])
    return t


def score_of(text):
    """'winner d. loser 6-3 5-7 10-6' -> winner, loser, [(6, 3), (5, 7), (10, 6)]"""
    names = re.sub(r"(\s+\d+-\d+)+$", "", text)
    w, l = names.split(" d. ")  # noqa: E741
    return w, l, [tuple(map(int, x)) for x in re.findall(r"(\d+)-(\d+)", text[len(names):])]


def put_score(t, i, text, status):
    w, l, p = score_of(text)  # noqa: E741
    one = t.at[i, "pa"] == w
    assert {w, l} == {t.at[i, "pa"], t.at[i, "pb"]}, text
    gw, gl = sum(x for x, _ in p), sum(y for _, y in p)
    t.loc[i, ["a_won", "ga", "gb", "nsets", "n_tb"]] = [int(one), gw if one else gl, gl if one else gw, len(p), sum(set(x) == {6, 7} for x in p)]
    t.at[i, "sets_str"] = " ".join(f"{x}-{y}" for x, y in p)
    t.at[i, "status"], t.at[i, "complete"] = status, status == "OK"


def correct(t, c, dates, more):
    """Proven corrections of rows already held (t is indexed by row_id).  Returns the table and what was done."""
    rep = {}
    ok = c[c.certainty.str.startswith("PROVEN")]
    of = lambda k: ok[ok.kind.eq(k)]  # noqa: E731
    # second copies; a day proven by a permitted list moves to the copy that stays when that one has none
    d = pd.concat([of("held twice (two spellings)"), more])
    drop, keep = d.row_id.astype(int).to_numpy(), d.other_row_id.astype(int).to_numpy()
    assert set(drop) <= set(t.row_id) and set(keep) <= set(t.row_id) and not set(drop) & set(keep) and len(set(drop)) == len(drop)
    moved = 0
    for x, y in zip(drop, keep):
        if pd.isna(t.at[y, "exact_day"]) and pd.notna(t.at[x, "exact_day"]) and t.at[x, "exact_src"] not in CLOSED:
            t.at[y, "exact_day"], t.at[y, "exact_src"] = t.at[x, "exact_day"], t.at[x, "exact_src"]
            moved += 1
    t = t.drop(index=drop)
    rep.update(second_copies_out=len(drop), days_moved=moved)
    for r in of("wrong level").itertuples():
        assert t.at[int(r.row_id), "level"] == r.name_now
        t.at[int(r.row_id), "level"] = r.name_right
    ev = of("one event under two ids")
    for r in ev.itertuples():
        x = t[t.mtid.eq(r.name_right)].iloc[0]
        t.loc[int(r.row_id), ["mtid", "tourney_id", "tourney_name", "tdate"]] = [x.mtid, x.tourney_id, x.tourney_name, x.tdate]
    rep.update(levels=len(of("wrong level")), event_ids=len(ev))
    i = of("retirement held as finished").row_id.astype(int)
    assert t.loc[i, "status"].eq("OK").all()
    t.loc[i, "status"], t.loc[i, "complete"] = "RET", False
    rep["retirements"] = len(i)
    for k, st in (("score missing in the table", "MTB"), ("score differs between sources", "OK"), ("winner differs between sources", "OK")):
        for r in of(k).itertuples():
            assert k != "score missing in the table" or t.at[int(r.row_id), "status"] == "MTB"
            put_score(t, int(r.row_id), r.name_right, st)
        rep[k] = len(of(k))
    # start dates of Challenger events (gap_fill/event_dates.py): the days of the rows move with the event
    m = dates.set_index("mtid")
    q = t.index[t.mtid.isin(m.index) & t.file.astype(str).str.contains("_challenger")]
    by = t.loc[q, "mtid"]
    assert (t.loc[q, "tdate"] == by.map(m.held)).all()
    by_shift = pd.to_timedelta(by.map(m["shift"]), unit="D")
    t.loc[q, "tdate"] = by.map(m.right).astype(t.tdate.dtype)
    e = q[t.loc[q, "date_kind"].eq("TOURNEY")]
    for k in ("day", "known"):
        t.loc[e, k] = (t.loc[e, k] + by_shift[e]).astype(t[k].dtype)
    t["moved"] = t.index.isin(q)
    # two events of Istanbul 2021 carry each other's id in TennisMyLife (finalists: Sackmann, Wikipedia)
    x = t.index[t.mtid.isin(["M|2021-7083", "M|2021-9562"]) & t.file.astype(str).str.contains("_challenger")]
    for k in ("mtid", "tourney_id"):
        t.loc[x, k] = t.loc[x, k].map(lambda v: v.replace("7083", "#").replace("9562", "7083").replace("#", "9562"))
    # the same Challenger match from both lists, seen as one now that the dates agree
    w, l = wl(t)  # noqa: E741
    e = t.mtid.str.replace(r"-0+(?=\d)", "-", regex=True).replace("M|2021-4444", "M|2021-444")  # one list writes 2016-0444 for 2016-444
    k = pd.DataFrame({"k": t.tour + "|" + e + "|" + w + "|" + l, "ch": t.file.astype(str).str.contains("_challenger"), "day": t.day, "s": t.sets_str.fillna(""), "r": t["round"]})
    a = k[k.ch].drop_duplicates("k").set_index("k")
    b = k[~k.ch & k.k.isin(a.index)]
    # a retirement may end in "0-0" in one of them; the same round is the same match even when one list has a slip in the score
    other = a.reindex(b.k)
    plain = lambda q: q.astype(str).str.replace(" 0-0", "").to_numpy()  # noqa: E731
    same = pd.Series(((plain(b.s) == plain(other.s)) | (b.r.to_numpy() == other.r.to_numpy()))
                     & (np.abs((b.day.to_numpy() - other.day.to_numpy()) / np.timedelta64(1, "D")) <= 9), index=b.index, dtype=bool)
    t = t.drop(index=b.index[same])
    rep.update(events_moved=int(by.nunique()), rows_moved=len(q), later_by_a_week_or_more=int(m["shift"].ge(7).sum()), copies_under_a_wrong_date_out=int(same.sum()),
               pairs_left_in_one_challenger=int((~same).sum()))
    return t, rep


def added(gap, private):
    q = [pd.read_csv(gap / f, low_memory=False).assign(kind=k) for k, f in FILES.items() if private or k != "private"]
    n = pd.concat(q, ignore_index=True)
    n["private_only"] = n.private_only.fillna(0).astype(int) if "private_only" in n else 0
    assert private or (n.private_only.eq(0).all() and not n.source.eq("umpiry").any())
    n["bounded"] = n.date_kind.eq("TOURNEY")
    assert n.exact_day.isna().equals(n.bounded)
    end = pd.to_datetime(n.date_to) + pd.Timedelta(days=1)
    n["known"] = pd.to_datetime(n.known).where(~n.bounded, np.maximum(pd.to_datetime(n.known), end))
    n = n[~n.bounded | (pd.to_datetime(n.date_to) <= END + pd.Timedelta(days=1))].copy()
    # ITF qualifying decides with a match tie-break: its own event id, so that the main draw of the town keeps its full third sets
    q = n.level.eq("ITF") & n["round"].astype(str).str.fullmatch(r"Q\d?")
    n.loc[q, "mtid"] += "-Q"
    return n


def one_match_joins(t, n, j, private):
    """JOIN ONLY THE MATCHES SEEN: the rows of that one event take the full name."""
    k = 0
    for r in j[j.decision.eq("JOIN ONLY THE MATCHES SEEN") & (private | j.private_only.ne("1"))].itertuples():
        ev = {re.sub(r" \d{4}-\d\d-\d\d.*", "", x).strip().replace(" ", "_") for x in r.where.split(";")}
        for f in (t, n):
            q = f.tour.eq(r.tour) & f.mtid.map(lambda m: any(m == e or m.endswith("/" + e) for e in ev))  # noqa: B023
            for c in ("pa", "pb"):
                i = f.index[q & f[c].eq(r.name_1)]
                f.loc[i, c] = r.name_2
                k += len(i)
    return k


KEEP = ("tml", "sackmann", "livetennis", "wikipedia", "wiki", "thetennissite", "umpiry", "scores24", "espn", "flashscore")  # which copy stays
ROUND = {"Final": "F", "Semifinals": "SF", "Quarterfinals": "QF", "First round": "R32", "Second round": "R16"}


def twins(x):
    """row_id -> row_id of the copy that stays: one match held from two sources.  Same winner and loser, events that start at most a week
    apart, and either the same score at most five days apart (cup ties: ten), or any score with the same round or event id at most one day
    apart (a qualifying and a main-draw match are two matches), or the final of a Wikipedia season list (day not given there) and a final.  Two rows of one source are never touched here: the same two may meet again with the same score."""
    w, l = wl(x)  # noqa: E741
    q = pd.DataFrame({"k": x.tour + "|" + w + "|" + l, "id": x.row_id, "day": x.day, "td": x.tdate, "src": x.source, "s": x.sets_str.fillna("").str.replace(" 0-0", ""),
                      "r": x["round"].astype(str).replace(ROUND), "e": x.mtid.str.replace(r"-0+(?=\d)", "-", regex=True), "ex": pd.to_datetime(x.exact_day), "lv": x.level,
                      "g": x.mtid.str.contains("gap-en.wikipedia"), "q": x["round"].astype(str).str.startswith("Q")})
    q = q[q.k.duplicated(keep=False)].sort_values(["k", "day"], kind="stable")
    rank = {s: i for i, s in enumerate(KEEP)}
    out = {}
    for step in range(1, 5):
        a, b = q.iloc[:-step], q.iloc[step:]
        near = (a.k.values == b.k.values) & (a.src.values != b.src.values) & (np.abs((a.td.values - b.td.values) / np.timedelta64(1, "D")) <= 7)
        gap = np.abs((a.day.values - b.day.values) / np.timedelta64(1, "D"))
        cup = (a.lv.values == "D") & (b.lv.values == "D")
        same = (a.s.values == b.s.values) & (a.s.str.len().values >= 7) & (gap <= np.where(cup, 10, 5))
        place = ((a.r.values == b.r.values) | (a.e.values == b.e.values) | (a.ex.values == b.ex.values)) & (a.q.values == b.q.values)
        final = (a.r.values == "F") & (b.r.values == "F") & (a.g.values | b.g.values)
        for i in np.flatnonzero(near & (same | (place & (gap <= 1)) | final)):
            m, n = a.iloc[i], b.iloc[i]
            keep, drop = (m, n) if rank[m.src] <= rank[n.src] else (n, m)
            if drop.id not in out and keep.id not in out:
                out[int(drop.id)] = int(keep.id)
    return out


def main(before, gap, out, posts=None, private=True):
    before, gap, out = Path(before), Path(gap), Path(out)
    t, al = pd.read_parquet(before / "table.parquet"), pd.read_csv(before / "alias.csv")
    c = pd.read_csv(gap / "corrections.csv", dtype=str, keep_default_na=False)
    j = pd.read_csv(gap / "name_joins.csv", dtype=str, keep_default_na=False)
    for k in ("row_id", "other_row_id"):  # "20000060.0" and "20000060" are the same row
        c[k] = c[k].str.replace(r"\.0$", "", regex=True)
    rep = {"private_rows": private, "rows_before": len(t)}
    assert t.row_id.is_unique
    cols = list(t.columns) + ["private_only", "bounded", "rated", "moved"]
    t["private_only"], t["bounded"], t["rated"] = 0, False, True
    t = t.set_index("row_id", drop=False)
    t.index.name = None
    t, r = correct(t, c, pd.read_csv(gap / "event_dates.csv", parse_dates=["held", "right"]), pd.read_csv(gap / "more_copies.csv"))
    rep.update(r)
    t = t.reset_index(drop=True)
    n = added(gap, private)
    n["new_row"], n["rated"], n["moved"] = True, True, False
    for k in t.columns:
        if str(t[k].dtype).startswith("datetime"):
            n[k] = pd.to_datetime(n[k]).astype(t[k].dtype)
        elif t[k].dtype.kind in "fib":
            n[k] = n[k].astype(t[k].dtype)
        else:
            n[k] = n[k].astype(t[k].dtype)
    rep["rows_joined_for_one_match"] = one_match_joins(t, n, j, private)
    al, rep["names"] = merge_names(pd.concat([q[["tour", "tdate", "pa", "pb"]] for q in (t, n)], ignore_index=True), al, joins(c, j, private))
    t, n = rename(t, al), rename(n, al)
    held = {tr: set(t.pa[t.tour.eq(tr)]) | set(t.pb[t.tour.eq(tr)]) for tr in "MW"}
    pl = pd.concat([pd.DataFrame({"kind": n.kind, "level": n.level, "tour": n.tour, "k": n[k], "name": n[f"name_{k[1]}"]}) for k in ("pa", "pb")])
    pl["held"] = [k in held[tr] for tr, k in zip(pl.tour, pl.k)]
    u = pl.drop_duplicates(["kind", "tour", "k"])
    rep["players_with_a_history"] = {a: f"{int(q.held.sum())} of {len(q)}" for a, q in u.groupby("kind")}
    rep["sides_with_a_history"] = {f"{a} {b}": f"{int(q.held.sum())} of {len(q)}" for (a, b), q in pl.groupby(["kind", "level"])}
    pl[~pl.held & (pl.kind != "private")].drop_duplicates(["tour", "k"])[["tour", "k", "name", "level"]].to_csv(out / "players_without_history.csv", index=False)
    # no match twice: same players and score within nine days (a bounded row: within its span)
    w, l = wl(t)  # noqa: E741
    seen = {}
    for a, b, s, day in zip(w, l, t.sets_str, t.day):
        seen.setdefault((a, b, s), []).append(day)
    w, l = wl(n)  # noqa: E741
    far = np.where(n.bounded, 27, 9)
    dup = np.zeros(len(n), bool)
    for i in np.argsort(n.bounded.to_numpy(), kind="stable"):
        x = (w[i], l[i], n.sets_str.iat[i])
        dup[i] = any(abs((n.day.iat[i] - d).days) <= far[i] for d in seen.get(x, ()))
        if not dup[i]:
            seen.setdefault(x, []).append(n.day.iat[i])
    rep["new_rows_already_held_after_the_merge"] = {str(k): int(v) for k, v in n.kind[dup].value_counts().items()}
    n = n[~dup & (n.pa != n.pb)]
    # rows and days of closed sites that a LiveTennis.it page also gives
    if posts:
        rep["resourced"] = resource(t, pd.read_csv(posts))
    x = pd.concat([t, n[cols]], ignore_index=True)
    del t, seen, w, l
    x = x.sort_values("row_id", kind="stable", ignore_index=True)
    # one match from two sources that only now carry the same names; a permitted day moves to the copy that stays
    tw = twins(x)
    x = x.set_index("row_id", drop=False)
    x.index.name = None
    for a, b in tw.items():
        if pd.isna(x.at[b, "exact_day"]) and pd.notna(x.at[a, "exact_day"]) and x.at[a, "exact_src"] not in CLOSED and x.at[a, "source"] not in (*CLOSED, "umpiry"):
            x.at[b, "exact_day"], x.at[b, "exact_src"] = x.at[a, "exact_day"], x.at[a, "exact_src"]
    rep["copies_from_a_second_source_out"] = {f"{a}, kept {b}": int(v) for (a, b), v in
                                              pd.Series(list(zip(x.source[list(tw)], x.source[list(tw.values())]))).value_counts().items()}
    pd.DataFrame(list(tw.items()), columns=["row_id", "kept_row_id"]).to_csv(out / "copies_out.csv", index=False)
    x = x.drop(index=list(tw)).reset_index(drop=True)
    # a player seen in cups only has no level of their own: such a new cup row teaches the ratings of tour players nothing
    q = x[~x.level.eq("D")]
    tour = set(q.tour + "|" + q.pa) | set(q.tour + "|" + q.pb)
    cup = x.new_row & x.level.eq("D") & x.source.eq("wikipedia") & (x.row_id >= 30_000_000)
    x["rated"] = ~(cup & ~((x.tour + "|" + x.pa).isin(tour) & (x.tour + "|" + x.pb).isin(tour)))
    rep["cup_rows_added"], rep["cup_rows_not_rated"] = int(cup.sum()), int((~x.rated).sum())
    ex = pd.to_datetime(x.exact_day)
    assert x.row_id.is_unique and x.day.max() <= END and ex.max() <= END and (x.pa != x.pb).all() and (x.known > x.day).all()
    assert private or x.private_only.eq(0).all()
    x["surface"] = x.surface.fillna("")  # unknown is "" everywhere: a missing value would become one shared "place" of its own
    x[cols].to_parquet(out / "table.parquet", index=False)
    al.to_csv(out / "alias.csv", index=False)
    (out / "end.txt").write_text(str(END.date()))
    n = n[n.row_id.isin(x.row_id)]
    n.groupby(["source", "terms_note", "kind", "tour", "level"]).size().rename("rows").reset_index().to_csv(out / "added_sources.csv", index=False)
    x.groupby(["source", "private_only"]).size().rename("rows").reset_index().to_csv(out / "sources.csv", index=False)
    rep.update(rows_added={str(a): int(b) for a, b in n.kind.value_counts().items()}, rows=len(x), by_source=x.source.value_counts().to_dict(),
               day_source=x.exact_src.fillna("").value_counts().to_dict(),
               added_by_competition={" ".join(a): int(b) for a, b in n.groupby(["kind", "tour", "level"]).size().items()})
    (out / "gap_fill.json").write_text(json.dumps(rep, indent=1, default=str), encoding="utf8")
    print(json.dumps(rep, indent=1, default=str, ensure_ascii=False))


def resource(t, p):
    """p: matches read on LiveTennis.it (row_id, day, same score as the row).  The row of a closed site takes the new source; its
    playing day too when both say the same day.  A day that differs by one is left as it was and counted."""
    p = p.drop_duplicates("row_id").set_index("row_id").day
    k = t.row_id.map(p)
    r = k.notna() & t.source.isin(CLOSED)
    d = k.notna() & t.exact_src.isin(CLOSED)
    same = d & (t.exact_day.astype(str).str[:10] == k.astype(str))
    out = {"rows": t.source[r].value_counts().to_dict(), "days_same": int(same.sum()), "days_differ_left": int((d & ~same).sum())}
    t.loc[r, ["source", "src_list", "src_new"]] = "livetennis"
    t.loc[same, "exact_src"] = "livetennis"
    return out


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    main(*a, private="--no-private" not in sys.argv)
