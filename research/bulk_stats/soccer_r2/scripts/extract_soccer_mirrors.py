"""Offline: labelled public mirrors in raw/mirror/ and martj42/international_results -> data/ tables.
  worldfootballr_match_results  <- raw/mirror/JaseZiv_worldfootballR_data_..._match_results.rds.gz (FBref data as committed by JaseZiv/worldfootballR_data;
                                   read with pyreadr from a temp copy; xG columns kept as given by FBref). source_type=workaround.
  xgabora_matches               <- raw/mirror/xgabora_Club-Football-Match-Data_main_data_Matches.csv.gz (MIT; original football-data.co.uk; 23 whitelisted
                                   raw columns, odds/Elo removed at download). source_type=workaround.
  martj42_results / martj42_goalscorers / martj42_shootouts / martj42_former_names <- martj42/international_results (CC0), newest copy
                                   (raw/refresh/*_20261210, else raw/probe4 or raw/martj42). source_type=original (maintainer's own compiled dataset).
404 stub files (tiny bodies) are skipped. Rows dated after 2026-12-09 are dropped. Run: python3 -I scripts/extract_soccer_mirrors.py"""
import csv, gzip, io, os, sys, glob, tempfile, shutil, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import TableWriter, load_receipts, banned, CUTOFF

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
REC = load_receipts(ROOT)
PROV = ["source_type", "provider", "licence", "source_file", "source_url", "retrieved_at"]


def prov(rp, st, provider, lic):
    url, ts = REC.get(rp, ("", ""))
    return [st, provider, lic, rp, url, ts]


# ---- worldfootballR .rds
import pyreadr
rds = [p for p in sorted(glob.glob(os.path.join(ROOT, "raw", "mirror", "JaseZiv_*_match_results.rds.gz"))) if os.path.relpath(p, ROOT) in REC]
tmp = tempfile.mkdtemp(prefix="rds_", dir=os.path.dirname(os.path.dirname(ROOT)))
cols, frames = [], []
not_parsed = []
try:
    for p in rds:
        q = os.path.join(tmp, "x.rds")
        with gzip.open(p) as f, open(q, "wb") as o:
            o.write(f.read())
        try:
            df = list(pyreadr.read_r(q).values())[0]
        except Exception as e:
            not_parsed.append((p, repr(e))); continue
        frames.append((p, df))
        for c in df.columns:
            if c not in cols:
                cols.append(c)
finally:
    shutil.rmtree(tmp, ignore_errors=True)
keep = [c for c in cols if not banned(c)]
w = TableWriter(DATA, "worldfootballr_match_results", keep + PROV)
per = collections.Counter()
for p, df in frames:
    pv = prov(os.path.relpath(p, ROOT), "workaround", "FBref (fbref.com / Sports Reference) via JaseZiv/worldfootballR_data", "no licence file in mirror repo; provider terms not covered")
    for rec in df.to_dict("records"):
        d = str(rec.get("Date") or "")[:10]
        if d > CUTOFF:
            continue
        row = []
        for c in keep:
            v = rec.get(c)
            if v is None or (isinstance(v, float) and v != v):
                row.append("")
            elif isinstance(v, float) and v.is_integer() and c in ("HomeGoals", "AwayGoals", "Attendance"):
                row.append(int(v))
            else:
                row.append(v)
        w.write(row + pv)
        per[(rec.get("Country"), rec.get("Season_End_Year"))] += 1
w.close()
print("    rds files parsed:", len(frames), "not parsed:", not_parsed)
print("CHECK worldfootballr rows per country, last 2 seasons:", {k: v for k, v in sorted(per.items()) if k[1] and int(k[1]) >= 2022})


def csv_table(name, rp, st, provider, lic, date_col=None):
    with gzip.open(os.path.join(ROOT, rp), "rt", encoding="utf-8", newline="") as f:
        rd = csv.reader(f)
        hdr = next(rd)
        keep = [i for i, h in enumerate(hdr) if not banned(h)]
        w = TableWriter(DATA, name, [hdr[i] for i in keep] + PROV)
        pv = prov(rp, st, provider, lic)
        di = hdr.index(date_col) if date_col in hdr else None
        rows = []
        for r in rd:
            if di is not None and r[di][:10] > CUTOFF:
                continue
            w.write([r[i] if i < len(r) else "" for i in keep] + pv)
            rows.append(dict(zip(hdr, r)))
        w.close()
    dropped = [h for h in hdr if banned(h)]
    if dropped:
        print("    dropped columns:", dropped)
    return rows


xg = csv_table("xgabora_matches", "raw/mirror/xgabora_Club-Football-Match-Data_main_data_Matches.csv.gz", "workaround",
               "football-data.co.uk via xgabora/Club-Football-Match-Data", "MIT (mirror); provider terms not covered", "MatchDate")


def newest(stem):
    for c in (f"raw/refresh/raw.githubusercontent.com_martj42_international_results_master_{stem}_20261210.gz",
              f"raw/probe4/raw.githubusercontent.com_martj42_international_results_master_{stem}.gz", f"raw/martj42/{stem}.gz"):
        if os.path.exists(os.path.join(ROOT, c)):
            return c


M = {}
for stem in ("results.csv", "goalscorers.csv", "shootouts.csv", "former_names.csv"):
    rp = newest(stem)
    M[stem] = csv_table("martj42_" + stem[:-4], rp, "original", "martj42/international_results (Mart Jürisoo) via raw.githubusercontent.com", "CC0-1.0",
                        "date" if stem != "former_names.csv" else None)
# sanity: goalscorers vs results scores
res = {(r["date"], r["home_team"], r["away_team"]): (r["home_score"], r["away_score"]) for r in M["results.csv"]}
gs = collections.Counter()
for g in M["goalscorers.csv"]:
    gs[(g["date"], g["home_team"], g["away_team"], g["team"] == g["home_team"])] += 1
mis = chk = 0
for k, (h, a) in res.items():
    if (k[0], k[1], k[2], True) in gs or (k[0], k[1], k[2], False) in gs:
        chk += 1
        if (str(gs[(k[0], k[1], k[2], True)]), str(gs[(k[0], k[1], k[2], False)])) != (h, a):
            mis += 1
print(f"CHECK martj42 goalscorer counts vs result scores: {chk} matches with scorers, {mis} differ (source records not every scorer)")
print("CHECK martj42 results per year 2021-2026:", dict(sorted(collections.Counter(r["date"][:4] for r in M["results.csv"] if r["date"] >= "2021").items())))
xgd = collections.Counter((r["Division"], r["MatchDate"][:4]) for r in xg if r["MatchDate"] >= "2024")
print("CHECK xgabora rows per division-year since 2024 (sample):", dict(list(sorted(xgd.items()))[:12]))
