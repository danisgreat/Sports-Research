import sys, json, collections
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
f = gapx.Fetcher("baseball_r2", "milb_1212", delay=2.2)
H = "hydrate=linescore,decisions,venue,team"
for sp, a, b in [(12,"2026-06-01","2026-06-30"),(13,"2026-06-01","2026-06-30"),(14,"2026-06-01","2026-06-30"),(16,"2026-07-01","2026-07-31"),(23,"2026-06-01","2026-06-30"),(22,"2026-05-01","2026-05-31"),(21,"2026-03-01","2026-03-31"),(509,"2026-06-01","2026-06-30"),(510,"2026-06-01","2026-06-30"),(6005,"2026-06-01","2026-06-30"),(586,"2026-04-01","2026-04-30"),(61,"2026-06-01","2026-06-30"),(52,"2024-01-01","2024-12-31"),(31,"2026-06-01","2026-06-30"),(32,"2026-06-01","2026-06-30")]:
    u = f"https://statsapi.mlb.com/api/v1/schedule?sportId={sp}&startDate={a}&endDate={b}&{H}"
    st, body, _ = f.get(u)
    c = collections.Counter(); n = 0
    if st == 200:
        d = json.loads(body)
        for dd in d.get("dates", []):
            for g in dd["games"]:
                n += 1; c[(g.get("gameType"), g["status"]["abstractGameState"], (g.get("teams",{}).get("home",{}).get("team",{}).get("sport") or {}).get("id"), (g.get("teams",{}).get("home",{}).get("team",{}).get("league") or {}).get("id"))] += 1
    print(sp, a, st, len(body), n, dict(c.most_common(12)))
