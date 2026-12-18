#!/usr/bin/env python3
"""Cross-check nfl_player_game_stats_from_play_stats against Fox NFL box-score player lines (fox_r2/data/nfl). Offline."""
import csv, gzip, collections, os, re, random, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); FOX = os.path.join(R, "../fox_r2/data/nfl")
def rd(p):
    return csv.DictReader(gzip.open(p, "rt", newline="") if p.endswith(".gz") else open(p, newline=""))
ng = {r["game_id"]: r for r in rd(R + "/data/nfl_games.csv")}
key = {}
for g, r in ng.items():
    for nm in (r["home_team_name"], r["away_team_name"]): key[(r["date"], nm.upper())] = g
fg = {r["game_id"]: r for r in rd(FOX + "/games.csv")}
print("fox games cols", list(next(iter(fg.values())).keys())[:14])
from datetime import date
def dd(s): y,m,d=map(int,s.split("-")); return date(y,m,d).toordinal()
pair = collections.defaultdict(list)
for g, r in ng.items(): pair[(r["season"], r["home_team_name"].upper(), r["away_team_name"].upper())].append(g)
f2n = {}
for fid, r in fg.items():
    if r["is_final"] != "True" or r["date"] > "2026-12-09": continue
    c = [g for g in pair.get((r["season"], r["home_team"], r["away_team"]), []) if abs(dd(ng[g]["date"]) - dd(r["date"])) <= 1]
    if len(c) == 1: f2n[fid] = c[0]
print("fox final games", sum(1 for r in fg.values() if r["is_final"] == "True"), "matched to nfl game_id", len(f2n))
# derived per team-game and per player-game
D = rd(R + "/data/nfl_player_game_stats_from_play_stats.csv.gz")
dteam = collections.defaultdict(lambda: collections.defaultdict(float)); dplayer = {}
for r in D:
    for k, v in r.items():
        if v not in ("", None) and k not in ("game_id","season","week","season_type","date","team_abbr","team_id","gsis_player_id","player_name","jersey_number","source_type","stat_dictionary_url","play_stats_source","retrieved_at"):
            dteam[(r["game_id"], r["team_abbr"])][k] += float(v)
    dplayer[(r["game_id"], r["team_abbr"], r["player_name"])] = r
fox = collections.defaultdict(lambda: collections.defaultdict(float)); foxp = collections.defaultdict(dict)
def num(x):
    try: return float(x)
    except: return None
def add(fid, ab, name, d):
    for k, v in d.items():
        fox[(fid, ab)][k] += v
    foxp[(fid, ab)].setdefault(name, {}).update(d)
for fn, spec in {"passing": lambda r: {"passing_cmp": int(r["COM"].split("/")[0]), "passing_att": int(r["COM"].split("/")[1]), "passing_yds": num(r["YDS"]), "passing_tds": num(r["TD"]), "passing_int": num(r["INT"])},
                 "rushing": lambda r: {"rushing_att": num(r["ATT"]), "rushing_yds": num(r["YDS"]), "rushing_tds": num(r["TD"])},
                 "receiving": lambda r: {"receiving_rec": num(r["REC"]), "receiving_yds": num(r["YDS"]), "receiving_tds": num(r["TD"]), "receiving_tar": num(r["TGT"])},
                 "defensive": lambda r: {"defense_sk": num(r["SCK"]), "defense_int": num(r["INT"])},
                 "kicking": lambda r: {"kicking_fgm": int(r["FG"].split("/")[0]), "kicking_fga": int(r["FG"].split("/")[1]), "kicking_xpmade": int(r["XP"].split("/")[0]), "kicking_xpa": int(r["XP"].split("/")[1])},
                 "fumbles": lambda r: {"fumbles_tot": num(r["FUM"]), "fumbles_lost": num(r["LST"])}}.items():
    for r in rd(f"{FOX}/player_game_stats_{fn}.csv"):
        if r["game_id"] not in f2n or r["player"].upper().startswith("TOTAL"): continue
        try: d = spec(r)
        except Exception: continue
        if any(v is None for v in d.values()): continue
        add(r["game_id"], r["team_abbr"], r["player"], d)
