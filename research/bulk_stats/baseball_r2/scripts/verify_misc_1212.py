"""Verification for the 12 Dec 2026 gap-fill tables: internal consistency + 20 random records re-read from raw by an independent text method."""
import csv, gzip, os, random, re, html, json, sys, collections
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2"
os.chdir(B); random.seed(1212)
def tbl(n):
    p = f"data/{n}.csv.gz"
    return list(csv.DictReader(gzip.open(p, "rt", newline="", encoding="utf-8"))) if os.path.exists(p) else list(csv.DictReader(open(f"data/{n}.csv", newline="", encoding="utf-8")))
def rawtext(url, receipts, enc="utf-8"):
    for r in csv.DictReader(open(receipts, newline="", encoding="utf-8")):
        if r["url"] == url and r["raw_path"] and r["http_status"] == "200":
            return gzip.open(r["raw_path"]).read().decode(enc, "replace")
def flat(t): return re.sub(r"(\|\s*)+", "|", re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "|", re.sub(r"<script.*?</script>", "", t, flags=re.S))).replace("\xa0", " ")))
def report(name, ok, n=20, extra=""): print(f"{name}: {ok}/{n} {extra}")
# ---- Big6
if os.path.exists("data/big6_batting_box.csv.gz"):
    bat = [r for r in tbl("big6_batting_box") if r["is_team_total"] == "0"]; pit = tbl("big6_pitching_box"); gm = tbl("big6_games")
    tot = {(r["game_id"], r["side"]): r for r in tbl("big6_batting_box") if r["is_team_total"] == "1"}
    ptot = {(r["game_id"], r["side"]): r for r in pit if r["is_team_total"] == "1"}
    sumbad = n = 0
    for (g, s), t in tot.items():
        rows = [r for r in bat if False]
    agg = collections.defaultdict(lambda: [0, 0, 0, 0, 0])
    for r in bat:
        a = agg[(r["game_id"], r["side"])]
        for i, c in enumerate(("ab", "h", "rbi", "so", "bb")): a[i] += int(r[c] or 0)
    for k, t in tot.items():
        if k in agg:
            n += 1; sumbad += agg[k] != [int(t[c] or 0) for c in ("ab", "h", "rbi", "so", "bb")]
    print(f"big6 batting rows sum to printed team total: {n-sumbad}/{n} sides")
    # batting vs opposing pitcher totals (H, SO, BB)
    n = bad = 0
    for (g, s), t in tot.items():
        o = ptot.get((g, "home" if s == "away" else "away"))
        if o: n += 1; bad += (t["h"], t["so"], t["bb"]) != (o["h"], o["so"], o["bb"])
    print(f"big6 batting H/SO/BB vs opposing pitchers' totals: {n-bad}/{n}", "(crosswise: batting side vs the other side's pitching totals)")
    ok = 0
    for r in random.sample(bat, 20):
        t = flat(rawtext(r["source_url"], "raw/big6_1212/RECEIPTS.csv"))
        if re.search(r"\|\s*" + re.escape(r["player"]) + r"\s*\|[^|]*\|\s*" + r["ab"] + r"\s*\|\s*" + r["h"] + r"\s*\|\s*" + r["rbi"] + r"\s*\|\s*" + r["so"] + r"\s*\|\s*" + r["bb"] + r"\s*\|", t): ok += 1
    report("big6 batting rows re-read from raw html", ok)
# ---- KBO
if os.path.exists("data/kbo_player_gamelog_2026.csv.gz") or os.path.exists("data/kbo_player_gamelog_2026.csv"):
    gl = tbl("kbo_player_gamelog_2026"); ok = 0
    for r in random.sample([x for x in gl if x["kind"] == "hitter"], 10) + random.sample([x for x in gl if x["kind"] == "pitcher"], 10):
        t = flat(rawtext(r["source_url"], "raw/kbo_players_1212/RECEIPTS.csv"))
        mmdd = r["game_date"][5:].replace("-", ".")
        pat = (r"\|\s*" + re.escape(mmdd) + r"\s*\|\s*" + re.escape(r["opp"]) + r"\s*\|[^|]*\|\s*" + r["ab"] + r"\s*\|\s*" + r["r"] + r"\s*\|\s*" + r["h"] + r"\s*\|") if r["kind"] == "hitter" else \
              (r"\|\s*" + re.escape(mmdd) + r"\s*\|\s*" + re.escape(r["opp"]) + r"\s*\|(?:[^|]*\|){1,2}\s*" + r["pa"] + r"\s*\|\s*" + re.escape(r["ip"]) + r"\s*\|\s*" + r["h"] + r"\s*\|")
        if re.search(pat, t): ok += 1
    report("kbo 2026 game-log rows re-read from raw", ok)
    car = tbl("kbo_player_career_by_year"); ok = 0
    for r in random.sample(car, 20):
        t = flat(rawtext(r["source_url"], "raw/kbo_players_1212/RECEIPTS.csv"))
        if re.search(r"\|\s*" + r["year"] + r"\s*\|\s*" + re.escape(r["team"]) + r"\s*\|[^|]*\|\s*" + r["g"] + r"\s*\|", t): ok += 1
    report("kbo career-by-year rows re-read from raw", ok)
    # season totals vs sum of game logs for hitters with a full log (AB, H)
    s = collections.defaultdict(lambda: [0, 0, 0]); 
    for r in gl:
        if r["kind"] == "hitter": a = s[r["pcode"]]; a[0] += int(r["ab"] or 0); a[1] += int(r["h"] or 0); a[2] += 1
    st = {r["pcode"]: r for r in tbl("kbo_team_player_season_2026_batting")}
    n = good = 0
    for pc, a in s.items():
        if pc in st and st[pc].get("ab"): n += 1; good += (a[0], a[1]) == (int(st[pc]["ab"]), int(st[pc]["h"]))
    print(f"kbo 2026 hitters: sum of game-log AB,H == team-page season AB,H: {good}/{n} players")
