"""Match dated articles to Cricsheet games and read their fields with ml/boost/cricket_reports.py.

Research script, kept as it was run. It needs the private Cricsheet tables (validate.PRIV) and PREGAME_WORK, the folder that holds
work/cri (a copy of the cricket folder), work/art (the collected articles) and work/reports.parquet. The forecast does not need it."""
import os
WORK = os.environ["PREGAME_WORK"]
import sys,json,re; S=WORK; sys.path[:0]=[S+'/build/ml/boost',S+'/work/cri']
import cricket_reports as C, pandas as pd, numpy as np, model as M, os
from datetime import datetime,timedelta
inn=pd.read_parquet(os.path.expanduser('~/sports_private_data/model_boost_2026_12_17/cricket/innings.parquet'))
g=inn[inn.inns==1][['match_id','date','fmt','comp','gender','bat','bowl','venue']]; g=g[g.date>='2019-06-01']
by={}
for r in g.itertuples(): by.setdefault(r.date.date(),[]).append(r)
rows=[];stat=dict(n=0,date=0,teams=0,match=0)
MON='Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()
for f in('cad','crex'):
    for l in open(f'{S}/work/art/{f}.jsonl'):
        d=json.loads(l); x=d['text']; stat['n']+=1
        if len(x)<500: continue
        m=re.search(r'Published - (\d\d) (\w{3}) (\d{4}), (\d\d):(\d\d) (AM|PM)',x)
        if m: pub=datetime(int(m[3]),MON.index(m[2])+1,int(m[1]),int(m[4])%12+12*(m[6]=='PM'),int(m[5]))
        else:
            p=[v for k,v in d['ld'] if k=='Published']
            if not p: continue
            pub=datetime.fromisoformat(p[0]).replace(tzinfo=None)
        up=re.search(r'Updated - (\d\d) (\w{3}) (\d{4}), (\d\d):(\d\d) (AM|PM)',x) if f=='cad' else None
        upd=datetime(int(up[3]),MON.index(up[2])+1,int(up[1]),int(up[4])%12+12*(up[6]=='PM'),int(up[5])) if up else pub
        stat['date']+=1
        i=x.find('Published') if f=='cad' else 0; j=x.find('Load More',i); body=x[max(i,0):j if j>0 else None][:14000]
        fem=bool(re.search(r'women|wbbl|wpl|-w-vs|wcpl',d['url']))
        c=[]
        for k in(0,1,2,-1):
            for r in by.get((pub+timedelta(days=k)).date(),[]):
                if (r.gender=='female')==fem and C.named(body,r.bat) and C.named(body,r.bowl): c.append(r)
            if c: break
        if not c: continue
        if len(c)>1:   # two games that day between named teams: the title pair decides, else drop
            c=[r for r in c if C.named(body[:1500],r.bat) and C.named(body[:1500],r.bowl)]
            if len(c)!=1: continue
        r=c[0]; q=C.read_pitch(x[max(i,0):j if j>0 else None],50 if r.fmt=='ODI' else 20)
        if not C.usable(q): continue
        stat['match']+=1
        rows.append(dict(src=f,url=d['url'],pub=pub,upd=upd,match_id=r.match_id,date=r.date,comp=r.comp,fmt=r.fmt,lag=(r.date.date()-pub.date()).days,**q))
R=pd.DataFrame(rows); R.to_parquet(S+'/work/reports.parquet'); print(stat,len(R),R.match_id.nunique()); print(R.groupby(['src',R.date.dt.year]).size().to_string()); print(R.comp.value_counts().head(25).to_string())
print(R.describe().T[['count','mean','50%']].to_string()); print(R.behaviour.value_counts().to_string(),R.suited.value_counts().to_string(),R.lag.value_counts().to_string())
