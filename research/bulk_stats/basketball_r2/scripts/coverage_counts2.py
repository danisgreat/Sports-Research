"""Counts only. For each league/season: distinct games in schedule / team_box / player_box / pbp / shots among saved raw parquet (resolved via RECEIPTS)."""
import csv, gzip, io, os, re
import pyarrow.parquet as pq, pyarrow.compute as pc
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rec = {}
for r in csv.DictReader(open(D + "/RECEIPTS.csv")):
    if r["http_status"] == "200" and r["url"].endswith(".parquet"): rec[r["url"]] = r["raw_path"]
def games(path):
    t = pq.read_table(io.BytesIO(gzip.open(D + "/" + path).read()))
    n = t.schema.names
    if "game_id" in n: keys = [t["game_id"]]
    elif "contest_id" in n: keys = [t["contest_id"]]
    elif "game_date" in n and "home" in n: keys = [t["game_date"].cast("string"), t["home"], t["away"]]
    else: return t.num_rows, None
    import pyarrow as pa
    tab = pa.table({f"k{i}": k for i, k in enumerate(keys)})
    comp = None
    if "status_type_completed" in n:
        comp = len(pc.unique(t.filter(pc.equal(t["status_type_completed"], True))["game_id"]))
    elif "home_score" in n and "away_score" in n and "contest_id" in n:
        comp = len(pc.unique(t.filter(pc.is_valid(t["home_score"]))["contest_id"]))
    return len(tab.group_by(tab.schema.names).aggregate([])), comp
out = []
for u, p in sorted(rec.items()):
    m = re.search(r"sportsdataverse/([^/]+)/main/(.+?)/parquet/(.+)_(\d{4})\.parquet$", u)
    if not m: continue
    repo, folder, stem, yr = m.groups()
    ds = folder.split("/")[-1]
    if "possessions" in u or "matchup" in u: continue
    try:
        g, c = games(p)
    except Exception as e:
        g, c = "ERR", ""
    out.append((repo, folder, ds, yr, g, c if c is not None else "", p))
with open(D + "/sdv_game_counts.csv", "w", newline="") as o:
    w = csv.writer(o); w.writerow(["mirror_repo", "folder", "dataset", "espn_or_source_season_end_year", "distinct_games_or_rows", "completed_games_in_schedule", "raw_path"]); w.writerows(out)
print(len(out))
