import sys, re
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats"
sys.path.insert(0, B + "/gap_common")
import gapx
F = gapx.Fetcher("american_football_r2", "af_hosts_probe_1212", delay=2.2)
for u in ["https://gfl.info/spiele/spiel/?spiel=31894", "https://stats.lfa.mx/", "https://www.xleague.jp/score", "https://usfl.com/"]:
    try:
        st, b, fin = F.get(u)
    except Exception as e:
        print(u, "ERR", repr(e)[:100]); continue
    t = b.decode("utf-8", "replace") if st == 200 else ""
    txt = re.sub(r"<script.*?</script>|<style.*?</style>", " ", t, flags=re.S)
    txt = re.sub(r"<[^>]+>", " ", txt); txt = re.sub(r"\s+", " ", txt)
    print("=====", u, st, len(b), fin); print(txt[:700])
    print(sorted(set(re.findall(r'href="([^"#]*(?:stat|game|spiel|boxscore|player|result|schedule|score|roster)[^"]*)"', t, re.I)))[:15])
