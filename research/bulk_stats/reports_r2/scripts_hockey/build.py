import pandas as pd,datetime,random,re
R='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/reports_r2/'
now=datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
fr=pd.read_csv(R+'data/_frame_hockey.csv',dtype=str).fillna('')
pil=pd.read_csv(R+'data/match_report_links.csv',dtype=str).fillna('')
pil=pil[pil.competition=='NHL'].copy(); pil['quality_flag']=''; pil['found_via']=pil.found_via.replace('websearch','websearch (pilot)')
cols=['game_id','source_table','sport','competition','game_date','home','away','report_rank','outlet','author','headline','published_date','url','found_via','paywall','quality_flag','checked_at']
rows=[pil[cols]]
meta=fr.set_index('game_id')
# listing fetch (non pilot)
f=pd.read_csv(R+'raw/hockey_nhl_fetch.csv',dtype=str).fillna('')
f=f[~f.game_id.isin(set(pil.game_id))]
fo=[]
for r in f.itertuples():
    m=meta.loc[r.game_id]
    fo.append(dict(game_id=r.game_id,source_table=m.source_table,sport='ice hockey',competition='NHL',game_date=m.game_date,home=m.home,away=m.away,report_rank=1,outlet='NHL.com',author=r.author,headline=r.headline,published_date=r.pub,url=r.url,found_via='nhl.com recap listing fetch (ALLOWED)',paywall='unknown',quality_flag='',checked_at=now))
rows.append(pd.DataFrame(fo,columns=cols))
# searches
so=[];seen={};none={}
import json
SC=json.load(open(R+'raw/search_counts.json'))
for l in open(R+'raw/hockey_rows.psv'):
    parts=l.rstrip('\n').split('|')
    if parts[1]=='NONE':
        none[parts[0]]=parts[2] if len(parts)>2 else ''; continue
    gid,outlet,head,url=parts[:4]; flag=parts[4] if len(parts)>4 else ''
    seen[gid]=seen.get(gid,0)+1
    m=meta.loc[gid]
    so.append(dict(game_id=gid,source_table=m.source_table,sport='ice hockey',competition=m.competition,game_date=m.game_date,home=m.home,away=m.away,report_rank=seen[gid],outlet=outlet,author='',headline=head,published_date='',url=url,found_via='websearch',paywall='unknown',quality_flag=flag,checked_at=now))
rows.append(pd.DataFrame(so,columns=cols))
L=pd.concat(rows,ignore_index=True); L.to_csv(R+'data/links_hockey.csv',index=False)
st=L.groupby('game_id').size()
g=fr.copy(); g['status']=g.game_id.map(lambda x:'found' if x in st.index else ('no_report_found' if x in none else 'not_attempted'))
g['note']=g.game_id.map(lambda x:none.get(x,''))
g.drop(columns=['score']).to_csv(R+'data/games_hockey.csv',index=False)
cov=[]
NOTE={'NHL':'NHL: 32 pilot games reused, 10 via nhl.com listing fetch, searched games (%d successful searches over eleven turns; 5 refused in turn 1) plus 2 games taken from other search results. All 430 games attempted.'%SC['NHL'],'Liiga':'Liiga: Finnish-language searches; hit rate at first 50 games to be checked against the 30% rule; official club match reports accepted; liiga.fi match pages (preview/live tracking) rejected as not reports'}
for c,d in g.groupby('competition'):
    ids=set(d.game_id); n1=sum(1 for i in ids if i in st.index); n2=sum(1 for i in ids if st.get(i,0)>=2); na=n1+sum(1 for i in ids if i in none and i not in st.index)
    cov.append(dict(competition=c,games=len(d),attempted=na,with_ge1_link=n1,with_2_links=n2,searches_used=SC.get(c,0),note=NOTE.get(c,'not yet attempted')))
pd.DataFrame(cov).to_csv(R+'COVERAGE_hockey.csv',index=False); print(pd.DataFrame(cov).to_string()); print(len(L),L.game_id.nunique())
