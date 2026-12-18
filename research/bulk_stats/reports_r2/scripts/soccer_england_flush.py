# usage: python3 soccer_england_flush.py  -> appends data/_pending_soccer_england.psv into links file, updates done_games
# pending line format: n|rank|outlet|headline|url|flag   (rank "none" = searched, no usable link; n = row index in games_soccer_england.csv)
import pandas as pd, datetime, os, csv
g=pd.read_csv('data/games_soccer_england.csv',dtype=str).fillna('')
pf='data/_pending_soccer_england.psv'
if not os.path.exists(pf): raise SystemExit('nothing')
now=datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
rows=[];done=set(open('data/done_games_soccer_england.txt').read().splitlines())
searched={}
for ln in open(pf):
    ln=ln.rstrip('\n')
    if not ln.strip(): continue
    p=ln.split('|')
    n=int(p[0]); r=g.iloc[n]; done.add(r.game_id); 
    if p[1]=='none': continue
    outlet,head,url=p[2],p[3],p[4]; flag=p[5] if len(p)>5 else ''
    note=('date_diff: '+r.date_note) if r.date_note else ''
    flag='; '.join(x for x in [flag,note] if x)
    rows.append(dict(game_id=r.game_id,source_table=r.source_table,sport='soccer',competition=r.competition,game_date=r.game_date,home=r.home,away=r.away,report_rank=p[1],outlet=outlet,author='',headline=head,published_date='',url=url,found_via='websearch',paywall='unknown',quality_flag=flag,checked_at=now))
new=pd.DataFrame(rows)
old=pd.read_csv('data/links_soccer_england.csv',dtype=str).fillna('')
out=pd.concat([old,new],ignore_index=True)
out.to_csv('data/links_soccer_england.csv',index=False)
open('data/done_games_soccer_england.txt','w').write('\n'.join(sorted(done))+'\n')
os.rename(pf,pf+'.flushed.'+now)
print('rows added',len(new),'games done',len(done))
