"""Offline extractor: Lega Basket Serie A (www.legabasket.it, source_type=original) game pages saved by dl_lba_1212.py (raw/lba_1212, the page's __NEXT_DATA__ JSON).
Tables (data/): lba_games, lba_player_box, lba_team_box (team_row = team-level rebounds/turnovers/fouls not credited to players; total = sum row printed by the source).
Only games with game_status 2 (played) and date <= 2026-12-09 are kept. ticketing_url/logo keys are dropped. val_lega / val_oer are the league's own printed per-player columns
(kept as val_lega_printed / val_oer_printed, not computed here). Run: python3 -I scripts/extract_lba_1212.py"""
import glob, gzip, json, os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import TableWriter, load_receipts, CUTOFF
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAWD = os.path.join(ROOT, "raw", "lba_1212"); DATA = os.path.join(ROOT, "data")
REC = load_receipts(RAWD)
PROV = ["source_file", "source_url", "retrieved_at", "source_type"]
GH = ["game_id", "match_datetime", "season_year", "competition_id", "competition_name", "competition_type", "competition_serie", "day_name", "game_status",
      "home_team_id", "home_team", "away_team_id", "away_team", "home_score", "away_score", "q1_home", "q1_away", "q2_home", "q2_away", "q3_home", "q3_away", "q4_home", "q4_away",
      "ot_home", "ot_away", "venue", "spectators", "home_coach", "away_coach", "referees"] + PROV
STAT = ["minutes", "seconds", "pts", "fg2_made", "fg2_att", "fg2_pct_printed", "fg3_made", "fg3_att", "fg3_pct_printed", "ft_made", "ft_att", "ft_pct_printed",
        "reb_off", "reb_def", "reb_tot", "assists", "steals_sf", "turnovers", "blocks_made", "blocks_against", "fouls_committed", "fouls_drawn", "val_lega_printed", "val_oer_printed", "plus_minus"]
SRC = ["min", "sec", "pun", "t2_r", "t2_t", "t2_perc", "t3_r", "t3_t", "t3_perc", "tl_r", "tl_t", "tl_perc", "rimbalzi_o", "rimbalzi_d", "rimbalzi_t", "ass", "sc", "palle_p",
       "stoppate_dat", "stoppate_sub", "falli_c", "falli_sf", "val_lega", "val_oer", "plus_minus"]
PH = ["game_id", "match_datetime", "competition_name", "side", "team_id", "team_name", "player_id", "player_code", "shirt_number", "player_surname", "player_name", "starter"] + STAT + ["balls_recovered"] + PROV
TH = ["game_id", "match_datetime", "competition_name", "side", "team_id", "team_name", "row_kind"] + STAT + ["balls_recovered"] + PROV
wg, wp, wt = TableWriter(DATA, "lba_games", GH), TableWriter(DATA, "lba_player_box", PH), TableWriter(DATA, "lba_team_box", TH)
def g(d, k): v = d.get(k); return "" if v is None else v
def vals(d): return [g(d, k) for k in SRC] + [g(d, "palle_r")]
checks = collections.Counter(); bad = []
for p in sorted(glob.glob(os.path.join(RAWD, "*.clean.gz"))):
    rp = os.path.relpath(p, ROOT)
    if rp not in REC: continue
    url, ts = REC[rp]
    try: d = json.loads(gzip.open(p).read())
    except Exception: checks["unparsable_or_miss"] += 1; continue
    game = d.get("props", {}).get("pageProps", {}).get("game")
    if not game: checks["no_game_data"] += 1; continue
    m = game["match"]
    if str(m.get("game_status")) != "2": checks["not_played"] += 1; continue
    dt = str(m["match_datetime"])
    if dt[:10] > CUTOFF: checks["after_cutoff"] += 1; continue
    sc = game.get("scores") or {}
    if not sc.get("ht") or not sc.get("vt"): checks["no_scores"] += 1; continue
    prov = [os.path.basename(p), url, ts, "original"]
    refs = "; ".join(f"{r.get('name','')} {r.get('surname','')}".strip() for r in game.get("referees") or [])
    wg.write([m["id"], dt, m.get("year", ""), m.get("championship_id", ""), m.get("competition_name", ""), m.get("competition_type", ""), m.get("competition_serie", ""), m.get("day_name", ""), m.get("game_status", ""),
              m["h_team_id"], m["h_team_name"], m["v_team_id"], m["v_team_name"], m["home_final_score"], m["visitor_final_score"],
              m.get("q1_hs", ""), m.get("q1_vs", ""), m.get("q2_hs", ""), m.get("q2_vs", ""), m.get("q3_hs", ""), m.get("q3_vs", ""), m.get("q4_hs", ""), m.get("q4_vs", ""), m.get("ot_hs", ""), m.get("ot_vs", ""),
              m.get("plant_name", ""), m.get("spectators", ""), m.get("home_coach_fullname", ""), m.get("visitor_coach_fullname", ""), refs] + prov)
    checks["games"] += 1
    for side, key, tid, tn, score in (("home", "ht", m["h_team_id"], m["h_team_name"], m["home_final_score"]), ("away", "vt", m["v_team_id"], m["v_team_name"], m["visitor_final_score"])):
        blk = sc[key]; psum = 0
        for r in blk.get("rows") or []:
            wp.write([m["id"], dt, m.get("competition_name", ""), side, tid, tn, g(r, "player_id"), g(r, "player_code"), g(r, "player_num"), g(r, "player_surname"), g(r, "player_name"), g(r, "sf")] + vals(r) + prov)
            psum += r.get("pun") or 0; checks["player_rows"] += 1
        if blk.get("team"): wt.write([m["id"], dt, m.get("competition_name", ""), side, tid, tn, "team_row"] + vals(blk["team"]) + prov)
        if blk.get("totals"): wt.write([m["id"], dt, m.get("competition_name", ""), side, tid, tn, "total"] + vals(blk["totals"]) + prov)
        checks["sides"] += 1
        tot = (blk.get("totals") or {}).get("pun")
        if psum == score: checks["players_sum_eq_final"] += 1
        else: bad.append((m["id"], side, psum, score))
        if tot == score: checks["total_row_eq_final"] += 1
for w in (wg, wp, wt): w.close()
print(dict(checks)); print("discrepancies (kept as recorded):", len(bad), bad[:8])
