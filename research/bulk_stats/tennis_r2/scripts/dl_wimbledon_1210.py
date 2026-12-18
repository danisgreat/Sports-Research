"""Wimbledon 2026 official scoring feeds on www.wimbledon.com (robots ALLOWED for every agent token on the full feed paths; each
redirect hop audited by gapx; the 2025.wimbledon.com config host is BLOCKED and is not used). Same IBM feed layout as the
US Open: completed_matches/eventDays.json -> days -> per singles match matches/complete/<id>.json (base/serve/return/rally
stats per match and set). Win-factor / insight feeds are NOT fetched."""
import sys, json, time
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("tennis_r2", "wimbledon_1210", delay=2.2)
H = "https://www.wimbledon.com"
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
try:
    st, b, _ = F.get(H + "/en_GB/scores/feeds/2026/completed_matches/eventDays.json")
    ids = []
    for d in json.loads(b)["eventDays"]:
        st, b, _ = F.get(d["url"])
        if st != 200: continue
        for m in json.loads(b).get("matches", []):
            if "Singles" in (m.get("eventName") or ""):
                ids.append(m["match_id"])
    ids = list(dict.fromkeys(ids)); log("singles matches", len(ids))
    for i in ids:
        F.get(H + f"/en_GB/scores/feeds/2026/matches/complete/{i}.json")
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", repr(e))
log("finished")
