"""Gather the per-source parts into data/coverage_by_competition_year.csv, goal_check_by_competition_year.csv, exclusions_by_source.csv,
output_files.csv, source_summary.csv and the competition-year coverage summary (competitions / years without per-player data).
Run after the build_*.py scripts: python3 -I combine.py"""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

def cat(pattern):
    fs = sorted(glob.glob(f"{PARTS}/{pattern}"))
    return pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)

cov = cat("*__coverage.csv")
gc = cat("*__goalcheck_by_comp_year.csv")
k = ["source", "competition", "season_label", "calendar_year"]
cov["season_label"] = cov["season_label"].astype(str)
gc["season_label"] = gc["season_label"].astype(str)
tab = cov.merge(gc, on=k, how="left")
for c in ("matches_checked", "matches_equal_with_og", "matches_equal_goals_only", "matches_events_available", "matches_equal_with_og_events_available"):
    tab[c] = tab[c].fillna(0).astype(int)
for c in ("output_rows", "distinct_players", "distinct_teams"):
    tab[c] = tab[c].fillna(0).astype(int)
tab["has_player_rows"] = tab["output_rows"] > 0
cols = ["source", "competition", "season_label", "calendar_year", "matches_in_source", "matches_with_player_rows", "matches_without_player_rows",
        "output_rows", "distinct_players", "distinct_teams", "first_match_date", "last_match_date",
        "matches_checked", "matches_equal_with_og", "match_rate_with_og", "matches_equal_goals_only", "match_rate_goals_only",
        "matches_events_available", "matches_equal_with_og_events_available",
        "player_goals_sum", "own_goals_sum", "player_plus_og_sum", "team_score_sum", "goal_difference_vs_team_scores", "comp_year_total_equal"]
tab = tab[cols].sort_values(["source", "competition", "calendar_year", "season_label"])
tab.to_csv(f"{DATA}/coverage_by_competition_year.csv", index=False)
gc.sort_values(k).to_csv(f"{DATA}/goal_check_by_competition_year.csv", index=False)
cat("*__exclusions.csv").to_csv(f"{DATA}/exclusions_by_source.csv", index=False)
files = cat("*__files.csv")
files.to_csv(f"{DATA}/output_files.csv", index=False)
summ = cat("*__summary.csv")
summ["match_rate_with_og"] = (summ["matches_equal_with_og"] / summ["matches_checked"]).round(4)
summ["comp_year_rate_total_equal"] = (summ["comp_years_goal_total_equal"] / summ["comp_years"]).round(4)
summ.to_csv(f"{DATA}/source_summary.csv", index=False)
print(summ[["source", "output_rows", "distinct_players", "matches_checked", "matches_equal_with_og", "match_rate_with_og", "comp_years", "comp_years_goal_total_equal"]].to_string())

