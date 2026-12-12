import pandas as pd, numpy as np, re, time, os
B='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/'
R=B+'reports_r2/'; T='football_baseball'
COLS=['game_id','source_table','sport','competition','game_date','home','away','report_rank','outlet','author','headline','published_date','url','found_via','paywall','quality_flag','checked_at']
nfl=pd.read_csv(R+'raw_fb/links_nfl_part.csv'); mlb=pd.read_csv(R+'raw_fb/links_mlb_part.csv')
import csv
NOW=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
# CFL links from WebSearch (cfl_rows.psv: idx|outlet|headline|url|flag; idx into regular-season games sorted by date, game_id)
reg=pd.read_csv('/tmp/cfl_reg.csv')
cl=[]; cnt={}
for ln in open(R+'raw_fb/cfl_rows.psv'):
    ln=ln.rstrip('\n')
    if not ln: continue
    i,o,h,u,fl=ln.split('|')
    g=reg.iloc[int(i)]; cnt[int(i)]=cnt.get(int(i),0)+1
    cl.append(dict(game_id=g.game_id,source_table='american_football_r2/data/cfl_games.csv',sport='american football',competition='CFL regular',game_date=g.date,home=g.home_team,away=g.away_team,report_rank=cnt[int(i)],outlet=o,author='',headline=h,published_date='',url=u,found_via='websearch (allowed_domains cfl.ca/tsn.ca/3downnation.com; not fetched)',paywall='unknown',quality_flag=('fan_site_column' if o=='3DownNation' else fl),checked_at=NOW))
cpost=pd.read_csv(B+'american_football_r2/data/cfl_games.csv'); cpost=cpost[cpost.season==2026].set_index('game_id')
cnt2={}
for ln in open(R+'raw_fb/cfl_post_rows.psv'):
    ln=ln.rstrip('\n')
    if not ln: continue
    gid,o,h,u,fl=ln.split('|'); g=cpost.loc[gid]; cnt2[gid]=cnt2.get(gid,0)+1
    cl.append(dict(game_id=gid,source_table='american_football_r2/data/cfl_games.csv',sport='american football',competition='CFL postseason',game_date=g.date,home=g.home_team,away=g.away_team,report_rank=cnt2[gid],outlet=o,author='',headline=h,published_date='',url=u,found_via='websearch (allowed_domains cfl.ca/tsn.ca/3downnation.com; not fetched)',paywall='unknown',quality_flag=('fan_site_column' if o=='3DownNation' else fl),checked_at=NOW))
cnt3={}
for ln in open(R+'raw_fb/cfl_pre_rows.psv'):
    ln=ln.rstrip('\n')
    if not ln: continue
    gid,o,h,u,fl=ln.split('|'); g=cpost.loc[gid]; cnt3[gid]=cnt3.get(gid,0)+1
    cl.append(dict(game_id=gid,source_table='american_football_r2/data/cfl_games.csv',sport='american football',competition='CFL preseason',game_date=g.date,home=g.home_team,away=g.away_team,report_rank=cnt3[gid],outlet=o,author='',headline=h,published_date='',url=u,found_via='websearch (allowed_domains cfl.ca/tsn.ca/3downnation.com; not fetched)',paywall='unknown',quality_flag=('fan_site_column' if o=='3DownNation' else fl),checked_at=NOW))
cl=pd.DataFrame(cl)
# MLB second links (ESPN / Yahoo) via WebSearch
ml=[]
mlbk=mlb.set_index('game_id')
for ln in open(R+'raw_fb/mlb_second.psv'):
    ln=ln.rstrip('\n')
    if not ln: continue
    g,o,h,u,fl=ln.split('|'); b=mlbk.loc[int(g)]
    ml.append(dict(game_id=int(g),source_table=b.source_table,sport=b.sport,competition=b.competition,game_date=b.game_date,home=b.home,away=b.away,report_rank=2,outlet=o,author='',headline=h,published_date='',url=u,found_via='websearch (allowed_domains espn.com/cbssports.com/nbcsports.com/sports.yahoo.com/si.com)',paywall='unknown',quality_flag=(fl if fl else 'published_date not in search result'),checked_at=NOW))
ml=pd.DataFrame(ml)
links=pd.concat([nfl,mlb,ml,cl],ignore_index=True)[COLS]
links['game_id']=links.game_id.astype(str)
links.to_csv(R+f'data/links_{T}.csv',index=False)
gn=pd.read_csv(R+'raw_fb/games_nfl_part.csv'); gm=pd.read_csv(R+'raw_fb/games_mlb_part.csv')
# CFL
c=pd.read_csv(B+'american_football_r2/data/cfl_games.csv'); c=c[c.season==2026]
gc=pd.DataFrame(dict(game_id=c.game_id,source_table='american_football_r2/data/cfl_games.csv',sport='american football',competition='CFL '+c.phase,game_date=c.date,home=c.home_team,away=c.away_team,
  status='not_attempted',n_links=0,note='not yet searched; cfl.ca audit RULES_UNKNOWN so never fetched (links from search results only)'))
