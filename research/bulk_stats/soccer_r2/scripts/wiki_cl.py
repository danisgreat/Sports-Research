"""Champions League matches from Wikipedia footballboxes: cross-check with openfootball (round one), add 2026-27 league
phase, goals (scorer, minute), venue, attendance, referee. Usage: wiki_cl.py DIR"""
import csv, os, sys
from collections import defaultdict, Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from namemap import build
D = sys.argv[1]
R1 = os.path.join(os.path.dirname(D.rstrip("/")), "soccer", "data", "games.csv")
of = [r for r in csv.DictReader(open(R1, encoding="utf-8")) if r["competition_code"] == "UEFA-CL"]
fb = [r for r in csv.DictReader(open(os.path.join(D, "data", "wiki_footballbox_matches.csv"), encoding="utf-8")) if r["competition_code"] == "UEFA-CL"]
goals = [r for r in csv.DictReader(open(os.path.join(D, "data", "wiki_footballbox_goals.csv"), encoding="utf-8")) if r["competition_code"] == "UEFA-CL"]
# drop duplicate boxes (same date/home/away on two pages)
seen, uniq = set(), []
for r in fb:
    k = (r["date"], r["home_team"], r["away_team"])
    if k in seen: continue
    seen.add(k); uniq.append(r)
fb = [r for r in uniq if r["date"] and r["date"] <= "2026-12-09"]
known, maps, out, xc = {}, [], [], []
for season in sorted({r["season"] for r in fb}):
    src = [r for r in fb if r["season"] == season]
    ofl = [r for r in of if r["season"] == season]
    # 90-minute score in openfootball is home_90; compare FT as written by both (a.e.t. included)
    m = build([(r["home_team"], r["away_team"], r["home_score"], r["away_score"], r["date"]) for r in src],
              [(r["home_team"], r["away_team"], r["home_ft"], r["away_ft"], r["date"]) for r in ofl]) if ofl else {}
    teams = sorted({r["home_team"] for r in src} | {r["away_team"] for r in src})
    mp = {}
    for t in teams:
        e = m.get(t)
        if e and e["verified"]:
            mp[t] = e["openfootball_team"]; known[t] = (mp[t], season); how = "verified_this_season"
        elif t in known:
            mp[t] = known[t][0]; how = "same_name_verified_in_" + known[t][1]
        else:
            how = "unverified (proposed: %s)" % (e["proposed"] if e else "")
        maps.append(dict(competition_code="UEFA-CL", season=season, source="en.wikipedia.org", source_team=t, openfootball_team=mp.get(t, ""),
                         shared_games=e["shared"] if e else 0, agreeing_games=e["agree"] if e else 0, how=how))
    idx = defaultdict(list)
    for r in ofl: idx[(r["home_team"], r["away_team"], r["date"])].append(r)
    ag = dis = new = 0
    for r in src:
        o = idx.get((mp.get(r["home_team"], ""), mp.get(r["away_team"], ""), r["date"]), [])
        o = o[0] if len(o) == 1 else None
        st = "no_openfootball_game"
        if o is not None and o["home_ft"] != "" and r["home_score"] != "":
            same = (o["home_ft"], o["away_ft"]) == (r["home_score"], r["away_score"]); ag += same; dis += (not same)
            st = "agrees" if same else "DISAGREES"
        elif r["home_score"] != "":
            new += 1
        out.append(dict(r, openfootball_game_id=o["game_id"] if o is not None else "", home_team_openfootball=mp.get(r["home_team"], ""),
                        away_team_openfootball=mp.get(r["away_team"], ""), compare_with_openfootball=st))
    xc.append(dict(competition_code="UEFA-CL", season=season, wiki_matches=len(src), played=sum(1 for r in src if r["home_score"] != ""),
                   agree=ag, disagree=dis, new_results=new))
def wr(name, rows):
    with open(os.path.join(D, "data", name), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
wr("wiki_cl_matches.csv", out); wr("_team_map_wikipedia_cl.csv", maps); wr("_xcheck_wikipedia_cl.csv", xc)
for x in xc: print(x)
print(Counter(m["how"].split(" ")[0] for m in maps))
for r in out:
    if r["compare_with_openfootball"] == "DISAGREES": print(r["date"], r["home_team"], r["away_team"], r["score_as_written"])
