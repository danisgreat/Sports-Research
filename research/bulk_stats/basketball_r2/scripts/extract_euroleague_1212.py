"""Offline extractor: EuroLeague (E) and EuroCup (U) 2020-21 .. 2026-27 from raw/euroleague_1212 (source_type=original; league feeds
api-live.euroleague.net v2 game list and live.euroleague.net/api Boxscore). Values as recorded by the feed; no derived columns
('valuation' is the feed's own PIR figure, printed per player and team). No odds/price/fantasy fields exist in these feeds.
Tables (data/): euroleague_games, euroleague_box_info, euroleague_player_box, euroleague_team_box, [euroleague_plays, euroleague_shots if downloaded].
Run: python3 -I scripts/extract_euroleague_1212.py"""
import csv, glob, gzip, json, os, re, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import TableWriter, load_receipts, CUTOFF
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAWD = os.environ.get("EL_RAWD") or os.path.join(ROOT, "raw", "euroleague_1212"); DATA = os.environ.get("EL_DATA") or os.path.join(ROOT, "data")
REC = load_receipts(RAWD)   # raw_path -> (url, retrieved_at)
def season_label(sc): y = int(sc[1:]); return f"{y}-{str(y + 1)[2:]}"
COMP = {"E": "EuroLeague", "U": "EuroCup"}
def jload(p):
    with gzip.open(p) as f: return json.loads(f.read())
def g(d, *ks):
    for k in ks:
        if not isinstance(d, dict): return ""
        d = d.get(k)
    return "" if d is None else d
# ---- games from the v2 list
GH = ["competition", "competition_name", "season_code", "season", "game_code", "identifier", "game_id_uuid", "phase_code", "phase_name", "group_name", "round", "round_name",
      "game_date_utc", "game_date_local", "confirmed_date", "home_code", "home_name", "home_score", "home_q1", "home_q2", "home_q3", "home_q4", "home_extra_periods",
      "away_code", "away_name", "away_score", "away_q1", "away_q2", "away_q3", "away_q4", "away_extra_periods", "winner_code", "audience", "referee1", "referee2", "referee3",
      "referee4", "venue_name", "venue_code", "venue_capacity", "neutral_venue", "game_status", "source_file", "source_url", "retrieved_at", "source_type"]
games = {}   # (season_code, game_code) -> row
wg = TableWriter(DATA, "euroleague_games", GH)
n_g = 0
for p in sorted(glob.glob(os.path.join(RAWD, "api-live.euroleague.net_v2_*_games*.gz"))):
    rp = os.path.relpath(p, ROOT)
    if rp not in REC: continue
    url, ts = REC[rp]
    for x in jload(p)["data"]:
        if not x.get("played") or (x.get("utcDate") or x.get("date") or "9")[:10] > CUTOFF: continue
        sc = x["season"]["code"]; loc, rd = x["local"], x["road"]
        def part(t, i): return g(t, "partials", f"partials{i}")
        row = [x["season"]["competitionCode"], COMP.get(x["season"]["competitionCode"], ""), sc, season_label(sc), x["gameCode"], x["identifier"], x["id"],
               g(x, "phaseType", "code"), g(x, "phaseType", "name"), g(x, "group", "rawName"), x["round"], x.get("roundName"),
               x.get("utcDate"), x.get("localDate"), x.get("confirmedDate"), g(loc, "club", "code"), g(loc, "club", "name"), loc.get("score"),
               part(loc, 1), part(loc, 2), part(loc, 3), part(loc, 4), json.dumps(g(loc, "partials", "extraPeriods")) if g(loc, "partials", "extraPeriods") else "",
               g(rd, "club", "code"), g(rd, "club", "name"), rd.get("score"), part(rd, 1), part(rd, 2), part(rd, 3), part(rd, 4),
               json.dumps(g(rd, "partials", "extraPeriods")) if g(rd, "partials", "extraPeriods") else "", g(x, "winner", "code"), x.get("audience"),
               g(x, "referee1", "name"), g(x, "referee2", "name"), g(x, "referee3", "name"), g(x, "referee4", "name"),
               g(x, "venue", "name"), g(x, "venue", "code"), g(x, "venue", "capacity"), x.get("isNeutralVenue"), x.get("gameStatus"),
               os.path.basename(p), url, ts, "original"]
        games[(sc, x["gameCode"])] = row; wg.write(row); n_g += 1
