"""Offline extractor: Retrosheet per-season CSV sets (raw/retro_1212/*YYYYcsvs.zip.gz, original source www.retrosheet.org) -> data/retrosheet_csv_*.csv.gz.
Rows kept as printed; provenance columns appended (source_url, source_zip, retrieved_at, source_type); rows dated after 2026-12-09 dropped (count printed).
No existing table is touched. Rebuild: cd baseball_r2 && python3 -I scripts/extract_retrosheet_csv_1212.py"""
import csv, gzip, io, os, sys, zipfile, collections
csv.field_size_limit(10**9)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "raw", "retro_1212"); OUT = os.path.join(ROOT, "data")
CUT = "20261209"
rec = {r["url"]: r for r in csv.DictReader(open(os.path.join(RAW, "RECEIPTS.csv"), newline=""))}
KINDS = ["allplayers", "gameinfo", "teamstats", "batting", "pitching", "fielding"]
writers = {}; counts = collections.Counter(); dropped = collections.Counter()
def w(name, header):
    if name not in writers:
        f = gzip.open(os.path.join(OUT, name + ".csv.gz.tmp"), "wt", newline="", encoding="utf-8")
        wr = csv.writer(f); wr.writerow(header + ["source_url", "source_zip", "retrieved_at", "source_type"]); writers[name] = (f, wr)
    return writers[name][1]
for y in range(2021, 2027):
    url = f"https://www.retrosheet.org/downloads/{y}/{y}csvs.zip"
    r = rec[url]; z = zipfile.ZipFile(io.BytesIO(gzip.open(os.path.join(ROOT, r["raw_path"])).read()))
    for kind in KINDS + ["plays"]:
        fn = f"{y}{kind}.csv"
        rd = csv.reader(io.TextIOWrapper(z.open(fn), encoding="utf-8", newline=""))
        hdr = next(rd); di = hdr.index("date") if "date" in hdr else None; gi = hdr.index("gid") if "gid" in hdr else None
        name = f"retrosheet_csv_plays_{y}" if kind == "plays" else f"retrosheet_csv_{kind}"
        wr = w(name, hdr) if kind != "plays" else w(name, hdr)
        for row in rd:
            d = row[di] if di is not None else (row[gi][3:11] if gi is not None else "")
            if d and d > CUT: dropped[(y, kind)] += 1; continue
            wr.writerow(row + [url, f"{y}csvs.zip", r["retrieved_at"], "original"]); counts[name] += 1
for name, (f, wr) in writers.items():
    f.close(); os.replace(os.path.join(OUT, name + ".csv.gz.tmp"), os.path.join(OUT, name + ".csv.gz"))
for k, v in sorted(counts.items()): print(k, v, os.path.getsize(os.path.join(OUT, k + ".csv.gz")))
print("dropped after cutoff", dict(dropped))
