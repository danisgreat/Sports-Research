"""The rebuilt baseball training table (23 Dec 2026): the private table, less the CPBL seasons the owner keeps empty, plus the new rows whose terms allow it (CPBL 2023-26, rebas.tw Open Data, ODC-By 1.0).
    python build_table.py   -> data/baseball/retrain/{games,starters}.parquet
CPBL 2012-14 and 2020-22 are left out. The 368 CPBL games of 2026 that both sources hold are taken once, from rebas.tw.
Training cutoff set by the owner: 22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00Z. The last game on file is of 15 December 2026, so every row was over long before it.
Rows read on 23 December from MLB's Stats API, the KBO's site and Flashscore are not in here: their terms forbid it (reports/baseball.md)."""
from pathlib import Path

import numpy as np
import pandas as pd

SW = Path((Path.home() / "sports_swarm_20261223").as_posix())

T, B, OUT = SW / "training/model_boost_2026_12_17/baseball", SW / "data/baseball", SW / "data/baseball/retrain"
CLOSED = [2012, 2013, 2014, 2020, 2021, 2022]
CUT = "2026-12-21"                      # games dated before it were all over by 2026-12-21T13:00Z, wherever they were played
KEY = ["date", "home", "away", "hs", "as_"]
LINE = ["reg_h", "reg_a", "innings", "h_bat", "a_bat"]


def main():
    OUT.mkdir(exist_ok=True)
    g = pd.read_parquet(T / "games.parquet")
    g["date"] = g.date.astype(str).str[:10]
    st = pd.read_parquet(T / "starters.parquet")
    n0, cp = len(g), g.comp.eq("CPBL")
    out = cp & (g.season.isin(CLOSED) | g.season.eq(2026))
    print("private rows", n0, "| CPBL rows taken out:", g.loc[out].groupby("season").size().to_dict())
    g = g.loc[~out]
    new = pd.read_csv(B / "gap_fill_games.csv.gz", dtype={"home_sp": str, "away_sp": str})
    new[["home_sp", "away_sp"]] = new[["home_sp", "away_sp"]].fillna("")
    s2 = pd.read_csv(B / "gap_fill_starters.csv.gz")
    assert set(new.source) == {"rebas.tw Open Data (ODC-By 1.0)"}
    print("new rows:", new.groupby(["comp", "season"]).size().to_dict())
    g = pd.concat([g, new[[c for c in g.columns if c in new.columns]]], ignore_index=True)
    g = g.sort_values(["date", "comp", "gid"]).reset_index(drop=True)
    st = pd.concat([st, s2[[c for c in st.columns if c in s2.columns]]], ignore_index=True)
    st = st.loc[st.gid.isin(g.gid)]
    c = g.loc[g.comp.eq("CPBL")]
    assert not c.season.isin(CLOSED).any() and g.gid.is_unique and (g.date < CUT).all() and not g[KEY + ["season", "park"]].isna().any().any()
    twice = g.groupby(["comp"] + KEY).size()
    print("same day, clubs and score twice:", int((twice > 1).sum()), {c: int((v > 1).sum()) for c, v in twice.groupby(level=0) if (v > 1).any()})
    bad = g.reg_h.notna() & ((g.reg_h > g.hs) | (g.reg_a > g.as_))
    g.loc[bad, LINE] = np.nan               # an impossible inning score is dropped, the final score stays
    print("inning score above the final score, dropped:", g.loc[bad, "gid"].tolist())
    bad = g.reg_h.notna() & ((g.reg_h > g.hs) | (g.reg_a > g.as_))
    print("rows", len(g), "| regulation above final", int(bad.sum()), "| range", g.date.min(), g.date.max(), "| starter rows", len(st))
    print(g.groupby("comp").agg(rows=("gid", "size"), first=("season", "min"), last=("date", "max"), innings=("reg_h", lambda s: int(s.notna().sum())), starters=("home_sp", lambda s: int((s != "").sum()))).to_string())
    print(g.groupby("source").size().to_string())
    print("CPBL by season", c.groupby("season").agg(n=("gid", "size"), innings=("reg_h", lambda s: int(s.notna().sum()))).T.to_string())
    g.to_parquet(OUT / "games.parquet", index=False)
    st.to_parquet(OUT / "starters.parquet", index=False)


if __name__ == "__main__":
    main()
