"""p of this version against the version before the identity fix, on names only (no result is read).   python identity_check.py OLD_FOLDER
Writes results/identity_check.csv (counts) and results/identity_check_changed.csv (every changed fixture). Fixtures: the distinct pairings stored
since 1 Sep 2025 (a random 6,000) and those in the recent-schedule table after 15 Dec 2026, all asked for on 28 Dec 2026 without rest dates."""
import importlib.util
import sys
from pathlib import Path

import lab as LB  # first: paths
import pandas as pd
import predict_free as N

FAM = [dict(family=f, side="OVER", line=k) for f, k in (("PERIOD", .5), ("TOTAL", 2.5), ("CORNERS", 9.5))]


def main(old):
    spec = importlib.util.spec_from_file_location("free_old", Path(old) / "predict_free.py")
    O = importlib.util.module_from_spec(spec); spec.loader.exec_module(O)
    table, N.SCHEDULE = N.SCHEDULE.TABLE, None                              # last-played dates are a separate change
    g = pd.read_parquet(LB.PRIV / "tables/games.parquet", columns=["comp", "date", "home", "away", "kh", "ka"])
    a = g[g.date >= "2025-09-01"].drop_duplicates(["comp", "kh", "ka"]).sample(6000, random_state=3).assign(source="stored")
    b = pd.read_csv(table); b = b[(b.sport == "Soccer") & (b.date > "2026-12-15")].rename(columns={"competition": "comp"}).assign(source="recent")
    F, info = N.finder(); rows = []
    for r in pd.concat([a, b[["comp", "home", "away", "source"]]]).itertuples():
        q = dict(competition=r.comp, home=r.home, away=r.away, scheduled_start="2026-12-28T15:00:00Z")
        x, y = O.predict(q, FAM), N.predict(q, FAM)
        rs, rows_ = O.resolver(), O.load()[4]["teams"]
        c0 = rs.comp(r.comp); w = bool(O.WOMEN.search(r.comp))
        c0_used = c0
        ho, ao = (rs.team(z, c0, 0, w)[0] for z in (r.home, r.away))
        if c0 is None:
            c0_used = next((rows_[i].get("last_comp") for i in (ho, ao) if i is not None), None)
        c1, k, ctry, _ = F.competition(r.comp)
        hn, an = (F.side(z, c1, k, ctry, r.comp)[0] for z in (r.home, r.away))
        miss = [m for m in y[1]["info_missing"] if m.startswith("history of") or m.startswith("name of")]
        why = ("side" if (ho, ao) != (hn, an) else "") + (" competition" if c0_used != c1 else "")
        rows.append(dict(source=r.source, competition=r.comp, home=r.home, away=r.away, old_competition=c0_used, new_competition=c1,
                         old_home=ho is not None and rows_[ho]["key"], new_home=hn is not None and F.teams[hn]["key"], old_away=ao is not None and rows_[ao]["key"],
                         new_away=an is not None and F.teams[an]["key"], matching=why.strip() or "same", unknown="; ".join(miss),
                         **{f"{n}_{f['family']}": z["p"] for n, v in (("old", x), ("new", y)) for f, z in zip(FAM, v)}))
    T = pd.DataFrame(rows)
    same = pd.concat([(T[f"old_{f['family']}"] == T[f"new_{f['family']}"]) | T[f"old_{f['family']}"].isna() & T[f"new_{f['family']}"].isna() for f in FAM], axis=1).all(axis=1)
    T["p"] = same.map({True: "identical", False: "changed"})
    S = T.groupby(["source", "matching", "p"]).size().rename("fixtures").reset_index()
    S.to_csv(LB.RES / "identity_check.csv", index=False)
    T[(T.p == "changed") | (T.matching != "same")].to_csv(LB.RES / "identity_check_changed.csv", index=False)
    print(S.to_string())
    d = T[(T.matching == "same") & (T.p == "changed")]
    print("same matching, p changed:", len(d)); print(d.head(20).to_string())
    print(T[(T.source == "stored") & (T.matching != "same")].drop(columns=["source"]).head(40).to_string())


if __name__ == "__main__":
    main(sys.argv[1])
