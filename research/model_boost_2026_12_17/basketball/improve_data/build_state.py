"""Build the incremental NBA availability state (accumulators) from the full player-box history and check it against
best/build_best.py's committed state.  Private inputs (edge round raw files); writes:

  params/nba_acc_state_<date>.json.gz          committed seed for refresh_daily.py (derived player values, no prices)
  ~/sports_private_data/.../improve_data/build_state_check.json

    python build_state.py [YYYY-MM-DD]          # default 2026-12-15 (the committed best state date)
"""
from __future__ import annotations

import gzip
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BB = HERE.parent
sys.path.insert(0, str(BB / "edge"))
sys.path.insert(0, str(HERE))
import nba_state as NS  # noqa: E402

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball"
OUT = PRIV / "improve_data"


def aid(x):
    return str(int(float(x)))


def box_rows(g):
    out = []
    for r in g.itertuples(index=False):
        if pd.isna(r.athlete_id):
            continue                     # 34 rows 2012-2026, none played
        def f(v):
            return None if pd.isna(v) else float(v)
        out.append({"athlete_id": aid(r.athlete_id), "name": r.athlete_display_name,
                    "minutes": f(r.minutes) if r.played else 0.0, "points": f(r.points),
                    "fgm": f(r.field_goals_made), "fga": f(r.field_goals_attempted), "ftm": f(r.free_throws_made),
                    "fta": f(r.free_throws_attempted), "oreb": f(r.offensive_rebounds), "dreb": f(r.defensive_rebounds),
                    "ast": f(r.assists), "stl": f(r.steals), "blk": f(r.blocks), "tov": f(r.turnovers), "pf": f(r.fouls),
                    "plus_minus": f(r.plus_minus)})
    return out


def iter_team_games(d):
    d = d.sort_values(["t", "game_id"]).reset_index(drop=True)
    games = d.groupby(["game_id", "team_id"], sort=False).agg(t=("t", "first"), date=("date", "first"),
                                                              team=("team_display_name", "first")).reset_index()
    games = games.sort_values(["t", "game_id"]).reset_index(drop=True)
    by = {k: v for k, v in d.groupby(["game_id", "team_id"], sort=False)}
    for row in games.itertuples(index=False):
        yield row, by[(row.game_id, row.team_id)]


def main():
    import players as PL
    state_date = sys.argv[1] if len(sys.argv) > 1 else "2026-12-15"
    t0 = time.time()
    d = PL.load_boxes("nba")
    d = d.loc[d.date <= state_date]
    st = NS.empty_state()
    for row, g in iter_team_games(d):
        NS.apply_team_game(st, aid(row.team_id), row.team, row.game_id, row.t.strftime("%Y-%m-%dT%H:%M:%S"),
                           row.date, box_rows(g))
    # last_listed from the edge round's parsed official injury reports (same name matching as build_best)
    import edge as E
    a = pd.read_parquet(PRIV / "edge/injury_reports.parquet")
    a = a.loc[a.date <= state_date]
    maps, _ = E.rep_maps(a, d)
    for ath, dates in maps["listed"].items():
        ds = [x for x in dates if x <= state_date]
        if ds:
            NS.mark_listed(st, aid(ath), max(ds))
    st["built_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    st["source"] = ("sportsdataverse ESPN NBA player boxes 2008-; official NBA injury reports (edge round parse); "
                    "accumulators per improve_data/nba_state.py")
    # check against the committed best state
    ex = NS.export_players_nba(st)
    chk = {"state_date": state_date}
    ref_f = BB / "best/params/players_nba.json.gz"
    if ref_f.exists():
        ref = json.load(gzip.open(ref_f, "rt"))
        if ref["state_date"] == state_date:
            diffs, nmiss, nplayers = [], 0, 0
            for tn, t in ref["teams"].items():
                mine = ex["teams"].get(tn)
                if mine is None:
                    nmiss += 1
                    continue
                for k in t["baseline"]:
                    diffs.append(abs(t["baseline"][k] - mine["baseline"][k]))
                mp = {p["id"]: p for p in mine["players"]}
                for p in t["players"]:
                    q = mp.get(aid(p["id"]))
                    nplayers += 1
                    if q is None:
                        nmiss += 1
                        continue
                    for k in ("expmin", "q_gs", "q_pts", "q_pm"):
                        diffs.append(abs(p[k] - q[k]))
                    if p["played_last"] != q["played_last"] or p["last_listed"] != q["last_listed"]:
                        nmiss += 1
            chk.update({"compared_values": len(diffs), "max_abs_diff": float(np.max(diffs)) if diffs else None,
                        "mismatched_players_or_teams": nmiss, "players": nplayers})
    print(chk, round(time.time() - t0), "s", flush=True)
    (OUT / "build_state_check.json").write_text(json.dumps(chk, indent=1))
    (HERE / "params").mkdir(exist_ok=True)
    with gzip.open(HERE / f"params/nba_acc_state_{state_date}.json.gz", "wt", encoding="utf8") as fh:
        json.dump(trim(st, state_date), fh, separators=(",", ":"))


def trim(st, state_date):
    """keep players seen within the roster window (others can never re-enter a roster without a new box, which
    re-seeds them from their accumulators - so keep accumulators of everyone seen in the last 3 seasons)"""
    keep = {}
    for a, p in st["players"].items():
        if p["date"] >= f"{int(state_date[:4]) - 3}-07-01":
            q = dict(p)
            for k in ("expmin", "q_gs", "q_pm", "q_pts"):
                q[k] = float(q[k])
            q["acc"] = {k: float(v) for k, v in q["acc"].items()}
            keep[a] = q
    return {**st, "players": keep}


if __name__ == "__main__":
    main()
