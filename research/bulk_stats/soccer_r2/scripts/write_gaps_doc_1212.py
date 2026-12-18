"""Writes GAPS_1212.md and data/_gap_closure_1212.csv from the current tables (rerunnable)."""
import csv, glob, gzip, os
import pandas as pd
D = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/soccer_r2"; PY = D + "/../player_year/soccer/data"
def rg(p, **k): return pd.read_csv(p, dtype=str, **k)
tm_g = rg(D + "/data/tm_games_1212.csv.gz"); tm_a = pd.concat([rg(f) for f in sorted(glob.glob(D + "/data/tm_appearances_1212_part*.csv.gz"))])
tm_g["year"] = tm_g.date.str[:4]; withapp = set(tm_a.game_id)
tm_g["has_app"] = tm_g.game_id.isin(withapp)
STD = {"BE1": "BEL-1", "ES1": "ESP-LL", "L1": "GER-BL", "GR1": "GRE-1", "IT1": "ITA-SA", "NL1": "NED-ED", "PO1": "POR-PL", "SC1": "SCO-1", "TR1": "TUR-1", "CIT": "ITA-CI", "SFA": "SCO-CUP",
       "DK1": "XGABORA-DEN", "RU1": "XGABORA-RUS", "A1": "XGABORA-AUT", "ARG1": "XGABORA-ARG", "MEX1": "XGABORA-MEX", "NO1": "XGABORA-NOR", "PL1": "XGABORA-POL", "RO1": "XGABORA-ROM",
       "C1": "XGABORA-SUI", "SE1": "XGABORA-SWE", "JAP1": "XGABORA-JAP", "AUS1": "AUS-AL"}
tm_g["std"] = tm_g.competition_id.map(STD)
tmc = tm_g[tm_g["std"].notna()].groupby(["std", "year"]).agg(games=("game_id", "size"), with_app=("has_app", "sum")).reset_index()
jm = rg(D + "/data/jleague_matches_1212.csv.gz") if os.path.exists(D + "/data/jleague_matches_1212.csv.gz") else pd.DataFrame(columns=["date", "competition_name_en"])
jm["year"] = jm.date.str[:4]
bm = rg(D + "/data/bundesliga_matches_1212.csv.gz"); bm["year"] = bm.kickoff_utc.str[:4]
bm["std"] = bm.competition.map({"2bundesliga": "GER-B2", "bundesliga": "GER-BL"})
bmc = bm.groupby(["std", "year"]).size().reset_index(name="matches")
S = rg(PY + "/competition_year_player_coverage_summary.csv"); S = S[S.any_player_data == "False"]
rows = []
for _, r in S.iterrows():
    c, y = r.std_competition, r.year; tms = tmc[(tmc["std"] == c) & (tmc.year == y)]; b = bmc[(bmc["std"] == c) & (bmc.year == y)]
    jl = int(len(jm[jm.year == y]) > 0 and c == "XGABORA-JAP") and len(jm[(jm.year == y) & jm.competition_name_en.isin(["J1", "J2", "J3"])])
    rows.append(dict(std_competition=c, year=y, team_level_matches=r.best_team_level_matches, tm_mirror_matches=int(tms.games.iloc[0]) if len(tms) else 0, tm_mirror_matches_with_player_rows=int(tms.with_app.iloc[0]) if len(tms) else 0,
                     bundesliga_com_matches=int(b.matches.iloc[0]) if len(b) else 0, jleague_matches_downloaded_so_far=jl or 0))
pd.DataFrame(rows).to_csv(D + "/data/_gap_closure_1212.csv", index=False)
print(len(rows), "gap rows written")
