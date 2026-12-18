#!/usr/bin/env python3
"""Cross-checks of the named selections (research only, 18 December 2026).  -> results/selection_checks.csv

1. Timing: every TEAMS article used must be published before the bounce (hours_before > 0); distribution by comp/year.
2. Named vs played (AFL, afltables as-played line-ups, an independent source): share of named 'In' players who played
   that game for that team, and share of named 'Out' players who did not play. Name matching is initial(s)+surname.
"""
from __future__ import annotations

import os
import re
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import PRIV0, RES, TAB  # noqa: E402
from build_features import _name_key  # noqa: E402


def main():
    m = pd.read_csv(os.path.join(TAB, "selection_games.csv"))
    ft = pd.read_csv(os.path.join(TAB, "feature_table.csv"))
    g = ft.reset_index(drop=True)
    pg = pd.read_csv(os.path.join(PRIV0, "best", "tables", "player_games.csv"))
    played: dict = {}
    for dt, team, name in zip(pg.date, pg.team, pg.player):
        parts = str(name).split(" ")
        for k in ((team, parts[0][:1].lower(), " ".join(parts[1:]).lower()),
                  (team, parts[0][:2].lower(), " ".join(parts[1:]).lower())):
            played.setdefault((dt, k), True)
    import validate as V  # noqa: E402
    d, _ = V.load()
    d = d.reset_index(drop=True)
    m["date"] = d.date.to_numpy()[m.gidx.astype(int)]
    m["comp"] = d.comp.to_numpy()[m.gidx.astype(int)]
    m["year"] = m.date.str[:4]
    rows = []
    tm = m[m.kind == "teams"]
    for (comp, y), gg in tm.groupby(["comp", "year"]):
        rows.append(dict(check="hours_before_bounce", comp=comp, year=y, n=len(gg), min=gg.hours_before.min(),
                         median=gg.hours_before.median(), max=gg.hours_before.max(),
                         share=float((gg.hours_before > 0).mean())))
    afl = tm[tm.comp == "AFL"]
    for y, gg in afl.groupby("year"):
        ins_ok = ins_n = outs_ok = outs_n = 0
        for _, r in gg.iterrows():
            team = r.h if r.side == "home" else r.a
            for nm in [x for x in str(r.ins).split(";") if x.strip() and x != "nan"]:
                ins_n += 1
                ins_ok += played.get((r.date, _name_key(team, nm)), False)
            for nm in [x for x in str(r.outs).split(";") if x.strip() and x != "nan"]:
                if re.search(r"\((medi|sub|unused)", nm, re.I):
                    continue      # last week's (medical) substitute: listed as out but often the sub again
                nm = re.sub(r"\(.*?\)", "", nm)
                outs_n += 1
                outs_ok += not played.get((r.date, _name_key(team, nm)), False)
        rows.append(dict(check="named_in_played (afltables)", comp="AFL", year=y, n=ins_n, share=ins_ok / max(ins_n, 1)))
        rows.append(dict(check="named_out_not_played (afltables)", comp="AFL", year=y, n=outs_n,
                         share=outs_ok / max(outs_n, 1)))
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(RES, "selection_checks.csv"), index=False)
    print(out.to_string())


if __name__ == "__main__":
    sys.path[:0] = [os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "best")]
    main()
