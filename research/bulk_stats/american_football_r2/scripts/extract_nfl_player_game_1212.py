#!/usr/bin/env python3
"""NFL per-game PLAYER and TEAM counting stats from the saved play-level stat rows (gap fill 12 Dec 2026). Offline.
Input: data/nfl_play_player_stats.csv.gz (one row per play-stat from sportsdataverse/nfl-raw = api.nfl.com Shield JSON, workaround)
       raw/statmap_1212/ ... nflgame statmap.py (stat-id dictionary, public domain UNLICENSE, workaround).
Method (as documented in statmap.py, no model values): each row has a stat_type id; the dictionary names the counter field(s) it
increments by 1 and the yardage field it adds `yards` to. Rows are summed per (game, player, team). Rows with no GSIS player id are
summed per (game, team) into the team table. Stat ids missing from the dictionary (403,404,421-427) are NOT interpreted: they are
counted in `unmapped_rows` per player/team-game and listed in nfl_stat_type_dictionary.csv.
Outputs (data/): nfl_stat_type_dictionary.csv, nfl_player_game_stats_from_play_stats(.csv.gz), nfl_team_game_stats_from_play_stats.csv
Run: cd american_football_r2 && python3 -I scripts/extract_nfl_player_game_1212.py"""
import ast, csv, gzip, os, re, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import extract_common as ec
from extract_common import TableWriter, CUTOFF
ec.PART_LIMIT = 30_000_000
ROOT = os.path.dirname(HERE); DATA = os.path.join(ROOT, "data")
SM = os.path.join(ROOT, "raw/statmap_1212/raw.githubusercontent.com_BurntSushi_nflgame_master_nflgame_statmap.py.gz")
SM_URL = "https://raw.githubusercontent.com/BurntSushi/nflgame/master/nflgame/statmap.py"
SM_AT = [r["retrieved_at"] for r in csv.DictReader(open(os.path.join(ROOT, "raw/statmap_1212/RECEIPTS.csv"))) if r["url"] == SM_URL][-1]
tree = ast.parse(gzip.open(SM, "rt").read())
idmap = None
for n in tree.body:
    if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "idmap" for t in n.targets):
        idmap = ast.literal_eval(n.value)          # literal dict only; nothing from the file is executed
assert idmap and len(idmap) > 90
BAN = ec.banned
fields = []
for k, v in idmap.items():
    for f in ([v["yds"]] if v["yds"] else []) + list(v["fields"]):
        if f not in fields: fields.append(f)
fields = [f for f in fields if not BAN(f)]
print("dictionary ids", len(idmap), "counter/yard fields", len(fields))

# team id -> abbreviation from the game ids (YYYY_WW_AWAY_HOME) and nfl_games team ids
games = {}
with open(os.path.join(DATA, "nfl_games.csv"), newline="") as f:
    for r in csv.DictReader(f):
        a, h = r["game_id"].split("_")[2:4]
        games[r["game_id"]] = r
        games[r["game_id"]]["_abbr"] = {r["away_team_id"]: a, r["home_team_id"]: h}
player, team, unm_p, unm_t, names = {}, {}, collections.Counter(), collections.Counter(), {}
seen_codes = collections.Counter()
nrows = 0
with gzip.open(os.path.join(DATA, "nfl_play_player_stats.csv.gz"), "rt", newline="") as f:
    for r in csv.DictReader(f):
        g = games.get(r["game_id"])
        if not g or g["date"] > CUTOFF: continue
        nrows += 1
        code = int(r["stat_type"]); seen_codes[code] += 1
        try: yds = int(float(r["yards"]))
        except (ValueError, TypeError): yds = 0
        pid = r["gsis_player_id"]
        key = (r["game_id"], pid, r["team_id"]) if pid else (r["game_id"], r["team_id"])
        tgt = player if pid else team
        d = tgt.setdefault(key, collections.defaultdict(float))
        if pid: names[key] = (r["gsis_player_name"], r["gsis_player_jersey_number"])
        if code not in idmap:
            (unm_p if pid else unm_t)[key] += 1; continue
        info = idmap[code]
        if info["yds"] and not BAN(info["yds"]): d[info["yds"]] += yds
        for fld in info["fields"]:
            if not BAN(fld): d[fld] += info.get("value", 1)
        d["n_stat_rows"] += 1
print("rows read", nrows, "player-games", len(player), "team-game rows", len(team))

# dictionary table
with open(os.path.join(DATA, "nfl_stat_type_dictionary.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["stat_type", "category", "counter_fields", "yards_field", "value_per_row", "description", "rows_in_data_2021_2026", "in_dictionary", "source_url", "retrieved_at", "source_type", "licence"])
    for c in sorted(set(idmap) | set(seen_codes)):
        i = idmap.get(c)
        w.writerow([c, i["cat"] if i else "", "|".join(i["fields"]) if i else "", i["yds"] if i else "", i.get("value", 1) if i else "",
                    i["desc"] if i else "NOT IN DICTIONARY (not interpreted)", seen_codes.get(c, 0), "yes" if i else "no", SM_URL, SM_AT, "workaround", "UNLICENSE (public domain), BurntSushi/nflgame"])
PROV = ["source_type", "stat_dictionary_url", "play_stats_source", "retrieved_at"]
def fmt(x):
    return int(x) if float(x).is_integer() else x
H = ["game_id", "season", "week", "season_type", "date", "team_abbr", "team_id", "gsis_player_id", "player_name", "jersey_number", "unmapped_rows"] + fields + ["n_stat_rows"] + PROV
w = TableWriter(DATA, "nfl_player_game_stats_from_play_stats", H, force_gzip=True)
for key in sorted(player):
    gid, pid, tid = key; g = games[gid]; d = player[key]
    w.write([gid, g["season"], g["week"], g["season_type"], g["date"], g["_abbr"].get(tid, ""), tid, pid, names[key][0], names[key][1], unm_p.get(key, 0)] +
            [fmt(d[x]) if x in d else "" for x in fields] + [fmt(d["n_stat_rows"])] + ["workaround", SM_URL, "data/nfl_play_player_stats (sportsdataverse/nfl-raw, NFL Shield JSON)", SM_AT])
w.close()
H2 = ["game_id", "season", "week", "season_type", "date", "team_abbr", "team_id", "unmapped_rows"] + fields + ["n_stat_rows"] + PROV
w = TableWriter(DATA, "nfl_team_game_stats_from_play_stats", H2)
for key in sorted(team):
    gid, tid = key; g = games[gid]; d = team[key]
    w.write([gid, g["season"], g["week"], g["season_type"], g["date"], g["_abbr"].get(tid, ""), tid, unm_t.get(key, 0)] +
            [fmt(d[x]) if x in d else "" for x in fields] + [fmt(d["n_stat_rows"])] + ["workaround", SM_URL, "data/nfl_play_player_stats (sportsdataverse/nfl-raw, NFL Shield JSON)", SM_AT])
w.close()
