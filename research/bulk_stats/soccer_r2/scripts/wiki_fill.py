"""Cross-check Wikipedia results matrices against openfootball and fill results openfootball lacks (2026-27 after Sept,
Brasileiro 2026 after Sept, A-League 2025-26/2026-27). Usage: wiki_fill.py DIR"""
import csv, os, sys
from collections import defaultdict, Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from namemap import build
D = sys.argv[1]
R1 = os.path.join(os.path.dirname(D.rstrip("/")), "soccer", "data", "games.csv")
of = list(csv.DictReader(open(R1, encoding="utf-8"))) + list(csv.DictReader(open(os.path.join(D, "data", "games_openfootball_r2.csv"), encoding="utf-8")))
ofg = defaultdict(list)
for r in of:
    ofg[(r["competition_code"], r["season"])].append(r)
mat = list(csv.DictReader(open(os.path.join(D, "data", "wiki_results_matrix.csv"), encoding="utf-8")))
wg = defaultdict(list)
for r in mat:
    wg[(r["competition_code"], r["season"])].append(r)
maprows, fill, xc = [], [], []
known = defaultdict(dict)   # competition -> wiki name -> (of name, season verified)
for key in sorted(wg, key=lambda k: (k[0], k[1] == "2026-27" or k[1] == "2026", k[1])):
    code, season = key
    src = [(r["home_team"], r["away_team"], r["home_score"], r["away_score"]) for r in wg[key]]
    ofl = [(r["home_team"], r["away_team"], r["home_ft"], r["away_ft"]) for r in ofg.get(key, [])]
    m = build(src, ofl) if ofl else {}
    teams = sorted({g[0] for g in src} | {g[1] for g in src})
    for t in teams:
        e = m.get(t)
        if e and e["verified"]:
            known[code][t] = (e["openfootball_team"], season)
            maprows.append(dict(competition_code=code, season=season, source="en.wikipedia.org", source_team=t,
                                openfootball_team=e["openfootball_team"], shared_games=e["shared"], agreeing_games=e["agree"], how="verified_this_season"))
        elif t in known[code]:
            maprows.append(dict(competition_code=code, season=season, source="en.wikipedia.org", source_team=t,
                                openfootball_team=known[code][t][0], shared_games=e["shared"] if e else 0, agreeing_games=e["agree"] if e else 0,
                                how="same_name_verified_in_" + known[code][t][1]))
        else:
            maprows.append(dict(competition_code=code, season=season, source="en.wikipedia.org", source_team=t, openfootball_team="",
                                shared_games=e["shared"] if e else 0, agreeing_games=e["agree"] if e else 0,
                                how="unverified (proposed: %s)" % (e["proposed"] if e else "")))
    mp = {r["source_team"]: r["openfootball_team"] for r in maprows if r["competition_code"] == code and r["season"] == season and r["openfootball_team"]}
    fx = defaultdict(list)
    for r in ofg.get(key, []):
        fx[(r["home_team"], r["away_team"])].append(r)
    for v in fx.values():
        v.sort(key=lambda r: r["date"])
    agree = disagree = filled = 0
    byp = defaultdict(list)
    for r in wg[key]:
        byp[(mp.get(r["home_team"], ""), mp.get(r["away_team"], ""))].append(r)
    for (oh, oa), legs in byp.items():
        lst = list(fx.get((oh, oa), [])) if oh and oa else []
        pairs = []
        for r in list(legs):          # same score first (legs need not be listed in date order)
            f = next((f for f in lst if f["home_ft"] != "" and (f["home_ft"], f["away_ft"]) == (r["home_score"], r["away_score"])), None)
            if f is not None:
                lst.remove(f); legs.remove(r); pairs.append((r, f))
        for r in legs:
            f = lst.pop(0) if lst else None
            pairs.append((r, f))
        for r, f in pairs:
            if f is not None and f["home_ft"] != "":
                same = (f["home_ft"], f["away_ft"]) == (r["home_score"], r["away_score"])
                agree += same; disagree += (not same); status = "agrees" if same else "DISAGREES"
            elif f is not None:
                status = "fills_gap"; filled += 1
            else:
                status = "no_openfootball_fixture"; filled += 1
            fill.append(dict(competition_code=code, season=season, openfootball_game_id=f["game_id"] if f is not None else "",
                             date_of_openfootball_fixture=f["date"] if f is not None else "", home_team_wikipedia=r["home_team"],
                             away_team_wikipedia=r["away_team"], home_team_openfootball=oh, away_team_openfootball=oa, leg=r["leg"],
                             home_ft=r["home_score"], away_ft=r["away_score"],
                             openfootball_ft=(f["home_ft"] + "-" + f["away_ft"]) if f is not None and f["home_ft"] != "" else "",
                             compare_with_openfootball=status, source_url=r["source_url"]))
    xc.append(dict(competition_code=code, season=season, wiki_results=len(wg[key]), agree=agree, disagree=disagree, new_results=filled))
def wr(name, rows):
    with open(os.path.join(D, "data", name), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
wr("wiki_results.csv", fill); wr("_team_map_wikipedia.csv", maprows); wr("_xcheck_wikipedia_vs_openfootball.csv", xc)
for x in xc: print(x)
print(Counter(r["how"].split(" ")[0] for r in maprows))
for r in maprows:
    if not r["openfootball_team"]: print("UNMAPPED", r)
