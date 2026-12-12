"""Print a markdown coverage table: competition x season x tournament x table -> rows, first/last date."""
import csv, os, glob
from collections import defaultdict
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
dates = {}
with open(os.path.join(ROOT, "data/games.csv"), encoding="utf-8") as f:
    for r in csv.DictReader(f): dates[(r["season"], r["tournament"], r["game_id"])] = r["date_local"]
print("| competition | season | tournament | table | rows | first date | last date |\n|---|---|---|---|---|---|---|")
for p in sorted(glob.glob(os.path.join(ROOT, "data/*.csv"))):
    t = os.path.basename(p)[:-4]; agg = defaultdict(lambda: [0, None, None])
    with open(p, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            k = (r["competition"], r["season"], r.get("tournament") or r.get("table") or "-")
            a = agg[k]; a[0] += 1
            d = dates.get((r["season"], r.get("tournament"), r.get("game_id")))
            d1 = d or r.get("first_game_date"); d = d or r.get("last_game_date")
            if d: a[1] = min(a[1] or d1, d1); a[2] = max(a[2] or d, d)
    for k, (n, d1, d2) in sorted(agg.items()):
        print(f"| {k[0]} | {k[1]} | {k[2]} | {t} | {n} | {d1 or ''} | {d2 or ''} |")
