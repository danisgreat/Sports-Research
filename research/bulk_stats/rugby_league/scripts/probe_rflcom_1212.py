import sys, re
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats"
sys.path.insert(0, B + "/gap_common")
import gapx
F = gapx.Fetcher("rugby_league", "gap_probe_1212", delay=2.2)
for u in ["https://www.rugby-league.com/match-centre?competition=5&season=2025&filter=results", "https://www.rugby-league.com/match-centre/match-preview/2354722", "https://www.rugby-league.com/match-centre/match-report/2354722", "https://www.rugby-league.com/match-centre/report/2354722"]:
    try: st, b, fin = F.get(u)
    except Exception as e: print(u, "ERR", repr(e)[:150]); continue
    t = b.decode("utf-8", "replace")
    txt = re.sub(r"<script.*?</script>|<style.*?</style>", " ", t, flags=re.S); txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", txt))
    i = txt.find("Fixtures")
    print(u, st, len(b), fin); print(txt[i:i+500]); print(sorted(set(re.findall(r'href="(/match-centre/[^"]+)"', t)))[:8])
