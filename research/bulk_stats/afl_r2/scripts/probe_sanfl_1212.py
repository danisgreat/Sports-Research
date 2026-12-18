import sys, re
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats"
sys.path.insert(0, B + "/gap_common")
import gapx
F = gapx.Fetcher("afl_r2", "gap_probe_1212", delay=2.2)
for u in ["https://www.sanfl.com.au/", "https://www.sanfl.com.au/fixtures/"]:
    try: st, b, fin = F.get(u)
    except Exception as e: print(u, "ERR", repr(e)[:150]); continue
    t = b.decode("utf-8", "replace")
    print(u, st, len(b), fin); print(sorted(set(re.findall(r'(?:href|src)="([^"#]*(?:match|stat|fixture|game|result|ladder|api|json)[^"]*)"', t, re.I)))[:30])
