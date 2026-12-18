"""Coverage matrix: competition x season -> games listed (played), game feeds saved (box score + plays + pitches), first/last date. Writes data/coverage.csv and prints markdown."""
import csv, gzip, os, sys, collections, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = os.path.join(ROOT, "data")
def opn(n):
    p = os.path.join(D, n); return gzip.open(p + ".gz", "rt", encoding="utf-8") if os.path.exists(p + ".gz") else open(p, encoding="utf-8")
played = collections.defaultdict(lambda: collections.Counter()); dates = collections.defaultdict(list)
for r in csv.DictReader(opn("games.csv")):
    if r["detailed_state"] in ("Postponed", "Cancelled") or r["status"] != "Final": continue
    gt = r["game_type"]; grp = "regular" if gt in ("R", "") else ("postseason" if gt in ("F", "D", "L", "W", "C", "P") else ("exhibition_spring" if gt in ("S", "E") else "other_" + gt))
    k = (r["competition"], r["season"], grp); played[k]["games"] += 1; dates[k].append(r["game_date_local"])
feeds = collections.Counter()
for r in csv.DictReader(opn("game_details.csv")):
    gt = r["game_type"]; grp = "regular" if gt in ("R", "") else ("postseason" if gt in ("F", "D", "L", "W", "C", "P") else ("exhibition_spring" if gt in ("S", "E") else "other_" + gt))
    feeds[(r["competition"], r["season"], grp)] += 1
pit = collections.Counter(); 
rows = []
for k in sorted(set(played) | set(feeds)):
    ds = sorted(d for d in dates[k] if d)
    rows.append({"competition": k[0], "season": k[1], "game_type_group": k[2], "games_played_listed": played[k]["games"], "game_feeds_saved": feeds[k], "first_date": ds[0] if ds else "", "last_date": ds[-1] if ds else ""})
with open(os.path.join(D, "coverage.csv.tmp"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
os.replace(os.path.join(D, "coverage.csv.tmp"), os.path.join(D, "coverage.csv"))
print("| competition | season | group | games listed | box+plays+pitches saved | first | last |\n|---|---|---|---|---|---|---|")
for r in rows: print("| " + " | ".join(str(r[c]) for c in r) + " |")
