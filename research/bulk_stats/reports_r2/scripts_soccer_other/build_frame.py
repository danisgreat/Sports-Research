import pandas as pd
B='soccer_r2/data/'
b=pd.read_csv(B+'games_openfootball_r2.csv',low_memory=False)
w=pd.read_csv(B+'wiki_results.csv',low_memory=False)
rows=[]
cur={'NED-ED':('2026-27','Eredivisie'),'POR-PL':('2026-27','Primeira Liga'),'BRA-SA':('2026','Brasileirao Serie A')}
for c,(s,name) in cur.items():
    x=b[(b.competition_code==c)&(b.season==s)&(b.date<='2026-12-05')]
    ww=w[(w.competition_code==c)&(w.season==s)]
    wmap=ww.set_index('openfootball_game_id')
    for _,r in x.iterrows():
        g=wmap.loc[r.game_id] if r.game_id in wmap.index else None
        hf,af=(r.home_ft,r.away_ft)
        src='games_openfootball_r2.csv'
        if pd.isna(hf) and g is not None: hf,af=g.home_ft,g.away_ft; src+='+wiki_results.csv(score)'
        rows.append(dict(game_id=r.game_id,source_table='soccer_r2/data/'+src,sport='soccer',competition=name,season=s,game_date=r.date,home=r.home_team,away=r.away_team,home_ft=hf,away_ft=af))
    # wiki-only fixtures
    for _,g in ww[ww.openfootball_game_id.isna()].iterrows():
        rows.append(dict(game_id=f"WIKI-{c}-{s}-{g.home_team_wikipedia}-vs-{g.away_team_wikipedia}".replace(' ','_'),source_table='soccer_r2/data/wiki_results.csv',sport='soccer',competition=name,season=s,game_date='',home=g.home_team_wikipedia,away=g.away_team_wikipedia,home_ft=g.home_ft,away_ft=g.away_ft))
ww=w[(w.competition_code=='AUS-AL')&(w.season=='2026-27')]
for _,g in ww.iterrows():
    rows.append(dict(game_id=f"WIKI-AUS-AL-2026-27-{g.home_team_wikipedia}-vs-{g.away_team_wikipedia}".replace(' ','_'),source_table='soccer_r2/data/wiki_results.csv',sport='soccer',competition='A-League Men',season='2026-27',game_date='',home=g.home_team_wikipedia,away=g.away_team_wikipedia,home_ft=g.home_ft,away_ft=g.away_ft))
df=pd.DataFrame(rows)
df['status']='not_attempted'
df.to_csv('reports_r2/data/games_soccer_other.csv',index=False)
print(df.groupby('competition').size())
print(df[df.game_date.astype(str)>='2026-12-01'].groupby('competition').size())
