"""Verification of the 'Extra fields (12 Dec 2026)' RugbyPass tables (rugby_union and rugby_r2 share this script).
Consistency checks against the folder's own existing tables + 20 random-record spot checks per table against the raw page.
Raw pages are read as text and the embedded JSON objects are parsed with json.loads only (nothing is executed).
Rerun: cd <folder> && python3 -I scripts/verify_extra_1212.py     (writes data/verify_extra_1212.log)"""
import collections, csv, gzip, json, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crawl_rugbypass_bfs import jsobj

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
random.seed(1212)
OUT = []


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s); OUT.append(s)


def rd(name):
    p = os.path.join(DATA, name)
    if not os.path.exists(p) and os.path.exists(p + ".gz"):
        p += ".gz"
    if not os.path.exists(p):
        return []          # table not written for this folder (no rows)
    f = gzip.open(p, "rt", newline="", encoding="utf-8") if p.endswith(".gz") else open(p, newline="", encoding="utf-8")
    return list(csv.DictReader(f))


rec = {r["url"]: r for r in csv.DictReader(open(os.path.join(ROOT, "RECEIPTS.csv"))) if r["http_status"] == "200"}
_cache = {}


def page(url):
    if url not in _cache:
        if len(_cache) > 60: _cache.clear()
        t = gzip.open(os.path.join(ROOT, rec[url]["raw_path"])).read().decode("utf-8", "replace")
        _cache[url] = (jsobj(t, "game", "{"), jsobj(t, "stats", "{"))
    return _cache[url]


G = rd("games.csv"); GX = rd("games_extra.csv"); TX = rd("team_game_extra.csv"); K = rd("key_events.csv"); SB = rd("sinbin_ends.csv")
SUB = rd("substitutions.csv"); C = rd("commentary.csv"); PX = rd("player_game_extra.csv"); T = rd("team_game_stats.csv"); E = rd("scoring_events.csv")
log("folder", os.path.basename(ROOT), "rows: games", len(G), "games_extra", len(GX), "team_game_extra", len(TX), "key_events", len(K),
    "sinbin_ends", len(SB), "substitutions", len(SUB), "commentary", len(C), "player_game_extra", len(PX))
log("same game_id set in games.csv and games_extra.csv:", {r["game_id"] for r in G} == {r["game_id"] for r in GX})
log("max kickoff_utc in games.csv:", max(r["kickoff_utc"] for r in G), "(cutoff 2026-12-09)")
for nm, rows in (("games_extra", GX), ("team_game_extra", TX), ("key_events", K), ("sinbin_ends", SB), ("substitutions", SUB), ("commentary", C), ("player_game_extra", PX)):
    log(f"  provenance blank (source_url/source_sha256) in {nm}: {sum(1 for r in rows if not r['source_url'] or not r['source_sha256'])}")

# 1. final score in key events vs games.csv
gm = {r["game_id"]: r for r in G}
ke_end = {}; last_score = {}
for r in K:
    if r["event_type"] == "interval" and r["interval"] == "Match End":
        ke_end[r["game_id"]] = r["score_after"]
games_end = sum(1 for g in gm if g in ke_end)
agree = sum(1 for g, sc in ke_end.items() if sc == f"{gm[g]['home_score']}-{gm[g]['away_score']}")
log(f"key_events 'Match End' score equals games.csv home-away score: {agree}/{games_end} games ({len(gm) - games_end} games have no Match End row)")
byg = collections.defaultdict(list)
for r in K:
    if r["event_type"] not in ("interval",):
        byg[r["game_id"]].append(r)
lastok = n = 0
for g, rows in byg.items():
    top = min(rows, key=lambda r: int(r["seq"]))          # list is newest first
    n += 1
    lastok += (top["conversion_score"] or top["score_after"]) == f"{gm[g]['home_score']}-{gm[g]['away_score']}"
log(f"key_events newest non-interval event's running score (conversion_score where there is one, else score_after) equals final score: {lastok}/{n} games")
log("key_events event types:", dict(collections.Counter(r["event_type"] for r in K)))

# 2. cards in game_cards vs team_game_stats
ts = {(r["game_id"], r["side"]): r for r in T}
yk = rk = tot = 0
for r in TX:
    t = ts.get((r["game_id"], r["side"]))
    if not t or t["yellow_cards"] == "" or r["game_cards_total_yellow"] == "": continue
    tot += 1
    yk += str(r["game_cards_total_yellow"]) == str(t["yellow_cards"]); rk += str(r["game_cards_total_red"]) == str(t["red_cards"])
log(f"game_cards totals vs team_game_stats cards: yellow equal {yk}/{tot}, red equal {rk}/{tot}")

# 3. substitutions vs sub-on events
on = collections.Counter(); pairs = collections.Counter()
for r in E:
    if r["event"] == "sub-on": on[(r["game_id"], r["side"])] += 1
for r in SUB: pairs[(r["game_id"], r["side"])] += 1
keys = set(on) | set(pairs)
eq = sum(1 for k in keys if on[k] == pairs[k])
log(f"substitutions rows per game-side equal sub-on events in scoring_events: {eq}/{len(keys)} game-sides; total sub-on events {sum(on.values())} vs substitution rows {sum(pairs.values())}")
log("substitutions rows missing a player_on or player_off id:", sum(1 for r in SUB if not r["player_on_id"] or not r["player_off_id"]), "(as recorded)")

# 4. sin-bin ends vs yellow cards
yc = collections.Counter(); sbc = collections.Counter()
for r in E:
    if r["event"] == "yellow-card": yc[r["game_id"]] += 1
