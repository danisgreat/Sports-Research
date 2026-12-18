"""Checks for the extra Liiga tables (12 Dec 2026), offline. Run: python3 -I scripts/check_liiga_extra.py (from ice_hockey/)"""
import csv, gzip, os, random, collections, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
def rd(n):
    p = os.path.join(D, n + ".csv")
    return list(csv.DictReader(gzip.open(p + ".gz", "rt", encoding="utf-8", newline="") if not os.path.exists(p) else open(p, encoding="utf-8", newline="")))
key = lambda r: (r["season_param"], r["game_id"], r["tournament"])
tg = rd("team_game_stats"); pe = rd("penalty_events"); tp = rd("team_period_stats"); pp = rd("player_period_stats"); gp = rd("game_periods"); g = rd("games"); gev = rd("goal_event_extra"); ge = rd("goal_events")
gk = {key(r): r for r in g}
nper = {k: int(r["period_entries"]) for k, r in gk.items()}
fs = {k: (int(r["home_goals"]), int(r["away_goals"])) for k, r in gk.items()}
# stats periods actually present per game (the /games/stats file lacks the overtime periods of some games)
sp = collections.defaultdict(set)
for r in tp: sp[key(r)].add(int(r["period"]))
# a) penalty minutes
pm = collections.Counter()
for r in pe: pm[(r["season_param"], r["game_id"], r["tournament"], r["team_id"])] += int(r["penalty_minutes"] or 0)
bad = [r for r in tg if float(r["penalty_minutes"] or 0) != pm[(r["season_param"], r["game_id"], r["tournament"], r["team_id"])]]
badreg = [r for r in bad if nper[key(r)] <= 3]
print(f"CHECK sum of penalty_events minutes == team_game_stats.penalty_minutes (sum of stats periods): {len(tg) - len(bad)} of {len(tg)} team-games equal; differ {len(bad)}, of which in games with <=3 periods {len(badreg)}")
# b) team period goals sum = final score
sg = collections.Counter()
for r in tp: sg[key(r) + (r["home_away"],)] += int(r["goals"] or 0)
bad = [k for k, v in fs.items() if (sg[k + ("home",)], sg[k + ("away",)]) != v]
cls = collections.Counter(("SO" if gk[k]["decision"] == "SO" else "OT" if gk[k]["decision"] == "OT" else "REG") for k in bad)
print(f"CHECK team_period_stats goals summed over the periods present == final score: {len(fs) - len(bad)} of {len(fs)} games equal; differ {len(bad)} by decision {dict(cls)}")
nofull = [k for k in bad if gk[k]["decision"] == "REG"]
print("      regulation-decided games that differ:", len(nofull), nofull[:3])
miss_per = [k for k in fs if len(sp[k]) < nper[k]]
print(f"      games whose /games/stats file has fewer periods than the game record: {len(miss_per)} (of which differ in goals: {len([k for k in miss_per if k in set(bad)])})")
# c) skater goals (player period) == team goals per game side
pg = collections.Counter()
for r in pp:
    if r["is_goalie_row"] == "FALSE": pg[key(r) + (r["home_away"],)] += int(r["period_goals"] or 0)
bad2 = [k for k, v in fs.items() if (pg[k + ("home",)], pg[k + ("away",)]) != (sg[k + ("home",)], sg[k + ("away",)])]
print(f"CHECK skater period goals summed == team period goals: {len(fs) - len(bad2)} of {len(fs)} games equal; differ {len(bad2)} e.g. {bad2[:3]}")
# d) game periods
pgs = collections.Counter()
for r in gp: pgs[key(r)] += int(r["home_team_goals"] or 0) + int(r["away_team_goals"] or 0)
bad3 = [k for k, v in fs.items() if pgs[k] != sum(v)]
print(f"CHECK game_periods goals total == final score total: {len(fs) - len(bad3)} of {len(fs)}; differ {len(bad3)} (of which shoot-out decided: {sum(1 for k in bad3 if gk[k]['decision']=='SO')})")
# e) goals-so-far monotone per scorer in regular season (game order by start_utc)
st = {key(r): r["start_utc"] for r in g}; tour = {key(r): r["tournament"] for r in g}
seq = collections.defaultdict(list)
for r in gev:
    if tour[key(r)] == "runkosarja" and r["scorer_goals_so_far_in_season"] != "":
        seq[(r["season_param"], r["scorer_id"])].append((st[key(r)], int(r["event_id"]), int(r["scorer_goals_so_far_in_season"])))
