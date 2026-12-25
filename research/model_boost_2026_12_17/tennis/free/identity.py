"""One player, one key.  The history joins several public lists, and some players are spelt differently in each ("Kwon Soon Woo"
and "Kwon Soonwoo").  The old join compared names, so such a player had two half histories and every match they played in both
lists was counted twice (once per spelling), which also moved their opponents' ratings twice.

Evidence used here is the match itself, not the look of the name: the same opponent, the same set scores and dates at most 16
days apart in two different lists.  Two names are merged only when nothing contradicts it: they never met, and they (almost)
never played the same event in the same list.  Shared matches are not enough when the two names do not match as words, because one
list may simply have put the wrong name on another player's matches: then Proof asks for the same player id in one list, the same
birth date, or an entry in names_checked.csv.  settle() gives the matches of a refused pair to one name.  Rows from Flashscore are
never evidence for a name: its terms of use forbid collecting it, and only rows held before 23 December 2026 are left in the table.

    aliases(t)            -> data frame (tour, alias, key, votes, sim, how)
    apply(t, al)          -> table with one key per player and each match once, and the counts
Used by checks/table_free.py; the served copy of the alias list is params/free_alias.csv.gz.
"""
from __future__ import annotations

import difflib
from itertools import permutations
from pathlib import Path

import numpy as np
import pandas as pd

GAP = 16  # days between a tournament's start and a match in it (a Slam lasts 14 days, qualifying starts earlier)
PRIO = {"tml": 0, "sackmann": 1, "espn": 2, "flashscore": 3, "wiki": 4, "scores24": 5}


