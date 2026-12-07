import pandas as pd, json, csv, re, time
B='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/'
R=B+'reports_r2/'
COLS=['game_id','source_table','sport','competition','game_date','home','away','report_rank','outlet','author','headline','published_date','url','found_via','paywall','quality_flag','checked_at']
tm=pd.read_csv(B+'american_football/data/teams.csv'); tm=tm[tm.season==2026].set_index('team').full
g=pd.read_csv(B+'american_football/data/games.csv'); g=g[g.season==2026].copy()
g['home']=g.home_team.map(tm); g['away']=g.away_team.map(tm)
meta=g.set_index('game_id')
pilot=pd.read_csv(R+'data/match_report_links.csv'); pilot=pilot[pilot.sport=='american football'].copy(); pilot['quality_flag']=''
rows=[]
for _,r in pilot.iterrows(): rows.append({c:r.get(c,'') for c in COLS})
now=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
extra=json.load(open(R+'raw_fb/nfl_extra_pages.json')); pages=json.load(open(R+'raw_fb/nfl_pages.json')); assign=json.load(open(R+'raw_fb/nfl_assign.json'))
def base(gid,rank):
    m=meta.loc[gid]
    return dict(game_id=gid,source_table='american_football/data/games.csv',sport='american football',competition='NFL',game_date=m.gameday,home=m.home,away=m.away,report_rank=rank,checked_at=now)
# search rows
search={}
for line in open(R+'raw_fb/nfl_rows.psv'):
    gid,outlet,hl,url,flag=line.rstrip('\n').split('|'); search.setdefault(gid,[]).append((outlet,hl,url,flag))
pilot_ids=set(pilot.game_id)
for gid,lst in search.items():
    for i,(outlet,hl,url,flag) in enumerate(lst,1):
        d=base(gid,i); d.update(outlet=outlet,headline=hl,url=url,found_via='websearch',paywall='unknown',quality_flag=flag)
        if outlet=='NFL.com':
            pg=pages.get(assign.get(gid,[''])[0]) if gid in assign else None
            pg=pg or extra.get(url)
            if pg: d.update(author=pg['author'],published_date=pg['date'])
        rows.append(d)
# nfl.com fetch rows
for gid,(loc,dd,ti,kind) in assign.items():
    if gid in search or gid in pilot_ids: continue
    pg=pages[loc]
    d=base(gid,1); d.update(outlet='NFL.com',author=pg['author'],headline=pg['headline'].replace('\\u0027',"'"),published_date=pg['date'],url=loc,found_via='nfl.com sitemap-news-archive + page fetch',paywall='no',quality_flag='' if kind=='per_game' else 'weekly_roundup_all_Sunday_games; both teams named in page text (checked)')
    rows.append(d)
# extra weekly roundups (weeks 9, 10, 12) added as rank 2 where the game has only one link
r2=json.load(open(R+'raw_fb/nfl_roundup2.json'))
cnt={}
for d in rows: cnt[str(d['game_id'])]=cnt.get(str(d['game_id']),0)+1
for gid,(u,ok) in r2.items():
    if not ok or cnt.get(gid,0)!=1: continue
    pg=extra[u]; d=base(gid,2); d.update(outlet='NFL.com',author=pg['author'],headline=pg['headline'],published_date=pg['date'],url=u,found_via='websearch (url) + nfl.com page fetch',paywall='no',quality_flag='weekly_roundup_all_Sunday_games; both teams named in page text (checked); page last modified '+pg['modified'][:10]); rows.append(d)
    cnt[gid]=2
L=pd.DataFrame(rows,columns=COLS); L.to_csv(R+'raw_fb/links_nfl_part.csv',index=False)
# games
have=L.groupby('game_id').size()
g['n']=g.game_id.map(have).fillna(0).astype(int)
def st(r):
    if r.n>0: return 'found'
    return 'not_attempted'
g['status']=g.apply(st,axis=1)
G=pd.DataFrame(dict(game_id=g.game_id,source_table='american_football/data/games.csv',sport='american football',competition='NFL',game_date=g.gameday,home=g.home,away=g.away,status=g.status,n_links=g.n,note=g.apply(lambda r:'' if r.n>0 else ('search budget exhausted; nfl.com sitemap has no news dated 2026-11-07 to 2026-12-01' if r.week>=9 else 'no nfl.com sitemap match; search budget exhausted'),axis=1)))
G.to_csv(R+'raw_fb/games_nfl_part.csv',index=False)
print(len(L),L.game_id.nunique(),G.status.value_counts().to_dict()); print(G[G.status!='found'].groupby(g.week).size().to_dict())
