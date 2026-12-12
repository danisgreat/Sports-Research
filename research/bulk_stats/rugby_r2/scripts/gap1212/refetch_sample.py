import sys, json, random, gzip, re
sys.path.insert(0,"/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
miss = json.load(open("/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/cw1212/miss_lineups.json"))
random.seed(1212)
by = {}
for m in miss: by.setdefault((m["competition"], m["season"]), []).append(m)
f = gapx.Fetcher("rugby_r2", "gap_1212", delay=2.2)
res = []
for k, v in sorted(by.items()):
    for m in random.sample(v, min(2, len(v))):
        st, body, _ = f.get(m["source_url"])
        t = body.decode("utf8", "replace")
        first = re.search(r'"homePlayers":(\[[^\]]{0,5})', t)
        print(k, m["game_id"], st, len(t), first.group(1) if first else None, flush=True)
