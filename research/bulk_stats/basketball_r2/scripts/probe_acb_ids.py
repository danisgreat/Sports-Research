import sys, re, gzip, json
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("basketball_r2", "gap1212", delay=2.2)
for i in sys.argv[1:]:
    st, body, cur = F.get(f"https://www.acb.com/partido/estadisticas/id/{i}")
    t = body.decode("utf8", "replace") if body else ""
    print(i, st, cur, re.findall(r"<title>(.*?)</title>", t, re.S)[:1], flush=True)
