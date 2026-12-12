import sys, os
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("basketball_r2", "gap1212", delay=2.2)
urls = sys.argv[1:]
for u in urls:
    try:
        st, body, cur = F.get(u)
        print(st, len(body), u, flush=True)
        print("   ", body[:400].decode("utf-8", "replace").replace("\n", " "), flush=True)
    except Exception as e:
        print("EXC", type(e).__name__, e, u, flush=True)
