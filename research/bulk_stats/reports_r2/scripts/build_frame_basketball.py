import pandas as pd, re, hashlib
B='basketball_r2/data/'
rows=[]
f=pd.read_csv('fox_r2/data/nba/games.csv')
for _,r in f.iterrows():
    rows.append(dict(game_id=str(r.game_id),source_table='fox_r2/data/nba/games.csv',sport='basketball',competition='NBA',game_date=r.date,home=r.home_team.title() if r.home_team.isupper() else r.home_team,away=r.away_team.title() if r.away_team.isupper() else r.away_team,score=f'{r.home_score}-{r.away_score}'))
n=pd.read_csv(B+'nbl_games.csv'); n=n[n.season=='2026-27']
w=pd.read_csv(B+'wiki_games.csv'); w=w[w.season=='2026-27']
def norm(t): return re.sub(r'[^a-z]','',t.lower().replace('s.e.','southeast').replace('south east','southeast').replace('nz','newzealand'))
seen=set()
for _,r in n.iterrows():
    rows.append(dict(game_id=r.game_id,source_table='basketball_r2/data/nbl_games.csv',sport='basketball',competition='Australia NBL',game_date=r.date,home=r.home_team,away=r.away_team,score=f'{r.home_pts}-{r.away_pts}'))
    seen.add((r.date,norm(r.home_team),norm(r.away_team)))
dup=0
for _,r in w.iterrows():
    if r.competition=='Australia NBL' and (r.date,norm(r.home_team),norm(r.away_team)) in seen: dup+=1; continue
    gid=f"wiki_{r.competition.replace(' ','')}_{r.date}_{norm(r.home_team)}_{norm(r.away_team)}"
    rows.append(dict(game_id=gid,source_table='basketball_r2/data/wiki_games.csv',sport='basketball',competition=r.competition,game_date=r.date,home=r.home_team,away=r.away_team,score=f'{r.home_pts}-{r.away_pts}'))
g=pd.read_csv(B+'wiki_grid_results.csv'); g=g[g.season=='2026-27']
for _,r in g.iterrows():
    gid=f"grid_{r.competition.replace(' ','')}_2026-27_{r.grid_no}_{norm(r.home_team)}_{norm(r.away_team)}"
    rows.append(dict(game_id=gid,source_table='basketball_r2/data/wiki_grid_results.csv',sport='basketball',competition=r.competition,game_date='',home=r.home_team,away=r.away_team,score=f'{r.home_pts}-{r.away_pts}'))
d=pd.DataFrame(rows); d['status']='not_attempted'
print('nbl dup',dup); print(d.groupby('competition').size()); print(d.game_id.duplicated().sum())
d.to_csv('reports_r2/data/games_basketball.csv',index=False)
