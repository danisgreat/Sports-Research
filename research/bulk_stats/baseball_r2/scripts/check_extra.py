"""Consistency checks + 20-random-row spot checks for the 12 Dec 2026 baseball extra tables. Run after build_statsapi_extra.py / build_retrosheet_extra.py / build_standings_extra.py /
extract_npb_extra.py:   python3 -I scripts/check_extra.py   (about 5-10 min)"""
import csv, glob, gzip, json, os, random, re, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

D = os.path.join(common.ROOT, "data")
csv.field_size_limit(10 ** 8)


def files(name):
    fs = sorted(glob.glob(f"{D}/{name}_part*.csv.gz"))
    for p in (f"{D}/{name}.csv.gz", f"{D}/{name}.csv"):
        if os.path.exists(p):
            fs = [p]
    return fs


def it(name):
    for p in files(name):
        with (gzip.open(p, "rt", encoding="utf-8", newline="") if p.endswith(".gz") else open(p, encoding="utf-8", newline="")) as f:
            for r in csv.DictReader(f):
                yield r


random.seed(12)
K = lambda r: (r["competition"], r["season"], r["game_pk"])
games = {}
for r in it("games"):
    games[K(r)] = r
ge = {K(r): r for r in it("game_extra")}
print("game_extra rows", len(ge), "| all keys in games.csv:", sum(1 for k in ge if k in games), "of", len(ge))
# no-hitter flags vs hits
bad = n = 0
for k, g in ge.items():
    gg = games.get(k)
    if not gg:
        continue
    if g["away_team_no_hitter"] == "True" or g["home_team_no_hitter"] == "True":
        n += 1
        side_hits = [gg["away_hits"], gg["home_hits"]]
        if "0" not in side_hits:
            bad += 1
print("1 no-hitter flag games:", n, "where neither team has 0 hits in games.csv:", bad)
dl = [r for r in ge.values() if r["delay_minutes"]]
print("   delay_minutes rows:", len(dl), "non-numeric:", sum(1 for r in dl if not r["delay_minutes"].isdigit()))

# 2 play_runners vs final score
runs = collections.Counter(); rbi = collections.Counter(); nrun = collections.Counter(); outs = collections.Counter()
for r in it("play_runners"):
    k = K(r)
    nrun[k] += 1
    if r["end_base"] == "score":
        runs[k] += 1
    if r["is_out"] == "True":
        outs[k] += 1
ok = n = 0
bads = []
for k, g in games.items():
    if k in ge and nrun[k] and g["away_score"] != "" and g["status"] == "Final":
        n += 1
        if runs[k] == int(g["away_score"]) + int(g["home_score"]):
            ok += 1
        elif len(bads) < 5:
            bads.append((k, runs[k], g["away_score"], g["home_score"]))
print("2 play_runners rows with end_base=score per game == final runs (away+home) in games.csv:", ok, "of", n, "final games", bads)
# outs per game vs plays: each half inning of a complete game ends with 3 outs: outs <= 3*innings*2
ok = n = 0
for k, g in games.items():
    if k in ge and outs[k] and g["status"] == "Final" and g["innings_played"]:
        n += 1
        ok += outs[k] <= 6 * int(float(g["innings_played"]))
print("   runner out rows per game <= 6 x innings played:", ok, "of", n)
# 3 play_extra rows == plays.csv rows per game
pdist = collections.Counter(); seen_p = set()
nplays_rows = 0
for r in it("plays"):
    nplays_rows += 1
    kk = (K(r), r["at_bat_index"])
    if kk not in seen_p:
        seen_p.add(kk); pdist[K(r)] += 1
ec = collections.Counter(K(r) for r in it("play_extra"))
print("3 play_extra rows per game == DISTINCT (game, at_bat_index) rows in plays.csv:", sum(1 for k in ec if pdist[k] == ec[k]), "of", len(ec), "| plays.csv rows", nplays_rows, "distinct", len(seen_p), "| play_extra rows", sum(ec.values()),
      "| duplicate play_extra keys:", sum(ec.values()) - len({(K(r), r["at_bat_index"]) for r in it("play_extra")}))
# play_actions keys in play_extra
pe_keys = {(K(r), r["at_bat_index"]) for r in it("play_extra")}
n = bad = 0
for r in it("play_actions"):
    n += 1
    bad += (K(r), r["at_bat_index"]) not in pe_keys
print("4 play_actions rows:", n, "whose (game, at_bat_index) is not in play_extra:", bad)
# 5 roster vs lineups (lineups.csv lists every batting-order slot incl. substitutes; roster batting_order_list_index = the boxscore battingOrder list = the 9 starting slots)
lu = collections.defaultdict(set)
for r in it("lineups"):
    lu[(K(r), r["side"])].add(r["player_id"])
rb = collections.defaultdict(set); rr = collections.Counter()
for r in it("player_game_roster"):
    rr[K(r)] += 1
    if r["batting_order_list_index"]:
        rb[(K(r), r["side"])].add(r["player_id"])
ok = sum(1 for k in rb if rb[k] <= lu.get(k, set()))
print("5 player_game_roster batting-order-list players are all in lineups.csv for that game/side:", ok, "of", len(rb), "| roster rows", sum(rr.values()), "games", len(rr),
      "| side lists of size 9:", sum(1 for k in rb if len(rb[k]) == 9))
