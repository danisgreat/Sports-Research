"""Re-check the cfbfastR mirror's 2026 files (schedule, team_box, player_box) on 12 Dec 2026 for games after 2026-11-29. workaround, CC BY 4.0 (maintainers)."""
import sys, io
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("american_football_r2", "cfb_refresh_1212", delay=2.5, source_type="workaround")
base = "https://raw.githubusercontent.com/sportsdataverse/cfbfastR-cfb-data/main/cfb/"
for p in ["schedules/parquet/cfb_schedule_2026.parquet", "team_box/parquet/team_box_2026.parquet", "player_box/parquet/player_box_2026.parquet"]:
    st, b, _ = F.get(base + p); print(st, len(b), p)
import pyarrow.parquet as pq
st, b, _ = F.get(base + "schedules/parquet/cfb_schedule_2026.parquet")
t = pq.read_table(io.BytesIO(b)).to_pandas() if False else pq.read_table(io.BytesIO(b))
d = t.column("game_date").to_pylist(); print("rows", len(d), "max date", max(str(x) for x in d))
