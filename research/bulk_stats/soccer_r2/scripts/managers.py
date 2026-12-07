"""Derive the manager of each team for each openfootball game from Wikipedia season pages (personnel table = manager at the
time of the page; managerial-changes table = dated departures and appointments). Usage: managers.py DIR"""
import csv, os, re, sys
from collections import defaultdict, Counter
from datetime import date, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from namemap import propose
D = sys.argv[1]
R1 = os.path.join(os.path.dirname(D.rstrip("/")), "soccer", "data", "games.csv")
games = [r for r in csv.DictReader(open(R1, encoding="utf-8")) if r["competition_code"] != "UEFA-CL"] + \
        list(csv.DictReader(open(os.path.join(D, "data", "games_openfootball_r2.csv"), encoding="utf-8")))
tmap = defaultdict(dict)    # (code, season) -> wiki matrix name -> openfootball name
for r in csv.DictReader(open(os.path.join(D, "data", "_team_map_wikipedia.csv"), encoding="utf-8")):
    if r["openfootball_team"]: tmap[(r["competition_code"], r["season"])][r["source_team"]] = r["openfootball_team"]
pers = defaultdict(list); chg = defaultdict(list)
for r in csv.DictReader(open(os.path.join(D, "data", "wiki_managers_season.csv"), encoding="utf-8")): pers[(r["competition_code"], r["season"])].append(r)
for r in csv.DictReader(open(os.path.join(D, "data", "wiki_managerial_changes.csv"), encoding="utf-8")): chg[(r["competition_code"], r["season"])].append(r)
MON = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"], 1)}
def pdate(s):
    s = re.sub(r"\[.*?\]|\(.*?\)", "", s or "").strip()
    m = re.search(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", s) or None
    if m and m.group(2).lower() in MON: return date(int(m.group(3)), MON[m.group(2).lower()], int(m.group(1)))
    m = re.search(r"([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})", s)
    if m and m.group(1).lower() in MON: return date(int(m.group(3)), MON[m.group(1).lower()], int(m.group(2)))
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m: return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return None
out, stat, tm_rows = [], Counter(), []
byk = defaultdict(list)
for g in games: byk[(g["competition_code"], g["season"])].append(g)
for key, gl in sorted(byk.items()):
    of_teams = sorted({g["home_team"] for g in gl} | {g["away_team"] for g in gl})
    mm = tmap.get(key, {})
    # personnel / change-table team names -> matrix names (similarity) -> openfootball names
    names = sorted({r["team"] for r in pers.get(key, [])} | {r["team"] for r in chg.get(key, [])})
    direct = {n: mm[n] for n in names if n in mm}
    rest = [n for n in names if n not in mm]
    prop = propose(rest, [t for t in mm.keys() if t not in direct]) if rest else {}
    nm = dict(direct); nm.update({n: mm[w] for n, w in prop.items() if w in mm})
    for n in names:
        tm_rows.append(dict(competition_code=key[0], season=key[1], wiki_table_team=n, openfootball_team=nm.get(n, ""),
                            how="same as results matrix" if n in direct else ("similar to matrix name " + prop.get(n, "")) if n in nm else "unmapped"))
    pm = {nm[r["team"]]: r for r in pers.get(key, []) if r["team"] in nm}
    ev = defaultdict(list)
    for r in chg.get(key, []):
        t = nm.get(r["team"])
        if not t: continue
        v, a = pdate(r["vacancy"]), pdate(r["appointed"])
        if v: ev[t].append((v, 0, "vacate", r["outgoing"], r))
        if a: ev[t].append((a, 1, "appoint", r["incoming"], r))
    for t in ev: ev[t].sort(key=lambda x: (x[0], x[1]))
    for g in gl:
        if not g["date"]: continue
        d = date.fromisoformat(g["date"])
        for side in ("home", "away"):
            t = g[side + "_team"]; e = ev.get(t, [])
            if e:
                state = e[0][3] if e[0][2] == "vacate" else (pm[t]["manager"] if t in pm else "")
                method = "changes_table"; src = e[0][4]["source_url"]
                for when, _, kind, who, r in e:
                    if when > d: break
                    state = who if kind == "appoint" else ""
                if state == "": method = "vacancy_between_departure_and_appointment"
            elif t in pm:
                state, method, src = pm[t]["manager"], "personnel_table_no_change_listed", pm[t]["source_url"]
            else:
                state, method, src = "", "no_wikipedia_entry", ""
            stat[(key[0], method)] += 1
            out.append(dict(competition_code=key[0], season=key[1], game_id=g["game_id"], date=g["date"], side=side, team_openfootball=t,
                            manager=re.sub(r"\s*\((caretaker|interim)\)", r" (\1)", state), method=method, source_url=src))
with open(os.path.join(D, "data", "managers_by_game_derived.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
with open(os.path.join(D, "data", "_team_map_wikipedia_manager_tables.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(tm_rows[0])); w.writeheader(); w.writerows(tm_rows)
print(len(out)); [print(k, v) for k, v in sorted(stat.items())]
print(Counter(r["how"].split(" ")[0] for r in tm_rows))
