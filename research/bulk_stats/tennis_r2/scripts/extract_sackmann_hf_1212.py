"""Offline extractor for the WORKAROUND mirror huggingface.co/datasets/Aneeshers/tennis-sackmann-archive (raw/hf_sackmann_1212), data by Jeff Sackmann
(tennis_atp, tennis_wta, tennis_slam_pointbypoint), licence CC BY-NC-SA 4.0 (attribute Jeff Sackmann / Tennis Abstract; non-commercial; share-alike).
Writes data/sackmann_<family>_<year>.csv.gz, data/sackmann_players_{atp,wta}.csv.gz, data/sackmann_slam_matches.csv.gz, data/sackmann_slam_points_<year>_<slam>_<event>.csv.gz.
Dropped by name: P1Momentum, P2Momentum (model-derived momentum values; not stored). Cutoff 2026-12-09 on tourney_date. Run: python3 -I scripts/extract_sackmann_hf_1212.py"""
import csv, gzip, io, os, re, urllib.parse, collections
csv.field_size_limit(10**9)
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); RAW = R + "/raw/hf_sackmann_1212"; OUT = R + "/data"
BASE = "https://huggingface.co/datasets/Aneeshers/tennis-sackmann-archive/resolve/main/"
CUT = "20261209"
DROP = re.compile(r"momentum|turningpoint|odds|price|spread|ticket|fantasy|predict", re.I)
rec = {}
for r in csv.DictReader(open(RAW + "/RECEIPTS.csv", newline="")):
    if r["http_status"] == "200" and r["raw_path"] and os.path.exists(os.path.join(R, r["raw_path"])):
        m = re.search(r"/main/(.+)$|/[0-9a-f]{40}/([^?]+)\?", r["url"])
        rel = urllib.parse.unquote(m.group(1) or m.group(2)) if m else None
        if rel: rec[rel] = r
PROV = ["source_url", "retrieved_at", "source_type", "original_provider", "mirror", "licence"]
def prov(rel, r): return {"source_url": BASE + rel, "retrieved_at": r["retrieved_at"], "source_type": "workaround",
                          "original_provider": "Jeff Sackmann / Tennis Abstract", "mirror": "huggingface.co/datasets/Aneeshers/tennis-sackmann-archive", "licence": "CC BY-NC-SA 4.0"}
def load(rel):
    r = rec.get(rel)
    if not r: return None, None
    return list(csv.DictReader(io.StringIO(gzip.open(os.path.join(R, r["raw_path"])).read().decode("utf-8-sig")))), r
def write(path, rows, cols):
    with gzip.open(path, "wt", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); w.writeheader(); w.writerows(rows)
    sz = os.path.getsize(path); print(os.path.basename(path), len(rows), sz, "WARN>3MB" if sz > 3e6 else "")
for fam, pat in (("atp", "atp/atp_matches_{y}.csv"), ("wta", "wta/wta_matches_{y}.csv"), ("atp_qual_chall", "atp/atp_matches_qual_chall_{y}.csv"),
                 ("atp_futures", "atp/atp_matches_futures_{y}.csv"), ("wta_qual_itf", "wta/wta_matches_qual_itf_{y}.csv")):
    for y in range(2021, 2027):
        rel = pat.format(y=y); rows, r = load(rel)
        if rows is None: print("MISSING", rel); continue
        cols = list(rows[0].keys()); keep = []
        for x in rows:
            if x["tourney_date"] and x["tourney_date"] > CUT: continue
            x.update(prov(rel, r)); x["family"] = fam; x["file_year"] = y; keep.append(x)
        write(f"{OUT}/sackmann_{fam}_{y}.csv.gz", keep, cols + PROV + ["family", "file_year"])
for tour in ("atp", "wta"):
    rel = f"{tour}/{tour}_players.csv"; rows, r = load(rel)
    if rows:
        for x in rows: x.update(prov(rel, r))
        write(f"{OUT}/sackmann_players_{tour}.csv.gz", rows, list(rows[0].keys())[:-0 or None])
# slam point-by-point
mrows = []; mcols = ["slam", "year", "event"]
for rel in sorted(k for k in rec if k.startswith("slam_pointbypoint/") and k.endswith(".csv")):
    m = re.match(r"slam_pointbypoint/(\d{4})-(\w+)-(matches|points)(-doubles|-mixed)?\.csv", rel)
    if not m: continue
    y, slam, kind, ev = m.group(1), m.group(2), m.group(3), (m.group(4) or "-singles")[1:]
    rows, r = load(rel)
    if not rows: continue
    cols = [c for c in rows[0].keys() if not DROP.search(c)]
    for x in rows: x.update(prov(rel, r)); x.update(slam=slam, year=y, event=ev)
    if kind == "matches":
        for c in cols:
            if c not in mcols: mcols.append(c)
        mrows += rows
    else:
        write(f"{OUT}/sackmann_slam_points_{y}_{slam}_{ev}.csv.gz", rows, ["slam", "year", "event"] + cols + PROV)
write(f"{OUT}/sackmann_slam_matches.csv.gz", mrows, mcols + PROV)
