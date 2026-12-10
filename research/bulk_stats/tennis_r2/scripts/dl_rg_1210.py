"""Roland-Garros 2026 official match pages www.rolandgarros.com/en-us/matches/2026/<SM|SD><nnn> (robots ALLOWED for every agent
token; full URL audited per request by gapx). Server-rendered Nuxt state carries matchStatistics and setStatistics1..5
(aces, double faults, 1st serve in, win rate on 1st/2nd serve, break points, winners, unforced errors, net points, serve
speeds), score by set, duration, umpire. SM = men's singles, SD = women's singles; 001 = final ... 064-127 = first round."""
import sys, time
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("tennis_r2", "rg_1210", delay=2.2)
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
try:
    for ev in ("SM", "SD"):
        n = 0
        for i in range(1, 128):
            st, b, _ = F.get(f"https://www.rolandgarros.com/en-us/matches/2026/{ev}{i:03d}")
            if st == 200 and b"matchStatistics" in b: n += 1
        log(ev, "pages with matchStatistics", n)
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", repr(e))
log("finished")