# ---------------------------------------------------------------- competition-year universe (team level tables) vs player rows
STD = {  # source competition label -> standard competition
    "fotmob": {"Premier League": "ENG-PL", "Championship": "ENG-CH", "LaLiga": "ESP-LL", "Bundesliga": "GER-BL", "Serie A": "ITA-SA", "Ligue 1": "FRA-L1",
               "Eredivisie": "NED-ED", "Liga Portugal": "POR-PL", "Série A": "BRA-SA", "MLS": "USA-MLS", "Copa Libertadores": "CONMEBOL-LIB",
               "Champions League": "UEFA-CL", "Europa League": "UEFA-EL", "World Cup": "WORLD-WC"},
    "fox_soccer": {"Premier League": "ENG-PL", "La Liga": "ESP-LL", "Serie A": "ITA-SA", "Bundesliga": "GER-BL", "UEFA Champions League": "UEFA-CL", "MLS": "USA-MLS",
                   "OTHER:eredivisie": "NED-ED", "OTHER:europa-league": "UEFA-EL", "OTHER:laliga-2": "ESP-L2", "OTHER:efl-cup": "ENG-LC",
                   "OTHER:paraguayan-primera-division": "PAR-1", "OTHER:ligue1": "FRA-L1", "OTHER:chilean-primera-division": "CHI-1",
                   "OTHER:australian-a-league-women": "AUS-ALW", "OTHER:international-club-friendlies": "CLUB-FRIENDLY", "OTHER:fifa-arab-cup": "FIFA-ARAB", "OTHER:friendlies-men": "FRIENDLY",
                   "OTHER:italian-coppa-italia": "ITA-CI", "OTHER:ncaa-mens-soccer": "USA-NCAA", "OTHER:scottish-cup": "SCO-CUP"},
    "futbol24": {"Premier League": "ENG-PL", "Championship": "ENG-CH", "Ligue 1": "FRA-L1", "Eredivisie": "NED-ED", "Primeira Liga": "POR-PL", "MLS": "USA-MLS",
                 "MLS Cup Playoffs": "USA-MLS", "Copa Libertadores": "CONMEBOL-LIB"},
    "pl_sdp": {"Premier League": "ENG-PL"},
    "statsbomb": {"UEFA Euro": "UEFA-EURO", "FIFA World Cup": "WORLD-WC", "Copa America": "CONMEBOL-CA", "Major League Soccer": "USA-MLS"},
    "statsbomb_r1": {"Bundesliga": "GER-BL", "Ligue 1": "FRA-L1"},
    "11v11": {"Premier League": "ENG-PL", "EFL Championship": "ENG-CH", "UEFA Champions League": "UEFA-CL", "UEFA Europa League": "UEFA-EL", "FIFA World Cup": "WORLD-WC",
              "UEFA Euro": "UEFA-EURO", "Copa America": "CONMEBOL-CA"},
}
CODE = {"AUS-AL": "AUS-AL", "BRA-SA": "BRA-SA", "ENG-CH": "ENG-CH", "ENG-PL": "ENG-PL", "ESP-LL": "ESP-LL", "FRA-L1": "FRA-L1", "GER-BL": "GER-BL", "ITA-SA": "ITA-SA",
        "NED-ED": "NED-ED", "POR-PL": "POR-PL", "UEFA-CL": "UEFA-CL"}
for s in ("skillcorner", "brasileirao", "openfootball", "wikipedia"):
    STD[s] = CODE
pl = tab.copy()
def std(r):
    if r["source"] == "martj42":
        return "INTL:" + r["competition"]
    return STD.get(r["source"], {}).get(r["competition"], "UNMAPPED:" + str(r["competition"]))
pl["std_competition"] = pl.apply(std, axis=1)
unm = pl[pl.std_competition.str.startswith("UNMAPPED")]
if len(unm):
    print("UNMAPPED", unm[["source", "competition"]].drop_duplicates().to_string())
pl["year"] = pl["calendar_year"]
per_src = pl.groupby(["std_competition", "year", "source"]).agg(matches_in_source=("matches_in_source", "sum"), matches_with_player_rows=("matches_with_player_rows", "sum")).reset_index()

# team level universe tables not covered by a player source
uni = []
def addu(name, df, comp, date):
    d = pd.DataFrame(dict(std_competition=comp, date=norm_date(date)))
    d = d[d.date.notna() & (d.date >= FIRST_DAY) & (d.date <= CUTOFF)]
    d["year"] = d.date.str[:4].astype(int)
    g = d.groupby(["std_competition", "year"]).size().reset_index(name="matches")
    g.insert(0, "team_level_table", name)
    uni.append(g)
g1 = rd("soccer/data/games.csv"); g1 = g1[g1.status == "played"]
addu("soccer/data/games.csv (openfootball)", g1, g1.competition_code, g1.date)
g2 = rd("soccer_r2/data/games_openfootball_r2.csv"); g2 = g2[g2.status == "played"]
addu("soccer_r2/data/games_openfootball_r2.csv", g2, g2.competition_code, g2.date)
xg = rd("soccer_r2/data/xgabora_matches.csv.gz")
DIV = {"E0": "ENG-PL", "E1": "ENG-CH", "E2": "ENG-L1", "E3": "ENG-L2", "EC": "ENG-NAT", "SC0": "SCO-1", "SC1": "SCO-2", "SC2": "SCO-3", "SC3": "SCO-4", "D1": "GER-BL",
       "D2": "GER-B2", "I1": "ITA-SA", "I2": "ITA-SB", "SP1": "ESP-LL", "SP2": "ESP-L2", "F1": "FRA-L1", "F2": "FRA-L2", "N1": "NED-ED", "B1": "BEL-1", "P1": "POR-PL",
       "T1": "TUR-1", "G1": "GRE-1", "USA": "USA-MLS", "BRA": "BRA-SA"}
