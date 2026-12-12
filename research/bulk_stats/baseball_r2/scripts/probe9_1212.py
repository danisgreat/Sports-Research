import sys
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
f = gapx.Fetcher("baseball_r2", "probe_1212", delay=2.2)
base = "https://baseballsavant.mlb.com/statcast_search/csv?all=true&hfPT=&hfAB=&hfGT={gt}&hfSea={y}%7C&player_type=pitcher&game_date_gt={d}&game_date_lt={d}&min_pitches=0&min_results=0&group_by=name&sort_col=pitches&sort_order=desc&type=details"
for gt, y, d in [("S%7C", 2024, "2024-03-10"), ("E%7C", 2023, "2023-03-10"), ("A%7C", 2024, "2024-07-16"), ("S%7C", 2026, "2026-03-05")]:
    try:
        st, b, _ = f.get(base.format(gt=gt, y=y, d=d)); print(gt, d, st, len(b), b[:150])
    except Exception as e: print(gt, d, repr(e))