# 6 boxscore info Att / T vs game_details
gd = {K(r): r for r in it("game_details")}
att = {}
dur = {}
for r in it("game_boxscore_info"):
    if r["scope"] == "game" and r["label"] == "Att":
        att[K(r)] = re.sub(r"[^0-9]", "", r["value"])
    if r["scope"] == "game" and r["label"] == "T":
        dur[K(r)] = r["value"]
n = ok = 0
for k, v in att.items():
    d = gd.get(k)
    if d and d["attendance"] != "":
        n += 1
        ok += (str(int(float(d["attendance"]))) == v)
print("6 boxscore info 'Att' == game_details.attendance:", ok, "of", n)
n = ok = 0
for k, v in dur.items():
    d = gd.get(k)
    m = re.match(r"(\d+):(\d+)", v)
    if d and d["duration_min"] != "" and m:
        n += 1
        ok += (int(m.group(1)) * 60 + int(m.group(2)) == int(float(d["duration_min"])))
print("   boxscore info 'T' (h:mm) == game_details.duration_min:", ok, "of", n)
# 7 schedule_extra
se = list(it("schedule_extra"))
print("7 schedule_extra rows", len(se), "| series_game_number > games_in_series:", sum(1 for r in se if r["series_game_number"] and r["games_in_series"] and int(r["series_game_number"]) > int(r["games_in_series"])),
      "| keys in games.csv:", sum(1 for r in se if K(r) in games))
# 8 spot checks vs raw feed
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dl_statsapi import feed_url
def raw_feed(k):
    return json.loads(common.read_raw(feed_url(k[2])))
res = {}
for name in ("game_extra", "game_boxscore_info", "player_game_roster", "play_extra", "play_runners", "play_actions"):
    rows = list(it(name)) if name in ("game_extra", "game_boxscore_info", "player_game_roster") else None
    if rows is None:  # reservoir sample of 20 rows from a big table
        samp = []
        for i, r in enumerate(it(name)):
            if i < 20:
                samp.append(r)
            else:
                j = random.randint(0, i)
                if j < 20:
                    samp[j] = r
        rows = samp
    else:
        rows = random.sample(rows, 20)
    ok = 0
    for r in rows:
        d = raw_feed(K(r))
        g, l = d["gameData"], d["liveData"]
        good = False
        if name == "game_extra":
            good = (str(g["gameInfo"].get("delayDurationMinutes", "")) == r["delay_minutes"] and str(g["flags"].get("noHitter", "")) == r["no_hitter"] and
                    str((g["venue"].get("fieldInfo") or {}).get("capacity", "")) == r["venue_capacity"] and str(g["teams"]["home"]["record"].get("wins", "")) == r["home_rec_wins"] and
                    str(g.get("moundVisits", {}).get("home", {}).get("used", "")) == r["mound_visits_home_used"])
        elif name == "game_boxscore_info":
            bx = l["boxscore"]
            if r["scope"] == "game":
                good = any(x.get("label") == r["label"] and (x.get("value") or "") == r["value"] for x in bx.get("info", []))
            else:
                good = any(x.get("label") == r["label"] and (x.get("value") or "") == r["value"] for s in bx["teams"][r["scope"]].get("info", []) for x in s.get("fieldList", []) if s.get("title") == r["section"]) or \
                    any(x.get("label") == r["label"] and (x.get("value") or "") == r["value"] for x in bx["teams"][r["scope"]].get("note", []))
            if r["kind"] == "pitching_note":
                good = r["value"] in bx.get("pitchingNotes", [])
        elif name == "player_game_roster":
            p = [v for v in l["boxscore"]["teams"][r["side"]]["players"].values() if str(v["person"]["id"]) == r["player_id"]][0]
            good = (str(p.get("jerseyNumber", "")) == r["jersey_number"] and (p.get("status") or {}).get("code") == r["status_code"] and str(p.get("gameStatus", {}).get("isSubstitute", "")) == r["is_substitute"])
        else:
            play = [x for x in l["plays"]["allPlays"] if str(x.get("about", {}).get("atBatIndex", x.get("atBatIndex"))) == r["at_bat_index"]][0]
            if name == "play_extra":
                good = (str(play["about"].get("hasReview", "")) == r["has_review"] and str(play.get("playEndTime", "")) == r["play_end_time"] and (play["matchup"].get("splits") or {}).get("menOnBase", "") == r["split_men_on_base"])
            elif name == "play_runners":
                rn = play["runners"][int(r["runner_seq"]) - 1]
                good = (str(rn["movement"].get("end")) .replace("None", "") == r["end_base"] and str(rn["details"].get("event", "")) == r["event"] and str(rn["details"].get("movementReason", "")).replace("None", "") == r["movement_reason"] and
                        str(rn["details"].get("earned", "")) == r["earned"])
            else:
                ev = [e for e in play["playEvents"] if str(e.get("index")) == r["event_index"]][0]
                good = (str(ev["details"].get("eventType", "")) == r["event_type"] and str(ev["details"].get("description", "")) == r["description"] and str(ev.get("isSubstitution", "")) == r["is_substitution"])
        ok += bool(good)
    res[name] = f"{ok}/{len(rows)}"
print("8 spot-check random rows vs raw feed JSON:", res)
# standings records, retrosheet extra, npb already checked in their own scripts
