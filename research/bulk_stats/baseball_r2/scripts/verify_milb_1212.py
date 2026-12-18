import csv, gzip, glob, json, os, random, collections, re
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2"
os.chdir(B); random.seed(1212)
def tbl(n):
    out = []
    for p in sorted(glob.glob(f"data/{n}_part*.csv.gz")): out += list(csv.DictReader(gzip.open(p, "rt", newline="", encoding="utf-8")))
    return out
bat, pit, games = tbl("milb_player_game_batting"), tbl("milb_player_game_pitching"), tbl("milb_games")
G = {}
for g in games:
    if g["status"] == "Final": G[g["game_pk"]] = g
agg = collections.defaultdict(lambda: [0, 0])
for r in bat: a = agg[(r["game_pk"], r["side"])]; a[0] += int(r["runs"] or 0); a[1] += int(r["hits"] or 0)
n = bad = 0
for (pk, side), a in agg.items():
    g = G.get(pk)
    if not g or g["away_score"] == "": continue
    n += 1; bad += a != [int(g[side + "_score"]), int(g[side + "_hits"] or 0)]
print(f"milb batting rows: sum(runs), sum(hits) == final score and linescore hits: {n-bad}/{n} team-games")
pa = collections.defaultdict(lambda: [0, 0])
for r in pit: a = pa[(r["game_pk"], r["side"])]; a[0] += int(r["runs"] or 0); a[1] += int(r["strikeOuts"] or 0)
ba = collections.defaultdict(int)
for r in bat: ba[(r["game_pk"], r["side"])] += int(r["strikeOuts"] or 0)
n = bad = 0
for (pk, side), a in pa.items():
    opp = "home" if side == "away" else "away"
    if (pk, opp) in agg: n += 1; bad += (a[0], a[1]) != (agg[(pk, opp)][0], ba[(pk, opp)])
print(f"milb pitching runs/SO allowed == opposing batting runs/SO: {n-bad}/{n} team-games")
ok = 0
for r in random.sample(bat, 20):
    d = json.loads(gzip.open(f"raw/milb_1212/statsapi.mlb.com_api_v1.1_game_{r['game_pk']}_feed_live.clean.gz" if os.path.exists(f"raw/milb_1212/statsapi.mlb.com_api_v1.1_game_{r['game_pk']}_feed_live.clean.gz") else f"raw/milb_1212/statsapi.mlb.com_api_v1.1_game_{r['game_pk']}_feed_live.gz").read())
    p = d["liveData"]["boxscore"]["teams"][r["side"]]["players"].get("ID" + r["player_id"])
    b = p["stats"]["batting"]
    if p and all(str(b.get(k, "")) == r[k] for k in ("atBats", "hits", "runs", "rbi", "strikeOuts", "baseOnBalls")): ok += 1
print(f"milb batting rows re-read from raw feed json: {ok}/20")
ok = 0
for r in random.sample(pit, 20):
    f = f"raw/milb_1212/statsapi.mlb.com_api_v1.1_game_{r['game_pk']}_feed_live"; f = f + (".clean.gz" if os.path.exists(f + ".clean.gz") else ".gz")
    d = json.loads(gzip.open(f).read()); p = d["liveData"]["boxscore"]["teams"][r["side"]]["players"].get("ID" + r["player_id"]); b = p["stats"]["pitching"]
    if all(str(b.get(k, "")) == r[k] for k in ("inningsPitched", "hits", "earnedRuns", "strikeOuts", "baseOnBalls")): ok += 1
print(f"milb pitching rows re-read from raw feed json: {ok}/20")
c = collections.Counter((g["sport_id"], g["season"]) for g in G.values()); print("final games listed by (sport, season) (first 10):", c.most_common(10))
