import csv, zipfile, json, random, sys, collections
root, newzip = sys.argv[1:3]
D = root + "/data_gap_1212/delta_20261212/data/"
rd = lambda n: list(csv.DictReader(open(D + n)))
inn = rd("innings.csv"); bat = rd("player_match_batting.csv"); bowl = rd("player_match_bowling.csv"); m = rd("matches.csv")
bs = collections.defaultdict(int); ws = collections.defaultdict(int)
for r in bat: bs[(r["match_id"], r["innings"])] += int(r["runs"])
bad = 0
for r in inn:
    k = (r["match_id"], r["innings"])
    if bs[k] + int(r["extras"]) != int(r["runs"]): bad += 1; print("bat mismatch", k, bs[k], r["extras"], r["runs"])
print("innings", len(inn), "batting+extras != total:", bad)
# bowler runs conceded vs total - byes - legbyes - penalty
bc = collections.defaultdict(int)
for r in bowl: bc[(r["match_id"], r["innings"])] += int(r["runs_conceded"])
bad2 = 0
for r in inn:
    k = (r["match_id"], r["innings"]); exp = int(r["runs"]) - int(r["byes"] or 0) - int(r["legbyes"] or 0) - int(r["penalty"] or 0)
    if bc[k] != exp: bad2 += 1; print("bowl mismatch", k, bc[k], exp)
print("bowler runs != total-byes-legbyes-penalty:", bad2)
# 20 random player-innings batting rows vs raw
z = zipfile.ZipFile(newzip); random.seed(12); ok = 0; sample = random.sample(bat, 20)
for r in sample:
    d = json.loads(z.read(r["match_id"] + ".json")); inning = d["innings"][int(r["innings"]) - 1]
    runs = balls = 0
    for ov in inning["overs"]:
        for dl in ov["deliveries"]:
            if dl["batter"] == r["player"]:
                runs += dl["runs"]["batter"]
                if "wides" not in dl.get("extras", {}): balls += 1
    if runs == int(r["runs"]) and balls == int(r["balls"]): ok += 1
    else: print("raw mismatch", r["match_id"], r["player"], runs, balls, r["runs"], r["balls"])
print("random batting rows vs raw JSON:", ok, "/ 20")
print("latest match date", max(x["start_date"] for x in m))
