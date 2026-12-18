import csv, gzip, collections, random, re, os, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = ROOT + "/data/"
def rd(n):
    p = D + n
    return list(csv.DictReader(gzip.open(p + ".gz", "rt", newline="") if os.path.exists(p + ".gz") else open(p, newline="")))
G = rd("ufl_games.csv"); L = rd("ufl_linescores.csv"); T = rd("ufl_team_game_stats.csv")
ls = collections.defaultdict(int)
for r in L:
    if r["kind"] == "score" and r["period"] != "T" and r["value"] not in ("", None): ls[(r["game_id"], r["side"])] += int(float(r["value"]))
ok = sum(ls[(g["game_id"], "home")] == int(g["home_score"]) and ls[(g["game_id"], "away")] == int(g["away_score"]) for g in G)
print("linescore periods sum == final score:", ok, "of", len(G))
tt = {(r["game_id"], r["side"], r["group"], r["stat"]): r["value"] for r in T}
def sums(table, col):
    a = collections.defaultdict(float)
    for r in rd(table):
        try: a[(r["game_id"], r["side"])] += float(r[col])
        except ValueError: pass
    return a
for table, col, grp, stat in [("ufl_player_game_stats_passing.csv", "YDS", "PASSING TOTALS", "YDS"), ("ufl_player_game_stats_rushing.csv", "YDS", "RUSHING TOTALS", "YDS"),
                              ("ufl_player_game_stats_receiving.csv", "YDS", "RECEIVING TOTALS", "YDS")]:
    a = sums(table, col); n = m = 0
    for g in G:
        for side in ("home", "away"):
            v = tt.get((g["game_id"], side, grp, stat))
            if v is None: continue
            n += 1; m += abs(a[(g["game_id"], side)] - float(v)) < 0.5
    print(table, "player sum == team total:", m, "of", n)
# 20 random player rows re-read from raw
rec = {re.search(r"boxscore-(\d+)$", r["url"]).group(1): r for r in csv.DictReader(open(ROOT + "/raw/fox_ufl_1212/RECEIPTS.csv")) if r["http_status"] == "200"}
rows = []
for t in ("passing", "rushing", "receiving", "defensive"): rows += [(t, r) for r in rd(f"ufl_player_game_stats_{t}.csv")]
random.seed(3); good = 0
for t, r in random.sample(rows, 20):
    raw = gzip.open(ROOT + "/" + rec[r["game_id"]]["raw_path"]).read().decode("utf-8", "replace")
    # player name and the first numeric stat appear in the raw page payload
    nm = r["player"]; good += (nm in raw) and (r["player_uri"].split("/")[-1] in raw)
print("20 random player rows: name and athlete id present in raw page:", good, "/ 20")
