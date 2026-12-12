"""Cross-check: TM-mirror games vs football-data.co.uk mirror (xgabora_matches.csv.gz) by competition and date: counts of (date, home goals, away goals) triples
that appear in both (multiset intersection). Writes data/_xcheck_tm_vs_xgabora_1212.csv."""
import pandas as pd, collections
D = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/soccer_r2/data"
MAP = {"E0": "GB1", "SP1": "ES1", "I1": "IT1", "D1": "L1", "F1": "FR1", "N1": "NL1", "P1": "PO1", "T1": "TR1", "B1": "BE1", "G1": "GR1", "SC0": "SC1"}
x = pd.read_csv(D + "/xgabora_matches.csv.gz", usecols=["Division", "MatchDate", "FTHome", "FTAway"]); x = x[x.Division.isin(MAP) & (x.MatchDate >= "2021-01-01")]
g = pd.read_csv(D + "/tm_games_1212.csv.gz", usecols=["competition_id", "date", "home_club_goals", "away_club_goals"]); g = g[g.competition_id.isin(MAP.values())]
rows = []
for div, cid in MAP.items():
    a = collections.Counter(zip(x[x.Division == div].MatchDate, x[x.Division == div].FTHome.astype(int), x[x.Division == div].FTAway.astype(int)))
    gg = g[g.competition_id == cid]; b = collections.Counter(zip(gg.date, gg.home_club_goals.astype(int), gg.away_club_goals.astype(int)))
    common = sum((a & b).values()); rows.append(dict(competition_id=cid, football_data_division=div, fd_matches=sum(a.values()), tm_matches=sum(b.values()), triples_in_both=common,
                  share_of_overlap_window=round(common / max(1, min(sum(a.values()), sum(b.values()))), 4)))
r = pd.DataFrame(rows); r.to_csv(D + "/_xcheck_tm_vs_xgabora_1212.csv", index=False); print(r.to_string())
