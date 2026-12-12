"""Offline: extra fields (12 Dec 2026) from the saved SkillCorner open-data match files and the adaoduque Brasileirao CSV that scripts/extras.py did not table.
Raw files are untrusted data: only json / csv parsed. Writes NEW tables (existing skillcorner_* / brasileirao_* tables are untouched):
  skillcorner_match_extra     per match: status, pitch size, stadium id / city / capacity, team ids and abbreviations, team playing time (minutes in / out of play), competition + edition + round ids
  skillcorner_match_periods   per match period: start / end frame, duration in frames and minutes
  skillcorner_player_extra    per listed player: ids (player, team_player, trackable object), name parts, gender, birthday, injured flag, role id / acronym / position group, total playing time fields
  skillcorner_player_periods  per player and period (by_period rows) and per playing sequence (sequence rows): frames and minutes
  brasileirao_games_extra     per game of brasileirao_games: winner as written, home / away state as written
SkillCorner kit colours and tracking-frame files are not tabled (colours are not match statistics; no tracking file was downloaded).
Values as recorded; nothing derived. Rows dated after 2026-12-09 dropped. Checks -> data/_extras_1212_checks.csv. Run: cd soccer_r2 && python3 -I scripts/extract_extras_1212.py"""
import csv, gzip, io, json, os, sys, glob, collections, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_common import TableWriter, load_receipts, CUTOFF
T0 = time.time()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); DATA = os.path.join(ROOT, "data"); REC = load_receipts(ROOT)
PROV = ["source_type", "provider", "licence", "source_file", "source_url", "retrieved_at"]
SC = ("SkillCorner open data (github.com/SkillCorner/opendata)", "as published in the SkillCorner/opendata repository (licence file not downloaded here)")
BR = ("adaoduque/Brasileirao_Dataset (github.com)", "see repository (not downloaded here)")
checks = []


def prov(rp, who):
    url, ts = REC.get(rp, ("", ""))
    return ["original", who[0], who[1], rp, url, ts]


