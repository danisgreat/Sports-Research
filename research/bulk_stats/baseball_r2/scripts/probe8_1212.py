import sys, json
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
f = gapx.Fetcher("baseball_r2", "milb_1212", delay=2.0)
for pk in (872027, 675533):
    st, b, _ = f.get(f"https://statsapi.mlb.com/api/v1.1/game/{pk}/feed/live")
    print(pk, st, len(b))
    if st == 200:
        d = json.loads(b); print(d["gameData"]["status"], len(d["liveData"]["plays"]["allPlays"]), d["liveData"]["linescore"]["teams"])
