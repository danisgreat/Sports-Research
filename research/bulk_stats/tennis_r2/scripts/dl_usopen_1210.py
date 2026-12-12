"""US Open 2026 official scoring feeds on www.usopen.org (robots ALLOWED for every agent token; full URL audited per request by
gapx; paths taken from the site's own /en_US/json/gen/config_web.json; keyless). completed_matches/eventDays.json ->
days/day_<n>.json (all completed matches: round, court, scores, duration) -> per singles match matches/complete/<id>.json
(base_stats per match and per set: 1st/2nd serve in/won, aces, DF, winners, UE, break points, net points, return points;
serve_stats, return_stats, rally_stats, serve speeds, distance run). Win-factor / match-insight feeds are NOT fetched."""
import sys, json, time
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("tennis_r2", "usopen_1210", delay=2.2)
H = "https://www.usopen.org"
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
try:
    st, b, _ = F.get(H + "/en_US/scores/feeds/2026/completed_matches/eventDays.json")
    ids = []
    for d in json.loads(b)["eventDays"]:
        st, b, _ = F.get(d["url"])
        if st != 200: continue
        for m in json.loads(b).get("matches", []):
            if "Singles" in (m.get("eventName") or ""):
                ids.append(m["match_id"])
    ids = list(dict.fromkeys(ids)); log("singles matches", len(ids))
    for i in ids:
        F.get(H + f"/en_US/scores/feeds/2026/matches/complete/{i}.json")
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", repr(e))
log("finished")
