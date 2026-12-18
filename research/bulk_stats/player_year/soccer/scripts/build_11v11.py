"""m11_player_year (11v11.com): player x competition x season label x calendar year x team. 11v11 has NO player ids: players are the names as
written; within one match the goal / card / substitution rows are attached to the line-up person by exact name (own-goal rows are written under
the credited side, the scorer is on the other side). Championship pages carry no line-ups / cards / substitutions (goals only).
Inputs (soccer_r2/data): m11_* (Premier League, Championship, Champions League), m11x_* (Europa League, World Cup, Euro, Copa America), m11_own_goal_rows_old_competitions.
Run: python3 -I build_11v11.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

SRC = "11v11"
D = "soccer_r2/data/"
m = pd.concat([rd(D + "m11_matches.csv").assign(dataset="m11"), rd(D + "m11x_matches.csv").assign(dataset="m11x")], ignore_index=True)
assert m.source_game_id.is_unique
mt = pd.DataFrame(dict(match_key=m.source_game_id, competition=m.competition, season_label=m.season, date=norm_date(m.date),
                       home_team=m.home_team, away_team=m.away_team, home_score=m.home_score.str.extract(r"^\s*(\d+)")[0],
                       away_score=m.away_score.str.extract(r"^\s*(\d+)")[0], competition_code=m.competition_code, retrieved_at=m.get("retrieved_at")))
mt_kept, ex = window(mt, SRC)
unplayed = mt_kept.home_score.isna() | mt_kept.away_score.isna()
ex["excluded_no_score_unplayed"] = int(unplayed.sum())
mt_kept = mt_kept[~unplayed].copy()
ex["matches_kept"] = len(mt_kept)
ex["note"] = "date = match date as written on the page; matches without a score (not yet played) dropped; score = leading integer of the score cell (shoot-out score in brackets, e.g. 1 (3), ignored)"
gm = mt_kept.set_index("match_key")
ids = set(mt_kept.match_key)

l = pd.concat([rd(D + "m11_lineups.csv").assign(dataset="m11"), rd(D + "m11x_lineups.csv.gz").assign(dataset="m11x")], ignore_index=True)
l = l[l.source_game_id.isin(ids)]
l["is_starter"] = (l.role == "starter").astype(int)
l = l.groupby(["source_game_id", "side", "player"], as_index=False).agg(is_starter=("is_starter", "max"))
lineup_matches = set(l.source_game_id)
lk = {(a, n): s for a, n, s in zip(l.source_game_id, l.player, l.side)}
OPP = {"home": "away", "away": "home"}

goals = pd.concat([rd(D + "m11_goals.csv"), rd(D + "m11_own_goal_rows_old_competitions.csv"), rd(D + "m11x_goals.csv")], ignore_index=True)
goals = goals[goals.source_game_id.isin(ids)].drop_duplicates(["source_game_id", "side", "player", "minute", "type_title"])
cards = pd.concat([rd(D + "m11_cards.csv"), rd(D + "m11x_cards.csv")], ignore_index=True)
cards = cards[cards.source_game_id.isin(ids)]
subs = pd.concat([rd(D + "m11_subs.csv"), rd(D + "m11x_subs.csv")], ignore_index=True)
subs = subs[subs.source_game_id.isin(ids)]

cred = []
for r in goals.itertuples(index=False):
    if r.type_title == "Own goal":
        cred.append((r.source_game_id, OPP[r.side], r.player, "own_goals"))
    else:
        cred.append((r.source_game_id, r.side, r.player, "goals"))
        if r.type_title == "Penalty":
            cred.append((r.source_game_id, r.side, r.player, "penalty_goals"))
for r in cards.itertuples(index=False):
    cred.append((r.source_game_id, r.side, r.player, {"Y": "yellow_cards", "R": "red_cards"}.get(r.card, "other_cards")))
for r in subs.itertuples(index=False):
    cred.append((r.source_game_id, r.side, r.player_on, "sub_on"))
    cred.append((r.source_game_id, r.side, r.player_off, "subbed_off"))
cr = pd.DataFrame(cred, columns=["match_key", "side", "player_name", "stat"])
cr = cr[cr.player_name.notna()]
cr["n"] = 1
piv = cr.pivot_table(index=["match_key", "side", "player_name"], columns="stat", values="n", aggfunc="sum", fill_value=0).reset_index()
STATS = ["goals", "penalty_goals", "own_goals", "yellow_cards", "red_cards", "sub_on", "subbed_off"]
for c in STATS + ["other_cards"]:
    if c not in piv.columns:
        piv[c] = 0
lp = l.rename(columns={"source_game_id": "match_key", "player": "player_name"})
pm = lp.merge(piv, on=["match_key", "side", "player_name"], how="outer")
pm["in_lineup"] = pm["is_starter"].notna()
pm["is_starter"] = pm["is_starter"].fillna(0)
for c in STATS + ["other_cards"]:
    pm[c] = pm[c].fillna(0)
ev_sum = pm[["goals", "own_goals", "yellow_cards", "red_cards", "sub_on", "subbed_off", "other_cards"]].sum(axis=1)
n_bench = int(((pm.in_lineup) & (pm.is_starter == 0) & (pm.sub_on == 0) & (ev_sum == 0)).sum())
pm = pm[~(pm.in_lineup & (pm.is_starter == 0) & (pm.sub_on == 0) & (ev_sum == 0))].copy()
has_lu = pm["match_key"].isin(lineup_matches)
pm["lineup_table_for_match"] = has_lu.astype(int)
app = ((pm.is_starter == 1) | (pm.sub_on > 0)).astype(float)
pm["appearances"] = app.where(pm.in_lineup | (pm.sub_on > 0))            # unknown (blank) for event-only names
pm["starts"] = pm.is_starter.astype(float).where(pm.in_lineup)
pm["sub_appearances"] = ((pm.is_starter == 0) & (pm.sub_on > 0)).astype(float).where(pm.in_lineup)
pm["match_rows_not_in_lineup"] = (~pm.in_lineup).astype(int)
pm["team"] = [gm.at[a, "home_team"] if s == "home" else gm.at[a, "away_team"] for a, s in zip(pm.match_key, pm.side)]
for c in ("date", "competition", "season_label", "retrieved_at"):
    pm[c] = pm["match_key"].map(gm[c])
pm["source_player_id"] = np.nan
pm["subbed_off"] = (pm["subbed_off"] > 0).astype(float)
SUMS = ["appearances", "starts", "sub_appearances", "subbed_off", "goals", "penalty_goals", "own_goals", "yellow_cards", "red_cards",
        "lineup_table_for_match", "match_rows_not_in_lineup"]
pm["events_available"] = True
mt_kept["events_available"] = True
build_source(SRC, pm, mt_kept, ex, SUMS, "m11_player_year",
             "soccer_r2/data/m11_matches.csv, m11_lineups.csv, m11_goals.csv, m11_cards.csv, m11_subs.csv, m11_own_goal_rows_old_competitions.csv; m11x_matches.csv, m11x_lineups.csv.gz, m11x_goals.csv, m11x_cards.csv, m11x_subs.csv",
             extra_summary=dict(player_match_rows=len(pm), bench_rows_never_on_dropped=n_bench, matches_without_lineup_table=int(len(mt_kept) - mt_kept.match_key.isin(lineup_matches).sum()),
                                other_card_rows=int(pm.other_cards.sum())))
