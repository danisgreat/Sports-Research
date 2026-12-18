import csv, gzip, os, random, collections, html
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = ROOT + "/data/"
rd = lambda n: list(csv.DictReader(open(D + n, newline="", encoding="utf-8")))
G, P = rd("rlpx_games.csv"), rd("rlpx_player_game_stats.csv")
pts = collections.defaultdict(int)
def i(x):
    try: return int(float(x))
    except (ValueError, TypeError): return 0
for p in P:
    pts[(p["match_id"], p["side"])] += 4 * i(p["tries"]) + 2 * i(p["goals"]) + i(p["field_goals"]) + 2 * i(p["field_goals_2pt"])
ok = n = 0
for g in G:
    if g["home_score"] in ("", None) or g["status"] not in ("Completed", "Played", "Full time", ""): pass
    try: hs, as_ = int(g["home_score"]), int(g["away_score"])
    except ValueError: continue
    n += 1; ok += pts[(g["match_id"], "home")] == hs and pts[(g["match_id"], "away")] == as_
print("matches where tries*4+goals*2+field goals (1 / 2pt) summed from lineups == final score:", ok, "of", n)
print("by competition (equal/total):", {c: f"{sum(1 for g in G if g['competition']==c and pts[(g['match_id'],'home')]==i(g['home_score']) and pts[(g['match_id'],'away')]==i(g['away_score']))}/{sum(1 for g in G if g['competition']==c)}" for c in sorted(set(g['competition'] for g in G))})
random.seed(13); good = 0
for p in random.sample(P, 20):
    raw = gzip.open(ROOT + "/" + p["source_file"]).read().decode("utf-8", "replace")
    good += (f"/players/{p['player_id']}" in raw or str(p["player_id"]) in raw) and (html.escape(p["player"].split()[-1].title(), quote=False) in raw or p["player"].split()[-1][:4].lower() in raw.lower())
print("20 random player rows: player id and surname present in raw page:", good, "/ 20")
