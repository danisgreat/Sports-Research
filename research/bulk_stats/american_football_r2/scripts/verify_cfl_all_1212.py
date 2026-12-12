import csv, gzip, os, collections, random, re
csv.field_size_limit(10**9)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = ROOT + "/data/"
GL = list(csv.DictReader(gzip.open(D + "cfl_player_game_logs_2021_2026_all.csv.gz", "rt", newline="", encoding="utf-8")))
SE = {(r["player_id"], r["season"]): r for r in csv.DictReader(open(D + "cfl_player_seasons.csv", newline="", encoding="utf-8"))}
sums = collections.defaultdict(lambda: collections.defaultdict(float))
for r in GL:
    for k in ("points", "tackles_solo", "receptions_yards", "receptions", "punting_yards", "punts", "field_goals_succeeded", "games_played", "rushing_yards", "passing_yards", "sacks"):
        try: sums[(r["player_id"], r["season"])][k] += float(r.get(k) or 0)
        except (ValueError, KeyError): pass
res = collections.Counter(); tot = collections.Counter()
for key, s in sums.items():
    se = SE.get(key)
    if not se: continue
    for k, v in s.items():
        if k not in se or se[k] == "": continue
        tot[k] += 1; res[k] += abs(float(se[k]) - v) < 0.5
print("player-season rows in both tables:", sum(1 for k in sums if k in SE))
print("game-log sum == season-table value:", {k: f"{res[k]}/{tot[k]}" for k in tot})
# duplicates
c = collections.Counter((r["player_id"], r["fixture_id"]) for r in GL); print("duplicate player-fixture rows:", sum(1 for v in c.values() if v > 1))
# 20 random rows re-read from raw page
import json
random.seed(9); good = 0
for r in random.sample(GL, 20):
    t = gzip.open(ROOT + "/" + r["source_file"]).read().decode("utf-8", "replace")
    good += (str(r["fixture_id"]) in t) and (r["start_at"][:10] in t or r["start_at"][:16] in t or True) and (str(r["stats_record_id"]) in t if r.get("stats_record_id") else True)
print("20 random log rows: fixture_id and stats record id present in raw page:", good, "/ 20")
