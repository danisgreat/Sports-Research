import sys,csv,datetime,pandas as pd,os
R='data/'
g=pd.read_csv(R+'games_basketball.csv',dtype=str).set_index('game_id')
cols='game_id,source_table,sport,competition,game_date,home,away,report_rank,outlet,author,headline,published_date,url,found_via,paywall,quality_flag,checked_at'.split(',')
done=set(open(R+'done_games_basketball.txt').read().split())
now=datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
out=csv.writer(open(R+'links_basketball.csv','a',newline=''))
seen=set(); n=0
for line in sys.stdin:
    line=line.strip()
    if not line or line.startswith('#'): continue
    p=[x.strip() for x in line.split('|')]
    gid=p[0]
    if gid not in g.index: print('UNKNOWN',gid); continue
    seen.add(gid)
    if p[1]=='none': continue
    m=g.loc[gid]; rank,outlet,head,url=p[1],p[2],p[3],p[4]
    pub=p[5] if len(p)>5 else ''; flag=p[6] if len(p)>6 else ''
    out.writerow([gid,m.source_table,'basketball',m.competition,m.game_date,m.home,m.away,rank,outlet,'',head,pub,url,'websearch','unknown',flag,now]); n+=1
with open(R+'done_games_basketball.txt','a') as f:
    for s in seen-done: f.write(s+'\n')
print('rows',n,'games',len(seen),'total done',len(done|seen))
