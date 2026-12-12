#!/usr/bin/env python3
"""NRL 2021 'score 0-0' issue (gap fill 12 Dec 2026). Offline. In data/nrlcom_matches.csv three NRL 2021 matches (R7 Storm v Warriors, R13 Knights v Eels, R19 Cowboys v Storm)
come from nrl.com FullTime JSON whose team scores, half-time scores and tries/goals timeline are empty/0 (re-fetched 12 Dec 2026: same, JSON 'updated' 2026-03-30; raw/nrl_recheck_1212).
The same JSON's player stats carry points. This script lists every nrlcom match whose nrl.com score does not equal the sum of player 'points' per side, with the Rugby League Project
score of the linked match (rlp_match_id) beside it, and flags whether RLP equals the player-points sum. It changes no existing table.
Output: data/nrlcom_score_check_1212.csv. Run: python3 -I scripts/extract_nrl_score_fix_1212.py"""
import csv, collections, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = os.path.join(ROOT, "data")
M = {r["nrl_match_id"]: r for r in csv.DictReader(open(D + "/nrlcom_matches.csv"))}
G = {r["match_id"]: r for r in csv.DictReader(open(D + "/games.csv"))}
pts = collections.defaultdict(float)
for r in csv.DictReader(open(D + "/nrlcom_player_match_stats.csv")):
    try: pts[(r["nrl_match_id"], r["side"])] += float(r.get("points") or 0)
    except ValueError: pass
rows = []; n = 0
for mid, m in M.items():
    for side in ("home", "away"):
        n += 1; p = pts.get((mid, side)); s = float(m[side + "_score"] or 0)
        if p is not None and abs(p - s) > 0.01:
            g = G.get(m["rlp_match_id"], {})
            rlp = g.get(side + "_score", "")
            rows.append([m["competition"], m["season"], mid, m["rlp_match_id"], m["round"], m["home_team"], m["away_team"], side, m[side + "_score"], int(p), rlp,
                         "yes" if rlp != "" and abs(float(rlp) - p) < 0.01 else "no", m["source_url"], "nrl.com JSON + Rugby League Project (both original)"])
with open(D + "/nrlcom_score_check_1212.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["competition", "season", "nrl_match_id", "rlp_match_id", "round", "home_team", "away_team", "side", "nrlcom_score", "player_points_sum", "rlp_score", "rlp_equals_player_points", "source_url", "sources"]); w.writerows(rows)
print("team-matches checked", n, "differences", len(rows), "RLP equals player points in", sum(1 for r in rows if r[11] == "yes"))
for r in rows: print(r[:12])
