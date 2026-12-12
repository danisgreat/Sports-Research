"""Re-reads 20 random records per new table from the RAW files with an independent parser and compares with data/*.csv.gz.
Usage: python3 -I scripts/verify_random_1212.py [tm] [fbref] [jleague] [bundesliga] [statsbomb]; appends to data/_random_recheck_1212.csv"""
import csv, glob, gzip, io, json, os, random, re, sys
D = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/soccer_r2"
random.seed(1212)
out = []
def rec(name, n, ok, detail=""): out.append(dict(table=name, sampled=n, matched=ok, detail=detail)); print(name, f"{ok}/{n}", detail)
def tmraw(name):
    b = gzip.open(f"{D}/raw/tm_mirror/pub-e682421888d945d684bcae8890b0ec20.r2.dev_data_{name}.csv.gz.gz").read()
    try: b = gzip.decompress(b)
    except Exception: pass
    return list(csv.DictReader(io.StringIO(b.decode("utf-8"))))
def readgz(p): return list(csv.DictReader(io.TextIOWrapper(gzip.open(p), encoding="utf-8")))
args = sys.argv[1:]
if "tm" in args:
    raw = {r["appearance_id"]: r for r in tmraw("appearances")}
    rows = []
    for f in sorted(glob.glob(D + "/data/tm_appearances_1212_part*.csv.gz")): rows += readgz(f)
    s = random.sample(rows, 20); ok = sum(all(raw[r["appearance_id"]][k] == r[k] for k in ("game_id", "player_id", "player_name", "goals", "assists", "yellow_cards", "red_cards", "minutes_played", "date")) for r in s)
    rec("tm_appearances_1212", 20, ok)
    rawg = {r["game_id"]: r for r in tmraw("games")}; g = random.sample(readgz(D + "/data/tm_games_1212.csv.gz"), 20)
    rec("tm_games_1212", 20, sum(all(rawg[r["game_id"]][k] == r[k] for k in ("home_club_name", "away_club_name", "home_club_goals", "away_club_goals", "date", "referee", "competition_id")) for r in g))
    rawe = {r["game_event_id"]: r for r in tmraw("game_events")}; ev = []
    for f in sorted(glob.glob(D + "/data/tm_game_events_1212_part*.csv.gz")): ev += readgz(f)
    rec("tm_game_events_1212", 20, sum(all(rawe[r["game_event_id"]][k] == r[k] for k in ("game_id", "minute", "type", "player_id", "club_id", "description")) for r in random.sample(ev, 20)))
    rawl = {r["game_lineups_id"]: r for r in tmraw("game_lineups")}; lu = []
    for f in sorted(glob.glob(D + "/data/tm_game_lineups_1212_part*.csv.gz")): lu += readgz(f)
    rec("tm_game_lineups_1212", 20, sum(all(rawl[r["game_lineups_id"]][k] == r[k] for k in ("game_id", "player_id", "club_id", "type", "position", "number", "team_captain")) for r in random.sample(lu, 20)))
if "fbref" in args:
    import pyreadr, tempfile
    tmp = tempfile.mkdtemp(dir=D + "/../../w"); p = tmp + "/a.rds"
    open(p, "wb").write(gzip.open(glob.glob(D + "/raw/fbref_mirror/*big5_player_standard.rds.gz")[0]).read())
    df = list(pyreadr.read_r(p).values())[0]; df = df[df.Season_End_Year >= 2021]
    csvrows = readgz(D + "/data/fbref_mirror_big5_player_standard_1212.csv.gz"); s = random.sample(csvrows, 20); ok = 0
    for r in s:
        q = df[(df.Season_End_Year == int(float(r["Season_End_Year"]))) & (df.Player == r["Player"]) & (df.Squad == r["Squad"])]
        ok += int(len(q) >= 1 and float(q.iloc[0]["Gls"]) == float(r["Gls"] or 0) and float(q.iloc[0]["MP_Playing"]) == float(r["MP_Playing"] or 0))
    rec("fbref_mirror_big5_player_standard_1212", 20, ok)
