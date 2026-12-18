"""12 Dec 2026 gap fill (offline): NCAA men's D-I season 2026 (2025-26) player box and schedule from stats.ncaa.org data republished by
sportsdataverse/ncaa-mbb-hoops-data (source_type=workaround, CC BY 4.0). The raw files were saved under raw/probe3/ on 9 Dec 2026 and were never
tabled (the 10-12 Dec extractor only read raw/sdv/ncaa_mbb, which has no 2026 player_box / schedule file). New tables, same columns and provenance
columns as sdv_ncaa_mbb_player_box / sdv_ncaa_mbb_schedule (old tables untouched):
  data/sdv_ncaa_mbb_player_box_2026.csv.gz, data/sdv_ncaa_mbb_schedule_2026.csv
Run: python3 -I scripts/extract_gap1212_ncaa2026.py"""
import csv, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import arrow_to_tables, load_receipts
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
REC = load_receipts(ROOT)
SI = {r["raw_path"]: r for r in csv.DictReader(open(os.path.join(ROOT, "SOURCE_INDEX.csv"), newline=""))}
def prov(p):
    rp = os.path.relpath(p, ROOT); url, ts = REC.get(rp, ("", "")); si = SI.get(rp, {})
    return [("source_type", "workaround"), ("original_provider", si.get("original_provider", "")), ("mirror_repo", si.get("mirror_repo", "")),
            ("licence", "CC BY 4.0 (repo LICENSE)"), ("source_url", url), ("retrieved_at", ts)]
for name, rel in (("sdv_ncaa_mbb_player_box_2026", "raw/probe3/nbastats_player_box_parquet_ncaa_mbb_player_box_2026.parquet.gz"),
                  ("sdv_ncaa_mbb_schedule_2026", "raw/probe3/nbastats_schedule_parquet_ncaa_mbb_schedule_2026.parquet.gz")):
    p = os.path.join(ROOT, rel)
    w = arrow_to_tables(DATA, name, [p], date_cols=("game_date",), extra_cols={p: prov(p)})
    print(name, w.rows)
