import sys, json
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
f = gapx.Fetcher("baseball_r2", "milb_1212", delay=2.2)
for sp in (17, 51, 52, 31, 32, 586, 509, 510, 61):
    st, body, _ = f.get(f"https://statsapi.mlb.com/api/v1/leagues?sportId={sp}")
    print(sp, st)
    if st == 200:
        for l in json.loads(body)["leagues"]:
            if l.get("active") or int(l.get("season") or 0) >= 2019: print("   ", l["id"], l["name"], l.get("abbreviation"), l.get("season"), l.get("active"))
