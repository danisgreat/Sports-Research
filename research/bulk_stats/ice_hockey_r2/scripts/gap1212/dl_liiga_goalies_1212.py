"""12 Dec 2026: Liiga goalie per-game logs from liiga.fi/api/v2/players/info/<playerId>/games/<season> (the site's own player pages; robots ALLOWED for all
readers; source_type=original) for every goalie in ice_hockey/data/rosters.csv, seasons 2021-22..2026-27, plus season goalie tables
/api/v2/players/stats/summed/<s>/<s>/<tournament>/true?dataType=basicStatsGk. Fills goals_against / saves per game where the game endpoint had none.
Resumable (RECEIPTS), 2.2 s gap."""
import sys, os, csv, json
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
F = gapx.Fetcher("ice_hockey_r2", "liiga_gk_1212", delay=2.2)
H = "https://liiga.fi/api/v2"
def log(*a): print(*a, flush=True)
gk = {}
for r in csv.DictReader(open(os.path.join(ROOT, "..", "ice_hockey", "data", "rosters.csv"))):
    if r["role"] == "GOALIE": gk.setdefault(r["season_param"], set()).add(r["player_id"])
try:
    for s in sorted(gk):
        for t in ("runkosarja", "playoffs", "playout", "qualifications"):
            for dt in ("basicStatsGk",):
                F.get(f"{H}/players/stats/summed/{s}/{s}/{t}/true?dataType={dt}")
    n = 0
    for s in sorted(gk, reverse=True):
        for pid in sorted(gk[s], key=int):
            F.get(f"{H}/players/info/{pid}/games/{s}"); n += 1
            if n % 100 == 0: log("goalie-seasons", n, s)
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", e); sys.exit(3)
log("ALL DONE")
