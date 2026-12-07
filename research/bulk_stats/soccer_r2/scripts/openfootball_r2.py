"""Results for Eredivisie, Primeira Liga, Brasileiro Serie A, EFL Championship, A-League Men from openfootball
Football.TXT (public domain) + Ligue 1 2025-26 goal scorers. Usage: openfootball_r2.py DIR"""
import csv, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchlib import Fetcher
from oflib import parse_txt, gid, slug
D = sys.argv[1]
F = Fetcher(D)
R = "https://raw.githubusercontent.com/openfootball"
W = ["2021-22", "2022-23", "2023-24", "2024-25", "2025-26", "2026-27"]
C = ["2021", "2022", "2023", "2024", "2025", "2026"]
SRC = [("NED-ED", "Eredivisie", W, "europe/master/netherlands/{s}_nl1.txt"),
       ("POR-PL", "Primeira Liga", W, "europe/master/portugal/{s}_pt1.txt"),
       ("BRA-SA", "Brasileiro Serie A", C, "south-america/master/brazil/{s}_br1.txt"),
       ("ENG-CH", "EFL Championship", W, "england/master/{s}/2-championship.txt"),
       ("AUS-AL", "A-League Men", W, "world/master/pacific/australia/{s}_au1.txt"),
       ("FRA-L1", "Ligue 1", W, "europe/master/france/{s}_fr1.txt")]
GF = ["competition", "competition_code", "season", "game_id", "round", "date", "kickoff_local_as_written", "home_team", "away_team",
      "home_ft", "away_ft", "home_ht", "away_ht", "home_90", "away_90", "extra_time", "home_pens", "away_pens", "status", "note",
      "source_title", "source_url"]
GOF = ["competition", "competition_code", "season", "game_id", "team", "side", "player", "minute", "added_time", "penalty", "own_goal",
       "source_url"]
games, goals, files, l1 = [], [], [], []
for code, comp, seasons, path in SRC:
    for s in seasons:
        url = f"{R}/{path.format(s=s)}"
        st, body = F.get(url, "openfootball/" + path.format(s=s).replace("/master/", "/"))
        files.append((code, s, url, st))
        if st != 200:
            continue
        g, go = parse_txt(body.decode("utf-8"), code, comp, s, url)
        if code == "FRA-L1":          # round one has Ligue 1 results (football.json); here only the txt for goals/cross-check
            l1.append((s, g, go)); continue
        games += g; goals += go
games = [g for g in games if g["date"] and g["date"] <= "2026-12-05"]
for g in games:
    if g["status"] in ("no_result", ""):
        g["status"] = "no_result_in_source"
seen = {}
for g in games:
    k = g["game_id"]; seen[k] = seen.get(k, 0) + 1
    if seen[k] > 1: g["game_id"] = f"{k}-{seen[k]}"
os.makedirs(os.path.join(D, "data"), exist_ok=True)
with open(os.path.join(D, "data", "games_openfootball_r2.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=GF, extrasaction="ignore"); w.writeheader(); w.writerows(games)
# Ligue 1: map txt games onto round-one game ids (football.json) by date + score + name overlap, then keep goals
R1 = os.path.join(os.path.dirname(D.rstrip("/")), "soccer", "data", "games.csv")
r1 = [r for r in csv.DictReader(open(R1, encoding="utf-8")) if r["competition_code"] == "FRA-L1"]
def toks(t): return set(x for x in slug(t).split("-") if len(x) > 2 and x not in ("fc", "sco", "club", "racing", "stade", "olympique", "de", "ac", "as"))
idx = {}
for r in r1: idx.setdefault((r["season"], r["date"]), []).append(r)
xcheck = []; l1goals = []
for s, g, go in l1:
    gm = {}
    for x in g:
        cands = idx.get((s, x["date"]), [])
        best = [r for r in cands if (toks(r["home_team"]) & toks(x["home_team"]) or toks(r["away_team"]) & toks(x["away_team"]))]
        if len(best) != 1:
            best = [r for r in cands if r["home_ft"] == x["home_ft"] and r["away_ft"] == x["away_ft"] and x["home_ft"] != ""]
        if len(best) == 1:
            r = best[0]; gm[x["game_id"]] = r
            if x["home_ft"] != "" and r["home_ft"] != "":
                xcheck.append(dict(season=s, round1_game_id=r["game_id"], txt_home=x["home_team"], txt_away=x["away_team"],
                                   json_home=r["home_team"], json_away=r["away_team"],
                                   agree=int((x["home_ft"], x["away_ft"], x["home_ht"], x["away_ht"]) == (r["home_ft"], r["away_ft"], r["home_ht"], r["away_ht"]))))
    for q in go:
        r = gm.get(q["game_id"])
        q = dict(q); q["source_game_id_txt"] = q["game_id"]
        q["game_id"] = r["game_id"] if r else ""
        q["team"] = (r["home_team"] if q["side"] == "home" else r["away_team"] if q["side"] == "away" else "") if r else q["team"]
        l1goals.append(q)
goals += l1goals
with open(os.path.join(D, "data", "goals_openfootball_r2.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=GOF + ["source_game_id_txt"], extrasaction="ignore"); w.writeheader(); w.writerows(goals)
with open(os.path.join(D, "data", "_xcheck_ligue1_txt_vs_json.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(xcheck[0])); w.writeheader(); w.writerows(xcheck)
with open(os.path.join(D, "data", "_results_files_openfootball.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["competition_code", "season", "url", "http_status"]); w.writerows(files)
from collections import Counter
print(Counter((g["competition_code"], g["season"], g["status"]) for g in games))
print("goals", len(goals), "ligue1 goals", len(l1goals), "unmapped", sum(1 for q in l1goals if not q["game_id"]))
print("L1 xcheck", len(xcheck), "agree", sum(x["agree"] for x in xcheck))
