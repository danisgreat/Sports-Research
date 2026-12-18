"""Consistency checks + 20-record spot checks for the del_* tables (run after extract_del.py): python3 -I scripts/check_del.py"""
import csv, gzip, collections, html as H, os, random, re, glob

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, RAW = os.path.join(ROOT, "data"), os.path.join(ROOT, "raw")


def rd(n):
    return list(csv.DictReader(open(os.path.join(D, n + ".csv"), encoding="utf-8")))


games, per, ev, summ, pg = rd("del_games"), rd("del_game_periods"), rd("del_events"), rd("del_event_summary"), rd("del_player_games")
G = {g["slug"]: g for g in games}
# 1 goals in play-by-play vs final score
bad = 0
for slug, g in G.items():
    c = collections.Counter(e["team"] for e in ev if False)
byg = collections.defaultdict(list)
for e in ev:
    byg[e["slug"]].append(e)
sg = collections.defaultdict(list)
for e in summ:
    sg[e["slug"]].append(e)
bad_pbp = bad_sum = bad_scoreline = 0
bad_list = []
for slug, g in G.items():
    for name, src in (("pbp", byg), ("summary", sg)):
        c = collections.Counter(e["team"] for e in src[slug] if e["etype"] == "goal")
        if (c[g["home_team"]], c[g["away_team"]]) != (int(g["home_goals"]), int(g["away_goals"])):
            if name == "pbp":
                bad_pbp += 1
            else:
                bad_sum += 1
            bad_list.append((name, slug))
    # last running score
    gl = [e for e in byg[slug] if e["etype"] == "goal" and e["score_home"]]
    if gl and (gl[-1]["score_home"], gl[-1]["score_away"]) != (g["home_goals"], g["away_goals"]):
        bad_scoreline += 1
print("1 goal events == final score: pbp mismatches %d/169, summary mismatches %d/169, last running score != final %d" % (bad_pbp, bad_sum, bad_scoreline), bad_list[:4])
# 2 period goals sum == final
bad = 0
for g in games:
    hp = [int(x) for x in g["home_period_goals"].split("|") if x != ""]
    ap = [int(x) for x in g["away_period_goals"].split("|") if x != ""]
    if sum(hp) != int(g["home_goals"]) or sum(ap) != int(g["away_goals"]):
        bad += 1
print("2 scoreboard period goals incl. OT/SO columns sum != final score:", bad, "of", len(games))
# period-column count; last scoreboard column must be total
bad = sum(1 for g in games if not g["scoreboard_headers"].endswith("T"))
print("   scoreboard header not ending with T:", bad)
# 3 boxscore sums
agg = collections.defaultdict(lambda: collections.Counter())
for p in pg:
    k = (p["slug"], p["team"])
    if p["position_group"] != "Torhüter":
        for f in ("g", "a", "pim"):
            agg[k][f] += int(p[f] or 0)
    else:
        agg[k]["gt"] += int(p["gt"] or 0)
        agg[k]["saves"] += int(p["saves"] or 0)
bad_g = bad_gt = bad_pim = bad_a = n = 0
pim_s = collections.defaultdict(int)
for e in summ:
    if e["etype"] == "penalty" and e["penalty_minutes"]:  # bench/team penalties are not charged to a skater's PIM
        pim_s[(e["slug"], e["team"])] += int(e["penalty_minutes"])
for slug, g in G.items():
    for team, gf, ga in ((g["home_team"], g["home_goals"], g["away_goals"]), (g["away_team"], g["away_goals"], g["home_goals"])):
        n += 1
        a = agg[(slug, team)]
        # shootout decider (GWS) is credited in the final score but not as a skater goal in some games: report both
        if a["g"] != int(gf):
            bad_g += 1
        if a["gt"] != int(ga):
            bad_gt += 1
        if a["pim"] != pim_s[(slug, team)]:
            bad_pim += 1
en = collections.Counter((e["slug"], e["team"]) for e in ev if e["etype"] == "goal" and "leere" in e["qualifier"])
expl = 0
for slug, g in G.items():
    for team, opp, ga in ((g["home_team"], g["away_team"], g["away_goals"]), (g["away_team"], g["home_team"], g["home_goals"])):
        if agg[(slug, team)]["gt"] != int(ga) and agg[(slug, team)]["gt"] + en[(slug, opp)] == int(ga):
            expl += 1
