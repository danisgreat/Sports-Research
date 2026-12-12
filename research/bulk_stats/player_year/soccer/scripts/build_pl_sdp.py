"""pl_sdp_player_year: Premier League match-centre feed (pulselive sdp), player x season x calendar year x team.
Inputs (soccer_r2/data): pl_sdp_matches.csv, pl_sdp_lineups.csv.gz, pl_sdp_events.csv.gz. The feed carries no minutes or per-player shot stats
(team stats only), so counts come from the line-up and the goal / card / substitution events. Run: python3 -I build_pl_sdp.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

SRC = "pl_sdp"
D = "soccer_r2/data/"
m = rd(D + "pl_sdp_matches.csv")
mt = pd.DataFrame(dict(match_key=m.match_id, competition="Premier League", season_label=m.season, date=norm_date(m.kickoff),
                       home_team=m.home_team_name, away_team=m.away_team_name, home_score=m.home_score, away_score=m.away_score,
                       home_team_id=m.home_team_id, away_team_id=m.away_team_id, retrieved_at=m.retrieved_at))
mt_kept, ex = window(mt, SRC)
ex["note"] = "date = date part of the local kickoff timestamp (BST/GMT as published)"
gm = mt_kept.set_index("match_key")
ids = set(mt_kept.match_key)

l = rd(D + "pl_sdp_lineups.csv.gz")
l = l[l.match_id.isin(ids)].copy()
e = rd(D + "pl_sdp_events.csv.gz")
e = e[e.match_id.isin(ids)].copy()
l["name"] = l["known_name"].where(l["known_name"].notna(), (l["first_name"].fillna("") + " " + l["last_name"].fillna("")).str.strip())
side_of = {(a, b): c for a, b, c in zip(l.match_id, l.player_id, l.side)}
name_of = {(a, b): c for a, b, c in zip(l.match_id, l.player_id, l.name)}
OPP = {"home": "away", "away": "home"}

cred = []   # (match, side, player_id, stat, n, name)
for r in e.itertuples(index=False):
    if r.event_type == "goal":
        if r.goal_type == "Own":
            s = side_of.get((r.match_id, r.player_id), OPP[r.side])      # event side = side credited with the goal
            cred.append((r.match_id, s, r.player_id, "own_goals", 1, r.player_name))
        else:
            cred.append((r.match_id, r.side, r.player_id, "goals", 1, r.player_name))
            if r.goal_type == "Penalty":
                cred.append((r.match_id, r.side, r.player_id, "penalty_goals", 1, r.player_name))
            if isinstance(r.assist_player_id, str):
                cred.append((r.match_id, r.side, r.assist_player_id, "assists", 1, r.assist_player_name))
    elif r.event_type == "card":
        k = {"Yellow": "yellow_cards", "SecondYellow": "second_yellow_red_cards", "StraightRed": "red_cards"}.get(r.card_type)
        if k:
            cred.append((r.match_id, r.side, r.player_id, k, 1, r.player_name))
    elif r.event_type == "sub":
        cred.append((r.match_id, r.side, r.player_on_id, "sub_on", 1, r.player_on_name))
        cred.append((r.match_id, r.side, r.player_off_id, "subbed_off", 1, r.player_off_name))
cr = pd.DataFrame(cred, columns=["match_key", "side", "source_player_id", "stat", "n", "ename"])
cr = cr[cr.source_player_id.notna()]
piv = cr.pivot_table(index=["match_key", "side", "source_player_id"], columns="stat", values="n", aggfunc="sum", fill_value=0).reset_index()
STATS = ["goals", "penalty_goals", "assists", "own_goals", "yellow_cards", "second_yellow_red_cards", "red_cards", "sub_on", "subbed_off"]
for c in STATS:
    if c not in piv.columns:
        piv[c] = 0
ename = cr.groupby(["match_key", "source_player_id"])["ename"].first()
lp = l[["match_id", "side", "player_id", "role", "name", "team_id"]].rename(columns={"match_id": "match_key", "player_id": "source_player_id"})
lp["start"] = (lp.role == "starter").astype(int)
pm = lp.merge(piv, on=["match_key", "side", "source_player_id"], how="outer")
pm["player_name"] = pm["name"]
miss = pm["player_name"].isna()
pm.loc[miss, "player_name"] = [ename.get((a, b)) for a, b in zip(pm.loc[miss, "match_key"], pm.loc[miss, "source_player_id"])]
pm["not_in_lineup_table"] = pm["role"].isna() & pm["start"].isna()
pm["start"] = pm["start"].fillna(0)
for c in STATS:
    pm[c] = pm[c].fillna(0)
pm["appearances"] = ((pm.start == 1) | (pm.sub_on > 0)).astype(int)
pm["starts"] = pm["start"]
pm["sub_appearances"] = ((pm.start == 0) & (pm.sub_on > 0)).astype(int)
pm["subbed_off"] = (pm["subbed_off"] > 0).astype(int)
# squad rows with no appearance and no event are not kept
n_bench = int(((pm.appearances == 0) & (pm[["goals", "assists", "own_goals", "yellow_cards", "second_yellow_red_cards", "red_cards"]].sum(axis=1) == 0)).sum())
pm = pm[(pm.appearances == 1) | (pm[["goals", "assists", "own_goals", "yellow_cards", "second_yellow_red_cards", "red_cards"]].sum(axis=1) > 0)].copy()
pm["team_id"] = pm["team_id"].where(pm["team_id"].notna(), [gm.at[a, "home_team_id"] if s == "home" else gm.at[a, "away_team_id"] for a, s in zip(pm.match_key, pm.side)])
pm["team"] = [gm.at[a, "home_team"] if s == "home" else gm.at[a, "away_team"] for a, s in zip(pm.match_key, pm.side)]
pm["team_key"] = pm["team_id"]
for c in ("date", "competition", "season_label", "retrieved_at"):
    pm[c] = pm["match_key"].map(gm[c])
SUMS = ["appearances", "starts", "sub_appearances", "subbed_off", "goals", "penalty_goals", "assists", "own_goals", "yellow_cards", "second_yellow_red_cards", "red_cards"]
build_source(SRC, pm, mt_kept, ex, SUMS, "pl_sdp_player_year", "soccer_r2/data/pl_sdp_matches.csv; pl_sdp_lineups.csv.gz; pl_sdp_events.csv.gz",
             labels=("player_name", "team", "team_id"),
             extra_summary=dict(player_match_rows=len(pm), squad_rows_without_appearance_dropped=n_bench,
                                event_players_not_in_lineup_table=int(pm.not_in_lineup_table.sum())))
