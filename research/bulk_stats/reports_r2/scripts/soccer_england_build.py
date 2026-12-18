import pandas as pd, re, datetime
B='../soccer_r2/data/'
rows=[]
w=pd.read_csv(B+'wiki_results.csv'); w=w[(w.season=='2026-27')&w.competition_code.isin(['ENG-PL','ENG-CH'])&(w.date_of_openfootball_fixture<='2026-12-05')]
m=pd.read_csv(B+'m11_matches.csv'); m=m[m.season=='2026-27'].set_index('openfootball_game_id')
for _,r in w.iterrows():
    pl=r.competition_code=='ENG-PL'
    gid=r.openfootball_game_id
    rows.append(dict(game_id=gid,source_table='soccer_r2/data/wiki_results.csv',sport='soccer',competition='Premier League' if pl else 'EFL Championship',
      game_date=r.date_of_openfootball_fixture,table_date=r.date_of_openfootball_fixture,home=r.home_team_openfootball,away=r.away_team_openfootball,
      home_score=r.home_ft,away_score=r.away_ft,id_11v11=(m.source_game_id.get(gid) if gid in m.index else ''),leg=r.leg))
c=pd.read_csv(B+'wiki_cl_matches.csv'); c=c[c.season=='2026-27']
for _,r in c.iterrows():
    s=re.split(r'[−–-]',str(r.score_as_written))
    rows.append(dict(game_id=f"UEFA-CL-2026-27-{r.date}-{r.home_team}-vs-{r.away_team}",source_table='soccer_r2/data/wiki_cl_matches.csv (no id column; composite)',sport='soccer',competition='Champions League',
      game_date=r.date,table_date=r.date,home=r.home_team,away=r.away_team,home_score=s[0].strip(),away_score=s[1].strip() if len(s)>1 else '',id_11v11='',leg=r.section))
g=pd.DataFrame(rows)
# outlet-date overrides noted in pilot (raw/date_notes.psv): game_date = outlets' date
ov={('Arsenal FC','Manchester City FC','2026-11-28'):'2026-11-29',('Everton FC','Liverpool FC','2026-11-28'):'2026-11-29',('Nottingham Forest FC','Chelsea FC','2026-11-28'):'2026-11-27'}
g['date_note']=''
for i,r in g.iterrows():
    k=(r.home,r.away,r.table_date)
    if k in ov: g.loc[i,'game_date']=ov[k]; g.loc[i,'date_note']=f'table date {r.table_date}; outlets date match {ov[k]} (pilot)'
    if r.home=='Liverpool FC' and r.away=='Manchester United FC' and r.table_date=='2026-11-21': g.loc[i,'date_note']='table date 2026-11-21; outlets show 2026-11-21/22 (pilot); table date kept'
g['status']='not_attempted'
g.to_csv('data/games_soccer_england.csv',index=False)
print(g.groupby('competition').size(), g.duplicated('game_id').sum())