print("   goalie GT mismatches explained by opponent empty-net goals (GT + empty-net goals == opponent goals):", expl)
print("3 team-games: skater G sum != team goals: %d/%d ; goalie GT sum != opponent goals: %d/%d ; skater PIM sum != summary penalty minutes: %d/%d" % (bad_g, n, bad_gt, n, bad_pim, n))
# 3b same, for games decided in regulation/OT only (no shootout)
so = {g["slug"] for g in games if "shootout" in {e["period_tab"] for e in byg[g["slug"]]}}
bad2 = sum(1 for slug, g in G.items() if slug not in so for team, gf in ((g["home_team"], g["home_goals"]), (g["away_team"], g["away_goals"])) if agg[(slug, team)]["g"] != int(gf))
print("   ... excluding %d shootout games, skater G != goals: %d/%d" % (len(so), bad2, 2 * (len(G) - len(so))))
# 4 attendance vs table
att = rd("del_attendance")
hs = collections.defaultdict(list)
for g in games:
    hs[g["home_team"]].append(int(g["attendance_text"].replace(".", "") or 0))
ok = diff = 0
rows = []
for a in att:
    tot = int(a["attendance_total_text"].replace(".", ""))
    if len(hs[a["team"]]) == int(a["home_games"]) and sum(hs[a["team"]]) == tot:
        ok += 1
    else:
        diff += 1
        rows.append((a["team"], a["home_games"], len(hs[a["team"]]), tot, sum(hs[a["team"]])))
print("4 attendance table vs sum of game attendance: equal %d teams, differ %d" % (ok, diff), rows[:6])
# 5 standings vs games
st = [s for s in rd("del_standings") if s["season"] == "2026-27"]
from collections import defaultdict
gp = defaultdict(int); gfs = defaultdict(int); gas = defaultdict(int)
abbr_ok = 0
for g in games:
    for t, f, a in ((g["home_team"], g["home_goals"], g["away_goals"]), (g["away_team"], g["away_goals"], g["home_goals"])):
        gp[t] += 1; gfs[t] += int(f); gas[t] += int(a)
sch = rd("del_schedule")
print("5 standings rows 2026-27:", len(st), "(team abbreviations as printed; compare totals only)")
tot_gp = sum(int(s["gp"]) for s in st); tot_gf = sum(int(s["gf"]) for s in st); tot_ga = sum(int(s["ga"]) for s in st)
print("   sum GP %d (games tabled x2 = %d), sum GF %d, sum GA %d, goals in games tabled %d" % (tot_gp, 2 * len(games), tot_gf, tot_ga, sum(gfs.values())))
bad = sum(1 for s in rd("del_standings") if s["gp"] and int(s["w"] or 0) + int(s["otw"] or 0) + int(s["sow"] or 0) + int(s["uo"] or 0) + int(s["l"] or 0) + int(s["otl"] or 0) + int(s["sol"] or 0) != int(s["gp"]))
print("   W+OTW+SOW+UO+L+OTL+SOL != GP rows:", bad)
# 6 schedule vs games
sg_ = {(s["game_date"], s["home_team"], s["away_team"]): s for s in sch}
bad = miss = 0
for g in games:
    s = sg_.get((g["game_date"], g["home_team"], g["away_team"]))
    if not s:
        miss += 1
    elif (s["home_goals"], s["away_goals"]) != (g["home_goals"], g["away_goals"]):
        bad += 1
print("6 games vs schedule pages: not found %d, score differs %d" % (miss, bad))
# 7 season player table vs boxscore sums
pagg = collections.defaultdict(collections.Counter)
for p in pg:
    if p["position_group"] != "Torhüter":
        pagg[p["player_id"]]["g"] += int(p["g"] or 0); pagg[p["player_id"]]["a"] += int(p["a"] or 0); pagg[p["player_id"]]["pim"] += int(p["pim"] or 0)
bad = n = 0
for s in rd("del_player_season"):
    pid = s["player_id"]
    if pid in pagg:
        n += 1
        if (pagg[pid]["g"], pagg[pid]["a"], pagg[pid]["pim"]) != (int(s["g"]), int(s["a"]), int(s["pim"])):
            bad += 1
print("7 season G/A/PIM vs sum of boxscores (games dated up to cut-off, player present in both): differ %d of %d players" % (bad, n))

