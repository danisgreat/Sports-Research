"""LFA (Liga de Futbol Americano Profesional, Mexico) 2026 via stats.lfa.mx's own public WordPress REST routes (/wp-json/lfa/v1/..., listed in the site's /wp-json/ index and
called by the site's own pages; robots ALLOWED per gapx audit). Original source. Seasons 2022-2025 list game ids but have no scores/stats in the API (verified: game-stats = []).
Gap fill 12 Dec 2026."""
import sys, json, time
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats"
sys.path.insert(0, B + "/gap_common")
import gapx
F = gapx.Fetcher("american_football_r2", "lfa_1212", delay=2.2)
H = "https://stats.lfa.mx/wp-json/lfa/v1/"
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
try:
    for s in range(2022, 2027):
        st, b, _ = F.get(H + f"games?season={s}"); log("games", s, st, len(b))
    F.get(H + "roster"); F.get(H + "standings?season=2026"); F.get(H + "leaders")
    st, b, _ = F.get(H + "games?season=2026")
    for g in json.loads(b):
        for ep in ("game-stats", "game-team-stats"):
            st, bb, _ = F.get(H + f"{ep}?game_id={g['game_id']}")
        log("game", g["game_id"], st, len(bb))
    log("finished")
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", repr(e))
