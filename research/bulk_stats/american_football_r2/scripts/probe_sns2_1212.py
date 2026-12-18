import sys, re
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats"
sys.path.insert(0, B + "/gap_common")
import gapx
F = gapx.Fetcher("american_football_r2", "af_hosts_probe_1212", delay=2.2)
for u in ["https://statsnscore.online/stats/v2/gamelist?season=2026&gametype=Regular&leagueGame=league", "https://statsnscore.online/stats/v2/gamelist?season=2022&gametype=Regular&leagueGame=league", "https://statsnscore.online/stats/v2/facts-player?season=2026&league=GFL&gametype=Regular"]:
    st, b, fin = F.get(u); t = b.decode("utf-8","replace")
    txt = re.sub(r"<script.*?</script>|<style.*?</style>", " ", t, flags=re.S)
    links = sorted(set(re.findall(r'href="(/stats[^"]+)"', t)))
    print(u, st, len(b)); print(re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",txt))[:500]); print(links[:12], len(links))
