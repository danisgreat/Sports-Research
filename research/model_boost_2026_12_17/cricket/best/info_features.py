"""Team-sheet feature variants for the information-key ablation (research only, 18 December 2026).

The base model (../model.py) rates each side by its LAST known team sheet. A request can now carry
"Lineups:" (the announced XI, known at the toss) and "Out:" (players missing). This module rebuilds, in one strictly
lagged pass over every innings, the eight team-sheet features under three variants:

    last     the base model's own features (last team sheet; must equal features.parquet)
    xi       the game's own announced XI (Cricsheet "players" lists; public at the toss, before the first ball)
    out      the last team sheet with the players who did not play removed (what an "Out:" line tells; no
             replacements are known)

Player ratings are the state before the game's day in every variant: only the sheet differs.

    python research/model_boost_2026_12_17/cricket/best/info_features.py      # writes private xi_variants.parquet
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SPORT = HERE.parent
sys.path.insert(0, str(SPORT))
import model as M  # noqa: E402

PRIV = Path(os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/cricket"))
OUT = PRIV / "best"
XI_COLS = ["xi_bat_r", "xi_bat_o", "xi_bat_known", "xi_bowl_r", "xi_bowl_w", "xi_bowl_known", "xi_pp_bat", "xi_pp_bowl"]


def sheet_feats(state, sheet_bat, sheet_bowl, fmt):
    fmtc = "ODI" if fmt == "ODI" else "T20"
    sa = M.sheet_strength(state, sheet_bat, fmtc)
    sb = M.sheet_strength(state, sheet_bowl, fmtc)
    return [*sa[:3], *sb[3:6], sa[6], sb[7]]


def build():
    inn = pd.read_parquet(PRIV / "innings.parquet")
    pl = pd.read_parquet(PRIV / "players.parquet")
    state = M.blank_state()
    inn = inn.sort_values(["date", "match_id", "inns"]).reset_index(drop=True)
    meta = inn[["match_id", "comp", "fmt"]].drop_duplicates("match_id").set_index("match_id")
    pl = pl[pl.match_id.isin(meta.index)].copy()
    pl["comp"] = meta.comp.reindex(pl.match_id).to_numpy()
    pl["fmt"] = meta.fmt.reindex(pl.match_id).to_numpy()
    pl_by_day = {d: g.to_dict("records") for d, g in pl.groupby(pl.date.map(lambda t: t.toordinal()))}
    yp = np.select([inn.fmt.eq("ODI"), inn.fmt.eq("HUN")], [inn.y_o10, inn.y_o5], inn.y_o6)
    vp = np.select([inn.fmt.eq("ODI"), inn.fmt.eq("HUN")], [inn.valid_o10, inn.valid_o5], inn.valid_o6).astype(bool)
    recs = inn.assign(day=inn.date.map(lambda t: t.toordinal()), y_p=yp, valid_p=vp,
                      intl=inn.team_type.eq("international")).to_dict("records")
    out = np.full((len(recs), 3, len(XI_COLS)), np.nan)
    i, t0 = 0, time.time()
    while i < len(recs):
        j = i
        day = recs[i]["day"]
        while j < len(recs) and recs[j]["day"] == day:
            j += 1
        for k in range(i, j):
            g = recs[k]
            fmt, gender = g["fmt"], g["gender"]
            last_bat = state["sheet"].get(M.team_key(g["bat"], fmt, gender))
            last_bowl = state["sheet"].get(M.team_key(g["bowl"], fmt, gender))
            xb = [str(x) for x in g["xi_bat"]] if g.get("xi_bat") is not None else None
            xw = [str(x) for x in g["xi_bowl"]] if g.get("xi_bowl") is not None else None
            out[k, 0] = sheet_feats(state, last_bat, last_bowl, fmt)
            out[k, 1] = sheet_feats(state, xb or last_bat, xw or last_bowl, fmt)
            ob = [p for p in last_bat if p in set(xb)] if (last_bat and xb) else last_bat
            ow = [p for p in last_bowl if p in set(xw)] if (last_bowl and xw) else last_bowl
            out[k, 2] = sheet_feats(state, ob or None, ow or None, fmt)
        M.update(state, recs[i:j], pl_by_day.get(day))
        if (i // 4000) != (j // 4000):
            print("rows", j, round(time.time() - t0), flush=True)
        i = j
    cols = {}
    for v, name in enumerate(("last", "xi", "out")):
        for c, col in enumerate(XI_COLS):
            cols[f"{name}__{col}"] = out[:, v, c]
    df = pd.concat([inn[["match_id", "inns", "date"]].reset_index(drop=True), pd.DataFrame(cols)], axis=1)
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT / "xi_variants.parquet")
    print("done", len(df), round(time.time() - t0), flush=True)


if __name__ == "__main__":
    build()
