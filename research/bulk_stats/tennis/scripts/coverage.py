"""Coverage table: competition x season x table -> rows, first/last date. Prints markdown."""
import csv, os, sys
from collections import defaultdict
D = sys.argv[1]
specs = [a.split(":") for a in sys.argv[2:]]  # file:compcol:seasoncol:datecol
print("| table | competition | season | rows | first date | last date |")
print("|---|---|---|---:|---|---|")
for fn, cc, sc, dc in specs:
    p = os.path.join(D, "data", fn)
    if not os.path.exists(p):
        continue
    agg = defaultdict(lambda: [0, "9999", "0000"])
    for r in csv.DictReader(open(p, encoding="utf-8")):
        k = (r.get(cc, ""), r.get(sc, ""))
        a = agg[k]; a[0] += 1
        d = r.get(dc, "") if dc else ""
        if d:
            a[1] = min(a[1], d); a[2] = max(a[2], d)
    for (c, s), (n, f, l) in sorted(agg.items()):
        print(f"| {fn} | {c} | {s} | {n} | {f if f != '9999' else ''} | {l if l != '0000' else ''} |")
