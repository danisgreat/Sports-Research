"""Build the improvement round's private training tables (DATA agent).  python build_tables.py <name|all>
  nba_availability   edge round team-game deltas (lag / rep_eve / rep_day / oracle) as one row per game, home/away wide,
                     plus the margin/total corrections each information set implies with the coefficients refit each
                     1 January on earlier years (edge_coefficients.csv) - the training inputs behind features.nba_availability.
Other tables are built by their own scripts (ncaa_travel.py, leagues.py, lines_tables.py)."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
BB = HERE.parent
PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball"
OUT = PRIV / "improve_data/tables"


def nba_availability():
    f = pd.read_parquet(PRIV / "edge/team_features.parquet")
    b = pd.read_parquet(PRIV / "edge/box_index.parquet")[["game_id", "team_id", "home_away"]]
    f = f.merge(b, on=["game_id", "team_id"], how="left")
    cols = [c for c in f.columns if c.startswith("D")] + ["n_roster", "team_id"]
    h = f.loc[f.home_away.eq("home"), ["game_id"] + cols].rename(columns={c: c + "_h" for c in cols})
    a = f.loc[f.home_away.eq("away"), ["game_id"] + cols].rename(columns={c: c + "_a" for c in cols})
    w = h.merge(a, on="game_id")
    g = pd.read_parquet(PRIV / "tables/oot_ext.parquet", columns=["game_id", "date", "competition", "home", "away"])
    w = g.merge(w, on="game_id", how="inner")
    co = pd.read_csv(BB / "edge/results/edge_coefficients.csv")
    w["year"] = w.date.str[:4].astype(int)
    for v in ("lag", "rep_eve", "rep_day", "orc"):
        cv = co.loc[co.variant.eq(v)] if v in set(co.variant) else None
        if cv is None or not len(cv):
            continue
        m = cv.loc[cv.family.eq("margin")].set_index("year")
        t = cv.loc[cv.family.eq("total")].set_index("year")
        mm = {"m_min": (w[f"Dmin_{v}_h"] - w[f"Dmin_{v}_a"]) / 10, "m_gs": (w[f"Dgs_{v}_h"] - w[f"Dgs_{v}_a"]) / 10}
        tt = {"t_min": (w[f"Dmin_{v}_h"] + w[f"Dmin_{v}_a"]) / 10, "t_pts": (w[f"Dpts_{v}_h"] + w[f"Dpts_{v}_a"]) / 10,
              "t_gs": (w[f"Dgs_{v}_h"] + w[f"Dgs_{v}_a"]) / 10}
        w[f"adj_m_{v}"] = sum(w.year.map(m[k]) * x for k, x in mm.items())
        w[f"adj_t_{v}"] = sum(w.year.map(t[k]) * x for k, x in tt.items())
    w = w.sort_values("date").reset_index(drop=True)
    OUT.mkdir(parents=True, exist_ok=True)
    w.to_parquet(OUT / "nba_availability.parquet", index=False)
    print("nba_availability", w.shape, w.date.min(), w.date.max(),
          {v: int(w[f"adj_m_{v}"].notna().sum()) for v in ("lag", "rep_eve", "rep_day", "orc") if f"adj_m_{v}" in w})


if __name__ == "__main__":
    nba_availability()