# 8 spot-check 20 random rows per game-level table: every stated value appears in the raw page text
def raw_text(slug, suf=""):
    fn = os.path.join(RAW, "www.del.org_statistik_spieldetails_" + slug + suf + ".gz")
    t = gzip.open(fn, "rt", encoding="utf-8", errors="replace").read()
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", t)))


random.seed(12)
res = {}
for name, rows, suf, fields in (("del_events", ev, "_playbyplay", ("game_time", "event_text")), ("del_event_summary", summ, "", ("game_time",)),
                                ("del_player_games", pg, "_boxscore", ("player_name", "player_no")), ("del_team_comparison", rd("del_team_comparison"), "_playbyplay", ("label", "home_value", "away_value")),
                                ("del_games", games, "", ("venue", "attendance_text", "referees"))):
    ok = 0
    for r in random.sample(rows, 20):
        t = raw_text(r["slug"], suf)
        good = all(re.sub(r"\s+", " ", r[f]).strip() in t or r[f] == "" for f in fields)
        if name == "del_player_games":  # also check the numeric stat run appears in order
            seq = " ".join(x for x in (r["g"], r["a"], r["pts"], r["plus_minus"], r["pim"], r["sog"], r["blks"], r["fow"], r["fol"], r["fo_pct"], r["shifts"], r["toi"], r["pp_toi"], r["sh_toi"]) if r["position_group"] != "Torhüter") if r["position_group"] != "Torhüter" else " ".join((r["gt"], r["saves"], r["sv_pct"], r["min"]))
            good = good and (r["player_name"] + " " in t) and (seq in t)
        ok += good
    res[name] = ok
print("8 spot-check 20 random rows vs raw page text:", res)
# season tables spot check
res = {}
for name, fn, key in (("del_player_season", "playerstats_basis", "player"), ("del_goalie_season", "goaliestats_basis", "player"), ("del_attendance", "zuschauer", "team"),
                      ("del_team_shots", "teamstats_schuesse", "team"), ("del_standings", "tabelle", "team"), ("del_schedule", "spielplan", "home_team")):
    rows = [r for r in rd(name) if (name != "del_standings" or r["source_page"].endswith("tabelle")) and (name != "del_schedule" or r["source_page"].endswith("spielplan"))]
    ok = 0
    for r in random.sample(rows, min(20, len(rows))):
        t = gzip.open(os.path.join(RAW, "www.del.org_" + r["source_page"] + ".gz"), "rt", encoding="utf-8", errors="replace").read()
        t = re.sub(r"<[^>]+>", " ", t)
        t = re.sub(r"\s+", " ", H.unescape(t))
        if name in ("del_player_season", "del_goalie_season"):
            last, first = [x.strip() for x in r["player"].split("|")] if "|" in r["player"] else (r["player"], "")
            vals = [r[k] for k in (("jersey_no", "player") if False else ("jersey_no",))]
            ok += (last in t and (first in t)) and r["jersey_no"] in t
        elif name == "del_schedule":
            ok += (r["home_team"] in t and r["away_team"] in t and (r["result_text"].replace(":", " : ") in t or r["result_text"] in t or r["result_text"] == ""))
        else:
            ok += all(str(v) in t for k, v in r.items() if k in ("team", "gp", "gf", "ga", "home_games", "attendance_total_text", "s_plus", "sog_plus") and v)
    res[name] = "%d/%d" % (ok, min(20, len(rows)))
print("   season tables:", res)

# 9 every non-empty stat run of every del_player_games row appears verbatim (in order) in the raw boxscore text (backup goalies are listed with no stats)
cache = {}
bad = empty = 0
for r in pg:
    if r["slug"] not in cache:
        cache = {r["slug"]: raw_text(r["slug"], "_boxscore")}
    t = cache[r["slug"]]
    seq = " ".join((r["g"], r["a"], r["pts"], r["plus_minus"], r["pim"], r["sog"], r["blks"], r["fow"], r["fol"], r["fo_pct"], r["shifts"], r["toi"], r["pp_toi"], r["sh_toi"])) if r["position_group"] != "Torhüter" else " ".join((r["gt"], r["saves"], r["sv_pct"], r["min"]))
    if not seq.strip():
        empty += 1
        continue
    if seq not in t or r["player_name"] not in t:
        bad += 1
print("9 del_player_games: all %d rows with stats found verbatim in raw boxscore text, failures %d (goalies listed without stats: %d)" % (len(pg) - empty, bad, empty))
