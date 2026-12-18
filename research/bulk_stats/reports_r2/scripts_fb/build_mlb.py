import pandas as pd, numpy as np, time, os
B='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/'
R=B+'reports_r2/'
COLS=['game_id','source_table','sport','competition','game_date','home','away','report_rank','outlet','author','headline','published_date','url','found_via','paywall','quality_flag','checked_at']
b=pd.read_csv(B+'baseball_r2/data/games.csv.gz')
b=b[(b.season==2026)&(b.competition=='MLB')].drop_duplicates('game_pk').copy()
ph={'D':'postseason Division Series','F':'postseason Wild Card','L':'postseason League Championship Series','W':'World Series','A':'All-Star Game','R':'regular season','S':'spring training','E':'exhibition'}
b['comp']=b.game_type.map(lambda t:'MLB '+ph[t])
c=pd.read_csv(R+'raw_fb/mlb_content.csv').drop_duplicates('game_pk').set_index('game_pk')
# fox mapping
f=pd.read_csv(B+'fox_r2/data/baseball/games.csv'); f=f[f.season==2026]
f['hn']=f.home_team.str.upper().str.strip(); f['an']=f.away_team.str.upper().str.strip()
b['hn']=b.home_team.str.upper().str.strip(); b['an']=b.away_team.str.upper().str.strip()
b['d']=pd.to_datetime(b.game_date_local)
fm={}
for _,r in f.iterrows():
    cand=b[(b.hn==r.hn)&(b.an==r.an)&(b.home_score==r.home_score)&(b.away_score==r.away_score)&((b.d-pd.Timestamp(r.date)).abs()<=pd.Timedelta(days=1))]
    if len(cand)==1: fm[cand.game_pk.iloc[0]]=r.game_id
b['fox_game_id']=b.game_pk.map(fm)
rows=[]; st={}
for _,r in b.iterrows():
    pk=r.game_pk
    if r.game_type in ('S','E'): st[pk]=('not_attempted',0,'spring training/exhibition: statsapi content not requested'); continue
    if pk not in c.index: st[pk]=('not_attempted',0,'statsapi content fetch not reached yet (resume mlb_content.py)'); continue
    x=c.loc[pk]
    if str(x.http)=='200' and isinstance(x.slug,str) and x.slug:
        rows.append(dict(game_id=pk,source_table='baseball_r2/data/games.csv.gz',sport='baseball',competition=r.comp,game_date=r.game_date_local,home=r.home_team,away=r.away_team,report_rank=1,outlet='MLB.com',
          author=x.author if isinstance(x.author,str) else '',headline=x.headline,published_date=x.date,url='https://www.mlb.com/news/'+x.slug,found_via='statsapi.mlb.com/api/v1/game/%d/content recap.mlb'%pk,paywall='no',quality_flag='url built from statsapi slug',checked_at=x.checked_at))
        st[pk]=('found',1,'')
    else:
        st[pk]=('no_report_found',0,'statsapi content http %s, no recap.mlb in keys [%s]'%(x.http,x.keys if isinstance(x['keys'],str) else ''))
L=pd.DataFrame(rows,columns=COLS); L.to_csv(R+'raw_fb/links_mlb_part.csv',index=False)
G=pd.DataFrame(dict(game_id=b.game_pk,source_table='baseball_r2/data/games.csv.gz',sport='baseball',competition=b.comp,game_date=b.game_date_local,home=b.home_team,away=b.away_team,fox_game_id=b.fox_game_id,
   status=b.game_pk.map(lambda k:st[k][0]),n_links=b.game_pk.map(lambda k:st[k][1]),note=b.game_pk.map(lambda k:st[k][2])))
G.to_csv(R+'raw_fb/games_mlb_part.csv',index=False)
print(len(L),G.status.value_counts().to_dict(),'fox matched',b.fox_game_id.notna().sum(),'of',len(f))
print(G.groupby(['competition','status']).size())