wg.close(); print("euroleague_games", n_g)
# ---- boxscores
IH = ["competition", "season_code", "season", "game_code", "referees_text", "attendance", "live_flag", "home_team", "away_team",
      "home_q1", "home_q2", "home_q3", "home_q4", "home_ot", "away_q1", "away_q2", "away_q3", "away_q4", "away_ot",
      "home_end_q1", "home_end_q2", "home_end_q3", "home_end_q4", "away_end_q1", "away_end_q2", "away_end_q3", "away_end_q4", "source_file", "source_url", "retrieved_at", "source_type"]
PH = ["competition", "season_code", "season", "game_code", "side", "team_code", "team_name", "coach", "player_id", "player_name", "shirt_number", "is_starter", "is_playing",
      "minutes", "points", "fg2_made", "fg2_att", "fg3_made", "fg3_att", "ft_made", "ft_att", "off_reb", "def_reb", "total_reb", "assists", "steals", "turnovers",
      "blocks_favour", "blocks_against", "fouls_committed", "fouls_received", "valuation", "plus_minus", "source_file", "source_url", "retrieved_at", "source_type"]
TH = ["competition", "season_code", "season", "game_code", "side", "team_code", "team_name", "coach", "row_kind", "minutes", "points", "fg2_made", "fg2_att", "fg3_made", "fg3_att",
      "ft_made", "ft_att", "off_reb", "def_reb", "total_reb", "assists", "steals", "turnovers", "blocks_favour", "blocks_against", "fouls_committed", "fouls_received", "valuation",
      "source_file", "source_url", "retrieved_at", "source_type"]
SM = ["Minutes", "Points", "FieldGoalsMade2", "FieldGoalsAttempted2", "FieldGoalsMade3", "FieldGoalsAttempted3", "FreeThrowsMade", "FreeThrowsAttempted", "OffensiveRebounds",
      "DefensiveRebounds", "TotalRebounds", "Assistances", "Steals", "Turnovers", "BlocksFavour", "BlocksAgainst", "FoulsCommited", "FoulsReceived", "Valuation"]
