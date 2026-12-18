"""LFA (Mexico) 2026 tables from raw/lfa_1212 (stats.lfa.mx REST). Offline. Drops tickets/tv/stream fields. Tables: lfa_games, lfa_player_game_stats, lfa_team_game_stats, lfa_roster, lfa_standings."""
import sys, os, csv, gzip, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import extract_common as ec
DATA = os.path.join(ROOT, "data"); RAW = os.path.join(ROOT, "raw", "lfa_1212")
rec = {}
for r in csv.DictReader(open(os.path.join(RAW, "RECEIPTS.csv"))):
    if r["http_status"] == "200": rec[r["url"]] = r
def load(u):
    r = rec[u]; return json.loads(gzip.open(os.path.join(ROOT, r["raw_path"])).read()), r
H = "https://stats.lfa.mx/wp-json/lfa/v1/"
games, _ = load(H + "games?season=2026")
roster, rr = load(H + "roster")
rost = {(x["player_id"]): x for x in roster}
prov = lambda u: {"source_url": u, "retrieved_at": rec[u]["retrieved_at"], "source_type": "original"}
G = []; P = []; T = []
for g in games:
    if not g["game_date"] or g["game_date"][:10] > ec.CUTOFF or g["home_score"] is None: continue
    u = H + f"games?season=2026"
    G.append({"game_id": g["game_id"], "season": g["season"], "week": g["week"], "game_date_local": g["game_date"], "home_team_id": g["home_team_id"], "home_team": g["home_team"],
              "home_team_abbr": g["home_team_abbr"], "home_score": g["home_score"], "away_team_id": g["away_team_id"], "away_team": g["away_team"], "away_team_abbr": g["away_team_abbr"],
              "away_score": g["away_score"], "venue": g["venue"], "status": g["status"], "game_url": g["url"], **prov(u)})
    us = H + f"game-stats?game_id={g['game_id']}"
    rows, _ = load(us)
    for x in rows:
        ro = rost.get(x["player_id"], {})
        P.append({**{k: v for k, v in x.items() if not ec.banned(k)}, "birth_nationality": ro.get("nationality", ""), "college": ro.get("college", ""), "college_division": ro.get("division", ""),
                  "height_m": ro.get("height", ""), "weight_kg": ro.get("weight", ""), **prov(us)})
    ut = H + f"game-team-stats?game_id={g['game_id']}"
    d, _ = load(ut)
    sb = d["scoreboard"]
    for side in ("home", "away"):
        T.append({"game_id": g["game_id"], "season": g["season"], "side": side, "team_id": sb[side]["team_id"], "team": sb[side]["team"], "team_abbr": sb[side]["abbr"],
                  "points": sb[side]["total"], "touchdowns": sb[side]["td"], **{f"q{i+1}": q for i, q in enumerate(sb[side]["quarters"])}, "ot": sb[side]["ot"],
                  **{st["stat"]: st[side] for st in d["stats"]}, **prov(ut)})
def wt(name, h, rows):
    ec.write_table(DATA, name, h, [[r.get(k, "") for k in h] for r in rows])
def hdr(rows):
    h = []
    for r in rows:
        for k in r:
            if k not in h: h.append(k)
    pr = ["source_url", "retrieved_at", "source_type"]
    return [k for k in h if k not in pr] + pr
wt( "lfa_games", hdr(G), G)
wt( "lfa_player_game_stats", hdr(P), P)
wt( "lfa_team_game_stats", hdr(T), T)
R = [{**{k: v for k, v in x.items() if not ec.banned(k)}, **prov(H + "roster")} for x in roster]
wt( "lfa_roster_2026", hdr(R), R)
st, _ = load(H + "standings?season=2026")
S = [{**{k: v for k, v in x.items() if not ec.banned(k)}, **prov(H + "standings?season=2026")} for x in st]
wt( "lfa_standings_2026", hdr(S), S)
print(len(G), len(P), len(T), len(R), len(S))
