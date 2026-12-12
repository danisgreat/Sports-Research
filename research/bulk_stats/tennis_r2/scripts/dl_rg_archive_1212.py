"""Roland-Garros official match pages 2021-2025 (archive, same pages as dl_rg_1210.py: www.rolandgarros.com/en-us/matches/<year>/<code><nnn>,
robots ALLOWED; Nuxt SSR state with matchStatistics / setStatistics) plus 2026 doubles. Codes: SM / SD singles (001-127), DM / DD doubles (001-063).
Pages for non-existent matches return the same generic shell (no matchStatistics) and are kept as receipts only."""
import sys, time
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("tennis_r2", "rg_1212", delay=2.2)
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
jobs = []
for y in (2025, 2024, 2023, 2022, 2021):
    jobs += [(y, "SM", 127), (y, "SD", 127), (y, "DM", 63), (y, "DD", 63)]
jobs += [(2026, "DM", 63), (2026, "DD", 63)]
try:
    for y, ev, n in jobs:
        k = 0
        for i in range(1, n + 1):
            st, b, _ = F.get(f"https://www.rolandgarros.com/en-us/matches/{y}/{ev}{i:03d}")
            if st == 200 and b"matchStatistics:{aces" in b: k += 1
        log(y, ev, "pages with matchStatistics", k, "of", n)
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", repr(e))
log("finished")
