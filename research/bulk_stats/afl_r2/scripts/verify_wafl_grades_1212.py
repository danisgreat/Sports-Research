import csv, gzip, os, random, collections, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = ROOT + "/data/"
P = list(csv.DictReader(gzip.open(D + "wafl2026_grades_player_stats.csv.gz", "rt", newline="")))
T = list(csv.DictReader(open(D + "wafl2026_grades_team_totals.csv", newline="")))
M = list(csv.DictReader(open(D + "wafl2026_grades_matches.csv", newline="")))
print("max match date:", max(m["start_datetime"][:10] for m in M), " matches:", len(M))
a = collections.defaultdict(collections.Counter)
for p in P:
    for k in ("kicks", "handballs", "disposals", "marks", "tackles", "goals", "behinds"):
        try: a[(p["match_id"], p["side"])][k] += int(float(p[k] or 0))
        except ValueError: pass
res = collections.Counter(); n = 0
for t in T:
    n += 1
    for k in ("kicks", "handballs", "disposals", "marks", "tackles", "goals", "behinds"):
        try: res[k] += a[(t["match_id"], t["side"])][k] == int(float(t[k]))
        except ValueError: pass
print("player sums == team totals, of", n, "team rows:", dict(res))
random.seed(11); good = 0
for p in random.sample(P, 20):
    raw = gzip.open(ROOT + "/" + p["source_file"]).read().decode("utf-8", "replace")
    good += (p["player_id"] in raw) and (p["stat_row_id"] in raw)
print("20 random player rows: player_id and stat_row_id present in raw page:", good, "/ 20")
