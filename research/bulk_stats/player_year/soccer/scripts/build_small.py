"""Goal / card / minutes tables from the smaller player-level sources, one output table each (no cross-source merging):
  skillcorner_player_year  (SkillCorner open data, A-League Men 2024-25, 20 matches; player ids)
  brasileirao_player_year  (adaoduque/Brasileirao_Dataset: goals + cards, Serie A 2021-2024; names only)
  openfootball_player_year (openfootball Football.TXT scorer lines: EPL, Bundesliga, La Liga, Serie A, Ligue 1 2025-26; names only)
  martj42_player_year      (martj42/international_results goalscorers 2021 on; names only; competition = tournament)
  wikipedia_player_year    (Wikipedia football boxes: Champions League 2021-22 on, play-offs, A-League finals; names only)
Own-goal rows in all these sources are written under the credited side; the scorer is on the other side. Run: python3 -I build_small.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

D = "soccer_r2/data/"
OPP = {"home": "away", "away": "home"}


def side_team(gm, mid, side):
    return gm.at[mid, "home_team"] if side == "home" else gm.at[mid, "away_team"]


# ------------------------------------------------------------------ SkillCorner
def skillcorner():
    SRC = "skillcorner"
    g = rd(D + "skillcorner_games.csv")
    mt = pd.DataFrame(dict(match_key=g.source_game_id, competition=g.competition_code, season_label=g.season, date=norm_date(g.date),
                           home_team=g.home_team, away_team=g.away_team, home_score=g.home_ft, away_score=g.away_ft))
    mt_kept, ex = window(mt, SRC)
    ex["note"] = "date = date column of skillcorner_games.csv"
    gm = mt_kept.set_index("match_key")
    p = rd(D + "skillcorner_player_game.csv")
    p = p[p.source_game_id.isin(set(mt_kept.match_key))].copy()
    for c in ("started", "minutes_played", "goals", "own_goals", "yellow_cards", "red_cards"):
        p[c] = num(p[c])
    pm = p.rename(columns={"source_game_id": "match_key", "player_id": "source_player_id", "player": "player_name", "minutes_played": "minutes", "started": "starts"})
    pm["appearances"] = (pm["minutes"] > 0).astype(int)
    pm["sub_appearances"] = ((pm.appearances == 1) & (pm.starts == 0)).astype(int)
    unused = int((pm.appearances == 0).sum())
    pm = pm[pm.appearances == 1].copy()
    for c in ("date", "competition", "season_label"):
        pm[c] = pm["match_key"].map(gm[c])
    # side by team name against the games table
    hn = pm["match_key"].map(gm["home_team"])
    pm["side"] = np.where(pm["team"] == hn, "home", "away")
    SUMS = ["appearances", "starts", "sub_appearances", "minutes", "goals", "own_goals", "yellow_cards", "red_cards"]
    build_source(SRC, pm, mt_kept, ex, SUMS, "skillcorner_player_year", "soccer_r2/data/skillcorner_player_game.csv; skillcorner_games.csv",
                 extra_summary=dict(player_match_rows=len(pm), non_playing_rows_dropped=unused))


# ------------------------------------------------------------------ Brasileirao
def brasileirao():
    SRC = "brasileirao"
    g = rd(D + "brasileirao_games.csv")
    mt = pd.DataFrame(dict(match_key=g.source_game_id, competition=g.competition_code, season_label=g.season, date=norm_date(g.date),
                           home_team=g.home_team, away_team=g.away_team, home_score=g.home_ft, away_score=g.away_ft))
    mt_kept, ex = window(mt, SRC)
    ex["note"] = "date = date column of brasileirao_games.csv (no player appearance / minutes data in the source: goals and cards only)"
    gm = mt_kept.set_index("match_key")
    ids = set(mt_kept.match_key)
    go = rd(D + "brasileirao_goals.csv")
    go = go[go.source_game_id.isin(ids)]
    ca = rd(D + "brasileirao_cards.csv")
    ca = ca[ca.source_game_id.isin(ids)]
    cred = []
    for r in go.itertuples(index=False):
        s = "home" if r.team == gm.at[r.source_game_id, "home_team"] else "away"
        if r.goal_type == "Gol Contra":
            cred.append((r.source_game_id, OPP[s], r.player, "own_goals"))
        else:
            cred.append((r.source_game_id, s, r.player, "goals"))
            if r.goal_type == "Penalty":
                cred.append((r.source_game_id, s, r.player, "penalty_goals"))
    for r in ca.itertuples(index=False):
        s = "home" if r.team == gm.at[r.source_game_id, "home_team"] else "away"
        cred.append((r.source_game_id, s, r.player, {"Amarelo": "yellow_cards", "Vermelho": "red_cards"}.get(r.card, "other_cards")))
    cr = pd.DataFrame(cred, columns=["match_key", "side", "player_name", "stat"])
    nplayer_null = int(cr.player_name.isna().sum())
    cr = cr[cr.player_name.notna()].copy()
    cr["n"] = 1
    pm = cr.pivot_table(index=["match_key", "side", "player_name"], columns="stat", values="n", aggfunc="sum", fill_value=0).reset_index()
    SUMS = ["goals", "penalty_goals", "own_goals", "yellow_cards", "red_cards"]
    for c in SUMS:
        if c not in pm.columns:
            pm[c] = 0
    pm["team"] = [side_team(gm, a, s) for a, s in zip(pm.match_key, pm.side)]
    for c in ("date", "competition", "season_label"):
        pm[c] = pm["match_key"].map(gm[c])
    pm["source_player_id"] = np.nan
    build_source(SRC, pm, mt_kept, ex, SUMS, "brasileirao_player_year", "soccer_r2/data/brasileirao_goals.csv; brasileirao_cards.csv; brasileirao_games.csv",
                 universe="all_matches", extra_summary=dict(player_match_rows=len(pm), card_rows_without_player_name=nplayer_null))


# ------------------------------------------------------------------ openfootball
def openfootball():
    SRC = "openfootball"
    g1 = rd("soccer/data/games.csv")
    g2 = rd(D + "games_openfootball_r2.csv")
    gg = pd.concat([g1, g2], ignore_index=True)
    go1 = rd("soccer/data/goals.csv")
    go2 = rd(D + "goals_openfootball_r2.csv")
    go = pd.concat([go1, go2], ignore_index=True)
    withgoals = set(zip(go.competition_code, go.season))           # only competition-seasons whose files carry scorer lines
    gg = gg[[(a, b) in withgoals for a, b in zip(gg.competition_code, gg.season)]]
    gg = gg[gg.status == "played"]
    mt = pd.DataFrame(dict(match_key=gg.game_id, competition=gg.competition_code, season_label=gg.season, date=norm_date(gg.date),
                           home_team=gg.home_team, away_team=gg.away_team, home_score=gg.home_ft, away_score=gg.away_ft))
    mt_kept, ex = window(mt, SRC)
    ex["note"] = "only competition-seasons that have scorer lines; played games only; score = FT incl. extra time where played"
    gm = mt_kept.set_index("match_key")
    go = go[go.game_id.isin(set(mt_kept.match_key))].copy()
    rows = []
    for r in go.itertuples(index=False):
        if r.own_goal == "1":
            rows.append((r.game_id, OPP[r.side], r.player, "own_goals"))
        else:
            rows.append((r.game_id, r.side, r.player, "goals"))
            if r.penalty == "1":
                rows.append((r.game_id, r.side, r.player, "penalty_goals"))
    cr = pd.DataFrame(rows, columns=["match_key", "side", "player_name", "stat"])
    cr["n"] = 1
    pm = cr.pivot_table(index=["match_key", "side", "player_name"], columns="stat", values="n", aggfunc="sum", fill_value=0).reset_index()
    SUMS = ["goals", "penalty_goals", "own_goals"]
    for c in SUMS:
        if c not in pm.columns:
            pm[c] = 0
    pm["team"] = [side_team(gm, a, s) for a, s in zip(pm.match_key, pm.side)]
    for c in ("date", "competition", "season_label"):
        pm[c] = pm["match_key"].map(gm[c])
    pm["source_player_id"] = np.nan
    build_source(SRC, pm, mt_kept, ex, SUMS, "openfootball_player_year",
                 "soccer/data/goals.csv; soccer/data/games.csv; soccer_r2/data/goals_openfootball_r2.csv; soccer_r2/data/games_openfootball_r2.csv",
                 universe="all_matches", extra_summary=dict(player_match_rows=len(pm)))


# ------------------------------------------------------------------ martj42
def martj42():
    SRC = "martj42"
    r = rd(D + "martj42_results.csv.gz")
    s = rd(D + "martj42_goalscorers.csv.gz")
    r["match_key"] = r.date + "|" + r.home_team + "|" + r.away_team
    s["match_key"] = s.date + "|" + s.home_team + "|" + s.away_team
    dup_keys = int(r.duplicated("match_key").sum())
    r = r.drop_duplicates("match_key")
    mt = pd.DataFrame(dict(match_key=r.match_key, competition=r.tournament, season_label="not_in_source", date=norm_date(r.date),
                           home_team=r.home_team, away_team=r.away_team, home_score=r.home_score, away_score=r.away_score,
                           retrieved_at=r.retrieved_at))
    mt_kept, ex = window(mt, SRC)
    ex["note"] = f"date = results date; the source has no season label (season_label = not_in_source); {dup_keys} duplicate date+home+away key(s) in results dropped; goalscorer file lists scorers for only some matches"
    gm = mt_kept.set_index("match_key")
    s = s[s.match_key.isin(set(mt_kept.match_key))].copy()
    unmatched_scorer_rows = int((~s.match_key.isin(set(mt_kept.match_key))).sum())
    rows = []
    for t in s.itertuples(index=False):
        h = gm.at[t.match_key, "home_team"]
        credited = "home" if t.team == h else "away"
        if t.own_goal == "TRUE":
            rows.append((t.match_key, OPP[credited], t.scorer, "own_goals", t.retrieved_at))
        else:
            rows.append((t.match_key, credited, t.scorer, "goals", t.retrieved_at))
            if t.penalty == "TRUE":
                rows.append((t.match_key, credited, t.scorer, "penalty_goals", t.retrieved_at))
            if isinstance(t.assist, str):
                rows.append((t.match_key, credited, t.assist, "assists", t.retrieved_at))
    cr = pd.DataFrame(rows, columns=["match_key", "side", "player_name", "stat", "retrieved_at"])
    cr["n"] = 1
    pm = cr.pivot_table(index=["match_key", "side", "player_name"], columns="stat", values="n", aggfunc="sum", fill_value=0).reset_index()
    ra = cr.groupby(["match_key", "side", "player_name"])["retrieved_at"].min().reset_index()
    pm = pm.merge(ra, on=["match_key", "side", "player_name"])
    SUMS = ["goals", "penalty_goals", "own_goals", "assists"]
    for c in SUMS:
        if c not in pm.columns:
            pm[c] = 0
    pm["team"] = [side_team(gm, a, s_) for a, s_ in zip(pm.match_key, pm.side)]
    for c in ("date", "competition", "season_label"):
        pm[c] = pm["match_key"].map(gm[c])
    pm["source_player_id"] = np.nan
    mt_kept["events_available"] = mt_kept["match_key"].isin(set(s.match_key)) | ((num(mt_kept.home_score) + num(mt_kept.away_score)) == 0)
    build_source(SRC, pm, mt_kept, ex, SUMS, "martj42_player_year", "soccer_r2/data/martj42_goalscorers.csv.gz; martj42_results.csv.gz",
                 universe="all_matches", extra_summary=dict(player_match_rows=len(pm), scorer_rows_in_window=len(s), results_duplicate_keys=dup_keys))


# ------------------------------------------------------------------ Wikipedia football boxes
def wikipedia():
    SRC = "wikipedia"
    wm = rd(D + "wiki_footballbox_matches.csv")
    go = rd(D + "wiki_footballbox_goals.csv")
    mt = pd.DataFrame(dict(match_key=wm.box_id, competition=wm.competition_code, season_label=wm.season, date=norm_date(wm.date),
                           home_team=wm.home_team, away_team=wm.away_team, home_score=wm.home_score, away_score=wm.away_score,
                           section=wm.section, page_title=wm.page_title))
    mt_kept, ex = window(mt, SRC)
    ex["note"] = "football boxes of saved Wikipedia season pages; boxes without a date are excluded; score = home_score / away_score as parsed (extra-time score; shoot-outs excluded)"
    gm = mt_kept.set_index("match_key")
    go = go[go.box_id.isin(set(mt_kept.match_key))]
    rows = []
    for r in go.itertuples(index=False):
        if r.own_goal == "1":
            rows.append((r.box_id, OPP[r.side], r.player, "own_goals"))
        else:
            rows.append((r.box_id, r.side, r.player, "goals"))
            if r.penalty == "1":
                rows.append((r.box_id, r.side, r.player, "penalty_goals"))
    cr = pd.DataFrame(rows, columns=["match_key", "side", "player_name", "stat"])
    cr = cr[cr.player_name.notna()]
    cr["n"] = 1
    pm = cr.pivot_table(index=["match_key", "side", "player_name"], columns="stat", values="n", aggfunc="sum", fill_value=0).reset_index()
    SUMS = ["goals", "penalty_goals", "own_goals"]
    for c in SUMS:
        if c not in pm.columns:
            pm[c] = 0
    pm["team"] = [side_team(gm, a, s) for a, s in zip(pm.match_key, pm.side)]
    for c in ("date", "competition", "season_label"):
        pm[c] = pm["match_key"].map(gm[c])
    pm["source_player_id"] = np.nan
    build_source(SRC, pm, mt_kept, ex, SUMS, "wikipedia_player_year", "soccer_r2/data/wiki_footballbox_goals.csv; wiki_footballbox_matches.csv",
                 extra_summary=dict(player_match_rows=len(pm)))


if __name__ == "__main__":
    which = sys.argv[1:] or ["skillcorner", "brasileirao", "openfootball", "martj42", "wikipedia"]
    for w in which:
        globals()[w]()
