"""CFL 2021-2025 per-player game logs (gap fill 12 Dec 2026): category list pages stats.cfl.ca/stats/players/<cat>/<season> for
2021-2024 (2025/2026 already saved in raw/cfl_stats_1210), then every player page (/stats/player/<id>) of those lists not yet fetched.
Each player page carries the whole career game log. robots ALLOWED (audited per request by gapx). Resumable from RECEIPTS."""
import sys, re, json, time, gzip, os
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("american_football_r2", "cfl_stats_1210", delay=2.4)   # same sub folder so earlier pages count as done
H = "https://stats.cfl.ca"
CATS = ["passing","rushing","receiving","defence","kicking","punting","returns","kickoffs","field-goals","punt-returns",
        "kickoff-returns","missed-field-goal-returns","special-teams","offensive-line","fumbles"]
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
def players(body):
    m = re.search(rb'id="__NUXT_DATA__"[^>]*>(.*?)</script>', body, re.S)
    if not m: return []
    d = json.loads(m.group(1)); out = []
    for x in d:
        if isinstance(x, dict) and "player_id" in x and isinstance(x["player_id"], int):
            v = d[x["player_id"]]
            if isinstance(v, int): out.append(v)
    return out
try:
    ids = []
    for season in ("2025","2024","2023","2022","2021"):
        for c in CATS:
            st, b, _ = F.get(f"{H}/stats/players/{c}/{season}")
            p = players(b) if st == 200 else []
            log("list", season, c, st, len(p)); ids += p
    ids = list(dict.fromkeys(ids)); log("players in 2021-25 lists", len(ids))
    todo = [i for i in ids if f"{H}/stats/player/{i}" not in F.done]; log("to fetch", len(todo))
    for n, i in enumerate(todo, 1):
        F.get(f"{H}/stats/player/{i}")
        if n % 100 == 0: log("progress", n, "/", len(todo))
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", repr(e))
log("finished")
