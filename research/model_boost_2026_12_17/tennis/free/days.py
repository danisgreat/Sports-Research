"""Wrong match days.  Most rows come from lists that give only the tournament's start; their match day was borrowed from another list
(ESPN, TennisDB and others) by looking for the same two players within 16 days.  When two players met twice inside 16 days, the
day of the other meeting could be taken: Fritz-Fils, Basel quarter-final of 30 October 2026, got the day of their Paris match,
5 November, because ../data.py accepts any score as a copy of a retirement and took the first match it found.

    wrong(t)        rows whose borrowed day cannot be right: far from the days of the rest of the event, or after the player's next round
    repair(t)       -> (table, list of changes, counts)
A day is replaced only by one that is proved: the day in the list itself (TennisMyLife gives the playing day of each match in
some events, see play_dated).  Otherwise the borrowed day is dropped and the row counts as dated by tournament again (estimated
day, known 21 days after the start), which can never show a result too early."""
from __future__ import annotations

import numpy as np
import pandas as pd

R = {"Q1": 0, "Q2": 1, "Q3": 2, "Q4": 3, "R128": 4, "R64": 5, "R32": 6, "R16": 7, "QF": 8, "SF": 9, "F": 10}
OWN = ("espn", "flashscore", "wiki", "scores24")   # these lists give the day themselves


def _frame(t):
    import data as D
    ex = pd.to_datetime(t.exact_day) if "exact_day" in t else pd.Series(pd.NaT, index=t.index)
    f = pd.DataFrame({"i": np.arange(len(t)), "ev": t.tour + "|" + t.source.astype(str) + "|" + t.mtid.astype(str) + "|" + t.year.astype(str),
                      "tour": t.tour, "source": t.source.astype(str), "level": t.level, "round": t["round"], "r": t["round"].map(R), "tdate": pd.to_datetime(t.tdate),
                      "day": pd.to_datetime(t.day), "d": ex.fillna(pd.to_datetime(t.day).where(t.date_kind.eq("MATCH"))), "pa": t.pa, "pb": t.pb}).reset_index(drop=True)
    f["q"] = f.r.lt(4)
    f["start"] = f.groupby(["ev", "q"]).tdate.transform("min")
    f["dates"] = f[~f.q].groupby("ev").tdate.nunique().reindex(f.ev).fillna(0).to_numpy()
    f["size"] = f[~f.q].groupby("ev").size().reindex(f.ev).fillna(0).to_numpy()
    off = [D.SLAM_OFFSET.get(a, 2) if g == "G" else D.ROUND_OFFSET.get(a, 2) for a, g in zip(f["round"], f.level)]
    f["est"] = f.start + pd.to_timedelta(off, unit="D")
    return f


def play_dated(f):
    """TennisMyLife events whose rows carry the playing day instead of the tournament's start: at least four different dates in
    the main draw, never earlier in a later round (a player's own matches), and, where another list gives the day of at least five of
    its matches, the same day or the next in four of five.  (The dates of the women's Finals of 2021-2024 fail this test.)"""
    m = f[f.source.eq("tml") & ~f.q & (f.dates >= 4) & f.r.notna() & (f.level != "D")]
    s = pd.concat([m[["ev", c, "r", "tdate"]].rename(columns={c: "p"}) for c in ("pa", "pb")]).sort_values(["ev", "p", "r"])
    n = s.groupby(["ev", "p"]).shift(-1)
    bad = set(s.ev[(n.tdate < s.tdate).to_numpy()])
    h = m[["ev"]].assign(d=f.d[m.index], tdate=m.tdate).dropna()
    g = (h.d - h.tdate).dt.days.abs().le(1).groupby(h.ev).agg(["size", "mean"])
    return f.ev.isin((set(m.ev) - bad) & set(g.index[(g["size"] >= 5) & (g["mean"] >= 0.8)])) & ~f.q


