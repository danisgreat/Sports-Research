import re,json,time,requests,pandas as pd
B='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/'
R=B+'reports_r2/'
titles=json.load(open('/tmp/nfl_titles.json'))
tm=pd.read_csv(B+'american_football/data/teams.csv'); tm=tm[tm.season==2026].set_index('team').nickname
g=pd.read_csv(B+'american_football/data/games.csv'); g=g[g.season==2026]
p=pd.read_csv(R+'data/match_report_links.csv'); pilot=set(p.game_id)
g=g[~g.game_id.isin(pilot)].copy()
g['dow']=pd.to_datetime(g.gameday).dt.dayofweek
roundup={}
for loc,(d,ti) in titles.items():
    m=re.match(r"2026 NFL season, Week (\d+): What We Learned from Sunday's games",ti)
    if m and d[:10]<'2026-12-05': roundup[int(m.group(1))]=(loc,d,ti)
pt=[(loc,d,ti) for loc,(d,ti) in titles.items() if re.search(r"What We Learned from",ti) and 'Sunday' not in ti and d>='2026-09-01']
assign={}
for _,r in g.iterrows():
    h,a=tm[r.home_team],tm[r.away_team]; d0=pd.Timestamp(r.gameday)
    best=None
    for loc,d,ti in pt:
        if h in ti and a in ti and d0<=pd.Timestamp(d[:10])<=d0+pd.Timedelta(days=3): best=(loc,d,ti,'per_game')
    if not best and r.dow==6 and r.week in roundup:
        loc,d,ti=roundup[r.week]; best=(loc,d,ti,'weekly_roundup_all_Sunday_games')
    if best: assign[r.game_id]=best
json.dump(assign,open(R+'raw_fb/nfl_assign.json','w'),indent=0)
urls=sorted({v[0] for v in assign.values()})
print(len(assign),len(urls))
out={}
s=requests.Session(); s.headers['User-Agent']='Mozilla/5.0 (research data download)'
for u in urls:
    r=s.get(u,timeout=60)
    if r.status_code in (403,429): print('STOP'); break
    t=r.text
    au=re.search(r'"author":\[\{"@type":"Person","name":"([^"]*)"',t); dp=re.search(r'"datePublished":"([^"]*)"',t); hl=re.search(r'"headline":"([^"]*)"',t)
    out[u]=dict(http=r.status_code,author=au.group(1) if au else '',date=dp.group(1) if dp else '',headline=hl.group(1) if hl else '')
    time.sleep(2.5)
json.dump(out,open(R+'raw_fb/nfl_pages.json','w'),indent=0)
