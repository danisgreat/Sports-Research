"""WAFL 2026 other grades (reserves, colts, rogers cup, waflw, psa ...) match pages (gap fill 12 Dec 2026). www.wafl.com.au robots ALLOWED for the
/match/ path (audited per request by gapx). Slugs are read from the saved /fixtures-and-results page payload (official_1210/raw). A 200 page that is
the site's 'Not Found' template is kept as raw but flagged by the extractor. Resumable from RECEIPTS."""
import sys, re, gzip, time
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("afl_r2", "wafl_grades_1212", delay=2.5)
t = gzip.open("official_1210/raw/www.wafl.com.au_fixtures-and-results.gz").read().decode("utf8", "ignore")
slugs = sorted(set(re.findall(r'"((?:[a-z]+)-[a-z0-9-]+-v-[a-z0-9-]+-2026)"', t)))
slugs = [s for s in slugs if not s.startswith("league-")] + [s for s in slugs if s.startswith("league-")]
print(len(slugs), "slugs", flush=True)
try:
    for n, s in enumerate(slugs, 1):
        u = f"https://www.wafl.com.au/match/{s}"
        st, b, _ = F.get(u)
        if n % 25 == 0 or st != 200: print(time.strftime("%H:%M:%S"), n, st, len(b), s, flush=True)
except (gapx.HostStopped, gapx.Refused) as e:
    print("STOP", repr(e), flush=True); sys.exit(0)
print("finished", flush=True)