addu("soccer_r2/data/xgabora_matches.csv.gz (team stats, football-data.co.uk)", xg, xg.Division.map(lambda x: DIV.get(x, "XGABORA-" + str(x))), xg.MatchDate)
for nm, f, cc in (("m11_matches", "soccer_r2/data/m11_matches.csv", "competition_code"), ("m11x_matches", "soccer_r2/data/m11x_matches.csv", "competition_code")):
    d = rd(f); d = d[d.home_score.notna()]
    addu(nm + ".csv (11v11, played)", d, d[cc], d.date)
fm = rd("soccer_r2/data/fotmob_matches.csv.gz", usecols=["league", "kickoff_utc"])
addu("fotmob_matches.csv.gz", fm, fm.league.map(STD["fotmob"]), fm.kickoff_utc)
fx = rd("fox_r2/data/soccer/games.csv", usecols=["competition", "date"])
def fxc(c):
    if c.startswith("OTHER:"):
        s = c[6:]
        for p in ("international-club-friendlies", "efl-cup", "eredivisie", "europa-league", "laliga-2", "ligue1", "paraguayan-primera-division", "chilean-primera-division",
                  "australian-a-league-women", "fifa-arab-cup", "friendlies-men", "italian-coppa-italia", "ncaa-mens-soccer", "scottish-cup"):
            if s == p or s.startswith(p + "-"):
                return STD["fox_soccer"]["OTHER:" + p]
        return "FOX-OTHER:" + s
    return STD["fox_soccer"].get(c, "FOX:" + c)
addu("fox_r2 games.csv", fx, fx.competition.map(fxc), fx.date)
f2 = rd("browser_r2/data/f24_matches.csv.gz", usecols=["league", "date"])
addu("f24_matches.csv.gz", f2, f2.league.map(STD["futbol24"]), f2.date)
uni = pd.concat(uni, ignore_index=True)
best = uni.groupby(["std_competition", "year"]).agg(best_team_level_matches=("matches", "max"),
                                                    team_level_tables=("team_level_table", lambda x: "; ".join(sorted(set(x))))).reset_index()
ps = per_src.pivot_table(index=["std_competition", "year"], columns="source", values="matches_with_player_rows", aggfunc="sum").reset_index()
ps.columns = [c if c in ("std_competition", "year") else f"player_matches_{c}" for c in ps.columns]
summ_t = best.merge(ps, on=["std_competition", "year"], how="outer")
pcols = [c for c in summ_t.columns if c.startswith("player_matches_")]
summ_t["best_player_source_matches"] = summ_t[pcols].max(axis=1).fillna(0).astype(int)
summ_t["best_team_level_matches"] = summ_t["best_team_level_matches"].fillna(0).astype(int)
summ_t["any_player_data"] = summ_t["best_player_source_matches"] > 0
summ_t["best_player_share_of_team_level"] = (summ_t["best_player_source_matches"] / summ_t["best_team_level_matches"].replace(0, np.nan)).round(3)
summ_t = summ_t.sort_values(["std_competition", "year"])
summ_t.to_csv(f"{DATA}/competition_year_player_coverage_summary.csv", index=False)
nodata = summ_t[(~summ_t.any_player_data) & (summ_t.best_team_level_matches > 0)]
nd = nodata.groupby("std_competition").agg(years_without_player_data=("year", lambda x: ",".join(map(str, sorted(x)))), team_level_matches=("best_team_level_matches", "sum")).reset_index()
alls = summ_t.groupby("std_competition").agg(years_with_player_data=("year", lambda x: ",".join(str(y) for y, a in zip(summ_t.loc[x.index, "year"], summ_t.loc[x.index, "any_player_data"]) if a))).reset_index()
nd = nd.merge(alls, on="std_competition", how="left")
nd.to_csv(f"{DATA}/competitions_without_player_data.csv", index=False)
print(nd.to_string())