gc['status']=np.where(gc.game_id.isin(set(cl.game_id)),'found','not_attempted')
gc['n_links']=gc.game_id.map(cl.groupby('game_id').size()).fillna(0).astype(int)
gc.loc[gc.status=='found','note']='found via WebSearch; link/metadata only'

# NPB / KBO / CPBL
w=pd.read_csv(B+'baseball_r2/data/wiki_series_games.csv'); w=w[(w.season==2026)&w.competition.isin(['NPB','KBO','CPBL'])].reset_index()
gw=pd.DataFrame(dict(game_id=['wiki_%s_2026_%d'%(a,i) for a,i in zip(w.competition,w['index'])],source_table='baseball_r2/data/wiki_series_games.csv',sport='baseball',competition=w.competition+' postseason ('+w.page+')',game_date=w.date_text+' 2026',home=w.team_1,away=w.team_2,
  status='not_attempted',n_links=0,note='only postseason games exist in our tables (no regular-season game table for NPB/KBO/CPBL); WebSearch budget used up; game_id synthetic'))
wl=[]; wc={}
wk=gw.set_index('game_id')
for ln in open(R+'raw_fb/wiki_rows.psv'):
    ln=ln.rstrip('\n')
    if not ln: continue
    gid,o,h,u,fl=ln.split('|'); g=wk.loc[gid]; wc[gid]=wc.get(gid,0)+1
    wl.append(dict(game_id=gid,source_table=g.source_table,sport='baseball',competition=g.competition,game_date=g.game_date,home=g.home,away=g.away,report_rank=wc[gid],outlet=o,author='',headline=h,published_date='',url=u,found_via='websearch (host not fetched: RULES_UNKNOWN or not audited)',paywall='unknown',quality_flag=fl if fl else 'published_date not in search result',checked_at=NOW))
wl=pd.DataFrame(wl)
links=pd.concat([links,wl],ignore_index=True)[COLS]; links.to_csv(R+f'data/links_{T}.csv',index=False)
gw['status']=np.where(gw.game_id.isin(set(wl.game_id)),'found','not_attempted')
gw['n_links']=gw.game_id.map(wl.groupby('game_id').size()).fillna(0).astype(int)
npbcs=['wiki_NPB_2026_%d'%i for i in list(range(1002,1013))+list(range(1015,1026))]
gw.loc[gw.game_id.isin(npbcs),'status']='no_report_found'
gw.loc[gw.game_id.isin(npbcs),'note']='searched at game and series level (japantimes.co.jp, domain-restricted); no 2026 Climax Series report returned; stopped per 30% rule'
gw.loc[gw.status=='found','note']='found via WebSearch; link/metadata only; game_id synthetic'
for k in range(1040,1044):
    gw.loc[gw.game_id=='wiki_KBO_2026_%d'%k,'note']='duplicate listing (Korean Series page) of wiki_KBO_2026_%d on the season page; not searched separately; links are on that id'%(k-5)
for d,k in ((gn,'nfl'),(gm,'mlb')): pass
games=pd.concat([gn,gm,gc,gw],ignore_index=True)
games['game_id']=games.game_id.astype(str)
games.to_csv(R+f'data/games_{T}.csv',index=False)
open(R+f'data/done_games_{T}.txt','w').write('\n'.join(games[games.status.isin(['found','no_report_found'])].game_id)+'\n')
# coverage
rows=[]
lk=links.groupby('game_id').size()
games['nl']=games.game_id.map(lk).fillna(0).astype(int)
searches={'NFL':8}
def grp(r):
    return r.competition
games['grp']=games.competition
for gname,x in games.groupby('grp'):
    att=x[x.status!='not_attempted']
    rows.append(dict(competition=gname,sport=x.sport.iloc[0],games=len(x),attempted=len(att),with_1plus_link=int((x.nl>=1).sum()),with_2_links=int((x.nl>=2).sum()),no_report_found=int((x.status=='no_report_found').sum()),not_attempted=int((x.status=='not_attempted').sum()),
        searches_used=46 if gname=='NFL' else (5 if gname=='CFL postseason' else 9 if gname=='CFL preseason' else 81 if gname=='CFL regular' else (5 if gname=='MLB World Series' else (10 if gname=='MLB postseason League Championship Series' else (9 if gname=='MLB postseason Wild Card' else 17 if gname=='MLB postseason Division Series' else 53 if gname=='MLB regular season' else 0)))),
        route=('nfl.com sitemap + page fetch; 23 pilot rows reused; 56 games via WebSearch (46 searches over two rounds); roundups fetched' if gname=='NFL' else ('WebSearch (allowed_domains cfl.ca, tsn.ca, 3downnation.com); cfl.ca RULES_UNKNOWN so not fetched; 1 search per game; all games of the phase searched' if gname in ('CFL regular','CFL postseason','CFL preseason') else ('statsapi.mlb.com content recap.mlb (headline/author/date/slug) -> mlb.com/news/<slug>; 2nd links via WebSearch for WS, LCS, all 16 Division Series and all 9 Wild Card games; regular season: 2nd link for the first 53 games in date order (2026-03-25 through 823809 on 2026-03-30) only' if gname.startswith('MLB') and 'spring' not in gname and 'exhib' not in gname else 'none'))),
        note=''))