def s(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    return v


# ------------------------------ SkillCorner
tm = TableWriter(DATA, "skillcorner_match_extra", ["source_game_id", "status", "pitch_length", "pitch_width", "stadium_id", "stadium_city", "stadium_capacity",
                                                  "home_team_id", "home_team_acronym", "home_team_short_name", "away_team_id", "away_team_acronym", "away_team_short_name",
                                                  "home_team_minutes_tip", "home_team_minutes_otip", "away_team_minutes_tip", "away_team_minutes_otip",
                                                  "home_team_side", "competition_id", "competition_name", "competition_area", "competition_gender", "competition_age_group",
                                                  "competition_edition_id", "competition_edition_name", "season_id", "season_name", "round_id", "round_name", "round_number",
                                                  "round_potential_overtime", "n_players_listed", "n_match_periods", "n_referees_listed"] + PROV)
tp = TableWriter(DATA, "skillcorner_match_periods", ["source_game_id", "period", "name", "start_frame", "end_frame", "duration_frames", "duration_minutes"] + PROV)
tx = TableWriter(DATA, "skillcorner_player_extra", ["source_game_id", "team_id", "player_id", "team_player_id", "trackable_object", "first_name", "last_name", "short_name",
                                                   "gender", "birthday", "injured", "role_id", "role_acronym", "role_name", "role_position_group", "last_modified",
                                                   "total_start_frame", "total_end_frame", "total_minutes_tip", "total_minutes_otip", "total_minutes_played",
                                                   "total_minutes_played_regular_time", "n_by_period_rows", "n_sequences"] + PROV)
tq = TableWriter(DATA, "skillcorner_player_periods", ["source_game_id", "player_id", "row_type", "row_order", "period", "start_frame", "end_frame", "minutes_tip",
                                                     "minutes_otip", "minutes_played"] + PROV)
n_m = n_pp = n_pl = n_pq = 0
bad_sum = bad_dur = bad_goals = 0
pg = collections.defaultdict(set)
for r in csv.DictReader(open(os.path.join(DATA, "skillcorner_player_game.csv"), newline="", encoding="utf-8")):
    pg[r["source_game_id"]].add(r["player_id"])
sg = {r["source_game_id"]: r for r in csv.DictReader(open(os.path.join(DATA, "skillcorner_games.csv"), newline="", encoding="utf-8"))}
players_equal = players_checked = 0
dur_checked = sum_checked = goal_checked = 0
for p in sorted(glob.glob(os.path.join(ROOT, "raw", "skillcorner", "*_match.json.gz"))):
    rp = os.path.relpath(p, ROOT)
    try:
        d = json.loads(gzip.open(p).read())
    except Exception:
        checks.append(("file_not_json_skipped", rp, "")); continue
    if (d.get("date_time") or "")[:10] > CUTOFF:
        continue
    pv = prov(rp, SC); mid = d["id"]
    st, ce, rd = d.get("stadium") or {}, d.get("competition_edition") or {}, d.get("competition_round") or {}
    comp, ssn = ce.get("competition") or {}, ce.get("season") or {}
    ht, at_ = d.get("home_team") or {}, d.get("away_team") or {}
    hp, ap = d.get("home_team_playing_time") or {}, d.get("away_team_playing_time") or {}
    tm.write([s(x) for x in [
              mid, d.get("status"), d.get("pitch_length"), d.get("pitch_width"), st.get("id"), st.get("city"), st.get("capacity"), ht.get("id"), ht.get("acronym"),
              ht.get("short_name"), at_.get("id"), at_.get("acronym"), at_.get("short_name"), hp.get("minutes_tip"), hp.get("minutes_otip"), ap.get("minutes_tip"),
              ap.get("minutes_otip"), ";".join(d.get("home_team_side") or []), comp.get("id"), comp.get("name"), comp.get("area"), comp.get("gender"), comp.get("age_group"),
              ce.get("id"), ce.get("name"), ssn.get("id"), ssn.get("name"), rd.get("id"), rd.get("name"), rd.get("round_number"), rd.get("potential_overtime"),
              len(d.get("players") or []), len(d.get("match_periods") or []), len(d.get("referees") or [])]] + pv)
    n_m += 1
    for mp_ in d.get("match_periods") or []:
        tp.write([s(x) for x in [mid, mp_.get("period"), mp_.get("name"), mp_.get("start_frame"), mp_.get("end_frame"), mp_.get("duration_frames"),
                                 mp_.get("duration_minutes")]] + pv)
        n_pp += 1
        dur_checked += 1
        if isinstance(mp_.get("start_frame"), int) and isinstance(mp_.get("end_frame"), int) and mp_["end_frame"] - mp_["start_frame"] != mp_.get("duration_frames") and \
                mp_["end_frame"] - mp_["start_frame"] + 1 != mp_.get("duration_frames"):
            bad_dur += 1
    ids = set()
    for pl in d.get("players") or []:
        pt = pl.get("playing_time") or {}; tot = pt.get("total") or {}; role = pl.get("player_role") or {}
        ids.add(str(pl.get("id")))
        tx.write([s(x) for x in [mid, pl.get("team_id"), pl.get("id"), pl.get("team_player_id"), pl.get("trackable_object"), pl.get("first_name"), pl.get("last_name"),
                                 pl.get("short_name"), pl.get("gender"), pl.get("birthday"), pl.get("injured"), role.get("id"), role.get("acronym"), role.get("name"),
                                 role.get("position_group"), pl.get("last_modified"), tot.get("start_frame"), tot.get("end_frame"), tot.get("minutes_tip"),
                                 tot.get("minutes_otip"), tot.get("minutes_played"), tot.get("minutes_played_regular_time"), len(pt.get("by_period") or []),
                                 len(pt.get("sequences") or [])]] + pv)
        n_pl += 1
        for i, bp in enumerate(pt.get("by_period") or [], 1):
            tq.write([s(x) for x in [mid, pl.get("id"), "by_period", i, bp.get("name"), bp.get("start_frame"), bp.get("end_frame"), bp.get("minutes_tip"),
                                     bp.get("minutes_otip"), bp.get("minutes_played")]] + pv)
            n_pq += 1
        for i, sq in enumerate(pt.get("sequences") or [], 1):
            tq.write([s(x) for x in [mid, pl.get("id"), "sequence", i, sq.get("period"), sq.get("start_frame"), sq.get("end_frame"), "", "", ""]] + pv)
            n_pq += 1
        if pt.get("by_period") and tot.get("minutes_played") is not None:
            sum_checked += 1
            if abs(sum(b.get("minutes_played") or 0 for b in pt["by_period"]) - tot["minutes_played"]) > 0.02:
                bad_sum += 1
    players_checked += 1
    if ids == pg.get(str(mid), set()):
        players_equal += 1
    g_ = sg.get(str(mid))
    if g_:
        goal_checked += 1
        tid = {ht.get("id"): "home", at_.get("id"): "away"}
        gh = sum((pl.get("goal") or 0) for pl in d.get("players") or [] if tid.get(pl.get("team_id")) == "home")
        ga = sum((pl.get("goal") or 0) for pl in d.get("players") or [] if tid.get(pl.get("team_id")) == "away")
        og_h = sum((pl.get("own_goal") or 0) for pl in d.get("players") or [] if tid.get(pl.get("team_id")) == "home")
        og_a = sum((pl.get("own_goal") or 0) for pl in d.get("players") or [] if tid.get(pl.get("team_id")) == "away")
        if (gh + og_a, ga + og_h) != (d.get("home_team_score"), d.get("away_team_score")):
            bad_goals += 1
for w in (tm, tp, tx, tq):
    w.close()
checks += [("skillcorner_matches", n_m, "files read from raw/skillcorner"), ("skillcorner_match_periods_rows", n_pp, ""), ("skillcorner_player_extra_rows", n_pl, ""),
           ("skillcorner_player_periods_rows", n_pq, ""),
           ("skillcorner_player_ids_equal_skillcorner_player_game", f"{players_equal} of {players_checked} matches", "player id sets per match"),
           ("skillcorner_period_duration_frames_vs_end_minus_start", f"{dur_checked - bad_dur} of {dur_checked} periods consistent", "end-start or end-start+1 equals duration_frames"),
           ("skillcorner_player_by_period_minutes_sum_equals_total", f"{sum_checked - bad_sum} of {sum_checked} players", "tolerance 0.02 min"),
           ("skillcorner_player_goals_plus_opponent_own_goals_equal_team_score", f"{goal_checked - bad_goals} of {goal_checked} matches", "sum of player goal + opposing own_goal vs home/away score")]

# ------------------------------ Brasileirao (adaoduque)
rp = "raw/brasileirao/raw.githubusercontent.com_adaoduque_Brasileirao_Dataset_master_campeonato-brasileiro-full.csv.gz"
rows = {r["ID"]: r for r in csv.DictReader(io.StringIO(gzip.open(os.path.join(ROOT, rp)).read().decode("utf-8", "replace")))}
tb = TableWriter(DATA, "brasileirao_games_extra", ["source_game_id", "season", "date", "winner_as_written", "home_state_as_written", "away_state_as_written"] + PROV)
pv = prov(rp, BR); nb = 0; miss = 0; score_eq = 0
winner_ok = winner_chk = 0
for g in csv.DictReader(open(os.path.join(DATA, "brasileirao_games.csv"), newline="", encoding="utf-8")):
    r = rows.get(g["source_game_id"])
    if r is None:
        miss += 1; continue
    if g["date"] > CUTOFF:
        continue
    tb.write([g["source_game_id"], g["season"], g["date"], r["vencedor"], r["mandante_Estado"], r["visitante_Estado"]] + pv)
    nb += 1
    score_eq += int((r["mandante_Placar"], r["visitante_Placar"]) == (g["home_ft"], g["away_ft"]))
    hs, as_ = int(r["mandante_Placar"]), int(r["visitante_Placar"])
    winner_chk += 1
    exp = r["mandante"] if hs > as_ else (r["visitante"] if as_ > hs else "-")
    winner_ok += int(r["vencedor"] == exp)
tb.close()
checks += [("brasileirao_games_extra_rows", nb, f"games of brasileirao_games not found in raw: {miss}"),
           ("brasileirao_scores_equal_games_table", f"{score_eq} of {nb}", "raw mandante/visitante_Placar vs home_ft/away_ft"),
           ("brasileirao_winner_as_written_equals_team_with_higher_score", f"{winner_ok} of {winner_chk}", "'-' = draw; mismatches left as recorded")]
with open(os.path.join(DATA, "_extras_1212_checks.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["check", "value", "detail"]); w.writerows(checks)
for c in checks:
    print("CHECK", *c)
print(f"runtime {time.time() - T0:.0f} s")