wi, wp, wt = TableWriter(DATA, "euroleague_box_info", IH), TableWriter(DATA, "euroleague_player_box", PH, force_gzip=True), TableWriter(DATA, "euroleague_team_box", TH)
nb = 0; checks = {"sides": 0, "pts_sum_eq_total": 0, "total_eq_game_score": 0, "game_found": 0}; bad = []
for p in sorted(glob.glob(os.path.join(RAWD, "live.euroleague.net_api_Boxscore_*.gz"))):
    rp = os.path.relpath(p, ROOT)
    if rp not in REC: continue
    url, ts = REC[rp]; q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query); sc, gc = q["seasoncode"][0], int(q["gamecode"][0])
    try: b = jload(p)
    except Exception: continue
    if (sc, gc) not in games or not b.get("Stats"): continue
    gm = games[(sc, gc)]; comp = sc[0]; checks["game_found"] += 1; nb += 1
    bq = {t["Team"]: t for t in b.get("ByQuarter") or []}; eq = {t["Team"]: t for t in b.get("EndOfQuarter") or []}
    names = [s["Team"] for s in b["Stats"]]
    # home = first team in Stats? use the v2 list names/scores to decide: match totals to home/away scores
    def side_of(i, st):
        tp = (st.get("totr") or {}).get("Points")
        if tp is not None and tp == gm[GH.index("home_score")] and tp != gm[GH.index("away_score")]: return "home"
        if tp is not None and tp == gm[GH.index("away_score")] and tp != gm[GH.index("home_score")]: return "away"
        return "home" if i == 0 else "away"
    sides = [side_of(i, st) for i, st in enumerate(b["Stats"])]
    if len(set(sides)) < 2: sides = ["home", "away"]
    byside = dict(zip(sides, b["Stats"]))
    def qv(d, k): return d.get(k, "") if d else ""
    ht, at = byside["home"]["Team"], byside["away"]["Team"]
    ot = lambda d: " | ".join(f"{k}={v}" for k, v in d.items() if k not in ("Team", "Quarter1", "Quarter2", "Quarter3", "Quarter4")) if d else ""
    wi.write([comp, sc, season_label(sc), gc, b.get("Referees"), b.get("Attendance"), b.get("Live"), ht, at,
              qv(bq.get(ht), "Quarter1"), qv(bq.get(ht), "Quarter2"), qv(bq.get(ht), "Quarter3"), qv(bq.get(ht), "Quarter4"), ot(bq.get(ht)),
              qv(bq.get(at), "Quarter1"), qv(bq.get(at), "Quarter2"), qv(bq.get(at), "Quarter3"), qv(bq.get(at), "Quarter4"), ot(bq.get(at)),
              qv(eq.get(ht), "Quarter1"), qv(eq.get(ht), "Quarter2"), qv(eq.get(ht), "Quarter3"), qv(eq.get(ht), "Quarter4"),
              qv(eq.get(at), "Quarter1"), qv(eq.get(at), "Quarter2"), qv(eq.get(at), "Quarter3"), qv(eq.get(at), "Quarter4"), os.path.basename(p), url, ts, "original"])
    for side, st in byside.items():
        tc = (st["PlayersStats"][0].get("Team") if st.get("PlayersStats") else "") or ""
        tot = st.get("totr") or {}
        s_pts = 0
        for pl in st.get("PlayersStats") or []:
            s_pts += pl.get("Points") or 0
            wp.write([comp, sc, season_label(sc), gc, side, pl.get("Team"), st["Team"], st.get("Coach"), (pl.get("Player_ID") or "").strip(), pl.get("Player"), pl.get("Dorsal"),
                      pl.get("IsStarter"), pl.get("IsPlaying"), pl.get("Minutes"), pl.get("Points"), pl.get("FieldGoalsMade2"), pl.get("FieldGoalsAttempted2"), pl.get("FieldGoalsMade3"),
                      pl.get("FieldGoalsAttempted3"), pl.get("FreeThrowsMade"), pl.get("FreeThrowsAttempted"), pl.get("OffensiveRebounds"), pl.get("DefensiveRebounds"),
                      pl.get("TotalRebounds"), pl.get("Assistances"), pl.get("Steals"), pl.get("Turnovers"), pl.get("BlocksFavour"), pl.get("BlocksAgainst"), pl.get("FoulsCommited"),
                      pl.get("FoulsReceived"), pl.get("Valuation"), pl.get("Plusminus"), os.path.basename(p), url, ts, "original"])
        for kind, d in (("total", tot), ("team_row", st.get("tmr") or {})):
            wt.write([comp, sc, season_label(sc), gc, side, tc, st["Team"], st.get("Coach"), kind] + [d.get(k) for k in SM] + [os.path.basename(p), url, ts, "original"])
        checks["sides"] += 1
        if s_pts == tot.get("Points"): checks["pts_sum_eq_total"] += 1
        else: bad.append((sc, gc, side, "players", s_pts, "total", tot.get("Points")))
        if tot.get("Points") == gm[GH.index(side + "_score")]: checks["total_eq_game_score"] += 1
        else: bad.append((sc, gc, side, "total", tot.get("Points"), "list", gm[GH.index(side + "_score")]))
for w in (wi, wp, wt): w.close()
print("boxscores tabled", nb, checks)
print("discrepancies (kept as recorded):", len(bad), bad[:10])
# ---- play-by-play (live.euroleague.net/api/PlayByPlay) and shot locations (api/Points); only for games in the list and <= cutoff
PBH = ["competition", "season_code", "season", "game_code", "period_key", "play_number", "team_code", "player_id", "play_type", "player_name", "team_name", "shirt_number", "minute",
       "marker_time", "points_a", "points_b", "play_type_row", "comment", "play_info", "team_a_code", "team_b_code", "source_file", "source_url", "retrieved_at", "source_type"]
