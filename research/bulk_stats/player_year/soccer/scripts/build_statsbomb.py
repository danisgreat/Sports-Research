"""statsbomb_player_year (StatsBomb open data: FIFA World Cup 2022, UEFA Euro 2020 and 2024, Copa America 2024, MLS 2023 - 204 matches)
and statsbomb_r1_player_year (round-one table soccer/data/player_game_stats.csv: Bundesliga 2023-24 Leverkusen matches, Ligue 1 2021-22 / 2022-23 PSG matches).
r2 counts are plain counts of the StatsBomb event rows per player and match (shoot-out period 5 excluded); minutes = game-clock difference between
the line-up spell start and end (same convention as the round-one table). Run: python3 -I build_statsbomb.py"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

D = "soccer_r2/data/"
# ------------------------------------------------------------------ r2 (events based)
SRC = "statsbomb"
m = rd(D + "statsbomb_matches.csv")
mt = pd.DataFrame(dict(match_key=m.match_id, competition=m.competition_name, season_label=m.season_name, date=norm_date(m.match_date),
                       home_team=m.home_team_name, away_team=m.away_team_name, home_score=m.home_score, away_score=m.away_score,
                       home_team_id=m.home_team_id, away_team_id=m.away_team_id, retrieved_at=m.retrieved_at))
mt_kept, ex = window(mt, SRC)
ex["note"] = "date = match_date as published (local match date)"
gm = mt_kept.set_index("match_key")
ids = set(mt_kept.match_key)

ev = rd(D + "statsbomb_events.csv.gz", usecols=["match_id", "id", "period", "minute", "second", "type", "team_id", "team", "player_id", "outcome", "shot_statsbomb_xg"])
ev = ev[ev.match_id.isin(ids)]
det = rd(D + "statsbomb_event_details.csv.gz", usecols=["event_id", "duel_type", "pass_goal_assist", "pass_shot_assist", "pass_cross", "pass_outcome", "dribble_outcome",
                                                         "shot_outcome", "shot_type", "goalkeeper_type", "foul_committed_card", "bad_behaviour_card", "pass_through_ball"])
ev = ev.merge(det, left_on="id", right_on="event_id", how="left")
ev["period"] = num(ev["period"])
ev["t"] = num(ev["minute"]) + num(ev["second"]) / 60
end_min = ev[ev.period <= 4].groupby("match_id")["t"].max()
ev = ev[(ev.period <= 4)]          # shoot-out events (period 5) excluded
SAVES = {"Shot Saved", "Shot Saved to Post", "Penalty Saved", "Save", "Shot Saved Off Target"}
ON_TARGET = {"Goal", "Saved", "Saved to Post"}
ev["is_shot"] = ev.type == "Shot"
cols = {}
x = ev[ev.player_id.notna()].copy()
x["shots"] = x.is_shot.astype(int)
x["shots_on_target"] = (x.is_shot & x.shot_outcome.isin(ON_TARGET)).astype(int)
x["goals"] = (x.is_shot & (x.shot_outcome == "Goal")).astype(int)
x["penalty_goals"] = (x.is_shot & (x.shot_outcome == "Goal") & (x.shot_type == "Penalty")).astype(int)
x["xg"] = num(x["shot_statsbomb_xg"]).where(x.is_shot)
x["assists"] = (x.pass_goal_assist == "TRUE").astype(int)
x["key_passes"] = (x.pass_shot_assist == "TRUE").astype(int)
isp = x.type == "Pass"
x["passes"] = isp.astype(int)
x["passes_completed"] = (isp & x.pass_outcome.isna()).astype(int)
x["crosses"] = (isp & (x.pass_cross == "TRUE")).astype(int)
x["dribbles_attempted"] = (x.type == "Dribble").astype(int)
x["dribbles_completed"] = ((x.type == "Dribble") & (x.dribble_outcome == "Complete")).astype(int)
x["tackles"] = ((x.type == "Duel") & (x.duel_type == "Tackle")).astype(int)
x["interceptions"] = (x.type == "Interception").astype(int)
x["clearances"] = (x.type == "Clearance").astype(int)
x["blocks"] = (x.type == "Block").astype(int)
x["ball_recoveries"] = (x.type == "Ball Recovery").astype(int)
x["pressures"] = (x.type == "Pressure").astype(int)
x["fouls_committed"] = (x.type == "Foul Committed").astype(int)
x["fouls_won"] = (x.type == "Foul Won").astype(int)
x["dispossessed"] = (x.type == "Dispossessed").astype(int)
x["miscontrols"] = (x.type == "Miscontrol").astype(int)
x["dribbled_past"] = (x.type == "Dribbled Past").astype(int)
x["offsides"] = (x.type == "Offside").astype(int)
x["gk_saves"] = ((x.type == "Goal Keeper") & x.goalkeeper_type.isin(SAVES)).astype(int)
x["gk_goals_conceded"] = ((x.type == "Goal Keeper") & x.goalkeeper_type.isin(["Goal Conceded", "Penalty Conceded"])).astype(int)
x["own_goals"] = (x.type == "Own Goal Against").astype(int)
STATS = ["shots", "shots_on_target", "goals", "penalty_goals", "xg", "assists", "key_passes", "passes", "passes_completed", "crosses", "dribbles_attempted",
         "dribbles_completed", "tackles", "interceptions", "clearances", "blocks", "ball_recoveries", "pressures", "fouls_committed", "fouls_won",
         "dispossessed", "miscontrols", "dribbled_past", "offsides", "gk_saves", "gk_goals_conceded", "own_goals"]
agg = x.groupby(["match_id", "player_id"])[STATS].sum(min_count=1).reset_index()
for c in STATS:
    if c != "xg":
        agg[c] = agg[c].fillna(0)

lu = rd(D + "statsbomb_lineups.csv.gz")
lu = lu[lu.match_id.isin(ids)].copy()


def mins(t):
    if not isinstance(t, str) or ":" not in t:
        return np.nan
    a, b = t.split(":")[:2]
    return int(a) + int(b) / 60


lu["on"] = lu["from"].map(mins)
lu["off"] = lu["to"].map(mins)
lu["off"] = lu["off"].where(lu["off"].notna(), lu["match_id"].map(end_min))
lu["spell"] = lu["position"].notna()
lu["is_start"] = (lu["start_reason"] == "Starting XI") & lu["spell"]
rows = []
for (mid, pid), g in lu.groupby(["match_id", "player_id"]):
    sp = g[g.spell]
    cards = []
    for c in g["cards"].dropna():
        cards += json.loads(c)
    names = g["player_name"].iloc[0]
    rows.append(dict(match_key=mid, source_player_id=pid, player_name=names, team_id=g["team_id"].iloc[0], team=g["team_name"].iloc[0],
                     appearances=int(len(sp) > 0), starts=int(sp.is_start.any()) if len(sp) else 0,
                     minutes=round(float((sp["off"] - sp["on"]).sum()), 1) if len(sp) else 0.0,
                     yellow_cards=sum(1 for c in cards if c["card_type"] == "Yellow Card"),
                     second_yellow_red_cards=sum(1 for c in cards if c["card_type"] == "Second Yellow"),
                     red_cards=sum(1 for c in cards if c["card_type"] == "Red Card")))
pm = pd.DataFrame(rows)
pm = pm.merge(agg.rename(columns={"match_id": "match_key", "player_id": "source_player_id"}), on=["match_key", "source_player_id"], how="left")
for c in STATS:
    if c != "xg":
        pm[c] = pm[c].fillna(0)
pm["sub_appearances"] = ((pm.appearances == 1) & (pm.starts == 0)).astype(int)
pm["side"] = np.where(pm["team_id"] == pm["match_key"].map(gm["home_team_id"]), "home", "away")
for c in ("date", "competition", "season_label", "retrieved_at"):
    pm[c] = pm["match_key"].map(gm[c])
pm["team_key"] = pm["team_id"]
unused = int((pm.appearances == 0).sum())
pm = pm[pm.appearances == 1].copy()
SUMS = ["appearances", "starts", "sub_appearances", "minutes"] + STATS + ["yellow_cards", "second_yellow_red_cards", "red_cards"]
pm["games_with_xg"] = pm["xg"].notna().astype(int)
SUMS.append("games_with_xg")
build_source(SRC, pm, mt_kept, ex, SUMS, "statsbomb_player_year",
             "soccer_r2/data/statsbomb_matches.csv; statsbomb_lineups.csv.gz (appearances, minutes, cards); statsbomb_events.csv.gz + statsbomb_event_details.csv.gz (event counts)",
             labels=("player_name", "team", "team_id"), extra_summary=dict(player_match_rows=len(pm), unused_squad_rows_dropped=unused))

# ------------------------------------------------------------------ round one table
SRC1 = "statsbomb_r1"
p = rd("soccer/data/player_game_stats.csv")
g1 = rd("soccer/data/statsbomb_games.csv")
mt1 = pd.DataFrame(dict(match_key=g1.sb_match_id, competition=g1.competition, season_label=g1.season, date=norm_date(g1.date),
                        home_team=g1.home_team, away_team=g1.away_team, home_score=g1.home_score, away_score=g1.away_score))
mt1_kept, ex1 = window(mt1, SRC1)
ex1["note"] = "round-one table; date as written in statsbomb_games.csv"
gm1 = mt1_kept.set_index("match_key")
p = p[p.sb_match_id.isin(set(mt1_kept.match_key))].copy()
N = ["appeared", "started", "minutes", "goals", "penalty_goals", "assists", "shots", "shots_on_target", "passes", "passes_completed", "fouls_committed",
     "saves", "own_goals", "yellow_cards", "red_cards"]
for c in N:
    p[c] = num(p[c])
pm1 = p.rename(columns={"sb_match_id": "match_key", "player_id": "source_player_id", "player": "player_name", "appeared": "appearances", "started": "starts",
                        "saves": "gk_saves"})
pm1["competition"] = pm1["match_key"].map(gm1["competition"])
pm1["season_label"] = pm1["match_key"].map(gm1["season_label"])
pm1["date"] = pm1["match_key"].map(gm1["date"])
pm1 = pm1[pm1.appearances == 1].copy()
pm1["sub_appearances"] = ((pm1.appearances == 1) & (pm1.starts == 0)).astype(int)
SUMS1 = ["appearances", "starts", "sub_appearances", "minutes", "goals", "penalty_goals", "assists", "shots", "shots_on_target", "passes", "passes_completed",
         "fouls_committed", "gk_saves", "own_goals", "yellow_cards", "red_cards"]
build_source(SRC1, pm1, mt1_kept, ex1, SUMS1, "statsbomb_r1_player_year", "soccer/data/player_game_stats.csv; soccer/data/statsbomb_games.csv",
             extra_summary=dict(player_match_rows=len(pm1)))
