import sys, re
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats"
sys.path.insert(0, B + "/gap_common")
import gapx
F = gapx.Fetcher("american_football_r2", "af_hosts_probe_1212", delay=2.2)
st, b, fin = F.get("https://statsnscore.online/"); t = b.decode("utf-8","replace")
txt = re.sub(r"<script.*?</script>|<style.*?</style>", " ", t, flags=re.S); txt = re.sub(r"<[^>]+>", " ", txt); txt = re.sub(r"\s+", " ", txt)
print(st, len(b), fin); print(txt[:800]); print(sorted(set(re.findall(r'(?:href|src)="([^"#]+)"', t)))[:40])
