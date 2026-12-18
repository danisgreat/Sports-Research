"""Offline: raw/savant_extra_1212 daily csv (Spring Training hfGT=S, All-Star hfGT=A) -> data/statcast_extra_pitches_{ST|ASG}_{year}.csv.gz
(same columns as statcast_pitches_YYYY.csv.gz plus game_type_group, season, source_url, retrieved_at, source_type=original; win-probability columns dropped at download)."""
import csv, gzip, io, os, re, collections, json
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2"
os.chdir(B)
rec = [r for r in csv.DictReader(open("raw/savant_extra_1212/RECEIPTS.csv", newline="", encoding="utf-8")) if r["http_status"] == "200" and r["raw_path"]]
out, hdrs, n = {}, {}, collections.Counter()
for r in sorted(rec, key=lambda r: r["url"]):
    m = re.search(r"hfGT=(\w)%7C&hfSea=(\d{4})", r["url"]); gt, y = m.groups(); grp = {"S": "ST", "A": "ASG"}[gt]
    rows = list(csv.reader(io.StringIO(gzip.open(r["raw_path"]).read().decode("utf-8"))))
    if len(rows) < 2: continue
    k = (grp, y)
    if k not in out:
        out[k] = gzip.open(f"data/statcast_extra_pitches_{grp}_{y}.csv.gz.tmp", "wt", newline="", encoding="utf-8"); w = csv.writer(out[k]); hdrs[k] = rows[0]
        w.writerow(["game_type_group", "season", "source_url", "retrieved_at", "source_type"] + rows[0])
    w = csv.writer(out[k])
    if rows[0] != hdrs[k]: print("header change", r["url"])
    for x in rows[1:]:
        if x[1] > "2026-12-09": continue
        w.writerow([grp, y, r["url"], r["retrieved_at"], "original"] + x); n[k] += 1
for k, f in out.items():
    f.close(); os.replace(f"data/statcast_extra_pitches_{k[0]}_{k[1]}.csv.gz.tmp", f"data/statcast_extra_pitches_{k[0]}_{k[1]}.csv.gz")
print(dict(n))
