"""Fetch the public NFL stat-id dictionary (BurntSushi/nflgame statmap.py + LICENSE) from raw.githubusercontent.com (NO_RULES_FILE)."""
import sys
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("american_football_r2", "statmap_1212", delay=2.2, source_type="workaround")
for u in ["https://raw.githubusercontent.com/BurntSushi/nflgame/master/nflgame/statmap.py",
          "https://raw.githubusercontent.com/BurntSushi/nflgame/master/UNLICENSE",
          "https://raw.githubusercontent.com/BurntSushi/nflgame/master/LICENSE"]:
    st, b, _ = F.get(u); print(st, len(b), u)
