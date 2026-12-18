"""Retrosheet event-file records that build_retrosheet.py does not table (12 Dec 2026): com (comments), radj (runner adjustment), badj (batter adjustment),
padj (pitcher adjustment), version, and any other record type / data subtype that is not id, info, start, sub, play, data,er.
Writes data/retrosheet_event_extra.csv(.gz): season, game_id, source_url, seq_after_plays (number of play records of the game before this record), record_type, arg1..arg3 (text as in the file;
arg3 holds the rest of the line), plus the event file the record came from. The existing retrosheet_* tables are not modified.
Run: python3 -I scripts/build_retrosheet_extra.py"""
import csv, io, os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
R = "https://raw.githubusercontent.com/chadwickbureau/retrosheet/master/seasons/"
OUT = os.path.join(common.ROOT, "data")
HAVE = {"id", "info", "start", "sub", "play"}
tmp = os.path.join(OUT, "retrosheet_event_extra.csv.tmp")
f = open(tmp, "w", newline="", encoding="utf-8")
w = csv.writer(f)
w.writerow(["season", "game_id", "source_url", "seq_after_plays", "record_type", "arg1", "arg2", "arg3"])
cnt = collections.Counter()
teams_total = 0
for y in range(2021, 2027):
    u = f"{R}{y}/TEAM{y}"
    if not common.have(u):
        continue
    teams = [l.split(",") for l in common.read_raw(u).decode("latin1").splitlines() if l.strip()]
    files = [f"{R}{y}/{y}{t[0]}.{'EVA' if t[1] == 'A' else 'EVN'}" for t in teams if t[0] != "ALS"]
    files += [f"{R}{y}/{y}{p}.EVE" for p in ["ALWC", "NLWC", "ALD1", "ALD2", "NLD1", "NLD2", "ALDS", "NLDS", "ALCS", "NLCS", "WS", "ASG", "ALS", "NLS", "ALL"]]
    for eu in files:
        if not common.have(eu):
            continue
        gid, seq = None, 0
        for line in common.read_raw(eu).decode("latin1").splitlines():
            if not line.strip():
                continue
            p = next(csv.reader([line])) if '"' in line else line.split(",")
            k = p[0]
            if k == "id":
                gid, seq = p[1], 0
            elif k == "play":
                seq += 1
            elif k in HAVE:
                pass
            elif k == "data" and p[1] == "er":
                pass
            else:
                cnt[(k, p[1] if k == "data" and len(p) > 1 else "")] += 1
                a = p[1:]
                rt = k
                if k == "data" and a:
                    rt, a = "data:" + a[0], a[1:]
                a = a + ["", "", ""]
                w.writerow([y, gid, eu, seq, rt, a[0], a[1], ",".join(x for x in a[2:] if x != "")])
f.close()
size = os.path.getsize(tmp)
fin = tmp[:-4]
if size > 3_000_000:
    common.gz_commit(tmp, fin + ".gz")
    if os.path.exists(fin):
        os.remove(fin)
else:
    os.replace(tmp, fin)
    if os.path.exists(fin + ".gz"):
        os.remove(fin + ".gz")
print(dict(cnt))
