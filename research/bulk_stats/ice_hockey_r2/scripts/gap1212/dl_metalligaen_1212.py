"""12 Dec 2026: Danish Metal Ligaen player SEASON statistics (statistik.metalligaen.dk, robots ALLOWED, source_type=original, league's own stats site).
The site's own table loads /metal-liga-stats-theme/stats/get (JSON, no key/login); the season is taken from the Referer / ?season= of the page.
Skaters and goalies x regular season / play-offs (endgame 0/1) x every season in the page's season selector. Resumable; ~100 requests."""
import sys, os, json
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("ice_hockey_r2", "metalligaen_1212", delay=2.5)
H = "https://statistik.metalligaen.dk"
SEASONS = ["2026-2027", "2025-2026", "2024-2025", "2023-2024", "2022-2023", "2021-2022", "2020-2021"]
def log(*a): print(*a, flush=True)
try:
    for s in SEASONS:
        ref = f"{H}/?season={s}"
        for goalies in (0, 1):
            sorter = "save_procent" if goalies else "points"
            for end in (0, 1):
                page = 1
                while True:
                    u = f"{H}/metal-liga-stats-theme/stats/get?goalies={goalies}&endgame={end}&sorter={sorter}&page={page}&size=100&season={s}"
                    st, body, _ = F.get_one(u, headers={"Accept": "application/json", "X-Requested-With": "XMLHttpRequest", "Referer": ref})
                    if st != 200: log("status", st, u); break
                    d = json.loads(body); n = len(d.get("data", []))
                    log(s, "goalies", goalies, "endgame", end, "page", page, "of", d.get("last_page"), "rows", n)
                    if page >= int(d.get("last_page") or 1) or n == 0: break
                    page += 1
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", e); sys.exit(3)
log("ALL DONE")
