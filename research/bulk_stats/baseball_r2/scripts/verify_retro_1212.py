import csv, gzip, io, os, random, zipfile, collections
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2"
os.chdir(B); random.seed(1212)
def rows(n): return list(csv.DictReader(gzip.open(f"data/retrosheet_csv_{n}.csv.gz", "rt", newline="", encoding="utf-8")))
bat, ti, gi = rows("batting"), rows("teamstats"), rows("gameinfo")
# consistency: batting hits / runs summed per (gid, team) vs teamstats (stattype value)
agg = collections.defaultdict(lambda: [0, 0, 0])
for r in bat:
    if r["stattype"] != "value": continue
    a = agg[(r["gid"], r["team"])]; a[0] += int(r["b_h"] or 0); a[1] += int(r["b_r"] or 0); a[2] += int(r["b_ab"] or 0)
bad = 0; n = 0
for r in ti:
    if r["stattype"] != "value": continue
    k = (r["gid"], r["team"])
    if k in agg:
        n += 1
        if agg[k] != [int(r["b_h"]), int(r["b_r"]), int(r["b_ab"])]: bad += 1
print("team hits/runs/AB: batting sums vs teamstats:", n, "teams compared, mismatches", bad)
sc = {(r["gid"]): (r["vruns"], r["hruns"], r["visteam"], r["hometeam"]) for r in gi}
b2 = 0; n2 = 0
for r in ti:
    if r["stattype"] != "value" or r["gid"] not in sc: continue
    v, h, vt, ht = sc[r["gid"]]; n2 += 1
    want = v if r["team"] == vt else h
    if want != "" and int(want) != int(r["b_r"]): b2 += 1
print("teamstats runs vs gameinfo final score:", n2, "mismatch", b2)
# 20 random batting rows re-read from the original zip
ok = 0; tested = random.sample(bat, 20)
zc = {}
for r in tested:
    y = r["date"][:4]; z = zc.get(y) or zipfile.ZipFile(io.BytesIO(gzip.open(f"raw/retro_1212/www.retrosheet.org_downloads_{y}_{y}csvs.zip.gz").read())); zc[y] = z
    name = [x for x in z.namelist() if x.endswith("batting.csv")][0]
    for q in csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8")):
        if q["gid"] == r["gid"] and q["id"] == r["id"] and q["team"] == r["team"] and q["b_seq"] == r["b_seq"] and q["stattype"] == r["stattype"]:
            if all(q[c] == r[c] for c in ("b_ab", "b_h", "b_r", "b_rbi", "b_hr", "b_k", "b_w")): ok += 1
            break
print("20 random batting rows re-read from the original zip:", ok, "/ 20")
