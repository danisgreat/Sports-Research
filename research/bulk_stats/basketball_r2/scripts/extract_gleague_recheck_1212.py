"""Two G League Showcase games of 9 Dec 2026 (2052600175, 2052600176) whose default box request returned an empty set on 10 Dec; re-requested 12 Dec with
StartPeriod=1&EndPeriod=14 (stats.gleague.nba.com, source_type=original) -> NEW tables data/gleague_recheck_player_box.csv and gleague_recheck_team_box.csv.
Columns as the source names them (snake_case). Run: python3 -I scripts/extract_gleague_recheck_1212.py"""
import csv, gzip, json, os, re, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); DATA = os.path.join(ROOT, "data")
sn = lambda h: re.sub(r"[^a-z0-9]+", "_", h.lower()).strip("_")
BAN = re.compile(r"fantasy|odds|price|spread|ticket|bet", re.I)
out = {}
for r in csv.DictReader(open(os.path.join(ROOT, "RECEIPTS.csv"))):
    if r["http_status"] != "200" or "StartPeriod=1&EndPeriod=14" not in r["url"] or "boxscoretraditionalv2" not in r["url"]: continue
    d = json.loads(gzip.open(os.path.join(ROOT, r["raw_path"])).read())
    for rs in d["resultSets"]:
        if rs["name"] not in ("PlayerStats", "TeamStats"): continue
        keep = [i for i, h in enumerate(rs["headers"]) if not BAN.search(h)]
        hdr = [sn(rs["headers"][i]) for i in keep] + ["source_file", "source_url", "retrieved_at", "source_type"]
        out.setdefault(rs["name"], (hdr, []))[1].extend([[row[i] for i in keep] + [os.path.basename(r["raw_path"]), r["url"], r["retrieved_at"], "original"] for row in rs["rowSet"]])
for k, name in (("PlayerStats", "gleague_recheck_player_box"), ("TeamStats", "gleague_recheck_team_box")):
    hdr, rows = out[k]
    with open(os.path.join(DATA, name + ".csv"), "w", newline="") as f: w = csv.writer(f); w.writerow(hdr); w.writerows(rows)
    print(name, len(rows))
pts = collections.defaultdict(int); tp = {}
hp = out["PlayerStats"][0]; ht = out["TeamStats"][0]
for row in out["PlayerStats"][1]: pts[(row[hp.index("game_id")], row[hp.index("team_id")])] += row[hp.index("pts")] or 0
for row in out["TeamStats"][1]: tp[(row[ht.index("game_id")], row[ht.index("team_id")])] = row[ht.index("pts")]
print("player pts sum == team pts:", sum(1 for k in tp if pts[k] == tp[k]), "/", len(tp))
