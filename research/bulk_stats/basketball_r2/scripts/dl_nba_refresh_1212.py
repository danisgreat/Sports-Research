"""NBA 2026-27 (season key 2027) refresh, 12 Dec 2026: hoopR-nba-data (sportsdataverse, CC BY 4.0, source_type=workaround) files re-fetched into a NEW raw folder raw/nba_refresh_1212
so the 9 Dec 2026 games (mirror lag at the 10 Dec pull) can be tabled in NEW tables without touching sdv_nba_*."""
import sys
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("basketball_r2", "nba_refresh_1212", delay=2.2, source_type="workaround")
R = "https://raw.githubusercontent.com/sportsdataverse/hoopR-nba-data/main/nba"
for d, stem in (("schedules", "nba_schedule_2027"), ("player_box", "player_box_2027"), ("team_box", "team_box_2027"), ("officials", "officials_2027"), ("game_rosters", "game_rosters_2027")):
    st, b, _ = F.get(f"{R}/{d}/parquet/{stem}.parquet"); print(st, d, len(b) if b else 0, flush=True)
