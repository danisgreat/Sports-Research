"""Verify rp_gap_* and reurope_* tables (offline). Usage: cd rugby_r2 && python3 -I scripts/gap1212/verify_gap_1212.py > gap_1212/verify.log"""
import os, sys, csv, gzip, random, re, collections, html
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from crawl_rugbypass_bfs import jsobj
D = os.path.join(ROOT, "gap_1212", "data")
def rd(n):
    for p in (n, n + ".gz"):
        f = os.path.join(D, p)
        if os.path.exists(f):
            return list(csv.DictReader(gzip.open(f, "rt", encoding="utf-8") if p.endswith(".gz") else open(f, encoding="utf-8")))
    return []
random.seed(1212)
G = rd("rp_gap_games.csv"); P = rd("rp_gap_player_game_stats.csv"); E = rd("rp_gap_scoring_events.csv"); T = rd("rp_gap_team_game_stats.csv")
print("RugbyPass gap: games", len(G), "player rows", len(P), "events", len(E), "team rows", len(T))
print("duplicate game ids:", len(G) - len({g["game_id"] for g in G}))
print("kickoff after 2026-12-09:", sum(1 for g in G if g["kickoff_utc"][:10] > "2026-12-09"), "before 2021:", sum(1 for g in G if g["kickoff_utc"][:4] < "2021"))
print("games with lineups:", sum(g["has_lineups"] == "True" for g in G), "of", len(G))
# score vs events
PTS = {"try": 5, "conversion": 2, "penalty": 3, "drop-goal": 3}
ev = collections.defaultdict(lambda: collections.Counter())
for e in E:
    if e["event"] in PTS: ev[e["game_id"]][e["side"]] += PTS[e["event"]]
ok = bad = nov = 0; badl = []
for g in G:
    if g["game_id"] not in ev: nov += 1; continue
    h, a = int(g["home_score"] or -1), int(g["away_score"] or -1)
    if ev[g["game_id"]]["home"] == h and ev[g["game_id"]]["away"] == a: ok += 1
    else: bad += 1; badl.append((g["game_id"], h, a, ev[g["game_id"]]["home"], ev[g["game_id"]]["away"]))
print(f"score == sum of scoring events (5/2/3/3): {ok} equal, {bad} differ, {nov} games without events; first differing {badl[:5]}")
ps = collections.Counter()
for p in P:
    if p["points"] not in ("", None): ps[(p["game_id"], p["side"])] += int(float(p["points"]))
sc = {(g["game_id"], s): int(g[s + "_score"] or -1) for g in G for s in ("home", "away")}
cmp_ = [(k, v, sc[k]) for k, v in ps.items() if k in sc]
print("sum(player points) == team score:", sum(1 for k, v, s in cmp_ if v == s), "of", len(cmp_), "team-games with player points")
# 20 random player rows vs raw
rc = {}
for r in csv.DictReader(open(os.path.join(ROOT, "raw", "gap_rp", "RECEIPTS.csv"))):
    if r["http_status"] == "200" and "?g=" in r["url"]: rc[r["url"].split("?g=")[1]] = r["raw_path"]
sample = random.sample(P, min(20, len(P))); good = 0
for p in sample:
    try:
        t = gzip.open(os.path.join(ROOT, rc[p["game_id"]])).read().decode("utf8", "replace")
        g = jsobj(t, "game", "{"); s = jsobj(t, "stats", "{") or {}
        pl = [x for x in (g.get("homePlayers") or []) + (g.get("awayPlayers") or []) if str(x.get("id")) == p["player_id"]]
        tot = {}
        for key, lst in ((s.get("playerStats") or {}).get("stats") or {}).items():
            if isinstance(lst, list):
                for it in lst:
                    if (it.get("link") or "").rstrip("/").rsplit("/", 1)[-1] == p["player_uri"]: tot[key] = it.get("total")
        c = bool(pl) and str(pl[0].get("fname")) == p["player"]
        for k in ("points", "tries", "total_tackles"):
            if p.get(k, "") != "" and k in tot: c = c and str(tot[k]) == str(p[k])
        good += c
    except Exception as e:
        print("  sample error", p["game_id"], e)
print(f"20 random player rows re-read from raw: {good}/{len(sample)}")
# Rugby Europe
RG = rd("reurope_games.csv"); RL = rd("reurope_lineups.csv"); RS = rd("reurope_team_stats.csv"); RO = rd("reurope_staff_officials.csv")
print("Rugby Europe: games", len(RG), "lineup rows", len(RL), "stat rows", len(RS), "staff/officials", len(RO))
if RG:
    print("dup game ids:", len(RG) - len({g["game_id"] for g in RG}), "after cutoff:", sum(1 for g in RG if g["kickoff_utc"][:10] > "2026-12-09"))
    cnt = collections.Counter(r["game_id"] for r in RL)
    print("games with a squad:", len(cnt), "of", len(RG), "; squads of 46 rows:", sum(1 for v in cnt.values() if v == 46), "; other sizes", collections.Counter(v for v in cnt.values() if v != 46).most_common(5))
    st = {(r["game_id"]): {r2["stat"]: r2 for r2 in []} for r in RG}
    sd = collections.defaultdict(dict)
    for r in RS: sd[r["game_id"]][r["stat"]] = r
    m = n = 0
    for g in RG:
        s = sd.get(g["game_id"], {}).get("score")
        if s and g["home_score"] != "":
            n += 1; m += (s["home"] == g["home_score"] and s["away"] == g["away_score"])
    print("banner score == stats-tab score:", m, "of", n)
    # 20 random
    rcp = {}
    for r in csv.DictReader(open(os.path.join(ROOT, "raw", "reurope_1212", "RECEIPTS.csv"))):
        if r["http_status"] == "200": rcp[r["url"]] = r["raw_path"]
    samp = random.sample(RL, min(20, len(RL))); good = 0
    for l in samp:
        t = gzip.open(os.path.join(ROOT, rcp[l["source_url"]])).read().decode("utf8", "replace")
        names = [re.sub(r"\s+", " ", html.unescape(x)).strip() for x in re.findall(r'count__number">' + re.escape(str(l["shirt_number"])) + r'</span>\s*<span class="c-table__count__text">([^<]*)<', t)]
        if l["shirt_number"] == "": names = [re.sub(r"\s+", " ", html.unescape(x)).strip() for x in re.findall(r'count__text">([^<]*)<', t)]
        ok_ = l["player"] in names; good += ok_
        if not ok_: print("  MISMATCH", repr(l["player"]), l["shirt_number"], names, l["source_url"])
    print(f"20 random Rugby Europe lineup rows re-read from raw: {good}/{len(samp)}")
    samp = random.sample(RG, min(20, len(RG))); good = 0
    for g in samp:
        t = gzip.open(os.path.join(ROOT, rcp[g["source_url"]])).read().decode("utf8", "replace")
        sc = re.search(r"data-game-score-home>([^<]*)</span>\s*-\s*<span data-game-score-away>([^<]*)<", t)
        good += bool(sc) and sc.group(1).strip() == g["home_score"] and sc.group(2).strip() == g["away_score"]
    print(f"20 random Rugby Europe game scores re-read from raw: {good}/{len(samp)}")
