#!/usr/bin/env python3
"""UFL 2024-2026 box scores from Fox Sports pages (raw/fox_ufl_1212, source_type=original, robots ALLOWED) -> data/ufl_*.csv (gap fill 12 Dec 2026). Offline.
Step 1 decodes each saved page's Nuxt payload (fox_extract.py = the fox_r2 extractor: only the `event` subtree, betting/odds/prediction/fantasy keys dropped BY NAME)
into fox_ufl_state/ext/ufl/<id>.json.gz; step 2 runs the fox_r2 builder (fox_build.py, same column layout as fox_r2/data/nfl) into fox_ufl_state/build/ufl;
step 3 copies the tables to data/ufl_<table>.csv[.gz] with source_type and retrieved_at columns appended. Games dated after 2026-12-09 are dropped.
Run: cd american_football_r2 && python3 -I scripts/extract_fox_ufl_1212.py"""
import os, sys, csv, gzip, json, re, glob, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE); ST = os.path.join(ROOT, "fox_ufl_state"); DATA = os.path.join(ROOT, "data")
import extract_common as ec
ec.PART_LIMIT = 30_000_000
import fox_extract as fe, fox_build as fb
rec = {r["url"]: r for r in csv.DictReader(open(os.path.join(ROOT, "raw/fox_ufl_1212/RECEIPTS.csv"), newline="")) if r["http_status"] == "200" and r["raw_path"]}
idx, n_err = [], 0
os.makedirs(ST + "/ext/ufl", exist_ok=True)
MON = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
for u, r in sorted(rec.items(), key=lambda x: int(x[0].rsplit("-", 1)[1])):
    gid = u.rsplit("-", 1)[1]
    html = gzip.open(os.path.join(ROOT, r["raw_path"])).read().decode("utf-8", "replace")
    try: e = fe.extract_html(html)
    except Exception as ex: e = {"_error": repr(ex)[:200]}
    if e is None: e = {"_error": "no event payload"}
    if "_error" in e: n_err += 1; continue
    open(f"{ST}/ext/ufl/{gid}.json.gz", "wb").write(gzip.compress(json.dumps(e, separators=(",", ":")).encode()))
    canon = e["_meta"]["canonicalUrl"]; m = re.search(r"-([a-z]{3})-(\d\d)-(\d{4})-game-boxscore-", canon)
    date = f"{m.group(3)}-{MON[m.group(1)]:02d}-{m.group(2)}" if m else ""
    if date > ec.CUTOFF: continue
    idx.append({"sport": "ufl", "id": gid, "url": u, "http": 200, "canonical": canon, "slug_date": date, "raw_path": r["raw_path"], "task": "fox_ufl_1212", "fetched_at": r["retrieved_at"]})
with open(ST + "/index.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(idx[0])); w.writeheader(); w.writerows(idx)
print("pages", len(rec), "decode errors", n_err, "indexed", len(idx))
shutil.rmtree(ST + "/build", ignore_errors=True)
fb.build("ufl")
fetched = {r["id"]: r["fetched_at"] for r in idx}
for p in sorted(glob.glob(ST + "/build/ufl/*.csv")):
    name = "ufl_" + os.path.basename(p)[:-4]
    rows = list(csv.DictReader(open(p, newline="")))
    if not rows: continue
    hdr = list(rows[0].keys()) + ["retrieved_at", "source_type"]
    ec.write_table(DATA, name, hdr, [[r[k] for k in rows[0].keys()] + [fetched.get(r.get("game_id"), ""), "original"] for r in rows])
