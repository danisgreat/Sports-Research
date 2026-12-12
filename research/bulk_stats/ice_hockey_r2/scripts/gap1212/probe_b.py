import sys, os
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("ice_hockey_r2", "gap1212_probe", delay=2.5)
u = sys.argv[1]; ref = sys.argv[2] if len(sys.argv) > 2 else None
h = {"Accept": "application/json", "X-Requested-With": "XMLHttpRequest"}
if ref: h["Referer"] = ref
st, body, _ = F.get_one(u, headers=h)
print(st, len(body), body[:600])
