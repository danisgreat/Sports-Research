import sys, re, json, collections
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats"
sys.path.insert(0, B + "/gap_common")
import gapx
F = gapx.Fetcher("american_football_r2", "lfa_probe_1212", delay=2.2)
for g in ["2026776", "2026840", "2026893", "2026920"]:
    for ep in ["game-stats", "game-team-stats"]:
        st, b, fin = F.get(f"https://stats.lfa.mx/wp-json/lfa/v1/{ep}?game_id={g}")
        print(g, ep, st, len(b), b[:150])