if "jleague" in args:
    from bs4 import BeautifulSoup
    rows = readgz(D + "/data/jleague_matches_1212.csv.gz"); lu = readgz(D + "/data/jleague_lineups_1212.csv.gz"); ev = readgz(D + "/data/jleague_events_1212.csv.gz")
    s = random.sample(rows, min(20, len(rows))); ok = 0; det = []
    for r in s:
        mid = r["match_card_id"]; p = glob.glob(D + f"/raw/jleague_1212/*SFMS02__match_card_id_{mid}.gz")[0]
        h = gzip.open(p).read().decode("utf-8", "replace")
        sc = [int(x) for x in re.findall(r'<td class="score"[^>]*>\s*(\d+)\s*</td>', h)]
        names = re.findall(r'<td class="name">\s*([^<]+?)\s*</td>', h)   # starters + bench + subs + cards + coaches in page order
        nl = sum(1 for x in lu if x["match_card_id"] == mid)
        goals = sum(1 for x in ev if x["match_card_id"] == mid and x["event"] == "goal")
        good = sc == [int(r["home_goals"]), int(r["away_goals"])] and nl >= 22 and nl <= 46 and goals == sum(sc) 
        ok += int(good)
        if not good: det.append(f"{mid}: score {sc} vs {r['home_goals']}-{r['away_goals']}, lineup rows {nl}, goal events {goals}")
    rec("jleague_matches/lineups/events_1212", len(s), ok, "; ".join(det[:5]))
if "bundesliga" in args:
    rows = readgz(D + "/data/bundesliga_matches_1212.csv.gz"); lu = readgz(D + "/data/bundesliga_lineups_1212.csv.gz"); ev = readgz(D + "/data/bundesliga_events_1212.csv.gz")
    s = random.sample(rows, min(20, len(rows))); ok = 0; det = []
    for r in s:
        f = [x for x in glob.glob(D + "/raw/bundesliga_1212/*liveticker.clean.gz") if os.path.relpath(x, D) and r["source_url"].split("/en/")[1].replace("/", "_") in os.path.basename(x)][0]
        d = json.load(gzip.open(f)); m = [e["b"][r["dfl_match_id"]] for e in d["entries"] if r["dfl_match_id"] in (e.get("b") or {})][0]
        goals_raw = sum(1 for v in m["liveBlogEntries"].values() if v["entryType"] in ("goal", "ownGoal", "penaltyGoal"))
        goals_tab = sum(1 for x in ev if x["dfl_match_id"] == r["dfl_match_id"] and x["event"] in ("goal", "ownGoal", "penaltyGoal"))
        nstart = sum(1 for x in lu if x["dfl_match_id"] == r["dfl_match_id"] and x["status"] == "starter")
        good = m["score"]["home"]["fulltime"] == int(r["home_goals"]) and m["score"]["away"]["fulltime"] == int(r["away_goals"]) and goals_raw == goals_tab and nstart == 22
        ok += int(good)
        if not good: det.append(f"{r['dfl_match_id']}: raw goals {goals_raw} table {goals_tab} starters {nstart} score {r['home_goals']}-{r['away_goals']} vs {m['score']['home']['fulltime']}-{m['score']['away']['fulltime']} (goal events {goals_tab} vs score sum {int(r['home_goals'])+int(r['away_goals'])})")
    rec("bundesliga_matches/lineups/events_1212", len(s), ok, "; ".join(det[:5]))
if "statsbomb" in args:
    pm = readgz(D + "/data/statsbomb_x1212_player_match.csv.gz"); s = random.sample(pm, 20); ok = 0; det = []
    for r in s:
        ev = json.load(gzip.open(glob.glob(D + f"/raw/statsbomb_extra_1212/*data_events_{r['match_id']}.json.gz")[0]))
        pid = int(r["player_id"]); g = sh = a = 0
        for e in ev:
            if e.get("period", 0) > 4: continue
            t = e["type"]["name"]
            if t == "Shot" and (e.get("player") or {}).get("id") == pid:
                sh += 1; g += int(e["shot"]["outcome"]["name"] == "Goal")
            if t == "Pass" and (e.get("player") or {}).get("id") == pid and (e.get("pass") or {}).get("goal_assist"): a += 1
        good = (g, sh, a) == (int(r["goals"]), int(r["shots"]), int(r["assists"])); ok += int(good)
        if not good: det.append(f"{r['match_id']}/{pid}: raw g/sh/a {g}/{sh}/{a} vs table {r['goals']}/{r['shots']}/{r['assists']}")
    rec("statsbomb_x1212_player_match", 20, ok, "; ".join(det[:5]))
if out:
    p = D + "/data/_random_recheck_1212.csv"; new = not os.path.exists(p)
    with open(p, "a", newline="") as f:
        w = csv.DictWriter(f, ["table", "sampled", "matched", "detail"]); 
        if new: w.writeheader()
        w.writerows(out)
