"""Consistency check of statsbomb_x1212 tables: per match, goals + own goals (player_match) vs match score. Writes data/_statsbomb_x1212_checks.csv"""
import csv, gzip, io, collections
D = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/soccer_r2/data/"
m = list(csv.DictReader(open(D + "statsbomb_x1212_matches.csv")))
pm = list(csv.DictReader(io.TextIOWrapper(gzip.open(D + "statsbomb_x1212_player_match.csv.gz"), encoding="utf-8")))
g = collections.Counter(); og = collections.Counter(); teams = collections.defaultdict(set); ns = collections.Counter()
for x in pm:
    g[(x["match_id"], x["team"])] += int(x["goals"]); og[(x["match_id"], x["team"])] += int(x["own_goals"]); teams[x["match_id"]].add(x["team"]); ns[x["match_id"]] += int(x["starter"] or 0)
res = collections.defaultdict(lambda: collections.Counter())
for x in m:
    i = x["match_id"]; h, a = x["home_team"], x["away_team"]; c = res[x["competition_name"] + " " + x["season_name"]]; c["matches"] += 1
    tot = sum(g[(i, k)] + og[(i, k)] for k in teams[i]); c["total_goals_equal_score_sum"] += int(tot == int(x["home_score"]) + int(x["away_score"]))
    if set(teams[i]) == {h, a}:
        c["team_names_equal"] += 1; c["home_away_goals_equal_score"] += int((g[(i, h)] + og[(i, a)], g[(i, a)] + og[(i, h)]) == (int(x["home_score"]), int(x["away_score"])))
    c["22_starters"] += int(ns[i] == 22)
with open(D + "_statsbomb_x1212_checks.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["competition_season", "matches", "total_goals_equal_score_sum", "team_names_equal_match_vs_lineup", "home_away_goals_equal_score(where names equal)", "exactly_22_starters"])
    for k, c in sorted(res.items()): w.writerow([k, c["matches"], c["total_goals_equal_score_sum"], c["team_names_equal"], c["home_away_goals_equal_score"], c["22_starters"]])
    t = collections.Counter();
    for c in res.values(): t.update(c)
    w.writerow(["ALL", t["matches"], t["total_goals_equal_score_sum"], t["team_names_equal"], t["home_away_goals_equal_score"], t["22_starters"]])
print(open(D + "_statsbomb_x1212_checks.csv").read())