def wrong(t, f=None):
    """Boolean array: the row has a borrowed match day that cannot be right."""
    f = _frame(t) if f is None else f
    own = play_dated(f)
    est = f.tdate.where(own, f.est)
    dev = (f.d - est).dt.days.astype(float)
    use = f.d.notna() & f.r.notna() & ~f.source.isin(OWN) & (f.level != "D")
    # an event listed a few days off is not a fault of its rows: compare with the middle of the event's own days
    k = [f.ev, f.q]
    mid, n = dev[use].groupby([x[use] for x in k]).transform("median"), dev[use].groupby([x[use] for x in k]).transform("size")
    dev = dev - mid.where(n >= 4, 0.0).reindex(dev.index).fillna(0.0).round()
    long = f["size"].ge(48) & ~own
    bad = use & np.where(long, (dev < -9) | (dev > 9), dev.abs() >= 4)
    s = pd.concat([f[use][["ev", c, "r", "d", "i"]].rename(columns={c: "p"}) for c in ("pa", "pb")]).sort_values(["ev", "p", "r", "d"])
    n = s.groupby(["ev", "p"]).shift(-1)
    v = ((n.r > s.r) & ((s.d - n.d).dt.days >= 2)).to_numpy()
    a, b, x = s.i[v].to_numpy(int), n.i[v].to_numpy(int), dev.abs().fillna(0).to_numpy()
    bad = np.array(bad, dtype=bool)
    bad[a[x[a] >= x[b]]] = True
    bad[b[x[b] >= x[a]]] = True
    return bad


def repair(t):
    f = _frame(t)
    own, bad = play_dated(f).to_numpy(), wrong(t, f)
    t = t.reset_index(drop=True).copy()
    if "exact_day" not in t:
        t["exact_day"], t["exact_src"] = None, ""
    d, tdate = f.d, f.tdate
    src = t.exact_src.fillna("").astype(str)
    new, why = pd.Series(pd.NaT, index=t.index), pd.Series("", index=t.index)
    # 1. the list's own playing day
    m = own & (d.isna() | ((d - tdate).dt.days.abs() >= 2)).to_numpy()
    new[m], why[m] = tdate[m], "tml_day"
    out = pd.DataFrame({"row_id": t.row_id, "tour": t.tour, "level": t.level, "source": t.source, "event": t.tourney_name, "start": f.start, "round": t["round"], "pa": t.pa,
                        "pb": t.pb, "status": t.status, "sets": t.sets_str, "old_day": d, "old_src": src, "new_day": new, "new_src": why, "estimate": f.tdate.where(own, f.est), "wrong": bad})
    drop = bad & (why == "").to_numpy()
    out.loc[drop, "new_src"] = "dropped"
    out = out[(why != "").to_numpy() | drop]
    put = (why != "").to_numpy()
    t.loc[put, "exact_day"], t.loc[put, "exact_src"] = new[put].dt.strftime("%Y-%m-%d"), why[put]
    t.loc[drop, "exact_day"], t.loc[drop, "exact_src"] = None, ""
    mk = t.date_kind.eq("MATCH").to_numpy()
    t.loc[put & mk, "day"] = new[put & mk]
    t.loc[put & mk, "known"] = new[put & mk] + pd.to_timedelta(np.where(why[put & mk] == "tml_day", 2, 1), unit="D")  # a local date
    k = drop & mk
    t.loc[k, "date_kind"], t.loc[k, "day"], t.loc[k, "known"] = "TOURNEY", f.est[k], f.start[k] + pd.Timedelta(days=21)
    k = own & ~mk                      # estimated from the playing day as if it were the tournament's start
    t.loc[k, "day"], t.loc[k, "known"] = tdate[k], f.start[k] + pd.Timedelta(days=21)
    old = out[out.old_day.notna()]
    truth = old.new_day.fillna(old.estimate)
    rep = dict(rows_with_a_borrowed_day=int((d.notna() & ~f.source.isin(OWN)).sum()), wrong_day=int(len(old)), too_early=int((old.old_day < truth).sum()),
               too_late=int((old.old_day > truth).sum()), replaced_by_list_day=int((old.new_src == "tml_day").sum()),
               dropped=int((old.new_src == "dropped").sum()), day_added=int(out.old_day.isna().sum()), events_with_playing_days=int(f.ev[own].nunique()))
    return t, out, rep
