"""Rugby League Project pages (raw/rlp_gaps_1212, original, robots ALLOWED) -> rlpx_* tables for competitions not in rugby_r2/league (Super League, Women's SL, League 1,
Women's Challenge Cup, 1895 Cup, internationals, World Cups, Pacific Cup/Bowl, State of Origin, NSWRL/QRL Women's, Magic Weekend, WCC, Las Vegas, Charity Shield, All Stars, PM XIII).
Offline & re-runnable. Uses the same page parser as rugby_r2/league/scripts/parse_rlp.py (imported read-only). Matches dated after 2026-12-09 dropped."""
import sys, os, csv, gzip, collections, importlib.util
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats"
ROOT = B + "/rugby_league"
spec = importlib.util.spec_from_file_location("parse_rlp_mod", B + "/rugby_r2/league/scripts/parse_rlp.py")
pm = importlib.util.module_from_spec(spec); spec.loader.exec_module(pm)
sys.path.insert(0, B + "/american_football_r2/scripts")
import extract_common as ec
DATA = ROOT + "/data"
idx = {r["match_id"]: r for r in csv.DictReader(open(DATA + "/_rlp_gaps_index_1212.csv"))}
pages = {}
for r in csv.DictReader(open(ROOT + "/raw/rlp_gaps_1212/RECEIPTS.csv")):
    if r["http_status"] == "200" and r["raw_path"] and (r["url"].endswith("/summary.html") or "/matches/" in r["url"]):
        pages[r["url"]] = (r["raw_path"], r["retrieved_at"])
G, P, C, E, T = [], [], [], [], []
done = set(); skipped = 0
for url, (rp, ret) in pages.items():
    t = gzip.open(os.path.join(ROOT, rp)).read().decode("utf-8", "replace")
    if 'id="match_teams"' not in t and 'id="match_info"' not in t: continue
    g, players, coaches, events = pm.parse(t, url)
    mid = g["match_id"]
    if mid not in idx or mid in done: continue
    ix = idx[mid]
    if g["date"] and g["date"] > ec.CUTOFF: skipped += 1; continue
    done.add(mid)
    season = g["date"][:4] if g["date"] else ix["season"]
    if int(season) < 2021: continue
    base = {"competition": ix["competition"], "season": season, "rlp_comp_id": ix["rlp_comp_id"], "match_id": mid}
    src = {"source_url": url, "source_file": rp, "retrieved_at": ret, "source_type": "original"}
    stats = g.pop("_stats"); ref_all = g.pop("referees_all")
    G.append({**base, **g, "home_penalties": stats.get("Penalties", ("", ""))[0], "away_penalties": stats.get("Penalties", ("", ""))[1],
              "home_scrums": stats.get("Scrums", ("", ""))[0], "away_scrums": stats.get("Scrums", ("", ""))[1], "referees_all": ref_all, **src})
    for side in ("home", "away"):
        i = 0 if side == "home" else 1
        T.append({**base, "side": side, "team": g[side + "_team"], "team_slug": g[side + "_team_slug"], "points": g[side + "_score"], "halftime_points": g["ht_" + side],
                  **{k.lower().replace(" ", "_"): v[i] for k, v in stats.items() if k != "Halftime Score"}, **src})
    for p in players: P.append({**base, "team": g[p["side"] + "_team"], **p, **src})
    for c in coaches: C.append({**base, "team": g[c["side"] + "_team"], **c, **src})
    for e in events: E.append({**base, "team": g[e["side"] + "_team"], **e, **src})
def hdr(rows):
    h = []
    for r in rows:
        for k in r:
            if k not in h: h.append(k)
    pr = ["source_url", "source_file", "retrieved_at", "source_type"]
    return [k for k in h if k not in pr] + pr
for name, rows in (("rlpx_games", G), ("rlpx_team_game_stats", T), ("rlpx_player_game_stats", P), ("rlpx_coaches", C), ("rlpx_scoresheet_events", E)):
    if rows:
        h = hdr(rows); ec.write_table(DATA, name, h, [[r.get(k, "") for k in h] for r in rows])
cov = collections.defaultdict(lambda: [0, 0, 0])
for g in G: cov[(g["competition"], g["season"])][0] += 1
pc = collections.Counter(p["match_id"] for p in P)
for g in G:
    if pc[g["match_id"]]: cov[(g["competition"], g["season"])][1] += 1
for p in P: cov[(p["competition"], p["season"])][2] += 1
tot = collections.Counter((x["competition"], x["season"]) for x in idx.values())
ec.write_table(DATA, "rlpx_coverage", ["competition", "season", "matches_in_rlp_listing", "matches_parsed", "matches_with_lineups", "player_rows"],
               [[c, s_, tot[(c, s_)], v[0], v[1], v[2]] for (c, s_), v in sorted(cov.items())])
print("index", len(idx), "parsed", len(done), "after cutoff", skipped, "missing", len(set(idx) - done))