# ---- Cuba
if os.path.exists("data/cuba_sn_player_season_batting.csv"):
    cb = tbl("cuba_sn_player_season_batting"); ok = 0
    for r in random.sample(cb, 20):
        t = flat(rawtext(r["source_url"], "raw/cuba_1212/RECEIPTS.csv", "latin-1"))
        if re.search(re.escape(r["jugador"].encode("utf-8").decode("latin-1") if False else r["jugador"]) + r"[ |]*\|\s*" + r["vb"] + r"\s*\|\s*" + r["c"] + r"\s*\|\s*" + r["h"] + r"\s*\|", t): ok += 1
    report("cuba batting rows re-read from raw html", ok)
    bad = sum(1 for r in cb if int(r["h"]) > int(r["vb"])); print("cuba rows with H > AB:", bad, "of", len(cb))
# ---- NCAA
if os.path.exists("data/ncaa_baseball_scoreboard_games.csv.gz"):
    nc = tbl("ncaa_baseball_scoreboard_games"); ok = 0
    for r in random.sample(nc, 20):
        j = json.loads(gzip.open([x["raw_path"] for x in csv.DictReader(open("raw/ncaa_1212/RECEIPTS.csv", newline="", encoding="utf-8")) if x["url"] == r["source_url"]][0]).read())
        for g in j["games"]:
            if g["game"]["gameID"] == r["ncaa_game_id"] and g["game"]["home"]["score"] == r["home_score"] and g["game"]["away"]["score"] == r["away_score"]: ok += 1; break
    report("ncaa games re-read from raw json", ok)
    fin = [r for r in nc if r["game_state"] == "final" and r["final_message"].startswith("FINAL") and r["home_score"] != "" and r["away_score"] != ""]
    bad = sum(1 for r in fin if (int(r["home_score"]) > int(r["away_score"])) != (r["home_winner"] == "True") and r["home_score"] != r["away_score"]); print("ncaa final games where winner flag disagrees with score:", bad, "of", len(fin))
# ---- GSA
if os.path.exists("data/gsa_baseball_batting_box.csv.gz"):
    gb = tbl("gsa_baseball_batting_box"); gt = {(r["match_id"], r["team"]): r for r in tbl("gsa_baseball_team_box") if r["kind"] == "batting"}
    agg = collections.defaultdict(lambda: [0, 0, 0, 0, 0, 0])
    for r in gb:
        a = agg[(r["match_id"], r["team"])]
        for i, c in enumerate(("ab", "r", "h", "rbi", "bb", "so")): a[i] += int(r[c] or 0)
    n = bad = 0
    for k, t in gt.items():
        if k in agg: n += 1; bad += agg[k] != [int(t[c] or 0) for c in ("ab", "r", "h", "rbi", "bb", "so")]
    print(f"gsa batting rows sum to printed team total: {n-bad}/{n} team-matches")
    gm = {r["match_id"]: r for r in tbl("gsa_baseball_games")}; bad = n = 0
    for (m, tm), t in gt.items():
        g = gm.get(m)
        if g and g["away_runs"] != "":
            n += 1; want = g["away_runs"] if tm == g["away_team"] else g["home_runs"]; bad += want != t["r"]
    print(f"gsa team batting runs == scoreboard runs: {n-bad}/{n} (mismatching matches are flagged box_runs_match_scoreboard=0 in gsa_baseball_games)")
    ok = 0
    for r in random.sample(gb, 20):
        t = flat(rawtext(r["source_url"], "raw/gsa_1212/RECEIPTS.csv"))
        if re.search(re.escape(r["player"]) + r"[^|]*\|[^|]*\|?\s*" + r["ab"] + r"\s*\|\s*" + r["r"] + r"\s*\|\s*" + r["h"] + r"\s*\|\s*" + r["rbi"] + r"\s*\|", t): ok += 1
    report("gsa batting rows re-read from raw html", ok)
