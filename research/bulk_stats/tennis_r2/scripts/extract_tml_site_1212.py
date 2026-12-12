"""Offline extractor: stats.tennismylife.org /data/*.csv (raw/tml_site_1212, source_type=original) -> data/tml_site_<family>_<year>.csv.gz
(family: atp, challenger, wta, atpquali), data/tml_site_ongoing.csv.gz, data/tml_site_players.csv. Columns as published (50) + provenance
(source_url, retrieved_at, source_type, family, file_year). Cutoff: rows with tourney_date > 20261209 dropped. No banned fields exist in these files
(columns checked by name below). Run: python3 -I scripts/extract_tml_site_1212.py"""
import csv, gzip, io, os, re, sys, collections
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(R, "raw", "tml_site_1212"); OUT = os.path.join(R, "data")
CUT = "20261209"
BANNED = re.compile(r"odds|price|spread|ticket|fantasy|predict|bet|salary|market", re.I)
rec = {r["url"]: r for r in csv.DictReader(open(os.path.join(RAW, "RECEIPTS.csv"), newline="")) if r["http_status"] == "200"}
def rows_of(url):
    r = rec[url]; t = gzip.open(os.path.join(R, r["raw_path"])).read().decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(t))), r
H = "https://stats.tennismylife.org/data/"
def write(path, rows, cols):
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "wt", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
    print(os.path.basename(path), len(rows), os.path.getsize(path))
summary = []
for fam, pat in (("atp", "{y}.csv"), ("challenger", "{y}_challenger.csv"), ("wta", "{y}_wta.csv"), ("atpquali", "atp_quali/{y}_atp_quali.csv")):
    for y in range(2021, 2027):
        url = H + pat.format(y=y)
        rows, r = rows_of(url)
        cols = list(rows[0].keys()); assert not [c for c in cols if BANNED.search(c)], cols
        keep = [x for x in rows if x["tourney_date"] and x["tourney_date"] <= CUT]
        for x in keep: x.update(source_url=url, retrieved_at=r["retrieved_at"], source_type="original", family=fam, file_year=y)
        write(os.path.join(OUT, f"tml_site_{fam}_{y}.csv.gz"), keep, cols + ["source_url", "retrieved_at", "source_type", "family", "file_year"])
        summary.append((fam, y, len(rows), len(keep)))
allrows = []
for name, fam in (("ongoing_tourneys.csv", "atp_ongoing"), ("challenger_ongoing_tourneys.csv", "challenger_ongoing"), ("wta_ongoing_tourneys.csv", "wta_ongoing")):
    url = H + name
    try: rows, r = rows_of(url)
    except KeyError: continue
    if not rows: continue
    cols = list(rows[0].keys())
    for x in rows:
        if fam == "challenger_ongoing" and x["round"] != "R32": continue  # tourney_date is the week start (7 Dec); matches cannot be dated, only the opening round is certain to be on or before 9 Dec
        if x["tourney_date"] and x["tourney_date"] <= CUT:
            x.update(source_url=url, retrieved_at=r["retrieved_at"], source_type="original", family=fam, file_year=2026); allrows.append(x)
write(os.path.join(OUT, "tml_site_ongoing.csv.gz"), allrows, cols + ["source_url", "retrieved_at", "source_type", "family", "file_year"])
rows, r = rows_of(H + "ATP_Database.csv"); cols = list(rows[0].keys())
for x in rows: x.update(source_url=H + "ATP_Database.csv", retrieved_at=r["retrieved_at"], source_type="original")
write(os.path.join(OUT, "tml_site_players.csv.gz"), rows, cols + ["source_url", "retrieved_at", "source_type"])
print(summary)
