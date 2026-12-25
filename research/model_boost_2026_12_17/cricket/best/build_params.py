"""Committed lookup tables for predict_best.py (research only, 18 December 2026).

    python research/model_boost_2026_12_17/cricket/best/build_params.py

params/players.json  Cricsheet player id -> [Cricsheet name, recent teams, last match day ordinal] for every player
                     with a T20/Hundred/ODI match since 1 Jan 2023, plus the batting/bowling records (as of 15 Dec 2026,
                     the same online ratings as ../params/state.json) of those players that state.json leaves out
                     (state.json keeps only players on a current team sheet). Lets a "Lineups:" line be read.
params/venues.json   venue key (model.venue_key) -> [ground as Cricsheet writes it, city], grounds used since 2012, so
                     a "Venue:" line finds the ground and its city (the city-familiarity input).
Both are built from the private Cricsheet tables (data.py); no bookmaker data.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
SPORT = HERE.parent
sys.path.insert(0, str(SPORT))
import model as M  # noqa: E402

PRIV = Path(os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/cricket"))
CUTOFF = "2026-12-15"


def rnd(x):
    if isinstance(x, float):
        return round(x, 5)
    if isinstance(x, list):
        return [rnd(v) for v in x]
    return x


def main():
    inn = pd.read_parquet(PRIV / "innings.parquet")
    pl = pd.read_parquet(PRIV / "players.parquet")
    inn = inn[inn.date <= pd.Timestamp(CUTOFF)]
    pl = pl[pl.date <= pd.Timestamp(CUTOFF)]
    _, state, _ = M.build_table(inn, pl)
    committed = json.loads((SPORT / "params" / "state.json").read_text())
    recent = pl[pl.date >= pd.Timestamp("2023-01-01")].sort_values("date")
    names = {}
    for pid, g in recent.groupby("player"):
        teams = list(dict.fromkeys(M.canon(t) for t in reversed(g.team.tolist())))[:4]
        names[pid] = [g.name.iloc[-1], teams, int(g.date.iloc[-1].toordinal())]
    bat = {k: rnd(v) for k, v in state["bat"].items() if k.split("|")[0] in names and k not in committed["bat"]}
    bowl = {k: rnd(v) for k, v in state["bowl"].items() if k.split("|")[0] in names and k not in committed["bowl"]}
    # the committed records must agree with this rebuild (same data, same cutoff)
    for k in list(committed["bat"])[:200]:
        assert all(abs(a - b) < 1e-3 for a, b in zip(committed["bat"][k], state["bat"][k])), k
    (HERE / "params").mkdir(exist_ok=True)
    (HERE / "params" / "players.json").write_text(json.dumps(
        {"cutoff": CUTOFF, "source": "Cricsheet all_json.zip 2026-12-16 (ODC-BY)", "names": names, "bat": bat,
         "bowl": bowl}, separators=(",", ":")))
    v = inn[inn.date >= pd.Timestamp("2012-01-01")][["venue", "city", "date"]].copy()
    v["key"] = v.venue.map(M.venue_key)
    v["city"] = v.city.fillna("")
    v.loc[v.city.eq("") & v.venue.str.contains(","), "city"] = v.venue.str.split(",").str[-1].str.strip()
    venues = {}
    for key, g in v.groupby("key"):
        city = g.city[g.city.ne("")].mode()
        venues[key] = [g.venue.mode().iloc[0], city.iloc[0] if len(city) else ""]
    (HERE / "params" / "venues.json").write_text(json.dumps({"cutoff": CUTOFF, "venues": venues},
                                                            separators=(",", ":")))
    for f in ("players.json", "venues.json"):
        print(f, (HERE / "params" / f).stat().st_size)


if __name__ == "__main__":
    main()
