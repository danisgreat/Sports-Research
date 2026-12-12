"""UFL 2024-2026 box-score pages from foxsports.com (robots ALLOWED; the Fox NFL downloader is no longer running, one connection, 2.5 s).
URL by id: /ufl/a-vs-b-game-boxscore-<id> (canonical slug in the page). ids 1..130 observed 12 Dec 2026 (2024: 1-43?, 2025: 44-86, 2026: 87-129).
Stops after 3 consecutive non-200/empty ids beyond id 129. Resumable from raw/fox_ufl_1212/RECEIPTS.csv."""
import sys, time
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("american_football_r2", "fox_ufl_1212", delay=2.5)
bad = 0
try:
    for i in range(1, 160):
        st, b, cur = F.get(f"https://www.foxsports.com/ufl/a-vs-b-game-boxscore-{i}")
        if i % 10 == 0 or st != 200: print(time.strftime("%H:%M:%S"), i, st, len(b), flush=True)
        if st != 200 or len(b) < 50000: bad += 1
        else: bad = 0
        if bad >= 3 and i > 129: break
except (gapx.HostStopped, gapx.Refused) as e:
    print("STOP", repr(e), flush=True); sys.exit(0)
print("finished", flush=True)
