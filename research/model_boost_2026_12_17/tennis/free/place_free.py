"""The facts of the place (variant D1, plan_20261223.md) for the served model: how matches at the same tournament went, the home country, the
players' own record there.  derived.py works them out for training; this file saves them small and reads them back without pandas.

Saved by live_free.py in free/params:
    free_place.csv.gz         fading sums per place ("V|...") and per player and place ("R|...") at the first saved state
    free_place_events.csv.gz  what each later match adds, by the day its result became known
    free_home.csv.gz          country of places and players
A place that is not known, or a competition text that names none, gives 0 everywhere: then only the other facts speak.  The weekly refresh does
not move these sums (they fade over two and four years); a refit does."""
from __future__ import annotations

import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE), str(HERE.parent)) if p not in sys.path]
import resolve  # noqa: E402

# words that name a tour or an event, never a town; a few old events are listed as just "ATP" or "WTA"
NO_TOWN = {"atp", "wta", "itf", "utr", "tour", "world", "tennis", "men", "women", "mens", "womens", "s", "singles", "ladies", "final", "finals", "masters", "series",
           "next", "gen", "qualifying", "qualifiers", "qualification", "cup", "open", "championship", "championships", "challenger", "international", "tournament", "event", "the", "of", "de"}
SURF = ("Hard", "Clay", "Grass", "Carpet", "")
PLACE, REC = (730., 30.), (1500., 4.)      # fading time in days, pull towards 0; the same numbers as derived.State
FIELDS = ("v_gps", "v_tbr", "v_sv", "home", "rec")


def add(s, k, day, days, v):
    """One result into the fading sums s[k] = [day, weight, sums...] (derived.Sums.add)."""
    q = s.get(k)
    if q is None:
        s[k] = [day, 1., *v]
        return
    a = math.exp(-abs(day - q[0]) / days)
    if day >= q[0]:
        s[k] = [day, *(x * a + y for x, y in zip(q[1:], (1., *v)))]
    else:
        s[k] = [q[0], *(x + y * a for x, y in zip(q[1:], (1., *v)))]


def read(s, k, day, days, prior, n):
    q = s.get(k)
    if q is None:
        return [0.] * n
    a = math.exp(-max(day - q[0], 0) / days)
    return [x * a / (q[1] * a + prior) for x in q[2:]]


def parse(base, events, home):
    """The saved files, read once: sums per place, sums per player and place, later matches, countries, and the words of every place name."""
    v, r, words = {}, {}, {}
    for q in base:
        (v if q["key"][0] == "V" else r)[q["key"][2:]] = [int(q["day"]), float(q["w"]), *(float(x) for x in (q["s1"], q["s2"], q["s3"]) if x != "")]
    ev = [(int(e["known"]), int(e["day"]), e["a"], e["b"], e["place"], float(e["res"]), [float(e[c]) for c in ("dg", "dt", "ds")]) for e in events]
    for tour, name in {tuple(k.split("|")[:2]) for k in [*v, *(e[4] for e in ev)]} | {(t, k[2:]) for k in home if k[0] == "V" for t in "MW"}:
        for w in name.split():
            words.setdefault((tour, w), set()).add(name)
    return v, r, ev, home, words


class Places:
    """State on one day: `files` (from parse) with the matches whose result was known by then."""

    def __init__(self, files, day):
        self.v, self.r, ev, self.home, self.words = files
        self.v, self.r = dict(self.v), dict(self.r)
        for known, d, a, b, place, res, gain in ev:
            if known <= day:
                add(self.v, place, d, PLACE[0], gain)
                add(self.r, f"{a}|{place}", d, REC[0], [res])
                add(self.r, f"{b}|{place}", d, REC[0], [-res])

    def find(self, text, tour, surface=""):
        """The place a competition text names.  Every word of the place must be in the text; the place with most town words wins, then the
        most played one.  A name without a town word ("ATP Finals") counts only if the text says nothing else."""
        t = {w for w in resolve.norm_name(re.sub(r"\d+", " ", str(text))).split()}
        town = lambda n: sum(len(w) > 1 and w not in NO_TOWN for w in n.split())  # noqa: E731
        c = {n for w in t for n in self.words.get((tour, w), ()) if set(n.split()) <= t and (town(n) or set(n.split()) == t)}
        size = lambda n: sum(self.v.get(f"{tour}|{n}|{s}", (0, 0.))[1] for s in ((surface,) if surface else SURF))  # noqa: E731
        return max(c, key=lambda n: (town(n), size(n), n)) if c else ""

    def facts(self, text, tour, surface, level, a, b, day):
        """-> ({field: value}, the place or '')."""
        name = self.find(text, tour, surface)
        if not name:
            return dict.fromkeys(FIELDS, 0.), ""
        land, k = self.home.get("V|" + name, ""), "" if level == "D" else f"{tour}|{name}|{surface}"
        at = [float(land != "" and self.home.get(p) == land) for p in (a, b)]
        p = read(self.v, k, day, *PLACE, 3)
        rec = read(self.r, f"{a}|{k}", day, *REC, 1)[0] - read(self.r, f"{b}|{k}", day, *REC, 1)[0]
        return dict(zip(FIELDS, (*p, at[0] - at[1], rec))), name


def export(t, f, nation, first, active):
    """What training used, as rows for the three files.  t, f: table and features in the same order; first: day of the first saved state."""
    import numpy as np
    import derived as V
    R, day, known = V.rows(t, f, nation), t.day_ord.tolist(), t.known_ord.to_numpy()
    ok = t.complete.to_numpy(bool) & ~t.winner_conflict.fillna(False).to_numpy().astype(bool)
    o = np.lexsort((np.arange(len(t)), known))
    o, S, ev = o[ok[o]], V.State(), []
    g = lambda x, n=5: f"{x:.{n}g}"  # noqa: E731
    for i in o.tolist():
        a, b, v, _, _, res, dg, dt, ds = R[i]
        if not v:
            continue
        if known[i] <= first:
            S.apply(R[i], day[i])
        else:
            ev.append(dict(known=int(known[i]), day=day[i], a=a, b=b, place=v, res=g(res), dg=g(dg), dt=g(dt), ds=g(ds)))
    base = [dict(key="V|" + k, day=q[0], w=g(q[1]), s1=g(q[2]), s2=g(q[3]), s3=g(q[4])) for k, q in sorted(S.place.s.items())]
    for (p, v), q in sorted(S.rec.s.items()):
        if p in active and q[1] * math.exp(-(first - q[0]) / REC[0]) > .25:      # the rest is one match of more than five years ago
            base.append(dict(key=f"R|{p}|{v}", day=q[0], w=g(q[1]), s1=g(q[2]), s2="", s3=""))
    names = {k.split("|")[1] for k in S.place.s} | {e["place"].split("|")[1] for e in ev}
    home = [dict(key="V|" + v, country=c) for v, c in sorted(V.countries(t.assign(venue=t.tourney_name.map({x: V.venue(x) for x in t.tourney_name.unique()}))).items()) if v in names]
    home += [dict(key=k, country=c) for k, c in sorted(nation.items()) if k in active]
    return base, ev, home
