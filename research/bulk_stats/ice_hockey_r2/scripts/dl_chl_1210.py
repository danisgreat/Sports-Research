"""Champions Hockey League from chl.hockey (www.championshockeyleague.com redirects there; both ALLOWED, full URL audited per request).
Uses the JSON feeds the site's own schedule/match pages call (URLs read from the page, no key/token): season schedule feeds
(/api/s3?q=schedule-*.json) and per match teams/players/actions/scoreboard/leaderboard-recap feeds. Newest season first; resumable."""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gaplib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = gaplib.Fetcher(ROOT, delay=2.2, tag="ice_hockey_r2")
def log(*a): print(*a, flush=True)
try:
    st, page, _ = F.get("https://www.chl.hockey/en/schedule")
    pairs = re.findall(r"baseFeedsUrl: '([^']+)',\s*liveFeedsUrl: '[^']+',\s*season: '([^']+)'", page.decode("utf8", "replace"))
    seasons = [(u, s) for u, s in pairs if s[:4] in ("2026", "2025", "2024", "2023", "2022", "2021")]
    matches = []
    for u, s in seasons:
        st, body, _ = F.get(u)
        if st != 200: log("schedule", s, st); continue
        d = json.loads(body)["data"]
        fin = [m for m in d if m.get("status") == "finished" or m.get("status") not in ("scheduled", "upcoming")]
        log("schedule", s, len(d), "matches,", len(fin), "not upcoming")
        matches += [(s, m["_entityId"], m["link"]["url"]) for m in fin]
    log("total matches", len(matches))
    for s, mid, link in matches:
        for k, path in (("teams", "live"), ("players", "live"), ("actions", "live"), ("scoreboard", "live"), ("leaderboard-recap", "")):
            u = f"https://www.chl.hockey/api/s3{'/live' if path else ''}?q=live-event-{mid}-{k}.json"
            F.get(u)
        F.get("https://www.chl.hockey" + "/en" + link)
except (gaplib.HostStopped, gaplib.Refused) as e:
    log("STOP", e)
log("finished")
