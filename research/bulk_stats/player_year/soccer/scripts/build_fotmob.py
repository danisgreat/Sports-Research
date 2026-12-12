"""fotmob_player_year: FotMob player x league x season label x calendar year x team.
Inputs (soccer_r2/data): fotmob_matches, fotmob_player_stats, fotmob_lineups, fotmob_events. Run: python3 -I build_fotmob.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

SRC = "fotmob"
D = "soccer_r2/data/"
m = rd(D + "fotmob_matches.csv.gz")
m["date"] = norm_date(m["kickoff_utc"])        # UTC date of the kick-off (the table carries no local date)
mt = pd.DataFrame(dict(match_key=m.match_id, competition=m.league, season_label=m.season, date=m.date,
                       home_team=m.home_team, away_team=m.away_team, home_score=m.home_score, away_score=m.away_score,
                       finished=m.finished, cancelled=m.cancelled, has_player_stats=m.has_player_stats,
                       match_league_name=m.match_league_name, retrieved_at=m.retrieved_at))
mt_kept, ex = window(mt, SRC)
mt_kept = mt_kept[(mt_kept.finished == "TRUE") & (mt_kept.cancelled != "TRUE")]
ex["matches_kept"] = len(mt_kept)
ex["note"] = "date = UTC date of kickoff_utc; matches not finished or cancelled would be dropped (none in table)"

ps = rd(D + "fotmob_player_stats.csv.gz")
ps = ps[ps.match_id.isin(set(mt_kept.match_key))].copy()

# --- counting columns: source column -> output column
MAP = {
    "minutes_played": "minutes", "goals": "goals", "assists": "assists", "owngoal": "own_goals",
    "total_shots": "shots", "ShotsOnTarget": "shots_on_target", "ShotsOffTarget": "shots_off_target", "blocked_shots": "shots_blocked_by_opponent",
    "chances_created": "chances_created", "big_chance_missed_title": "big_chances_missed", "big_chance_created_team_title": "big_chances_created",
    "accurate_passes": "passes_completed", "accurate_passes_total": "passes_attempted",
    "long_balls_accurate": "long_balls_completed", "long_balls_accurate_total": "long_balls_attempted",
    "accurate_crosses": "crosses_completed", "accurate_crosses_total": "crosses_attempted",
    "dribbles_succeeded": "dribbles_completed", "dribbles_succeeded_total": "dribbles_attempted",
    "touches": "touches", "touches_opp_box": "touches_in_opposition_box", "passes_into_final_third": "passes_into_final_third",
    "line_breaking_passes": "line_breaking_passes", "dispossessed": "dispossessed", "recoveries": "recoveries",
    "clearances": "clearances", "headed_clearance": "headed_clearances", "defensive_actions": "defensive_actions",
    "tackles": "tackles", "interceptions": "interceptions", "shot_blocks": "blocks", "dribbled_past": "dribbled_past",
    "duel_won": "duels_won", "duel_lost": "duels_lost", "ground_duels_won": "ground_duels_won", "ground_duels_won_total": "ground_duels_attempted",
    "aerials_won": "aerial_duels_won", "aerials_won_total": "aerial_duels_attempted",
    "fouls": "fouls_committed", "was_fouled": "fouls_drawn", "Offsides": "offsides", "corners": "corners",
    "shots_woodwork": "hit_woodwork", "clearance_off_the_line": "clearances_off_the_line", "conceded_penalties": "penalties_conceded",
    "penalties_won": "penalties_won", "last_man_tackle": "last_man_tackles", "errors_led_to_goal": "errors_led_to_goal",
    "errors_led_to_shot": "errors_led_to_shot", "missed_penalty": "penalties_missed",
    "saves": "gk_saves", "saves_inside_box": "gk_saves_inside_box", "goals_conceded": "gk_goals_conceded", "keeper_diving_save": "gk_diving_saves",
    "punches": "gk_punches", "keeper_sweeper": "gk_sweeper_actions", "keeper_high_claim": "gk_high_claims", "player_throws": "gk_throws",
    "saved_penalties": "gk_penalties_saved", "saved_penalties_in_shootout": "gk_shootout_penalties_saved",
    # model values printed per player-match by the source; additive (sums of shot-level values), see README
    "expected_goals": "xg", "expected_goals_on_target_variant": "xgot", "expected_goals_non_penalty": "npxg", "expected_assists": "xa",
}
cols = ["match_id", "side", "team_id", "team_name", "player_id", "name", "retrieved_at"] + list(MAP)
pm = ps[cols].rename(columns=MAP).rename(columns={"match_id": "match_key", "team_name": "team", "player_id": "source_player_id", "name": "player_name"})
for c in MAP.values():
    pm[c] = num(pm[c])
pm["team_key"] = pm["team_id"]
meta = mt_kept.set_index("match_key")
pm["date"] = pm["match_key"].map(meta["date"])
pm["competition"] = pm["match_key"].map(meta["competition"])
pm["season_label"] = pm["match_key"].map(meta["season_label"])
pm["match_league_name"] = pm["match_key"].map(meta["match_league_name"])
# appearance = a minutes value is recorded (unused bench rows carry no stats)
pm["appearances"] = pm["minutes"].notna().astype(int)
pm.loc[pm["minutes"].isna() & pm[[c for c in MAP.values() if c != "minutes"]].notna().any(axis=1), "appearances"] = 1

# starts / sub appearances from the line-up table
lu = rd(D + "fotmob_lineups.csv.gz", usecols=["match_id", "player_id", "role"])
lu = lu[lu.role.isin(["starter", "sub"]) & lu.match_id.isin(set(mt_kept.match_key))]
starter = set(zip(lu[lu.role == "starter"].match_id, lu[lu.role == "starter"].player_id))
sub = set(zip(lu[lu.role == "sub"].match_id, lu[lu.role == "sub"].player_id))
kp = list(zip(pm.match_key, pm.source_player_id))
pm["starts"] = [1 if k in starter else 0 for k in kp]
pm.loc[pm.starts == 1, "appearances"] = 1
pm["sub_appearances"] = [1 if (k in sub and k not in starter and a == 1) else 0 for k, a in zip(kp, pm.appearances)]

# cards, penalty goals from events (shoot-out events excluded)
ev = rd(D + "fotmob_events.csv.gz", usecols=["match_id", "list_name", "event_type", "player_id", "card", "own_goal", "goal_description"])
ev = ev[(ev.list_name == "events") & ev.match_id.isin(set(mt_kept.match_key))]
cd = ev[(ev.event_type == "Card") & ev.player_id.notna()]
cnt = cd.groupby(["match_id", "player_id", "card"]).size().unstack("card").fillna(0)
cnt = cnt.rename(columns={"Yellow": "yellow_cards", "YellowRed": "second_yellow_red_cards", "Red": "straight_red_cards"})
pg = ev[(ev.event_type == "Goal") & ev.player_id.notna() & (ev.goal_description == "Penalty") & (ev.own_goal != "TRUE")]
pgc = pg.groupby(["match_id", "player_id"]).size().rename("penalty_goals")
ec = cnt.join(pgc, how="outer").fillna(0).reset_index().rename(columns={"match_id": "match_key", "player_id": "source_player_id"})
for c in ("yellow_cards", "second_yellow_red_cards", "straight_red_cards", "penalty_goals"):
    if c not in ec.columns:
        ec[c] = 0
pm = pm.merge(ec, on=["match_key", "source_player_id"], how="left")
for c in ("yellow_cards", "second_yellow_red_cards", "straight_red_cards", "penalty_goals"):
    pm[c] = pm[c].fillna(0)
ev_unmatched = len(ec) - len(ec.merge(pm[["match_key", "source_player_id"]].drop_duplicates(), on=["match_key", "source_player_id"]))
card_events_total = int(len(cd))
card_events_matched = int(len(cd.merge(pm[["match_key", "source_player_id"]].drop_duplicates().rename(columns={"match_key": "match_id", "source_player_id": "player_id"}), on=["match_id", "player_id"])))

# unused bench rows (no minutes, no stats, no card) are not appearances and are not kept
n_before = len(pm)
keepmask = (pm.appearances == 1) | ((pm.yellow_cards + pm.second_yellow_red_cards + pm.straight_red_cards) > 0)
n_bench_dropped = int((~keepmask).sum())
pm = pm[keepmask].copy()
pm["xg_recorded"] = pm["xg"].notna().astype(int)
pm["has_goal_stat"] = pm["goals"].notna().astype(int)

SUMS = ["appearances", "starts", "sub_appearances", "minutes", "goals", "penalty_goals", "assists", "own_goals", "shots", "shots_on_target",
        "shots_off_target", "shots_blocked_by_opponent", "chances_created", "big_chances_created", "big_chances_missed", "penalties_won", "penalties_conceded",
        "penalties_missed", "passes_completed", "passes_attempted", "long_balls_completed", "long_balls_attempted", "crosses_completed", "crosses_attempted",
        "dribbles_completed", "dribbles_attempted", "touches", "touches_in_opposition_box", "passes_into_final_third", "line_breaking_passes", "dispossessed",
        "recoveries", "clearances", "headed_clearances", "clearances_off_the_line", "defensive_actions", "tackles", "interceptions", "blocks", "dribbled_past",
        "last_man_tackles", "duels_won", "duels_lost", "ground_duels_won", "ground_duels_attempted", "aerial_duels_won", "aerial_duels_attempted",
        "fouls_committed", "fouls_drawn", "offsides", "corners", "hit_woodwork", "errors_led_to_shot", "errors_led_to_goal",
        "yellow_cards", "second_yellow_red_cards", "straight_red_cards",
        "gk_saves", "gk_saves_inside_box", "gk_goals_conceded", "gk_diving_saves", "gk_punches", "gk_sweeper_actions", "gk_high_claims", "gk_throws",
        "gk_penalties_saved", "gk_shootout_penalties_saved",
        "xg", "xgot", "npxg", "xa", "games_with_xg"]
pm["games_with_xg"] = pm["xg_recorded"]
extra = dict(player_match_rows=len(pm), unused_bench_rows_dropped=n_bench_dropped, card_events_total=card_events_total, card_events_matched_to_player_stats_row=card_events_matched,
             starter_rows_without_minutes=int(((pm.starts == 1) & pm.minutes.isna()).sum()))
build_source(SRC, pm, mt_kept, ex, SUMS, "fotmob_player_year",
             "soccer_r2/data/fotmob_matches.csv.gz; fotmob_player_stats.csv.gz; fotmob_lineups.csv.gz (starts); fotmob_events.csv.gz (cards, penalty goals)",
             labels=("player_name", "team", "team_id", "match_league_name"), extra_summary=extra)
