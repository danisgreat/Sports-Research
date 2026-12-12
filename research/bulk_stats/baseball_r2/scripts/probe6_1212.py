import sys, re, json
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
f = gapx.Fetcher("baseball_r2", "probe_1212", delay=2.2)
for u in sys.argv[1:]:
    try: st, b, cur = f.get(u)
    except Exception as e: print("ERR", u, repr(e)); continue
    print("==", st, len(b), cur); print(b[:700].decode("utf8", "replace").replace("\n", " "))
