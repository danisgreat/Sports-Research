import html, csv, gzip, os, random, re, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = ROOT + "/data/"
G = list(csv.DictReader(open(D + "xleague_games.csv", encoding="utf-8"))); S = list(csv.DictReader(open(D + "xleague_scoring_plays.csv", encoding="utf-8")))
by = collections.defaultdict(list)
for s in S: by[s["game_id"]].append(s)
ok = n = 0
for g in G:
    pts = collections.Counter()
    for s in by[g["game_id"]]:
        pts[s["team_id"]] += int(s["points"] or 0)
        if s["extra_point_made"] in ("True", "true", "TRUE"):
            pts[s["team_id"]] += 2 if "2pt" in s["extra_point_type"] else 1
    n += 1; ok += pts[g["home_team_id"]] == int(g["home_score_last_scoring_play"] or -1) and pts[g["visitor_team_id"]] == int(g["visitor_score_last_scoring_play"] or -1)
print("sum of scoring-play points (TD/FG/PAT/2pt/safety) == final running score:", ok, "of", n)
rec = {r["url"]: r for r in csv.DictReader(open(ROOT + "/raw/xleague_1212/RECEIPTS.csv"))}
# list page scores
lp = gzip.open(ROOT + "/" + rec["https://www.xleague.jp/score"]["raw_path"]).read().decode("utf-8", "replace")
random.seed(5); good = 0
smp = random.sample(S, 20)
for s in smp:
    t = gzip.open(ROOT + "/" + rec[s["source_url"]]["raw_path"]).read().decode("utf-8", "replace")
    import json as _j
    good += _j.dumps(s["description"], ensure_ascii=False)[1:-1] in html.unescape(t)
print("20 random scoring plays: description found verbatim in raw page:", good, "/ 20")
