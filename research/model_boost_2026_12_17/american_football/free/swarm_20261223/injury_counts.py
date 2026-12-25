"""Snap-weighted Out/Doubtful players per team-game by position group, from the league's final weekly report (nflverse copies in the Drive bundle).
    python injury_counts.py  -> work/injury_counts.csv (one line per NFL game, h_ and a_ columns)"""
import glob
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import walk as W  # noqa: E402

RAW = W.SW + "/training/model_boost_2026_12_17/american_football/improve_data/raw/"
GROUP = {**dict.fromkeys(("T", "G", "C", "OL", "OT", "OG"), "ol"), **dict.fromkeys(("WR", "TE"), "catch"), **dict.fromkeys(("RB", "FB", "HB"), "run"), **dict.fromkeys(("DE", "DT", "DL", "NT"), "dl"),
         **dict.fromkeys(("LB", "ILB", "OLB", "MLB"), "lb"), **dict.fromkeys(("CB", "S", "DB", "FS", "SS", "SAF"), "db"), **dict.fromkeys(("K", "P", "LS"), "kick")}
FR = {"STL": "LA", "SD": "LAC", "OAK": "LV", "LAR": "LA"}


def reports():
    d = pd.concat([pd.read_csv(f, low_memory=False, usecols=["season", "team", "week", "gsis_id", "position", "full_name", "report_status"]) for f in sorted(glob.glob(RAW + "nflv_injuries/*.csv"))])
    d["team"] = d.team.replace(FR)
    return d[d.season >= 2013]


def main():
    d = reports()
    s = pd.concat([pd.read_csv(f, low_memory=False, usecols=["season", "week", "pfr_player_id", "offense_pct", "defense_pct"]) for f in sorted(glob.glob(RAW + "nflv_snaps/*.csv")) if os.path.getsize(f) > 1000])
    pl = pd.read_csv(RAW + "nflv_players/players.csv", low_memory=False, usecols=["gsis_id", "pfr_id"]).dropna().drop_duplicates("pfr_id").set_index("pfr_id").gsis_id
    s["gsis_id"], s["ord"], s["share"] = s.pfr_player_id.map(pl), s.season * 100 + s.week, s[["offense_pct", "defense_pct"]].max(axis=1)
    s = s.dropna(subset=["gsis_id"]).sort_values("ord")
    s["usual"] = s.groupby("gsis_id").share.transform(lambda v: v.rolling(4, min_periods=1).mean())
    o = d[d.report_status.isin(["Out", "Doubtful"])].copy()
    o["ord"], o["g"] = o.season * 100 + o.week - 1, o.position.map(GROUP)                     # a game sees only snaps of earlier weeks
    print("no group (quarterbacks are left out on purpose):", o[o.g.isna()].position.value_counts().to_dict())
    m = pd.merge_asof(o.dropna(subset=["g"]).sort_values("ord"), s[["gsis_id", "ord", "usual"]].rename(columns={"ord": "seen"}), left_on="ord", right_on="seen", by="gsis_id")
    old = (m.season * 100 - m.seen) > 200
    m["w"] = np.where(m.g.eq("kick"), 1.0, m.usual.where(~old, 0).fillna(0))
    t = m.groupby(["season", "week", "team", "g"]).w.sum().unstack(fill_value=0)
    have = set(zip(d.season, d.week, d.team))
    g = W.nflverse()[["game_id", "season", "week", "h", "a"]]
    g = g[g.season >= 2013]
    out = g[["game_id"]].copy()
    for k in ("h", "a"):
        x = t.reindex(pd.MultiIndex.from_arrays([g.season, g.week, g[k]])).to_numpy()
        ok = np.array([(a, b, c) in have for a, b, c in zip(g.season, g.week, g[k])])
        x = np.where(ok[:, None], np.nan_to_num(x), np.nan)
        for j, c in enumerate(t.columns):
            out[f"{k}_{c}"] = x[:, j]
    both = out.notna().all(axis=1)
    print("games with both reports:", both.groupby(g.season).agg(["sum", "size"]).T.to_string())
    out[both].to_csv(W.WORK + "/injury_counts.csv", index=False)
    print(out[both].mean(numeric_only=True).round(2).to_dict())


if __name__ == "__main__":
    main()
