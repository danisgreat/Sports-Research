import pandas as pd,datetime
B='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/'
rows=[]
n=pd.read_csv(B+'fox_r2/data/nhl/games.csv')
for r in n.itertuples():
    rows.append(dict(game_id=str(r.game_id),source_table='fox_r2/data/nhl/games.csv',sport='ice hockey',competition='NHL',game_date=r.date,home=r.home_team.title(),away=r.away_team.title(),score=f"{r.away_score}-{r.home_score}"))
l=pd.read_csv(B+'ice_hockey/data/games.csv'); l=l[l.season=='2026-27']
for r in l.itertuples():
    rows.append(dict(game_id=str(r.game_id),source_table='ice_hockey/data/games.csv',sport='ice hockey',competition='Liiga',game_date=r.date_local,home=r.home_team,away=r.away_team,score=f"{r.home_goals}-{r.away_goals}"))
g=pd.read_csv(B+'ice_hockey_r2/data/games.csv'); g=g[g.season.astype(str).str.contains('2026')]
for r in g.itertuples():
    if pd.isna(r.team1_score) or r.date>'2026-12-05': continue
    rows.append(dict(game_id=str(r.game_id),source_table='ice_hockey_r2/data/games.csv',sport='ice hockey',competition=r.competition,game_date=r.date,home=r.team1,away=r.team2,score=f"{int(r.team1_score)}-{int(r.team2_score)}"))
d=pd.DataFrame(rows); d['status']='not_attempted'
d.to_csv('data/_frame_hockey.csv',index=False); print(d.competition.value_counts())
