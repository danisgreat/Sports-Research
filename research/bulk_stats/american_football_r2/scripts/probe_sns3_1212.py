import sys, re
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats"
sys.path.insert(0, B + "/gap_common")
import gapx
F = gapx.Fetcher("american_football_r2", "af_hosts_probe_1212", delay=2.2)
for u in ["https://statsnscore.online/stats/v2/gameschedule?season=2025&league=GFL&gametype=Regular&leagueGame=league"]:
    st, b, fin = F.get(u); t = b.decode("utf-8","replace")
    print(st, len(b), sorted(set(re.findall(r'gameid=[0-9a-f]+', t)))[:5], len(set(re.findall(r'gameid=[0-9a-f]+', t))))
    print(sorted(set(re.findall(r'(?:json|snstoken)[^"\']{0,80}', t)))[:8])
    txt = re.sub(r"<script.*?</script>|<style.*?</style>", " ", t, flags=re.S); print(re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",txt))[400:1500])