C=pd.DataFrame(rows)
for i,r in C.iterrows():
    if r.competition.startswith(('NPB','KBO')):
        C.loc[i,'route']='WebSearch only (japantimes.co.jp; koreaherald.com, koreatimes.co.kr, koreajoongangdaily.com); hosts not fetched'
        C.loc[i,'note']='NPB: 13 searches in total (incl. 2 on japannews.yomiuri.co.jp and asia.nikkei.com: no results) across all NPB rows (only the Japan Series game found; Climax Series 2026 reports not returned, stopped per 30% rule). KBO: 14 searches in total (14 distinct games: wild card, semifinal G1-G3, second round G1-G5, Korean Series G1-G5; ids 1026-1039/1044). Rows 1040-1043 are Korean Series page duplicates of 1035-1038 and were not searched separately. Search counts are shown on one row per league.'
C.loc[C.competition=='NPB postseason (2026 Japan Series)','searches_used']=13
C.loc[C.competition=='KBO postseason (2026 Korean Series)','searches_used']=14
C.to_csv(R+f'COVERAGE_{T}.csv',index=False); print(C.to_string())
# NFL verification (30)
nl=links[links.competition=='NFL'].copy()
nick=lambda s:s.split()[-1]
nl['k']=nl.game_id
S=nl.sample(30,random_state=11)
V=[]
for _,r in S.iterrows():
    hl=str(r.headline).lower().replace('bucs','buccaneers').replace('niners','49ers'); u=str(r.url).lower()
    hn,an=nick(r.home).lower(),nick(r.away).lower()
    both=(hn in hl and an in hl) or (hn in u and an in u) or (hn in hl and an in hl)
    pub=str(r.published_date) if isinstance(r.published_date,str) else ''
    dat=pub[:10]>=str(r.game_date) if pub else None
    roundup=str(r.quality_flag).startswith('weekly_roundup')
    if pub:
        res='PASS' if (both and dat) else ('PARTIAL' if dat else 'FAIL')
        if roundup: res='PARTIAL'
    else:
        res='PARTIAL' if both else 'FAIL'
    V.append(dict(game_id=r.game_id,sport='american football',competition='NFL',game_date=r.game_date,home=r.home,away=r.away,url=r.url,headline=r.headline,http='',both_teams_in_page='',both_teams_in_headline=both,published_date=pub,date_on_or_after_game=dat,fetched_page=(r.outlet=='NFL.com' and pub!=''),result=res,
      note=('weekly roundup of all Sunday games; headline names neither team but page text names both (checked for all 104 roundup links)' if roundup else ('no date in search result; headline/URL names both teams' if not pub else ''))))
V=pd.DataFrame(V)
mv=pd.read_csv(R+'raw_fb/verification_mlb_part.csv') if os.path.exists(R+'raw_fb/verification_mlb_part.csv') else pd.DataFrame()
# CFL verification (headline/URL vs known teams and score; pages not fetched: cfl.ca RULES_UNKNOWN)
CV=[]
cs=links[links.competition=='CFL regular'].merge(c[['game_id','home_score','away_score']],on='game_id')
CITY={'Montreal Alouettes':['montreal','alouettes','als'],'Hamilton Tiger-Cats':['hamilton','tiger-cats','ticats'],'Winnipeg Blue Bombers':['winnipeg','blue bombers','bombers'],'Calgary Stampeders':['calgary','stampeders','stamps'],'Edmonton Elks':['edmonton','elks'],'Ottawa Redblacks':['ottawa','redblacks'],'Saskatchewan Roughriders':['saskatchewan','roughriders','riders'],'Toronto Argonauts':['toronto','argonauts','argos'],'BC Lions':['bc','b.c.','lions']}
for _,r in cs.sample(min(30,len(cs)),random_state=5).iterrows():
    t=(str(r.headline)+' '+str(r.url)).lower()
    hn=any(k in t for k in CITY.get(r.home,[r.home.split()[-1].lower()])); an=any(k in t for k in CITY.get(r.away,[r.away.split()[-1].lower()]))
    sc=all(str(int(x)) in re.findall(r'\d+',t) for x in (r.home_score,r.away_score))
    res='PASS' if (hn and an) or (sc and (hn or an)) else ('PARTIAL' if (hn or an) else 'FAIL')
    CV.append(dict(game_id=r.game_id,sport='american football',competition='CFL regular',game_date=r.game_date,home=r.home,away=r.away,url=r.url,headline=r.headline,http='',both_teams_in_page='',both_teams_in_headline=(hn and an),published_date='',date_on_or_after_game=None,fetched_page=False,result=res,note='search-result check only (headline/URL teams and score); page not fetched because cfl.ca/tsn.ca not ALLOWED-audited'))
CV=pd.DataFrame(CV)
pd.concat([V,mv,CV],ignore_index=True).to_csv(R+f'data/verification_{T}.csv',index=False)
print('CFL',CV.result.value_counts().to_dict());print(V.result.value_counts().to_dict(), mv.result.value_counts().to_dict() if len(mv) else '')
