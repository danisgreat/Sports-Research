import pandas as pd, re, unicodedata, datetime as dt
W='data/soccer_europe_work/'
q=pd.read_csv(W+'queue.csv',keep_default_na=False)
q['home_src']=q.home; 
pil=pd.read_csv('data/match_report_links.csv',keep_default_na=False)
pil=pil[pil.game_id.isin(q.game_id)].copy()
now=dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
codeof={'Ligue 1':'L1','Bundesliga':'BL','La Liga':'LL','Serie A':'SA'}
datenotes={ # table date vs outlet date, from pilot raw/date_notes.psv and this run
 'fc-bayern-munchen-vs-sc-paderborn-07':'outlet_date_2026-12-04_table_2026-12-05',
 'real-madrid-cf-vs-rc-celta-de-vigo':'outlet_date_2026-11-21_table_2026-11-22',
 'real-madrid-cf-vs-deportivo-alaves':'outlet_date_2026-11-28_table_2026-11-29',
 'juventus-fc-vs-venezia-fc':'outlet_date_2026-11-22_table_2026-11-23',
 'cagliari-calcio-vs-ac-milan':'outlet_date_2026-11-30_table_2026-11-29',
 'torino-fc-vs-ss-lazio':'outlet_date_2026-11-28_table_2026-11-29',
 'lyon-vs-angers':'outlet_date_2026-11-01_table_2026-10-31',
 'nice-vs-rennes':'outlet_date_2026-10-30_table_2026-10-31'}
def dn(gid):
    for k,v in datenotes.items():
        if gid.endswith(k) or k in gid:
            if k=='lyon-vs-angers' and 'olympique-lyonnais-vs-angers' not in gid: continue
            if k=='nice-vs-rennes' and 'ogc-nice-vs-' not in gid: continue
            return v
    return ''
rows=[]
for _,r in pil.iterrows():
    fl=dn(r.game_id)
    if 'Report' == r.headline.strip(): fl+=';title_only_Report'
    if 'flashscore' in r.url: fl+=';flashscore'
    rows.append(dict(game_id=r.game_id,source_table=r.source_table,sport='soccer',competition=r.competition,game_date=r.game_date,home=r.home,away=r.away,report_rank=r.report_rank,outlet=r.outlet,author=r.author,headline=r.headline,published_date=r.published_date,url=r.url,found_via='websearch (pilot, reused)',paywall=r.paywall,quality_flag=fl.strip(';'),checked_at=r.checked_at))
res=pd.read_csv(W+'results.psv',sep='|',header=None,names=['comp','n','rank','outlet','headline','published','url','flag','author'],keep_default_na=False)
res=res.drop_duplicates(['comp','n','rank'],keep='last')
codes={'L1':'Ligue 1','BL':'Bundesliga','LL':'La Liga','SA':'Serie A'}
def datein(url,d):
    y,m,dd=d.split('-')
    for f in (f"{y}-{m}-{dd}",f"{y}/{m}/{dd}",f"{y}{m}{dd}",f"{dd}-{m}-{y}",f"{dd}/{m}/{y}"):
        if f in url: return True
    return False
for _,r in res.iterrows():
    g=q[(q.competition==codes[r.comp])&(q.n==int(r.n))].iloc[0]
    pub=r.published if (r.published and datein(r.url,r.published)) else ''
    fl=r.flag
    x=dn(g.game_id)
    if x: fl=(fl+';'+x).strip(';') if x not in fl else fl
    rows.append(dict(game_id=g.game_id,source_table=g.source_table,sport='soccer',competition=g.competition,game_date=g.game_date,home=g.home,away=g.away,report_rank=int(r['rank']),outlet=r.outlet,author='',headline=r.headline,published_date=pub,url=r.url,found_via='websearch',paywall='unknown',quality_flag=fl,checked_at=now))
L=pd.DataFrame(rows).sort_values(['competition','game_date','game_id','report_rank'])
L.to_csv('data/links_soccer_europe.csv',index=False)
# games
srch=pd.read_csv(W+'searches.psv',sep='|',header=None,names=['comp','n','s'])
sc=srch.groupby(['comp','n']).s.count().to_dict()
nl=L.groupby('game_id').size().to_dict()
G=[]
for _,g in q.iterrows():
    c=codeof[g.competition]; nsrch=sc.get((c,g.n),0)
    pilot=g.pilot
    if g.game_id in nl: st='found'
    elif pilot: st='no_report_found'
    elif nsrch>0: st='no_report_found'
    else: st='not_attempted'
    G.append(dict(game_id=g.game_id,source_table=g.source_table,sport='soccer',competition=g.competition,game_date=g.game_date,home=g.home,away=g.away,home_ft=g.home_ft,away_ft=g.away_ft,status=st,links=nl.get(g.game_id,0),searches_this_run=nsrch,from_pilot=bool(pilot),date_note=dn(g.game_id)))
G=pd.DataFrame(G); G.to_csv('data/games_soccer_europe.csv',index=False)
open(W+'../done_games_soccer_europe.txt','w').write('\n'.join(G[G.status!='not_attempted'].game_id)+'\n')
# coverage
C=[]
for c,gg in G.groupby('competition'):
    att=gg[gg.status!='not_attempted']
    C.append(dict(competition=c,games_in_scope=len(gg),games_attempted=len(att),games_from_pilot=int(gg.from_pilot.sum()),games_with_ge1_link=int((gg.links>=1).sum()),games_with_2_links=int((gg.links>=2).sum()),
      hit_rate_attempted=round((att.links>=1).mean(),3) if len(att) else '',two_link_rate_attempted=round((att.links>=2).mean(),3) if len(att) else '',searches_used=int(gg.searches_this_run.sum()),
      note='see final report; edit by hand after each session'))
pd.DataFrame(C).to_csv('COVERAGE_soccer_europe.csv',index=False)
print(pd.DataFrame(C).to_string()); print(len(L), L.outlet.value_counts().head(25))
