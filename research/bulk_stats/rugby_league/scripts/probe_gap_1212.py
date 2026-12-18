import sys, re
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("rugby_league", "gap_probe_1212", delay=2.5)
urls = sys.argv[1:]
for u in urls:
    try:
        st, b, cur = F.get(u); t = b.decode("utf8", "ignore")
        print(st, len(b), u, cur if cur != u else "", re.sub(r"\s+", " ", re.findall(r"<title>(.*?)</title>", t, re.S)[0])[:80] if "<title>" in t else t[:120].replace("\n", " "))
    except Exception as e: print("ERR", repr(e), u)
