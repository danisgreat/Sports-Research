"""US Open official match feeds 2022-2025 (archive) plus 2026 doubles/mixed (the 1210 run took singles only). Reads the saved day files
(raw/usopen_1212 for 2022-25, raw/usopen_1210 for 2026), picks pro-draw events with statsLevel H (full stats): singles, doubles, mixed, qualifying
singles; skips juniors, wheelchair, exhibitions and score-only (S) records. URL: /en_US/scores/feeds/<year>/matches/complete/<id>.json
(robots ALLOWED; audited by gapx). Win-factor/insight feeds not fetched."""
import sys, json, time, gzip, glob, os
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("tennis_r2", "usopen_1212", delay=2.2)
H = "https://www.usopen.org"
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
EV = {"Men's Singles", "Women's Singles", "Men's Doubles", "Women's Doubles", "Mixed Doubles", "Men's Qual Singles", "Women's Qual Singles"}
R = F.folder
todo = []
for y in (2025, 2024, 2023, 2022, 2026):
    sub = "usopen_1210" if y == 2026 else "usopen_1212"
    for f in sorted(glob.glob(f"{R}/raw/{sub}/*feeds_{y}_completed_matches_days_day_*.gz")):
        if f.endswith("RECEIPTS.csv"): continue
        try: d = json.loads(gzip.open(f).read())
        except Exception: continue
        for m in d.get("matches", []):
            if m.get("eventName") in EV and m.get("statsLevel") == "H" and m.get("statusCode") in ("D", "E", "F", "G"):
                if y == 2026 and "Singles" in m["eventName"]: continue  # already held (usopen_1210)
                todo.append((y, m["match_id"]))
todo = list(dict.fromkeys(todo)); log("matches to fetch", len(todo))
try:
    for i, (y, mid) in enumerate(todo):
        st, b, _ = F.get(f"{H}/en_US/scores/feeds/{y}/matches/complete/{mid}.json")
        if i % 100 == 0: log(i, y, mid, st)
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", repr(e))
log("finished")
