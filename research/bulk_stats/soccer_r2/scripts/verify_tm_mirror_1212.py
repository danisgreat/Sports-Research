"""Checks for tm_* tables: (1) per game, appearances' goals (+ own goals from events) vs final score; (2) appearances goals vs goal events;
(3) games with appearance rows; writes data/_tm_mirror_checks_1212.csv (by competition x season)."""
import pandas as pd, glob
D = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/soccer_r2/data"
g = pd.read_csv(D + "/tm_games_1212.csv.gz", dtype=str)
a = pd.concat([pd.read_csv(f, dtype=str) for f in sorted(glob.glob(D + "/tm_appearances_1212_part*.csv.gz"))])
e = pd.concat([pd.read_csv(f, dtype=str) for f in sorted(glob.glob(D + "/tm_game_events_1212_part*.csv.gz"))])
a["goals"] = a.goals.astype(float); ag = a.groupby("game_id").goals.sum().rename("app_goals")
e["is_goal"] = e.type.eq("Goals"); eg = e[e.is_goal].groupby("game_id").size().rename("event_goals")
print(e.type.value_counts().to_dict())
x = g.merge(ag, on="game_id", how="left").merge(eg, on="game_id", how="left")
x["score"] = x.home_club_goals.astype(float) + x.away_club_goals.astype(float)
x["has_app"] = x.app_goals.notna()
x["app_eq"] = x.has_app & (x.app_goals == x.score)
x["app_le"] = x.has_app & (x.app_goals <= x.score)
x["ev_eq"] = x.event_goals.notna() & (x.event_goals == x.score)
x["app_eq_ev"] = x.has_app & x.event_goals.notna() & (x.app_goals == x.event_goals)
r = x.groupby(["competition_id", "tm_season_start_year"]).agg(games=("game_id", "size"), games_with_appearances=("has_app", "sum"),
      appearance_goals_equal_score=("app_eq", "sum"), appearance_goals_le_score=("app_le", "sum"), event_goals_equal_score=("ev_eq", "sum"),
      appearance_goals_equal_event_goals=("app_eq_ev", "sum")).reset_index()
r.to_csv(D + "/_tm_mirror_checks_1212.csv", index=False)
t = r[r.games_with_appearances > 0].sum(numeric_only=True); print(t.to_dict())
print(r[r.competition_id.isin(["ES1","IT1","L1","FR1","GB1","SC1","BE1","TR1","GR1"])].to_string())
