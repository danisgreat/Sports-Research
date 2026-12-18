import sys, re
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
f = gapx.Fetcher("baseball_r2", "retro_1212", delay=2.2)
for u in sys.argv[1:]:
    st, b, cur = f.get(u)
    t = b.decode("utf8", "replace")
    txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)))
    print("==", st, len(b), cur); print(txt[:3500])
    print(sorted(set(re.findall(r'href="([^"#]+)"', t)))[:80])
