import sys, re
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("american_football_r2", "gap_probe_1212", delay=2.5)
for u in sys.argv[1:]:
    try:
        st, b, cur = F.get(u); t = b.decode("utf8", "ignore")
        m = re.findall(r"<title>(.*?)</title>", t, re.S)
        print(st, len(b), u, cur if cur != u else "", re.sub(r"\s+", " ", m[0])[:90] if m else t[:120].replace("\n", " "))
    except Exception as e: print("ERR", repr(e), u)
