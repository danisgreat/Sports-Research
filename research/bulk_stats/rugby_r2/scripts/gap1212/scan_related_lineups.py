"""Offline: do saved RugbyPass pages contain, inside lastFiveGames/related blocks of OTHER games' pages, team sheets for
games whose own page has no line-up? Reads saved raw only (no requests)."""
import gzip, re, csv, json, glob, os, sys
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats"
miss = {m["game_id"] for m in json.load(open("/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/cw1212/miss_lineups.json"))}
found = {}
n = 0
for root in ("rugby_union", "rugby_r2"):
    for f in glob.glob(f"{B}/{root}/raw/www.rugbypass.com_live_*"):
        t = gzip.open(f).read().decode("utf8", "replace"); n += 1
        for m in re.finditer(r'"homePlayers":\[\{', t):
            pre = t[max(0, m.start() - 9000):m.start()]
            ids = re.findall(r'"id":"(\d+)","title":"', pre)
            if ids and ids[-1] in miss:
                found.setdefault(ids[-1], set()).add(os.path.basename(f))
print("pages scanned", n, "missing games with a sheet found in other pages:", len(found))
for k, v in list(found.items())[:20]: print(k, list(v)[:2])
