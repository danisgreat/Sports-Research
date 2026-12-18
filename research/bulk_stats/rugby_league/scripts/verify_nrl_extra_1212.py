import csv, gzip, os, random, collections, json
csv.field_size_limit(10**9)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = ROOT + "/data/"
M = list(csv.DictReader(open(D + "nrlx_matches.csv", newline="", encoding="utf-8")))
P = list(csv.DictReader(open(D + "nrlx_player_match_stats.csv", newline="", encoding="utf-8")))
f = lambda x: float(x) if x not in ("", None) else 0.0
pts = collections.defaultdict(float)
for p in P: pts[(p["nrl_match_id"], p["side"])] += f(p["points"])
have = {p["nrl_match_id"] for p in P}
ok = n = 0; byc = collections.defaultdict(lambda: [0, 0])
for m in M:
    if m["nrl_match_id"] not in have: continue
    n += 1; e = pts[(m["nrl_match_id"], "home")] == f(m["home_score"]) and pts[(m["nrl_match_id"], "away")] == f(m["away_score"])
    ok += e; byc[m["competition"]][0] += e; byc[m["competition"]][1] += 1
print("sum of player points == final score:", ok, "of", n, "matches with player stats;", {k: f"{v[0]}/{v[1]}" for k, v in byc.items()})
bad = [(m["competition"], m["season"], m["nrl_match_id"], m["home_score"], m["away_score"], pts[(m["nrl_match_id"], "home")], pts[(m["nrl_match_id"], "away")]) for m in M if m["nrl_match_id"] in have and not (pts[(m["nrl_match_id"], "home")] == f(m["home_score"]) and pts[(m["nrl_match_id"], "away")] == f(m["away_score"]))]
print("mismatches (first 8):", bad[:8])
random.seed(21); good = 0
for p in random.sample(P, 20):
    d = json.loads(gzip.open(ROOT + "/" + p["source_file"]).read())
    pl = [x for t in ("homeTeam", "awayTeam") for x in d.get("stats", {}).get("players", {}).get(t, [])] if isinstance(d.get("stats", {}).get("players"), dict) else []
    txt = json.dumps(d)
    good += (str(p["player_id"]) in txt) and (str(p["nrl_match_id"]) in txt)
print("20 random player rows: player id and match id present in raw JSON:", good, "/ 20")