for r in SB: sbc[r["game_id"]] += 1
log(f"sinbin_ends rows {sum(sbc.values())} vs yellow-card events {sum(yc.values())}; games where sinbin_ends <= yellow cards: {sum(1 for g in sbc if sbc[g] <= yc[g])}/{len(sbc)}")

# 5. commentary try flags vs tries
tries = collections.Counter()
for r in T:
    if r["tries"] != "": tries[r["game_id"]] += int(float(r["tries"]))
cm = collections.Counter(); cmp_ = collections.Counter()
for r in C:
    if r["flag_try"] == "True" or r["flag_penalty_try"] == "True": cm[r["game_id"]] += 1
both = [g for g in tries if g in cm or True]
eq = sum(1 for g in tries if cm[g] == tries[g])
log(f"commentary try-flag messages per game equal team tries total: {eq}/{len(tries)} games (informational; commentary can be incomplete or duplicated)")
log("commentary rows:", len(C), "; games with commentary:", len({r['game_id'] for r in C}))

# 6. spot checks (20 random rows per table; raw page re-read through its source_url)
def spot(name, rows, check):
    smp = random.sample(rows, min(20, len(rows))); ok = 0; ex = ""
    if not rows:
        log(f"spot check {name}: table has no rows in this folder"); return
    for r in smp:
        g, s = page(r["source_url"])
        res, shown = check(r, g, s)
        ok += res; ex = ex or shown
        if not res: log("   SPOT FAIL", name, json.dumps(r)[:300], "RAW:", shown)
    log(f"spot check {name}: {ok}/{len(smp)} random rows agree with the raw page; e.g. raw {ex}")


def ev_by_id(s, eid):
    return next((e for e in (s["keyEvents"].get("eventList") or []) if e.get("id") == eid or str(e.get("id")) == eid), None)


spot("games_extra", GX, lambda r, g, s: (str(g["id"]) == r["game_id"] and ("" if g.get("roundTypeId") is None else str(g.get("roundTypeId"))) == r["round_type_id"] and str(g.get("status")) == r["status_code"] and str(g.get("compRPId")) == r["comp_rp_id"], {k: g.get(k) for k in ("id", "roundTypeId", "status", "compRPId")}))
spot("team_game_extra", TX, lambda r, g, s: ((lambda tm, c, w: (str(tm.get("wr_id")) == r["team_wr_id"] and str(tm.get("rpid")) == r["team_rpid"] and str(c.get("totalYellow", "")) == r["game_cards_total_yellow"] and str(w.get(r["side"] + "_team", {}).get("minutes", "")) == r["time_in_lead_minutes"] and str(w.get(r["side"] + "_team", {}).get("points10", "")) == r["points_last_10_min"], (tm.get("wr_id"), c, w.get(r["side"] + "_team"))))(g[r["side"] + "Team"], (s.get("gameCards") or {}).get(r["side"] + "Team") or {}, ((s.get("pointsFlow") or {}).get("wormData") or {}).get("time_in_lead") or {} if isinstance(((s.get("pointsFlow") or {}).get("wormData")), dict) else {})))
spot("key_events", K, lambda r, g, s: ((lambda e: (e is not None and str(e.get("score", "")) == r["score_after"] and str(e.get("type")) == r["event_type"] and str(e.get("time", "")) == r["time_display"] and str(e.get("player", "")) == r["player"] and str(e.get("conversionScore", "")) == r["conversion_score"], json.dumps(e)[:200]))(ev_by_id(s, r["event_id"]))))
spot("sinbin_ends", SB, lambda r, g, s: ((lambda e: (e is not None and str(e["minute"]) == r["minute"] and str(e["playerId"]) == r["player_id"] and str(e["homeScore"]) == r["home_score"], json.dumps(e)[:200]))(next((x for x in s["keyEvents"]["sinbinEnds"] if x["id"] == r["event_id"]), None))))
spot("substitutions", SUB, lambda r, g, s: ((lambda e: (e is not None and str(e["minute"]) == r["minute"] and str((e.get("subOn") or {}).get("id", "")) == r["player_on_id"] and str((e.get("subOff") or {}).get("name", "")) == r["player_off"], json.dumps(e)[:200]))(next((x for x in s["substitutions"][r["side"] + "Team"] if x["id"] == r["sub_id"] and str(x["minute"]) == r["minute"] and str(x["second"]) == r["second"]), None))))
spot("commentary", C, lambda r, g, s: ((lambda m: (m is not None and m["comment"] == r["comment"] and str(m["time"]) == r["minute"] and str(m["try"]) == r["flag_try"] and str(m["yc"]) == r["flag_yellow_card"], json.dumps(m)[:200]))(next((x for x in s["commentary"]["messages"] if str(x["id"]) == r["message_id"]), None))))
spot("player_game_extra", PX, lambda r, g, s: ((lambda p: (p is not None and str(p.get("shirt")) == r["shirt_number"] and str(p.get("pos_id")) == r["pos_id"], json.dumps({k: p[k] for k in ("id", "fname", "pos_id", "shirt") if k in p})))(next((x for x in (g.get(r["side"] + "Players") or []) if str(x.get("id")) == r["player_id"]), None))))
log("player_game_extra: rows where shirt_number differs from pos_id (as recorded):", sum(1 for r in PX if r["shirt_number"] != r["pos_id"]), "of", len(PX))
open(os.path.join(DATA, "verify_extra_1212.log"), "w").write("\n".join(OUT) + "\n")
