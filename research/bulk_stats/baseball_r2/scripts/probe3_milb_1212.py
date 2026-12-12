import sys, json, collections, gzip
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
f = gapx.Fetcher("baseball_r2", "milb_1212", delay=2.2)
H = "hydrate=linescore,decisions,venue,team"
picks = {}
for sp, a, b in [(12,"2026-06-01","2026-06-30"),(16,"2026-07-01","2026-07-31"),(22,"2026-05-01","2026-05-31"),(6005,"2026-06-01","2026-06-30")]:
    u = f"https://statsapi.mlb.com/api/v1/schedule?sportId={sp}&startDate={a}&endDate={b}&{H}"
    st, body, _ = f.get(u)
    d = json.loads(body)
    gs = [g for dd in d["dates"] for g in dd["games"]]
    seen = set()
    for g in gs:
        lg = g["teams"]["home"]["team"].get("league", {}).get("id")
        if (sp, lg) in seen: continue
        seen.add((sp, lg)); picks[(sp, lg)] = g["gamePk"]
print(picks)
for k, pk in picks.items():
    st, body, _ = f.get(f"https://statsapi.mlb.com/api/v1.1/game/{pk}/feed/live")
    d = json.loads(body)
    plays = d["liveData"]["plays"]["allPlays"]
    npitch = sum(1 for p in plays for e in p["playEvents"] if e.get("isPitch"))
    npd = sum(1 for p in plays for e in p["playEvents"] if e.get("isPitch") and e.get("pitchData", {}).get("startSpeed"))
    import os
    rp = f.done[f"https://statsapi.mlb.com/api/v1.1/game/{pk}/feed/live"]
    print(k, pk, st, len(body), os.path.getsize(os.path.join(f.folder, rp)), "plays", len(plays), "pitches", npitch, "with speed", npd, d["gameData"]["game"].get("type"), list(d.keys()), list(d["liveData"].keys()))