bad = 0; n = 0
for k, v in seq.items():
    v.sort(); n += 1
    if [x[2] for x in v] != list(range(1, len(v) + 1)) and [x[2] for x in v] != sorted(x[2] for x in v): bad += 1
print(f"CHECK scorer goals-so-far non-decreasing in game order (runkosarja): {n - bad} of {n} scorer-seasons; strictly 1..n for {sum(1 for k,v in seq.items() if [x[2] for x in sorted(v)] == list(range(1, len(v)+1)))}")
# f) 20 random rows per table vs the raw JSON (independent re-read; None compared as empty text)
random.seed(20261212)
rec = {r["url"]: r["raw_path"] for r in csv.DictReader(open(os.path.join(ROOT, "RECEIPTS.csv"))) if r["http_status"] == "200"}
cache = {}
def raw(kind, s_, gid):
    k = (kind, s_, gid)
    if k not in cache:
        if len(cache) > 200: cache.clear()
        cache[k] = json.load(gzip.open(os.path.join(ROOT, rec[f"https://liiga.fi/api/v2/games/{kind}{s_}/{gid}"])))
    return cache[k]
T = lambda v: "" if v is None else ("TRUE" if v is True else "FALSE" if v is False else "|".join(map(str, v)) if isinstance(v, list) else str(v))
def sub(n, k=20): return random.sample(rd(n), k)
res = {}
def tally(name, ok): res.setdefault(name, []).append(bool(ok))
for r in sub("penalty_events"):
    t = raw("", r["season_param"], r["game_id"])["game"][r["home_away"] + "Team"]["penaltyEvents"]
    tally("penalty_events", any(T(e["eventId"]) == r["event_id"] and T(e["playerId"]) == r["player_id"] and T(e["penaltyMinutes"]) == r["penalty_minutes"] and T(e["penaltyFaultName"]) == r["penalty_fault_name"] and T(e["penaltyFaultType"]) == r["penalty_fault_type"] and T(e["penaltyEndtime"]) == r["penalty_end_time_s"] and T(e["penaltyBegintime"]) == r["penalty_begin_time_s"] and T(e["penaltyInfo"]) == r["penalty_info"] and T(e["suffererPlayerId"]) == r["sufferer_player_id"] for e in t))
for r in sub("goalkeeper_events"):
    t = raw("", r["season_param"], r["game_id"])["game"][r["home_away"] + "Team"]
    if r["event_type"] == "change": tally("goalkeeper_events", any(T(e["eventId"]) == r["event_id"] and T(e["previousGoalie"]) == r["previous_goalie_id"] and T(e["nextGoalie"]) == r["next_goalie_id"] and T(e["time"]) == r["game_time_s"] for e in t["goalKeeperChanges"]))
    else: tally("goalkeeper_events", any(T(e["eventId"]) == r["event_id"] and T(e["beginTime"]) == r["begin_time_s"] and T(e["endTime"]) == r["end_time_s"] and T(e["emptyNet"]) == r["empty_net"] for e in t["goalKeeperEvents"]))
for r in sub("goal_event_extra"):
    t = raw("", r["season_param"], r["game_id"])["game"]
    tally("goal_event_extra", any(T(e["eventId"]) == r["event_id"] and T(e.get("goalsSoFarInSeason")) == r["scorer_goals_so_far_in_season"] and (not e["assistantPlayerIds"] or T((e.get("assistsSoFarInSeason") or {}).get(str(e["assistantPlayerIds"][0]))) == r["assist1_assists_so_far_in_season"]) for s_ in ("homeTeam", "awayTeam") for e in t[s_]["goalEvents"]))
