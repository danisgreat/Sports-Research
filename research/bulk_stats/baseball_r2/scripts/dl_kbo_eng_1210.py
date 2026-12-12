"""KBO (Korea) game results from the league's official English site eng.koreabaseball.com (robots ALLOWED for every agent
token; full URL audited per request by gapx). One server-rendered Scoreboard page per date: every game's final score,
line score by inning (to 15), R/H/E/B, stadium, start time, winning/losing/save pitcher. No box scores on the English site
(www.koreabaseball.com, which has them, is BLOCKED for AI agents in robots.txt). Dates Mar-Nov; 2026 first, then 2025..2021."""
import sys, time, datetime as dt
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("baseball_r2", "kbo_eng_1210", delay=2.2)
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
try:
    for y in (2026, 2025, 2024, 2023, 2022, 2021):
        d, end, n = dt.date(y, 3, 1), dt.date(y, 11, 30), 0
        while d <= end:
            st, b, _ = F.get(f"https://eng.koreabaseball.com/Schedule/Scoreboard.aspx?searchDate={d.isoformat()}")
            if st == 200 and b"FINAL" in b: n += 1
            d += dt.timedelta(days=1)
        log("year", y, "dates with FINAL games", n)
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", repr(e))
log("finished")
