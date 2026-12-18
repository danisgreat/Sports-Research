"""CFL 2026 per-player game logs from the league's own stats site stats.cfl.ca (robots ALLOWED for every agent token; full URL
audited per request by gapx). Player lists come from the server-rendered category pages /stats/players/<cat>/<season>
(__NUXT_DATA__ holds the full list, not only the 25 shown); each player page /stats/player/<id> is server-rendered with a
'Game Log' table per stat group (week, opponent, passing/rushing/receiving/defence/kicking/returns lines) and games played
by season. Together these give per-game player stat lines (box-score inputs) for 2026. 2025 lists are saved too."""
import sys, re, json, time
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("american_football_r2", "cfl_stats_1210", delay=2.4)
H = "https://stats.cfl.ca"
CATS = ["passing", "rushing", "receiving", "defence", "kicking", "punting", "returns", "kickoffs", "field-goals",
        "punt-returns", "kickoff-returns", "missed-field-goal-returns", "special-teams", "offensive-line", "fumbles"]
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
    for season in ("2026", "2025"):
        for c in CATS:
            st, b, _ = F.get(f"{H}/stats/players/{c}/{season}")
            p = players(b) if st == 200 else []
            log("list", season, c, st, len(p))
            if season == "2026": ids += p
    ids = list(dict.fromkeys(ids)); log("2026 players", len(ids))
    for n, i in enumerate(ids, 1):
        F.get(f"{H}/stats/player/{i}")
        if n % 100 == 0: log("progress", n, "/", len(ids))
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", repr(e))
log("finished")
