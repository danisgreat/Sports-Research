"""fox_soccer_player_year: Fox Sports soccer player x competition x season label x calendar year x team.
Inputs (fox_r2/data/soccer): games.csv (dates, scores), lineups.csv (starters / substitutes with the per-player event text
such as "Goal 23', 45'+2'; Sub Out 76'"), soccer_games_extra.csv (retrieved_at). Run: python3 -I build_fox.py"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

SRC = "fox_soccer"
D = "fox_r2/data/soccer/"
g = rd(D + "games.csv")
gx = rd(D + "soccer_games_extra.csv", usecols=["game_id", "retrieved_at"])
g = g.merge(gx.drop_duplicates("game_id"), on="game_id", how="left")
PREFIXES = ["international-club-friendlies", "efl-cup", "eredivisie", "europa-league", "laliga-2", "ligue1", "paraguayan-primera-division",
            "chilean-primera-division", "australian-a-league-women", "fifa-arab-cup", "friendlies-men", "italian-coppa-italia", "ncaa-mens-soccer", "scottish-cup"]


def comp_group(c):
    if isinstance(c, str) and c.startswith("OTHER:"):
        s = c[6:]
        for p in PREFIXES:
            if s == p or s.startswith(p + "-"):
                return "OTHER:" + p
    return c


g["competition_group"] = g["competition"].map(comp_group)
mt = pd.DataFrame(dict(match_key=g.game_id, competition=g.competition_group, season_label=g.season, date=norm_date(g.date),
                       home_team=g.home_team, away_team=g.away_team, home_score=g.home_score, away_score=g.away_score,
                       is_final=g.is_final, retrieved_at=g.retrieved_at, competition_source_value=g.competition))
mt_kept, ex = window(mt, SRC)
nonfinal = mt_kept[mt_kept.is_final != "True"]
ex["note"] = f"date = games.csv date column (local date as written, not the UTC kickoff date); {len(nonfinal)} non-final game(s) kept in the match table: {','.join(nonfinal.match_key)}"
mt_kept = mt_kept[mt_kept.is_final == "True"].copy()
ex["matches_kept"] = len(mt_kept)

l = rd(D + "lineups.csv")
l = l[l.game_id.isin(set(mt_kept.match_key))].copy()
gm = mt_kept.set_index("match_key")
# team name: use the lineup value, fall back to the game's home / away team when blank
l["team_fill"] = l["team"]
nulls = l["team"].isna()
l.loc[nulls, "team_fill"] = [gm.at[gid, "home_team"] if s == "home" else gm.at[gid, "away_team"] for gid, s in zip(l.loc[nulls, "game_id"], l.loc[nulls, "side"])]
l["source_player_id"] = l["player_uri"].str.extract(r"athletes/(\d+)")[0]
TIME = r"\d+(?:\+\d+)?'"


def parse(ev):
    r = dict(goals=0, own_goals=0, yellow_cards=0, second_yellow_red_cards=0, red_cards=0, sub_in=0, sub_out=0)
    if not isinstance(ev, str):
        return r
    for tok in ev.split(";"):
        tok = tok.strip()
        n = len(re.findall(TIME, tok))
        if tok.startswith("Own Goal"):
            r["own_goals"] += n
        elif tok.startswith("Goal"):
            r["goals"] += n
        elif tok.startswith("Yellow and Red Card"):
            r["second_yellow_red_cards"] += n
        elif tok.startswith("Yellow Card"):
            r["yellow_cards"] += n
        elif tok.startswith("Red Card"):
            r["red_cards"] += n
        elif tok.startswith("Sub In"):
            r["sub_in"] += max(n, 1)
        elif tok.startswith("Sub Out"):
            r["sub_out"] += max(n, 1)
    return r


pe = pd.DataFrame([parse(e) for e in l["events"]], index=l.index)
l = pd.concat([l, pe], axis=1)
l["is_starter"] = (l["role"] == "STARTERS").astype(int)
# one player-match row per (game, player): the 4 pairs listed twice (starter + substitute rows for one person) are merged
agg = l.groupby(["game_id", "side", "source_player_id"], as_index=False).agg(
    team=("team_fill", "first"), player_name=("player", "first"), is_starter=("is_starter", "max"), sub_in=("sub_in", "max"), sub_out=("sub_out", "sum"),
    goals=("goals", "sum"), own_goals=("own_goals", "sum"), yellow_cards=("yellow_cards", "sum"),
    second_yellow_red_cards=("second_yellow_red_cards", "sum"), red_cards=("red_cards", "sum"), rows=("player", "size"))
dups_merged = int((agg["rows"] > 1).sum())
pm = agg.rename(columns={"game_id": "match_key"})
has_ev = l.groupby("game_id")["events"].apply(lambda x: x.notna().any())
mt_kept["events_available"] = mt_kept["match_key"].map(has_ev).fillna(False).astype(bool)
pm["events_available"] = pm["match_key"].map(has_ev).fillna(False).astype(bool)
pm["appearances"] = ((pm.is_starter == 1) | (pm.sub_in > 0)).astype(int)
# a substitute's appearance is only known from the "Sub In" text; where a match carries no event text at all the bench rows are dropped
unknown_sub = (pm.is_starter == 0) & (~pm.events_available)
n_unknown_sub = int(unknown_sub.sum())
pm = pm[~unknown_sub].copy()
EVC = ["sub_in", "sub_out", "goals", "own_goals", "yellow_cards", "second_yellow_red_cards", "red_cards"]
for c in EVC:                      # event columns are blank (not 0) for matches without any event text
    pm.loc[~pm.events_available, c] = np.nan
pm["matches_with_event_text"] = pm["events_available"].astype(int)
pm["starts"] = pm["is_starter"]
pm["sub_appearances"] = ((pm.is_starter == 0) & (pm.sub_in > 0)).astype(float).where(pm.events_available)
pm["subbed_off"] = (pm.sub_out > 0).astype(float).where(pm.events_available)
unused = int(((pm.appearances == 0) & pm.events_available).sum())
pm = pm[(pm.appearances == 1) | ((pm.yellow_cards.fillna(0) + pm.second_yellow_red_cards.fillna(0) + pm.red_cards.fillna(0) + pm.goals.fillna(0) + pm.own_goals.fillna(0)) > 0)].copy()
for c in ("date", "competition", "season_label", "retrieved_at", "competition_source_value"):
    pm[c] = pm["match_key"].map(gm[c])
SUMS = ["appearances", "starts", "matches_with_event_text", "sub_appearances", "subbed_off", "goals", "own_goals", "yellow_cards", "second_yellow_red_cards", "red_cards"]
build_source(SRC, pm, mt_kept, ex, SUMS, "fox_soccer_player_year", "fox_r2/data/soccer/lineups.csv; games.csv; soccer_games_extra.csv (retrieved_at)",
             extra_summary=dict(player_match_rows=len(pm), unused_substitute_rows_dropped=unused, bench_rows_dropped_no_event_text_in_match=n_unknown_sub, duplicate_player_rows_merged=dups_merged,
                                lineup_rows_team_blank_filled_from_game=int(nulls.sum()),
                                matches_with_lineup_rows_but_no_event_text=int((~mt_kept.events_available & mt_kept.match_key.isin(set(l.game_id))).sum()),
                                matches_without_any_lineup_rows=int((~mt_kept.match_key.isin(set(l.game_id))).sum())))
