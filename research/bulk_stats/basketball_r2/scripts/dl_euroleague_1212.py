"""EuroLeague (E) and EuroCup (U) 2020-21 .. 2026-27 from the league's public feed hosts (robots audit per request by gapx):
 api-live.euroleague.net/v2/competitions/<C>/seasons/<C><year>/games  (game list; no key)
 live.euroleague.net/api/Boxscore|PlayByPlay|Points?gamecode=N&seasoncode=<C><year>  (no key)
No API key is used (the v3 API needs one and is not touched). Resumable via RECEIPTS. Stops a host on 403/429/challenge."""
import sys, os, json, gzip
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("basketball_r2", "euroleague_1212", delay=2.2)
CUT = "2026-12-09"
def log(*a): print(*a, flush=True)
games = []   # (comp, seasoncode, gamecode, date)
try:
    for comp in ("E", "U"):
        for y in (2026, 2025, 2024, 2023, 2022, 2021, 2020):
            sc = f"{comp}{y}"
            st, body, _ = F.get(f"https://api-live.euroleague.net/v2/competitions/{comp}/seasons/{sc}/games")
            n = 0
            if st == 200:
                try:
                    for g in json.loads(body)["data"]:
                        if g.get("played") and (g.get("date") or "9")[:10] <= CUT:
                            games.append((comp, sc, g["gameCode"], g["date"][:10])); n += 1
                except Exception as e:
                    log("parse", sc, e)
            log("list", sc, st, n)
    log("played games", len(games))
    for ep in ("Boxscore", "PlayByPlay", "Points"):
        for comp, sc, gc, d in sorted(games, key=lambda x: x[3], reverse=True):
            F.get(f"https://live.euroleague.net/api/{ep}?gamecode={gc}&seasoncode={sc}")
        log("endpoint done", ep)
except gapx.HostStopped as e:
    log("HOST STOPPED", e)
except gapx.Refused as e:
    log("REFUSED", e)
log("finished")