for r in sub("game_extra"):
    t = raw("", r["season_param"], r["game_id"])["game"]
    tally("game_extra", T(t["currentPeriod"]) == r["current_period"] and T(t.get("playOffPair")) == r["playoff_pair"] and T(t.get("playOffPhase")) == r["playoff_phase"] and T(t.get("playOffReqWins")) == r["playoff_req_wins"] and T(t["homeTeam"].get("ranking")) == r["home_ranking"] and T(t["iceRink"].get("latitude")) == r["venue_latitude"] and T(t["iceRink"].get("zip")) == r["venue_zip"] and T(t.get("end")) == r["end_utc"])
for r in sub("game_periods"):
    t = raw("", r["season_param"], r["game_id"])["game"]["periods"]
    tally("game_periods", any(T(p["index"]) == r["period_index"] and T(p["startTime"]) == r["start_time_s"] and T(p["endTime"]) == r["end_time_s"] and T(p["homeTeamGoals"]) == r["home_team_goals"] and T(p["awayTeamGoals"]) == r["away_team_goals"] for p in t))
for r in sub("game_awards"):
    t = raw("", r["season_param"], r["game_id"])["awards"]
    tally("game_awards", any(T(w["id"]) == r["award_id"] and T(w["awardName"]) == r["award_name"] and T(w["playerId"]) == r["player_id"] and T(w["awardPoint"]) == r["award_point"] for w in t))
for r in sub("lineup_extra"):
    t = raw("", r["season_param"], r["game_id"])[r["home_away"] + "TeamPlayers"]
    tally("lineup_extra", any(T(p["id"]) == r["player_id"] and T(p.get("line")) == r["line"] and T(p.get("rookie")) == r["rookie"] for p in t))
for r in sub("team_period_stats"):
    t = raw("stats/", r["season_param"], r["game_id"])[r["home_away"] + "Team"]
    tally("team_period_stats", any(T(p["period"]) == r["period"] and T(p["shots"]) == r["shots"] and T(p["goals"]) == r["goals"] and T(p["penaltyMinutes"]) == r["penalty_minutes"] and T(p["faceOffWins"]) == r["face_off_wins"] and T(p["totalDistanceTravelled"]) == r["total_distance_travelled"] and T(p.get("powerPlayInstances")) == r["power_play_instances"] for p in t))
for r in sub("player_period_stats"):
    t = raw("stats/", r["season_param"], r["game_id"])[r["home_away"] + "Team"]
    lst = "goaliePeriodStats" if r["is_goalie_row"] == "TRUE" else "periodPlayerStats"
    tally("player_period_stats", any(T(x["playerId"]) == r["player_id"] and T(x["period"]["period"]) == r["period_period"] and all(T(x["period"].get(k)) == r["period_" + k.lower() if False else "period_" + __import__("re").sub(r"(?<=[a-z0-9])([A-Z])", r"_\1", k).lower()] for k in x["period"]) and T(x.get("totalPasses")) == r["total_passes"] and T(x.get("distance")) == r["distance"] and T(x.get("expectedGoalsPlayer")) == r["expected_goals_player"] for p in t for x in p[lst]))
for r in sub("player_game_tracking"):
    t = raw("stats/", r["season_param"], r["game_id"])[r["home_away"] + "TeamGamePlayerStats"]
    tally("player_game_tracking", any(T(x["playerId"]) == r["player_id"] and T(x["topSpeed"]) == r["top_speed"] and T(x["hardestShot"]) == r["hardest_shot"] for x in t))
for r in sub("puck_control_periods"):
    t = raw("stats/", r["season_param"], r["game_id"])["puckStats"]
    tally("puck_control_periods", any(T(x["periodNumber"]) == r["period_number"] and T(x["homeTeamControlDuration"]) == r["home_team_control_duration"] and T(x["contestedControlDuration"]) == r["contested_control_duration"] and T(x["distance"]) == r["distance"] for x in t))
print("SPOT-CHECK 20 random rows per table vs raw JSON:", {k: f"{sum(v)}/{len(v)}" for k, v in res.items()})
