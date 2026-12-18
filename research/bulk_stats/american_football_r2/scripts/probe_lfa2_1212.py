import sys, re, json
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats"
sys.path.insert(0, B + "/gap_common")
import gapx
F = gapx.Fetcher("american_football_r2", "lfa_probe_1212", delay=2.2)
st, b, fin = F.get("https://stats.lfa.mx/wp-json/lfa/v1")
print(st, len(b)); 
try:
    d = json.loads(b); print(json.dumps(sorted(d.get("routes", {}).keys()), indent=0)[:1500])
except Exception as e: print(b[:600])
st, b, fin = F.get("https://stats.lfa.mx/wp-json/lfa/v1/roster")
print(st, len(b)); print(b[:800].decode("utf-8","replace"))
