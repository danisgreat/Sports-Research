"""Counts only (no derived stats): distinct game_ids per saved raw parquet. Writes sdv_counts.csv"""
import gzip, io, glob, os, re, csv
import pyarrow.parquet as pq, pyarrow.compute as pc
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rows = []
for f in sorted(glob.glob(D + "/raw/sdv/**/*.parquet.gz", recursive=True)):
    rel = f[len(D) + 5:]
    parts = rel.split("/")
    m = re.search(r"_(\d{4})\.parquet", f)
    if not m: continue
    try:
        pf = pq.ParquetFile(io.BytesIO(gzip.open(f).read()))
    except Exception as e:
        rows.append((rel, parts[1], parts[2], m.group(1), "ERR", "", "")); continue
    names = pf.schema_arrow.names
    gc = next((c for c in ("game_id", "id", "GAME_ID") if c in names), None)
    n_rows = pf.metadata.num_rows
    n_games, completed = "", ""
    if gc:
        t = pq.read_table(io.BytesIO(gzip.open(f).read()), columns=[gc] + (["status_type_completed"] if "status_type_completed" in names else []))
        n_games = len(pc.unique(t[gc]))
        if "status_type_completed" in names:
            tt = t.filter(pc.equal(t["status_type_completed"], True)); completed = len(pc.unique(tt[gc]))
    rows.append((rel, parts[1], parts[2], m.group(1), n_rows, n_games, completed))
with open(D + "/sdv_counts.csv", "w", newline="") as o:
    w = csv.writer(o); w.writerow(["raw_path", "league_folder", "dataset", "espn_season_end_year", "rows", "distinct_game_ids", "completed_game_ids_in_schedule"]); w.writerows(rows)
print(len(rows))
