"""US Open official scoring feeds, archive years (www.usopen.org, robots ALLOWED for the full /en_US/scores/feeds/<year>/ paths; same
feed layout as 2026, see dl_usopen_1210.py). Phase 1: completed_matches/eventDays.json -> day files for 2022-2025 and 2026 (re-listed)."""
import sys, json, time
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("tennis_r2", "usopen_1212", delay=2.2)
H = "https://www.usopen.org"
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
try:
    for y in (2025, 2024, 2023, 2022, 2021):
        st, b, _ = F.get(H + f"/en_US/scores/feeds/{y}/completed_matches/eventDays.json")
        log(y, "eventDays", st)
        if st != 200: continue
        for d in json.loads(b)["eventDays"]:
            st, b2, _ = F.get(d["url"])
            log(y, d["url"].rsplit("/", 1)[1], st)
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", repr(e))
log("finished")
