"""Retrosheet original source (www.retrosheet.org /downloads/, robots ALLOWED for scripts and claude agent; audited per request): per-season CSV sets
YYYY/YYYYcsvs.zip (allplayers, gameinfo, teamstats, batting, pitching, fielding, plays) for 2021-2026 and the notice. source_type=original.
Gap fill 12 Dec 2026."""
import sys, os
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
f = gapx.Fetcher("baseball_r2", "retro_1212", delay=3.0)
for u in ["https://www.retrosheet.org/notice.txt"] + [f"https://www.retrosheet.org/downloads/{y}/{y}csvs.zip" for y in (2026, 2025, 2024, 2023, 2022, 2021)] + ["https://www.retrosheet.org/downloads/csvoverview.html", "https://www.retrosheet.org/downloads/biodata.zip"]:
    st, b, cur = f.get(u)
    print(st, len(b), u, flush=True)