def sim(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio()


def _fold(w):
    """One spelling for the usual ways of writing the same sound (Khrystyna Vozniak, Kristina Voznyak)."""
    for a, b in (("kh", "k"), ("ck", "k"), ("cc", "k"), ("w", "v"), ("y", "i"), ("j", "i"), ("ii", "i"), ("ii", "i")):
        w = w.replace(a, b)
    return w


def _like(p, q):
    return p[0] == q[0] if min(len(p), len(q)) == 1 else max(sim(p, q), sim(_fold(p), _fold(q))) >= 0.72


def words_match(a, b):
    """One name written in two ways: every word of the shorter one has its own partner in the longer one (any order, initials
    allowed), or the two are equal once the spaces are gone (Kwon Soon Woo, Kwon Soonwoo)."""
    x, y = sorted((a.split(), b.split()), key=len)
    if not x:
        return False

    def pair(i, free):
        return i == len(x) or any(_like(x[i], y[j]) and pair(i + 1, free - {j}) for j in free)
    if pair(0, frozenset(range(len(y)))):
        return True
    if len(x) < 2 or len(y) > 5 or sorted("".join(x)) != sorted("".join(y)):
        return False
    return bool({"".join(p) for p in permutations(x)} & {"".join(q) for q in permutations(y)})


def people(files):
    """What the lists themselves say about each name: player ids and the birth date (year, decimal) from the ages.
    files: (list name, tour, csv path) with winner_id, winner_name, winner_age, ... columns.  -> frame indexed by 'tour|name'."""
    import data as D
    fr = []
    for src, tour, path in files:
        d = pd.read_csv(path, low_memory=False, dtype=str)
        if "winner_id" not in d or "tourney_date" not in d:
            continue
        y = pd.to_datetime(d.tourney_date.str[:8], format="%Y%m%d", errors="coerce")
        y = y.dt.year + (y.dt.dayofyear - 1) / 365.25
        for w in ("winner", "loser"):
            age = pd.to_numeric(d[f"{w}_age"], errors="coerce") if f"{w}_age" in d else pd.Series(np.nan, index=d.index)
            fr.append(pd.DataFrame({"src": src, "tour": tour, "id": d[f"{w}_id"], "name": d[f"{w}_name"], "b": (y - age).where(age.between(12, 55))}))
    x = pd.concat(fr).dropna(subset=["name"])
    x["key"] = x.tour + "|" + x.name.map({n: D.norm_name(n) for n in x.name.unique()})
    med = x.groupby(["src", "key"]).b.median().unstack("src")
    if {"sackmann", "tml"} <= set(med):  # the ages of the two lists are counted from days a constant 19 apart
        x["b"] += np.where(x.src.eq("tml"), (med.sackmann - med.tml).median(), 0.0)
    g = x.groupby("key")
    out = pd.DataFrame({"birth": g.b.median(), "n": g.b.count(), "spread": g.b.quantile(.9) - g.b.quantile(.1)})
    ids = x.dropna(subset=["id"]).drop_duplicates(["key", "src", "id"])
    out["ids"] = (ids.src + " " + ids.tour + " " + ids.id).groupby(ids.key).agg(frozenset)
    return out


def list_files():
    """The local files of the two lists that give ids and ages."""
    import glob
    import data as D
    f = [("sackmann", p) for p in sorted(glob.glob(str(D.SACK / "sackmann_*/*.csv")))]
    f += [("tml", p) for q in ("*.csv", "atp_quali/*.csv") for p in sorted(glob.glob(str(D.TML / q)))]
    return [(s, "W" if "wta" in Path(p).name else "M", p) for s, p in f]


class Proof:
    """Are two names one person?  proof(tour, a, b) -> (bool, reason).  who: people(...); checked: the rows of names_checked.csv."""

    def __init__(self, who=None, checked=None):
        if who is not None:
            ok = who.birth.notna() & (who.spread < 0.5)
            self.born = {k: (b, n) for k, b, n in zip(who.index[ok], who.birth[ok], who.n[ok])}
            self.ids = {k: i for k, i in who.ids.items() if isinstance(i, frozenset)}
        else:
            self.born, self.ids = {}, {}
        self.known = {} if checked is None else {(r.tour, *sorted((r.a, r.b))): (bool(int(r.same)), "checked: " + str(r.proof)) for r in checked.itertuples()}

    def told(self, tour, a, b):
        """Named as one person by names_checked.csv, so that one shared match is enough."""
        return self.known.get((tour, *sorted((a, b))), (False,))[0]

    def __call__(self, tour, a, b):
        if a == b:
            return True, "same name"
        k = self.known.get((tour, *sorted((a, b))))
        if k:
            return k
        a, b = f"{tour}|{a}", f"{tour}|{b}"
        both = self.ids.get(a, frozenset()) & self.ids.get(b, frozenset())
        if both:
            return True, "same player id: " + sorted(both)[0]
        x, y = self.born.get(a), self.born.get(b)
        gap = abs(x[0] - y[0]) if x and y else None
        if gap is not None and gap > 0.25 and min(x[1], y[1]) >= 3:
            return False, "different birth dates"
        if words_match(a.split("|")[1], b.split("|")[1]):
            return True, "the names match"
        if gap is not None and gap <= 0.04:
            return True, "same birth date"
        return False, "no proof"


def checked_names():
    return pd.read_csv(Path(__file__).with_name("names_checked.csv"))


def ref_day(t):
    d = t.day.where(t.date_kind.eq("MATCH"), t.tdate)
    ex = pd.to_datetime(t.exact_day) if "exact_day" in t else pd.Series(pd.NaT, index=t.index)
    return pd.to_datetime(ex.fillna(pd.to_datetime(d)))


def _wl(t):
    aw = t.a_won.to_numpy() == 1
    return np.where(aw, t.pa, t.pb).astype(object), np.where(aw, t.pb, t.pa).astype(object)


def votes(t):
    """Pairs of names that share a match: one row per (tour, a, b) with the number of shared matches and of opponents."""
    w, l = _wl(t)  # noqa: E741
    u = pd.DataFrame({"tour": t.tour.to_numpy(), "w": w, "l": l, "s": t.sets_str.to_numpy(), "ref": ref_day(t).to_numpy(),
                      "src": t.source.to_numpy(), "id": t.row_id.to_numpy()})
    u = u[(t.nsets.to_numpy() >= 2) & (t.status.to_numpy() == "OK") & (t.source.to_numpy() != "flashscore")]
    out = []
    for me, ot in (("w", "l"), ("l", "w")):
        v = u.rename(columns={me: "me", ot: "ot"}).sort_values(["tour", "me", "s", "ref", "id"])
        for k in (1, 2):
            q = v.shift(-k)
            m = ((v.tour == q.tour) & (v.me == q.me) & (v.s == q.s) & (v.ot != q.ot) & (v.src != q.src)
                 & ((q.ref - v.ref).dt.days <= GAP)).to_numpy()
            a, b = v.ot[m].to_numpy(), q.ot[m].to_numpy()
            out.append(pd.DataFrame({"tour": v.tour[m].to_numpy(), "me": v.me[m].to_numpy(),
                                     "a": np.where(a < b, a, b), "b": np.where(a < b, b, a)}))
    o = pd.concat(out, ignore_index=True)
    return o.groupby(["tour", "a", "b"]).agg(votes=("me", "size"), opponents=("me", "nunique")).reset_index()


def accept(g, t, proof=None):
    """Which name pairs are one person.  Many shared matches, or a near-identical spelling plus one shared match; never when
    the two met or were both entered in the same event of the same list (brothers and sisters do both), and never without
    proof when the names do not match.  like: everything but the proof is there, so the two names share matches of one player."""
    proof = proof or Proof()
    told = np.array([proof.told(r.tour, r.a, r.b) for r in g.itertuples()], bool)
    g = g[(g.votes.to_numpy() >= 3) | told | np.array([sim(a, b) >= 0.8 for a, b in zip(g.a, g.b)], bool)].copy()
    names = pd.concat([pd.DataFrame({"k": t.tour + "|" + t[c], "ev": t.source.astype(str) + "|" + t.tourney_id.astype(str)}) for c in ("pa", "pb")])
    n = names.k.value_counts()
    want = set(g.tour + "|" + g.a) | set(g.tour + "|" + g.b)
    ev = names[names.k.isin(want)].groupby("k").ev.agg(set)
    lo, hi = np.where(t.pa < t.pb, t.pa, t.pb), np.where(t.pa < t.pb, t.pb, t.pa)
    met = set(zip(t.tour, lo, hi))
    g["met"] = [(r.tour, r.a, r.b) in met for r in g.itertuples()]
    g["same_event"] = [len(ev[f"{r.tour}|{r.a}"] & ev[f"{r.tour}|{r.b}"]) for r in g.itertuples()]
    g["n_a"], g["n_b"] = (g.tour + "|" + g.a).map(n).to_numpy(), (g.tour + "|" + g.b).map(n).to_numpy()
    g["sim"] = [sim(a, b) for a, b in zip(g.a, g.b)]
    few = g[["n_a", "n_b"]].min(axis=1)
    many = (g.votes >= 3) & (g.votes >= 0.2 * few) & (g.same_event <= 0.15 * g.votes)
    told = np.array([proof.told(r.tour, r.a, r.b) for r in g.itertuples()], bool)
    near = ((g.sim >= 0.8) | told) & (g.same_event == 0)  # a name change that a source states needs one shared match
    g["like"] = ~g.met & (many | near)
    p = [proof(r.tour, r.a, r.b) if r.like else (False, "") for r in g.itertuples()]
    g["proof"] = [x[1] for x in p]
    g["ok"] = g.like & np.array([x[0] for x in p], bool)
    return g


def aliases(t, proof=None):
    """Alias -> key.  The key kept is the spelling with the most results since 2024 (then overall)."""
    g = accept(votes(t), t, proof)
    ok = g[g.ok][["tour", "a", "b", "votes", "sim", "proof"]].assign(how="same matches in two lists")
    names = pd.concat([pd.DataFrame({"k": t.tour + "|" + t[c], "new": pd.to_datetime(t.tdate) >= "2024-01-01"}) for c in ("pa", "pb")])
    c = names.groupby("k").new.agg(["sum", "size"])
    size = {k: (int(a), int(b)) for k, a, b in zip(c.index, c["sum"], c["size"])}
    up = {}

    def root(x):
        while up.get(x, x) != x:
            x = up[x]
        return x

    for r in ok.itertuples():
        a, b = root(f"{r.tour}|{r.a}"), root(f"{r.tour}|{r.b}")
        if a != b:
            keep, drop = sorted((a, b), key=lambda k: (size.get(k, (0, 0)), k), reverse=True)
            up[drop] = keep
    ev = {}
    for r in ok.itertuples():
        for x in (r.a, r.b):
            k = f"{r.tour}|{x}"
            if k not in ev or r.votes > ev[k][0]:
                ev[k] = (int(r.votes), float(r.sim), r.how, r.proof)
    out = [dict(tour=k[0], alias=k.split("|")[1], key=root(k).split("|")[1], votes=ev[k][0], sim=round(ev[k][1], 3), how=ev[k][2], proof=ev[k][3])
           for k in sorted(up)]
    return pd.DataFrame(out, columns=["tour", "alias", "key", "votes", "sim", "how", "proof"]), g


def mapping(al):
    return {f"{r.tour}|{r.alias}": f"{r.tour}|{r.key}" for r in al.itertuples()}


def rename(t, al):
    m = mapping(al)
    t = t.copy()
    for c in ("pa", "pb"):
        k = t.tour + "|" + t[c]
        t[c] = k.map(m).fillna(k).str.split("|", n=1).str[1]
    return t


def drop_repeats(t):
    """Keep each match once.  Same pair, same winner, different lists, at most GAP days apart and the same set scores; or at
    most 6 days apart when one copy is not a legal finished score.  The copy with serve counts (then the older list) stays and
    takes the exact match date from the other when it has none."""
    w, l = _wl(t)  # noqa: E741
    stats = t.a_svpt.notna().to_numpy()
    u = pd.DataFrame({"tour": t.tour.to_numpy(), "w": w, "l": l, "ref": ref_day(t).to_numpy(), "s": t.sets_str.to_numpy(),
                      "ok": t.complete.to_numpy(bool), "src": t.source.to_numpy(), "st": stats,
                      "p": t.source.map(PRIO).fillna(9).to_numpy(), "i": np.arange(len(t))}).sort_values(["tour", "w", "l", "ref", "i"])
    A = u.to_numpy(object)
    kill, day_from = {}, {}
    for j in range(len(A) - 1):
        for q in (j + 1, j + 2, j + 3):
            if q >= len(A) or A[q][0] != A[j][0] or A[q][1] != A[j][1] or A[q][2] != A[j][2]:
                break
            x, y = A[j], A[q]
            gap = (y[3] - x[3]).days
            if gap > GAP:
                break
            if x[6] == y[6] or x[9] in kill or y[9] in kill:
                continue
            if (x[4] == y[4] and x[4]) or (gap <= 6 and x[5] != y[5]):
                keep, drop = sorted((x, y), key=lambda r: (not r[5], not r[7], r[8]))
                kill[drop[9]] = keep[9]
    t = t.reset_index(drop=True)
    if "exact_day" in t and kill:
        ex, src, kind, day = np.array(t.exact_day, object), np.array(t.exact_src, object), t.date_kind.to_numpy(), pd.to_datetime(t.day)
        for d, k in kill.items():
            if pd.isna(ex[k]):
                if not pd.isna(ex[d]):
                    day_from[k] = (ex[d], src[d])
                elif kind[d] == "MATCH":
                    day_from[k] = (day[d].strftime("%Y-%m-%d"), "committed_match_date")
        for k, (e, s) in day_from.items():
            ex[k], src[k] = e, s
        t["exact_day"], t["exact_src"] = ex, src
    return t.drop(index=list(kill)).reset_index(drop=True), {"repeats_dropped": len(kill), "exact_days_gained": len(day_from)}


def settle(t, pairs):
    """Matches that two lists give to two different people.  pairs: (tour, right, wrong, list, until): the matches of `wrong` in that
    list (any list when empty) that `right` played too (same opponent and result, same first set, at most GAP days apart) are right's,
    with the rest of the same event, and with everything up to `until` when a date is given.  A copy that `right` already has is
    dropped, also one with another score (same opponent, at most 3 days apart): the better list's row stands."""
    t, rep = t.reset_index(drop=True).copy(), []
    drop = set()
    for tour, right, wrong, lst, until in pairs:
        w, l = _wl(t)  # noqa: E741
        ref, first = ref_day(t), t.sets_str.str.split(" ").str[0]
        mine, met = {}, {}
        for side, me, ot in (("W", w, l), ("L", l, w)):
            for i in np.flatnonzero((t.tour == tour) & (me == right)):
                mine.setdefault((side, ot[i], first[i]), []).append((ref[i], i))
                met.setdefault(ot[i], []).append((ref[i], t.source[i]))
        rows = [i for i in np.flatnonzero((t.tour == tour) & ((w == wrong) | (l == wrong)) & (t.source.eq(lst) if lst else True)) if i not in drop]
        hit = {i: [j for d, j in mine.get(("W", l[i], first[i]) if w[i] == wrong else ("L", w[i], first[i]), []) if abs((d - ref[i]).days) <= GAP] for i in rows}
        events = {(t.source[i], t.tourney_id[i]) for i, h in hit.items() if h}
        moved = 0
        for i in rows:
            if any(j >= 0 for j in hit[i]):
                j = next(j for j in hit[i] if j >= 0)
                if "exact_day" in t and pd.isna(t.exact_day[j]) and (not pd.isna(t.exact_day[i]) or t.date_kind[i] == "MATCH"):
                    known = not pd.isna(t.exact_day[i])
                    t.loc[j, "exact_day"] = t.exact_day[i] if known else pd.Timestamp(t.day[i]).strftime("%Y-%m-%d")
                    t.loc[j, "exact_src"] = t.exact_src[i] if known else "committed_match_date"
                drop.add(i)
            elif not (hit[i] or (t.source[i], t.tourney_id[i]) in events or (until and t.tdate[i] <= pd.Timestamp(until))):
                continue
            elif any(abs((d - ref[i]).days) <= 3 and x != t.source[i] for d, x in met.get(l[i] if w[i] == wrong else w[i], [])):
                drop.add(i)
            else:
                for c in ("pa", "pb"):
                    if t.loc[i, c] == wrong:
                        t.loc[i, c] = right
                moved += 1
        rep.append(dict(tour=tour, right=right, wrong=wrong, list=lst or ",".join(sorted({t.source[i] for i in rows if hit[i]})),
                        matches=len(rows), copies_dropped=sum(i in drop for i in rows), moved=moved))
    return t.drop(index=list(drop)).reset_index(drop=True), rep


def one_key(t, who=None, checked=None):
    """The corrected table -> (table with one key per player and each match once, alias table, counts, the pairs looked at).
    who, checked: see Proof."""
    proof = Proof(who, checked)
    rep = {"rows_before": len(t), "players_before": len(set(t.tour + "|" + t.pa) | set(t.tour + "|" + t.pb))}
    al, g = aliases(t, proof)
    t = rename(t, al)
    apart, settled = g[g.like & ~g.ok], {}
    for _ in range(4):  # a match in which both names differed shows up only after the first merge
        t, done = settle(t, _disputed(t, apart, checked, mapping(al)))
        for x in done:
            y = settled.setdefault((x["tour"], x["right"], x["wrong"]), dict(x, copies_dropped=0, moved=0))
            y["copies_dropped"] += x["copies_dropped"]
            y["moved"] += x["moved"]
        t, r1 = drop_repeats(t)
        rep["repeats_dropped"] = rep.get("repeats_dropped", 0) + r1["repeats_dropped"] + sum(x["copies_dropped"] for x in done)
        rep["exact_days_gained"] = rep.get("exact_days_gained", 0) + r1["exact_days_gained"]
        a2, g2 = aliases(t, proof)
        apart = pd.concat([apart, g2[g2.like & ~g2.ok]])
        if not len(a2):
            break
        t = rename(t, a2)
        m = dict(zip(a2.tour + "|" + a2.alias, a2.key))
        al["key"] = [m.get(f"{x}|{k}", k) for x, k in zip(al.tour, al.key)]
        al = pd.concat([al, a2], ignore_index=True)
    al = al[al.alias != al.key].drop_duplicates(["tour", "alias"], keep="last").reset_index(drop=True)
    al = al[al.alias.str.contains(" ")].reset_index(drop=True)  # nobody is found by one word ("Anna")
    rep["settled"] = list(settled.values())
    same = t.pa.eq(t.pb)
    rep.update(names_merged=len(al), self_matches=int(same.sum()), rows_after=len(t),
               players_after=len(set(t.tour + "|" + t.pa) | set(t.tour + "|" + t.pb)))
    return t[~same].reset_index(drop=True), al, rep, g


def _disputed(t, apart, checked, m):
    """The refused pairs for settle(): (tour, right, wrong, list, until).  The checked file names the right one; otherwise it is the
    name used by the better list."""
    name = lambda tr, n: m.get(f"{tr}|{n}", f"{tr}|{n}").split("|")[1]  # noqa: E731
    out, seen = [], set()
    for r in () if checked is None else checked[checked.same.eq(0)].itertuples():
        wrong = r.b if r.right == r.a else r.a
        out.append((r.tour, name(r.tour, r.right), name(r.tour, wrong), r.wrong_list if isinstance(r.wrong_list, str) else "", r.until if isinstance(r.until, str) else None))
        seen.add((r.tour, *sorted((r.a, r.b))))
    for tr, a, b in dict.fromkeys(zip(apart.tour, apart.a, apart.b)):
        x, y = name(tr, a), name(tr, b)
        if x == y or (tr, *sorted((a, b))) in seen or (tr, *sorted((x, y))) in seen:
            continue
        seen.add((tr, *sorted((x, y))))
        best = [min(t.source[(t.tour == tr) & ((t.pa == n) | (t.pb == n))].map(PRIO).fillna(9), default=9) for n in (x, y)]
        out.append((tr, x, y, "", None) if best[0] <= best[1] else (tr, y, x, "", None))
    return out
