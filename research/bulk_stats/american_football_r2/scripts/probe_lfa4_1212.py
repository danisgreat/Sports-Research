import sys, re, json, collections
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats"
sys.path.insert(0, B + "/gap_common")
import gapx
F = gapx.Fetcher("american_football_r2", "lfa_probe_1212", delay=2.2)
for s in range(2021, 2027):
    st, b, fin = F.get(f"https://stats.lfa.mx/wp-json/lfa/v1/games?season={s}")
    d = json.loads(b)
    c = collections.Counter((g["season"], g["status"], g["home_score"] is not None) for g in d)
    ids = sorted(g["game_id"] for g in d)
    print(s, len(d), dict(c), ids[:3], ids[-3:])
