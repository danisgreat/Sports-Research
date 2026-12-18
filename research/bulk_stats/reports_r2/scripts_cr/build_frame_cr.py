import pandas as pd, os
B='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/'
out=[]
def add(df,table,sport,idc,comp,date,home,away,hs=None,as_=None):
    for _,r in df.iterrows():
        out.append(dict(game_id=r[idc],source_table=table,sport=sport,competition=comp(r),game_date=str(r[date])[:10],home=r[home],away=r[away],
            home_score=r[hs] if hs else '',away_score=r[as_] if as_ else ''))
# cricket
m=pd.read_csv(B+'cricket/data/matches.csv',dtype={'match_id':str})
m=m[(m.start_date>='2026-08-01')&(m.start_date<='2026-12-05')]
add(m,'cricket/data/matches.csv','cricket','match_id',lambda r:f"{r.competition} ({r.match_type}, {r.gender})",'start_date','team1','team2')
# rugby union
a=pd.read_csv(B+'rugby_union/data/games.csv',dtype={'game_id':str,'season':str}); a=a[a.season.isin(['2026','2026-27'])]
add(a,'rugby_union/data/games.csv','rugby union','game_id',lambda r:r.competition,'kickoff_utc','home_team','away_team','home_score','away_score')
b=pd.read_csv(B+'rugby_r2/data/games.csv',dtype={'game_id':str,'season':str}); b=b[b.season.isin(['2026','2026-27'])]
add(b,'rugby_r2/data/games.csv','rugby union','game_id',lambda r:r.competition,'kickoff_utc','home_team','away_team','home_score','away_score')
# rugby league
for t in ('rugby_league/data/games.csv','rugby_r2/league/data/games.csv'):
    l=pd.read_csv(B+t,dtype={'match_id':str,'season':str}); l=l[l.season=='2026']
    add(l,t,'rugby league','match_id',lambda r:r.competition,'date','home_team','away_team','home_score','away_score')
f=pd.DataFrame(out); f=f[(f.game_date<='2026-12-05')]
f=f.drop_duplicates(['source_table','game_id'])
f.to_csv(B+'reports_r2/data/frame_cricket_rugby.csv',index=False)
print(len(f)); print(f.groupby(['sport','competition']).size().to_string())
