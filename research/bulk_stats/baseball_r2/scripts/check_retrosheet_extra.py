"""Spot check (20 random rows) + consistency of data/retrosheet_event_extra: python3 -I scripts/check_retrosheet_extra.py"""
import csv, gzip, os, random, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
D = os.path.join(common.ROOT, "data")
p = D + "/retrosheet_event_extra.csv.gz"
rows = list(csv.DictReader(gzip.open(p, "rt", encoding="utf-8", newline="")))
random.seed(12)
ok = 0
for r in random.sample(rows, 20):
    gid, seq = None, 0
    hit = False
    for line in common.read_raw(r["source_url"]).decode("latin1").splitlines():
        q = next(csv.reader([line])) if '"' in line else line.split(",")
        if q[0] == "id":
            gid, seq = q[1], 0
        elif q[0] == "play":
            seq += 1
        elif gid == r["game_id"] and seq == int(r["seq_after_plays"]) and (q[0] == r["record_type"].split(":")[0]):
            a = q[1:]
            if r["record_type"].startswith("data:"):
                a = a[1:]
            a = a + ["", "", ""]
            if a[0] == r["arg1"] and a[1] == r["arg2"]:
                hit = True
    ok += hit
print("spot-check 20 random rows vs raw event files:", ok, "/ 20; rows", len(rows), collections.Counter(r["record_type"] for r in rows))
# every game id in the extra table exists in retrosheet_game_info
gi = set()
with gzip.open(D + "/retrosheet_game_info.csv.gz", "rt", encoding="utf-8", newline="") as f:
    for r in csv.DictReader(f):
        gi.add(r["game_id"])
print("game ids of extra rows found in retrosheet_game_info:", sum(1 for r in rows if r["game_id"] in gi), "of", len(rows))
