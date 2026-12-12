"""Offline: Danish Metal Ligaen player SEASON statistics (statistik.metalligaen.dk JSON the site's own table loads; source_type=original), fetched by
scripts/gap1212/dl_metalligaen_1212.py into raw/metalligaen_1212 -> data/dk_skater_season, data/dk_goalie_season (one row per player per season per stage).
Fields as the JSON gives them (snake_case already); image fields and internal created/modified user ids dropped; no derived values.
`endgame` 0 / 1 is the site's flag behind its 'Players' and 'Players - slutspil' (play-offs) pages (page titles). Rows are season totals, NOT per game.
Run: python3 -I scripts/gap1212/extract_dk_1212.py"""
import gzip, json, os, re, sys, csv, glob
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import extract_common
from extract_common import TableWriter, load_receipts
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAWD = os.path.join(ROOT, "raw", "metalligaen_1212"); DATA = os.path.join(ROOT, "data")
REC = load_receipts(RAWD)
DROP = {"image", "image_date", "created_by", "modified_by"}
rows = {0: [], 1: []}
for fn in sorted(glob.glob(os.path.join(RAWD, "*.gz"))):
    base = os.path.basename(fn)
    key = "raw/metalligaen_1212/" + base
    if key not in REC: continue
    url, ts = REC[key]
    m = re.search(r"goalies=(\d)&endgame=(\d)&.*season=(\d{4}-\d{4})", url)
    if not m: continue
    gl, eg, season = int(m.group(1)), int(m.group(2)), m.group(3)
    d = json.loads(gzip.open(fn).read())
    for r in d.get("data", []):
        # season=2022-2023 is not in the site's season list: the endpoint then answers with the CURRENT season (season_id 38); those rows are not tabled
        if season != "2026-2027" and str(r.get("season_id")) == "38": continue
        r = {k: v for k, v in r.items() if k not in DROP}
        r.update(season=season, stage="playoffs" if eg else "regular_season", source_type="original", source_url=url, retrieved_at=ts)
        rows[gl].append(r)
for gl, name in ((0, "dk_skater_season"), (1, "dk_goalie_season")):
    cols = []
    for r in rows[gl]:
        for k in r:
            if k not in cols: cols.append(k)
    front = ["season", "stage", "name", "team", "short_team", "pos", "shirt_number"]
    cols = front + [c for c in cols if c not in front and c not in ("source_type", "source_url", "retrieved_at")] + ["source_type", "source_url", "retrieved_at"]
    # drop columns that are empty or zero for every row (skater table carries goalie fields and vice versa) only when ALL values are blank/0/None
    keep = [c for c in cols if c in front or c.startswith("source") or c == "retrieved_at" or any(r.get(c) not in (None, "", 0, "0", 0.0) for r in rows[gl])]
    w = TableWriter(DATA, name, keep)
    for r in rows[gl]: w.write([r.get(c, "") for c in keep])
    w.close()
    print(name, len(rows[gl]), "rows;", len(keep), "columns")
    from collections import Counter
    print("  by season/stage:", sorted(Counter((r["season"], r["stage"]) for r in rows[gl]).items()))
