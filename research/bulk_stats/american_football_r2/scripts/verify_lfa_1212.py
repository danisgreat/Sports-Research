import csv, random, gzip, json, os, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = ROOT + "/data/"
G = list(csv.DictReader(open(D + "lfa_games.csv"))); P = list(csv.DictReader(open(D + "lfa_player_game_stats.csv"))); T = list(csv.DictReader(open(D + "lfa_team_game_stats.csv")))
gt = {(t["game_id"], t["side"]): t for t in T}
ok = bad = 0
for g in G:
    for side in ("home", "away"):
        if int(gt[(g["game_id"], side)]["points"]) == int(g[side + "_score"]): ok += 1
        else: bad += 1
print("team points == game score:", ok, "of", ok + bad)
agg = collections.defaultdict(lambda: collections.Counter())
for p in P:
    tid = p["team_id"]
    for k in ("passing_yards", "rushing_yards", "passing_att", "rushing_att"):
        agg[(p["game_id"], tid)][k] += int(float(p[k] or 0))
res = collections.Counter()
for g in G:
    for side in ("home", "away"):
        tid = g[side + "_team_id"]; t = gt[(g["game_id"], side)]; a = agg[(g["game_id"], tid)]
        res["passing_yards"] += int(a["passing_yards"]) == int(t["passing_yards"]); res["rushing_yards"] += int(a["rushing_yards"]) == int(t["rushing_yards"])
        res["pass_attempts"] += int(a["passing_att"]) == int(t["pass_attempts"]); res["rush_attempts"] += int(a["rushing_att"]) == int(t["rush_attempts"])
print("player sums == team stats (of", 2 * len(G), "team-games):", dict(res))
# 20 random player rows re-read from raw
rec = {r["url"]: r for r in csv.DictReader(open(ROOT + "/raw/lfa_1212/RECEIPTS.csv"))}
random.seed(7); n = 0
for p in random.sample(P, 20):
    raw = json.loads(gzip.open(ROOT + "/" + rec[p["source_url"]]["raw_path"]).read())
    m = [x for x in raw if x["stat_id"] == p["stat_id"]][0]
    if all(("" if m[k] is None else str(m[k])) == p[k] for k in m if k in p and not k.startswith("_")): n += 1
print("20 random player rows re-read from raw:", n, "/ 20")