# team abbreviation mapping fox->nfl via game
ab_fix = {}
def nflab(fid, fab):
    g = ng[f2n[fid]]; a, h = g["game_id"].split("_")[2:4]
    r = fg[fid]
    return a if fab == r["away_abbr"] else h
stats = list({k for v in fox.values() for k in v})
eq = collections.Counter(); tot = collections.Counter(); diff = collections.defaultdict(list)
for (fid, fab), d in fox.items():
    key = (f2n[fid], nflab(fid, fab)); dd_ = dteam.get(key, {})
    for k in stats:
        if k not in d: continue
        tot[k] += 1
        if abs(d[k] - dd_.get(k, 0)) < 1e-9: eq[k] += 1
        else: diff[k].append((fid, fab, d[k], dd_.get(k, 0)))
print("TEAM-GAME comparison (Fox player-line sums vs derived sums), team-games compared / equal")
for k in stats: print(f"  {k:16s} {tot[k]:5d} {eq[k]:5d}  ({100*eq[k]/max(1,tot[k]):.1f}%)  net diff {sum(b-a for _,_,a,b in diff[k]):+.0f}  e.g. {diff[k][:2]}")
# player level: match on last name + first initial inside team-game
def norm(n):
    n = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", "", n.lower().replace(".", ". ")).replace("'", "")
    p = n.replace(".", " ").split(); return (p[0][0] if p else "", p[-1] if p else "")
pl_tot = collections.Counter(); pl_eq = collections.Counter(); unmatched = 0
dp_idx = collections.defaultdict(dict)
for (gid, ab, nm), r in dplayer.items(): dp_idx[(gid, ab)].setdefault(norm(nm), r)
for (fid, fab), names in foxp.items():
    key = (f2n[fid], nflab(fid, fab))
    for nm, d in names.items():
        r = dp_idx[key].get(norm(nm))
        if r is None: unmatched += 1; continue
        for k, v in d.items():
            pl_tot[k] += 1
            if abs(v - float(r.get(k) or 0)) < 1e-9: pl_eq[k] += 1
print("PLAYER-GAME comparison (matched by team + first initial + last name), fox player lines unmatched:", unmatched)
for k in stats: print(f"  {k:16s} {pl_tot[k]:6d} {pl_eq[k]:6d} ({100*pl_eq[k]/max(1,pl_tot[k]):.1f}%)")
# 20 random player-game lines recomputed straight from the raw play-stat rows
random.seed(12)
P = collections.defaultdict(list)
for r in rd(R + "/data/nfl_play_player_stats.csv.gz"): P[(r["game_id"], r["gsis_player_id"], r["team_id"])].append(r)
import ast
sm = ast.parse(gzip.open(R + "/raw/statmap_1212/raw.githubusercontent.com_BurntSushi_nflgame_master_nflgame_statmap.py.gz", "rt").read())
idmap = [ast.literal_eval(n.value) for n in sm.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "idmap"][0]
rows = list(rd(R + "/data/nfl_player_game_stats_from_play_stats.csv.gz")); ok = 0; n = 0
for r in random.sample(rows, 20):
    acc = collections.defaultdict(float)
    for x in P[(r["game_id"], r["gsis_player_id"], r["team_id"])]:
        c = int(x["stat_type"]); i = idmap.get(c)
        if not i: continue
        if i["yds"]: acc[i["yds"]] += int(float(x["yards"] or 0))
        for f in i["fields"]: acc[f] += i.get("value", 1)
    good = all(abs(acc.get(k, 0) - float(r[k] or 0)) < 1e-9 for k in set(acc) | {k for k in r if k in idmap_fields} ) if False else None
    mism = [k for k in set(acc) | {k for k, v in r.items() if v not in ("",) and k not in ("game_id","season","week","season_type","date","team_abbr","team_id","gsis_player_id","player_name","jersey_number","unmapped_rows","n_stat_rows","source_type","stat_dictionary_url","play_stats_source","retrieved_at")} if abs(acc.get(k, 0) - float(r.get(k) or 0)) > 1e-9]
    ok += not mism; n += 1
print(f"HAND CHECK: 20 random player-games recomputed from raw rows: {ok}/{n}")
