import sys, re, json
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats"
sys.path.insert(0, B + "/gap_common")
import gapx
F = gapx.Fetcher("american_football_r2", "lfa_probe_1212", delay=2.2)
for u in ["game-passing?game_id=2026101", "game-stats?game_id=2026101", "game-team-stats?game_id=2026101", "player-stats?season=2026", "game-rushing?game_id=2026101"]:
    u = "https://stats.lfa.mx/wp-json/lfa/v1/" + u
    st, b, fin = F.get(u); print(u, st, len(b)); print(b[:500].decode("utf-8","replace"))