SH = ["competition", "season_code", "season", "game_code", "action_number", "team_code", "player_id", "player_name", "action_id", "action", "points", "coord_x", "coord_y", "zone",
      "fastbreak", "second_chance", "points_off_turnover", "minute", "console_time", "points_a", "points_b", "utc", "source_file", "source_url", "retrieved_at", "source_type"]
wpb, wsh = TableWriter(DATA, "euroleague_plays", PBH, force_gzip=True), TableWriter(DATA, "euroleague_shots", SH, force_gzip=True)
npb = nsh = 0; pchk = {"games": 0, "last_score_eq_final": 0}; pbad = []
for p in sorted(glob.glob(os.path.join(RAWD, "live.euroleague.net_api_PlayByPlay_*.gz"))):
    rp = os.path.relpath(p, ROOT)
    if rp not in REC: continue
    url, ts = REC[rp]; q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query); sc, gc = q["seasoncode"][0], int(q["gamecode"][0])
    try: b = jload(p)
    except Exception: continue
    if (sc, gc) not in games: continue
    gm = games[(sc, gc)]; last = None
    for k in ("FirstQuarter", "SecondQuarter", "ThirdQuarter", "ForthQuarter", "ExtraTime"):
        for r in b.get(k) or []:
            wpb.write([sc[0], sc, season_label(sc), gc, k, r.get("NUMBEROFPLAY"), (r.get("CODETEAM") or "").strip(), (r.get("PLAYER_ID") or "").strip(), (r.get("PLAYTYPE") or "").strip(),
                       r.get("PLAYER"), r.get("TEAM"), r.get("DORSAL"), r.get("MINUTE"), r.get("MARKERTIME"), r.get("POINTS_A"), r.get("POINTS_B"), r.get("TYPE"), r.get("COMMENT"), r.get("PLAYINFO"),
                       (b.get("CodeTeamA") or "").strip(), (b.get("CodeTeamB") or "").strip(), os.path.basename(p), url, ts, "original"]); npb += 1
            if r.get("POINTS_A") is not None and r.get("POINTS_B") is not None: last = (r["POINTS_A"], r["POINTS_B"], (b.get("CodeTeamA") or "").strip())
    pchk["games"] += 1
    if last:
        fin = (gm[GH.index("home_score")], gm[GH.index("away_score")]) if last[2] == gm[GH.index("home_code")] else (gm[GH.index("away_score")], gm[GH.index("home_score")])
        if (last[0], last[1]) == fin: pchk["last_score_eq_final"] += 1
        else: pbad.append((sc, gc, last, fin))
for p in sorted(glob.glob(os.path.join(RAWD, "live.euroleague.net_api_Points_*.gz"))):
    rp = os.path.relpath(p, ROOT)
    if rp not in REC: continue
    url, ts = REC[rp]; q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query); sc, gc = q["seasoncode"][0], int(q["gamecode"][0])
    try: b = jload(p)
    except Exception: continue
    if (sc, gc) not in games: continue
    for r in b.get("Rows") or []:
        wsh.write([sc[0], sc, season_label(sc), gc, r.get("NUM_ANOT"), (r.get("TEAM") or "").strip(), (r.get("ID_PLAYER") or "").strip(), r.get("PLAYER"), r.get("ID_ACTION"), r.get("ACTION"),
                   r.get("POINTS"), r.get("COORD_X"), r.get("COORD_Y"), r.get("ZONE"), r.get("FASTBREAK"), r.get("SECOND_CHANCE"), r.get("POINTS_OFF_TURNOVER"), r.get("MINUTE"), r.get("CONSOLE"),
                   r.get("POINTS_A"), r.get("POINTS_B"), r.get("UTC"), os.path.basename(p), url, ts, "original"]); nsh += 1
wpb.close(); wsh.close()
print("plays rows", npb, pchk, "shots rows", nsh); print("pbp last-score discrepancies (kept):", len(pbad), pbad[:6])
