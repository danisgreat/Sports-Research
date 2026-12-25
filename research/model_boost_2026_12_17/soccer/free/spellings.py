"""Add `spellings` to params/identity.json: {competition: {name in lower case: club key}} for names that the rules of identity.py would give to
another club, or to none. Two sources: every name under which games are stored in a competition (club of the latest game), and every other
spelling of a club that no second club shares, in the competitions that club has played in. Run after identity_scan.py.

Why: a tie between two clubs of one name goes to the one that played last, so refreshing one league can move a name in another (Nacional of
Uruguay and of Paraguay in the Copa Libertadores), and a club new to a competition is taken for a near name in it (Club Brugge for Cercle).

A name is pinned only to a club with a real history (MIN_GAMES) that is still active. Below that, the games are usually a few strays of a club
stored under a second key ("intl|caernarfon"), and the rules' answer, the full history, is the better one. OTHER lists the small clubs that were
read one by one and are another club than the one the rules find.   python spellings.py"""
from __future__ import annotations

import json

import pandas as pd

import lab as LB  # first: it puts the soccer folder on the path
import kinds as K
import predict_free as PF

MIN_GAMES, DAYS = 100, 3 * 365
HAND = {"Soccer/Peru top tier": {"utc cajamarca": "peru|universidad tecnica", "utc": "peru|universidad tecnica"}}     # FC Cajamarca is another club
OTHER = {"greece|niki volos", "austria|austria salzburg", "italy|lecco", "chad|gazelle", "chad|renaissance", "chad|aiglons", "chad|aiglons nd",
         "congo-dr|simba", "cote-divoire|academie fad", "bahrain|al ittifaq", "saudi-arabia|al arabi", "australia|sorrento", "spain|hernan cortes",
         "intl|palencia", "nat|samoa"}
LEAVE = {"wellington phoenix (nzl)", "billingham (eng)", "fc inter", "cd guadalajara"}      # the A-League club, not the reserves; Billingham is
#                                                                not Gillingham; more often Milan than Turku; more often Mexico than Spain


def stored(g):
    """One row per competition and spelling: the club of its latest game."""
    L = pd.concat([g[["comp", "date", "home", "kh"]].set_axis(["comp", "date", "name", "key"], axis=1),
                   g[["comp", "date", "away", "ka"]].set_axis(["comp", "date", "name", "key"], axis=1)])
    L["low"] = L.name.str.strip().str.casefold()
    return L[L.low.ne("")].sort_values("date").drop_duplicates(["comp", "low"], keep="last")


def candidates(F, g):
    """{(competition, name): (key, stored under this very name in the last DAYS)}."""
    S = stored(g)
    late = g.date.max() - pd.Timedelta(days=DAYS)
    use = {(r.comp, r.low): (r.key, r.date >= late) for r in S.itertuples()}
    owners, comps = {}, {}
    for i, t in enumerate(F.teams):
        for n in t["names"].split("|"):
            owners.setdefault((F.kind[i], n.strip().casefold()), set()).add(t["key"])
    for a in ("kh", "ka"):
        for c, k in g[["comp", a]].drop_duplicates().itertuples(index=False):
            comps.setdefault(k, set()).add(c)
    for (_, n), k in owners.items():
        if n and len(k) == 1:
            for c in comps.get(next(iter(k)), ()):
                use.setdefault((c, n), (next(iter(k)), False))
    return use


def choose(F, use):
    row, out = {t["key"]: i for i, t in enumerate(F.teams)}, {c: dict(d) for c, d in HAND.items()}
    newest = max(int(t["last"]) for t in F.teams)
    for (comp, n), (key, recent) in sorted(use.items()):
        if key not in row or n in LEAVE:
            continue
        t, kind = F.teams[row[key]], F.kind[row[key]]
        if int(t["last"]) < newest - DAYS or not recent and K.of_side(n, comp) != kind:      # "Young Boys II" stays apart from Young Boys
            continue
        c, ck, country, _ = F.competition(comp)
        i = F.side(n, c, ck, country, comp)[0]
        if c != comp or i == row[key]:
            continue
        if i is None or int(t["ng"]) >= MIN_GAMES or key in OTHER:
            out.setdefault(comp, {}).setdefault(n, key)
    return out


def main():
    f = LB.HERE / "params/identity.json"
    info = json.loads(f.read_text())
    info["spellings"] = {}
    f.write_text(json.dumps(info, indent=0, sort_keys=True))
    PF.finder.cache_clear()
    F = PF.finder()[0]
    g = pd.read_parquet(LB.PRIV / "tables/games.parquet", columns=["comp", "date", "home", "away", "kh", "ka"])
    info["spellings"] = out = choose(F, candidates(F, g))
    f.write_text(json.dumps(info, indent=0, sort_keys=True))
    print("spellings", sum(map(len, out.values())), "in", len(out), "competitions")


if __name__ == "__main__":
    main()
