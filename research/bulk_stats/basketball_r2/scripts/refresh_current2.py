"""Refetch (10 Dec 2026) the running 2026-27 files (season key 2027) for NBA, NCAA men (ESPN + stats.ncaa.org mirrors, NBA Stats mirror), now incl. season-stat files.
Previous copies were saved to raw/sdv_prev_20261209/. source_type=workaround (sportsdataverse mirrors of ESPN / stats.ncaa.org / NBA Stats), CC BY 4.0."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdv_download as A, sdv_download2 as B
ds = [(r, f"{f}/{d}/parquet/{A.stem[d].format(lg=f, s=2027)}.parquet", f"sdv/{f}/{d}/{A.stem[d].format(lg=f, s=2027)}.parquet")
      for _, r, f, _s in A.LEAGUES if f in ("nba", "mbb") for d in ["schedules", "team_box", "player_box", "officials", "game_rosters", "rosters", "standings", "pbp", "shots", "player_season_stats", "team_season_stats"]]
ds += [(j[2], j[3], "sdv/" + j[4]) for j in B.JOBS if j[1] == 2027]
for repo, path, raw in ds:
    st, b = A.F.get(f"https://raw.githubusercontent.com/sportsdataverse/{repo}/main/{path}", raw, refetch=True, sanitize=A.sanitize)
    print(st, path, len(b) if b else 0, flush=True)
print("DONE", flush=True)
