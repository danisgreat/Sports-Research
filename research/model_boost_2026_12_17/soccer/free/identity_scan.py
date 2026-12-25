"""Scan the stored history for sides of one kind whose games sit under a key of another kind, and write
results/identity_scan.csv (every mixed key), results/identity_scan_summary.csv and params/identity.json (kinds and countries that
identity.py needs). Reads tables/games.parquet to 15 Dec 2026; changes no rating.   python identity_scan.py"""
from __future__ import annotations

import json

import pandas as pd

import lab as LB  # first: it puts the soccer folder on the path
import identity as I
import kinds as K


def sides(g):
    a = g[["comp", "country", "date", "home", "kh"]].set_axis(["comp", "country", "date", "name", "key"], axis=1)
    b = g[["comp", "country", "date", "away", "ka"]].set_axis(["comp", "country", "date", "name", "key"], axis=1)
    L = pd.concat([a.assign(gid=g.index), b.assign(gid=g.index)])
    u = L[["name", "comp"]].drop_duplicates()
    u["kind"] = [K.of_side(n, c) for n, c in zip(u.name, u.comp)]
    return L.merge(u, on=["name", "comp"])


def main():
    g = pd.read_parquet(LB.PRIV / "tables/games.parquet").reset_index(drop=True)
    L = sides(g)
    n = L.groupby(["key", "kind"]).size().rename("n").reset_index().sort_values(["key", "n"], ascending=[True, False])
    own = n.drop_duplicates("key").set_index("key").kind                    # the kind most of the key's games have
    L["own"] = L.key.map(own)
    L["odd"] = L.kind != L.own
    recent = L.date >= g.date.max() - pd.Timedelta(days=3 * 365)
    mix = L[L.key.isin(L.key[L.odd])]
    t = mix.groupby("key").agg(key_kind=("own", "first"), games=("odd", "size"), other_kind_games=("odd", "sum"), last=("date", "max"))
    r = mix[mix.date >= g.date.max() - pd.Timedelta(days=3 * 365)].groupby("key").odd.agg(["size", "sum"])
    t["games_3y"], t["other_3y"] = r["size"].reindex(t.index).fillna(0).astype(int), r["sum"].reindex(t.index).fillna(0).astype(int)
    od = mix[mix.odd]
    t["other_kinds"] = od.groupby("key").kind.agg(lambda s: "|".join(sorted(set(s))))
    t["other_names"] = od.groupby("key").name.agg(lambda s: "|".join(pd.unique(s)[:4]))
    t["other_competitions"] = od.groupby("key").comp.agg(lambda s: "|".join(x[7:] for x in pd.unique(s)[:5]))
    t["share_3y"] = (t.other_3y / t.games_3y.clip(lower=1)).round(3)
    t = t.sort_values("other_kind_games", ascending=False)
    t.to_csv(LB.RES / "identity_scan.csv")
    comps = {c: [K.of_competition(c), I.same_country(x)] for c, x in g.groupby("comp").country.first().items()}
    # the league a side plays in: its last domestic one that is no cup, when it played there in the last 120 days of the league
    cups = set(g.comp[g.cup | g.intl_club]) | {c for c, v in comps.items() if v[1] == "intl" or I.cup_text(c)}
    dom = L[~L.comp.isin(cups)]
    end = dom.groupby("comp").date.max()
    d = dom.sort_values("date").groupby("key").agg(comp=("comp", "last"), date=("date", "max"))
    d = d[(d.comp.map(end) - d.date).dt.days <= 120]
    league = {c: dict(active=bool((g.date.max() - end[c]).days <= 120), sides=sorted(q.index)) for c, q in d.groupby("comp")}
    bad = set(od.gid)
    any_mixed = set(mix.gid)
    rows = [("side-rows in the history", len(L)), ("games in the history", len(g)), ("keys", L.key.nunique()), ("keys that mix kinds", len(t)),
            ("games in which a side sits under a key of another kind", len(bad)),
            ("  of these in the last 3 years", int(g.index.isin(list(bad))[(g.date >= g.date.max() - pd.Timedelta(days=3 * 365)).to_numpy()].sum())),
            ("  women and men mixed", od[(od.kind.str.startswith("women")) != (od.own.str.startswith("women"))].gid.nunique()),
            ("  reserve or third team under a senior key", od[od.kind.isin(["reserve", "third"]) & (od.own == "men")].gid.nunique()),
            ("  senior games under a key that is mostly reserve", od[(od.kind == "men") & od.own.isin(["reserve", "third"])].gid.nunique()),
            ("  under-age team under a senior key", od[od.kind.str.contains(r"u\d|youth") & (od.own == "men")].gid.nunique()),
            ("men's games rated in the women's pool (key intl-w)", L[L.key.str.startswith("intl-w|") & (L.kind == "men")].gid.nunique()),
            ("games that involve any mixed key", len(any_mixed))]
    for k, v in L.groupby("kind").size().items():
        rows.append((f"side-rows of kind {k}", int(v)))
    pd.DataFrame(rows, columns=["what", "n"]).to_csv(LB.RES / "identity_scan_summary.csv", index=False)
    old = LB.HERE / "params/identity.json"
    info = json.loads(old.read_text()) if old.exists() else {}
    info.update(comps=comps, league=league, keys={k: v for k, v in own.items() if v != "men"},
                mixed={k: [int(r.other_3y), int(r.games_3y), r.other_kinds] for k, r in t.iterrows() if r.share_3y >= 0.05})
    old.write_text(json.dumps(info, indent=0, sort_keys=True))
    print(pd.DataFrame(rows).to_string(index=False, header=False))
    print(t.drop(columns=["other_names"]).head(45).to_string())
    print(old.stat().st_size, "bytes;", len(info["mixed"]), "keys with 5% or more of another kind in 3 years")


if __name__ == "__main__":
    main()
