"""Split any data/*.csv.gz above 85 MB into <name>_partNN.csv.gz files (each under ~70 MB, header repeated, atomic write + gzip verify).
Original is removed only after all parts verify. Usage: python split_big.py [limit_bytes]"""
import csv, glob, gzip, io, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
D = os.path.join(common.ROOT, "data"); LIMIT = int(sys.argv[1]) if len(sys.argv) > 1 else 85_000_000
csv.field_size_limit(1 << 28)
for p in sorted(glob.glob(os.path.join(D, "*.csv.gz"))):
    if "_part" in p or os.path.getsize(p) <= LIMIT: continue
    nparts = math.ceil(os.path.getsize(p) / 65_000_000)
    with gzip.open(p, "rt", encoding="utf-8", newline="") as f: total = sum(1 for _ in csv.reader(f)) - 1
    per = math.ceil(total / nparts); base = p[:-len(".csv.gz")]; tmps = []
    with gzip.open(p, "rt", encoding="utf-8", newline="") as f:
        r = csv.reader(f); hdr = next(r); k = 0; w = None; out = None; n = 0
        for row in r:
            if w is None or n >= per:
                if out: out.close()
                k += 1; t = f"{base}_part{k:02d}.csv.gz.tmp"; tmps.append(t)
                out = gzip.open(t, "wt", encoding="utf-8", newline=""); w = csv.writer(out); w.writerow(hdr); n = 0
            w.writerow(row); n += 1
        out.close()
    for t in tmps:
        with gzip.open(t) as chk:
            while chk.read(1 << 22): pass
    for t in tmps: os.replace(t, t[:-4])
    os.remove(p); print("split", os.path.basename(p), "->", len(tmps), "parts", [os.path.getsize(t[:-4]) // 1_000_000 for t in tmps])
